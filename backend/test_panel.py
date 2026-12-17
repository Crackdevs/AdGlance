"""Opt-in, blind matching, response cap and local-devnet boundary tests."""

import base64
import tempfile
import time
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from unittest.mock import patch

from jobs import Problem
from studies import Studies
from test_jobs import NodeFixture, ANSWER
from server import wifi_address

PROFILE = dict(
    city="Lagos", age="25–34", gender="Woman", topics=["Skincare & beauty", "Food & drink"]
)
TARGET = dict(city=" lagos ", age="25–34", gender="Woman", topic="Skincare & beauty")


class PanelTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.node = NodeFixture()
        self.db = Studies(Path(self.tmp.name), self.node)
        self.save("me")
        self.save("a")

    def tearDown(self):
        self.db.db.close()
        self.db.guard.close()
        self.tmp.cleanup()

    def new(self, goal=1, prior="", paid=False):
        self.ident = self.db.new(
            "business",
            dict(
                title="Secret brand",
                offer="Secret offer",
                audience="",
                goal=goal,
                image=base64.b64encode(bytes.fromhex("ffd8ffffd9")).decode(),
                action="Shop now",
                paid=paid,
                prior=prior,
                target=TARGET,
            ),
            "me",
        )["id"]
        return self.ident

    def save(self, member, **kwargs):
        return self.db.panel(member, "save", dict(PROFILE, **kwargs))

    def feed(self, member="a", guest=False):
        return self.db.panel(member, "read", {}, guest)

    def claim(self, member="a", key=None):
        key = key or self.feed(member)["offers"][0]["key"]
        return self.db.panel(member, "claim", dict(key=key))["invite"]

    def play(self, token, act, member="a", body=None):
        return self.db.play(token, "session", act, body or {}, member)

    def answer(self, tok):
        self.play(tok, "start")
        with patch("studies.time.time", return_value=time.time() + 6):
            self.play(tok, "finish")
        return self.play(tok, "submit", body=ANSWER)

    def test_criteria_and_owner_exclusion(self):
        self.new()
        for n, kw in enumerate(
            [dict(age="35–44"), dict(gender=""), dict(city="York"), dict(topics=[])]
        ):
            self.save(str(n), **kw)
            self.assertEqual(self.feed(str(n))["offers"], [])
        self.assertEqual(self.feed("me")["offers"], [])
        self.assertEqual(self.db.reach("business", "me", dict(target=TARGET))["available"], 1)
        self.assertEqual(set(self.feed()["offers"][0]), {"key", "paid"})
        self.assertRaises(Problem, self.db.study, "business", self.ident, "seat", {})
        self.assertRaises(Problem, self.save, "a", age="17")
        self.assertRaises(Problem, self.save, "a", topics=["Other"])

    def test_claim_rechecks_match_and_binds_identity(self):
        self.new()
        key = self.feed()["offers"][0]["key"]
        self.save("b")
        self.assertRaises(Problem, self.claim, "b", key)
        self.save("a", city="York")
        self.assertRaises(Problem, self.claim, "a", key)
        self.save("a")
        tok = self.claim()
        self.assertEqual(self.feed()["reserved"]["invite"], tok)
        self.assertNotIn("invite", self.db.study("business", self.ident)["jobs"][0])
        self.assertRaises(Problem, self.play, tok, "read", "b")
        self.assertRaises(Problem, self.save, "a")
        self.assertRaises(Problem, self.db.panel, "a", "leave", {})

    def test_parallel_claims(self):
        self.new(2)
        members = ["a", "b", "c", "d", "e"]
        keys = {m: self.save(m)["offers"][0]["key"] for m in members}

        def claim(m):
            try:
                return int(bool(self.claim(m, keys[m])))
            except Problem:
                return 0

        with ThreadPoolExecutor(5) as pool:
            self.assertEqual(sum(pool.map(claim, members)), 2)
        self.assertEqual(self.db.study("business", self.ident)["active"], 2)
        self.assertEqual(self.node.sent, 0)

    def test_decline_reopens_only_for_fresh_profiles(self):
        self.new()
        self.save("b")
        tok = self.claim()
        self.assertFalse(self.feed("b")["offers"])
        self.play(tok, "decline")
        self.assertFalse(self.feed()["offers"])
        self.assertTrue(self.feed("b")["offers"])
        self.assertEqual(self.node.sent, 0)

    def test_timeout_no_replay_and_expiry(self):
        self.new()
        self.save("b")
        tok = self.claim()
        with patch("panel.time.time", return_value=time.time() + 700):
            self.assertTrue(self.feed("b")["offers"])
            self.assertEqual(self.play(tok, "read")["state"], "expired")
        with patch("panel.time.time", return_value=time.time() + 31 * 86400):
            self.assertTrue(self.feed("b")["expired"])
            self.assertFalse(self.feed("b")["offers"])
            self.assertEqual(self.db.reach("business", "me", dict(target=TARGET))["available"], 0)

    def test_history_and_revision(self):
        self.new()
        t = self.claim()
        self.answer(t)
        self.play(t, "submit", body=ANSWER)
        self.assertEqual(len(self.feed()["history"]), 1)
        self.save("b")
        self.assertFalse(self.feed("b")["offers"])
        self.new(prior=self.ident)
        self.assertFalse(self.feed()["offers"])
        self.assertTrue(self.feed("b")["offers"])
        self.assertIsNone(self.db.panel("a", "leave", {})["profile"])
        self.assertEqual(self.feed(), {"profile": None})
        self.assertFalse(self.save("a")["offers"])

    def test_funded_claims_reuse_local_worker(self):
        self.new(2, paid=True)
        self.assertFalse(self.feed(guest=True)["offers"])
        self.save("b")
        t = self.claim()
        self.assertFalse(self.feed("b")["offers"])
        self.assertRaises(Problem, self.db.play, t, "session", "read", {}, "a", True)
        self.db.tick()
        self.db.tick()
        self.assertEqual(self.play(t, "read")["state"], "held")
        self.answer(t)
        self.db.tick()
        self.db.tick()
        self.assertTrue(self.feed()["history"][0]["paid"])
        self.assertEqual(self.node.sent, 1)
        self.assertTrue(self.feed("b")["offers"])

    def test_wifi_rejects_public_and_wildcard_addresses(self):
        for addr in ["0.0.0.0", "127.0.0.1", "::", "203.0.113.4", "8.8.8.8", "169.254.0.1"]:
            self.assertRaises(ValueError, wifi_address, addr)
        self.assertEqual(wifi_address("192.168.1.10"), "192.168.1.10")

    def test_recruitment_sources(self):
        self.new(2)

        def sources():
            return self.db.study("business", self.ident)["sources"]

        self.db.study("business", self.ident, "source", {"name": "A"})
        code = sources()[0]["code"]
        self.assertRaises(Problem, self.db.study, "business", self.ident, "source", {"name": "a"})
        self.assertRaises(Problem, self.save, "b", source="unrecognized")
        self.save("a", source=code)  # Updating an existing account cannot claim referral credit.
        self.assertEqual(sources()[0]["joined"], 0)
        self.save("b", source=code, city="Toronto")
        self.assertEqual(sources()[0]["joined"], 1)
        self.assertEqual(sources()[0]["matched"], 0)
        self.save("b", city="Lagos")
        self.assertEqual(sources()[0]["matched"], 1)
        self.db.panel("b", "leave", {})
        self.assertEqual(sources()[0]["joined"], 0)
        self.db.study("business", self.ident, "delete")
        self.assertRaises(Problem, self.save, "b", source=code)


if __name__ == "__main__":
    unittest.main()

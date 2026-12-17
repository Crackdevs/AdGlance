"""Local unit tests. FNN is a deterministic boundary here, never in the app."""

import base64
import hashlib
import tempfile
import time
import unittest
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
from unittest.mock import patch
from fiber import SHANNONS, Unavailable
from jobs import Problem
from studies import Studies


class NodeFixture:
    """Deterministic boundary for tests only. App code always uses two live FNN nodes."""

    connected, identity, capacity, note = True, "devnet", 20 * SHANNONS, ""
    sent = releases = cancels = 0
    throw_on_send = False
    hide_balances = False

    def balances(self):
        if self.hide_balances:
            raise Unavailable("Not confirmed.")
        shift = self.releases * SHANNONS
        return dict(editor=self.capacity - shift, reviewer=shift)

    def invoice(self, key, amount):
        self.key = key
        return "fibdexample"

    def send(self, key, invoice):
        self.sent += 1
        self.status = ("Inflight", "Received", 0)
        if self.throw_on_send:
            raise Unavailable("Lost response")

    def observe(self, key):
        assert key == self.key
        return self.status

    def cancel(self, key):
        self.cancels += 1
        self.status = ("Failed", "Cancelled", 0)

    def release(self, key, preimage):
        assert "0x" + hashlib.sha256(bytes.fromhex(preimage[2:])).hexdigest() == self.key == key
        self.releases += 1
        self.status = ("Success", "Paid", 0)


ANSWER = {"recall": "First box of soda 20% off", "action": "Shop now", "confusion": ""}


class Tests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.node = NodeFixture()
        self.db = Studies(Path(self.tmp.name), self.node)

    def tearDown(self):
        self.db.db.close()
        self.db.guard.close()
        self.tmp.cleanup()

    def new(self, paid=False, goal=1):
        self.ident = self.db.new(
            "owner",
            dict(
                title="Test",
                offer="First order discount",
                audience="Shoppers",
                goal=goal,
                image=base64.b64encode(bytes.fromhex("ffd8ffffd9")).decode(),
                action="Shop now",
                paid=paid,
                prior="",
            ),
        )["id"]
        return self.ident

    def study(self, action=None, **kwargs):
        return self.db.study("owner", self.ident, action, kwargs)

    def invite(self, paid=False):
        self.new(paid)
        self.study("seat")
        if paid:
            self.db.tick()
            self.db.tick()
        self.token = self.study()["jobs"][0]["invite"]
        return self.play("read")

    def play(self, action, body=None):
        return self.db.play(self.token, "a", action, body or {})

    def watch(self):
        self.play("start")
        with patch("studies.time.time", return_value=time.time() + 6):
            self.play("finish")

    def test_privacy(self):
        j = self.invite()
        self.assertEqual(set(j), {"state", "stage", "network", "expiresAt"})
        self.assertRaises(Problem, self.db.play, self.token, "b", "read", {})
        self.assertRaises(Problem, self.db.photo, "b", self.ident)
        self.assertRaises(Problem, self.db.study, "b", self.ident)
        self.assertEqual(self.db.mine("b")["studies"], [])

    def test_time_and_replay(self):
        self.invite()
        self.assertRaises(Problem, self.play, "submit", ANSWER)
        self.play("start")
        self.assertRaises(Problem, self.play, "start")
        self.assertRaises(Problem, self.play, "finish")
        self.assertRaises(Problem, self.play, "submit", ANSWER)

    def test_local_response_limit_and_grade(self):
        self.invite()
        self.watch()
        for _ in range(2):
            self.assertEqual(self.play("submit", ANSWER)["state"], "returned")
        self.assertRaises(Problem, self.play, "submit", dict(ANSWER, recall="New"))
        self.assertRaises(Problem, self.study, "seat")
        job = self.study()["jobs"][0]
        self.assertEqual(job["amount"], 0)
        self.assertEqual(self.node.sent, 0)
        self.study("grade", job=job["id"], grade="partial")
        self.assertEqual(self.study()["jobs"][0]["grade"], "partial")
        self.study("delete")
        self.assertRaises(Problem, self.study)

    def test_single_open_seat(self):
        self.new(goal=3)

        def attempt(i):
            try:
                self.study("seat")
                return 1
            except Problem:
                return 0

        with ThreadPoolExecutor(4) as pool:
            self.assertEqual(sum(pool.map(attempt, range(5))), 1)

    def test_decline_and_refill(self):
        self.invite()
        self.play("decline")
        self.study("seat")
        self.assertEqual(len(self.study()["jobs"]), 2)
        self.assertEqual(self.db.mine("owner")["studies"][0]["count"], 0)

    def test_no_silent_payment_fallback(self):
        self.node.connected = False
        self.assertRaises(Problem, self.new, True)

    def test_station_private_and_bounded(self):
        self.new(goal=2)
        self.token = self.study("seat", station=True)["invite"]
        self.play("read")
        self.watch()
        first = self.play("submit", ANSWER)
        self.assertTrue(first["nextAllowed"])
        nxt = self.play("next")
        self.assertRaises(Problem, self.play, "next")
        self.token = nxt["invite"]
        self.assertNotIn("recall", self.play("read"))
        self.watch()
        self.assertFalse(self.play("submit", ANSWER)["nextAllowed"])
        self.assertRaises(Problem, self.play, "next")
        self.assertEqual(self.node.sent, 0)

    def test_station_cannot_reserve_rewards(self):
        self.new(paid=True)
        self.assertRaises(Problem, self.study, "seat", station=True)
        self.assertEqual(self.node.sent, 0)

    def test_reward_for_forgotten_offer(self):
        self.invite(True)
        self.watch()
        for _ in range(2):
            self.play("submit", dict(ANSWER, recall="I don’t remember", action="Other / not sure"))
        self.assertNotIn("recall", self.study()["jobs"][0])
        self.db.tick()
        self.node.hide_balances = True
        self.db.tick()
        self.assertNotIn("recall", self.study()["jobs"][0])
        self.node.hide_balances = False
        self.db.tick()
        j = self.study()["jobs"][0]
        self.assertEqual((self.node.sent, self.node.releases, j["state"]), (1, 1, "paid"))
        self.assertEqual(j["reviewerAfter"] - j["reviewerBefore"], SHANNONS)
        self.assertEqual(j["editorBefore"] - j["editorAfter"], SHANNONS)
        self.study("grade", job=j["id"], grade="missed")
        self.db.tick()
        self.assertEqual(self.node.releases, 1)

    def test_paid_decline(self):
        self.invite(True)
        self.play("decline")
        self.db.tick()
        self.db.tick()
        j = self.study()["jobs"][0]
        self.assertEqual(j["state"], "cancelled")
        for role in ("reviewer", "editor"):
            self.assertEqual(j[role + "After"], j[role + "Before"])

    def test_expiry(self):
        self.invite(True)
        with patch("studies.time.time", return_value=time.time() + 670):
            self.db.tick()
            self.db.tick()
        self.assertEqual(self.study()["jobs"][0]["state"], "expired")
        self.assertEqual(self.node.releases, 0)

    def test_single_send_after_transport_error(self):
        self.node.throw_on_send = True
        self.invite(True)
        self.assertEqual(self.node.sent, 1)
        self.assertEqual(self.study()["jobs"][0]["state"], "held")


if __name__ == "__main__":
    unittest.main()

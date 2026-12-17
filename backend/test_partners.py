"""Partner privacy, attribution, isolation and interrupted-settlement tests. No network."""

import base64
import json
import tempfile
import time
import unittest
from pathlib import Path
from unittest.mock import patch
from studies import Studies
from jobs import Problem
from fiber import Unavailable, SHANNONS
from shares import AMOUNTS, ROLES
from test_panel import PROFILE, TARGET
from test_jobs import ANSWER
from partner_lab import TOPIC, execute_partner
from html import escape


class Boundary:
    connected = participant_mode = True

    def poll(self):
        return True

    receivers = {"A": "a", "B": "b", "C": "c"}
    service_receivers = {"D": "d", "E": "e"}

    def __init__(self):
        self.sent = []
        self.lost = False
        self.failed = set()
        self.bad = False

    def rpc(self, n, cmd, body=None):
        if cmd == "node_info":
            return dict(pubkey="XYABCDE"[n])
        if cmd == "send_payment":
            key = body["invoice"]
            self.sent.append(key)
            if self.lost:
                raise Unavailable("Lost acknowledgement")
            return dict(payment_hash=key)
        key = body["payment_hash"]
        if cmd == "get_payment":
            return dict(
                payment_hash=key, fee="0x0", status="Failed" if key in self.failed else "Success"
            )
        assert cmd == "get_invoice" and n >= 2
        return dict(status="Open" if key in self.failed else "Paid")

    def pair(self, f, info, n):
        if n == 1:
            return dict(sender=SHANNONS, receiver=0, channel="control")
        channel = "abcde"[n - 2]
        amt = AMOUNTS[max(0, n - 4)] * sum(
            k.startswith(channel) and k not in self.failed for k in self.sent
        )
        return dict(sender=5 * SHANNONS - amt, receiver=0 if self.bad else amt, channel=channel)


class PartnerTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.node = Boundary()
        self.open()
        self.card = self.db.placements("alice", "publisher", "create", {"name": "Food & Friends"})[
            "placements"
        ][0]
        self.code = self.card["code"]
        self.counter = 0
        self.pairs = patch("shares.paired", self.node.pair)
        self.pairs.start()

    def open(self):
        self.db = Studies(Path(self.temp.name), self.node)
        self.db.partner_lab = True
        self.db.split_routes = lambda: (
            self.node,
            {n: self.node.rpc(n, "node_info") for n in range(7)},
        )
        self.db.share_invoice = self.invoice

    def invoice(self, f, info, index, used, receiver):
        self.counter += 1
        key = "abcde"[receiver - 2] + str(self.counter)
        return dict(
            receiver=receiver,
            role=ROLES[index],
            amount=AMOUNTS[index],
            channel=key[0],
            payee=key[0].upper(),
            phase="reserved",
            paymentHash=key,
            address=key,
            invoiceEnd=time.time() + 3600,
            attempt=1,
        )

    def close(self):
        self.db.db.close()
        self.db.guard.close()

    def tearDown(self):
        self.pairs.stop()
        self.close()
        self.temp.cleanup()

    def launch(self, paid=True, **options):
        s = dict(
            automatic=True,
            partners=True,
            paid=paid,
            goal=1,
            offer="Secret offer",
            title="Secret ad",
            action="Shop now",
            prior="",
            target=TARGET,
            audience="",
            image=base64.b64encode(bytes.fromhex("ffd8ffffd9")).decode(),
        )
        self.id = self.db.new("brand", {**s, **options}, "host")["id"]

    def signup(self, member="reader", **data):
        return self.db.panel(
            member,
            "save",
            {**PROFILE, "fiber": True, "publisher": self.code, "partnerConsent": True, **data},
        )

    def report(self):
        return self.db.placements("alice", "publisher")["placements"][0]

    def campaign(self):
        return self.db.study("brand", self.id)

    def play(self, action, data=None):
        return self.db.play(self.token, "browser", action, data or {}, "reader")

    def claim(self):
        self.launch()
        self.ticket = self.signup()["offers"][0]["key"]
        self.token = self.db.panel("reader", "claim", {"key": self.ticket})["invite"]

    def submit(self):
        self.claim()
        self.play("start")
        with patch("studies.time.time", return_value=time.time() + 6):
            self.play("finish")
        self.play("submit", ANSWER)

    def test_consent_source_and_isolation(self):
        self.assertRaises(Problem, self.signup, partnerConsent=False)
        self.assertRaises(Problem, self.signup, publisher="nope")
        self.assertRaises(Problem, self.signup, "publisher")
        self.signup()
        self.assertRaises(Problem, self.signup)
        self.assertEqual(self.report()["joined"], 1)
        self.assertFalse(self.db.placements("bob", "browser")["placements"])
        self.assertRaises(
            Problem,
            self.db.placements,
            "bob",
            "browser",
            "switch",
            dict(code=self.code, active=False),
        )
        self.assertRaises(
            Problem, self.db.placements, "alice", "publisher", "create", {"name": "FOOD & Friends"}
        )
        self.db.panel("reader", "leave", {})
        self.assertFalse(self.db.partner_map())

    def test_blind_card_and_matching(self):
        self.launch()
        card = self.db.partner_card(self.code, None).decode()
        self.assertIn("Skincare &amp; beauty", card)
        for field in ("Secret", "Lagos", "Woman", "<script", self.id):
            self.assertNotIn(field, card)
        self.assertNotIn(
            "Skincare", self.db.partner_card(self.code, "https://example.com").decode()
        )
        self.assertFalse(self.db.panel("organic", "save", dict(PROFILE, fiber=True))["offers"])
        self.assertFalse(self.signup("other", city="Montreal")["offers"])
        self.assertFalse(self.signup("host")["offers"])
        self.assertTrue(self.signup()["offers"][0]["partner"])
        self.assertEqual(self.campaign()["available"], 1)

    def test_pause_blocks_signup_and_matching(self):
        self.launch()
        self.signup()
        self.db.placements("alice", "publisher", "switch", dict(code=self.code, active=False))
        self.assertNotIn("<a ", self.db.partner_card(self.code, None).decode())
        self.assertFalse(self.db.panel("reader", "read", {})["offers"])
        self.assertRaises(Problem, self.signup, "new")
        self.db.placements("alice", "publisher", "switch", dict(code=self.code, active=True))
        self.assertTrue(self.signup("new")["offers"])

    def test_food_placement_in_live_walkthrough(self):
        self.launch(target=dict(TARGET, topic=TOPIC))
        self.assertIn(escape(TOPIC).encode(), self.db.partner_card(self.code, None))
        self.assertTrue(self.signup()["offers"][0]["partner"])

    def test_complete_lab_including_declined_first_job(self):
        with (
            patch("partner_lab.verify", return_value=self.db.split_routes()),
            patch("partner_lab.paired", self.node.pair),
            patch("shares.Shares.share_invoice", self.invoice),
            patch("shares.Shares.split_routes", return_value=self.db.split_routes()),
        ):
            result = execute_partner(
                Path(self.temp.name) / "lab",
                base64.b64encode(bytes.fromhex("ffd8ffffd9")).decode(),
                lambda _: None,
            )
        self.assertEqual([p["amount"] for p in result["receipts"]], list(AMOUNTS) * 3)
        self.assertEqual(result["joined"], 4)
        self.assertEqual(result["completed"], 3)
        self.assertEqual(len(self.node.sent), 9)
        self.assertEqual(result["participantDispatchGroups"], 1)
        self.assertEqual((result["declineAmount"], result["replayAmount"]), (0, 0))

    def test_explicit_private_lab_only(self):
        self.assertRaises(Problem, self.launch, goal=4)
        self.assertRaises(Problem, self.launch, automatic=False)
        self.db.partner_lab = False
        self.assertRaises(Problem, self.launch)
        self.launch(False, goal=25)
        self.assertTrue(self.signup(fiber=False)["offers"])
        self.assertFalse(self.node.sent)

    def test_exclusive_reservation_and_decline(self):
        self.claim()
        self.assertEqual(self.db.free_routes(self.db.rows()), 2)
        self.assertFalse(self.signup("extra")["offers"])
        self.play("decline")
        self.db.tick()
        self.assertEqual(self.db.free_routes(self.db.rows()), 3)
        self.assertEqual(self.report()["earned"], 0)
        self.assertFalse(self.node.sent)

    def test_two_readers_queued_across_restart(self):
        self.launch(goal=2)
        for member in ("one", "two"):
            offer = self.signup(member)["offers"][0]
            token = self.db.panel(member, "claim", {"key": offer["key"]})["invite"]

            def play(action, body=None):
                return self.db.play(token, member, action, body or {}, member)

            play("start")
            with patch("studies.time.time", return_value=time.time() + 6):
                play("finish")
            play("submit", ANSWER)
        self.assertFalse(self.signup("third")["offers"])
        for _ in range(3):
            self.db.tick()
        self.assertCountEqual(self.node.sent[:2], ["a1", "b4"])
        self.assertEqual(len(self.node.sent), 3)
        self.assertTrue(self.node.sent[2].startswith("d"))
        self.close()
        self.open()
        for _ in range(12):
            self.db.tick()
        self.assertCountEqual(self.node.sent, ["a1", "b4", "d2", "d5", "e3", "e6"])
        self.assertEqual(self.report()["earned"], 2 * AMOUNTS[1])

    def test_reader_not_reused_after_payment(self):
        self.launch(goal=3)
        for member in ("one", "two", "three"):
            offer = self.signup(member)["offers"][0]
            token = self.db.panel(member, "claim", {"key": offer["key"]})["invite"]

            def play(action, body=None):
                return self.db.play(token, member, action, body or {}, member)

            play("start")
            with patch("studies.time.time", return_value=time.time() + 6):
                play("finish")
            play("submit", ANSWER)
            for _ in range(7):
                self.db.tick()
        self.assertEqual(self.node.sent[::3], ["a1", "b4", "c7"])
        self.assertFalse(self.signup("four")["offers"])
        self.assertEqual(self.campaign()["delivery"]["paid"], 3)

    def test_separate_statements_on_one_shared_publisher_channel(self):
        self.launch(goal=3)
        other = self.db.placements("bob", "editor", "create", {"name": "Another publisher"})[
            "placements"
        ][0]
        for member, code in (("one", self.code), ("two", other["code"]), ("three", self.code)):
            offer = self.signup(member, publisher=code)["offers"][0]
            token = self.db.panel(member, "claim", {"key": offer["key"]})["invite"]

            def play(action, body=None):
                return self.db.play(token, member, action, body or {}, member)

            play("start")
            with patch("studies.time.time", return_value=time.time() + 6):
                play("finish")
            play("submit", ANSWER)
        for _ in range(3):
            self.db.tick()
        self.assertEqual(len(self.node.sent), 4)
        # An inconsistent receiver balance locks this channel.
        self.node.bad = True
        for _ in range(3):
            self.db.tick()
        self.assertEqual(len(self.node.sent), 4)
        self.assertEqual(self.report()["earned"], 0)
        self.node.bad = False
        for _ in range(14):
            self.db.tick()
        a, b = self.report(), self.db.placements("bob", "editor")["placements"][0]
        self.assertEqual((a["earned"], b["earned"]), (40000000, 20000000))
        self.assertEqual((a["completed"], b["completed"]), (2, 1))
        self.assertEqual(len({r["reference"] for r in a["receipts"] + b["receipts"]}), 3)
        self.assertEqual(len(self.node.sent), 9)

    def test_timeout(self):
        self.claim()
        with patch("jobs.time.time", return_value=time.time() + 700):
            self.db.tick()
        self.assertEqual(self.play("read")["state"], "expired")
        self.assertFalse(self.node.sent)

    def test_lost_ack_restart_mismatch_and_duplicate(self):
        self.submit()
        self.node.lost = True
        self.db.tick()
        self.close()
        self.open()
        self.node.lost = False
        self.node.bad = True
        for _ in range(3):
            self.db.tick()
        self.assertEqual(len(self.node.sent), 1)
        self.assertNotIn("recall", self.campaign()["jobs"][0])
        self.assertFalse(self.report()["earned"])
        self.node.bad = False
        for _ in range(3):
            self.db.tick()
        self.assertEqual(self.report()["earned"], AMOUNTS[1])
        self.assertTrue(self.play("read")["participantPaid"])
        self.assertNotIn("recall", self.campaign()["jobs"][0])
        self.close()
        self.open()
        for _ in range(4):
            self.db.tick()
        self.assertEqual(self.play("submit", ANSWER)["state"], "paid")
        self.db.tick()
        self.assertEqual(len(set(self.node.sent)), 3)
        self.assertEqual(len(self.node.sent), 3)
        self.assertEqual(len(self.report()["receipts"]), 1)
        for field in ("address", "paymentHash", "payee", "publisher", ANSWER["recall"]):
            self.assertNotIn(field, json.dumps(self.report()))
        self.assertEqual(self.campaign()["jobs"][0]["recall"], ANSWER["recall"])
        self.db.panel("reader", "leave", {})
        self.assertEqual(self.report()["joined"], 0)
        self.assertEqual(self.report()["earned"], AMOUNTS[1])

    def test_only_failed_share_replaced(self):
        self.submit()
        self.node.failed.add("d2")
        for _ in range(12):
            self.db.tick()
        self.assertEqual(self.node.sent, ["a1", "d2", "d4", "e3"])
        self.assertEqual(self.report()["earned"], AMOUNTS[1])
        self.assertEqual(self.campaign()["delivery"]["paid"], 1)


if __name__ == "__main__":
    unittest.main()

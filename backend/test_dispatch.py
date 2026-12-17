"""In-process tests only. No real users, invoices, transfers, or browser credentials."""

import base64
import hashlib
import time
import tempfile
import unittest
import threading
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from unittest.mock import patch

from fiber import SHANNONS, Unavailable
from studies import Studies
from jobs import Problem
from test_panel import PROFILE, TARGET
from test_jobs import ANSWER

ADDR = "fibd" + "a" * 54
PAYEE = "02" + "7" * 64


class Boundary:
    participant_mode = True
    connected = True
    state = "Success"
    fail = False
    wrong = False
    amount = SHANNONS
    token = False
    short = False

    def __init__(self):
        self.sends = []
        self.receivers = {PAYEE: "direct"}

    def rpc(self, i, method, data):
        assert i == 0
        if method == "get_payment":
            return dict(status=self.state, payment_hash=data["payment_hash"], fee="0x0")
        key = "0x" + hashlib.sha256(data["invoice"].encode()).hexdigest()
        if method == "parse_invoice":
            attrs = [
                dict(payee_public_key=PAYEE),
                dict(expiry_time="0x1" if self.short else "0xe10"),
            ]
            if self.token:
                attrs.append(dict(udt_script="asset"))
            return dict(
                invoice=dict(
                    amount=hex(self.amount),
                    currency="Fibd",
                    signature="test",
                    data=dict(
                        payment_hash=key, attrs=attrs, timestamp=hex(int(time.time() * 1000))
                    ),
                )
            )
        assert method == "send_payment" and data["max_fee_amount"] == "0x0"
        if not data["dry_run"]:
            self.sends.append(key)
            if self.fail:
                raise Unavailable("Response lost.")
        return dict(payment_hash=key, fee="0x0")

    def recipient_balances(self, payee, channel):
        assert payee == PAYEE and channel == "direct"
        moved = SHANNONS if self.state == "Success" and self.sends else 0
        return dict(editor=5 * SHANNONS - moved, reviewer=0 if self.wrong else moved)


class Campaigns(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.node = Boundary()
        self.db = Studies(Path(self.tmp.name), self.node)

    def tearDown(self):
        self.close()
        self.tmp.cleanup()

    def close(self):
        self.db.db.close()
        self.db.guard.close()

    def restart(self):
        self.close()
        self.db = Studies(Path(self.tmp.name), self.node)

    def launch(self, paid=False, goal=1, prior=""):
        data = dict(
            automatic=True,
            title="Brand",
            offer="Private target",
            audience="",
            goal=goal,
            target=TARGET,
            image=base64.b64encode(bytes.fromhex("ffd8ffffd9")).decode(),
            action="Shop now",
            paid=paid,
            prior=prior,
        )
        self.ident = self.db.new("owner", data, "host")["id"]

    def join(self, m="one", **extra):
        return self.db.panel(m, "save", {**PROFILE, "fiber": True, **extra})

    def feed(self, m="one"):
        return self.db.panel(m, "read", {})

    def brief(self):
        return self.db.study("owner", self.ident)

    def act(self, action="claim", m="one", invoice=ADDR):
        r = self.feed(m)["offers"][0]
        return self.db.panel(m, action, dict(key=r["key"], invoice=invoice))

    def take(self):
        self.join()
        self.launch(True)
        self.inv = self.act()["invite"]

    def play(self, op, data=None):
        return self.db.play(self.inv, "browser", op, data or {}, "one")

    def submit(self):
        self.play("start")
        with patch("studies.time.time", return_value=time.time() + 7):
            self.play("finish")
        self.play("submit", ANSWER)

    def test_automatic_prelaunch_and_no_links(self):
        self.join("host")
        self.join()
        self.join("elsewhere", city="Other")
        self.launch()
        r = self.brief()
        self.assertNotIn("sources", r)
        self.assertEqual(r["delivery"]["sent"], 1)
        self.assertEqual(self.feed("host")["offers"], [])
        self.assertEqual(self.feed("elsewhere")["offers"], [])
        ticket = self.feed()["offers"][0]
        self.assertEqual(set(ticket), {"key", "paid", "automatic", "until", "personal"})
        self.assertRaises(Problem, self.db.panel, "elsewhere", "claim", {"key": ticket["key"]})
        self.assertRaises(Problem, self.db.study, "owner", self.ident, "source", {"name": "manual"})
        for _ in range(3):
            self.act("opened")
        self.restart()
        self.assertEqual(self.feed()["offers"][0]["key"], ticket["key"])
        self.assertEqual(self.brief()["delivery"]["opened"], 1)
        self.assertEqual(self.db.operations("different")["sent"], 0)

    def test_pass_replacement_then_close(self):
        self.join()
        self.launch()
        self.join("two")
        self.assertFalse(self.feed("two")["offers"])
        self.act("skip")
        self.assertEqual(len(self.feed("two")["offers"]), 1)
        self.assertFalse(self.feed()["offers"])
        self.assertEqual(self.brief()["delivery"]["skipped"], 1)
        self.db.study("owner", self.ident, "close", {})
        self.assertFalse(self.feed("two")["offers"])

    def test_timeout_rotates_to_waiting_member(self):
        self.join()
        self.launch()
        self.join("two")
        with patch("dispatch.time.time", return_value=time.time() + 901):
            self.db.tick()
            self.assertEqual(self.brief()["delivery"]["expired"], 1)
            self.assertEqual(len(self.feed("two")["offers"]), 1)
            self.assertFalse(self.feed()["offers"])

    def test_enrol_later_or_change_profile(self):
        self.launch()
        self.assertEqual(self.brief()["delivery"]["status"], "waiting")
        self.join()
        self.assertTrue(self.feed()["offers"])
        self.join("two")
        self.join(city="Berlin")
        self.assertFalse(self.feed()["offers"])
        self.assertTrue(self.feed("two")["offers"])

    def test_one_seat_no_concurrent_duplicates(self):
        self.join()
        self.launch()
        key = self.feed()["offers"][0]["key"]

        def attempt(_):
            try:
                self.db.panel("one", "claim", {"key": key})
                return 1
            except Problem:
                return 0

        with ThreadPoolExecutor(4) as pool:
            self.assertEqual(sum(pool.map(attempt, range(4))), 1)
        self.assertEqual(self.brief()["active"], 1)

    def test_no_fallback_or_invitations_without_routes(self):
        self.node.connected = False
        self.join()
        self.launch(True)
        self.assertFalse(self.feed()["offers"])
        self.assertEqual(self.brief()["delivery"]["status"], "offline")
        self.node.connected = True
        self.node.receivers = {}
        self.assertFalse(self.feed()["offers"])
        self.join("two", fiber=False)
        self.node.receivers = {PAYEE: "direct"}
        self.assertTrue(self.feed()["offers"][0]["personal"])
        self.assertFalse(self.feed("two")["offers"])

    def test_reject_bad_invoice_asset_amount_and_expiry(self):
        self.join()
        self.launch(True)
        for invalid in ("fibb" + "x" * 50, "fibt" + "x" * 50, None):
            self.assertRaises(Problem, self.act, invoice=invalid)
        for field, value in (("amount", 3), ("short", True), ("token", True)):
            before = getattr(self.node, field)
            setattr(self.node, field, value)
            self.assertRaises(Problem, self.act)
            setattr(self.node, field, before)
        self.assertEqual(self.node.sends, [])
        self.assertEqual(self.brief()["active"], 0)

    def test_no_transfer_for_decline_or_replay(self):
        self.take()
        self.play("decline")
        self.db.tick()
        self.join("two")
        self.assertRaises(Problem, self.act, m="two")
        self.assertEqual(self.node.sends, [])
        self.assertEqual(self.brief()["delivery"]["paid"], 0)

    def test_channel_exclusion_and_overlapping_sends(self):
        other = "03" + "8" * 64
        self.node.receivers[other] = "second"
        original = self.node.rpc
        barrier = threading.Barrier(2, timeout=4)

        def rpc(i, method, data):
            if method == "send_payment" and not data["dry_run"]:
                barrier.wait()
            response = original(i, method, data)
            if method == "parse_invoice" and data["invoice"].endswith("bb"):
                response["invoice"]["data"]["attrs"][0]["payee_public_key"] = other
            return response

        self.node.rpc = rpc
        self.node.recipient_balances = lambda who, channel: dict(editor=5 * SHANNONS, reviewer=0)
        self.join()
        self.join("two")
        self.launch(True, 2)
        first = self.act()["invite"]
        self.assertRaises(Problem, self.act, m="two", invoice=ADDR + "c")
        second = self.act(m="two", invoice=ADDR + "bb")["invite"]
        self.assertEqual(self.brief()["active"], 2)
        for member, token in [("one", first), ("two", second)]:
            self.db.play(token, "browser", "start", {}, member)
            with patch("studies.time.time", return_value=time.time() + 7):
                self.db.play(token, "browser", "finish", {}, member)
            self.db.play(token, "browser", "submit", ANSWER, member)
        self.db.tick()
        self.assertEqual(len(set(self.node.sends)), 2)
        self.assertEqual(len({r["wave"] for r in self.db.rows()}), 1)
        self.restart()
        self.db.tick()
        self.assertEqual(len(self.node.sends), 2)
        self.assertEqual(self.brief()["delivery"]["paid"], 0)

    def test_lost_send_and_restart_never_resends(self):
        self.take()
        self.submit()
        self.assertEqual(self.node.sends, [])
        self.node.fail = True
        self.db.tick()
        self.restart()
        self.play("submit", ANSWER)
        self.node.wrong = True
        self.db.tick()
        job = self.brief()["jobs"][0]
        self.assertNotIn("recall", job)
        self.assertNotIn("address", job)
        self.assertNotIn("paymentHash", job)
        self.assertEqual(job["state"], "checking")
        self.node.wrong = False
        self.db.tick()
        self.db.tick()
        self.assertEqual(self.brief()["delivery"]["paid"], 1)
        self.assertEqual(self.play("read")["state"], "paid")
        self.assertEqual(len(self.node.sends), 1)

    def test_retry_only_after_verified_failure(self):
        self.node.state = "Failed"
        self.take()
        self.submit()
        self.db.tick()
        self.assertRaises(Problem, self.play, "replace", {"invoice": ADDR + "b"})
        self.db.tick()
        self.assertTrue(self.play("read")["retry"])
        self.assertRaises(Problem, self.play, "replace", {"invoice": ADDR})
        self.play("replace", {"invoice": ADDR + "b"})
        self.db.tick()
        self.node.state = "Success"
        self.db.tick()
        self.assertEqual(self.brief()["delivery"]["paid"], 1)
        self.assertEqual(len(set(self.node.sends)), 2)


if __name__ == "__main__":
    unittest.main()

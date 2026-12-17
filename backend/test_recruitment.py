"""Check the isolated directory against a local loopback test upstream."""

import base64
import http.client
from http.cookies import SimpleCookie
import json
import tempfile
import threading
import time
import unittest
from pathlib import Path
from unittest.mock import Mock, patch
import xml.etree.ElementTree as xml
from server import Server, Handler
from fiber import Fiber
from studies import Studies
from recruitment import https_origin
from test_panel import PROFILE, TARGET
from test_jobs import ANSWER

ORIGIN = "https://pilot.example"


class ClientDisconnect(unittest.TestCase):
    def test_cancelled_request_does_not_send_a_second_response(self):
        for error in (BrokenPipeError, ConnectionResetError, ConnectionAbortedError):
            with self.subTest(error=error):
                handler = Mock()
                handler.route.side_effect = error
                Handler.request_handler(handler)
                handler.route.assert_called_once_with()
                handler.reply.assert_not_called()


class Recruitment(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.db = Studies(Path(self.tmp.name), Fiber(False))
        self.server = Server(("127.0.0.1", 0), Handler)
        self.server.panel_origin = https_origin(ORIGIN)
        self.server.jobs = self.db
        self.db.directory_enabled = True
        self.cookies = {}
        threading.Thread(target=self.server.serve_forever, daemon=True).start()

    def tearDown(self):
        self.server.shutdown()
        self.server.server_close()
        self.db.db.close()
        self.db.guard.close()
        self.tmp.cleanup()

    def call(self, path, body=None, status=200, extra=None):
        client = http.client.HTTPConnection("127.0.0.1", self.server.server_port, timeout=4)
        headers = {
            "Host": "pilot.example",
            "Origin": ORIGIN,
            "X-Forwarded-Proto": "https",
            "Cookie": "; ".join(k + "=" + v for k, v in self.cookies.items()),
            "Content-Type": "application/json",
        }
        headers.update(extra or {})
        client.request(
            "POST" if body is not None else "GET",
            path,
            None if body is None else json.dumps(body),
            headers,
        )
        res = client.getresponse()
        raw = res.read()
        client.close()
        self.assertEqual(res.status, status)
        for key, value in res.getheaders():
            if key.lower() == "set-cookie":
                self.assertTrue("Secure" in value and "HttpOnly" in value)
                self.cookies.update({k: v.value for k, v in SimpleCookie(value).items()})
        return raw if path.endswith(".rss") else json.loads(raw)

    def launch(self, paid=False, goal=1):
        ident = self.db.new(
            "owner",
            dict(
                automatic=True,
                title="Secret ad",
                offer="Secret 50% discount",
                audience="",
                goal=goal,
                target=TARGET,
                image=base64.b64encode(bytes.fromhex("ffd8ffffd9")).decode(),
                action="Shop now",
                paid=paid,
                prior="",
            ),
            "host",
        )["id"]
        return ident

    def join(self, **fields):
        return self.call(
            "/api/panel/save", dict(PROFILE, **{"via": "community", "consent": True, **fields})
        )

    def test_https_owner_boundary(self):
        self.assertFalse(self.call("/api/status")["owner"])
        for path in ("/api/studies", "/api/studies/operations", "/api/join"):
            self.call(path, status=403)
        self.call("/api/status", status=403, extra={"Host": "localhost"})
        self.call("/api/demo", dict(size=1000, batch=25), 403)
        self.call("/community-card", status=404)
        self.call("/api/status", status=403, extra={"X-Forwarded-Proto": "http"})
        self.call("/api/panel/save", {}, 403, {"Origin": "https://other.example"})
        self.call("/api/panel/save", dict(PROFILE), 400)
        self.call("/api/panel/save", dict(PROFILE, consent=True, via="unverified-partner"), 400)
        self.assertFalse(self.db._members())

    def test_partial_goal_keeps_directory_open(self):
        self.launch(goal=2)
        first = self.join()
        self.assertEqual(len(first["offers"]), 1)
        self.assertEqual(len(self.call("/openings.json")["studies"]), 1)
        self.cookies = {}
        second = self.join()
        self.assertFalse(self.call("/openings.json")["studies"])
        self.call("/api/panel/skip", dict(key=second["offers"][0]["key"]))
        self.assertEqual(len(self.call("/openings.json")["studies"]), 1)

    def test_private_and_offline_campaigns_hidden(self):
        self.db.directory_enabled = False
        old = self.launch()
        self.db.directory_enabled = True
        queued = self.launch(True)
        self.assertEqual(self.call("/openings.json")["studies"], [])
        self.assertFalse(self.join(fiber=True)["offers"])
        for ident in (old, queued):
            self.assertEqual(self.db.study("owner", ident)["delivery"]["sent"], 0)

    def test_source_persists_and_opt_out(self):
        self.join()
        self.join(via="meetup")
        groups = self.db.operations("owner")["channels"]
        self.assertEqual(len(groups), 1)
        self.assertEqual(groups[0]["source"], "Community")
        self.assertEqual(groups[0]["settled"], 0)
        self.call("/api/panel/leave", {})
        self.assertEqual(self.db.operations("owner")["channels"], [])

    def test_listing_to_response_with_no_owner_action(self):
        ident = self.launch()
        listing = self.call("/openings.json")
        feed = xml.fromstring(self.call("/openings.rss"))
        self.assertEqual(len(feed.findall("channel/item")), 1)
        self.assertEqual(listing["studies"][0]["category"], TARGET["topic"])
        for private in (ident, "Secret", "Lagos", "Woman", "25–34", "50%"):
            self.assertNotIn(private, json.dumps(listing, ensure_ascii=False))
        self.assertFalse(self.join(city="Paris")["offers"])
        self.assertEqual(len(self.call("/openings.json")["studies"]), 1)
        self.cookies = {}
        hit = self.join()
        self.assertEqual(len(hit["offers"]), 1)
        self.assertFalse(self.call("/openings.json")["studies"])
        claim = self.call("/api/panel/claim", {"key": hit["offers"][0]["key"]})

        def play(path, body):
            return self.call(
                "/api/play/" + path, body, extra={"Authorization": "Bearer " + claim["invite"]}
            )

        self.assertIn("image", play("start", {}))
        with patch("studies.time.time", return_value=time.time() + 6):
            play("finish", {})
        self.assertEqual(play("submit", ANSWER)["state"], "returned")
        self.assertEqual(self.db.operations("owner")["channels"][0]["completed"], 1)
        self.assertFalse(self.call("/openings.json")["studies"])


if __name__ == "__main__":
    unittest.main()

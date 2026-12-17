"""Unpaid marketplace on two loopback ports in separate Chromium contexts. No real phone or network."""

import json
import os
import sys
import secrets
import tempfile
import threading
import traceback
from datetime import datetime, timezone
from pathlib import Path
from playwright.sync_api import sync_playwright, expect

root = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(root / "backend"))
from server import Server, Handler
from studies import Studies
from fiber import Fiber

out = Path(sys.argv[1]).resolve()
out.mkdir(parents=True, exist_ok=True)
report = {
    "pass": False,
    "mode": "Scripted local panel. Guest listener tested on loopback only.",
    "payments": 0,
}


def run(browser, origin, phone, code):
    errors = []
    blocked = []

    def page(w, h):
        ctx = browser.new_context(viewport=dict(width=w, height=h), service_workers="block")

        def route(r):
            if r.request.url.startswith((origin + "/", phone + "/", "data:", "blob:")):
                return r.continue_()
            blocked.append(True)
            r.abort()

        ctx.route("**/*", route)
        p = ctx.new_page()
        p.set_default_timeout(10000)
        p.on("pageerror", lambda e: errors.append(type(e).__name__))
        return p

    def check(page, key):
        page.evaluate("document.fonts.ready")
        page.wait_for_timeout(120)
        page.screenshot(path=out / (key + ".png"), full_page=True, animations="disabled")
        assert page.evaluate("document.documentElement.scrollWidth<=innerWidth")

    def btn(p, n):
        return p.get_by_role("button", name=n, exact=True)

    def join(p, city):
        p.get_by_label("City", exact=False).fill(city)
        p.get_by_label("Age group").select_option(label="25–34")
        btn(p, "Food & drink").click()
        p.get_by_role("checkbox", name="I’m 18", exact=False).check()
        btn(p, "Join the panel").click()
        btn(p, "Edit profile").wait_for()

    report["stage"] = "Opt in before launch"
    guest = page(375, 810)
    guest.goto(origin + "/#panel")
    btn(guest, "Join the panel").wait_for()
    check(guest, "profile375")
    guest.set_viewport_size({"width": 1320, "height": 900})
    check(guest, "profile")
    join(guest, "Lagos")
    guest.context.grant_permissions([], origin=origin)
    btn(guest, "Enable alerts").click()
    expect(guest.locator(".inbox-notice")).to_contain_text("Your inbox still works")
    expect(guest.locator(".blank")).to_contain_text("No matches")
    mobile = page(390, 810)
    mobile.goto(phone + "/#panel")
    expect(mobile.get_by_role("alert")).to_contain_text("private panel link")
    mobile.goto(phone + "/#join/" + code)
    join(mobile, "York")
    assert mobile.context.request.get(phone + "/api/studies").status == 403
    expect(mobile.locator("header")).not_to_contain_text("New campaign")
    report["stage"] = "Queue paid campaign offline"
    owner = page(1320, 900)
    owner.goto(origin + "/#new")
    owner.get_by_role("button", name="Use the sample ad").click()
    owner.locator(".drop img").wait_for()
    owner.get_by_label("City").fill("Lagos")
    owner.get_by_label("Response goal", exact=False).fill("1")
    expect(owner.locator(".reach strong")).to_have_text("0")
    check(owner, "setup-market")
    btn(owner, "Launch campaign").click()
    expect(owner.locator(".invite")).to_contain_text("Waiting for Fiber")
    expect(owner.locator(".pipeline b")).to_have_text(["0", "0", "0", "0", "0"])
    expect(guest.locator(".blank")).to_contain_text("No matches")
    report["stage"] = "Launch without links"
    owner.goto(origin + "/#new")
    owner.get_by_role("button", name="Use the sample ad").click()
    owner.locator(".drop img").wait_for()
    owner.get_by_label("City").fill("Lagos")
    owner.get_by_label("Response goal", exact=False).fill("1")
    btn(owner, "Unpaid pilot").click()
    expect(owner.locator(".reach strong")).to_have_text("1")
    btn(owner, "Launch campaign").click()
    expect(owner.locator(".invite")).to_contain_text("Invitations sent")
    expect(owner.get_by_text("Copy panel link")).to_have_count(0)
    btn(guest, "Reserve my place").wait_for()
    expect(guest.locator(".inbox-notice")).to_contain_text("1 invitation")
    expect(guest.locator("body")).not_to_contain_text("Pippa")
    expect(owner.locator(".pipeline b")).to_have_text(["0", "1", "1", "0", "0"])
    check(owner, "market-report")
    check(guest, "matches")
    expect(mobile.locator(".blank")).to_contain_text("No matches")
    btn(mobile, "Edit profile").click()
    mobile.get_by_label("City", exact=False).fill("Lagos")
    mobile.get_by_role("checkbox").check()
    btn(mobile, "Save profile").click()
    expect(mobile.locator(".blank")).to_contain_text("No matches")
    report["stage"] = "Reserve, resume and decline"
    btn(guest, "Reserve my place").click()
    btn(guest, "Show the ad").wait_for()
    guest.goto(origin + "/#panel")
    guest.get_by_role("link", name="Resume test").click()
    expect(owner.locator(".pipeline b")).to_have_text(["1", "1", "1", "1", "0"])
    btn(guest, "Decline test").click()
    guest.get_by_role("link", name="Back to my tests").click()
    expect(guest.locator(".blank")).to_contain_text("No matches")
    btn(mobile, "Reserve my place").wait_for()
    check(mobile, "matches390")
    report["stage"] = "Mobile session"

    btn(mobile, "Reserve my place").click()
    btn(mobile, "Show the ad").click()
    mobile.get_by_label("What was being offered?").fill("20% off strawberry soda")
    btn(mobile, "Continue").click()
    btn(mobile, "Shop now").click()
    btn(mobile, "Submit response").click()
    expect(mobile.locator(".task")).to_contain_text("Thank you")
    mobile.get_by_role("link", name="Back to my tests").click()
    expect(mobile.locator(".record")).to_contain_text("Unpaid")
    check(mobile, "after390")
    report["stage"] = "Scoring and opt-out"
    btn(owner, "Clear").click()
    expect(owner.locator(".scores strong")).to_have_text(["100%"] * 3)
    expect(owner.locator(".invite")).to_contain_text("finished")
    expect(owner.locator(".pipeline b")).to_have_text(["0", "2", "2", "0", "1"])
    owner.get_by_role("link", name="Operations", exact=True).click()
    expect(owner.locator(".ops-summary strong")).to_have_text(["2", "2", "1", "0"])
    check(owner, "operations")
    owner.set_viewport_size({"width": 360, "height": 780})
    check(owner, "operations360")
    guest.on("dialog", lambda dialog: dialog.accept())
    btn(guest, "Edit profile").click()
    btn(guest, "Leave panel").click()
    btn(guest, "Join the panel").wait_for()
    assert not errors and not blocked
    report.update(
        {
            "pass": True,
            "checkedUtc": datetime.now(timezone.utc).isoformat(),
            "browser": browser.version,
            "checks": [
                "zero supply",
                "self-reported matching",
                "profile edit",
                "no advance brief",
                "active match counts",
                "guest link required",
                "guest owner access denied",
                "mobile layout",
                "reservation cap",
                "resume",
                "decline and replacement",
                "timed participant response",
                "completion history",
                "graded results",
                "opt out",
                "pre-enrolled panel",
                "launch without links",
                "paid campaigns wait offline",
                "alerts refused",
                "inbox arrival",
                "automatic replacement",
                "owner operations",
            ],
            "externalRequests": 0,
            "browserErrors": 0,
        }
    )
    report.pop("stage")


try:
    with (
        tempfile.TemporaryDirectory() as tmp,
        Server(("127.0.0.1", 0), Handler) as host,
        Server(("127.0.0.1", 0), Handler) as guest,
    ):
        host.jobs = guest.jobs = Studies(Path(tmp), Fiber(False))
        guest.panel_code = secrets.token_urlsafe(32)
        host.panel_url = "http://127.0.0.1:" + str(guest.server_port) + "/#join/" + guest.panel_code
        for server in (host, guest):
            threading.Thread(target=server.serve_forever, daemon=True).start()
        try:
            with sync_playwright() as pw:
                browser = pw.chromium.launch(
                    executable_path=os.environ.get("ADGLANCE_CHROMIUM") or None
                )
                try:
                    run(
                        browser,
                        "http://127.0.0.1:" + str(host.server_port),
                        "http://127.0.0.1:" + str(guest.server_port),
                        guest.panel_code,
                    )
                finally:
                    browser.close()
        finally:
            host.shutdown()
            guest.shutdown()
            host.jobs.db.close()
            host.jobs.guard.close()
except Exception as e:
    report.update(
        type=type(e).__name__,
        lines=[f.lineno for f in traceback.extract_tb(e.__traceback__) if f.filename == __file__],
    )
print(json.dumps(report, indent=2))
(out / "market.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf8")
sys.exit(0 if report["pass"] else 1)

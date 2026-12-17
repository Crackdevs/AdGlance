"""Temporary isolated browser workflow, synthetic text only. No nodes or private material in reports."""

import csv
import io
import json
import os
import sys
import tempfile
import threading
import time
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
report = {"pass": False, "mode": "unpaid local browser tests", "paymentAttempts": 0}


def run(browser, origin):
    errors = []
    blocked = []
    routes = []

    def page(w=1366, h=860):
        ctx = browser.new_context(viewport={"width": w, "height": h}, service_workers="block")

        def route(r):
            u = r.request.url
            if u.startswith((origin + "/", "data:", "blob:")) and not u.endswith("/fund"):
                if r.request.method == "POST":
                    routes.append(u.split("/")[-1])
                return r.continue_()
            blocked.append(True)
            r.abort()

        ctx.route("**/*", route)
        p = ctx.new_page()
        p.set_default_timeout(9000)
        p.on("pageerror", lambda e: errors.append(type(e).__name__))
        return p

    p = page()

    def shot(key, tab=p):
        tab.evaluate("document.fonts.ready")
        tab.wait_for_timeout(150)
        tab.screenshot(path=out / (key + ".png"), animations="disabled")

    def size(w, h):
        p.set_viewport_size({"width": w, "height": h})
        p.wait_for_timeout(100)
        assert p.evaluate("document.documentElement.scrollWidth") <= w

    def btn(n, tab=p):
        return tab.get_by_role("button", name=n, exact=True)

    def link(n, tab=p):
        return tab.get_by_role("link", name=n, exact=True)

    def visit(route, sel):
        p.goto(origin + "/#" + route)
        p.locator(sel).first.wait_for()

    report["stage"] = "Home"
    visit("home", ".poster img")
    shot("home")
    for w, h in [(320, 690), (375, 812), (768, 955), (820, 720), (1280, 720)]:
        size(w, h)
        if w in (375, 1280, 820):
            shot("home" + str(w))
    btn("More").click()
    link("Pricing").click()
    expect(p.locator(".calc")).to_contain_text("91 tests")
    shot("pricing")
    p.get_by_label("Price per test").fill("20")
    expect(p.locator(".calc")).to_contain_text("higher price")
    btn("More").click()
    link("Why Nervos").click()
    expect(p.locator(".tag")).to_contain_text("offline")
    shot("fiber")
    report["stage"] = "Practice"
    visit("sample", ".task")
    btn("Show the ad").click()
    p.locator(".viewer img").wait_for()
    p.locator(".viewer img").wait_for(state="detached")
    p.get_by_label("I don’t remember the offer").check()
    btn("Continue").click()
    btn("Book now").click()
    btn("See my result").click()
    expect(p.locator(".task")).to_contain_text("You picked")
    link("Test my ad").click()
    report["stage"] = "Create test"
    p.get_by_role("button", name="Use the sample ad").click()
    p.locator(".drop img").wait_for()
    expect(btn("1 test CKB · Fiber")).to_have_attribute("aria-pressed", "true")
    p.get_by_label("Response goal", exact=False).fill("2")
    shot("setup")
    size(375, 810)
    shot("new375")
    size(1366, 900)
    btn("Direct invitations").click()
    expect(btn("1 test CKB each")).to_be_disabled()
    btn("Create test").click()
    btn("Create invitation").wait_for()
    shot("empty")

    def invite(width):
        btn("Create invitation").click()
        url = link("Open participant").get_attribute("href")
        assert url.startswith(origin + "/#take/")
        other = page(width, 810)
        other.goto(url)
        btn("Show the ad", other).wait_for()
        return other, url

    report["stage"] = "Decline"
    guest, url = invite(400)
    btn("Decline test", guest).click()
    expect(guest.locator(".task")).to_contain_text("Test closed")
    guest.context.close()
    report["stage"] = "First response"
    guest, url = invite(390)
    shot("guest", guest)
    second = page()
    second.goto(url)
    expect(second.get_by_role("alert")).to_contain_text("another browser")
    second.context.close()
    btn("Show the ad", guest).click()
    guest.locator(".viewer img").wait_for()
    start = time.monotonic()
    guest.locator(".viewer").wait_for(state="detached")
    seconds = round(time.monotonic() - start, 2)
    assert 4.6 < seconds < 6.7
    guest.get_by_label("What was being offered?").fill("20% off your first soda box.")
    shot("answer", guest)
    btn("Continue", guest).click()
    btn("Shop now", guest).click()
    btn("Submit response", guest).click()
    expect(guest.locator(".task")).to_contain_text("Thank you")
    guest.context.close()
    btn("Clear").click()
    expect(btn("Clear")).to_have_attribute("aria-pressed", "true")
    report["stage"] = "Second response"
    guest, url = invite(1000)
    btn("Show the ad", guest).click()
    guest.get_by_label("I don’t remember the offer").check()
    btn("Continue", guest).click()
    btn("Other / not sure", guest).click()
    guest.get_by_label("Anything confusing?", exact=False).fill("The headline was all I saw.")
    btn("Submit response", guest).click()
    expect(guest.locator(".task")).to_contain_text("Thank you")
    guest.context.close()
    expect(btn("Missed")).to_have_count(2)
    btn("Missed").last.click()
    expect(btn("Missed").last).to_have_attribute("aria-pressed", "true")
    report["stage"] = "Score and export"
    p.reload()
    expect(p.locator(".scores strong")).to_have_text(["50%", "50%", "50%"])
    expect(p.locator(".invite")).to_contain_text("finished")
    shot("report")
    size(360, 760)
    shot("report360")
    size(1280, 890)
    with p.expect_download() as download:
        btn("CSV").click()
    raw = download.value.path().read_text(encoding="utf8")
    assert (
        len(list(csv.reader(io.StringIO(raw)))) == 3
        and "I don’t remember" in raw
        and "#take" not in raw
    )
    p.emulate_media(media="print")
    assert not p.locator(".invite").is_visible()
    p.pdf(
        path=out / "test-print.pdf",
        format="A4",
        margin={"top": "12mm", "left": "12mm", "right": "12mm", "bottom": "12mm"},
    )
    p.emulate_media(media="screen")
    report["stage"] = "Revision and custom upload"
    link("Test a revision").click()
    expect(p.get_by_label("Test name")).to_have_value("Pippa spring campaign · V2")
    p.get_by_label("Ad image").set_input_files(root / "web/bike.png")
    p.locator(".drop img").wait_for()
    btn("Create test").click()
    expect(p.locator(".study .note").filter(has_text="Earlier test")).to_contain_text("2 responses")
    expect(p.locator(".scores")).to_have_count(0)
    link("My tests").first.click()
    expect(p.locator(".item")).to_have_count(2)
    shot("list")
    btn("Finished").click()
    expect(p.locator(".item")).to_have_count(1)
    report["stage"] = "Supervised test station"
    btn("Open").click()
    p.locator(".item").click()
    btn("Set up a test station").click()
    url = link("Open station").get_attribute("href")
    station = page(390, 810)
    station.goto(url)
    for turn in range(2):
        btn("Show the ad", station).click()
        station.get_by_label("What was being offered?").fill("A daily bike rental")
        btn("Continue", station).click()
        btn("Book now", station).click()
        btn("Submit response", station).click()
        expect(station.locator(".task")).to_contain_text("Thank you")
        if not turn:
            btn("Next participant", station).click()
            btn("Show the ad", station).wait_for()
            expect(station.locator("body")).not_to_contain_text("A daily bike rental")
    expect(btn("Next participant", station)).to_have_count(0)
    station.context.close()
    expect(p.locator(".sub")).to_contain_text("2 of 2")
    p.on("dialog", lambda dialog: dialog.accept())
    btn("Delete test").click()
    expect(p.locator(".item")).to_have_count(1)
    assert not errors and not blocked
    report.update(
        {
            "pass": True,
            "testedAtUtc": datetime.now(timezone.utc).isoformat(),
            "browser": browser.version,
            "observedSeconds": seconds,
            "checks": [
                "responsive home",
                "pricing sensitivity",
                "Fiber offline",
                "practice",
                "template test",
                "single claim",
                "decline and refill",
                "timed view",
                "two independent responses",
                "honest miss",
                "graded report 50/50",
                "reload",
                "CSV",
                "print layout",
                "custom image upload",
                "revision",
                "dashboard filter",
                "two-person station",
                "station response cap",
                "delete unpaid study",
            ],
            "browserErrors": len(errors),
            "externalRequests": len(blocked),
        }
    )
    report.pop("stage")


try:
    with tempfile.TemporaryDirectory() as tmp, Server(("127.0.0.1", 0), Handler) as server:
        server.jobs = Studies(Path(tmp), Fiber(False))
        threading.Thread(target=server.serve_forever, daemon=True).start()
        try:
            with sync_playwright() as pw:
                browser = pw.chromium.launch(
                    executable_path=os.environ.get("ADGLANCE_CHROMIUM") or None
                )
                try:
                    run(browser, "http://127.0.0.1:" + str(server.server_port))
                finally:
                    browser.close()
        finally:
            server.shutdown()
            server.jobs.db.close()
            server.jobs.guard.close()
except Exception as e:
    report.update(
        type=type(e).__name__,
        lines=[f.lineno for f in traceback.extract_tb(e.__traceback__) if f.filename == __file__],
    )
print(json.dumps(report, indent=2))
(out / "checks.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf8")
sys.exit(0 if report["pass"] else 1)

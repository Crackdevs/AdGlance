"""Fresh owner, participant and returning owner. No payment services or customer data."""

from pathlib import Path
from datetime import datetime, timezone
import json
import os
import sys
import tempfile
import threading
import time
import traceback

from playwright.sync_api import expect, sync_playwright

root = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(root / "backend"))
from server import Handler, Server
from studies import Studies
from fiber import Fiber

out = Path(sys.argv[1]).resolve()
out.mkdir(parents=True, exist_ok=True)
report = {"pass": False, "mode": "isolated unpaid Chrome", "checks": []}
widths = [(1440, 960), (1024, 820), (390, 844), (360, 800)]


def exercise(browser, origin):
    errors, writes, external = [], [], []

    def page():
        context = browser.new_context(service_workers="block", reduced_motion="reduce")

        def request(r):
            url = r.request.url
            if url.startswith((origin + "/", "blob:", "data:")) and not url.endswith("/fund"):
                if r.request.method == "POST":
                    writes.append(url.rsplit("/", 1)[-1])
                return r.continue_()
            external.append(True)
            r.abort()

        context.route("**/*", request)
        tab = context.new_page()
        tab.set_default_timeout(14000)
        tab.on("pageerror", lambda e: errors.append(type(e).__name__))
        return tab

    p = page()

    def shot(name, size, tab=p):
        w, h = size
        tab.set_viewport_size(dict(width=w, height=h))
        tab.evaluate("document.fonts.ready")
        tab.wait_for_timeout(130)
        assert tab.evaluate("document.documentElement.scrollWidth") <= w, name
        tab.screenshot(path=out / f"{name}-{w}.png", animations="disabled", full_page=True)

    def button(name, tab=p):
        return tab.get_by_role("button", name=name, exact=True)

    def link(name, tab=p):
        return tab.get_by_role("link", name=name, exact=True)

    def stage(name):
        report["stage"] = name
        print(name, flush=True)

    stage("Entry and review")
    p.goto(origin + "/#home")
    p.locator(".example").wait_for()
    expect(p).to_have_title("Five-second ad tests · AdGlance")
    assert p.request.get(origin + "/share.png").ok and p.request.get(origin + "/mark.svg").ok
    assert p.locator('meta[property="og:image"]').get_attribute("content") == "./share.png"
    split = ["0.70", "0.20", "0.10", "1.00"]
    for size in widths:
        shot("Home", size)
        nav = button("Toggle menu" if size[0] < 900 else "More")
        nav.focus()
        nav.press("Enter")
        expect(link("Pricing")).to_be_visible()
        p.keyboard.press("Escape")
        expect(nav).to_be_focused()
        expect(link("Pricing")).to_be_hidden()
        expect(p.locator(".allocations dd")).to_have_text(split)
        button("Clear").click()
        expect(p.locator(".reason")).to_contain_text("both")
        button("Partial").click()
        expect(p.locator(".allocations dd")).to_have_text(split)
        button("Declined").click()
        expect(p.locator(".reason")).to_contain_text("1.00 test CKB less")
        expect(p.locator(".allocations dd")).to_have_text(["0.00"] * 4)
        expect(p.locator(".grading")).to_have_count(0)
        if size[0] in (1440, 360):
            shot("Declined", size)
        button("Submitted").click()
        expect(button("Partial")).to_have_attribute("aria-pressed", "true")
        button("Reset example").click()
        expect(button("Missed")).to_have_attribute("aria-pressed", "true")
    report["checks"].extend(
        [
            "four widths",
            "menu keyboard and Escape",
            "asset availability",
            "score-independent share amounts",
            "decline zero",
            "example reset",
        ]
    )
    stage("Practice interruption and result")
    link("Try a 5-second test").click()
    button("Show the ad").wait_for()
    shot("Sample", widths[-1])
    button("Show the ad").click()
    p.locator(".viewer img").wait_for()
    p.evaluate("""() => {
        Object.defineProperty(document, 'hidden', {value:true,configurable:true});
        document.dispatchEvent(new Event('visibilitychange'));
        delete document.hidden;
    }""")
    expect(p.locator(".task")).to_contain_text("Viewing interrupted")
    button("Start over").click()
    button("Show the ad").click()
    p.locator(".viewer img").wait_for()
    start = time.monotonic()
    p.get_by_label("What was being offered?").wait_for()
    report["secondsObserved"] = round(time.monotonic() - start, 2)
    assert 4.5 < report["secondsObserved"] < 7
    p.get_by_label("What was being offered?").fill("A bike rental for $12")
    button("Continue").click()
    button("Book now").click()
    button("Edit my answer").click()
    expect(p.get_by_label("What was being offered?")).to_have_value("A bike rental for $12")
    button("Continue").click()
    button("See my result").click()
    expect(p.locator(".task")).to_contain_text("You picked the intended next step")
    shot("Result", widths[2])
    assert not writes
    report["checks"].extend(
        [
            "scripted visibilitychange interruption",
            "practice retry",
            "edit preserved",
            "practice has zero writes",
        ]
    )
    stage("Create and recover")
    link("Test my ad").click()
    p.get_by_label("Ad image").set_input_files(
        dict(name="bad.png", mimeType="image/png", buffer=b"invalid")
    )
    expect(p.get_by_role("alert")).to_contain_text("Unable to read")
    p.get_by_role("button", name="Use the sample ad").click()
    p.locator(".drop img").wait_for()
    p.get_by_label("Response goal").fill("1")
    button("Direct invitations").click()
    for size in (widths[0], widths[-1]):
        shot("New", size)
    title = "Pippa " + "A" * 74
    p.get_by_label("Test name").fill(title)
    p.route("**/api/studies", lambda r: r.abort(), times=1)
    button("Create test").click()
    expect(p.get_by_role("alert")).to_contain_text("reach AdGlance")
    expect(p.get_by_label("Test name")).to_have_value(title)
    expect(p.locator(".drop img")).to_be_visible()
    button("Create test").click()
    button("Create invitation").wait_for()
    assert p.evaluate("document.documentElement.scrollWidth <= innerWidth")
    assert p.locator(".scores").count() == 0
    report["checks"].extend(
        ["bad upload", "failed create preserves draft", "80-character name", "no empty score chart"]
    )
    stage("Invitation refresh")

    def invite():
        button("Create invitation").click()
        href = link("Open participant").get_attribute("href")
        assert href.startswith(origin + "/#take/")
        other = page()
        other.goto(href)
        button("Show the ad", other).click()
        other.locator(".viewer").wait_for()
        return other

    guest = invite()
    guest.reload()
    expect(guest.locator(".task")).to_contain_text("Viewing interrupted")
    button("Decline test", guest).click()
    expect(guest.locator(".task")).to_contain_text("Test closed")
    guest.context.close()
    stage("Failure, safe resubmission and reload")
    guest = invite()
    guest.get_by_label("What was being offered?").fill("A strawberry drink.")
    button("Continue", guest).click()
    button("Shop now", guest).click()
    guest.get_by_label("Anything confusing?").fill("Was there a discount?")

    def lose_reply(route):
        response = route.fetch()
        assert response.ok
        route.abort()

    guest.route("**/api/play/submit", lose_reply, times=1)
    button("Submit response", guest).click()
    expect(guest.get_by_role("alert")).to_contain_text("reach AdGlance")
    expect(guest.get_by_label("Anything confusing?")).to_have_value("Was there a discount?")
    button("Submit response", guest).click()
    expect(guest.locator(".task")).to_contain_text("Thank you")
    guest.reload()
    expect(guest.locator(".task")).to_contain_text("Thank you")
    guest.context.close()
    p.bring_to_front()
    expect(p.locator(".reply")).to_have_count(1, timeout=13000)
    button("Missed").click()
    expect(button("Missed")).to_have_attribute("aria-pressed", "true")
    p.reload()
    expect(p.locator(".scores strong")).to_have_text(["0%", "100%", "0%"])
    link("My tests").first.click()
    expect(p.locator("a.item")).to_have_count(1)
    p.locator("a.item").click()
    expect(p.locator(".reply")).to_have_count(1)
    expect(button("Missed")).to_have_attribute("aria-pressed", "true")
    for size in widths:
        shot("Long-name", size)
    report["checks"].extend(
        [
            "refresh stops real invitation",
            "decline and refill",
            "lost response after server commit",
            "retry and refresh one answer",
            "score persists on return",
        ]
    )
    stage("Disconnection and missing link")
    p.goto(origin + "/#take")
    expect(p.locator("h1")).to_have_text("Incomplete invitation")
    p.route("**/api/status", lambda r: r.abort())
    p.goto(origin + "/")
    p.reload()
    expect(p.locator("h1")).to_have_text("Connection unavailable")
    link("Try a 5-second test").click()
    button("Show the ad").wait_for()
    report["checks"].extend(
        ["missing invite recovery", "practice with status endpoint unavailable"]
    )
    assert not errors and not external
    report.update(browserErrors=0, externalRequests=0, widths=[s[0] for s in widths])


def main():
    with tempfile.TemporaryDirectory() as folder, Server(("127.0.0.1", 0), Handler) as server:
        server.jobs = Studies(Path(folder), Fiber())
        threading.Thread(target=server.serve_forever, daemon=True).start()
        try:
            with sync_playwright() as pw:
                browser = pw.chromium.launch(
                    executable_path=os.environ.get("ADGLANCE_CHROMIUM") or None
                )
                report["browser"] = browser.version
                try:
                    exercise(browser, "http://127.0.0.1:" + str(server.server_port))
                finally:
                    browser.close()
        finally:
            server.shutdown()
            server.jobs.db.close()
            server.jobs.guard.close()


if __name__ == "__main__":
    try:
        main()
        report["pass"] = True
        report.pop("stage")
    except Exception as exc:
        report["error"] = type(exc).__name__
        report["lines"] = [
            f.lineno for f in traceback.extract_tb(exc.__traceback__) if f.filename == __file__
        ]
    report["utc"] = datetime.now(timezone.utc).isoformat()
    result = json.dumps(report, indent=2)
    (out / "review-checks.json").write_text(result + "\n", encoding="utf8")
    print(result)
    sys.exit(0 if report["pass"] else 1)

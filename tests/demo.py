"""Run the isolated benchmark from the local AdGlance browser interface."""

from datetime import datetime, timezone
import json
import os
import sys
import traceback
from pathlib import Path
from playwright.sync_api import sync_playwright, expect

out = Path(sys.argv[1]).resolve()
out.mkdir(parents=True, exist_ok=True)
origin = "http://127.0.0.1:8767"
report = {"pass": False, "runs": [], "mode": "Local browser, synthetic data only."}


def run(browser):
    ctx = browser.new_context(viewport=dict(width=1330, height=920), service_workers="block")
    errors = []
    blocked = []

    def route(r):
        if r.request.url.startswith((origin + "/", "blob:", "data:")):
            return r.continue_()
        blocked.append(True)
        r.abort()

    ctx.route("**/*", route)
    p = ctx.new_page()
    p.set_default_timeout(19000)

    def click(name):
        p.get_by_role("button", name=name, exact=True).click()

    def shot(key):
        p.evaluate("document.fonts.ready")
        p.screenshot(path=out / (key + ".png"), full_page=True, animations="disabled")
        assert p.evaluate("document.documentElement.scrollWidth<=innerWidth")

    def operations():
        r = ctx.request.get(origin + "/api/studies/operations", max_redirects=0).json()
        return [r[k] for k in ("members", "sent", "done", "paid")]

    before = operations()
    p.on("pageerror", lambda e: errors.append(type(e).__name__))
    p.goto(origin + "/#operations")
    p.get_by_role("button", name="More", exact=True).click()
    p.get_by_role("link", name="Scale demo", exact=True).click()
    expect(p.locator(".lab")).to_be_visible()
    for count, batch, coverage in [(100, 25, 15), (1000, 100, 75), (10000, 500, 75)]:
        choices = p.locator("fieldset")
        for i, x in enumerate((count, batch)):
            choices.nth(i).get_by_role("button", name=f"{x:,}", exact=True).click()
        click("Run demo")
        expect(p.locator(".bench-data aside strong")).to_have_text(
            f"{coverage} / 75", timeout=18000
        )
        expect(p.locator(".faults span")).to_have_count(6)
        expect(p.locator(".vm-box strong")).to_have_text(f"{batch} records")
        with p.expect_download() as dl:
            click("Save results")
        data = json.loads(dl.value.path().read_text(encoding="utf8"))
        assert data["matching"]["size"] == count and data["verifier"]["records"] == batch
        assert data["matching"]["transfers"] == data["verifier"]["transfers"] == 0
        assert data["matching"]["synthetic"] and data["verifier"]["synthetic"]
        report["runs"].append(data)
    shot("bench")
    p.locator("summary").click()
    for w in (1024, 820, 375, 320):
        p.set_viewport_size(dict(width=w, height=820))
        shot("bench" + str(w))
    assert operations() == before
    assert not errors and not blocked
    report.update(
        {
            "pass": True,
            "checks": [
                "three panel sizes",
                "three batch sizes",
                "shortfall",
                "replacements",
                "invalid batch details",
                "sanitized results export",
                "desktop layout",
                "mobile layout",
                "dashboard isolation",
            ],
            "checkedUtc": datetime.now(timezone.utc).isoformat(),
            "browser": browser.version,
            "browserErrors": 0,
            "externalRequests": 0,
        }
    )


try:
    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=os.environ.get("ADGLANCE_CHROMIUM") or None)
        try:
            run(browser)
        finally:
            browser.close()
except Exception as e:
    report.update(
        type=type(e).__name__,
        lines=[f.lineno for f in traceback.extract_tb(e.__traceback__) if f.filename == __file__],
    )
print(json.dumps({k: v for k, v in report.items() if k != "runs"}, indent=2))
print(
    [
        (r["mode"], r["matching"]["size"], r["matching"]["matchingMs"], r["verifier"]["cycles"])
        for r in report["runs"]
    ]
)
(out / "demo.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf8")
sys.exit(0 if report["pass"] else 1)

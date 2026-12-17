"""Browser to Fiber split on a dedicated, otherwise idle seven-node devnet.
Use --unpaid for a loopback-only UI test that cannot call any payment service.
"""

import os
import sys
import threading
import tempfile
import json
import traceback
import re
from pathlib import Path
from playwright.sync_api import sync_playwright, expect
from live_panel import browser_env, Server, Handler, Studies, verify, out, btn
from partner_lab import snapshot, audit
from fiber import Fiber
from receiver_lab import Lab

paid = "--unpaid" not in sys.argv
report = dict(
    result="incomplete",
    network="devnet" if paid else "offline",
    scriptedProfiles=True,
    operatorControlled=True,
    checks=[],
)


def step(label):
    report["stage"] = label
    print(label, flush=True)


def exercise(browser, url, db, info):
    errors = []

    def profile(width):
        context = browser.new_context(
            viewport=dict(width=width, height=900), service_workers="block"
        )

        def intercept(r):
            if r.request.url.startswith((url + "/", "blob:", "data:")):
                return r.continue_()
            errors.append("external")
            r.abort()

        context.route("**/*", intercept)
        context.on("page", lambda p: p.on("pageerror", lambda e: errors.append("page error")))
        context.set_default_timeout(22000)
        return context.new_page()

    def fits(p):
        assert p.evaluate("document.documentElement.scrollWidth<=innerWidth")

    def shot(p, name):
        p.evaluate("document.fonts.ready")
        fits(p)
        p.screenshot(path=out / (name + ".png"), full_page=True)

    step("New publisher and privacy")
    publisher = profile(1320)
    publisher.goto(url + "/#partners")
    publisher.get_by_role("link", name="My placements").wait_for()
    shot(publisher, "partners")
    publisher.get_by_role("link", name="My placements").click()
    publisher.get_by_label("Publication or community").fill("The Lunch Club")
    btn(publisher, "Create placement").click()
    card = publisher.frame_locator("iframe")
    expect(card.locator("h1")).to_contain_text("Share")
    src = publisher.locator("iframe").get_attribute("src")
    expect(publisher.locator("textarea")).to_have_value(re.compile(".*partner-card.*"))
    btn(publisher, "Pause placement").click()
    expect(card.locator("h1")).to_have_text("Signups paused")
    btn(publisher, "Resume placement").click()
    expect(card.locator("h1")).to_contain_text("Share")
    shot(publisher, "placement")
    publisher.set_viewport_size(dict(width=375, height=840))
    shot(publisher, "placement-mobile")
    report["checks"].extend(["create", "widget", "pause", "resume", "mobile placement"])
    step("Advertiser starts without an audience")
    owner = profile(1280)
    owner.goto(url + "/#new/partners")
    owner.get_by_role("button", name="Use the sample ad").click()
    owner.locator(".drop img").wait_for()
    expect(owner.get_by_role("checkbox", name="Use the partner network")).to_be_checked()
    expect(owner.locator(".reach strong")).to_have_text("0")
    if paid:
        owner.get_by_label("Response goal", exact=False).fill("4")
        expect(btn(owner, "Launch campaign")).to_be_disabled()
        owner.get_by_label("Response goal", exact=False).fill("3")
        expect(owner.locator(".funding")).to_contain_text("0.70")
    else:
        owner.get_by_label("Response goal", exact=False).fill("3")
    btn(owner, "Launch campaign").click()
    expect(owner.locator(".invite")).to_contain_text("Waiting for matches")
    expect(owner.locator(".dispatch")).to_contain_text("Partner delivery")
    owner.goto(url + "/#partners/manage")
    expect(owner.locator(".empty-placement")).to_be_visible()
    owner.go_back()
    expect(owner.locator(".pipeline")).to_be_visible()
    report["checks"].extend(["no built-in audience", "owner isolation"])
    step("Card discovery, consent and private invitation")
    if paid:
        before = snapshot(db.node, info)
    readers = []
    for i in range(3):
        visitor = profile([375, 390, 1024][i])
        visitor.goto(url + src)
        expect(visitor.locator("h1")).to_contain_text("Food & drink")
        expect(visitor.locator("body")).not_to_contain_text("Pippa")
        shot(visitor, "partner-card")
        with visitor.context.expect_page() as tab:
            visitor.get_by_role("link", name="Join the panel").click()
        p = tab.value
        p.get_by_label("Age group").select_option(label="25–34")
        btn(p, "Food & drink").click()
        if paid:
            p.get_by_role("checkbox", name="Include paid").check()
        p.get_by_role("checkbox", name="I’m 18").check()
        btn(p, "Join the panel").click()
        expect(p.get_by_role("checkbox", name="I agree to credit")).not_to_be_checked()
        p.get_by_role("checkbox", name="I agree to credit").check()
        btn(p, "Join the panel").click()
        btn(p, "Reserve my place").wait_for()
        expect(p.locator("body")).not_to_contain_text("Pippa")
        fits(p)
        if paid:
            expect(p.locator(".offer")).to_contain_text("0.70")
        btn(p, "Reserve my place").click()
        btn(p, "Show the ad").wait_for()
        readers.append(p)
    report["checks"].extend(
        [
            "category without ad",
            "explicit attribution consent",
            "automatic match",
            "blind invitation",
        ]
    )
    with db.lock:
        assert len(db.rows()) == 3
    step("Three reservations before showing the ad")
    for i, p in enumerate(readers):
        p.bring_to_front()
        btn(p, "Show the ad").click()
        p.get_by_label("What was being offered?").fill(
            ["A strawberry drink", "A box of fruit soda", "I only remember the can"][i]
        )
        btn(p, "Continue").click()
        btn(p, "Shop now").click()
        btn(p, "Submit response").click()
    for p in readers:
        expect(p.locator(".task")).to_contain_text("Thank you", timeout=60000)
        if paid:
            expect(p.locator(".task")).to_contain_text("0.70")
    expect(owner.locator(".pipeline b").nth(4)).to_have_text("3", timeout=12000)
    expect(owner.locator(".reply")).to_have_count(3)
    expect(owner.locator(".reply").filter(has_text="A strawberry drink")).to_have_count(1)
    expect(publisher.locator(".reward-stats>div").nth(2).locator("strong")).to_have_text(
        "3", timeout=12000
    )
    expect(publisher.locator("body")).not_to_contain_text("A strawberry drink")
    report["checks"].extend(
        [
            "three concurrent reservations",
            "five-second exposure",
            "three responses released",
            "publisher has no answers",
        ]
    )
    expect(owner.locator(".scores strong")).to_have_text(["100%"])
    shot(owner, "partner-unscored")
    for row in owner.locator(".reply").all():
        miss = btn(row, "Missed")
        miss.click()
        expect(miss).to_have_attribute("aria-pressed", "true")
    owner.reload()
    expect(owner.locator(".scores strong")).to_have_text(["0%", "100%", "0%"])
    report["checks"].append("three misses persist with three matching actions")
    if paid:
        step("Nine paid invoices and independent balance checks")
        after = snapshot(db.node, info)
        with db.lock:
            jobs = db.rows()
        report.update(audit(db, jobs, before, after))
        report["result"] = "incomplete"
        expect(owner.locator(".share-ledger .ledger-row")).to_have_count(9)
        totals = ["2.10", "0.60", "0.30", "3.00"]
        expect(owner.locator(".receipt-summary dd")).to_have_text(totals)
        owner.reload()
        expect(owner.locator(".receipt-summary dd")).to_have_text(totals)
        owner.locator("details:has(.share-ledger) summary").first.click()
        expect(owner.locator("details[open] .ledger-row")).to_have_count(3)
        report["checks"].append("owner totals and receipt detail after reload")
        publisher.get_by_text("Partner statement", exact=False).click()
        with publisher.expect_download() as d:
            btn(publisher, "Save statement").click()
        statement = json.loads(Path(d.value.path()).read_text())
        assert (
            statement["earned"] == 60000000
            and len(statement["receipts"]) == 3
            and "address" not in str(statement)
        )
        report["partnerCredits"] = statement["earned"]
        report["checks"].extend(
            [
                "0.70 participant",
                "0.20 pooled partner",
                "0.10 platform",
                "statement export",
                "control unchanged",
            ]
        )
        shot(owner, "partner-campaign")
        owner.set_viewport_size(dict(width=360, height=800))
        shot(owner, "partner-campaign-mobile")
    else:
        expect(publisher.locator(".reward-stats>div").nth(3)).to_contain_text("0 test CKB")
        report["checks"].append("unpaid has zero credits")
    shot(publisher, "partner-results")
    p.get_by_role("link", name="Back to my tests").click()
    expect(p.locator(".record")).to_contain_text("0.70" if paid else "Unpaid")
    assert not errors
    report.update(result="pass", externalRequests=0, browserErrors=0, profiles=5)
    report.pop("stage", None)


def main():
    step("Verify isolated environment")
    if paid:
        f, info = verify()
        assert f.poll() and len(f.receivers) == 3
        private = Path(os.environ["ADGLANCE_LAB_ROOT"]).resolve().parents[3] / "partner-runs"
        private.mkdir(exist_ok=True)
        folder = Path(tempfile.mkdtemp(dir=private))
    else:
        f, info = Fiber(), None
        folder = Path(tempfile.mkdtemp())
    db = Studies(folder, f)
    with Server(("127.0.0.1", 0), Handler) as service:
        service.jobs = db
        if paid:
            service.lab = Lab(folder / "lab", db)
            threading.Thread(target=db.run, daemon=True).start()
        threading.Thread(target=service.serve_forever, daemon=True).start()
        try:
            with sync_playwright() as pw:
                browser = pw.chromium.launch(
                    executable_path=os.environ.get("ADGLANCE_CHROMIUM") or None, env=browser_env
                )
                try:
                    exercise(browser, "http://127.0.0.1:" + str(service.server_port), db, info)
                finally:
                    browser.close()
        finally:
            service.shutdown()


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        print(
            re.sub(r"https?://\S+|[A-Za-z0-9_-]{24,}", "[private]", str(exc).split("\n")[0])[:160]
        )
        report.update(
            type=type(exc).__name__,
            lines=[
                f.lineno for f in traceback.extract_tb(exc.__traceback__) if f.filename == __file__
            ],
        )
    text = json.dumps(report, indent=2) + "\n"
    print(text, flush=True)
    (out / ("partners-live.json" if paid else "partners-unpaid.json")).write_text(
        text, encoding="utf8"
    )
    sys.exit(0 if report["result"] == "pass" else 1)

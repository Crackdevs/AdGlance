"""One scripted business and three isolated Chrome profiles. Sends disposable devnet CKB.
Run against an otherwise idle, dedicated seven-node lab. Never prints invoices or invitation URLs.
"""

import asyncio
import os
import sys
import json
import time
import traceback
import tempfile
import threading

browser_env = os.environ.copy()
if os.name == "nt" and os.environ.get("ADGLANCE_RUNTIME"):
    lab = os.path.abspath(os.environ["ADGLANCE_RUNTIME"])
    state = os.path.join(lab, "f")
    os.environ.update(
        APPDATA=os.path.join(state, "roam"),
        LOCALAPPDATA=os.path.join(state, "local"),
        HOME=state,
        USERPROFILE=state,
        ADGLANCE_LAB_ROOT=os.path.join(state, "local", "offckb-nodejs", "Data", "devnet"),
        ADGLANCE_OFFCKB_JS=os.path.join(
            lab, "native", "node_modules", "@offckb", "cli", "build", "index.js"
        ),
        NO_COLOR="1",
    )
from pathlib import Path
from playwright.async_api import async_playwright, expect

root = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(root / "backend"))
from channels import verify
from receiver_lab import balances, new_invoice
from fiber import SHANNONS
from jobs import digest, iso
from server import Server, Handler
from studies import Studies

out = Path(sys.argv[1]).resolve()
out.mkdir(parents=True, exist_ok=True)
report = dict(result="blocked", network="devnet", scriptedProfiles=True, operatorControlled=True)


def btn(p, name):
    return p.get_by_role("button", name=name, exact=True)


async def run(browser, origin, db, f, info):
    before = balances(f, info)
    blocked = []
    errors = []

    async def page(w, h):
        ctx = await browser.new_context(viewport=dict(width=w, height=h), service_workers="block")

        async def local(route):
            if route.request.url.startswith((origin + "/", "blob:", "data:")):
                await route.continue_()
            else:
                blocked.append(True)
                await route.abort()

        await ctx.route("**/*", local)
        p = await ctx.new_page()
        p.on("pageerror", lambda err: errors.append(type(err).__name__))
        p.set_default_timeout(30000)
        return p

    report["stage"] = "Opt in three test profiles"
    owner = await page(1320, 900)
    members = [await page(w, 850) for w in [390, 900, 1280]]
    for p in members:
        await p.goto(origin + "/#panel")
        await p.get_by_label("Age group").select_option(label="25–34")
        await btn(p, "Food & drink").click()
        await p.get_by_role("checkbox", name="Include paid").check()
        await p.get_by_role("checkbox", name="I’m 18").check()
        await btn(p, "Join the panel").click()
        await btn(p, "Edit profile").wait_for()
    report["stage"] = "Launch one paid campaign"
    await owner.goto(origin + "/#new")
    await owner.get_by_role("button", name="Use the sample ad").click()
    await owner.locator(".drop img").wait_for()
    await owner.get_by_label("Response goal", exact=False).fill("3")
    await expect(owner.locator(".reach strong")).to_have_text("3")
    await btn(owner, "Launch campaign").click()
    requests = [new_invoice(f, i) for i in range(2, 5)]
    assert len({v for _, v in requests}) == 3
    report["stage"] = "Verify and reserve three signed invoices"
    for p, (invoice, _) in zip(members, requests):
        await p.get_by_label("One-use Fiber devnet invoice").fill(invoice)
        await btn(p, "Reserve my place").click()
        await btn(p, "Show the ad").wait_for()
    await expect(owner.locator(".pipeline b").nth(3)).to_have_text("3", timeout=15000)
    report["simultaneousReservations"] = 3
    report["stage"] = "Five-second test and submission"
    await asyncio.gather(*(btn(p, "Show the ad").click() for p in members))

    async def answer(i, p):
        await p.get_by_label("What was being offered?").fill(
            ["20% off the first box", "A strawberry drink", "I don’t remember"][i]
        )
        await btn(p, "Continue").click()
        await btn(p, "Shop now" if i < 2 else "Other / not sure").click()

    await asyncio.gather(*(answer(i, p) for i, p in enumerate(members)))
    await asyncio.gather(*(btn(p, "Submit response").click() for p in members))
    report["stage"] = "Confirm three completions"
    for p in members:
        await expect(p.locator(".task")).to_contain_text("Thank you", timeout=45000)
    await expect(owner.locator(".pipeline b").nth(4)).to_have_text("3", timeout=15000)
    for p in members:
        await p.get_by_role("link", name="Back to my tests").click()
        await expect(p.locator(".record")).to_contain_text("1 test CKB")
    after = balances(f, info)
    assert before[0] == after[0]
    assert not blocked and not errors
    with db.lock:
        jobs = db.rows()
    assert (
        len(jobs) == 3
        and len({j["reviewer"] for j in jobs}) == len({j["channel"] for j in jobs}) == 3
    )
    assert all(j["state"] == "paid" and j.get("personal") for j in jobs)
    receipts = []
    for i, (_, key) in enumerate(requests, 2):
        job = next(j for j in jobs if j["paymentHash"] == key)
        a, b = before[i - 1], after[i - 1]
        assert a["channel"] == b["channel"] == job["channel"]
        assert a["sender"] - b["sender"] == b["receiver"] - a["receiver"] == SHANNONS
        paid = f.rpc(0, "get_payment", dict(payment_hash=key))
        received = f.rpc(i, "get_invoice", dict(payment_hash=key))
        assert (
            paid["status"] == "Success"
            and int(paid["fee"], 16) == 0
            and received["status"] == "Paid"
        )
        receipts.append(
            dict(
                receiver=i - 1,
                reference=digest(key)[:12],
                senderBefore=a["sender"],
                senderAfter=b["sender"],
                receiverBefore=a["receiver"],
                receiverAfter=b["receiver"],
                paymentStatus=paid["status"],
                invoiceStatus=received["status"],
                testCKB=1,
                fee=0,
                sentAt=iso(job["sentAt"]),
                verifiedAt=iso(job["settledAt"]),
            )
        )
    report.update(
        result="pass",
        receipts=receipts,
        unit="shannons",
        browserProfiles=3,
        totalTestCKB=3,
        dispatchGroups=len({j["wave"] for j in jobs}),
        externalRequests=0,
        browserErrors=0,
        completedAt=iso(time.time()),
    )
    report.pop("stage", None)


async def main():
    f, info = verify()
    assert f.poll() and len(f.receivers) == 3
    report["result"] = "incomplete"
    # Dedicated DB keeps this browser test out of the owner's real campaign list.
    private = Path(os.environ["ADGLANCE_LAB_ROOT"]).resolve().parents[3] / "panel-runs"
    private.mkdir(exist_ok=True)
    db = Studies(Path(tempfile.mkdtemp(dir=private)), f)
    with Server(("127.0.0.1", 0), Handler) as service:
        service.jobs = db
        threading.Thread(target=service.serve_forever, daemon=True).start()
        threading.Thread(target=db.run, daemon=True).start()
        try:
            async with async_playwright() as pw:
                browser = await pw.chromium.launch(
                    executable_path=os.environ.get("ADGLANCE_CHROMIUM") or None, env=browser_env
                )
                try:
                    await run(browser, "http://127.0.0.1:" + str(service.server_port), db, f, info)
                finally:
                    await browser.close()
        finally:
            service.shutdown()


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except Exception as exc:
        report.update(
            type=type(exc).__name__,
            lines=[
                f.lineno for f in traceback.extract_tb(exc.__traceback__) if f.filename == __file__
            ],
        )
    content = json.dumps(report, indent=2) + "\n"
    print(content, flush=True)
    (out / "AdGlance-Fiber-Browser.json").write_text(content, encoding="utf8")
    sys.exit(0 if report["result"] == "pass" else 1)

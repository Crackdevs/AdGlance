"""Use the live local dashboard to repeat the three-receiver experiment on a dedicated lab."""

from pathlib import Path
import json
import os
import sys
import statistics
from playwright.sync_api import sync_playwright, expect


def run(page, count, folder):
    origin = "http://127.0.0.1:8767/"
    page.route(
        "**/*",
        lambda r: r.continue_()
        if r.request.url.startswith((origin, "blob:", "data:"))
        else r.abort(),
    )
    page.goto(origin + "#rewards")
    page.set_default_timeout(20000)
    send = page.get_by_role("button", name="Send 3 test CKB", exact=True)
    expect(send).to_be_enabled(timeout=20000)
    runs = []
    for _ in range(count):
        previous = (
            page.locator(".reward-log>small").first.text_content()
            if page.locator(".ledger").count()
            else None
        )
        send.click()
        if previous:
            expect(page.locator(".reward-log>small").first).not_to_have_text(
                previous, timeout=75000
            )
        else:
            page.locator(".ledger").wait_for(timeout=75000)
        with page.expect_download() as download:
            page.get_by_role("button", name="Save evidence").click()
        r = json.loads(download.value.path().read_text(encoding="utf8"))
        assert r["network"] == "devnet" and r["result"] == "pass" and len(r["receipts"]) == 3
        assert r["totalTestCKB"] == 3 and r["declineTestCKB"] == r["replayTestCKB"] == 0
        if runs:
            assert all(
                a["receiverAfter"] == b["receiverBefore"] and a["senderAfter"] == b["senderBefore"]
                for a, b in zip(runs[-1]["receipts"], r["receipts"])
            )
        runs.append(r)
        assert len({x["reference"] for v in runs for x in v["receipts"]}) == 3 * len(runs)
        ms = [v["sendToVerificationMs"] for v in runs]
        summary = dict(
            rounds=len(runs),
            confirmedRewards=3 * len(runs),
            distinctReceivers=3,
            medianBatchMs=statistics.median(ms),
            overlappingRounds=sum(v["overlappingSendRequests"] for v in runs),
        )
        print(summary, flush=True)
        (folder / "fiber-runs.json").write_text(
            json.dumps(dict(summary=summary, runs=runs), indent=2) + "\n", encoding="utf8"
        )


if __name__ == "__main__":
    count = int(sys.argv[1])
    if count not in range(1, 6):
        raise SystemExit("Choose one to five rounds of 3 disposable test CKB.")
    folder = Path(sys.argv[2]).resolve()
    folder.mkdir(exist_ok=True, parents=True)
    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=os.environ.get("ADGLANCE_CHROMIUM") or None)
        try:
            run(browser.new_page(), count, folder)
        finally:
            browser.close()

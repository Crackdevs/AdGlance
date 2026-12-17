"""Live two-node devnet check. One successful 1 test CKB transfer and one funded decline."""

import json
import os
import sys
from pathlib import Path
from playwright.sync_api import sync_playwright, expect

ORIGIN = "http://127.0.0.1:8767"
report = {
    "result": "blocked",
    "step": "Wait for a dedicated Fiber devnet",
    "balancesVerified": False,
}


def click(p, n):
    p.get_by_role("button", name=n, exact=True).click(timeout=55000)


def test(browser):
    owner = browser.new_context()
    p = owner.new_page()
    status = owner.request.get(ORIGIN + "/api/status", max_redirects=0).json()
    if not (
        status["ready"]
        and status["owner"]
        and status["network"] == "devnet"
        and status["version"] == "0.9.0"
    ):
        return
    report.update(result="fail", step="Start a paid test")
    p.goto(ORIGIN + "/#new")
    p.get_by_role("button", name="Use the sample ad").click()
    p.locator(".drop img").wait_for()
    click(p, "Direct invitations")
    click(p, "1 test CKB each")
    p.get_by_label("Response goal", exact=False).fill("2")
    click(p, "Create test")
    p.locator(".study").wait_for()
    study = p.url.split("/")[-1]

    def info():
        return owner.request.get(ORIGIN + "/api/studies/" + study, max_redirects=0).json()["jobs"]

    for i, decision in enumerate(("submit", "decline")):
        report["step"] = "Reserve and " + decision
        click(p, "Reserve 1 test CKB")
        private = p.get_by_role("link", name="Open participant").get_attribute(
            "href", timeout=55000
        )
        assert private.startswith(ORIGIN + "/#take/") and info()[i]["state"] == "held"
        ctx = browser.new_context()
        other = ctx.new_page()
        other.goto(private)
        if not i:
            click(other, "Show the ad")
            other.get_by_label("I don’t remember the offer").check()
            click(other, "Continue")
            click(other, "Other / not sure")
            click(other, "Submit response")
            expect(other.locator(".task")).to_contain_text("Thank you", timeout=60000)
        else:
            click(other, "Decline test")
            expect(other.locator(".task")).to_contain_text("Test closed", timeout=60000)
        ctx.close()
        j = info()[i]
        assert j["network"] == "devnet" and j["amount"] == 100000000
        assert j["state"] == ("cancelled" if i else "paid")
        delta = 0 if i else 100000000
        assert j["reviewerAfter"] - j["reviewerBefore"] == delta
        assert j["editorBefore"] - j["editorAfter"] == delta and j["fee"] == 0
        report.setdefault("receipts", []).append(
            {
                k: j[k]
                for k in (
                    "network",
                    "state",
                    "fee",
                    "payerStatus",
                    "invoiceStatus",
                    "editorBefore",
                    "editorAfter",
                    "reviewerBefore",
                    "reviewerAfter",
                )
            }
        )
    report.update(step="Complete", result="pass", balancesVerified=True)


if __name__ == "__main__":
    try:
        with sync_playwright() as pw:
            browser = pw.chromium.launch(
                executable_path=os.environ.get("ADGLANCE_CHROMIUM") or None
            )
            try:
                test(browser)
            finally:
                browser.close()
    except Exception as e:
        report.update(result="fail", type=type(e).__name__)
    output = json.dumps(report, indent=2) + "\n"
    if len(sys.argv) > 1:
        Path(sys.argv[1]).write_text(output, encoding="utf8")
    print(output)
    sys.exit(0 if report["result"] == "pass" else 1)

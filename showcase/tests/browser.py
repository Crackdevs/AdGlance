"""Exercise the public comparison and CSV export using a temporary local server."""

import csv
import os
import threading
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from playwright.sync_api import expect, sync_playwright

WEB = Path(__file__).resolve().parents[1] / "web"


class Preview(SimpleHTTPRequestHandler):
    def log_message(self, format, *args):
        pass


def exercise(page, url):
    def button(name):
        return page.get_by_role("button", name=name, exact=True)

    page.goto(url + "#compare")
    previous = []
    for index, width in enumerate((1280, 390)):
        page.set_viewport_size({"width": width, "height": 844})
        if index:
            button("Two people").click()
        order = []
        for step in range(2):
            button("Show second ad" if step else "Show first ad").click()
            ad = page.locator(".creative")
            ad.wait_for()
            version = ad.get_attribute("data-version")
            order.append(version)
            page.locator(".recall").wait_for()
            expect(ad).to_have_count(0)
            expect(page.locator(".versions")).to_have_count(0)
            page.get_by_label("Discount amount").fill("30")
            button("Dollars").click()
            purchase = "First order" if version == "B" or index else "Any order"
            page.locator(".recall select").select_option(label=purchase)
            button("Compare answers" if step else "Lock first answer").click()
        assert sorted(order) == ["A", "B"]
        if index:
            assert order == previous[::-1]
        previous = order
        expect(page.locator(".results h1")).to_have_text(
            "Full recall on both ads." if index else "Version B scored higher."
        )
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
        with page.expect_download() as export:
            button("Export CSV").click()
        with export.value.path().open(encoding="utf-8-sig", newline="") as file:
            assert [row["Version"] for row in csv.DictReader(file)] == ["A", "B"]
        if not index:
            button("Reverse order & retry").click()

    page.goto(url + "#receipts")
    for reader in range(1, 4):
        button(f"Reader {reader}").click()
        expect(page.locator(".records strong")).to_have_text(["+0.70", "+0.20", "+0.10"])
    with page.expect_download() as export:
        page.get_by_role("link", name="Save evidence").click()
    assert export.value.path().read_bytes() == (WEB / "AdGlance-Receipts.json").read_bytes()


def main():
    handler = partial(Preview, directory=str(WEB))
    with ThreadingHTTPServer(("127.0.0.1", 0), handler) as server, sync_playwright() as pw:
        threading.Thread(target=server.serve_forever, daemon=True).start()
        try:
            browser = pw.chromium.launch(executable_path=os.getenv("ADGLANCE_CHROMIUM"))
            page = browser.new_page()
            errors = []
            page.on("pageerror", lambda error: errors.append(str(error)))
            exercise(page, f"http://127.0.0.1:{server.server_port}/")
            assert not errors, errors
            browser.close()
        finally:
            server.shutdown()
    print("Desktop and mobile comparison, CSV export and receipts passed.")


if __name__ == "__main__":
    main()

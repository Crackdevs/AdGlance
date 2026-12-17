"""Chrome exercises a real TLS loopback page and a separate partner domain.
Requires OpenSSL and Playwright. The certificate exists only in the test directory.
No messages, internet hosting, live participant data or payment attempts.
"""

import json
import os
import ssl
import subprocess
import sys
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
site = "https://pilot.example"
partner = "https://publisher.example"
report = {
    "pass": False,
    "mode": "Two isolated loopback TLS sites. Scripted unpaid test only.",
    "payments": 0,
}


class TestTLS(Handler):
    def route(self):
        if self.headers["Host"] == "publisher.example":
            html = b"""<!doctype html><html lang="en"><title>Example community</title>
            <style>body{margin:0;background:white}iframe{border:0;width:100%;height:385px}</style>
            <iframe title="AdGlance" referrerpolicy="no-referrer" src="https://pilot.example/community-card"></iframe>
            </html>"""
            self.send_response(200)
            self.send_header("Content-Type", "text/html")
            self.send_header("Content-Security-Policy", "frame-src https://pilot.example")
            self.send_header("Content-Length", str(len(html)))
            self.end_headers()
            return self.wfile.write(html)
        self.headers["X-Forwarded-Proto"] = "https"
        try:
            return super().route()
        except ssl.SSLEOFError:
            return


def exercise(browser, host):
    errors = []
    blocked = []
    ctx = browser.new_context(
        viewport=dict(width=375, height=835), ignore_https_errors=True, service_workers="block"
    )

    def local(route):
        if route.request.url.startswith((partner + "/", site + "/", host + "/", "blob:", "data:")):
            return route.continue_()
        blocked.append(True)
        route.abort()

    ctx.route("**/*", local)
    ctx.on("page", lambda p: p.on("pageerror", lambda e: errors.append(type(e).__name__)))
    ctx.set_default_timeout(14000)

    def button(p, label):
        return p.get_by_role("button", name=label, exact=True)

    report["stage"] = "Empty community before the first campaign"
    publisher = ctx.new_page()
    publisher.goto(partner + "/")
    card = publisher.frame_locator("iframe")
    expect(card.locator("h1")).to_contain_text("five seconds")
    owner = ctx.new_page()
    owner.set_viewport_size(dict(width=1280, height=920))
    owner.goto(host + "/#new")
    owner.get_by_role("button", name="Use the sample ad").click()
    owner.locator(".drop img").wait_for()
    owner.get_by_label("Used in the past 30 days").select_option(label="Food & drink")
    owner.get_by_label("Response goal", exact=False).fill("1")
    button(owner, "Unpaid pilot").click()
    expect(owner.locator(".reach strong")).to_have_text("0")
    button(owner, "Launch campaign").click()
    expect(owner.locator(".invite")).to_contain_text("Waiting for matches")
    report["stage"] = "Partner discovery"
    publisher.bring_to_front()
    publisher.reload()
    expect(card.locator("h1")).to_contain_text("Food & drink")
    expect(card.locator("body")).not_to_contain_text("Pippa")
    assert card.locator("main").evaluate(
        "el=>el.scrollHeight<=innerHeight && el.scrollWidth<=innerWidth"
    )
    publisher.screenshot(path=out / "publisher.png", clip=dict(x=0, y=0, width=375, height=385))
    with ctx.expect_page() as next_tab:
        card.get_by_role("link", name="Join the panel").click()
    p = next_tab.value
    report["stage"] = "Opt-in"
    p.wait_for_url(site + "/?via=community")
    expect(p.get_by_text("Volunteer pilot", exact=True)).to_be_visible()
    expect(p.locator("header")).not_to_contain_text("New campaign")
    assert p.evaluate("document.documentElement.scrollWidth<=innerWidth")
    assert p.evaluate("fetch('/api/studies').then(r=>r.status)") == 403
    p.screenshot(path=out / "volunteer375.png", full_page=True)
    p.get_by_label("Age group").select_option(label="25–34")
    button(p, "Food & drink").click()
    button(p, "Join the panel").click()
    expect(p.get_by_role("checkbox", name="I’m 18", exact=False)).not_to_be_checked()
    p.get_by_role("checkbox", name="I’m 18", exact=False).check()
    button(p, "Join the panel").click()
    report["stage"] = "Invitation and distribution stop"
    expect(p.locator(".inbox-notice")).to_contain_text("1 invitation")
    expect(p.locator("body")).not_to_contain_text("Pippa")
    p.reload()
    button(p, "Reserve my place").wait_for()
    publisher.reload()
    expect(card.locator("h1")).to_contain_text("five seconds")
    report["stage"] = "Response"
    p.bring_to_front()
    button(p, "Reserve my place").click()
    button(p, "Show the ad").click()
    p.get_by_label("What was being offered?").fill("Twenty percent off strawberry soda")
    button(p, "Continue").click()
    button(p, "Shop now").click()
    button(p, "Submit response").click()
    expect(p.locator(".task")).to_contain_text("Thank you")
    report["stage"] = "Attribution"
    owner.goto(host + "/#operations")
    expect(owner.locator(".ops-summary strong")).to_have_text(["1", "1", "1", "0"])
    expect(owner.locator("section.box")).to_contain_text("Community")
    expect(owner.locator("section.box")).to_contain_text(
        "1 joined · 1 submitted · 0 opted into Fiber · 0 received"
    )
    owner.screenshot(path=out / "intake-operations.png", full_page=True)
    p.get_by_role("link", name="Back to my tests").click()
    p.on("dialog", lambda d: d.accept())
    button(p, "Edit profile").click()
    button(p, "Leave panel").click()
    button(p, "Join the panel").wait_for()
    expect(owner.locator("section.box")).to_contain_text("No sign-ups yet")
    assert not errors and not blocked
    report.update(
        {
            "pass": True,
            "checkedUtc": datetime.now(timezone.utc).isoformat(),
            "browser": browser.version,
            "checks": [
                "zero eligible launch",
                "cross-site partner card",
                "topic only",
                "no campaign links",
                "mobile signup",
                "owner API denied",
                "consent required",
                "participant cookie continuity",
                "automatic invitation",
                "filled listing disappears",
                "timed submission",
                "channel attribution",
                "zero payout recorded",
                "withdrawal removes enrollment",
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
        Server(("127.0.0.1", 0), TestTLS) as gateway,
    ):
        pem = Path(tmp) / "test.crt"
        key = Path(tmp) / "test.key"
        config = Path(tmp) / "test.cnf"
        config.write_text("[req]\ndistinguished_name=subject\n[subject]\n", encoding="ascii")
        subprocess.run(
            [
                "openssl",
                "req",
                "-config",
                str(config),
                "-x509",
                "-nodes",
                "-newkey",
                "rsa:2048",
                "-days",
                "1",
                "-subj",
                "/CN=pilot.example",
                "-addext",
                "subjectAltName=DNS:pilot.example,DNS:publisher.example",
                "-keyout",
                str(key),
                "-out",
                str(pem),
            ],
            check=True,
            capture_output=True,
        )
        tls = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
        tls.load_cert_chain(pem, key)
        gateway.socket = tls.wrap_socket(gateway.socket, server_side=True)
        host.jobs = gateway.jobs = Studies(Path(tmp), Fiber(False))
        gateway.panel_origin = site
        gateway.publisher = partner
        host.jobs.directory_enabled = True
        for s in (host, gateway):
            threading.Thread(target=s.serve_forever, daemon=True).start()
        try:
            with sync_playwright() as pw:
                browser = pw.chromium.launch(
                    executable_path=os.environ.get("ADGLANCE_CHROMIUM") or None,
                    args=[
                        "--no-proxy-server",
                        "--host-resolver-rules=MAP *.example 127.0.0.1:" + str(gateway.server_port),
                    ],
                )
                try:
                    exercise(browser, "http://127.0.0.1:" + str(host.server_port))
                finally:
                    browser.close()
        finally:
            host.shutdown()
            gateway.shutdown()
            host.jobs.db.close()
            host.jobs.guard.close()
except Exception as e:
    report.update(
        type=type(e).__name__,
        lines=[f.lineno for f in traceback.extract_tb(e.__traceback__) if f.filename == __file__],
    )
print(json.dumps(report, indent=2))
(out / "intake.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf8")
sys.exit(0 if report["pass"] else 1)

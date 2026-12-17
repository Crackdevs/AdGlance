"""AdGlance development server. Run with Python 3.10+ and a local OffCKB devnet."""

import argparse
import hmac
import ipaddress
import json
import mimetypes
import os
import pathlib
import re
import secrets
import threading
import urllib.parse
from http.cookies import SimpleCookie
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from fiber import Fiber, VERSION
from jobs import Problem, check, digest
from studies import Studies
from recruitment import https_origin, listings, publisher_card, rss

WEB = pathlib.Path(__file__).resolve().parents[1] / "web"
MIMES = {
    ".js": "text/javascript",
    ".mjs": "text/javascript",
    ".wav": "audio/wav",
    ".woff2": "font/woff2",
    ".srt": "text/plain; charset=utf-8",
    ".svg": "image/svg+xml",
}


class Handler(BaseHTTPRequestHandler):
    server_version = "AdGlance"
    sys_version = ""

    def log_message(self, *args):
        pass  # Never record requests, invitation links or user files.

    def reply(self, data, kind="application/json", status=200, publisher=None):
        if kind == "application/json":
            data = json.dumps(data, allow_nan=False).encode()
        self.send_response(status)
        self.send_header("Content-Type", kind)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Cache-Control", "no-store")
        self.send_header("Referrer-Policy", "no-referrer")
        if getattr(self.server, "panel_origin", None):
            self.send_header("X-Robots-Tag", "noindex, nofollow")
            self.send_header("Permissions-Policy", "camera=(), microphone=(), geolocation=()")
        self.send_header(
            "Cross-Origin-Resource-Policy", "cross-origin" if publisher else "same-origin"
        )
        ancestors = publisher or "'none'"
        self.send_header(
            "Content-Security-Policy",
            "default-src 'self'; base-uri 'none'; "
            "style-src 'self' 'unsafe-inline'; media-src 'self' blob: data:; "
            "img-src 'self' data: blob:; connect-src 'self' blob: data:; "
            f"worker-src 'self' blob:; object-src 'none'; frame-ancestors {ancestors}; form-action 'self'",
        )
        for value in self.cookies:
            self.send_header("Set-Cookie", value)
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(data)

    def session(self, name, path):
        cookies = SimpleCookie()
        cookies.load(self.headers.get("Cookie", ""))
        stored = cookies.get(name)
        raw = (stored.value if stored else "").split(".")
        token = raw[0]

        def signature(value):
            return self.server.jobs.derive(name, value).hex()

        if (
            len(raw) != 2
            or not re.fullmatch(r"[a-zA-Z0-9_-]{43}", token)
            or not re.fullmatch("[a-f0-9]{64}", raw[1])
            or not hmac.compare_digest(signature(token), raw[1])
        ):
            token = secrets.token_urlsafe(32)
            secure = "; Secure" if getattr(self.server, "panel_origin", None) else ""
            self.cookies.append(
                f"{name}={token}.{signature(token)}; Path={path}; "
                "HttpOnly; SameSite=Strict; Max-Age=2592000" + secure
            )
        return digest(token)

    def body(self):
        check(not self.headers.get("Transfer-Encoding"), "Use a fixed request length.")
        n = int(self.headers.get("Content-Length", "0"))
        check(n == 0 or self.headers.get_content_type() == "application/json", "Send JSON.", 415)
        limit = 8192 if getattr(self.server, "panel_origin", None) else 4800000
        check(0 <= n <= limit, "The request is too large.", 413)
        obj = json.loads(self.rfile.read(n).decode("utf-8")) if n else {}
        check(isinstance(obj, dict), "Expected one JSON object.")
        # Reject unpaired UTF-16 surrogates in input before storage.
        json.dumps(obj, ensure_ascii=False, allow_nan=False).encode("utf-8")
        return obj

    def route(self):
        host = self.headers.get("Host", "").lower()
        addr, port = self.connection.getsockname()[:2]
        guest = bool(getattr(self.server, "panel_code", None))
        origin = getattr(self.server, "panel_origin", None)
        loopback = (
            not origin
            and not guest
            and addr == "127.0.0.1"
            and self.client_address[0] == "127.0.0.1"
        )
        hosts = {f"127.0.0.1:{port}", f"localhost:{port}"} if loopback else {f"{addr}:{port}"}
        if origin:
            check(
                self.client_address[0] == "127.0.0.1"
                and origin == "https://" + host
                and self.headers.get("X-Forwarded-Proto") == "https",
                "Use the panel's HTTPS address.",
                403,
            )
        else:
            check(host in hosts, "Use the local app address.", 403)
        path = urllib.parse.unquote(urllib.parse.urlsplit(self.path).path)
        post = self.command == "POST"
        placement = re.fullmatch(r"/partner-card/([0-9a-f]{24})", path)
        if placement:
            publisher = (
                getattr(self.server, "publisher", None)
                if origin
                else ("'self'" if loopback else None)
            )
            check(self.command == "GET" and publisher, "Placement unavailable.", 404)
            return self.reply(
                self.server.jobs.partner_card(placement[1], origin),
                "text/html; charset=utf-8",
                publisher=publisher,
            )
        if origin and path == "/community-card":
            publisher = getattr(self.server, "publisher", None)
            check(self.command == "GET" and publisher, "File not found.", 404)
            return self.reply(
                publisher_card(listings(self.server.jobs, origin)),
                "text/html; charset=utf-8",
                publisher=publisher,
            )
        if origin and path in ("/openings.json", "/openings.rss"):
            check(self.command == "GET", "Use GET.", 405)
            directory = listings(self.server.jobs, origin)
            return (
                self.reply(directory)
                if path.endswith("json")
                else self.reply(rss(directory), "application/rss+xml; charset=utf-8")
            )
        if not path.startswith("/api/"):
            check(not post, "Unknown action.", 404)
            if origin:
                check(
                    path
                    in {"/", "/index.html", "/studio.js", "/studio.css", "/mark.svg", "/bike.png"}
                    or re.fullmatch("/fonts/[a-zA-Z0-9-]+[.]woff2", path),
                    "File not found.",
                    404,
                )
            file = (WEB / ("index.html" if path == "/" else path.lstrip("/"))).resolve()
            check(file.is_relative_to(WEB) and file.is_file(), "File not found.", 404)
            mime = (
                MIMES.get(file.suffix)
                or mimetypes.guess_type(file.name)[0]
                or "application/octet-stream"
            )
            return self.reply(file.read_bytes(), mime)

        expected = origin or "http://" + host
        check(
            self.headers.get("Origin", "" if origin and post else expected) == expected,
            "Open the app directly in your browser.",
            403,
        )
        check(
            self.headers.get("Sec-Fetch-Site") not in {"cross-site", "same-site"},
            "Open the app directly in your browser.",
            403,
        )
        jobs = self.server.jobs
        data = self.body() if post else {}
        check(loopback or guest or origin, "Use the local app address.", 403)
        if origin:
            check(
                path == "/api/status"
                or path == "/api/panel"
                or path.startswith(("/api/panel/", "/api/play/"))
                or path == "/api/play",
                "Only participant actions are available.",
                403,
            )
        member = self.session("ag_community" if origin else "ag_member", "/api")
        lab = getattr(self.server, "lab", None)
        if path == "/api/partner-lab":
            check(
                loopback and lab and self.command in {"GET", "POST"},
                "Private partner demo unavailable.",
                403,
            )
            if post:
                check(self.headers.get("Origin") == expected, "Open the local dashboard.", 403)
                return self.reply(lab.start(data, partner=True))
            return self.reply(lab.state(partner=True))
        if path == "/api/receiver-lab":
            check(
                loopback and lab and self.command in {"GET", "POST"},
                "Local receiver demo unavailable.",
                403,
            )
            if post:
                check(
                    self.headers.get("Origin") == expected,
                    "Open the demo on the local dashboard.",
                    403,
                )
                return self.reply(lab.start(data))
            return self.reply(lab.state())
        if path == "/api/demo":
            check(
                loopback and post and self.headers.get("Origin") == expected,
                "Local demo only.",
                403,
            )
            from demo import run

            return self.reply(run(data))
        if path == "/api/status" and not post:
            node = jobs.node
            return self.reply(
                dict(
                    ready=bool(node.connected and loopback),
                    message=node.note if loopback else "",
                    owner=bool(loopback),
                    community=bool(origin),
                    network="devnet",
                    version=VERSION,
                    unpaid=True,
                    recipients=bool(loopback and jobs.routed()),
                    splitReady=bool(loopback and lab and jobs.split_ready()),
                    lab=bool(loopback and lab),
                    routes=len(node.receivers) if loopback and jobs.routed() else 0,
                )
            )
        if guest:
            gate = jobs.derive("panel-access", self.server.panel_code + member).hex()
            if path == "/api/join" and post:
                code = data.get("code")
                check(
                    isinstance(code, str)
                    and code.isascii()
                    and hmac.compare_digest(code, self.server.panel_code),
                    "This link has expired. Ask the host for the current panel link.",
                    403,
                )
                self.cookies.append(
                    f"ag_access={gate}; Path=/api; HttpOnly; SameSite=Strict; Max-Age=43200"
                )
                return self.reply({"ok": True})
            cookies = SimpleCookie(self.headers.get("Cookie", ""))
            access = cookies.get("ag_access")
            check(
                access and access.value.isascii() and hmac.compare_digest(access.value, gate),
                "Open the current private panel link from your host.",
                403,
            )
        referral = re.fullmatch(r"/api/panel/partner/([0-9a-f]{24})", path)
        if referral:
            check(not guest and self.command == "GET", "Placement unavailable.", 403)
            with jobs.lock:
                name, _, _ = jobs.publisher(referral[1], True)
                return self.reply(dict(name=name))
        panel = re.fullmatch(r"/api/panel(?:/(save|claim|leave|opened|skip))?", path)
        if panel:
            check(self.command != "HEAD" and bool(panel[1]) == post, "Unknown panel action.", 405)
            return self.reply(
                jobs.panel(member, panel[1] or "read", data, guest, community=bool(origin))
            )
        if path == "/api/studies" or path.startswith("/api/studies/"):
            check(loopback, "Businesses can only use the local dashboard.", 403)
            owner = self.session("ag_owner", "/api/studies")
            partners = re.fullmatch(r"/api/studies/partners(?:/(create|switch))?", path)
            if partners:
                check(
                    bool(partners[1]) == post and self.command in {"GET", "POST"},
                    "Invalid placement action.",
                    405,
                )
                if post:
                    check(self.headers.get("Origin") == expected, "Open the local dashboard.", 403)
                return self.reply(
                    {
                        **jobs.placements(owner, member, partners[1], data),
                        "embedOrigin": getattr(self.server, "embed_origin", None) or expected,
                        "allowedSite": getattr(self.server, "embed_site", None),
                    }
                )
            if path == "/api/studies/operations" and self.command == "GET":
                return self.reply(jobs.operations(owner))
            if path == "/api/studies/reach" and post:
                return self.reply(jobs.reach(owner, member, data))
            if path == "/api/studies":
                return self.reply(jobs.new(owner, data, member) if post else jobs.mine(owner))
            m = re.fullmatch(
                r"/api/studies/([0-9a-f]{32})(?:/(image|grade|cancel|seat|delete|close|source))?",
                path,
            )
            check(m and (m[2] not in (None, "image")) == post, "Unknown test action.", 404)
            if m[2] == "image":
                return self.reply(jobs.photo(owner, m[1]), "image/jpeg")
            result = jobs.study(owner, m[1], m[2], data)
            if (
                not post
                and result.get("target")
                and not result.get("automatic")
                and not result["paid"]
            ):
                result["join"] = getattr(self.server, "panel_url", None)
            return self.reply(result)
        m = re.fullmatch(r"/api/play(?:/(start|finish|submit|decline|next|replace))?", path)
        if m:
            check(self.command != "HEAD" and bool(m[1]) == post, "Invalid participant action.", 405)
            auth = re.fullmatch("Bearer ([a-zA-Z0-9_-]{43})", self.headers.get("Authorization", ""))
            check(auth, "Open the original invitation.", 401)
            token = auth[1]
            session = self.session("ag_participant", "/api/play")
            return self.reply(
                jobs.play(
                    token, session, m[1] or "read", data, member, guest, community=bool(origin)
                )
            )
        raise Problem("Unknown address.", 404)

    def request_handler(self):
        self.cookies = []
        self.connection.settimeout(15)
        try:
            self.route()
        except Problem as exc:
            self.cookies = []
            self.reply({"error": str(exc)}, status=exc.status)
        except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError, TimeoutError):
            return
        except (ValueError, UnicodeError):
            self.reply({"error": "Check the request format."}, status=400)
        except Exception as exc:
            print("Request error:", type(exc).__name__, flush=True)
            self.reply(
                {"error": "Could not finish this request. Reopen the test to check its status."},
                status=500,
            )

    do_GET = do_POST = do_HEAD = request_handler


PRIVATE = tuple(ipaddress.ip_network(x) for x in ("10.0.0.0/8", "172.16.0.0/12", "192.168.0.0/16"))


def wifi_address(text):
    addr = ipaddress.ip_address(text)
    if not any(addr in network for network in PRIVATE):
        raise ValueError("Use a private IPv4 address.")
    return str(addr)


class Server(ThreadingHTTPServer):
    def verify_request(self, request, client_address):
        ip = ipaddress.ip_address(client_address[0])
        return ip.is_loopback or (
            bool(getattr(self, "panel_code", None)) and any(ip in net for net in PRIVATE)
        )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=int, default=8767)
    parser.add_argument(
        "--participant-origin",
        type=https_origin,
        help="Optional HTTPS origin of a separate participant-only reverse proxy.",
    )
    parser.add_argument(
        "--publisher-origin",
        type=https_origin,
        help="Partner HTTPS site allowed to embed the volunteer signup card.",
    )
    parser.add_argument(
        "--participant-port",
        type=int,
        default=8877,
        help="Loopback upstream for that reverse proxy.",
    )
    parser.add_argument("--data", type=pathlib.Path, default=pathlib.Path.home() / ".adglance")
    parser.add_argument(
        "--open-channel",
        action="store_true",
        help="Open a channel with 10,000 development CKB if absent.",
    )
    parser.add_argument(
        "--editor-only",
        action="store_true",
        help="Run local unpaid ad tests without probing any chain.",
    )
    parser.add_argument(
        "--participant-rewards",
        action="store_true",
        help="Allow separate direct recipient channels on this dedicated disposable devnet.",
    )
    parser.add_argument(
        "--receiver-lab",
        type=pathlib.Path,
        help="Enable the private seven-node test on loopback. Separate data folder required.",
    )
    parser.add_argument(
        "--panel-ip",
        type=wifi_address,
        help="Optional participant-only listener on one trusted private IPv4 interface. HTTP only.",
    )
    parser.add_argument(
        "--ask-panel-ip",
        action="store_true",
        help="Prompt before starting an unpaid local Wi-Fi panel.",
    )
    opts = parser.parse_args()
    if opts.receiver_lab and (
        not opts.participant_rewards
        or opts.participant_origin
        or opts.panel_ip
        or opts.ask_panel_ip
        or opts.receiver_lab.resolve().is_relative_to(WEB)
        or not os.environ.get("ADGLANCE_LAB_ROOT")
    ):
        parser.error("Use the isolated seven-node devnet without any remote listeners.")
    if opts.publisher_origin and (
        not opts.participant_origin or opts.publisher_origin == opts.participant_origin
    ):
        parser.error("Use separate HTTPS origins for the partner and the participant site.")
    if opts.participant_rewards and opts.editor_only:
        parser.error("Participant rewards require a dedicated devnet.")
    if opts.ask_panel_ip:
        print(
            "Use only a trusted private Wi-Fi network. This optional participant page uses unencrypted HTTP."
        )
        print("Use non-sensitive ads and volunteer profiles. Do not use this on public networks.")
        print(
            "Find the IPv4 address in Windows Settings under Network & Internet, Wi-Fi, Hardware properties."
        )
        value = input(
            "Enter the computer's private Wi-Fi IPv4 address or press Enter to cancel: "
        ).strip()
        if not value:
            return
        try:
            opts.panel_ip = wifi_address(value)
        except ValueError:
            parser.error("Use the private IPv4 address assigned to this computer.")
    if opts.panel_ip and (not opts.editor_only or opts.open_channel):
        parser.error("Phone access is available only for unpaid local testing.")
    os.umask(0o077)
    root = opts.data.expanduser().resolve()
    if root.is_relative_to(WEB):
        parser.error("Choose a private data directory outside web/.")
    with Server(("127.0.0.1", opts.port), Handler) as server:
        server.jobs = Studies(root, Fiber(opts.open_channel, opts.participant_rewards))
        if opts.receiver_lab:
            from receiver_lab import Lab

            server.lab = Lab(opts.receiver_lab.resolve(), server.jobs)
        if opts.participant_origin:
            with_panel = Server(("127.0.0.1", opts.participant_port), Handler)
            with_panel.jobs = server.jobs
            with_panel.panel_origin = opts.participant_origin
            with_panel.publisher = opts.publisher_origin
            if opts.publisher_origin:
                server.embed_origin = opts.participant_origin
                server.embed_site = opts.publisher_origin
            server.jobs.directory_enabled = True
            threading.Thread(target=with_panel.serve_forever, daemon=True).start()
            print(
                "Participant upstream on loopback only. New automatic campaigns can reach remote volunteers.",
                flush=True,
            )
        if opts.panel_ip:
            try:
                phone = Server((opts.panel_ip, server.server_port), Handler)
            except OSError:
                parser.error("Check the Wi-Fi address and port. Phone access did not start.")
            phone.jobs = server.jobs
            phone.panel_code = secrets.token_urlsafe(32)
            server.panel_url = (
                f"http://{opts.panel_ip}:{server.server_port}/#join/{phone.panel_code}"
            )
            threading.Thread(target=phone.serve_forever, daemon=True).start()
            print(
                "Trusted Wi-Fi only. Open this temporary panel enrollment address on volunteer devices before launch.",
                flush=True,
            )
            print(server.panel_url, flush=True)
        if opts.editor_only:
            server.jobs.node.note = "Paid tests need a connected Fiber devnet."

            def expire_reviews():
                while True:
                    server.jobs.tick()
                    server.jobs.wakeup.wait(2)
                    server.jobs.wakeup.clear()

            threading.Thread(target=expire_reviews, name="review-expiry", daemon=True).start()
        else:
            threading.Thread(target=server.jobs.run, name="fiber-worker", daemon=True).start()
        print(f"AdGlance dashboard at http://127.0.0.1:{server.server_port}/", flush=True)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass


if __name__ == "__main__":
    main()

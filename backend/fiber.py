"""One private OffCKB channel between the dashboard and the reviewer. FNN 0.9.0."""

import http.client
import json
import os
import pathlib
import re
import shutil
import subprocess
import time

SHANNONS = 100_000_000
VERSION = "0.9.0"
INVOICE_TTL = 15 * 60


class Unavailable(Exception):
    """Message is safe to display. Never forward raw responses or exceptions."""


def require(ok, message):
    if not ok:
        raise Unavailable(message)


def call(port, method, params, token=None):
    # Pin the host, avoid proxies and never follow a redirect with a token.
    headers = {"Content-Type": "application/json"}
    if token:
        headers["Authorization"] = "Bearer " + token
    payload = json.dumps(dict(id=1, jsonrpc="2.0", method=method, params=params))
    conn = http.client.HTTPConnection("127.0.0.1", port, timeout=4)
    try:
        conn.request("POST", "/", payload, headers)
        res = conn.getresponse()
        require(
            res.status == 200, "Check that your local nodes and OffCKB credentials are available."
        )
        obj = json.loads(res.read(4_000_000))
        require(
            "result" in obj and not obj.get("error"),
            "Fiber has not confirmed this step. Checking again.",
        )
        return obj["result"]
    except (OSError, ValueError, http.client.HTTPException) as error:
        raise Unavailable("Waiting for the local Fiber nodes to reconnect.") from error
    finally:
        conn.close()


def ready(row):
    return row and row["state"]["state_name"] == "ChannelReady" and row.get("enabled", True)


def clear(row):
    # FNN 0.9.0 can retain a fully removed TLC in this list.
    return (
        ready(row)
        and all(
            t.get("status")
            in ({"Inbound": "RemoveAckConfirmed"}, {"Outbound": "RemoveAckConfirmed"})
            for t in row["pending_tlcs"]
        )
        and all(int(row[k], 16) == 0 for k in ("offered_tlc_balance", "received_tlc_balance"))
    )


class Fiber:
    def __init__(self, open_channel=False, participant_mode=False):
        self.open_channel = open_channel
        self.participant_mode = participant_mode
        self.receivers = {}
        self.service_receivers = {}
        self.services = ()
        self.hosts = ()
        self.open_requested = False
        self.keys = None
        self.last_lookup = 0
        self.identity = None
        self.capacity = 0
        self.connected = False
        self.note = "Checking the local Fiber channel."

    def discover(self):
        """Discover token files from the user's dedicated OffCKB installation."""
        now = time.monotonic()
        if self.keys and now - self.last_lookup < 60:
            return
        script = os.environ.get("ADGLANCE_OFFCKB_JS")
        if script:
            require(
                pathlib.Path(script).is_absolute() and pathlib.Path(script).is_file(),
                "Select a local OffCKB installation.",
            )
            command = [shutil.which("node"), script]
        else:
            command = [shutil.which("offckb")]
        require(command[0], "Install OffCKB 0.5.1 and put offckb on PATH.")
        raw = subprocess.check_output(
            [*command, "fiber", "status", "--json"],
            text=True,
            encoding="utf8",
            timeout=12,
            stderr=subprocess.DEVNULL,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
        status = json.loads(raw.strip().splitlines()[-1])
        nodes = sorted(status["nodes"], key=lambda n: n["id"])
        require(
            len(nodes) == 2 or (self.participant_mode and 3 <= len(nodes) <= 16),
            "Use two operator nodes, plus optional dedicated devnet receivers.",
        )
        require(
            status["ckb"]["rpcUrl"] == "http://127.0.0.1:8114",
            "Use the default local OffCKB ports.",
        )
        for i, node in enumerate(nodes):
            require(
                node["id"] == i + 1 and node["rpcUrl"] == f"http://127.0.0.1:{21714 + i}",
                "Use local OffCKB defaults.",
            )
            require(
                not pathlib.Path(node["configFile"]).parents[3].joinpath("fork.json").exists(),
                "Use a plain local devnet. Forks are unsupported.",
            )
        self.keys = [pathlib.Path(n["rpcTokenFile"]) for n in nodes]
        self.last_lookup = now

    def rpc(self, i, method, data=None):
        return call(
            21714 + i, method, [] if data is None else [data], self.keys[i].read_text().strip()
        )

    def rows(self):
        out = []
        for node in (0, 1):
            rows = self.rpc(node, "list_channels", {})["channels"]
            if self.participant_mode and self.hosts and node == 0:
                others = [r for r in rows if r.get("pubkey") not in self.hosts]
                receivers = {}
                for r in others:
                    require(
                        not r.get("funding_udt_type_script") and r["pubkey"] not in receivers,
                        "Use one native CKB channel per dedicated participant receiver.",
                    )
                    if ready(r) and int(r["local_balance"], 16) >= SHANNONS:
                        receivers[r["pubkey"]] = r["channel_id"]
                self.receivers = {k: v for k, v in receivers.items() if k not in self.services}
                self.service_receivers = {k: v for k, v in receivers.items() if k in self.services}
                rows = [r for r in rows if r.get("pubkey") == self.hosts[1]]
            require(len(rows) <= 1, "Use one dedicated channel between the two nodes.")
            out.append(rows[0] if rows else None)
        return out

    def poll(self):
        """Check both node identities and route before every sequence of operations."""
        try:
            self.discover()
            chain = call(8114, "get_blockchain_info", [])["chain"].lower()
            require(
                chain in {"ckb_dev", "dev", "ckb_devnet"},
                "Only an isolated CKB devnet is supported.",
            )
            a, b = (self.rpc(i, "node_info") for i in (0, 1))
            require(
                a["chain_hash"] == b["chain_hash"] and a["version"] == b["version"] == VERSION,
                "This build needs two Fiber 0.9.0 nodes on one local devnet.",
            )
            self.hosts = (a["pubkey"], b["pubkey"])
            if (
                self.participant_mode
                and os.environ.get("ADGLANCE_LAB_ROOT")
                and len(self.keys) == 7
            ):
                self.services = tuple(self.rpc(i, "node_info")["pubkey"] for i in (5, 6))
            require(
                any(p["pubkey"] == b["pubkey"] for p in self.rpc(0, "list_peers")["peers"]),
                "Waiting for the two local Fiber nodes to connect.",
            )
            first, second = self.rows()
            if not first and not second:
                if self.open_channel and not self.open_requested:
                    self.open_requested = True
                    self.rpc(
                        0,
                        "open_channel",
                        {
                            "pubkey": b["pubkey"],
                            "funding_amount": hex(10_000 * SHANNONS),
                            "public": True,
                        },
                    )
                require(
                    self.open_requested,
                    "Start the server with --open-channel to fund a local channel.",
                )
            require(ready(first) and ready(second), "Waiting for the local channel to open.")
            require(
                first["channel_id"] == second["channel_id"]
                and first["pubkey"] == b["pubkey"]
                and second["pubkey"] == a["pubkey"]
                and not first.get("funding_udt_type_script")
                and not second.get("funding_udt_type_script"),
                "Use one direct development CKB channel.",
            )
            self.identity = first["channel_id"]
            self.capacity = int(first["local_balance"], 16)
            self.connected = True
            self.note = ""
        except Unavailable as e:
            self.connected = False
            self.note = str(e)
        except (OSError, LookupError, TypeError, ValueError, subprocess.SubprocessError):
            self.connected = False
            self.note = "Start OffCKB with two Fiber nodes. See the local setup guide."
        return self.connected

    def recipient_balances(self, payee, channel):
        require(
            self.connected and self.participant_mode and self.hosts and payee not in self.hosts,
            "Use a separate participant receiver on this devnet.",
        )
        rows = self.rpc(0, "list_channels", {})["channels"]
        found = [r for r in rows if r["channel_id"] == channel and r["pubkey"] == payee]
        require(
            len(found) == 1
            and ready(found[0])
            and not found[0].get("funding_udt_type_script")
            and clear(found[0]),
            "Waiting for the original direct channel to settle.",
        )
        return dict(
            editor=int(found[0]["local_balance"], 16), reviewer=int(found[0]["remote_balance"], 16)
        )

    def balances(self):
        a, b = self.rows()
        require(
            clear(a)
            and clear(b)
            and a["channel_id"] == self.identity == b["channel_id"]
            and a["remote_balance"] == b["local_balance"]
            and b["remote_balance"] == a["local_balance"],
            "Waiting for both nodes to confirm their balances.",
        )
        return {"editor": int(a["local_balance"], 16), "reviewer": int(b["local_balance"], 16)}

    def invoice(self, key, amount):
        result = self.rpc(
            1,
            "new_invoice",
            {
                "payment_hash": key,
                "currency": "Fibd",
                "amount": hex(amount),
                "hash_algorithm": "sha256",
                "expiry": hex(INVOICE_TTL),
                "description": "AdGlance response",
            },
        )
        return result["invoice_address"]

    def send(self, key, invoice):
        require(
            re.fullmatch("fibd[a-z0-9]+", invoice.lower()), "Expected a development CKB invoice."
        )
        payment = self.rpc(0, "send_payment", {"invoice": invoice})
        require(payment["payment_hash"] == key, "Unexpected payment hash. Check the local nodes.")

    def observe(self, key):
        invoice = self.rpc(1, "get_invoice", {"payment_hash": key})
        payment = self.rpc(0, "get_payment", {"payment_hash": key})
        return payment["status"], invoice["status"], int(payment.get("fee") or "0x0", 16)

    def release(self, key, secret):
        self.rpc(1, "settle_invoice", {"payment_hash": key, "payment_preimage": secret})

    def cancel(self, key):
        self.rpc(1, "cancel_invoice", {"payment_hash": key})

"""Settle ad responses and reconcile uncertain transfers against the original invoice."""

import base64
import hashlib
import hmac
import json
import os
import re
import secrets
import sqlite3
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone

from fiber import SHANNONS, Unavailable, require

INVITE_WINDOW = 3600
RESPONSE_WINDOW = 600
DONE = {"cancelled", "expired", "failed", "paid", "returned"}


class Problem(Exception):
    def __init__(self, message, status=400):
        self.status = status
        super().__init__(message)


def check(ok, message, status=400):
    if not ok:
        raise Problem(message, status)


def digest(value):
    return hashlib.sha256(value if isinstance(value, bytes) else value.encode()).hexdigest()


def iso(ts):
    return (
        datetime.fromtimestamp(ts, timezone.utc)
        .isoformat(timespec="milliseconds")
        .replace("+00:00", "Z")
    )


def line(value, limit):
    check(isinstance(value, str), "Enter the required text.")
    value = value.strip().replace("\r\n", "\n")
    check(
        0 < len(value) <= limit
        and not re.search(r"[\x00-\x09\x0b-\x1f\x7f]|-->|\n\s*\n", value)
        and len(value.splitlines()) <= 2,
        f"Enter one or two lines, up to {limit} characters.",
    )
    return value


class Jobs:
    """One process owns a dedicated channel. SQLite records intent before RPC calls."""

    def __init__(self, root, fiber):
        root.mkdir(exist_ok=True, parents=True, mode=0o700)
        self.guard = (root / "instance.lock").open("a+b")
        try:
            if os.name == "nt":
                import msvcrt

                self.guard.seek(0)
                msvcrt.locking(self.guard.fileno(), msvcrt.LK_NBLCK, 1)
            else:
                import fcntl

                fcntl.flock(self.guard, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError:
            raise SystemExit("This workspace is already running.") from None
        key = root / "release.key"
        if not key.exists():
            if (root / "jobs.sqlite3").exists():
                raise SystemExit("Restore the original release.key before resuming this workspace.")
            with os.fdopen(os.open(key, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), "wb") as fd:
                fd.write(secrets.token_bytes(32))
                fd.flush()
                os.fsync(fd.fileno())
        self.secret = key.read_bytes()
        if len(self.secret) != 32:
            raise SystemExit("Invalid release.key. Restore the original file.")
        self.db = sqlite3.connect(root / "jobs.sqlite3", check_same_thread=False)
        self.db.execute("PRAGMA secure_delete=ON")
        self.db.execute("PRAGMA synchronous=FULL")
        self.db.execute("""CREATE TABLE IF NOT EXISTS jobs (
            id TEXT PRIMARY KEY, editor TEXT NOT NULL, invite TEXT UNIQUE NOT NULL,
            info TEXT NOT NULL)""")
        self.lock = threading.RLock()
        self.node = fiber
        self.wakeup = threading.Event()

    def derive(self, purpose, ident):
        return hmac.digest(self.secret, (purpose + "|" + ident).encode(), "sha256")

    def invitation(self, job):
        return base64.urlsafe_b64encode(self.derive("invite", job["id"])).decode().rstrip("=")

    def preimage(self, job):
        # Recovered from the private server key and an independent random seed after restart.
        return self.derive("payment", job["nonce"])

    def write(self, job):
        with self.db:
            self.db.execute("UPDATE jobs SET info=? WHERE id=?", (json.dumps(job), job["id"]))

    def rows(self, owner=None):
        condition = "" if owner is None else " WHERE editor=?"
        rows = self.db.execute(
            "SELECT info FROM jobs" + condition + " ORDER BY rowid DESC",
            () if owner is None else (owner,),
        )
        return [json.loads(x[0]) for x in rows]

    def decline(self, job, expired=False):
        if job["state"] in {"expired", "failed", "cancelled"} or job.get("cancel"):
            return
        check(not job.get("original"), "The response was already submitted.", 409)
        job.update(cancel="expired" if expired else "cancelled", purge=True, error="")
        if job["phase"] in {"invited", "prepare", "reserved"}:
            job.pop("address", None)
            for part in job.get("parts", []):
                part.pop("address", None)
                part["phase"] = job["cancel"]
            job.update(state=job["cancel"], phase=job["cancel"])
        else:
            job.update(state="cancelling")
        self.write(job)

    def expire(self, job):
        if time.time() >= job["deadline"] and job["phase"] not in DONE and not job.get("original"):
            self.decline(job, True)

    def reconcile(self, job):
        """Advance one durable payment. No recovery path replays send_payment."""
        if job.get("parts"):
            return self.reconcile_split(job)
        if job.get("personal"):
            return self.reconcile_personal(job)
        phase, key = job["phase"], job["paymentHash"]
        if phase == "creating":
            # Only a successful return from invoice() can reach the sending phase.
            # A crash here can leave an unpaid invoice, never a debit.
            job.update(
                state="failed",
                phase="failed",
                error="The invoice could not be created. No payment was sent.",
            )
            return
        require(self.node.connected, self.node.note)
        require(
            job["channel"] == self.node.identity,
            "Reconnect the original local channel to check this payment.",
        )
        if phase == "prepare":
            before = self.node.balances()
            if before["editor"] < SHANNONS:
                job.update(
                    state="failed",
                    phase="failed",
                    error="The owner node needs more development CKB.",
                )
                return
            job.update(
                editorBefore=before["editor"],
                reviewerBefore=before["reviewer"],
                phase="creating",
                state="funding",
            )
            self.write(job)
            invoice = self.node.invoice(key, SHANNONS)
            job.update(phase="sending", invoiceStatus="Open")
            self.write(job)
            self.node.send(key, invoice)
            return

        payer, invoice, fee = self.node.observe(key)
        job.update(payerStatus=payer, invoiceStatus=invoice, fee=fee, error="")
        success = (payer, invoice) == ("Success", "Paid")
        returned = payer == "Failed" and invoice in {"Cancelled", "Expired"}
        if success or returned:
            require(
                not success or job.get("original"),
                "Unexpected settlement. Check the local channel.",
            )
            after = self.node.balances()
            expected = SHANNONS if success else 0
            require(
                after["editor"] == job["editorBefore"] - expected - (fee if success else 0)
                and after["reviewer"] == job["reviewerBefore"] + expected,
                "Balances differ from the receipt. Check for another transfer on this channel.",
            )
            result = (
                "paid"
                if success
                else job.get("cancel", "expired" if invoice == "Expired" else "failed")
            )
            if result == "failed":
                job["error"] = "Payment did not go through. No transfer was made."
            job.update(
                editorAfter=after["editor"],
                reviewerAfter=after["reviewer"],
                state=result,
                phase=result,
            )
            return

        now = time.time()
        if job.get("cancel") or (payer == "Failed" and invoice == "Open"):
            job["state"] = "cancelling"
            if invoice in {"Received", "Open"} and now >= job.get("retryAt", 0):
                job["retryAt"] = now + 5
                self.write(job)
                self.node.cancel(key)
        elif payer == "Inflight" and invoice == "Received":
            if phase == "release":
                job["state"] = "settling"
                if now >= job.get("retryAt", 0):
                    secret = self.preimage(job)
                    require(
                        key == "0x" + digest(secret),
                        "Restore the original release key to finish payment.",
                    )
                    job["retryAt"] = now + 5
                    self.write(job)
                    self.node.release(key, "0x" + secret.hex())
            else:
                job.update(state="held", phase="held")
        elif phase == "sending" and invoice == "Open" and payer in {"Created", "Inflight"}:
            job["state"] = "funding"
        else:
            job["state"] = "checking"

    def tick(self):
        urgent = False
        with self.lock:
            sends = []
            for job in self.rows():
                if job["phase"] in DONE:
                    continue
                self.expire(job)
                if job["phase"] in DONE or job["phase"] == "invited":
                    continue
                previous = json.loads(json.dumps(job)) if job.get("parts") else job.copy()
                try:
                    if self.reconcile(job):
                        sends.append(job)
                        continue
                except Unavailable as exc:
                    job.update(state="checking", error=str(exc))
                except (ValueError, KeyError, TypeError, OSError):
                    job.update(
                        state="checking",
                        error="Check your local nodes. The payment will be checked again.",
                    )
                if job != previous:
                    self.write(job)
                urgent |= job["state"] in {"funding", "settling", "cancelling"}
            if sends:
                # Only the coordinator writes SQLite. Each send intent is durable
                # before workers issue independent direct-channel RPC requests.
                require(
                    len({self.outgoing(j)["channel"] for j in sends}) == len(sends),
                    "Check overlapping reservations.",
                )
                wave = secrets.token_hex(8)
                with ThreadPoolExecutor(max_workers=min(len(sends), 16)) as pool:
                    for result in pool.map(self.send_reserved, sends):
                        self.outgoing(result)["wave"] = wave
                        self.write(result)
                urgent = True
        return urgent

    def run(self):
        while True:
            try:
                self.node.poll()
                urgent = self.tick()
            except Exception:
                # Keep the watchdog alive. No raw exceptions or capabilities in logs.
                self.node.note = "Could not check payments. Check the workspace and local nodes."
                self.node.connected = urgent = False
            self.wakeup.wait(0.25 if urgent else 1.5)
            self.wakeup.clear()

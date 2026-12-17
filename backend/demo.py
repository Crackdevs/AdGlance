"""Local, isolated judge demo. Never touches a business database, network or payment worker."""

import base64
import hashlib
import json
import os
from pathlib import Path
import tempfile
import threading
import time

from fiber import Fiber
from studies import Studies
from jobs import check, iso
from recruitment import listings

ROOT = Path(__file__).resolve().parents[1]
RUNNING = threading.Lock()
TOPICS = ("Developer tools", "Crypto wallets", "Food & drink")
PLACES = 25


def match_run(size):
    check(type(size) is int and size in (100, 1000, 10000), "Choose a supported sample size.")
    with tempfile.TemporaryDirectory() as temp:
        db = Studies(Path(temp), Fiber(False))
        try:
            db.directory_enabled = True
            ids = []
            for topic in TOPICS:
                target = dict(topic=topic, city="", age="", gender="")
                ident = db.new(
                    "test",
                    dict(
                        automatic=True,
                        title="Test run",
                        offer="Test",
                        audience="",
                        goal=PLACES,
                        target=target,
                        image=base64.b64encode(bytes.fromhex("ffd8ffffd9")).decode(),
                        action="Download",
                        paid=False,
                        prior="",
                    ),
                    "host",
                )["id"]
                ids.append(ident)

            def board():
                return sorted(
                    s["category"] for s in listings(db, "https://pilot.example")["studies"]
                )

            initial = board()
            if initial != sorted(TOPICS) or db.operations("test")["sent"]:
                raise RuntimeError("Unexpected initial state")
            # Exercise real consent, channel attribution and the inbox separately from the bulk load.
            first = db.panel(
                "signup",
                "save",
                dict(
                    age="25–34",
                    gender="",
                    city="",
                    topics=[TOPICS[0]],
                    via="community",
                    consent=True,
                ),
                community=True,
            )
            if len(first["offers"]) != 1 or db.operations("test")["channels"][0]["enrolled"] != 1:
                raise RuntimeError("Failed first signup")
            db.panel("signup", "leave", {}, community=True)
            with db.db:
                db.db.execute("DELETE FROM deliveries WHERE member='signup'")
            # Controlled workload. Bulk load test rows directly, without expanding public enrollment.
            now = time.time()

            def rows():
                for i in range(size):
                    topic = TOPICS[i % 10] if i % 10 < 3 else "Travel & transport"
                    yield (
                        str(i),
                        json.dumps(
                            dict(age="25–34", gender="", city="", topics=[topic], fiber=False)
                        ),
                        now,
                    )

            with db.db:
                db.db.executemany("INSERT INTO members VALUES (?,?,?)", rows())
            t = time.perf_counter()
            before = db.dispatch()
            elapsed = (time.perf_counter() - t) * 1000
            for ident in ids:
                tickets = db.db.execute(
                    "SELECT member,ticket FROM deliveries WHERE study=? AND state='pending' ORDER BY rowid LIMIT 5",
                    (ident,),
                ).fetchall()
                for member, ticket in tickets:
                    db.mark(member, ticket, "skip")
            t = time.perf_counter()
            after = db.dispatch()
            refill = (time.perf_counter() - t) * 1000
            audience = []
            verified = set()
            for i, ident in enumerate(ids):
                a, b = before[ident], after[ident]
                invites = list(
                    db.db.execute("SELECT member,state FROM deliveries WHERE study=?", (ident,))
                )
                for member, state in invites:
                    if member in verified or int(member) % 10 != i:
                        raise RuntimeError("Repeated or off-target delivery")
                    verified.add(member)
                if b["pending"] > PLACES or b["skipped"] != 5 or b["done"] or b["paid"]:
                    raise RuntimeError("Unexpected response or payout")
                audience.append(
                    dict(
                        topic=TOPICS[i],
                        goal=PLACES,
                        eligible=size // 10,
                        initial=a["sent"],
                        passed=b["skipped"],
                        replaced=b["sent"] - a["sent"],
                        pending=b["pending"],
                        shortfall=b["uncovered"],
                    )
                )
            return dict(
                at=iso(time.time()),
                synthetic=True,
                size=size,
                campaigns=audience,
                firstSignupInvites=len(first["offers"]),
                topicsBefore=initial,
                topicsAfter=board(),
                matchingMs=round(elapsed, 2),
                refillMs=round(refill, 2),
                responses=0,
                transfers=0,
            )
        finally:
            db.db.close()
            db.guard.close()


def run(data):
    check(
        set(data) == {"size", "batch"}
        and type(data.get("batch")) is int
        and data["batch"] in (25, 100, 500),
        "Choose a supported benchmark.",
    )
    check(
        RUNNING.acquire(blocking=False),
        "A check is already running. Please try again shortly.",
        409,
    )
    try:
        result = match_run(data["size"])
        debugger = os.environ.get("ADGLANCE_DEBUGGER", "")
        if debugger and Path(debugger).is_absolute() and Path(debugger).is_file():
            import sys

            contract = str(ROOT / "contract")
            if contract not in sys.path:
                sys.path.insert(0, contract)
            from batches import trials

            proof = trials(debugger, data["batch"])
            mode = "executed"
        else:
            cases = json.loads((ROOT / "contract/batch-results.json").read_text(encoding="utf8"))
            proof = next(r for r in cases if r["records"] == data["batch"])
            check(
                hashlib.sha256((ROOT / "contract/batch").read_bytes()).hexdigest()
                == proof["binary"],
                "The included results belong to another build. Rerun the verifier.",
                409,
            )
            mode = "recorded"
        return dict(matching=result, verifier=proof, mode=mode)
    finally:
        RUNNING.release()

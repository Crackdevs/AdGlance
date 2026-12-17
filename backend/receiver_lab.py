"""Opt-in, loopback-only benchmark with scripted profiles and actual local Fiber RPCs."""

import json
import secrets
import time
import threading
from concurrent.futures import ThreadPoolExecutor
from channels import verify, paired
from fiber import SHANNONS, require, call, VERSION
from jobs import check, iso, DONE, digest
from studies import Studies

TOPIC = "Food & drink"
PROFILE = dict(age="25–34", city="", gender="", topics=[TOPIC], fiber=True)
ANSWERS = ["First box is 20% off", "Strawberry soda", "I don’t remember"]


def balances(f, info):
    pairs = [paired(f, info, i) for i in range(1, 5)]
    require(
        all(pairs) and len({p["channel"] for p in pairs}) == 4,
        "Waiting for four confirmed channels.",
    )
    return pairs


def new_invoice(f, i):
    invoice = f.rpc(
        i,
        "new_invoice",
        dict(
            amount=hex(SHANNONS),
            currency="Fibd",
            expiry=hex(3600),
            hash_algorithm="sha256",
            allow_mpp=False,
            description="AdGlance disposable devnet test",
        ),
    )
    return invoice["invoice_address"], invoice["invoice"]["data"]["payment_hash"]


def execute(folder, image, progress):
    started = time.time()
    progress("Checking seven local nodes")
    f, info = verify()
    require(f.poll() and len(f.receivers) == 3, "Three ready channels required.")
    initial = balances(f, info)
    height = int(call(8114, "get_tip_block_number", []), 16)
    db = Studies(folder, f)
    try:

        def launch(goal):
            return db.new(
                "operator",
                dict(
                    title="AdGlance devnet check",
                    offer="First soda box 20% off",
                    action="Shop now",
                    goal=goal,
                    automatic=True,
                    paid=True,
                    image=image,
                    prior="",
                    audience="",
                    target=dict(city="", gender="", age="", topic=TOPIC),
                ),
                "host",
            )["id"]

        def claim(i, invoice):
            key = "profile" + str(i)
            panel = db.panel(key, "save", PROFILE)
            require(len(panel["offers"]) == 1, "Expected one matched offer per profile.")
            ticket = panel["offers"][0]["key"]
            db.panel(key, "opened", dict(key=ticket))
            token = db.panel(key, "claim", dict(key=ticket, invoice=invoice))["invite"]
            return lambda action, data={}: db.play(token, "isolated", action, data, key)

        progress("Matching three scripted profiles")
        ident = launch(3)
        requests = [new_invoice(f, i) for i in range(2, 5)]
        require(len(set(k for _, k in requests)) == 3, "Fresh invoice hashes are required.")
        sessions = [claim(i, a) for i, (a, k) in enumerate(requests)]
        require(
            db.study("operator", ident)["active"] == 3,
            "All places must be reserved before answering.",
        )
        progress("Three reservations · five-second test")
        for play in sessions:
            require(play("start")["image"] == image, "Creative mismatch.")
        time.sleep(5.05)
        for play in sessions:
            play("finish")
        progress("Submitting three answers")
        bodies = [dict(recall=text, action="Shop now", confusion="") for text in ANSWERS]
        with ThreadPoolExecutor(max_workers=3) as pool:
            list(pool.map(lambda idx: sessions[idx]("submit", bodies[idx]), range(3)))
        progress("Sending through three separate channels")
        db.tick()
        jobs = db.rows()
        require(
            len(jobs) == 3
            and len({j.get("wave") for j in jobs}) == 1
            and all(j.get("sentAt") for j in jobs),
            "Missing concurrent sends.",
        )
        require(
            all("recall" not in j for j in db.study("operator", ident)["jobs"]),
            "Answer exposed before confirmation.",
        )
        progress("Checking sender and receiver balances")
        for _ in range(160):
            db.tick()
            jobs = db.rows()
            if all(j["state"] == "paid" for j in jobs):
                break
            if any(j["phase"] == "replace" for j in jobs):
                break
            time.sleep(0.25)
        require(all(j["state"] == "paid" for j in jobs), "A reward has not been confirmed.")
        require(db.study("operator", ident)["delivery"]["paid"] == 3, "Missing paid response.")
        final = balances(f, info)
        require(initial[0] == final[0], "Control channel changed.")
        records = []
        for i, (_, key) in enumerate(requests, 2):
            a, b = initial[i - 1], final[i - 1]
            job = next(j for j in jobs if j["paymentHash"] == key)
            sender = f.rpc(0, "get_payment", dict(payment_hash=key))
            receiver = f.rpc(i, "get_invoice", dict(payment_hash=key))
            require(
                sender["status"] == "Success"
                and receiver["status"] == "Paid"
                and int(sender["fee"], 16) == 0
                and a["channel"] == b["channel"] == job["channel"]
                and a["sender"] - b["sender"] == SHANNONS
                and b["receiver"] - a["receiver"] == SHANNONS,
                "Unconfirmed end-to-end reward.",
            )
            records.append(
                dict(
                    receiver=i - 1,
                    reference=digest(key)[:12],
                    sentAt=iso(job["sentAt"]),
                    acknowledgedAt=iso(job["ackAt"]) if job.get("ackAt") else None,
                    verifiedAt=iso(job["settledAt"]),
                    senderBefore=a["sender"],
                    senderAfter=b["sender"],
                    receiverBefore=a["receiver"],
                    receiverAfter=b["receiver"],
                    paymentStatus=sender["status"],
                    invoiceStatus=receiver["status"],
                    fee=0,
                    amount=SHANNONS,
                )
            )
        # Replay the exact same submission and prove no new beneficiary was credited.
        for play, body in zip(sessions, bodies):
            require(play("submit", body)["state"] == "paid", "Replay check failed.")
        db.tick()
        for i in range(3):
            db.panel("profile" + str(i), "leave", {})
        progress("Checking a decline and duplicate submissions")
        launch(1)
        address, key = new_invoice(f, 2)
        decline = claim(3, address)
        require(decline("decline")["state"] == "cancelled", "Decline not accepted.")
        db.tick()
        status = f.rpc(2, "get_invoice", dict(payment_hash=key))["status"]
        require(status == "Open", "Declined invoice was touched.")
        f.rpc(2, "cancel_invoice", dict(payment_hash=key))
        require(
            f.rpc(2, "get_invoice", dict(payment_hash=key))["status"] == "Cancelled",
            "Cancellation pending.",
        )
        require(final == balances(f, info), "Balance changed on decline or replay.")
        first = min(j["sentAt"] for j in jobs)
        last = max(j["settledAt"] for j in jobs)
        overlap = min(j.get("ackAt", 0) for j in jobs) - max(j["sentAt"] for j in jobs)
        return dict(
            result="pass",
            network="devnet",
            version=VERSION,
            scriptedProfiles=True,
            operatorControlled=True,
            startedAt=iso(started),
            completedAt=iso(time.time()),
            height=height,
            nodes=7,
            receiverCount=3,
            distinctInvoices=3,
            concurrentReservations=3,
            oneDispatch=True,
            overlappingSendRequests=overlap > 0,
            overlapMs=round(max(0, overlap) * 1000, 3),
            sendToVerificationMs=round((last - first) * 1000, 2),
            totalTestCKB=3,
            fees=0,
            declineTestCKB=0,
            replayTestCKB=0,
            controlUnchanged=True,
            unit="shannons",
            receipts=records,
        )
    finally:
        db.db.close()
        db.guard.close()


class Lab:
    def __init__(self, root, jobs):
        self.root = root
        self.jobs = jobs
        self.lock = threading.Lock()
        self.file = root / "verified.json"
        self.last = json.loads(self.file.read_text()) if self.file.exists() else None
        self.partner_file = root / "partner-multi-verified.json"
        self.partner_last = (
            json.loads(self.partner_file.read_text()) if self.partner_file.exists() else None
        )
        jobs.partner_lab = True
        self.busy = False
        self.phase = ""
        self.failed = (root / "pending").exists()
        self.root.mkdir(parents=True, exist_ok=True)
        jobs.lab_busy = self.failed

    def state(self, partner=False):
        with self.lock:
            return dict(
                running=self.busy,
                stage=self.phase,
                failed=self.failed,
                last=self.partner_last if partner else self.last,
            )

    def start(self, body, partner=False):
        import base64

        terms = (
            body.get("responses") == 3 and body.get("shares") == [70000000, 20000000, 10000000]
            if partner
            else body.get("receivers") == 3 and body.get("testCkbEach") == 1
        )
        check(terms and isinstance(body.get("image"), str), "Confirm the reward amounts and image.")
        photo = base64.b64decode(body["image"], validate=True)
        check(
            photo.startswith(b"\xff\xd8\xff")
            and photo.endswith(b"\xff\xd9")
            and len(photo) <= 3500000,
            "Invalid image.",
        )
        with self.jobs.lock, self.lock:
            check(
                not partner or self.jobs.split_ready(), "Wait for the two service receivers.", 409
            )
            check(
                not self.busy
                and not self.failed
                and self.jobs.routed()
                and len(self.jobs.node.receivers) == 3,
                "Check the dedicated receiver channels first.",
                409,
            )
            check(
                not any(not j["unpaid"] and j["phase"] not in DONE for j in self.jobs.rows()),
                "Finish the active funded test before running the demo.",
                409,
            )
            run = secrets.token_hex(8)
            with (self.root / "pending").open("x") as fp:
                fp.write(run)
            self.jobs.lab_busy = self.busy = True
            self.phase = "Starting the local run"
            threading.Thread(
                target=self.work, args=(run, body["image"], partner), daemon=True
            ).start()
        return self.state(partner)

    def work(self, run, image, partner=False):
        def update(stage):
            with self.lock:
                self.phase = stage

        try:
            if partner:
                from partner_lab import execute_partner

                result = execute_partner(self.root / run, image, update)
            else:
                result = execute(self.root / run, image, update)
            temp = self.root / "checked.tmp"
            temp.write_text(json.dumps(result, indent=2) + "\n", encoding="utf8")
            temp.replace(self.partner_file if partner else self.file)
            (self.root / "pending").unlink()
            with self.lock:
                if partner:
                    self.partner_last = result
                else:
                    self.last = result
        except Exception as exc:
            with self.lock:
                self.failed = True
            print("Receiver check stopped during", self.phase, type(exc).__name__, flush=True)
        finally:
            with self.jobs.lock, self.lock:
                self.busy = False
                self.jobs.lab_busy = self.failed

"""A single three-reader campaign, using real Fiber devnet invoices on seven local nodes."""

import time
from html import escape
from concurrent.futures import ThreadPoolExecutor
from fiber import SHANNONS, VERSION, require
from channels import verify, paired
from studies import Studies
from jobs import iso
from receiver_lab import PROFILE, TOPIC, ANSWERS
from shares import AMOUNTS


def snapshot(f, info):
    pairs = [paired(f, info, n) for n in range(1, 7)]
    require(all(pairs) and len({p["channel"] for p in pairs}) == 6, "Six clear channels required.")
    return pairs


def audit(db, jobs, start, final):
    """Validate each channel's receipt sequence, including both pooled destinations."""
    require(
        len(jobs) == 3
        and len({j["study"] for j in jobs}) == 1
        and len({j["reviewer"] for j in jobs}) == 3
        and all(j["state"] == "paid" and len(j["parts"]) == 3 for j in jobs),
        "Expected three paid readers.",
    )
    require(start[0] == final[0], "Control channel changed.")
    parts = [p for j in jobs for p in j["parts"]]
    require(len({p["paymentHash"] for p in parts}) == 9, "Invoice reuse.")
    require(
        {j["parts"][0]["receiver"] for j in jobs} == {2, 3, 4}, "Expected three different readers."
    )
    for j in jobs:
        for i, p in enumerate(j["parts"]):
            require(
                p["phase"] == "paid"
                and p["amount"] == AMOUNTS[i]
                and (i == 0 or p["receiver"] == 4 + i),
                "Incorrect payout.",
            )
            key = dict(payment_hash=p["paymentHash"])
            result = db.node.rpc(0, "get_payment", key)
            invoice = db.node.rpc(p["receiver"], "get_invoice", key)
            require(
                result["payment_hash"] == p["paymentHash"]
                and result["status"] == "Success"
                and int(result["fee"], 16) == 0
                and invoice["status"] == "Paid",
                "Unconfirmed invoice.",
            )
    for n in range(2, 7):
        a, b = start[n - 1], final[n - 1]
        entries = [p for p in parts if p["receiver"] == n]
        expected = AMOUNTS[0] if n <= 4 else 3 * AMOUNTS[n - 4]
        require(
            a["channel"] == b["channel"]
            and a["sender"] - b["sender"] == b["receiver"] - a["receiver"] == expected,
            "Channel totals did not match.",
        )
        sender, receiver = a["sender"], a["receiver"]
        for p in sorted(entries, key=lambda x: x["receiverBefore"]):
            require(
                p["channel"] == a["channel"]
                and sender == p["senderBefore"]
                and receiver == p["receiverBefore"]
                and sender - p["senderAfter"] == p["receiverAfter"] - receiver == p["amount"],
                "Receipt gap.",
            )
            sender, receiver = p["senderAfter"], p["receiverAfter"]
        require((sender, receiver) == (b["sender"], b["receiver"]), "Incomplete receipt trail.")
    readers = [j["parts"][0] for j in jobs]
    overlap = min(p.get("ackAt", 0) for p in readers) - max(p["sentAt"] for p in readers)
    receipts = [
        dict(db.public_share(p), reader=j["parts"][0]["receiver"] - 1)
        for j in sorted(jobs, key=lambda r: r["parts"][0]["receiver"])
        for p in j["parts"]
    ]
    return dict(
        result="pass",
        network="devnet",
        version=VERSION,
        operatorControlled=True,
        scriptedProfiles=True,
        nodes=7,
        campaigns=1,
        completed=3,
        distinctParticipantReceivers=3,
        distinctInvoices=len(receipts),
        fees=0,
        controlUnchanged=True,
        participantDispatchGroups=len({p["wave"] for p in readers}),
        overlappingReaderSends=overlap > 0,
        readerOverlapMs=round(max(0, overlap) * 1000, 3),
        completedAt=iso(time.time()),
        total=3 * SHANNONS,
        unit="shannons",
        receipts=receipts,
        totals=dict(zip(("participant", "partner", "platform"), (3 * x for x in AMOUNTS))),
    )


def execute_partner(folder, image, progress):
    progress("Checking seven local Fiber nodes")
    f, info = verify()
    require(
        f.poll() and len(f.receivers) == 3 and len(f.service_receivers) == 2,
        "Five local receivers required.",
    )
    start = snapshot(f, info)
    db = Studies(folder, f)
    db.partner_lab = True
    try:
        card = db.placements(
            "publisher", "publisherProfile", "create", dict(name="The Lunch Club")
        )["placements"][0]
        ident = db.new(
            "advertiser",
            dict(
                automatic=True,
                partners=True,
                paid=True,
                goal=3,
                image=image,
                title="Soda campaign",
                offer="First box 20% off",
                action="Shop now",
                prior="",
                audience="",
                target=dict(city="", gender="", age="", topic=TOPIC),
            ),
            "host",
        )["id"]

        def campaign():
            return db.study("advertiser", ident)

        def report():
            return db.placements("publisher", "publisherProfile")["placements"][0]

        progress("Checking the campaign topic on the signup card")
        require(
            campaign()["delivery"]["sent"] == 0
            and escape(TOPIC).encode() in db.partner_card(card["code"], None),
            "Expected an empty audience and an open placement.",
        )
        require(not db.panel("organic", "save", PROFILE)["offers"], "Unattributed member invited.")

        def claim(member):
            profile = db.panel(
                member, "save", dict(PROFILE, publisher=card["code"], partnerConsent=True)
            )
            require(
                len(profile["offers"]) == 1 and profile["offers"][0]["partner"],
                "Expected a partner invitation.",
            )
            key = profile["offers"][0]["key"]
            db.panel(member, "opened", dict(key=key))
            token = db.panel(member, "claim", dict(key=key))["invite"]
            return lambda action, body=None: db.play(token, "local", action, body or {}, member)

        progress("Checking a decline before any payment")
        decline = claim("pass")
        require(decline("decline")["state"] == "cancelled", "Decline failed.")
        db.tick()
        require(
            snapshot(f, info) == start and report()["earned"] == 0, "A decline changed a balance."
        )
        progress("Matching three readers from The Lunch Club")
        sessions = [claim("reader" + str(i)) for i in range(3)]
        require(campaign()["active"] == 3, "Three reservations required.")
        for play in sessions:
            require(play("start")["image"] == image, "Creative mismatch.")
        progress("Showing the same ad to three readers for five seconds")
        time.sleep(5.05)
        for play in sessions:
            play("finish")
        answers = [
            dict(recall=text, action="Shop now" if i < 2 else "Other / not sure", confusion="")
            for i, text in enumerate(ANSWERS)
        ]
        with ThreadPoolExecutor(max_workers=3) as pool:
            list(pool.map(lambda n: sessions[n]("submit", answers[n]), range(3)))
        for _ in range(180):
            jobs = [j for j in db.rows() if j.get("original")]
            count = sum(p["phase"] == "paid" for j in jobs for p in j["parts"])
            require(
                all("recall" not in j for j in campaign()["jobs"] if j["state"] != "paid"),
                "Early disclosure.",
            )
            if count == 9:
                break
            progress(f"Verifying Fiber payments · {count} of 9 confirmed")
            db.tick()
            time.sleep(0.22)
        progress("Reconciling nine invoices and the publisher statement")
        final = snapshot(f, info)
        result = audit(db, jobs, start, final)
        require(
            result["participantDispatchGroups"] == 1 and campaign()["delivery"]["paid"] == 3,
            "Missing participant dispatch or response.",
        )
        for play, body in zip(sessions, answers):
            require(play("submit", body)["state"] == "paid", "Replay failed.")
        db.tick()
        publisher = report()
        require(
            final == snapshot(f, info)
            and publisher["earned"] == 3 * AMOUNTS[1]
            and len(publisher["receipts"]) == 3
            and publisher["joined"] == 4
            and publisher["completed"] == 3,
            "Unexpected credit or new transfer.",
        )
        return dict(
            result,
            publisher=card["name"],
            startedWith=0,
            joined=publisher["joined"],
            concurrentReservations=3,
            declined=1,
            declineAmount=0,
            replays=3,
            replayAmount=0,
            partnerCredits=publisher["earned"],
        )
    finally:
        db.db.close()
        db.guard.close()

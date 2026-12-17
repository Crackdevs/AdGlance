"""Three distinct Fiber invoices for the private partner demo. Integer shannons only."""

import time
import subprocess
from jobs import DONE, check, digest, iso
from fiber import SHANNONS, require, Unavailable
from rewards import read_invoice, request
from channels import paired, verify

ROLES = ("Participant", "Partner", "AdGlance")
AMOUNTS = (70_000_000, 20_000_000, 10_000_000)
assert sum(AMOUNTS) == SHANNONS


def locked_channels(jobs):
    return {
        p["channel"]
        for j in jobs
        if j["phase"] not in DONE and j.get("personal")
        for p in j.get("parts", [j])
    }


def invoice_hashes(rows):
    return {
        k
        for j in rows
        for p in j.get("parts", [j])
        for k in [p.get("paymentHash"), *p.get("past", [])]
        if k
    }


class Shares:
    def split_ready(self):
        return bool(
            self.partner_lab
            and self.routed()
            and len(self.node.receivers) == 3
            and len(getattr(self.node, "service_receivers", {})) == 2
        )

    def public_share(self, p):
        receipt = dict(role=p["role"], amount=p["amount"], status=p["phase"])
        if p["phase"] == "paid":
            receipt.update(
                reference=digest(p["paymentHash"])[:12],
                verifiedAt=iso(p["settledAt"]),
                paymentStatus="Success",
                invoiceStatus="Paid",
                fee=0,
                **{
                    k: p[k]
                    for k in ("senderBefore", "receiverBefore", "senderAfter", "receiverAfter")
                },
            )
        return receipt

    def split_routes(self):
        require(
            self.partner_lab and self.node.connected and self.node.participant_mode,
            "Partner payments require the private seven-node lab.",
        )
        f, info = verify(self.node)
        require(
            f.poll() and self.split_ready(), "Check the original AdGlance development channels."
        )
        return f, info

    def share_invoice(self, f, info, index, used, receiver):
        amount = AMOUNTS[index]
        # Service channels can already be settling a different reader's share.
        # Their exact starting balance is read only when this job owns the send slot.
        routes = f.receivers if index == 0 else f.service_receivers
        channel = routes.get(info[receiver]["pubkey"])
        require(channel, "Wait for available partner capacity.")
        if index == 0:
            pair = paired(f, info, receiver)
            require(
                pair and pair["channel"] == channel and pair["sender"] >= amount,
                "Check participant capacity.",
            )
        raw = f.rpc(
            receiver,
            "new_invoice",
            dict(
                amount=hex(amount),
                currency="Fibd",
                expiry=hex(3600),
                hash_algorithm="sha256",
                allow_mpp=False,
                description="AdGlance local split",
            ),
        )
        address = raw["invoice_address"]
        payee, key, expiry = read_invoice(f, address, amount=amount)
        require(
            key not in used
            and payee == info[receiver]["pubkey"]
            and routes.get(payee) == channel
            and raw["invoice"]["data"]["payment_hash"] == key,
            "Check the assigned receiver and invoice.",
        )
        preview = f.rpc(0, "send_payment", request(address, True))
        require(
            int(preview["fee"], 16) == 0 and preview["payment_hash"] == key,
            "A direct zero-fee route is required.",
        )
        return dict(
            role=ROLES[index],
            amount=amount,
            receiver=receiver,
            channel=channel,
            payee=payee,
            paymentHash=key,
            invoiceEnd=expiry,
            address=address,
            phase="reserved",
            attempt=1,
        )

    def reserve_split(self, j):
        check(self.split_ready(), "Start the seven-node local partner demo.", 409)
        rows = self.rows()
        occupied = locked_channels(rows)
        occupied.update(
            row["parts"][0]["channel"]
            for row in rows
            if row.get("parts") and row["study"] == j["study"] and row["state"] == "paid"
        )
        try:
            f, info = self.split_routes()
            reader = next(
                (n for n in (2, 3, 4) if f.receivers.get(info[n]["pubkey"]) not in occupied), None
            )
            check(reader is not None, "Wait for a free participant channel for this campaign.", 409)
            used = invoice_hashes(rows)
            parts = []
            for index, destination in enumerate((reader, 5, 6)):
                p = self.share_invoice(f, info, index, used, destination)
                used.add(p["paymentHash"])
                parts.append(p)
            require(len({p["channel"] for p in parts}) == 3, "Use three different channels.")
        except (Unavailable, OSError, KeyError, TypeError, ValueError, subprocess.SubprocessError):
            check(
                False, "Couldn’t prepare three separate local invoices. No payment was sent.", 409
            )
        j.update(
            parts=parts, phase="reserved", state="held", personal=True, deadline=time.time() + 600
        )

    def reconcile_split(self, j):
        """Confirm the participant first. Each leg crosses a durable, one-way send boundary."""
        if j["phase"] == "reserved":
            return
        require(
            self.partner_lab and self.node.connected and self.node.participant_mode,
            "Reconnect the local lab.",
        )
        f = self.node
        i = next(i for i, p in enumerate(j["parts"]) if p["phase"] != "paid")
        p = j["parts"][i]
        receiver = p.get("receiver", i + 2)
        routes = f.receivers if i == 0 or "receiver" not in p else f.service_receivers
        require(
            (p["role"], p["amount"]) == (ROLES[i], AMOUNTS[i])
            and routes.get(p["payee"]) == p["channel"],
            "Reconnect the original receiver.",
        )
        if p["phase"] != "checking" and any(
            other["id"] != j["id"]
            and other["phase"] not in DONE
            and any(
                part["channel"] == p["channel"] and part["phase"] == "checking"
                for part in other.get("parts", [])
            )
            for other in self.rows()
        ):
            return
        info = {k: f.rpc(k, "node_info") for k in (0, receiver)}
        require(info[receiver]["pubkey"] == p["payee"], "Check the original receiver identity.")
        if p["phase"] == "failed" or (
            p["phase"] == "reserved" and p["invoiceEnd"] <= time.time() + 30
        ):
            require(
                p["attempt"] < 2,
                "A share needs review. Confirm the original invoices before proceeding.",
            )
            replacement = self.share_invoice(f, info, i, invoice_hashes(self.rows()), receiver)
            require(replacement["channel"] == p["channel"], "Original channel required.")
            replacement.update(
                attempt=p["attempt"] + 1, past=[*p.get("past", []), p["paymentHash"]]
            )
            j["parts"][i] = p = replacement
        pair = paired(f, info, receiver)
        require(pair and pair["channel"] == p["channel"], "Waiting for both nodes to agree.")
        key = p["paymentHash"]
        j.update(state="settling", error="")
        if p["phase"] == "reserved":
            require(pair["sender"] >= p["amount"], "Waiting for channel capacity.")
            p.update(phase="checking", senderBefore=pair["sender"], receiverBefore=pair["receiver"])
            self.write(j)
            # Only a newly committed transition can enter the concurrent send queue.
            return True
        require(p["phase"] == "checking", "Unknown split status.")
        sender = f.rpc(0, "get_payment", dict(payment_hash=key))
        receiver = f.rpc(receiver, "get_invoice", dict(payment_hash=key))
        require(
            sender["payment_hash"] == key and int(sender["fee"], 16) == 0,
            "Waiting for the original fee-free transfer.",
        )
        p.pop("address", None)
        if sender["status"] == "Failed" and receiver["status"] in {"Open", "Expired", "Cancelled"}:
            require(
                pair["sender"] == p["senderBefore"] and pair["receiver"] == p["receiverBefore"],
                "Balance mismatch after failure. No retry.",
            )
            p.update(phase="failed")
            return
        require(
            sender["status"] == "Success"
            and receiver["status"] == "Paid"
            and p["senderBefore"] - pair["sender"]
            == pair["receiver"] - p["receiverBefore"]
            == p["amount"],
            "Checking this share on both nodes. No duplicate send.",
        )
        p.update(
            phase="paid",
            senderAfter=pair["sender"],
            receiverAfter=pair["receiver"],
            settledAt=time.time(),
        )
        if i == 2:
            j.update(phase="paid", state="paid", payerStatus="Success", settledAt=time.time())

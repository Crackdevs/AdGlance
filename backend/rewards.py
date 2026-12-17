"""Automatic campaigns use receiver-issued invoices on a dedicated, isolated Fiber devnet."""

import re
import time
from fiber import Unavailable, SHANNONS, require
from jobs import Problem, check, DONE


def read_invoice(node, address, minimum=900, amount=SHANNONS):
    check(
        isinstance(address, str) and re.fullmatch(r"fibd[a-z0-9]{32,4092}", address),
        "Supply a one-use Fiber devnet invoice for 1 test CKB.",
    )
    try:
        raw = node.rpc(0, "parse_invoice", {"invoice": address})["invoice"]
        data = raw["data"]
        check(
            raw["currency"] == "Fibd" and int(raw["amount"], 16) == amount and raw.get("signature"),
            "Use a signed invoice for the exact devnet CKB amount.",
        )
        attrs = {}
        for attr in data["attrs"]:
            check(
                len(attr) == 1 and not set(attrs).intersection(attr), "Invalid invoice attributes."
            )
            attrs.update(attr)
        check(
            "udt_script" not in attrs and "fallback_addr" not in attrs, "Use native test CKB only."
        )
        start = int(data["timestamp"], 16) / 1000
        end = start + int(attrs["expiry_time"], 16)
        check(
            start <= time.time() + 60 and end >= time.time() + minimum,
            "Use a new invoice with at least 15 minutes remaining.",
        )
        payee = attrs["payee_public_key"]
        key = data["payment_hash"]
        check(
            re.fullmatch(r"0x[a-f0-9]{64}", key) and re.fullmatch(r"0[23][a-f0-9]{64}", payee),
            "Invalid invoice destination.",
        )
        return payee, key, end
    except (KeyError, ValueError, TypeError, AttributeError, Unavailable):
        raise Problem(
            "Couldn’t verify the devnet invoice. Check its signature, destination and expiry."
        ) from None


def request(address, dry):
    return {
        "invoice": address,
        "max_fee_amount": "0x0",
        "max_parts": "0x1",
        "allow_self_payment": False,
        "timeout": "0x78",
        "dry_run": dry,
    }


class Rewards:
    def reserve_personal(self, job, address, retry=False):
        check(self.routed(), "Participant channels are offline.", 409)
        others = [j for j in self.rows() if j["id"] != job["id"]]
        payee, key, end = read_invoice(self.node, address)
        check(not retry or payee == job["payee"], "Use the original receiver.", 409)
        from shares import locked_channels, invoice_hashes

        check(
            key not in invoice_hashes([job] + others),
            "That invoice has already been reserved. Use a fresh invoice.",
            409,
        )
        check(
            not any(
                j.get("payee") == payee and j["study"] == job["study"] and j["state"] == "paid"
                for j in others
            ),
            "This receiver already completed this campaign.",
            409,
        )
        channel = self.node.receivers.get(payee)
        check(channel, "Your invoice needs a direct participant channel on this devnet.", 409)
        check(
            channel not in locked_channels(others)
            and not any(
                j.get("personal")
                and j["phase"] not in DONE
                and (j.get("payee") == payee or j.get("channel") == channel)
                for j in others
            ),
            "Your receiver already has a pending reward. Use its current reservation first.",
            409,
        )
        try:
            balances = self.node.recipient_balances(payee, channel)
            check(
                balances["editor"] >= SHANNONS, "The participant channel needs more capacity.", 409
            )
            preview = self.node.rpc(0, "send_payment", request(address, True))
            check(
                int(preview["fee"], 16) == 0 and preview["payment_hash"] == key,
                "A zero-fee direct route is required.",
            )
        except (KeyError, ValueError, TypeError, Unavailable):
            raise Problem(
                "Fiber could not verify this route. No response has been requested.", 409
            ) from None
        if retry:
            job.setdefault("past", []).append(job["paymentHash"])
            for k in ("sentAt", "ackAt", "settledAt", "wave"):
                job.pop(k, None)
        job.update(
            personal=True,
            phase="reward" if retry else "reserved",
            state="settling" if retry else "held",
            deadline=time.time() + 600,
            address=address,
            paymentHash=key,
            payee=payee,
            channel=channel,
            invoiceEnd=end,
            fee=0,
            error="",
            payerStatus=None,
        )

    def reconcile_personal(self, j):
        if j["phase"] in {"reserved", "replace"}:
            return
        require(
            self.node.connected and getattr(self.node, "participant_mode", False),
            "Reconnect the participant devnet for payment verification.",
        )
        key = j["paymentHash"]
        if j["phase"] == "reward":
            if j["invoiceEnd"] <= time.time() + 30:
                j.update(phase="replace", state="checking", error="Waiting for a fresh invoice.")
                return
            before = self.node.recipient_balances(j["payee"], j["channel"])
            require(before["editor"] >= SHANNONS, "Waiting for channel capacity.")
            # Persist the irreversible boundary before handing the invoice to Fiber.
            j.update(
                phase="observe_reward",
                state="settling",
                editorBefore=before["editor"],
                reviewerBefore=before["reviewer"],
                error="",
            )
            self.write(j)
            return True  # Only this transition can enqueue a send. Recovery only observes.
        require(j["phase"] == "observe_reward", "Unknown reward status.")
        result = self.node.rpc(0, "get_payment", {"payment_hash": key})
        require(result["payment_hash"] == key, "Waiting for a matching payment status.")
        j.update(payerStatus=result["status"], state="settling", error="")
        if result["status"] not in {"Success", "Failed"}:
            return
        after = self.node.recipient_balances(j["payee"], j["channel"])
        delta = SHANNONS if result["status"] == "Success" else 0
        require(
            int(result["fee"], 16) == 0
            and after["editor"] == j["editorBefore"] - delta
            and after["reviewer"] == j["reviewerBefore"] + delta,
            "Waiting for both sides of the original channel to reconcile.",
        )
        j.pop("address", None)
        if delta:
            j.update(
                phase="paid",
                state="paid",
                editorAfter=after["editor"],
                reviewerAfter=after["reviewer"],
                settledAt=time.time(),
            )
        else:
            j.update(
                phase="replace",
                state="checking",
                error="Transfer failed. Waiting for a fresh invoice.",
            )

    @staticmethod
    def outgoing(job):
        if not job.get("parts"):
            return job
        return next(p for p in job["parts"] if p["phase"] == "checking")

    def send_reserved(self, job):
        """Worker owns a copy of one job. Only the coordinator writes SQLite."""
        part = self.outgoing(job)
        part["sentAt"] = time.time()
        try:
            result = self.node.rpc(0, "send_payment", request(part["address"], False))
            require(
                result["payment_hash"] == part["paymentHash"],
                "Check this payment on the original devnet.",
            )
            part["ackAt"] = time.time()
        except (Unavailable, ValueError, KeyError, TypeError, OSError):
            job.update(
                state="checking", error="Waiting for the original payment status. No second send."
            )
        return job

"""Offline CKB-VM verification of a canonical batch. No node RPC or transactions."""

import argparse
import hashlib
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from verify import encode, digest, execute, PRICE, HERE


def canonical(rows):
    if not 1 <= len(rows) <= 500:
        raise ValueError("Supply 1 to 500 receipt records.")
    return b"".join(sorted((encode(r) for r in rows), key=lambda rec: rec[8:40]))


def example(count):
    for i in range(count):
        paid = i % 5 != 0
        shift = PRICE if paid else 0
        yield dict(
            network="devnet",
            state="paid" if paid else "cancelled",
            payerStatus="Success" if paid else "Failed",
            invoiceStatus="Paid" if paid else "Cancelled",
            paymentHash="0x" + hashlib.sha256(f"fixture only {i}".encode()).hexdigest(),
            amount=PRICE,
            fee=0,
            editorBefore=10 * PRICE,
            editorAfter=10 * PRICE - shift,
            reviewerBefore=0,
            reviewerAfter=shift,
        )


def trials(debugger, count):
    rows = list(example(count))
    payload = canonical(rows)
    code, cycles = execute(debugger, payload, batch=True, measure=True)
    if code != 0:
        raise RuntimeError("Valid fixture was rejected.")

    def edited(i, **changes):
        copy = list(rows)
        copy[i] = dict(copy[i], **changes)
        return canonical(copy)

    cases = [
        ("Duplicate payment hash", edited(0, paymentHash=rows[1]["paymentHash"]), 19, {}),
        ("Credit missing", edited(1, reviewerAfter=0), 18, {}),
        ("Debit on a decline", edited(0, editorAfter=9 * PRICE), 18, {}),
        ("Changed commitment", payload, 13, {"args": bytes(32)}),
        ("Partial record", payload[:-1], 10, {}),
        ("Out of order", payload[88:176] + payload[:88] + payload[176:], 19, {}),
    ]
    rejected = []
    for name, raw, expected, options in cases:
        result = execute(debugger, raw, batch=True, **options)
        if result != expected:
            raise RuntimeError("Unexpected validation result for " + name)
        rejected.append(dict(name=name, code=result))
    return dict(
        runtime="CKB-VM",
        synthetic=True,
        transfers=0,
        records=count,
        accepted=True,
        cycles=cycles,
        bytes=len(payload),
        commitment=digest(payload).hex(),
        binary=hashlib.sha256((HERE / "batch").read_bytes()).hexdigest(),
        rejected=rejected,
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--debugger", default="ckb-debugger")
    p.add_argument("--receipts", nargs="+", type=Path)
    args = p.parse_args()
    if args.receipts:
        data = canonical([json.loads(f.read_text(encoding="utf8")) for f in args.receipts])
        code, cycles = execute(args.debugger, data, batch=True, measure=True)
        if code:
            raise SystemExit(f"Rejected by CKB-VM, code {code}")
        print(f"Checked {len(args.receipts)} records in {cycles} cycles. Arithmetic only.")
    else:
        print(json.dumps([trials(args.debugger, n) for n in (25, 100, 500)], indent=2))

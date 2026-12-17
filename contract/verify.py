"""Run the receipt type script locally in CKB-VM. No RPC, signing or broadcasting."""

import argparse
import hashlib
import json
from pathlib import Path
import re
import struct
import subprocess
import tempfile

HERE = Path(__file__).resolve().parent
FIELDS = ("amount", "fee", "editorBefore", "editorAfter", "reviewerBefore", "reviewerAfter")
STATES = ("paid", "cancelled", "expired")
INVOICES = ("Paid", "Cancelled", "Expired")
PAYERS = ("Success", "Failed")
PRICE = 100_000_000


def digest(data):
    return hashlib.blake2b(data, person=b"ckb-default-hash", digest_size=32).digest()


def encode(row):
    if row.get("network") != "devnet" or not re.fullmatch(
        r"0x[0-9a-f]{64}", row.get("paymentHash") or ""
    ):
        raise ValueError("Expected a development receipt with a 32-byte hash.")
    values = [row[k] for k in FIELDS]
    if any(type(v) is not int or v < 0 or v >= 2**64 for v in values):
        raise ValueError("Use integer shannon balances.")
    return struct.pack(
        "<4sBBBB32s6Q",
        b"MLR1",
        STATES.index(row["state"]) + 1,
        PAYERS.index(row["payerStatus"]) + 1,
        INVOICES.index(row["invoiceStatus"]) + 1,
        1,
        bytes.fromhex(row["paymentHash"][2:]),
        *values,
    )


def fixture(data, args=None, copies=1, batch=False):
    """Make only an in-memory debugger fixture. No keys, endpoints or spendable inputs."""
    binary = (HERE / ("batch" if batch else "receipt")).read_bytes()
    dep = {"out_point": {"tx_hash": "0x" + "11" * 32, "index": "0x0"}, "dep_type": "code"}
    lock = {"code_hash": "0x" + "00" * 32, "hash_type": "data", "args": "0x"}
    cell = {"capacity": hex(300 * PRICE), "lock": lock, "type": None}
    script = {
        "code_hash": "0x" + digest(binary).hex(),
        "hash_type": "data2",
        "args": "0x" + (args if args is not None else digest(data)).hex(),
    }
    return {
        "mock_info": {
            "inputs": [],
            "cell_deps": [{"cell_dep": dep, "output": cell, "data": "0x" + binary.hex()}],
            "header_deps": [],
            "extensions": [],
        },
        "tx": {
            "version": "0x0",
            "cell_deps": [dep],
            "header_deps": [],
            "inputs": [],
            "outputs": [dict(cell, type=script)] * copies,
            "outputs_data": ["0x" + data.hex()] * copies,
            "witnesses": [],
        },
    }


def execute(debugger, data, measure=False, **kwargs):
    with tempfile.TemporaryDirectory() as tmp:
        tx = Path(tmp) / "case.json"
        tx.write_text(json.dumps(fixture(data, **kwargs)), encoding="utf-8")
        proc = subprocess.run(
            [
                debugger,
                "--tx-file",
                str(tx),
                "--script",
                "output.0.type",
                "--max-cycles",
                "10000000" if kwargs.get("batch") else "1000000",
            ],
            capture_output=True,
            text=True,
            timeout=12,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
        log = proc.stdout + proc.stderr
        match = re.search(r"Run result:\s*(-?\d+)", log)
        if not match:
            raise RuntimeError(
                "Debugger could not run the local fixture. Check version and binary."
            )
        if measure:
            cycles = re.search(r"(?:All cycles|Total cycles consumed):\s*([0-9,]+)", log)
            if not cycles:
                raise RuntimeError("Debugger did not report the number of cycles.")
            return int(match[1]), int(cycles[1].replace(",", ""))
        return int(match[1])


def tests(debugger):
    # Synthetic inputs test arithmetic only. They are never counted as payments.
    base = dict(
        network="devnet",
        state="paid",
        payerStatus="Success",
        invoiceStatus="Paid",
        paymentHash="0x" + "ab" * 32,
        amount=PRICE,
        fee=0,
        editorBefore=4 * PRICE,
        editorAfter=3 * PRICE,
        reviewerBefore=0,
        reviewerAfter=PRICE,
    )
    closed = dict(
        base,
        state="cancelled",
        payerStatus="Failed",
        invoiceStatus="Cancelled",
        editorAfter=4 * PRICE,
        reviewerAfter=0,
    )
    cases = [
        ("consistent paid record", encode(base), 0, {}),
        ("consistent cancelled record", encode(closed), 0, {}),
        (
            "consistent expired record",
            encode(dict(closed, state="expired", invoiceStatus="Expired")),
            0,
            {},
        ),
        ("invalid transfer", encode(dict(base, reviewerAfter=0)), 18, {}),
        ("debit on decline", encode(dict(closed, editorAfter=3 * PRICE)), 18, {}),
        ("overflow", encode(dict(base, reviewerBefore=2**64 - PRICE, reviewerAfter=0)), 18, {}),
        ("wrong price", encode(dict(base, amount=2 * PRICE)), 16, {}),
        ("unexpected fee", encode(dict(base, fee=1)), 16, {}),
        ("conflicting status", encode(dict(base, payerStatus="Failed")), 17, {}),
        ("mismatched digest", encode(base), 13, dict(args=bytes(32))),
        ("duplicate output", encode(base), 14, dict(copies=2)),
        ("truncated", encode(base)[:-1], 10, {}),
        ("wrong network", encode(base)[:7] + bytes(1) + encode(base)[8:], 15, {}),
    ]
    for name, data, expected, opts in cases:
        result = execute(debugger, data, **opts)
        if result != expected:
            raise RuntimeError(f"{name} returned {result}, expected {expected}")
        print("ok", name)
    print(len(cases), "CKB-VM cases passed. No transactions sent.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--debugger", default="ckb-debugger")
    parser.add_argument("--receipt", type=Path)
    args = parser.parse_args()
    if args.receipt:
        code = execute(args.debugger, encode(json.loads(args.receipt.read_text(encoding="utf-8"))))
        if code:
            raise SystemExit(f"Rejected by CKB-VM with code {code}")
        print("The recorded amounts and states agree. This does not authenticate a payment.")
    else:
        tests(args.debugger)

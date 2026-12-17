"""One control, three participant and two service channels on AdGlance's private devnet."""

from pathlib import Path
import os
import time
from fiber import Fiber, call, SHANNONS, VERSION, clear, require


def verify(f=None):
    f = f or Fiber(False, True)
    f.discover()
    scope = os.environ.get("ADGLANCE_LAB_ROOT")
    require(
        scope
        and Path(scope).is_absolute()
        and len(f.keys) == 7
        and all(t.resolve().is_relative_to(Path(scope).resolve()) for t in f.keys),
        "Select the dedicated seven-node AdGlance lab.",
    )
    require(
        call(8114, "get_blockchain_info", [])["chain"].lower() in ("dev", "ckb_dev", "ckb_devnet"),
        "Devnet only.",
    )
    info = [f.rpc(i, "node_info") for i in range(7)]
    require(
        len({n["chain_hash"] for n in info}) == 1
        and all(n["version"] == VERSION for n in info)
        and len({n["pubkey"] for n in info}) == 7,
        "Use seven distinct FNN 0.9.0 devnet nodes.",
    )
    peers = {p["pubkey"] for p in f.rpc(0, "list_peers")["peers"]}
    require(
        peers == {n["pubkey"] for n in info[1:]},
        "The payer must connect only to the six lab peers.",
    )
    return f, info


def paired(f, info, i):
    def side(a, b):
        rows = f.rpc(a, "list_channels", {})["channels"]
        matches = [r for r in rows if r["pubkey"] == info[b]["pubkey"]]
        require(
            len(matches) <= 1
            and (a == 0 or len(rows) == len(matches))
            and all(not r.get("funding_udt_type_script") for r in rows),
            "Use a separate native channel per receiver.",
        )
        return matches[0] if matches else None

    a, b = side(0, i), side(i, 0)
    if not a and not b:
        return None
    if not (a and b and clear(a) and clear(b)):
        return False
    if (
        a["channel_id"] != b["channel_id"]
        or a["local_balance"] != b["remote_balance"]
        or a["remote_balance"] != b["local_balance"]
    ):
        return False
    return dict(
        sender=int(a["local_balance"], 16),
        receiver=int(b["local_balance"], 16),
        channel=a["channel_id"],
    )


def prepare():
    f, info = verify()
    for i in range(1, 7):
        if paired(f, info, i) is None:
            print("Opening local devnet channel", i, flush=True)
            f.rpc(
                0,
                "open_channel",
                {
                    "pubkey": info[i]["pubkey"],
                    "funding_amount": hex(10000 * SHANNONS),
                    "public": True,
                },
            )
        for _ in range(150):
            time.sleep(1)
            row = paired(f, info, i)
            if row:
                print(
                    "Channel",
                    i,
                    "ready. Both ends agree. Test CKB",
                    row["sender"] / SHANNONS,
                    row["receiver"] / SHANNONS,
                    flush=True,
                )
                break
        else:
            raise RuntimeError("Channel was not confirmed. Inspect existing state before retrying.")
    require(
        f.poll() and len(f.receivers) == 3 and len(f.service_receivers) == 2,
        "Five ready receiver routes required.",
    )


if __name__ == "__main__":
    prepare()

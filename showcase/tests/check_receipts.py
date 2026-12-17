"""Check the two public copies of the recorded partner settlement. No node access."""

import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SHARES = {"Participant": 70_000_000, "Partner": 20_000_000, "AdGlance": 10_000_000}


class RecordedCampaign(unittest.TestCase):
    def test_partner_settlement(self):
        record = json.loads((ROOT / "web/AdGlance-Receipts.json").read_bytes())
        self.assertEqual(record, json.loads((ROOT / "src/evidence.json").read_bytes()))
        self.assertEqual(record["network"], "devnet")
        self.assertTrue(record["operatorControlled"])
        self.assertTrue(record["scriptedProfiles"])
        self.assertTrue(record["controlUnchanged"])
        self.assertEqual(record["completed"], 3)
        self.assertEqual(record["distinctParticipantReceivers"], 3)
        self.assertEqual(record["declined"], 1)
        self.assertEqual(record["declineAmount"], 0)
        self.assertEqual(record["fees"], 0)

        rows = record["receipts"]
        self.assertEqual(len(rows), 9)
        self.assertEqual(len({row["reference"] for row in rows}), 9)
        self.assertEqual(
            {(row["reader"], row["role"]) for row in rows},
            {(reader, role) for reader in (1, 2, 3) for role in SHARES},
        )
        for row in rows:
            with self.subTest(reader=row["reader"], role=row["role"]):
                self.assertEqual(row["status"], "paid")
                self.assertEqual(row["paymentStatus"], "Success")
                self.assertEqual(row["invoiceStatus"], "Paid")
                self.assertEqual(row["fee"], 0)
                self.assertEqual(row["amount"], SHARES[row["role"]])
                self.assertEqual(row["senderBefore"] - row["senderAfter"], row["amount"])
                self.assertEqual(row["receiverAfter"] - row["receiverBefore"], row["amount"])
        self.assertEqual(record["total"], sum(row["amount"] for row in rows))
        self.assertEqual(record["total"], 300_000_000)
        self.assertEqual(record["partnerCredits"], 60_000_000)


if __name__ == "__main__":
    unittest.main()

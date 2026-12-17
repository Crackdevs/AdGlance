"""Benchmarks are local and isolated from all campaign and reward state."""

import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
import demo
from fiber import Fiber
from jobs import Problem
from studies import Studies


class DemoTests(unittest.TestCase):
    def test_shortfall_never_overstates_reach(self):
        small = demo.match_run(100)
        self.assertEqual(small["topicsAfter"], small["topicsBefore"])
        for result in small["campaigns"]:
            self.assertEqual(
                (result["eligible"], result["initial"], result["pending"], result["shortfall"]),
                (10, 10, 5, 20),
            )

    def test_coverage_is_not_payment(self):
        with tempfile.TemporaryDirectory() as folder:
            db = Studies(Path(folder), Fiber(False))
            try:
                before = db.operations("owner")
                result = demo.match_run(10000)
                self.assertEqual(result["topicsAfter"], [])
                for c in result["campaigns"]:
                    self.assertEqual((c["initial"], c["replaced"], c["pending"]), (25, 5, 25))
                self.assertEqual(result["responses"] + result["transfers"], 0)
                self.assertEqual(db.operations("owner"), before)
            finally:
                db.db.close()
                db.guard.close()

    def test_fixed_inputs(self):
        for bad in (
            dict(size=900000, batch=25),
            dict(size=100, batch=1),
            dict(size=100, batch=25, command="custom"),
        ):
            with self.assertRaises(Problem):
                demo.run(bad)

    def test_recorded_mode(self):
        with patch.dict(os.environ, ADGLANCE_DEBUGGER=""):
            result = demo.run(dict(size=1000, batch=100))
            self.assertEqual(result["mode"], "recorded")
            self.assertTrue(result["verifier"]["synthetic"])
            self.assertEqual(len(result["verifier"]["rejected"]), 6)


if __name__ == "__main__":
    unittest.main()

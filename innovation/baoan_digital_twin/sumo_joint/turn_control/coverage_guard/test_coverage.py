"""Small offline negative tests on the released trial and audit tables."""

import unittest
from unittest.mock import patch

import verify_coverage as check
from coverage_guard.coding import ADAPT, parity


class CoverageTest(unittest.TestCase):
    def test_header(self):
        for tick in (0, 65535, 131071):
            for code, count in enumerate([8, 32, 64]):
                seq = (tick << 15) | (code << 13) | (600 << 3) | 7
                self.assertEqual(parity(ADAPT, seq), count)
                self.assertEqual(parity(0, seq), 8)
                self.assertEqual((seq >> 3) & 1023, 600)
        with self.assertRaises(AssertionError):
            parity(ADAPT, 3 << 13)

    def reject(self, key, value):
        rows = check.read("pilot")
        r = next(x for x in rows if x["arm"] == "joint")
        r[key] = value
        with (
            patch.object(check, "read", return_value=rows),
            self.assertRaises(AssertionError),
        ):
            check.validated("pilot")

    def test_hidden_redundancy(self):
        self.reject("extra_fec", "0")
        self.reject("tier64", "999")

    def test_same_observations(self):
        self.reject("observations", "unmatched observation")
        self.reject("schedule", "unmatched feedback")

    def test_gap_bounds(self):
        self.reject("critical_gap_s", "1000")

    def test_audit(self):
        primary = check.validated("pilot")
        rows = check.read("pilot_audit")
        rows[0]["max_batch"] = "321"
        with (
            patch.object(check, "read", return_value=rows),
            self.assertRaises(AssertionError),
        ):
            check.audit_rows("pilot", primary)


if __name__ == "__main__":
    unittest.main()

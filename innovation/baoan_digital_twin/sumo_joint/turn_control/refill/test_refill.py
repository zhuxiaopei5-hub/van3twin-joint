"""Fail closed on mismatched inputs or a changed target sequence."""

import unittest
from unittest.mock import patch

import check_refill as c


class RefillTests(unittest.TestCase):
    def test_pairs(self):
        for field in [
            "cue",
            "observations",
            "schedule",
            "motion",
            "intent",
            "binary",
            "channel",
            "probes",
            "sent_bytes",
            "limit_bytes",
            "decoded",
            "switches",
            "refills",
            "decode_gap_s",
            "last5_decoded",
        ]:
            rows = c.read("validation")
            rows[0][field] = (
                str(float(rows[0][field]) + 1)
                if rows[0][field].isdigit()
                else rows[0][field] + "X"
            )
            with (
                self.subTest(field=field),
                self.assertRaises((AssertionError, ValueError)),
            ):
                c.check(rows, c.DEV, c.CONFIRM, c.VALID)

    def test_omission(self):
        with self.assertRaises(AssertionError):
            c.check(c.read("validation")[1:], c.DEV, c.CONFIRM, c.VALID)

    def test_unchanged_targets(self):
        rows = c.read("validation") + c.read("routes")
        for field, value in [
            ("different_sites", "1"),
            ("max_age_ms", "101"),
            ("actions", "wrong"),
            ("blocks", "999999"),
        ]:
            a = c.read("audit")
            a[0][field] = value
            with self.subTest(field=field), self.assertRaises(AssertionError):
                c.verify_actions(rows, a)

    def test_timing(self):
        rows = c.read("routes")
        data = c.read("timing")
        data[0]["zero_limit_repair_frames"] = "9999999"
        with self.assertRaises(AssertionError):
            c.verify_timing(rows, data)

    def test_gate(self):
        c.gate()
        with patch.object(c, "NEW", "net"), self.assertRaises(AssertionError):
            c.gate()


if __name__ == "__main__":
    unittest.main()

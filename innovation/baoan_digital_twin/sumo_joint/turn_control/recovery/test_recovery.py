"""Reject unpaired observations, altered budgets and truncated windows."""

import unittest

from verify_recovery import read, verify


class RecoveryAudit(unittest.TestCase):
    def setUp(self):
        self.rows = read("pilot")
        self.target = next(
            r for r in self.rows if r["case"] == "R5_dual" and r["arm"] == "recover"
        )

    def verify(self):
        return verify(self.rows, ["R5_dual"], [421])

    def test_positive(self):
        self.assertEqual(len(self.verify()), 10)

    def test_mismatch(self):
        for field in (
            "observations",
            "schedule",
            "motion",
            "channel",
            "mobility",
            "cue",
            "poll_budget",
            "intent",
        ):
            with self.subTest(field=field):
                old = self.target[field]
                self.target[field] = "changed"
                with self.assertRaises(AssertionError):
                    self.verify()
                self.target[field] = old

    def test_bytes(self):
        self.target["sent_bytes"] = str(int(self.target["limit_bytes"]) + 1)
        with self.assertRaises(AssertionError):
            self.verify()

    def test_missing_pair(self):
        self.rows.remove(self.target)
        with self.assertRaises(AssertionError):
            self.verify()

    def test_interval(self):
        self.target["gap_end"] = "17.2"
        with self.assertRaises(AssertionError):
            self.verify()

    def test_probe_reference(self):
        # Old and new masks differ, but their request counts must agree.
        for r in self.rows:
            if r["case"] == "R5_dual_old":
                r["poll_budget"] = "different_count"
        with self.assertRaises(AssertionError):
            self.verify()


if __name__ == "__main__":
    unittest.main()

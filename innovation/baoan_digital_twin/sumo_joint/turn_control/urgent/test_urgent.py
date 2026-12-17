"""Offline tests for pairing, accounting and the interpretation of a joint win."""

import unittest
from unittest.mock import patch

from verify_urgent import read, simultaneous, validated


class AuditTests(unittest.TestCase):
    def setUp(self):
        self.rows = read("pilot")
        self.proposed = next(x for x in self.rows if x["arm"] == "extended")

    def reject(self):
        with (
            patch("verify_urgent.read", return_value=self.rows),
            self.assertRaises(AssertionError),
        ):
            validated("pilot")

    def test_same_tape(self):
        for k in (
            "observations",
            "schedule",
            "channel",
            "motion",
            "mobility",
            "cue",
            "poll_budget",
            "intent",
        ):
            with self.subTest(k=k):
                old = self.proposed[k]
                self.proposed[k] = "modified"
                self.reject()
                self.proposed[k] = old

    def test_budget(self):
        self.proposed["sent_bytes"] = str(int(self.proposed["limit_bytes"]) + 1)
        self.reject()

    def test_endpoints(self):
        self.proposed["gap_right"] = "50"
        self.reject()

    def test_complete(self):
        self.rows.remove(self.proposed)
        self.reject()

    def test_joint_wins(self):
        rows = validated("pilot")
        for x in rows:
            x.update(decoded="1200", repair_tx="200", max_gap_s="1", end_gap_s="1")
            if x["arm"] == "extended":
                x.update(decoded="1800", repair_tx="190", end_gap_s=".5")
        for r in simultaneous(rows, ["R2"]):
            if r["candidate"] == "extended":
                self.assertEqual(r["all_three"], 0)
                self.assertEqual(r["all_three_end_only"], 1)


if __name__ == "__main__":
    unittest.main()

import unittest
from unittest.mock import patch

from replay_due import select
from verify_due import gate, matched


class TestDue(unittest.TestCase):
    def test_release_boundary(self):
        # A later block exists only at the second admission.
        self.assertEqual(select([(3309, 4100), (3310, 4200)], 150, "due"), [0, 1])
        self.assertEqual(select([(4500, 4610)], 150, "due"), [3])
        self.assertEqual(select([(4500, 4610.01)], 150, "due"), [4])

    def test_fallback(self):
        self.assertEqual(select([(3160, 4200)], 150, "due"), [0])

    def test_backlog(self):
        # When the backlog spans nine seconds a single bypass is allowed.
        schedule = [(12160, 12500), (12160, 12650)]
        self.assertEqual(select(schedule, 150, "due"), [56, 0])
        self.assertEqual(select(schedule, 150, "fixed"), [56, 57])

    def test_protection(self):
        schedule = [(6160 + 200 * i, 6560 + 200 * i) for i in range(10)]
        for variant, n in [("one", 5), ("fixed", 7), ("due", 7)]:
            seq = select(schedule, 200, variant)
            self.assertEqual(seq[n], 0)
            self.assertEqual(len(set(seq)), len(seq))

    def test_gate_rejects_tail(self):
        rows = matched("focus")
        for x in rows:
            if x["arm"] == "due":
                x["p95_ms"] = "20000"
        with (
            patch("builtins.print"),
            patch("verify_due.matched", return_value=rows),
            self.assertRaises(ValueError),
        ):
            gate()


if __name__ == "__main__":
    unittest.main()

import unittest
from unittest.mock import patch

from audit_age import select
from verify_age import gate, matched


class TestAge(unittest.TestCase):
    def test_earliest_deadline(self):
        self.assertEqual(select([(4500, 4610)], [0], 150, 50000, "age"), [3])
        self.assertEqual(select([(4500, 4610.01)], [0], 150, 50000, "age"), [4])

    def test_estimate_is_conditional(self):
        s = [(4300, 4660)]
        self.assertEqual(select(s, [7], 200, 50000, "age"), [2])
        self.assertEqual(select(s, [3], 200, 50000, "age"), [3])
        self.assertEqual(select(s, [7], 200, 50000, "wide_age"), [3])
        self.assertEqual(select(s, [7], 150, 50000, "age"), [4])

    def test_protect_oldest(self):
        s = [(7500, 7800)]
        self.assertEqual(select(s, [0], 200, 50000, "age"), [0])
        self.assertEqual(select(s, [0], 150, 16500, "age"), [0])
        self.assertNotEqual(select(s, [0], 150, 16501, "age"), [0])

    def test_no_future_or_duplicate(self):
        s = [(3160 + 150 * j, 3700 + 150 * j) for j in range(20)]
        self.assertEqual(select(s, [7] * 20, 150, 50000, "age"), list(range(20)))

    def test_relaxed_cap_only_when_young(self):
        # Queued 2.4 s of data at t=5.56 s, 8 nominal positions exceed 1.5 s.
        sched = [(5560 + 200 * j, 5890 + 200 * j) for j in range(9)]
        flags = [0] * len(sched)
        self.assertEqual(select(sched, flags, 200, 50000, "guard")[7], 0)
        self.assertNotEqual(select(sched, flags, 200, 50000, "age")[7], 0)
        # Same constant segment, now the oldest source has aged past the limit.
        self.assertEqual(
            select(sched + [(7560, 7900)], flags + [0], 200, 50000, "age")[-1], 0
        )

    def test_reject_decline(self):
        runs = matched("focus")
        for r in runs:
            if r["arm"] == "age":
                r["ontime_pct"] = "0"
        with (
            patch("builtins.print"),
            patch("verify_age.matched", return_value=runs),
            self.assertRaises(ValueError),
        ):
            gate()


if __name__ == "__main__":
    unittest.main()

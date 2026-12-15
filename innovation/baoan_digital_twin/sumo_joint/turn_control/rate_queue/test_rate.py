import unittest
from unittest.mock import patch

from verify_rate import evaluate, matched, read, validate_audit


class TestGates(unittest.TestCase):
    def setUp(self):
        self.rows = matched("focus")

    def test_requirements(self):
        self.assertTrue(all(x["passed"] for x in evaluate(self.rows)))
        validate_audit("focus", self.rows)

    def test_absolute_bounds(self):
        for p, rate, cap in [("150", 30, 9800), ("200", 58, 5100)]:
            for r in self.rows:
                if r["period_ms"] != p:
                    continue
                r["ontime_pct"] = rate if r["arm"] == "rate" else rate - 1
                r["p95_ms"] = cap if r["arm"] == "rate" else cap + 1
            self.assertTrue(all(x["passed"] for x in evaluate(self.rows)))
        for r in self.rows:
            if r["arm"] == "rate":
                r["ontime_pct"] -= 0.001
                r["p95_ms"] += 0.001
        for x in evaluate(self.rows):
            self.assertEqual(x["failed"], "ontime delay")

    def test_paired_degradation(self):
        for field, change in [
            ("switches", 1),
            ("max_gap_s", 0.01),
            ("goodput_mbps", -0.01),
            ("repair_tx", 1),
            ("p95_ms", 0),
            ("ontime_pct", -0.01),
        ]:
            rows = [r.copy() for r in self.rows]
            for r in rows:
                if r["arm"] in ("age", "rate"):
                    r[field] = 1 + (change if r["arm"] == "rate" else 0)
            for x in evaluate(rows):
                self.assertFalse(x["passed"])

    def test_tamper(self):
        for field, value in [
            ("observations", "other"),
            ("schedule", "other"),
            ("limit_bytes", "1"),
            ("generated", "0"),
            ("eligible", "0"),
            ("skipped", "1"),
            ("max_behind_ms", "3001"),
        ]:
            rows = read("focus")
            next(r for r in rows if r["arm"] == "rate")[field] = value
            with (
                self.subTest(field=field),
                patch("verify_rate.read", return_value=rows),
                self.assertRaises(AssertionError),
            ):
                matched("focus")

    def test_missing_run(self):
        with (
            patch("verify_rate.read", return_value=read("focus")[:-1]),
            self.assertRaises(AssertionError),
        ):
            matched("focus")

    def test_wrong_binary(self):
        audit = read("focus_audit")
        audit[-1]["binary"] = "not_the_controller"
        with (
            patch("verify_rate.read", return_value=audit),
            self.assertRaises(AssertionError),
        ):
            validate_audit("focus", self.rows)


if __name__ == "__main__":
    unittest.main()

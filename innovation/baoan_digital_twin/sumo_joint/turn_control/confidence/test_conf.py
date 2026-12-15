import unittest
from unittest.mock import patch

from forecast_audit import forecasts
from verify_conf import gate, matched, read
from verify_rate import evaluate


class TestConfidence(unittest.TestCase):
    def test_gate(self):
        self.assertEqual(gate(), matched("focus")[0]["binary"])

    def test_tampered_pairs(self):
        for field, value in [
            ("observations", "different"),
            ("schedule", "different"),
            ("limit_bytes", "1"),
            ("generated", "0"),
            ("eligible", "0"),
            ("skipped", "1"),
            ("max_behind_ms", "3001"),
        ]:
            rows = read("focus")
            next(r for r in rows if r["arm"] == "conf")[field] = value
            with (
                self.subTest(field=field),
                patch("verify_conf.read", return_value=rows),
                self.assertRaises(AssertionError),
            ):
                matched("focus")

    def test_no_rounded_pass(self):
        rows = matched("focus")
        for r in rows:
            if r["arm"] in ("conf", "rate"):
                r["ontime_pct"] = 70
                r["p95_ms"] = 4500
        rows[-1]["ontime_pct"] = 69.99999
        high, low = evaluate(rows, "conf", "rate")
        self.assertFalse(high["passed"])
        self.assertFalse(low["passed"])
        self.assertIn("paired_delay", low["failed"])
        self.assertIn("paired_ontime", low["failed"])

    def test_oldest_audit_required(self):
        with (
            patch(
                "verify_conf.read",
                side_effect=lambda name: (
                    read(name)[:-1] if name == "focus_audit" else read(name)
                ),
            ),
            self.assertRaises(AssertionError),
        ):
            gate()

    def test_trend_confirmation(self):
        def estimate(powers):
            tape = [
                [1 + j / 10, 1, 0.95 + j / 10, p] + [-100, -300] * 4
                for j, p in enumerate(powers)
            ]
            cues = [[str(row[0])] + ["0"] * 11 for row in tape]
            tx = {
                2: {"target": "2", "bitmap": str(1 << 29), "time_s": "1.2", "seq": "0"}
            }
            return next(iter(forecasts(tape, cues, tx, True, True, True)))[-1]

        self.assertAlmostEqual(estimate([-59, -60, -61]), -62.2)
        self.assertAlmostEqual(estimate([-59, -60, -59]), -59)
        self.assertEqual(estimate([-59, -60, -61]), estimate([-59, -60, -61, -10]))

    def test_no_future_probe(self):
        with self.assertRaises(AssertionError):
            list(
                forecasts(
                    [[3, 1, 3.01, -60] + [-100, -300] * 4],
                    [["3"] + ["0"] * 11],
                    {},
                    True,
                    True,
                    True,
                )
            )


if __name__ == "__main__":
    unittest.main()

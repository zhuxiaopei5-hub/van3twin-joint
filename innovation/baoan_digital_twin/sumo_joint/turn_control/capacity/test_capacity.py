"""Tests with synthetic grants and intentionally damaged copies of archived records."""

import unittest
from unittest.mock import patch

from capacity_model import bucket, cell, predict, select
from records import check_order, unpack
from replay_capacity import schedule
from verify_capacity import gate, matched, read
from verify_due import key


class CapacityTests(unittest.TestCase):
    def test_features_and_fallback(self):
        self.assertEqual(bucket(-1, 80000), (0, 9))
        self.assertEqual(bucket(11000, 14999), (11, 2))
        w = (2 << 29) | (7 << 24) | 27
        self.assertEqual(cell(150, w, True), (150, 2, 7, 1))
        self.assertEqual(predict(150, w, True), 4.0)

    def test_nonanticipation(self):
        g = [(3160 + i * 230, 3490 + i * 230, 0, 0, 160) for i in range(15)]
        ids, rates = schedule(g, 150, 14000)
        self.assertEqual(rates[9], predict(150, 0, False))
        self.assertEqual(rates[10], predict(150, 0, True))
        for k in range(1, len(g)):
            alt = g[:k] + [(9500, 9870, 3 << 24, 0, 160)]
            self.assertEqual(schedule(alt, 150, 14000)[0][:k], ids[:k])

    def test_no_service_after_end_or_past_limit(self):
        waiting = list(range(50))
        # Remaining time permits a rescue. At 20 positions this is the last
        # possible bypass. Neither a 21st bypass nor a late finish is allowed.
        self.assertGreater(select(150, 10510, 10900, 0, 0, 19, waiting, 4, 11300), 0)
        self.assertEqual(select(150, 10510, 10900, 0, 0, 20, waiting, 4, 11300), 0)
        self.assertEqual(select(150, 10510, 10900, 0, 0, 19, waiting, 4, 10900), 0)

    def test_low_load_rate_matters(self):
        args = (200, 7200, 7570, 0, 0, 12, list(range(20)))
        self.assertEqual(select(*args, 3, 30000), 0)
        self.assertGreater(select(*args, 5, 30000), 0)

    def test_hashes(self):
        raw = read("stress_clocks")[0]
        live = {r["arm"]: r for r in matched("stress") if key(r) == key(raw)}
        g, _ = unpack(raw, live["loss"])
        with self.assertRaises(AssertionError):
            unpack({**raw, "decode": raw["decode"].split(" ", 1)[1]}, live["loss"])
        ids, _ = schedule(
            g, int(raw["period_ms"]), round(float(live["loss"]["deadline_s"]) * 1000)
        )
        ids[-1] = ids[0]
        with self.assertRaises(AssertionError):
            check_order(raw, ids, live["capacity"])

    def test_gate_rejects_regression(self):
        with (
            patch("verify_capacity.inspect_phase", return_value=("binary", False)),
            self.assertRaises(ValueError),
        ):
            gate()

    def test_matched_inputs(self):
        data = read("focus")
        next(x for x in data if x["arm"] == "capacity")["decode_clock"] = "f" * 64
        with (
            patch("verify_capacity.read", return_value=data),
            self.assertRaises(AssertionError),
        ):
            matched("focus")


if __name__ == "__main__":
    unittest.main()

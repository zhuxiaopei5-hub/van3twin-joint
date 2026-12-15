import unittest
from unittest.mock import patch

from replay_loss import FULL, PROTECT, RESCUE, RESERVE, choose, replay
from verify_loss import gate, matched, read
from verify_rate import evaluate


class TestLoss(unittest.TestCase):
    def test_last_opportunity(self):
        # Source 26 expires at 8060 ms, while source 0 has already expired.
        args = (list(range(31)), 0, 150, 9300, 7660, 8000, 0, 0, 160)
        self.assertEqual(choose(*args, 0)[0], 0)
        self.assertEqual(choose(*args, FULL)[:2], (26, "rescue"))
        # At exact equality it can still finish next time.
        self.assertEqual(choose(*args[:-1], 60, FULL)[0], 0)
        self.assertEqual(
            choose(
                [0] + list(range(9, 31)), 8, 150, 9300, 7660, 8000, 0, 0, 160, RESCUE
            )[0],
            0,
        )

    def test_stop(self):
        self.assertEqual(
            choose(list(range(10)), 0, 150, 4950, 4600, 5000, 0, 0, 160, FULL)[0], 0
        )

    def test_head(self):
        args = ([0] + list(range(2, 56)), 1, 150, 40000, 11410, 11700, 1 << 29, 0, 160)
        self.assertNotEqual(choose(*args, 0)[0], 0)
        self.assertEqual(choose(*args, PROTECT)[:2], (0, "protect"))

    def test_weak_continuation(self):
        args = ([0, 5, 6, 7, 8], 4, 200, 20000, 4760, 5100)
        self.assertEqual(choose(*args, 3 << 24, 0, 160, RESERVE)[0], 5)
        self.assertEqual(choose(*args, 3 << 24, 1, 160, RESERVE)[0], 7)
        self.assertEqual(choose(*args, 3 << 24 | 1 << 29, 1, 160, RESERVE)[0], 5)

    def test_prefix(self):
        prefix = [(3160 + 200 * i, 3490 + 200 * i, 0, 0, 160) for i in range(6)]
        self.assertEqual(
            replay(prefix, 150, 6000, FULL)[0],
            replay(prefix + [(4700, 5030, 3 << 24, 0, 160)], 150, 6000, FULL)[0][:-1],
        )

    def test_pairing(self):
        for field in (
            "observations",
            "limit_bytes",
            "wire",
            "decode_clock",
            "actions",
            "max_behind_ms",
        ):
            data = read("focus")
            next(r for r in data if r["arm"] == "loss")[field] = "3001"
            with (
                self.subTest(field=field),
                patch("verify_loss.read", return_value=data),
                self.assertRaises(AssertionError),
            ):
                matched("focus")

    def test_no_rounding(self):
        data = matched("focus")
        for r in data:
            if r["arm"] in ("rate", "loss"):
                r["ontime_pct"] = 70
                r["p95_ms"] = 4300
        high, low = evaluate(data, "loss", "rate")
        self.assertIn("paired_ontime", high["failed"])
        self.assertIn("paired_delay", low["failed"])

    def test_gate(self):
        self.assertEqual(gate(), matched("focus")[0]["binary"])


if __name__ == "__main__":
    unittest.main()

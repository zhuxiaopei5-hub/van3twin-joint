"""Synthetic grants and damaged inputs, independent of the simulation cache."""

import unittest
from unittest.mock import patch

from replay_rolling import schedule, verify
from verify_rate import evaluate
from verify_rolling import gate, matched, read


def start(period):
    return [(3160 + i * period, 3490 + i * period, 0, 0, 160) for i in range(10)]


class RollingTests(unittest.TestCase):
    def test_mid_session_opportunity(self):
        # Source 36 is due at 9560, well before the last two seconds.
        g = start(150) + [(9200, 9500, 0, 0, 160)]
        self.assertEqual(schedule(g, 150, 17000, False)[0][-1], 10)
        self.assertEqual(schedule(g, 150, 17000, True)[0][-1], 36)
        self.assertEqual(schedule(g, 150, 9499, True)[0][-1], 10)
        # If the next position also meets the deadline exactly, no override.
        g[-1] = (9200, 9500, 0, 0, 60)
        self.assertEqual(schedule(g, 150, 17000, True)[1], 0)

    def test_weak_grant(self):
        # Age 4400 ms, with 10 previous slots available.
        for i, expected in [(0, 27), (1, 10)]:
            g = start(200) + [(9200, 9560, 0, i, 160)]
            self.assertEqual(schedule(g, 200, 17000, True)[0][-1], expected)
        # At exactly 4300 ms, retain the reference decision.
        g[-1] = (9100, 9460, 0, 1, 160)
        self.assertEqual(schedule(g, 200, 17000, True), schedule(g, 200, 17000, False))

    def test_prefix(self):
        g = start(150)[:9] + [(9200, 9500, 0, 0, 160)]
        self.assertEqual(schedule(g, 150, 17000, True)[1], 0)
        g += [(9400, 9700, 0, 0, 160)]
        prefix = schedule(g, 150, 17000, True)[0]
        self.assertEqual(
            prefix,
            schedule(g + [(10000, 10300, 3 << 24, 1, 160)], 150, 17000, True)[0][:-1],
        )

    def test_pairing(self):
        for field in (
            "wire",
            "observations",
            "actions",
            "decode_clock",
            "limit_bytes",
            "max_behind_ms",
            "probes",
        ):
            data = read("focus")
            next(r for r in data if r["arm"] == "rolling")[field] = "3001"
            with (
                self.subTest(field=field),
                patch("verify_rolling.read", return_value=data),
                self.assertRaises(AssertionError),
            ):
                matched("focus")

    def test_reject_failed_trial(self):
        with (
            patch(
                "verify_rolling.read",
                side_effect=lambda name: read("development/" + name),
            ),
            patch("verify_loss.print"),
            self.assertRaisesRegex(ValueError, "Focus validation failed"),
        ):
            gate()

    def test_replay_rejects_inconsistent_counts(self):
        def changed(name):
            rows = read(name)
            if name == "focus_replay":
                rows[1]["body"] = str(int(rows[1]["body"]) + 1)
            return rows

        with (
            patch("replay_rolling.read", side_effect=changed),
            self.assertRaises(AssertionError),
        ):
            verify("focus")

    def test_gate_rejects_failed_metrics(self):
        with (
            patch("verify_rolling.inspect_phase", return_value=("stale", False)),
            self.assertRaises(ValueError),
        ):
            gate()

    def test_no_rounding(self):
        data = matched("focus")
        for r in data:
            r["ontime_pct"] = 70
            if r["arm"] == "rolling" and r["period_ms"] == "200":
                r["ontime_pct"] -= 1e-8
        results = evaluate(data, "rolling", "loss")
        for r in results:
            self.assertEqual(r["ontime_pct"], 0)
            self.assertIn("paired_ontime", r["failed"])


if __name__ == "__main__":
    unittest.main()

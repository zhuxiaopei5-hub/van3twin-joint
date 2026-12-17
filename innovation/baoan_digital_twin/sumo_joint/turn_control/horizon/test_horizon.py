"""Prefix decisions and conservation checks with no simulator dependencies."""

import unittest
from pathlib import Path
from unittest.mock import patch

from accounting import validate
from policy import Horizon
from records import unpack
from replay_horizon import order
from verify_due import key
from verify_horizon import gate, matched, read


class WindowTests(unittest.TestCase):
    def test_prefix(self):
        # Same grant prefix under arbitrary future changes.
        for phase, rev in [("target", 1), ("target2", 2)]:
            rows = {key(x): x for x in matched(phase) if x["arm"] == "blind"}
            for raw in read(phase + "_blind_grants"):
                g, _ = unpack(raw, rows[key(raw)])
                p = int(raw["period_ms"])
                ids = order(g, p, rev)
                for end in (15, 40, 90, len(g) - 1):
                    self.assertEqual(order(g[:end], p, rev), ids[:end])

    def test_stall_recovery(self):
        state = Horizon(150, 2)
        state.times = [0] * 40
        state.history = [8500] * 25 + [10000] * 15

        def pick():
            j = len(state.times)
            f = 3160 + 150 * j + 10000
            return state.choose(f - 330, f - 10.05, 0, 0, list(range(j, j + 65)))

        self.assertGreater(pick(), 40)
        self.assertEqual(state.left, 19)
        for _ in range(19):
            pick()
        self.assertEqual(state.left, 0)
        self.assertEqual(pick(), 60)

    def test_slow_signal_cannot_open_burst(self):
        a = Horizon(150)
        a.times = [0] * 40
        a.history = [8500] * 25 + [10000] * 15
        self.assertEqual(a.choose(18830, 19150, 2 << 29, 0, list(range(40, 100))), 40)
        self.assertEqual(a.left, 0)

    def test_debt(self):
        a = Horizon(150, 2)
        a.times = [0] * 20
        a.history = [10000] * 20
        a.left = 13
        self.assertEqual(a.choose(15830, 16150, 0, 0, list(range(70))), 0)

    def test_no_stop_in_queue(self):
        body = (
            Path(__file__)
            .with_name("queue.inc")
            .read_text()
            .split("unsigned WindowOrder")[1]
        )
        for token in ["appStop", "simStop", "PolicySlack", "totalFrames", "route"]:
            self.assertNotIn(token, body)

    def test_corrupt_budget(self):
        row = next(
            r
            for r in matched("target")
            if r["arm"] == "horizon" and int(r["cut_source"])
        )
        with self.assertRaises(AssertionError):
            validate({**row, "cut_source": "0"})

    def test_gate(self):
        with (
            patch("verify_horizon.inspect_phase", return_value=("same", False)),
            self.assertRaises(ValueError),
        ):
            gate()


if __name__ == "__main__":
    unittest.main()

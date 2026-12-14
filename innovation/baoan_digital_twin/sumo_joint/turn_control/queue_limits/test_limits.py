"""Negative tests for scheduling integrity and the exact matching optimum."""

import random
import unittest
from itertools import permutations

import verify_limits as check


class TestPairing(unittest.TestCase):
    def test_pilot(self):
        self.assertEqual(len(check.gate()), 64)

    def test_mismatch(self):
        for k, v in [
            ("schedule", "x"),
            ("observations", "x"),
            ("intent", "x"),
            ("actions", "x"),
            ("wire", "x"),
            ("decode_clock", "x"),
            ("max_ahead_ms", "1001"),
            ("max_behind_ms", "1100"),
            ("two_sec", "1"),
            ("sent_bytes", "7"),
            ("skipped", "1"),
            ("switches", "-1"),
        ]:
            rows = check.read("pilot")
            next(r for r in rows if r["arm"] == "symmetric")[k] = v
            with self.subTest(k=k), self.assertRaises(AssertionError):
                check.check(rows, check.PILOT, [391])

    def test_frozen_replay(self):
        data = check.read("routes")
        next(r for r in data if r["arm"] == "symmetric")["ontime"] = "0"
        with self.assertRaises(AssertionError):
            check.reconcile(
                data,
                check.old.read("queue_replay"),
                check.old.read("coverage") + check.old.read("remaining"),
            )

    def test_infeasible_upper_bound(self):
        limits = check.read("ceilings")
        limits[0]["adaptive"] = "0"
        with self.assertRaises(AssertionError):
            check.ceilings(check.read("routes"), limits)

    def test_incomplete(self):
        with self.assertRaises(AssertionError):
            check.check(check.read("pilot")[:-1], check.PILOT, [391])


class TestMatching(unittest.TestCase):
    def test_small_instances(self):
        try:
            from ceiling import optimum
        except ModuleNotFoundError as err:
            if err.name not in ("numpy", "scipy"):
                raise
            self.skipTest("Brute-force solver comparison needs NumPy and SciPy")
        rng = random.Random(427)
        for _ in range(36):
            p = rng.choice([150, 200, 500])
            n = 6
            released = [
                max(i + 1, u)
                for i, u in enumerate(sorted(rng.randint(1, n) for _ in range(n - 1)))
            ]
            deadlines = [
                rng.choice([float("inf"), 4160 + i * p, 4160 + (i + 2) * p])
                for i in range(n - 1)
            ]
            windows = [rng.choice([p, 2 * p, 3 * p]) for _ in range(n - 1)]
            possible = []
            for mapping in permutations(range(n), n - 1):
                if all(
                    j < released[i] and -1000 <= (j - i) * p <= windows[i]
                    for i, j in enumerate(mapping)
                ):
                    possible.append(
                        sum(
                            j < n - 1 and deadlines[i] <= 4160 + j * p
                            for i, j in enumerate(mapping)
                        )
                    )
            self.assertEqual(
                max(possible), optimum(p, released, deadlines, n - 1, n, windows)
            )


if __name__ == "__main__":
    unittest.main()

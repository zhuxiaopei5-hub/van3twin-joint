"""Cross-check small assignment problems by enumeration."""

import random
import unittest
from itertools import permutations

from check_bounds import score
from queue_bound import solve
from timing import assign


def sample(release, decoded, p=200, eligible=5):
    return {
        "case": "test",
        "period_ms": str(p),
        "run": "0",
        "eligible": str(eligible),
        "generated": "3600",
        "released": " ".join(map(str, release)),
        "decode_ns": " ".join(str(t * 1000000 if t != -1 else -1) for t in decoded),
        "source": " ".join(map(str, range(len(release)))),
    }


class TestBounds(unittest.TestCase):
    def test_brute_force(self):
        rng = random.Random(621)
        for _ in range(16):
            release = [1, 3, 3, 5, 6]
            times = [
                3500,
                4200,
                4700,
                4900 + rng.randrange(300),
                5300 + rng.randrange(500),
            ]
            if rng.random() < 0.5:
                times[2] = -1
            r = sample(release, times)
            sol, plan = solve(r)
            _, cap = score(r, r["source"])
            scores = []
            for ids in permutations(range(6), len(release)):
                if any(i >= bound for i, bound in zip(ids, release)):
                    continue
                ok, delay = score(r, " ".join(map(str, ids)))
                scores.append((ok, delay, set(ids) == set(range(len(ids)))))
            self.assertEqual(sol["bounded"], max(a for a, _, _ in scores))
            self.assertEqual(sol["same_ids"], max(a for a, _, b in scores if b))
            self.assertEqual(
                sol["protected_upper"], max(a for a, b, _ in scores if b <= cap)
            )
            self.assertEqual(sol["protected_upper"], score(r, plan)[0])
            self.assertLessEqual(score(r, plan)[1], cap)

    def test_deadline_inclusive(self):
        self.assertEqual(score(sample([1], [4160]), "0")[0], 1)
        self.assertEqual(score(sample([1], [4161]), "0")[0], 0)
        self.assertEqual(score(sample([1], [4160], eligible=0), "0")[0], 0)

    def test_bad_orders(self):
        for order in ("0 0", "1 0", "0 3"):
            with self.assertRaises(AssertionError):
                score(sample([1, 2], [3600, 3800]), order)
        with self.assertRaises(AssertionError):
            score(sample([2, 3], [4300, 5700], p=1600), "1 2")

    def test_online_prefix(self):
        first = [(3160 + i * 200, 3480 + i * 200, 0, 0, 160) for i in range(6)]
        for relax in (True, False):
            self.assertEqual(
                assign(first, 150, 16000, relax=relax),
                assign(
                    first + [(6400, 6720, 3 << 24, 1, 160)], 150, 16000, relax=relax
                )[:-1],
            )


if __name__ == "__main__":
    unittest.main()

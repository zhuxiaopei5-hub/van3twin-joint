"""Deterministic boundary and causality tests."""

import unittest

from replay_yield import check_shutdown, order, price
from study_yield import ARMS
from yield_policy import AgeQueue


class TestYield(unittest.TestCase):
    def test_flags(self):
        h = ARMS["horizon"][1]
        self.assertEqual(ARMS["joint_yield"][1] ^ h, 262145)
        self.assertEqual(ARMS["repair"][1] ^ h, 262144)
        self.assertEqual(ARMS["queue"][1] ^ h, 1)

    def test_deadline(self):
        for rev in (3, 4, 5):
            self.assertEqual(price(20, 108, 0, 0, -1, rev), 20)
            self.assertEqual(price(20, 108, 1, 0, -1, rev), 24)
            self.assertEqual(price(20, 108, 100, 0, -1, rev), 108)
            self.assertEqual(price(110, 320, 200, 220, 0, rev), 64)

    def test_recovery(self):
        self.assertEqual(price(120, 320, -10, 0, 0, 5), 64)
        self.assertEqual(price(120, 320, -10, 0, -1, 5), 152)
        self.assertEqual(price(120, 320, -10, 0, 0.5, 5), 266)
        self.assertEqual(price(120, 320, -10, 0, 0.1, 5), 320)

    def test_progress(self):
        self.assertEqual(price(100, 320, -10, 0, 0.05, 3), 64)
        self.assertEqual(price(100, 320, -10, 0, 0.05, 4), 320)
        self.assertEqual(price(100, 320, -10, 0, 0, 4), 64)
        self.assertEqual(price(40, 40, -10, 0, 0, 4), 40)

    def test_no_history(self):
        self.assertEqual(price(40, 208, -300, 0, -1, 4), 208)
        self.assertEqual(price(120, 320, -300, 0, -1, 4), 152)

    def test_dispatch_after_stop(self):
        check_shutdown([(74575.3,)], "74.975:report", 75000)
        with self.assertRaises(AssertionError):
            check_shutdown([(75028.072885,)], "", 75000)
        with self.assertRaises(AssertionError):
            check_shutdown([], "75:report", 75000)

    def test_debt(self):
        for p in (150, 200):
            for rev in (3, 4, 5):
                stream = AgeQueue(p, rev)
                for i in range(3000 // p + 1):
                    j = stream.choose(7000, 7300, 1 << 29, 0, list(range(25)))
                self.assertEqual(j, 0)

    def test_prefix(self):
        for p in (150, 200):
            g = [
                (3160 + j * (p + 20), 3500 + j * (p + 20), 1 << 29, 0, 0)
                for j in range(300)
            ]
            for rev in (3, 4, 5):
                ids = order(g, p, "joint_yield", rev)
                self.assertEqual(ids[:125], order(g[:125], p, "joint_yield", rev))
                self.assertEqual(len(set(ids)), len(ids))
                self.assertTrue(all(i * p + 3160 <= x[0] for i, x in zip(ids, g)))


if __name__ == "__main__":
    unittest.main()

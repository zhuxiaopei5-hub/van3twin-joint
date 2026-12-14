"""Negative tests for the paired study and the per-block reconstruction."""

import unittest

import verify_timely as c


class AuditTest(unittest.TestCase):
    def test_pilot(self):
        self.assertEqual(len(c.gate()), 64)
        self.assertEqual(c.gate(), c.confirm())

    def test_incomplete(self):
        with self.assertRaises(AssertionError):
            c.validate(c.read("pilot")[1:], c.PILOT, [391])

    def test_fixed_resources_and_order(self):
        for key, value in [
            ("schedule", "bad"),
            ("wire", "bad"),
            ("decode_clock", "bad"),
            ("mobility", "bad"),
            ("actions", "bad"),
            ("observations", "bad"),
            ("intent", "bad"),
            ("skipped", "1"),
            ("ontime", "-1"),
            ("sent_bytes", "100"),
            ("repair_tx", "0"),
            ("tail_blocks", "0"),
            ("limit_bytes", "1"),
            ("reordered", "5000"),
        ]:
            rows = c.read("pilot")
            row = next(
                r for r in rows if r["arm"] == "bound" and r["case"] == "R5_dual"
            )
            row[key] = value
            with self.subTest(key=key), self.assertRaises(AssertionError):
                c.validate(rows, c.PILOT, [391])

    def test_queue_reconstruction(self):
        data = c.read("coverage") + c.read("remaining")
        for field, val in [
            ("max_behind_ms", "1001"),
            ("p95_ms", "0"),
            ("ontime_pct", "-1"),
        ]:
            rows = c.read("queue_replay")
            rows[0][field] = val
            with self.subTest(field=field), self.assertRaises(AssertionError):
                c.checked_replay(data, rows)

    def test_site_assignment(self):
        data = c.read("coverage")
        c.channel_check(data)
        data[0]["channel"] = "bad"
        with self.assertRaises(AssertionError):
            c.channel_check(data)


if __name__ == "__main__":
    unittest.main()

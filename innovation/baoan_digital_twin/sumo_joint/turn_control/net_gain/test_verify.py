"""Detect broken pairing, missing samples and accidental gate relaxations."""

import unittest
from unittest.mock import patch

import verify_net as verify


class PairingTests(unittest.TestCase):
    def test_bad_inputs(self):
        for field in (
            "observations",
            "channel",
            "intent",
            "schedule",
            "motion",
            "cue",
            "probes",
            "limit_bytes",
            "sent_bytes",
            "binary",
            "switches",
            "goodput_mbps",
        ):
            with self.subTest(field=field):
                rows = verify.read("validation")
                old = rows[0][field]
                rows[0][field] = (
                    str(float(old) + 1) if old.replace(".", "").isdigit() else old + "x"
                )
                with self.assertRaises((AssertionError, ValueError)):
                    verify.check(rows, ["R2_pass45"], verify.SEEDS, verify.FOCUS)

    def test_duplicate(self):
        data = verify.read("validation")
        data[0] = data[1]
        with self.assertRaises((KeyError, AssertionError)):
            verify.check(data, ["R2_pass45"], verify.SEEDS, verify.FOCUS)

    def test_missing(self):
        with self.assertRaises(AssertionError):
            verify.check(
                verify.read("validation")[1:], ["R2_pass45"], verify.SEEDS, verify.FOCUS
            )

    def test_original_failure(self):
        failed = verify.read("rejected")
        with (
            patch.object(verify, "SEEDS", range(331, 336)),
            patch.object(verify, "read", return_value=failed),
        ):
            verify.check(failed, ["R2_pass45"], verify.SEEDS, verify.FOCUS)
            with self.assertRaises(AssertionError):
                verify.require_gate()

    def test_frozen_version(self):
        verify.require_gate()


if __name__ == "__main__":
    unittest.main()

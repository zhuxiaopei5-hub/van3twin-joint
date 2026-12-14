"""Run all six routes only after independent validation on both problem turns."""

import sys

from channels import ready
from experiment import FOCUS, PILOT, TEST, batch, gate
from joint import cases

HOLDOUT = list(range(161, 166))


def main():
    for name, seeds, controls in [
        ("guard_pilot", PILOT, []),
        ("guard_check", TEST, []),
        ("holdout", HOLDOUT, ["TURN", "NO_INTENT", "NO_BATCH"]),
    ]:
        rows = batch(FOCUS, seeds, ["EKF", "RSSI", "GUARD", *controls], name)
        gate(rows, seeds, "GUARD")
        print(name, "PASS", flush=True)
    if "all" in sys.argv:
        labels = [r["label"] for r in cases(ready())]
        batch(labels, HOLDOUT, ["DIST", "RSSI", "EKF", "GUARD"], "full")


if __name__ == "__main__":
    main()

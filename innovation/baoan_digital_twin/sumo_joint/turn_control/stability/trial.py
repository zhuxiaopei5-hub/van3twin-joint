"""Run experiments in order. A gate failure prevents full-route execution."""

import sys

from experiment import batch
from metrics import (
    BENDS,
    CASES,
    CHECK,
    DEV,
    FOCUS,
    FULL,
    METHODS,
    OUT,
    R3,
    REPEAT,
    ROUTES,
    STUDIES,
    gate,
    preflight,
    read,
)


def trial(labels, seeds, methods, name):
    return batch(labels, seeds, methods, name, output=OUT, extended=True)


def run(stage):
    if not __debug__:
        raise RuntimeError("Enable assertions")
    if stage == "pilot":
        for name, methods in STUDIES.items():
            trial(CASES, DEV, methods, name)
        return
    if stage == "confirm":
        trial([R3], REPEAT, FOCUS + ["COST13503"], "repeat")
        gate(read("repeat"))
        trial(CASES, CHECK, FOCUS, "confirm")
    preflight()
    print("Stability gate PASS", flush=True)
    if stage == "full":
        trial(ROUTES + BENDS, FULL, METHODS, "full")


if __name__ == "__main__":
    run(sys.argv[1])

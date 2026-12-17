"""Freeze the filtered single-block rule before fresh, paired validation."""

import sys

from metrics import (
    BENDS,
    CASES,
    CHECK,
    FILTER,
    FINAL,
    FRESH,
    LATCH,
    R3,
    REPEAT,
    ROUTES,
    filtered,
    gate,
    preflight,
    study,
)
from trial import trial


def run(stage):
    repeat, confirm = preflight()
    if stage == "repeat":
        extra = trial([R3], REPEAT, [FILTER, LATCH], "filter_repeat")
        gate(repeat + extra, candidate=LATCH)
        extra = trial(CASES, CHECK, [LATCH], "filter_check")
        gate(confirm + extra, focus=True, candidate=LATCH)
        return
    filtered()
    if stage == "check":
        rows = trial(CASES, FRESH, FINAL, "fresh")
    else:
        rows = study("fresh", FRESH, CASES, FINAL)
    try:
        gate(rows, focus=True, candidate=LATCH)
    except ValueError as exc:
        if stage != "check":
            raise
        print("Fresh gate failed, no expansion", exc)
        return
    print("Fresh validation PASS", flush=True)
    if stage == "full":
        trial(ROUTES + BENDS, FRESH, FINAL, "final")


if __name__ == "__main__":
    run(sys.argv[1])

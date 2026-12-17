"""Fixed paired cohorts. Reuse the original stability criteria."""

import csv
from pathlib import Path

from stability.metrics import BENDS, CASES, FRESH, LATCH, R3, ROUTES, gate, validate

OUT = Path(__file__).resolve().parent / "results"
PILOT = ["EXIT" + str(i) for i in (0, 1, 2, 4, 5, 7, 11, 15, 23)]
ABLATIONS = ["EXIT" + str(i) for i in (0, 7, 16, 17, 19, 21, 22, 23)]
CANDIDATE = "EXIT23"
FOCUS = ["RSSI", "GUARD", "LINK63", LATCH, CANDIDATE]
ALL = ["DIST", *FOCUS]
CHECK = range(221, 226)
FULL = range(231, 236)


def read(name):
    with (OUT / (name + ".csv")).open() as f:
        return list(csv.DictReader(f))


def plans():
    return {
        "pilot": ([R3], FRESH, PILOT),
        "recheck": (CASES, FRESH, FOCUS),
        "confirm": (CASES, CHECK, FOCUS),
        "full": (ROUTES + BENDS, FULL, ALL),
        "ablation": ([R3], CHECK, ABLATIONS),
    }


def checked(name):
    if not __debug__:
        raise RuntimeError("Assertions required")
    labels, seeds, methods = plans()[name]
    rows = read(name)
    validate(rows, seeds, labels, methods)
    if name in ("recheck", "confirm"):
        gate(rows, focus=True, candidate=CANDIDATE)
    return rows

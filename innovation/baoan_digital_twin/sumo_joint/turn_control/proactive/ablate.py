"""Additional checks: persist current geometry instead of forecasting, and live controls."""

import os
import sys
from concurrent.futures import ThreadPoolExecutor

from experiment_match import BASE, OUT, run
from layout import WORK
from summary import save


def ablate(label):
    cue = WORK / label / "obstacle.txt"
    hold = WORK / label / "persist.txt"
    with hold.open("w") as f:
        for line in cue.read_text().splitlines():
            stamp, current, *_ = line.split()
            print(stamp, *([current] * 11), file=f)
    plan = [
        (p, s, a, m, v, l, c)
        for s in range(311, 316)
        for p in [150, 200]
        for a, m, v, l, c in [
            ("persist", BASE, 15, 0, hold),
            ("live_rssi", "RSSI", 0, 1, cue),
            ("live_dist", "DIST", 0, 1, cue),
            ("live_radio", BASE, 11, 1, cue),
        ]
    ]
    with ThreadPoolExecutor(int(os.environ.get("JOBS", "7"))) as pool:
        data = list(pool.map(run, plan))
    save(OUT / (label + "_ablate.csv"), data)


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Assertions required")
    for name in sys.argv[1:]:
        ablate(name)

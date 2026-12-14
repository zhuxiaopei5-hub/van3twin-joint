"""One uninterrupted ns-3 run for each paired route, periodic source and method."""

import concurrent.futures as cf
import os
from pathlib import Path

from channels import ready
from experiment import job, stream
from joint import cases
from stream_audit import check
from summary import save

OUT = Path(__file__).resolve().parent / "results"
METHODS = ["DIST", "RSSI", "LINK63", "COST226495", "EXIT23", "EXIT55"]


def run(routes, seeds, periods, methods, name):
    OUT.mkdir(exist_ok=True)
    plan = [r for r in cases(ready()) if r["label"] in routes]
    assert len(plan) == len(routes)
    inputs = {r["label"]: stream(r) for r in plan}
    jobs = [
        ((r, s, m, inputs[r["label"]], True), p)
        for s in seeds
        for p in periods
        for r in plan
        for m in methods
    ]

    def simulate(args):
        item, p = args
        return job(item, period_ms=p)

    with cf.ThreadPoolExecutor(int(os.environ.get("JOBS", "6"))) as pool:
        rows = list(pool.map(simulate, jobs))
    turns = {"R" + str(r["route"]): r["turns"] for r in ready()}
    observed = [b for row in rows for b in check(row, turns[row["case"]])]
    for period in periods:
        for m in methods:
            if not m.startswith("EXIT"):
                continue
            active = [r for r in rows if r["method"] == m and r["period_ms"] == period]
            assert sum(r["changed"] for r in active) > 0
    assert len(observed) == len(seeds) * len(periods) * len(methods) * sum(
        len(turns[r]) for r in routes
    )
    if name == "pilot":
        assert all(r["tail_ok"] for r in rows)
    print("Runs with >1s tail outage", sum(1 - r["tail_ok"] for r in rows), flush=True)
    save(OUT / (name + ".csv"), rows)
    save(OUT / (name + "_turns.csv"), observed)
    print("Accounting verified", name, len(rows), len(observed), flush=True)
    return rows


if __name__ == "__main__":
    import sys

    if not __debug__:
        raise RuntimeError("Enable assertions")
    run(["R3", "R6"], [241], [150, 200], METHODS, "pilot")
    if "full" in sys.argv:
        run([f"R{i}" for i in range(1, 7)], range(251, 256), [150, 200], METHODS, "full")

"""Offline integrity, deadline accounting and independent validation gate."""

import csv
import sys
from statistics import mean

from due_config import ARMS, OUT, STAGES
from verify_coverage import METRICS, validate_runs
from verify_net import aggregate

FIELDS = METRICS + [
    "eligible",
    "ontime",
    "oldest_pending_ms",
    "overdue_at_admit",
    "unissued_eligible",
    "median_ms",
    "max_ahead_ms",
    "max_behind_ms",
]
INVARIANTS = [
    "actions",
    "wire",
    "decode_clock",
    "decoded",
    "issued",
    "goodput_mbps",
    "repair_tx",
    "switches",
    "sent_bytes",
    "non_payload",
    "max_gap_s",
    "gap_s",
    "end_gap_s",
    "tail_blocks",
    "eligible",
    "skipped",
    "unserved",
    "tier8",
    "tier32",
    "tier64",
]


def read(name):
    with (OUT / (name + ".csv")).open() as f:
        return list(csv.DictReader(f))


def export(name, rows, write):
    if write:
        with (OUT / (name + ".csv")).open("w") as f:
            w = csv.DictWriter(f, fieldnames=list(rows[0]), lineterminator="\n")
            w.writeheader()
            w.writerows(rows)
    else:
        assert read(name) == [{k: str(v) for k, v in r.items()} for r in rows], name


def key(r):
    return r["case"], r["period_ms"], r["run"]


def matched(phase):
    names, seeds, arms = STAGES[phase]
    rows = validate_runs(read(phase), names, seeds, arms, ARMS)
    base = {key(r): r for r in rows if r["arm"] == "joint"}
    for r in rows:
        if r["arm"] in ("one", "fixed", "due"):
            for k in INVARIANTS:
                assert r[k] == base[key(r)][k], (key(r), r["arm"], k)
            assert int(r["max_behind_ms"]) <= (1000 if r["arm"] == "one" else 1500)
    return rows


def gate():
    if not __debug__:
        raise RuntimeError("Assertions required")
    rows = matched("focus")
    for p in ["150", "200"]:

        def avg(a, k, p=p):
            return mean(
                float(r[k]) for r in rows if r["arm"] == a and r["period_ms"] == p
            )

        gain = avg("due", "ontime_pct") - avg("joint", "ontime_pct")
        print("focus", p, "gain pp", gain, "p95 ms", avg("due", "p95_ms"), flush=True)
        if gain <= 0 or avg("due", "p95_ms") > ({"150": 9800, "200": 5100}[p]):
            raise ValueError("Focus performance failed")
    return rows[0]["binary"]


def report(write):
    binary = gate()
    for phase in STAGES:
        rows = matched(phase)
        assert rows[0]["binary"] == binary
        names, _, arms = STAGES[phase]
        means, pairs = aggregate(rows, names, arms, "due", FIELDS)
        export(phase + "_means", means, write)
        export(phase + "_paired", pairs, write)
        print(phase, len(rows), "rows verified")
        if phase == "routes":
            for r in means:
                if r["scene"] == "all" and r["arm"] == "due":
                    target, limit = (30, 9800) if r["period_ms"] == 150 else (58, 5100)
                    print(
                        r["period_ms"],
                        r["ontime_pct"],
                        r["p95_ms"],
                        "meets targets",
                        r["ontime_pct"] >= target and r["p95_ms"] <= limit,
                    )


if __name__ == "__main__":
    if "--gate" in sys.argv:
        gate()
    else:
        report("--write" in sys.argv)

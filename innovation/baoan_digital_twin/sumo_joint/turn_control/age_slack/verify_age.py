"""Offline checks of matched radio behaviour, age/slack selection and service outcomes."""

import csv
import sys
from statistics import mean

from age_config import ARMS, OUT, STAGES, WIDE
from verify_coverage import validate_runs
from verify_due import FIELDS, INVARIANTS, key
from verify_net import aggregate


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
        assert read(name) == [{k: str(v) for k, v in x.items()} for x in rows], name


def matched(phase):
    if not __debug__:
        raise RuntimeError("Enable assertions")
    scenes, seeds, arms = STAGES[phase]
    rows = validate_runs(read(phase), scenes, seeds, arms, ARMS)
    ref = {key(x): x for x in rows if x["arm"] == "due"}
    for x in rows:
        if x["arm"] not in ("guard", "wide_age", "age"):
            continue
        for k in INVARIANTS:
            assert x[k] == ref[key(x)][k], (key(x), x["arm"], k)
        assert int(x["max_behind_ms"]) <= (3000 if int(x["mode"]) & WIDE else 1500)
    return rows


def metrics(rows, p):
    def diff(k):
        def avg(a):
            return mean(
                float(x[k]) for x in rows if x["period_ms"] == p and x["arm"] == a
            )

        return avg("age") - avg("due")

    return diff("ontime_pct"), diff("p95_ms")


def gate():
    rows = matched("focus")
    for p in ["150", "200"]:
        gain, delay = metrics(rows, p)
        print("focus", p, "delta pp/ms", gain, delay, flush=True)
        if gain < 0 or delay >= 0:
            raise ValueError("Age/slack validation failed")
    return rows[0]["binary"]


def report(write):
    binary = gate()
    for phase, (scenes, _, arms) in STAGES.items():
        rows = matched(phase)
        assert rows[0]["binary"] == binary
        means, pairs = aggregate(rows, scenes, arms, "age", FIELDS)
        export(phase + "_means", means, write)
        export(phase + "_paired", pairs, write)
        print(phase, len(rows), "verified")
        if phase == "routes":
            for p in ("150", "200"):
                row = next(
                    r
                    for r in means
                    if r["scene"] == "all"
                    and r["arm"] == "age"
                    and int(p) == r["period_ms"]
                )
                t, h = (30, 9800) if p == "150" else (58, 5100)
                gain, delay = metrics(rows, p)
                print(
                    p,
                    "delta pp/ms",
                    gain,
                    delay,
                    "joint objective",
                    gain >= 0
                    and delay < 0
                    and row["ontime_pct"] >= t
                    and row["p95_ms"] <= h,
                )


if __name__ == "__main__":
    if "--gate" in sys.argv:
        gate()
    else:
        report("--write" in sys.argv)

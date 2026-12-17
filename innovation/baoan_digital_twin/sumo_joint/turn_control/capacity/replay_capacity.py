"""Audit the two real schedules first, then change one component at a time."""

import csv
import sys
from collections import defaultdict
from functools import lru_cache
from math import ceil, sqrt
from statistics import mean

import cohort
import window_loss
from capacity_model import ROOT, cell, predict, select, tables
from records import check_order, extract, unpack
from replay_loss import FULL, replay
from verify_capacity import export, matched, read
from verify_due import key

MODES = {
    "loss": {},
    "capacity": {},
    "constant": {"constant": True},
    "no_terminal": {"terminal": False},
    "no_growth": {"growth_guard": False},
    "unprotected": {"risk": False},
    "early_1s": {"end_offset": -1000},
    "late_1s": {"end_offset": 1000},
    "unknown_end": {"end_offset": 10**9},
}


@lru_cache(None)
def constant(p):
    with (ROOT / "rates.csv").open() as f:
        rows = [r for r in csv.DictReader(f) if int(r["period_ms"]) == p]
    return sum(float(r["blocks"]) * int(r["n"]) for r in rows) / sum(
        int(r["n"]) for r in rows
    )


def schedule(g, p, stop, **flags):
    order = []
    pending = []
    released = 0
    history = []
    rates = {}
    # Perturb only the end communicated to the scheduler, never the
    # actual service window, decoded cohort or denominator used in metrics.
    stop += flags.pop("end_offset", 0)
    fixed = flags.pop("constant", False)
    for j, (t, f, w, k, _) in enumerate(g):
        count = 1 + int((round(t, 5) - 3160) // p)
        pending.extend(range(released, count))
        released = count
        if not k:
            rate = (
                constant(p)
                if fixed
                else predict(p, w, j >= 10 and t - history[-10] > 2100)
            )
            rates[j] = rate
        history.append(t)
        choice = select(p, t, f, w, k, j, pending, rate, stop, **flags)
        pending.remove(choice)
        assert (j - choice) * p <= 3000
        order.append(choice)
    assert not pending or (len(order) - pending[0]) * p <= 3000
    return order, rates


def metrics(order, d, p, n):
    delay = sorted(t - 3160 - p * order[j] for j, t in d.items())
    ok = sum(order[j] < n and t <= 4160 + p * order[j] for j, t in d.items())
    return ok, round(delay[ceil(0.95 * len(d)) - 1], 3)


def prediction_scores(g, d, rates, p, stop):
    for j, y in rates.items():
        t, _, word, k, _ = g[j]
        assert k == 0
        if t + 1000 > stop:
            continue
        slow = j >= 10 and t - g[j - 10][0] > 2100
        actual = sum(i >= j and t <= v <= t + 1000 for i, v in d.items())
        yield actual, y, cell(p, word, slow) not in tables()[0]


def errors(group):
    for p, obs in sorted(group.items()):
        for method in ("constant", "conditional"):
            y = [b if method == "conditional" else constant(p) for _, b, _ in obs]
            err = [v - row[0] for v, row in zip(y, obs)]
            yield {
                "period_ms": p,
                "model": method,
                "n": len(obs),
                "unseen": sum(u for _, _, u in obs),
                "actual": round(mean(a for a, _, _ in obs), 5),
                "predicted": round(mean(y), 5),
                "bias": round(mean(err), 5),
                "mae": round(mean(map(abs, err)), 5),
                "rmse": round(sqrt(mean(x * x for x in err)), 5),
            }


def verify(phase, write=False):
    window_loss.summarize(phase, write, matched, read, export, "loss", "capacity")
    live = {(key(r), r["arm"]): r for r in matched(phase)}
    refs = {k: v for (k, a), v in live.items() if a == "loss"}
    results = []
    tests = defaultdict(list)
    blocks = []
    for raw in read(phase + "_clocks"):
        idx = key(raw)
        ref = refs.pop(idx)
        p, n = int(ref["period_ms"]), int(ref["eligible"])
        stop = round(float(ref["deadline_s"]) * 1000)
        g, d = unpack(raw, ref)
        for method, flags in MODES.items():
            if method == "loss":
                order, _ = replay(g, p, stop, FULL)
                original = order
            else:
                order, rates = schedule(g, p, stop, **flags)
                if method == "capacity":
                    blocks.extend(cohort.events(ref, original, order, d))
                    tests[p].extend(prediction_scores(g, d, rates, p, stop))
            ok, p95 = metrics(order, d, p, n)
            if method in ("loss", "capacity"):
                row = live[idx, method]
                check_order(raw, order, row)
                assert ok == int(row["ontime"]) and p95 == float(row["p95_ms"])
            results.append(
                {
                    "case": idx[0],
                    "period_ms": p,
                    "run": idx[2],
                    "arm": method,
                    "eligible": n,
                    "ontime": ok,
                    "p95_ms": p95,
                    "worst_ms": round(
                        max(t - 3160 - p * order[j] for j, t in d.items()), 3
                    ),
                }
            )
    assert not refs
    export(phase + "_cohort", list(cohort.summarize(blocks, live)), write)
    means = []
    for p in [150, 200]:
        for method in MODES:
            a = [x for x in results if x["arm"] == method and x["period_ms"] == p]
            means.append(
                {
                    "period_ms": p,
                    "arm": method,
                    "n": len(a),
                    "ontime": sum(x["ontime"] for x in a),
                    "ontime_pct": round(
                        mean(100 * x["ontime"] / x["eligible"] for x in a), 6
                    ),
                    "p95_ms": round(mean(x["p95_ms"] for x in a), 4),
                    "worst_ms": round(mean(x["worst_ms"] for x in a), 4),
                }
            )
    export(phase + "_prediction", list(errors(tests)), write)
    export(phase + "_replay", results, write)
    export(phase + "_ablation", means, write)
    print(
        phase,
        len(results) // len(MODES),
        "pairs with exact admission hashes and deadline metrics",
    )


if __name__ == "__main__":
    for phase in [x for x in sys.argv[1:] if not x.startswith("--")]:
        if "--traces" in sys.argv:
            extract(phase)
        verify(phase, "--write" in sys.argv)

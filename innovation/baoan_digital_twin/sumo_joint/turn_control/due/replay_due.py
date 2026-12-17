"""Counterfactual source order on recorded joint grants, with separate outcome scoring."""

import sys
from math import ceil
from statistics import mean

from coverage_guard.coding import parity
from trace_audit import directory, table
from verify_coverage import read as prior
from verify_due import export, key, matched

OPTIONS = ("one", "fixed", "strict", "due")


def positions(r):
    d = directory(r)
    prefixes = {x["seq"]: int(x["prefix"]) for x in table(d / "exit.csv")}
    schedule = []
    decoded = {}
    for x in table(d / "packets.csv"):
        t = float(x["time_s"]) * 1000
        if x["event"] == "WIRE_TX" and x["kind"] == "5" and int(x["target"]):
            size = 602 + parity(r["mode"], x["seq"])
            assert int(x["chunk"]) == 600 * len(schedule)
            for i in range(1, 1 + int(x["bitmap"]) // 600):
                airtime = (prefixes[x["seq"]] + i * size) * 0.243734286969
                schedule.append((t, t + 12 + airtime + 169.949926))
        if x["event"] == "DECODE_DONE" and t <= float(r["deadline_s"]) * 1000:
            decoded[int(x["chunk"]) // 600] = t
    assert len(schedule) * 600 == int(r["issued"]) and len(decoded) * 600 == int(
        r["decoded"]
    )
    return schedule, decoded


def select(schedule, p, arm):
    """No recorded outcome, application cutoff, or future admission is available here."""
    if arm not in OPTIONS:
        raise ValueError(arm)
    order = []
    waiting = set()
    next_id = 0
    for serial, (now, expected) in enumerate(schedule):
        while 3160 + next_id * p <= round(now, 5):
            waiting.add(next_id)
            next_id += 1
        oldest = min(waiting)
        debt = (1 + serial - oldest) * p
        allowed = debt <= (1000 if arm in ("one", "strict") else 1500)
        if arm in ("strict", "due") and debt > p:
            allowed &= 3 * debt + len(waiting) * p <= 9000
        chosen = oldest
        if allowed:
            chosen = min(
                (i for i in waiting if 4160 + i * p >= expected), default=oldest
            )
        order.append(chosen)
        waiting.remove(chosen)
    return order


def replay(phase):
    rows = (
        [r for r in prior("routes") if r["arm"] == "joint"]
        if phase == "prior"
        else matched(phase)
    )
    actual = {(key(r), r["arm"]): r for r in rows}
    out = []
    for r in rows:
        if r["arm"] != "joint":
            continue
        schedule, decoded = positions(r)
        p = int(r["period_ms"])
        eligible = int(r["eligible"])
        for arm in OPTIONS:
            order = select(schedule, p, arm)
            latencies = sorted(t - 3160 - order[j] * p for j, t in decoded.items())
            assert latencies[0] >= 0
            ok = sum(
                order[j] < eligible and t <= 4160 + order[j] * p
                for j, t in decoded.items()
            )
            p95 = round(latencies[ceil(0.95 * len(latencies)) - 1], 3)
            live = actual.get((key(r), arm))
            if live:
                assert order == [
                    int(x["source"]) for x in table(directory(live) / "admission.csv")
                ]
                assert ok == int(live["ontime"]) and p95 == float(live["p95_ms"])
            out.append(
                {
                    **{k: r[k] for k in ("case", "period_ms", "run")},
                    "arm": arm,
                    "ontime": ok,
                    "eligible": eligible,
                    "ontime_pct": round(100 * ok / eligible, 6),
                    "p95_ms": p95,
                    "online_match": int(bool(live)),
                }
            )
    export(phase + "_replay", out, True)
    for p in ("150", "200"):
        for a in OPTIONS:
            subset = [x for x in out if x["period_ms"] == p and x["arm"] == a]
            print(
                phase,
                p,
                a,
                *[
                    round(mean(x[k] for x in subset), 3)
                    for k in ("ontime_pct", "p95_ms")
                ],
                flush=True,
            )


if __name__ == "__main__":
    for phase in sys.argv[1:]:
        replay(phase)

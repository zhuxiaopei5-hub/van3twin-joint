"""Factorial replay of source selection on the previous policy's actual wire grants."""

import sys
from math import ceil
from statistics import mean

from audit_age import directory, positions, select, table
from verify_age import export, matched, read
from verify_due import key

ARMS = ("due", "guard", "guard_est", "wide_age", "age")


def run(phase):
    rows = matched(phase)
    out = []
    for r in rows:
        if r["arm"] != "due":
            continue
        packets = table(directory(r) / "packets.csv")
        tx = {
            q["seq"]: int(q["bitmap"])
            for q in packets
            if q["event"] == "PC5_RX" and q["kind"] == "3"
        }
        flags = [
            (tx[q["seq"]] >> 24) & 7
            for q in packets
            if q["event"] == "WIRE_TX" and q["kind"] == "5" and int(q["target"])
            for _ in range(int(q["bitmap"]) // 600)
        ]
        schedule, dec = positions(r)
        for arm in ARMS:
            p = int(r["period_ms"])
            ids = select(schedule, flags, p, round(float(r["deadline_s"]) * 1000), arm)
            ok = sum(
                ids[j] < int(r["eligible"]) and t <= 4160 + ids[j] * p
                for j, t in dec.items()
            )
            delay = sorted(t - 3160 - ids[j] * p for j, t in dec.items())
            out.append(
                {
                    **{k: r[k] for k in ("case", "period_ms", "run", "eligible")},
                    "arm": arm,
                    "ontime": ok,
                    "ontime_pct": round(100 * ok / int(r["eligible"]), 6),
                    "p95_ms": round(delay[ceil(0.95 * len(delay)) - 1], 3),
                    "max_behind_ms": max((j - i) * p for j, i in enumerate(ids)),
                }
            )
    export(phase + "_replay", out, True)


def verify(phase, write):
    rows = matched(phase)
    observed = {(key(r), r["arm"]): r for r in rows}
    todo = {(key(r), a) for r in rows if r["arm"] == "due" for a in ARMS}
    replay = read(phase + "_replay")
    for x in replay:
        k = key(x), x["arm"]
        todo.remove(k)
        assert int(x["max_behind_ms"]) <= (
            3000 if x["arm"] in ("age", "wide_age") else 1500
        )
        assert x["eligible"] == observed[key(x), "due"]["eligible"]
        assert round(100 * int(x["ontime"]) / int(x["eligible"]), 6) == float(
            x["ontime_pct"]
        )
        if k in observed:
            for metric in ["p95_ms", "ontime", "ontime_pct", "max_behind_ms"]:
                assert x[metric] == observed[k][metric], (k, metric)
    assert not todo
    out = []
    for p in ("150", "200"):
        for arm in ARMS:
            subset = [x for x in replay if x["period_ms"] == p and x["arm"] == arm]
            out.append(
                {
                    "period_ms": p,
                    "arm": arm,
                    "n": len(subset),
                    "live": int((key(subset[0]), arm) in observed),
                    **{
                        k: round(mean(float(x[k]) for x in subset), 6)
                        for k in ["ontime_pct", "p95_ms", "max_behind_ms"]
                    },
                }
            )
    export(phase + "_replay_means", out, write)
    print(phase, len(replay), "factorial replays reconciled")


if __name__ == "__main__":
    for phase in [x for x in sys.argv[1:] if not x.startswith("--")]:
        if "--run" in sys.argv:
            run(phase)
        verify(phase, "--run" in sys.argv or "--write" in sys.argv)

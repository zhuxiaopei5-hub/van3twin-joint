"""Reconcile PC5 reports, paced authorizations and original source deadlines."""

import sys
from collections import Counter
from itertools import pairwise
from statistics import mean

from audit_due import count
from coverage_guard.coding import parity
from trace_audit import directory, table
from verify_rate import export, key, matched

FRAME_MS = 0.243734286969


def pacing(r):
    d = directory(r)
    p = int(r["period_ms"])
    reports = {}
    issues = []
    for x in table(d / "packets.csv"):
        if x["event"] == "PC5_RX" and x["kind"] == "3":
            reports[x["seq"]] = x
        if x["event"] == "WIRE_TX" and x["kind"] == "5" and int(x["target"]):
            issues.append(x)
    prefixes = {x["seq"]: int(x["prefix"]) for x in table(d / "exit.csv")}
    guards = Counter()
    used = 0
    gaps = []
    for x, y in pairwise(issues):
        seq = x["seq"]
        t = float(x["time_s"]) * 1000
        report = reports[seq]
        assert float(report["time_s"]) <= float(x["time_s"])
        word = int(report["bitmap"])
        q = (word >> 29) & 3
        assert q in (0, 1, 2)
        if r["arm"] not in ("rate", "instant"):
            assert q == 0
        if q == 2:
            assert p == 150 and not (word >> 24) & 7
        queued = 1 + (round(t, 5) - 3160) // p - int(x["chunk"]) // 600
        guard = 5 if q == 1 and queued >= 2 else 20 if q == 2 else 12
        guards[guard] += 1
        k = int(x["bitmap"]) // 600
        assert 0 < k <= queued
        frames = prefixes[seq] + k * (602 + parity(r["mode"], seq))
        gap = 1000 * float(y["time_s"]) - t - frames * FRAME_MS
        assert gap >= guard - 1e-4, (d, seq, gap, guard)
        used += int(gap < 12 - 1e-4)
        gaps.append(gap)
    assert len(issues) == int(r["grants"])
    return {
        "fast": guards[5],
        "normal": guards[12],
        "slow": guards[20],
        "shortened": used,
        "mean_gap_ms": round(mean(gaps), 6),
        "issued_mbps": round(
            int(r["issued"]) * 2176 * 8 / (float(r["deadline_s"]) - 3.16) / 1e6, 6
        ),
    }


def run(phase):
    out = []
    baseline = {}
    for r in sorted(matched(phase), key=lambda x: x["arm"] != "age"):
        states, worst = count(r, phase)
        if r["arm"] == "age":
            baseline[key(r)] = states
        pairs = list(zip(baseline[key(r)], states, strict=True))
        out.append(
            {
                **{k: r[k] for k in ("case", "period_ms", "run", "arm", "binary")},
                **{
                    k: states.count(k)
                    for k in (
                        "ok",
                        "expired_at_admit",
                        "late_in_flight",
                        "unissued",
                        "undecoded",
                    )
                },
                "rescued": sum(a != "ok" and b == "ok" for a, b in pairs),
                "displaced": sum(a == "ok" and b != "ok" for a, b in pairs),
                "worst_ms": round(worst, 3),
                **pacing(r),
            }
        )
    export(phase + "_audit", out, True)
    print(phase, len(out), "traces reconciled")


if __name__ == "__main__":
    run(sys.argv[1])

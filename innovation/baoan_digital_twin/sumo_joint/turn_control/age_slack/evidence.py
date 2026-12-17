"""Reconcile saved queue/service decomposition and paired outcomes using standard Python."""

import sys
from math import ceil
from statistics import mean

from age_config import STAGES
from verify_age import export, matched, read
from verify_due import key
from verify_due import read as previous


def checks(phase):
    prior = phase == "prior"
    rows = previous("routes") if prior else matched(phase)
    arms = (
        ["due"]
        if prior
        else [a for a in STAGES[phase][2] if a not in ("control", "rssi", "dist")]
    )
    ix = {(key(x), x["arm"]): x for x in rows if x["arm"] in arms}
    left = set(ix)
    data = read(phase + "_audit")
    for r in data:
        pair = (key(r), r["arm"])
        left.remove(pair)
        a = ix[pair]
        b = ix[key(r), "due"]
        assert r["ok"] == a["ontime"] and r["eligible"] == a["eligible"]
        assert r["unissued"] == a["unissued_eligible"]
        ns = [
            int(r[k])
            for k in [
                "ok",
                "unissued",
                "undecoded",
                "expired_at_admit",
                "late_in_flight",
            ]
        ]
        assert min(ns) >= 0 and sum(ns) == int(a["eligible"])
        gain, lost = int(r["rescued"]), int(r["displaced"])
        assert gain - lost == int(a["ontime"]) - int(b["ontime"])
        assert 0 <= gain <= int(a["ontime"]) and 0 <= lost <= int(b["ontime"])
        n = int(a["decoded"]) // 600
        tail = int(r["tail_n"])
        assert tail == n - ceil(0.95 * n) + 1
        assert 0 <= int(r["tail_with_repair"]) <= tail
        assert r["p95_ms"] == a["p95_ms"]
        t = float(r["tail_mean_ms"])
        assert float(r["p95_ms"]) - 0.001 <= t <= float(r["max_ms"]) + 0.001
        assert (
            abs(t - (float(r["queue_sum_ms"]) + float(r["service_sum_ms"])) / tail)
            < 0.00001
        )
        assert min(float(r["queue_sum_ms"]), float(r["service_sum_ms"])) >= 0
    assert not left
    out = []
    for name in sorted({r["case"] for r in data}) + ["all"]:
        for p in ("150", "200"):
            for a in arms:
                q = [
                    r
                    for r in data
                    if (name == "all" or name == r["case"])
                    and r["arm"] == a
                    and r["period_ms"] == p
                ]
                sums = {
                    k: sum(int(v[k]) for v in q)
                    for k in [
                        "tail_n",
                        "tail_with_repair",
                        "eligible",
                        "ok",
                        "unissued",
                        "undecoded",
                        "expired_at_admit",
                        "late_in_flight",
                        "rescued",
                        "displaced",
                    ]
                }
                out.append(
                    dict(
                        scene=name,
                        period_ms=p,
                        arm=a,
                        n=len(q),
                        **sums,
                        tail_queue_ms=round(
                            sum(float(x["queue_sum_ms"]) for x in q) / sums["tail_n"], 6
                        ),
                        tail_service_ms=round(
                            sum(float(x["service_sum_ms"]) for x in q) / sums["tail_n"],
                            6,
                        ),
                        mean_max_ms=round(mean(float(x["max_ms"]) for x in q), 6),
                    )
                )
    return out


def stratify(rows):
    ref = {key(r): r for r in rows if r["arm"] == "due"}
    out = []
    for p in ("150", "200"):
        q = [r for r in rows if r["period_ms"] == p and r["arm"] == "age"]
        delta = [
            (
                float(r["ontime_pct"]) - float(ref[key(r)]["ontime_pct"]),
                float(r["p95_ms"]) - float(ref[key(r)]["p95_ms"]),
            )
            for r in q
        ]
        for run in sorted({x["run"] for x in q}) + ["all"]:
            parts = [x for x, r in zip(delta, q) if run == "all" or r["run"] == run]
            out.append(
                {
                    "period_ms": p,
                    "run": run,
                    "n": len(parts),
                    "ontime_delta_pp": round(mean(x for x, _ in parts), 6),
                    "p95_delta_ms": round(mean(y for _, y in parts), 6),
                    "strict_both": sum(x > 0 and y < 0 for x, y in parts),
                    "no_worse_both": sum(x >= 0 and y <= 0 for x, y in parts),
                    "ontime_worse": sum(x < 0 for x, _ in parts),
                    "p95_worse": sum(y > 0 for _, y in parts),
                }
            )
    return out


if __name__ == "__main__":
    for phase in ("prior", "focus", "routes"):
        write = "--write" in sys.argv
        export(phase + "_tails", checks(phase), write)
        if phase != "prior":
            export(phase + "_wins", stratify(matched(phase)), write)
        print(phase, "source outcomes and tail components verified")

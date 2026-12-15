"""Reconstruct matched and no-end grants independently before inspecting outcomes."""

import sys
from statistics import mean

from policy import Horizon
from records import check_order, clocks_for, unpack
from replay_capacity import metrics, schedule
from verify_due import key
from verify_horizon import export, matched, read


def order(grants, p, revision, **flags):
    stream = Horizon(p, revision)
    pending = []
    ids = []
    released = 0
    for j, (t, nom, w, k, _) in enumerate(grants):
        n = 1 + int((round(t, 5) - 3160) // p)
        assert n >= released and n > j
        pending.extend(range(released, n))
        released = n
        choice = stream.choose(t, nom, w, k, pending, **flags)
        pending.remove(choice)
        ids.append(choice)
        assert (j - choice) * p <= 3000
        assert not pending or (j + 1 - pending[0]) * p <= 3000
    return ids


def verify(phase, write=False, traces=False):
    rows = matched(phase)
    arms = {(key(r), r["arm"]): r for r in rows}
    rev = 1 if phase in ("target", "focus", "cross") else 2
    results = []
    for base, new in [("capacity", "matched"), ("blind", "horizon")]:
        name = phase + "_" + base + "_grants"
        if traces:
            export(name, clocks_for(rows, base), True)
        remaining = {k for k, a in arms if a == base}
        for raw in read(name):
            idx = key(raw)
            remaining.remove(idx)
            ref = arms[idx, base]
            p = int(ref["period_ms"])
            n = int(ref["eligible"])
            g, d = unpack(raw, ref)
            stop = round(float(ref["deadline_s"]) * 1000)
            plans = {
                "capacity": schedule(g, p, stop)[0],
                "blind": schedule(g, p, 10**9)[0],
                "v1": order(g, p, 1),
                "v2": order(g, p, 2),
                "no_burst": order(g, p, rev, burst=False),
                "no_stable": order(g, p, rev, stable=False),
            }
            for mode, ids in plans.items():
                ok, p95 = metrics(ids, d, p, n)
                if mode in [base, "v" + str(rev)]:
                    live = arms[idx, base if mode == base else new]
                    assert int(live.get("revision", 1)) == rev
                    check_order(raw, ids, live)
                    assert ok == int(live["ontime"]) and p95 == float(live["p95_ms"])
                results.append(
                    {
                        "case": idx[0],
                        "period_ms": p,
                        "run": idx[2],
                        "radio": base,
                        "queue": mode,
                        "eligible": n,
                        "ontime": ok,
                        "p95_ms": p95,
                        "worst_ms": round(
                            max(t - 3160 - p * ids[j] for j, t in d.items()), 3
                        ),
                        "last5": sum(
                            ids[j] < n
                            and t <= 4160 + p * ids[j]
                            and 4160 + p * ids[j] > stop - 5000
                            for j, t in d.items()
                        ),
                    }
                )
        assert not remaining
    export(phase + "_replay", results, write)
    summary = []
    for p, base, mode in sorted(
        {(x["period_ms"], x["radio"], x["queue"]) for x in results}
    ):
        for c in ["all", "R4", "R6"]:
            a = [
                x
                for x in results
                if x["period_ms"] == p
                and x["radio"] == base
                and x["queue"] == mode
                and c in ("all", x["case"])
            ]
            summary.append(
                {
                    "period_ms": p,
                    "radio": base,
                    "queue": mode,
                    "case": c,
                    "n": len(a),
                    "ontime_pct": round(
                        mean(100 * x["ontime"] / x["eligible"] for x in a), 6
                    ),
                    "p95_ms": round(mean(x["p95_ms"] for x in a), 4),
                    "worst_ms": round(mean(x["worst_ms"] for x in a), 4),
                    "ontime": sum(x["ontime"] for x in a),
                    "last5": sum(x["last5"] for x in a),
                }
            )
    export(phase + "_ablation", summary, write)
    print(phase, len(results) // 6, "pairs, exact admission hashes")


if __name__ == "__main__":
    for phase in [x for x in sys.argv[1:] if not x.startswith("--")]:
        verify(phase, "--write" in sys.argv, "--traces" in sys.argv)

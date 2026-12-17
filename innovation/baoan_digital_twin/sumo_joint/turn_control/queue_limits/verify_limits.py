"""Offline reconciliation of live tests with the frozen order replay."""

import csv
from pathlib import Path
from statistics import mean

import verify_timely as old

OUT = Path(__file__).resolve().parent / "results"
BASE = old.ARMS["bound"][1]
ARMS = {
    **{a: old.ARMS[a] for a in ("control", "wide", "bound")},
    "symmetric": ("COST226495", BASE | 65536),
    "adaptive": ("COST226495", BASE | 65536 | 131072),
}
PILOT = ["R2_pass45", "R5_dual"]
ROUTES = old.ROUTES
SEEDS = range(401, 406)


def read(name):
    with (OUT / (name + ".csv")).open() as f:
        return list(csv.DictReader(f))


def key(r):
    return r["case"], r["period_ms"], r["run"]


INVARIANTS = [
    "mobility",
    "actions",
    "wire",
    "decode_clock",
    "sent_bytes",
    "switches",
    "issued",
    "decoded",
    "goodput_mbps",
    "repair_tx",
    "tail_blocks",
    "last5_decoded",
    "unserved",
    "decode_gap_s",
    "eligible",
]


def check(rows, scenes, seeds):
    old.check(rows, scenes, seeds, list(ARMS), ARMS)
    bases = {key(r): r for r in rows if r["arm"] == "wide"}
    for r in rows:
        assert r["mobility"] == bases[key(r)]["mobility"]
        assert 0 <= int(r["max_behind_ms"]) <= 1000
        assert 0 <= int(r["reordered"]) <= int(r["issued"]) // 600
        assert int(r["ontime"]) <= int(r["eligible"]) - int(r["unissued_eligible"])
        assert int(r["unissued_eligible"]) >= 0
        assert int(r["over_one"]) >= 0 and int(r["max_ahead_ms"]) >= 0
        if r["arm"] in ("control", "wide"):
            assert all(
                int(r[k]) == 0
                for k in ["reordered", "max_behind_ms", "max_ahead_ms", "over_one"]
            )
        if r["arm"] == "control":
            continue
        for k in INVARIANTS:
            assert r[k] == bases[key(r)][k], (key(r), r["arm"], k)
        if r["arm"] in ("symmetric", "adaptive"):
            assert int(r["max_ahead_ms"]) <= (3000 if r["arm"] == "adaptive" else 1000)
            assert (
                0
                <= int(r["over_one"])
                <= int(r["two_sec"]) + int(r["three_sec"])
                <= int(r["issued"]) // 600
            )
        if r["arm"] != "adaptive":
            assert int(r["two_sec"]) == int(r["three_sec"]) == 0
    return rows[0]["binary"]


def gate():
    rows = read("pilot")
    binary = check(rows, PILOT, [391])
    for s in PILOT:
        for p in ["150", "200"]:
            z = {r["arm"]: r for r in rows if r["case"] == s and r["period_ms"] == p}
            for arm in ("symmetric", "adaptive"):
                assert int(z[arm]["ontime"]) > int(z["wide"]["ontime"])
                assert float(z[arm]["p95_ms"]) <= float(z["bound"]["p95_ms"]) + 0.001
                assert int(z[arm]["tail_blocks"]) > 0
    return binary


def output(name, rows, write):
    if write:
        with (OUT / (name + ".csv")).open("w") as f:
            w = csv.DictWriter(f, fieldnames=list(rows[0]), lineterminator="\n")
            w.writeheader()
            w.writerows(rows)
    else:
        assert read(name) == [{k: str(v) for k, v in r.items()} for r in rows], name


def reconcile(rows, reference, original):
    by_key = {
        key(r): r
        for r in reference
        if r["arm"] == "wide" and r["rule"] == "symmetric" and r["case"] in ROUTES
    }
    frozen = {(key(r), r["arm"]): r for r in original if r["case"] in ROUTES}
    matches = []
    for r in rows:
        if r["arm"] in ["control", "wide", "bound"]:
            prev = frozen[key(r), r["arm"]]
            for k in [
                *INVARIANTS,
                "channel",
                "cue",
                "schedule",
                "observations",
                "intent",
                "motion",
                "admission",
                "ontime",
                "p95_ms",
                "median_ms",
            ]:
                assert r[k] == prev[k], (key(r), r["arm"], k)
        if r["arm"] != "symmetric":
            continue
        prev = by_key.pop(key(r))
        fields = [
            "eligible",
            "ontime",
            "ontime_pct",
            "median_ms",
            "p95_ms",
            "max_behind_ms",
            "max_ahead_ms",
            "unissued_eligible",
        ]
        for k in fields:
            assert float(r[k]) == float(prev[k]), (key(r), k)
        assert r["overdue_at_admit"] == prev["past_deadline_before_grant"]
        matches.append(
            {
                k: r[k]
                for k in [
                    "case",
                    "period_ms",
                    "run",
                    "ontime",
                    "p95_ms",
                    "max_behind_ms",
                    "max_ahead_ms",
                ]
            }
            | {"matched_metrics": len(fields) + 1}
        )
    assert not by_key
    return matches


def ceilings(rows, limits):
    samples = {(key(r), r["arm"]): r for r in rows}
    todo = {key(r) for r in rows}
    for x in limits:
        k = key(x)
        todo.remove(k)
        assert (
            int(x["symmetric"])
            <= int(x["adaptive"])
            <= int(x["three_sec"])
            <= int(x["eligible"])
        )
        for a in ("symmetric", "adaptive"):
            r = samples[k, a]
            assert int(r["ontime"]) <= int(x[a]) <= int(r["decoded"]) // 600
            assert r["eligible"] == x["eligible"]
    assert not todo
    data = []
    for s in ROUTES + ["all"]:
        for p in ("150", "200"):
            q = [
                r
                for r in limits
                if r["period_ms"] == p and (s == "all" or r["case"] == s)
            ]
            v = {
                a: round(mean(100 * int(x[a]) / int(x["eligible"]) for x in q), 6)
                for a in ("symmetric", "adaptive", "three_sec")
            }
            data.append({"scene": s, "period_ms": p, "n": len(q), **v})
    return data


def report(write=False):
    binary = gate()
    rows = read("routes")
    assert check(rows, ROUTES, SEEDS) == binary
    old.channel_check(rows)
    output(
        "matches",
        reconcile(
            rows, old.read("queue_replay"), old.read("coverage") + old.read("remaining")
        ),
        write,
    )
    upper = ceilings(rows, read("ceilings"))
    output("ceiling_summary", upper, write)
    metrics = [
        *old.DETAIL,
        "two_sec",
        "three_sec",
        "over_one",
        "max_ahead_ms",
        "max_behind_ms",
        "oldest_pending_ms",
        "unissued_eligible",
    ]
    summary, diff = old.aggregate(rows, ROUTES, list(ARMS), "adaptive", metrics)
    _, sym = old.aggregate(rows, ROUTES, list(ARMS), "symmetric", metrics)
    output("summary", summary, write)
    output("paired", diff + sym, write)
    # Prior DIST and RSSI runs used the same recorded observations and budget.
    previous = [
        r for r in old.read("coverage") + old.read("remaining") if r["case"] in ROUTES
    ]
    old.check(previous, ROUTES, SEEDS, old.MAIN, old.ARMS)
    reference = [r for r in previous if r["arm"] in ("dist", "rssi")]
    current = {key(r): r for r in rows if r["arm"] == "control"}
    for x in reference:
        assert all(
            x[k] == current[key(x)][k]
            for k in [
                "observations",
                "schedule",
                "motion",
                "intent",
                "channel",
                "mobility",
                "cue",
                "deadline_s",
                "limit_bytes",
                "generated",
                "probes",
                "pc5_tx",
            ]
        )
    for strategy in ("adaptive", "symmetric"):
        _, pairs = old.aggregate(
            reference + [r for r in rows if r["arm"] == strategy],
            ROUTES,
            ["dist", "rssi", strategy],
            strategy,
            old.DETAIL,
        )
        output(strategy + "_vs_archived", pairs, write)
    for r in summary:
        if r["scene"] == "all":
            print(
                *(
                    r[k]
                    for k in [
                        "period_ms",
                        "arm",
                        "goodput_mbps",
                        "ontime_pct",
                        "p95_ms",
                        "over_one",
                    ]
                )
            )
    for row in upper[-2:]:
        print(row)
    print(
        "Verified",
        len(read("pilot")),
        "pilot,",
        len(rows),
        "main runs and",
        len(read("matches")),
        "fixed-window matches.",
    )


if __name__ == "__main__":
    import sys

    if not __debug__:
        raise RuntimeError("Assertions required")
    report("--write" in sys.argv)

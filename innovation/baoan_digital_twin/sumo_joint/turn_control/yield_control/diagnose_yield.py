"""Hold radio clocks fixed to separate queue changes and repair feedback."""

import sys
from collections import defaultdict
from statistics import mean

from records import unpack
from replay_yield import ARMS, metrics, order
from verify_due import key
from verify_yield import export, matched, read


def repair_window(events, write):
    # Post-hoc localization only. Never consulted by the controller.
    summary = []
    for raw in events:
        case, period, run = key(raw)
        if case != "R3" or period != "150":
            continue
        counts = []
        for command in raw["reports"].split():
            t, *_, g = command.split(":")
            if 40 <= float(t) < 43:
                counts.append([int(pair.split("-")[1]) for pair in g.split(",")])
        summary.append(
            {
                "run": run,
                "arm": raw["arm"],
                "batches": len(counts),
                "multiple_blocks": sum(len(v) > 1 for v in counts),
                "full_batches": sum(sum(v) == 320 for v in counts),
                "ordered": sum(map(sum, counts)),
            }
        )
    assert len(summary) == 8
    export("focus_r3_window", summary, write)


def summarize(phase, write):
    rows = matched(phase)
    if phase == "focus":
        repair_window(read("focus_events"), write)
    ref = {(key(x), x["arm"]): x for x in rows}
    frozen = []
    for raw in read(phase + "_events"):
        if raw["arm"] != "horizon":
            continue
        idx = key(raw)
        row = ref[idx, "horizon"]
        g, d = unpack(raw, row)
        p = int(idx[1])
        n = int(row["eligible"])
        base = order(g, p, "horizon", 3)
        for rev in (3, 4, 5):
            ids = order(g, p, "queue", rev)
            ok, tail = metrics(ids, d, p, n)
            if rev == int(row["revision"]):
                live = ref[idx, "queue"]
                assert ok == int(live["ontime"]) and tail == float(live["p95_ms"])
            frozen.append(
                {
                    "case": idx[0],
                    "period_ms": p,
                    "run": idx[2],
                    "queue": rev - 2,
                    "different_slots": sum(
                        a != b for a, b in zip(base, ids, strict=True)
                    ),
                    "delta_ok": ok - int(row["ontime"]),
                    "delta_p95_ms": round(tail - float(row["p95_ms"]), 3),
                }
            )
    export(phase + "_fixed_clock", frozen, write)
    groups = defaultdict(list)
    costs = {(key(x), x["arm"]): x for x in read(phase + "_repairs")}
    audit = {(key(x), x["arm"]): x for x in read(phase + "_audit")}
    for (idx, arm), r in ref.items():
        if arm not in ARMS:
            continue
        x = costs[idx, arm]
        assert int(x["possible"]) + int(x["other"]) == int(x["frames"])
        assert int(x["blocks"]) >= int(x["ontime_repaired"])
        for c in [idx[0], "all"]:
            groups[c, idx[1], arm].append({**r, **x, **audit[idx, arm]})
    result = []
    for (c, p, arm), items in sorted(groups.items()):
        frames = sum(int(x["frames"]) for x in items)
        live = sum(int(x["possible"]) for x in items)
        result.append(
            {
                "case": c,
                "period_ms": p,
                "arm": arm,
                "n": len(items),
                "repair_ordered": frames,
                "within_estimate": live,
                "within_pct": round(100 * live / frames, 5) if frames else "",
                **{
                    k: sum(int(x[k]) for x in items)
                    for k in [
                        "repair_tx",
                        "batches",
                        "stalled",
                        "severe",
                        "cut",
                        "blocks",
                        "ontime_repaired",
                        "eligible",
                        "ontime",
                        "last5",
                        "expired_at_admit",
                        "late_in_flight",
                        "undecoded",
                        "unissued",
                    ]
                },
                "mean_worst_ms": round(mean(float(x["worst_ms"]) for x in items), 4),
            }
        )
    export(phase + "_account", result, write)
    print(phase, len(frozen), "fixed-clock queue replays")


if __name__ == "__main__":
    summarize(sys.argv[1], "--write" in sys.argv)

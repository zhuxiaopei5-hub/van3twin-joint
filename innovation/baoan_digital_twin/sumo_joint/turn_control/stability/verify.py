"""Rebuild route/window summaries and paired differences from portable CSVs."""

import itertools
import sys
from statistics import mean

from metrics import (
    ABL,
    BENDS,
    BEST,
    CASES,
    CHECK,
    DEV,
    FILTER,
    FINAL,
    FOCUS,
    FRESH,
    FULL,
    LATCH,
    METHODS,
    R3,
    ROUTES,
    STUDIES,
    avg,
    filtered,
    gate,
    preflight,
    read,
    report,
    study,
)


def derive(rows):
    evidence = read("evidence")
    assert len(rows) == len(evidence)
    for r, v in zip(rows, evidence):
        assert all(v[k] == r[k] for k in ("case", "run", "method", "packet_sha256"))
        sites = r["sites"].split("-")
        times = list(map(float, v["authorized_at"].split("|")))
        assert (
            len(sites) == len(times)
            and times == sorted(times)
            and times[-1] < float(r["deadline_s"])
        )
        assert all(a != b for a, b in itertools.pairwise(sites))
        r["returns"] = sum(
            sites[i - 2] == sites[i] and times[i] - times[i - 1] <= 1.2
            for i in range(2, len(times))
        )
        if r["case"] == R3:
            for key, col in [("repair", "repair_frames"), ("decoded", "decoded")]:
                assert sum(
                    int(v[key + "_" + phase]) for phase in ["before", "inside", "after"]
                ) == int(r[col])
            assert int(v["decoded_inside"]) == int(r["turn_decoded"])
        if r["method"] in [BEST, LATCH]:
            assert (
                0
                <= int(v["holds"])
                <= int(v["active"]) - int(v["pressured"])
                <= int(r["decisions"])
            )
            assert bool(int(v["pressured"])) == bool(v["first_pressure_s"])


def phase_summary(rows):
    result = []
    for label, seeds, methods in [("main", FULL, METHODS), ("fresh", FRESH, FINAL)]:
        for method in methods:
            points = [
                r
                for r in rows
                if r["case"] == R3 and int(r["run"]) in seeds and r["method"] == method
            ]
            assert len(points) == len(seeds)
            stats = {"study": label, "method": method, "n": len(points)}
            for stage in ["before", "inside", "after"]:
                for key in ["repair", "decoded"]:
                    field = key + "_" + stage
                    stats[field] = avg(points, field)
            result.append(stats)
    return result


def aggregate(label, rows, methods, stats, pairs, candidate=BEST):
    sets = {}
    fields = [
        "turn_decoded",
        "decoded_pct",
        "goodput_mbps",
        "repair_tx",
        "sent_bytes",
        "switches",
        "returns",
        "complete",
    ]
    for method in methods:
        sub = [r for r in rows if r["method"] == method]
        sets[method] = {(r["case"], r["run"]): r for r in sub}
        z = {"group": label, "method": method, "n": len(sub)}
        for key in fields:
            z[key] = round(avg(sub, key), 6) if sub[0].get(key, "") != "" else ""
        z["repair_share_pct"] = round(avg(sub, "repair_tx") * 220800 / avg(sub, "sent_bytes"), 5)
        z["efficiency_pct"] = round(avg(sub, "decoded") * 217600 / avg(sub, "sent_bytes"), 5)
        stats.append(z)
    if candidate not in sets:
        return
    main = sets[candidate]
    for method, base in sets.items():
        if method == candidate:
            continue
        assert main.keys() == base.keys()
        for key in fields:
            if rows[0].get(key, "") == "":
                continue
            dif = [float(main[j][key]) - float(base[j][key]) for j in main]
            direction = -1 if key in ["switches", "returns", "repair_tx", "sent_bytes"] else 1
            pairs.append(
                {
                    "group": label,
                    "candidate": candidate,
                    "control": method,
                    "metric": key,
                    "delta": round(mean(dif), 6),
                    "better": sum(direction * d > 0 for d in dif),
                    "tied": dif.count(0),
                    "worse": sum(direction * d < 0 for d in dif),
                }
            )


def verify(write=False):
    stats, pairs = [], []
    for name, methods in STUDIES.items():
        rows = study(name, DEV, CASES, methods)
        for c in CASES:
            aggregate(name + "_" + c, [r for r in rows if r["case"] == c], methods, stats, pairs)
    repeat, confirm = preflight()
    gate(repeat, candidate=ABL)
    confirm += study("ablation_check", CHECK, CASES, [ABL])
    try:
        gate(confirm, focus=True, candidate=ABL)
    except ValueError as exc:
        print("Focus-only control did not qualify", exc)
    aggregate("repeat", repeat, FOCUS + ["COST13503"], stats, pairs)
    aggregate("confirm", confirm, FOCUS + [ABL], stats, pairs)
    for c in CASES:
        aggregate(
            "confirm_" + c, [r for r in confirm if r["case"] == c], FOCUS + [ABL], stats, pairs
        )
    full = study("full", FULL, ROUTES + BENDS, METHODS)
    assert len({r["binary"] for r in repeat + confirm + full if r["method"] in [BEST, ABL]}) == 1
    old, check = filtered()
    aggregate("filter_repeat", repeat + old, FOCUS + [ABL, FILTER, LATCH], stats, pairs, LATCH)
    aggregate("filter_check", confirm + check, FOCUS + [ABL, LATCH], stats, pairs, LATCH)
    fresh = study("fresh", FRESH, CASES, FINAL)
    assert len({r["binary"] for r in old + check + fresh if r["method"] == LATCH}) == 1
    derive(full + fresh)
    assert all(r["repair_tx"] == r["repair_frames"] for r in fresh if r["case"] == R3)
    report("r3_phases", phase_summary(read("evidence")), write)
    try:
        gate(fresh, focus=True, candidate=LATCH)
    except ValueError as exc:
        print("COST226495 stopped at focus validation", exc)
    aggregate("fresh", fresh, FINAL, stats, pairs, LATCH)
    for c in CASES:
        aggregate("fresh_" + c, [r for r in fresh if r["case"] == c], FINAL, stats, pairs, LATCH)
    for label, cases in [
        ("route", ROUTES),
        ("turn", BENDS),
        ("distinct", ["R1_turn1", R3, "R4_turn1", "R4_turn2", "R6_turn2"]),
        *((c, [c]) for c in ROUTES + BENDS),
    ]:
        aggregate(label, [r for r in full if r["case"] in cases], METHODS, stats, pairs)
    report("summary", stats, write)
    report("paired", pairs, write)
    print(
        "Offline checks passed for", len(full), "main records and", len(fresh), "follow-up records"
    )
    for row in stats:
        if row["group"] in ["route", "turn", R3]:
            print(*row.values())


if __name__ == "__main__":
    verify("--write" in sys.argv)

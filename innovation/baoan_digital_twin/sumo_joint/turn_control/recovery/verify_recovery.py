"""Check retained results with standard Python. Run with the paths in run.sh."""

import csv
import sys
from statistics import mean

from settings import ARMS, EXTRA, OLD, OUT, ROUTES
from verify_net import FIELDS, aggregate, check

WINDOW = [
    "gap_s",
    "window_blocks",
    "window_new",
    "window_repairs",
    "window_reports",
    "window_tx",
    "window_rx",
]
FIELDS2 = FIELDS + [
    "decode_gap_s",
    "max_gap_s",
    "gaps_over_1s",
    "median_ms",
    "tail_blocks",
]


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
        assert read(name) == [{k: str(v) for k, v in r.items()} for r in rows], name


def verify(rows, names, seeds, formal=False):
    assert len({r["binary"] for r in rows}) == 1
    selected = [r for r in rows if r["case"] in names]
    check(selected, names, seeds, ARMS, methods=ARMS)
    prior = [r for r in rows if r["case"].endswith("_old")]
    check(
        prior,
        [n + "_old" for n in names],
        seeds,
        ["control"] if formal else OLD,
        methods=OLD,
    )
    clear = [r for r in rows if r["case"].endswith("_clear")]
    if not formal:
        check(clear, ["R5_dual_clear"], seeds, ["control", "adaptive"], methods=OLD)
    assert len(selected) + len(prior) + (0 if formal else len(clear)) == len(rows)
    same = {}
    for r in rows:
        for k in (
            "mobility",
            "intent",
            "motion",
            "limit_bytes",
            "generated",
            "period_ms",
            "channel",
            "cue",
            "poll_budget",
            "probes",
            "pc5_tx",
        ):
            if r in clear and k in (
                "channel",
                "cue",
                "poll_budget",
                "probes",
                "pc5_tx",
            ):
                continue
            key = (
                r["case"].removesuffix("_old").removesuffix("_clear"),
                r["period_ms"],
                r["run"],
                k,
            )
            assert r[k] and same.setdefault(key, r[k]) == r[k], (key, r[k], same[key])
        assert (
            abs(float(r["gap_end"]) - float(r["gap_start"]) - float(r["gap_s"])) < 1e-6
        )
        assert float(r["gap_start"]) < 21 and float(r["gap_end"]) > 17
        if formal:
            assert float(r["max_gap_s"]) >= max(
                float(r["gap_s"]), float(r["decode_gap_s"])
            )
    return selected


def gate():
    pilot = read("pilot")
    verify(pilot, ["R5_dual"], [421])
    rows = read("validation")
    verify(rows, ["R5_dual"], range(422, 426))
    assert rows[0]["binary"] == pilot[0]["binary"]
    for p in ["150", "200"]:
        group = [r for r in rows if r["period_ms"] == p]
        cand = [r for r in group if r["case"] == "R5_dual" and r["arm"] == "recover"]
        old = [
            r for r in group if r["case"] == "R5_dual_old" and r["arm"] == "adaptive"
        ]
        for k in (
            "gap_s",
            "window_blocks",
            "goodput_mbps",
            "window_repairs",
            "switches",
        ):
            print(p, k, *(round(mean(float(x[k]) for x in g), 4) for g in [old, cand]))
        for r in cand:
            orig = next(x for x in old if x["run"] == r["run"])
            assert float(r["gap_s"]) < min(2, float(orig["gap_s"])) and int(
                r["window_blocks"]
            ) > int(orig["window_blocks"])
            assert int(r["tail_ok"]) == 1 and int(r["tail_blocks"]) > 0
        assert sum(int(r["decoded"]) for r in cand) >= sum(
            int(r["decoded"]) for r in old
        )
    print("R5 gate passed")
    return rows[0]["binary"]


def report(write):
    binary = gate()
    rows = read("routes")
    assert rows[0]["binary"] == binary
    val = read("validation")
    ablation = read("ablation")
    matched = [r for r in val if r["case"] == "R5_dual"] + ablation
    methods = {**ARMS, **EXTRA}
    check(matched, ["R5_dual"], range(422, 426), methods, methods=methods)
    assert len(ablation) == 16 and all(r["arm"] in EXTRA for r in ablation)
    selected = verify(rows, ROUTES, range(431, 436), True)
    summary, diff = aggregate(selected, ROUTES, ARMS, "recover", FIELDS2)
    # Report original probes separately. Do not mix observation regimes in paired.csv.
    original = [
        dict(r, case=r["case"].removesuffix("_old"), arm="original")
        for r in rows
        if r["case"].endswith("_old")
    ]
    extras, _ = aggregate(
        original + [r for r in selected if r["arm"] == "control"],
        ROUTES,
        ["original", "control"],
        "control",
        FIELDS2,
    )
    export("probe_comparison", extras, write)
    export("summary", summary, write)
    export("paired", diff, write)
    window = []
    for phase, table in [("validation", val + ablation), ("routes", rows)]:
        for name in ["R5_dual_clear", "R5_dual_old", "R5_dual"]:
            for p in ["150", "200"]:
                for a in methods:
                    subset = [
                        x
                        for x in table
                        if x["case"] == name and x["period_ms"] == p and x["arm"] == a
                    ]
                    if subset:
                        window.append(
                            dict(
                                phase=phase,
                                case=name,
                                period_ms=p,
                                arm=a,
                                n=len(subset),
                                **{
                                    k: round(mean(float(x[k]) for x in subset), 6)
                                    for k in WINDOW + FIELDS
                                },
                                worst_gap_s=max(float(x["gap_s"]) for x in subset),
                            )
                        )
    export("r5", window, write)
    print("Six routes verified", len(selected), "matched runs")


if __name__ == "__main__":
    if "--gate" in sys.argv:
        gate()
    else:
        report("--write" in sys.argv)

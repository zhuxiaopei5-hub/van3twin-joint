"""Offline consistency checks and R2 precondition for the six-route run."""

import csv
import sys
from statistics import mean

from design import MODES, OUT, STAGES
from settings import OLD
from verify_net import FIELDS, aggregate, check

METRICS = FIELDS + [
    "max_gap_s",
    "end_gap_s",
    "end_blocks",
    "end_repairs",
    "gaps_over_1s",
    "decode_gap_s",
    "tail_blocks",
    "gap_s",
    "window_blocks",
]


def read(name):
    with (OUT / (name + ".csv")).open() as stream:
        return list(csv.DictReader(stream))


def export(name, rows, write):
    if write:
        with (OUT / (name + ".csv")).open("w") as f:
            w = csv.DictWriter(f, fieldnames=list(rows[0]), lineterminator="\n")
            w.writeheader()
            w.writerows(rows)
    else:
        assert read(name) == [{k: str(v) for k, v in r.items()} for r in rows], name


def validated(phase):
    scenes, seeds, arms = STAGES[phase]
    rows = read(phase)
    assert len({r["binary"] for r in rows}) == 1
    primary = [r for r in rows if r["case"] in scenes]
    prev = [r for r in rows if r["case"].endswith("_old")]
    assert len(primary) + len(prev) == len(rows)
    check(primary, scenes, seeds, arms, methods=MODES)
    check(prev, [s + "_old" for s in scenes], seeds, ["control"], methods=OLD)
    common = {}
    for r in rows:
        for k in (
            "channel",
            "motion",
            "intent",
            "mobility",
            "cue",
            "poll_budget",
            "limit_bytes",
            "pc5_tx",
            "probes",
        ):
            key = r["case"].removesuffix("_old"), r["period_ms"], r["run"], k
            assert r[k] and common.setdefault(key, r[k]) == r[k], key
        left, right, stop = map(float, [r["gap_left"], r["gap_right"], r["deadline_s"]])
        assert left < right <= stop and right > stop - 3
        assert abs(right - left - float(r["end_gap_s"])) <= 0.00000051
        assert float(r["max_gap_s"]) >= max(
            float(r[k]) for k in ["end_gap_s", "gap_s", "decode_gap_s"]
        )
        assert int(r["tail_blocks"]) <= int(r["end_blocks"]) <= int(r["decoded"]) / 600
        assert 0 <= int(r["end_repairs"]) <= int(r["repair_tx"])
    return primary


def gate():
    pilot = validated("pilot")
    rows = validated("validation")
    assert pilot[0]["binary"] == rows[0]["binary"]
    for p in ["150", "200"]:

        def avg(a, k, p=p):
            return mean(
                float(x[k]) for x in rows if x["arm"] == a and x["period_ms"] == p
            )

        for a in ["recover", "rssi", "urgent", "extended"]:
            print(
                p,
                a,
                *(
                    round(avg(a, k), 4)
                    for k in [
                        "end_gap_s",
                        "max_gap_s",
                        "goodput_mbps",
                        "repair_tx",
                        "end_blocks",
                        "switches",
                    ]
                ),
            )
        for a in ["urgent", "extended"]:
            assert avg(a, "end_gap_s") < min(
                1, avg("recover", "end_gap_s"), avg("rssi", "end_gap_s")
            )
            assert avg(a, "max_gap_s") < avg("recover", "max_gap_s")
            assert avg(a, "goodput_mbps") >= max(
                avg("recover", "goodput_mbps"), avg("rssi", "goodput_mbps")
            )
            assert avg(a, "repair_tx") < avg("rssi", "repair_tx")
            assert avg(a, "end_blocks") > avg("recover", "end_blocks")
            assert all(
                int(x["tail_blocks"]) > 0
                for x in rows
                if x["arm"] == a and x["period_ms"] == p
            )
    print("R2 validation passed")
    return rows[0]["binary"]


def simultaneous(rows, scenes):
    """Count strict joint wins. Equalities never count as improvements."""
    lookup = {(r["case"], r["period_ms"], r["run"], r["arm"]): r for r in rows}
    out = []
    for name in scenes + ["all"]:
        for p in ["150", "200"]:
            for candidate in ["urgent", "extended"]:
                for baseline in ["rssi", "dist", "control", "recover"]:
                    pairs = [
                        (x, lookup[n, q, s, baseline])
                        for (n, q, s, a), x in lookup.items()
                        if p == q and a == candidate and (name == "all" or name == n)
                    ]
                    wins = []
                    for x, y in pairs:
                        wins.append(
                            (
                                int(x["decoded"]) > int(y["decoded"]),
                                int(x["repair_tx"]) < int(y["repair_tx"]),
                                float(x["max_gap_s"]) < float(y["max_gap_s"]),
                                float(x["end_gap_s"]) < float(y["end_gap_s"]),
                            )
                        )
                    out.append(
                        {
                            "case": name,
                            "period_ms": p,
                            "candidate": candidate,
                            "baseline": baseline,
                            "n": len(pairs),
                            "higher_goodput": sum(z[0] for z in wins),
                            "fewer_repairs": sum(z[1] for z in wins),
                            "shorter_gap": sum(z[2] for z in wins),
                            "all_three": sum(all(z[:3]) for z in wins),
                            "all_three_end_only": sum(
                                z[0] and z[1] and z[3] for z in wins
                            ),
                        }
                    )
    return out


def reconcile_intervals():
    seen = set()
    heads = {}
    index = {
        (r["phase"], r["case"], r["period_ms"], r["run"], r["arm"]): r
        for r in read("intervals")
    }
    assert len(index) == len(read("intervals"))
    for phase in STAGES:
        for x in validated(phase):
            key = phase, x["case"], x["period_ms"], x["run"], x["arm"]
            seen.add(key)
            v = index[key]
            assert int(v["peak_ticks"]) == sum(
                int(v[k])
                for k in ("peak_no_measurement", "peak_one_candidate", "peak_multiple")
            )
            assert int(v["peak_zero_limit_with_candidate"]) <= int(
                v["peak_ticks"]
            ) - int(v["peak_no_measurement"])
            assert (
                abs(float(v["max_end"]) - float(v["max_start"]) - float(x["max_gap_s"]))
                < 1e-6
            )
            assert v["end_start"] == x["gap_left"] and v["end_finish"] == x["gap_right"]
            if x["arm"] in ("recover", "urgent", "escape", "service"):
                assert v["before_sha"] == heads.setdefault(key[:-1], v["before_sha"])
                assert int(v["earlier_changes"]) == 0
    assert seen == set(index)


def report(write):
    fingerprint = gate()
    if not write:
        reconcile_intervals()
    for phase in ("validation", "routes"):
        rows = validated(phase)
        assert rows[0]["binary"] == fingerprint
        scenes, _, arms = STAGES[phase]
        summary, paired = aggregate(rows, scenes, arms, "extended", METRICS)
        _, comparisons = aggregate(rows, scenes, arms, "urgent", METRICS)
        export(phase + "_wins", simultaneous(rows, scenes), write)
        export(phase + "_means", summary, write)
        export(phase + "_paired", paired + comparisons, write)
        print(phase, len(rows), "matched simulations verified")


if __name__ == "__main__":
    if "--gate" in sys.argv:
        gate()
    else:
        report("--write" in sys.argv)

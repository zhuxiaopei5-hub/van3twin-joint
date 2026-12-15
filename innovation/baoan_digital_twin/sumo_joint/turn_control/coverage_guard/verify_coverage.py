"""Offline consistency checks and R3/R4 preconditions for the six-route run."""

import csv
import sys
from statistics import mean

from horizon.accounting import no_end
from plan import MODES, OUT, STAGES
from settings import OLD
from verify_net import FIELDS, aggregate, check

METRICS = FIELDS + [
    "max_gap_s",
    "end_gap_s",
    "non_payload",
    "extra_fec",
    "total_fec_repairs",
    "critical_gap_s",
    "critical_blocks",
    "before_blocks",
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
    return validate_runs(read(phase), scenes, seeds, arms, MODES)


def validate_runs(rows, scenes, seeds, arms, methods):
    assert len({r["binary"] for r in rows}) == 1
    primary = [r for r in rows if r["case"] in scenes]
    prev = [r for r in rows if r["case"].endswith("_old")]
    assert len(primary) + len(prev) == len(rows)
    check(primary, scenes, seeds, arms, methods=methods)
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
        a, b, c = [int(r["tier" + str(v)]) for v in [8, 32, 64]]
        assert min(a, b, c) >= 0 and 600 * (a + b + c) == int(r["issued"])
        assert int(r["extra_fec"]) == 24 * b + 56 * c
        if not int(r["mode"]) & (1 << 25):
            assert b + c == 0
        total = int(r["repair_tx"]) + 8 * a + 32 * b + 64 * c
        assert total == int(r["total_fec_repairs"])
        cut = int(r["cut_extra"]) if no_end(r) and "cut_extra" in r else 0
        assert int(r["non_payload"]) + cut == total + 2 * (a + b + c)
        assert 0 < float(r["critical_gap_s"]) <= float(r["max_gap_s"])
        assert (
            0
            <= int(r["before_blocks"]) + int(r["critical_blocks"])
            <= int(r["decoded"]) // 600
        )
    return primary


def audit_rows(phase, primary):
    idx = {(r["case"], r["period_ms"], r["run"], r["arm"]): r for r in primary}
    for x in read(phase + "_audit"):
        k = x["case"], x["period_ms"], x["run"], x["arm"]
        r = idx.pop(k)
        assert 0 <= int(x["max_batch"]) <= 320
        assert (
            0
            <= int(x["urgent_frames"])
            <= min(int(x["repair"]), 320 * int(x["urgent_batches"]))
        )
        if not int(r["mode"]) & (1 << 25):
            assert int(x["urgent_batches"]) == 0
        assert x["phase"] == phase and 600 * int(x["issued"]) == int(r["issued"])
        assert int(x["repair"]) == int(r["repair_tx"])
        assert int(x["extra"]) + int(x["repair"]) == int(r["non_payload"])
        assert round(float(x["gap_to"]) - float(x["gap_from"]), 6) == float(
            r["critical_gap_s"]
        )
        assert (
            0
            <= int(x["earlier_100ms"]) + int(x["later_100ms"])
            <= int(x["matched_pre"])
            <= int(x["pre_granted"])
        )
    assert not idx


def wins(primary, scenes, arms):
    out = []
    for scene in [*scenes, "all"]:
        for p in ("150", "200"):
            idx = {
                (r["case"], r["run"], r["arm"]): r
                for r in primary
                if (scene == "all" or r["case"] == scene) and r["period_ms"] == p
            }
            for a in arms:
                if a == "joint":
                    continue
                pairs = [
                    (x, idx[c, s, a]) for (c, s, b), x in idx.items() if b == "joint"
                ]
                counts = {
                    "throughput": 0,
                    "gap": 0,
                    "repairs": 0,
                    "overhead": 0,
                    "three": 0,
                    "three_billed": 0,
                }
                for x, y in pairs:
                    t = float(x["goodput_mbps"]) > float(y["goodput_mbps"])
                    g = float(x["max_gap_s"]) < float(y["max_gap_s"])
                    r = int(x["repair_tx"]) < int(y["repair_tx"])
                    b = int(x["non_payload"]) < int(y["non_payload"])
                    for k, v in zip(counts, [t, g, r, b, t and g and r, t and g and b]):
                        counts[k] += int(v)
                out.append(
                    dict(scene=scene, period_ms=p, baseline=a, n=len(pairs), **counts)
                )
    return out


def sensitivity(primary):
    """Remove all routes from one run at once. This is a stability check, not a CI."""
    output = []
    runs = sorted({r["run"] for r in primary})
    assert len(runs) == 5
    for p in ("150", "200"):
        for base in ("extended", "rssi", "control", "dist"):
            for metric in (
                "goodput_mbps",
                "max_gap_s",
                "repair_tx",
                "non_payload",
                "ontime_pct",
            ):

                def avg(arm, run, p=p, metric=metric):
                    return mean(
                        float(x[metric])
                        for x in primary
                        if x["arm"] == arm and x["period_ms"] == p and x["run"] == run
                    )

                changes = [avg("joint", run) - avg(base, run) for run in runs]
                reduced = [
                    mean(changes[:i] + changes[i + 1 :]) for i in range(len(changes))
                ]
                output.append(
                    {
                        "period_ms": p,
                        "baseline": base,
                        "metric": metric,
                        "delta": round(mean(changes), 6),
                        "run_min": round(min(changes), 6),
                        "run_max": round(max(changes), 6),
                        "leave_one_out_min": round(min(reduced), 6),
                        "leave_one_out_max": round(max(reduced), 6),
                    }
                )
    return output


def gate():
    pilot = validated("pilot")
    rows = validated("validation")
    audit_rows("pilot", pilot)
    audit_rows("validation", rows)
    assert pilot[0]["binary"] == rows[0]["binary"]

    def diff(group, metric):
        def avg(a):
            return mean(float(x[metric]) for x in group if x["arm"] == a)

        return avg("joint") - avg("extended")

    failures = []
    for p in ["150", "200"]:
        group = [r for r in rows if r["period_ms"] == p]
        changes = [
            diff(group, k) for k in ("goodput_mbps", "non_payload", "critical_gap_s")
        ]
        print(p, "joint - extended (Mbps, overhead frames, gap s)", *changes)
        if changes[0] < 0 or changes[1] >= 0 or changes[2] >= 0:
            failures.append(p)
    for scene in STAGES["validation"][0]:
        delta = diff([r for r in rows if r["case"] == scene], "critical_gap_s")
        print(scene, "mean gap delta (s)", delta)
        if delta >= 0:
            failures.append(scene)
    if failures:
        raise ValueError(f"Validation failed: {failures}")
    return rows[0]["binary"]


if __name__ == "__main__":
    if "--gate" in sys.argv:
        gate()
    else:
        previous = validated("rejected")
        old_means, _ = aggregate(
            previous, STAGES["rejected"][0], STAGES["rejected"][2], "joint", METRICS
        )
        export("rejected_means", old_means, False)
        archived = {
            (x["case"], x["period_ms"], x["run"], x["arm"]): x
            for x in read("rejected_audit")
        }
        for r in previous:
            x = archived.pop((r["case"], r["period_ms"], r["run"], r["arm"]))
            assert int(x["extra"]) + int(x["repair"]) == int(r["non_payload"])
            assert round(float(x["gap_to"]) - float(x["gap_from"]), 6) == float(
                r["critical_gap_s"]
            )
        assert not archived
        for phase in ["pilot", "validation"] + (
            [] if "--focus" in sys.argv else ["routes"]
        ):
            primary = validated(phase)
            if phase == "routes":
                assert primary[0]["binary"] == gate()
            names, _, arms = STAGES[phase]
            export(phase + "_wins", wins(primary, names, arms), "--write" in sys.argv)
            audit_rows(phase, primary)
            if phase != "pilot":
                export(
                    phase + "_sensitivity", sensitivity(primary), "--write" in sys.argv
                )
            summary, deltas = aggregate(primary, names, arms, "joint", METRICS)
            export(phase + "_means", summary, "--write" in sys.argv)
            export(phase + "_paired", deltas, "--write" in sys.argv)
            print(phase, len(primary), "paired trial rows verified.")

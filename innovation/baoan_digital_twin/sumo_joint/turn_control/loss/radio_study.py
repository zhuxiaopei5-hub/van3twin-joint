"""Independent R4 low-load ablation using archived problem runs only."""

import sys
from concurrent.futures import ThreadPoolExecutor
from functools import partial
from statistics import mean

from loss_config import ARMS
from verify_conf import matched as previous
from verify_due import INVARIANTS, key
from verify_loss import export, read

METHODS = {k: ARMS[k] for k in ("control", "rate", "conf", "loss")}
method, mode = ARMS["loss"]
assert not mode & 24
for i, label in enumerate(("veto", "strong", "paced"), 1):
    METHODS[label] = method, mode | (i << 3)
assert not mode & 262144
METHODS["stall"] = method, mode | 262144
SEEDS = range(571, 576)


def run(name="radio", seeds=SEEDS, labels=METHODS):
    from audit_due import count
    from diagnostic import detail
    from experiment_coverage import trial
    from run_study import inputs
    from turn_build import ROOT

    jobs = [(item, 200, seed) for item in inputs(["R4"]) for seed in seeds]
    rows = []
    with ThreadPoolExecutor(10) as pool:
        for batch in (
            [
                (({**c, "label": "R4_old"}, d, t), p, s, "control")
                for (c, d, t), p, s in jobs
            ],
            [(*j, "control") for j in jobs],
            [(*j, a) for j in jobs for a in labels if a != "control"],
        ):
            rows.extend(
                pool.map(
                    partial(
                        trial, binary=ROOT / "loss_radio/controller", methods=METHODS
                    ),
                    batch,
                )
            )
    export(name, rows, True)
    data = []
    for r in read(name):
        if r["case"] == "R4":
            count(r, name)
            data.append(detail(r))
    export(name + "_detail", data, True)


def check(write=False):
    if not __debug__:
        raise RuntimeError("Assertions required")
    prior = {(key(x), x["arm"]): x for x in previous("routes")}
    rows = read("radio")
    assert len({x["binary"] for x in rows}) == 1 and len(rows) == len(SEEDS) * (
        1 + len(METHODS)
    )
    details = {(key(x), x["arm"]): x for x in read("radio_detail")}
    assert len(details) == len(SEEDS) * len(METHODS)
    for s in SEEDS:
        k = ("R4", "200", str(s))
        (old,) = [x for x in rows if key(x) == ("R4_old", "200", str(s))]
        assert (
            old["poll_budget"] == prior[k, "rate"]["poll_budget"]
            and old["arm"] == "control"
        )
        by_arm = {r["arm"]: r for r in rows if key(r) == k}
        assert by_arm.keys() == METHODS.keys()
        for a, r in by_arm.items():
            assert (r["method"], int(r["mode"])) == METHODS[a]
            d = details.pop((k, a))
            assert r["binary"] == d["binary"]
            assert 0 <= int(d["later_repairs"]) <= int(r["repair_tx"])
            for field in [
                "observations",
                "channel",
                "schedule",
                "generated",
                "eligible",
                "limit_bytes",
                "motion",
                "intent",
                "cue",
                "mobility",
                "poll_budget",
                "probes",
                "pc5_tx",
                "deadline_s",
            ]:
                assert prior[k, "rate"][field] == r[field], (k, a, field)
            assert (
                int(r["sent_bytes"]) <= int(r["limit_bytes"])
                and int(r["max_behind_ms"]) <= 3000
            )
            assert int(r["skipped"]) == 0 and float(r["wait_ms"]) == 0
            if a in ("rate", "conf", "loss"):
                ref = prior[k, "rate" if a == "loss" else a]
                for field in INVARIANTS + (
                    [] if a == "loss" else ["admission", "ontime", "p95_ms"]
                ):
                    assert ref[field] == r[field], (a, field)
    assert not details
    out = []
    for a in METHODS:
        group = [x for x in rows if x["case"] == "R4" and x["arm"] == a]
        report = {
            k: round(mean(float(x[k]) for x in group), 6)
            for k in [
                "ontime_pct",
                "p95_ms",
                "goodput_mbps",
                "repair_tx",
                "extra_fec",
                "total_fec_repairs",
                "switches",
                "max_gap_s",
                "sent_bytes",
            ]
        }
        later = mean(
            int(x["later_repairs"]) for x in read("radio_detail") if x["arm"] == a
        )
        out.append(
            dict(
                arm=a,
                n=len(group),
                **report,
                first_repairs=round(report["repair_tx"] - later, 3),
                later_repairs=later,
            )
        )
    export("radio_means", out, write)


def check_stall():
    rows = read("stall_test")
    assert len(rows) == 20 and {r["binary"] for r in rows} == {
        read("radio")[0]["binary"]
    }
    detail = read("stall_test_detail")
    assert len(detail) == 15
    for seed in range(601, 606):
        group = [x for x in rows if x["run"] == str(seed) and x["period_ms"] == "200"]
        assert len(group) == 4
        (old,) = [x for x in group if x["case"] == "R4_old"]
        assert old["arm"] == "control"
        current = {r["arm"]: r for r in group if r["case"] == "R4"}
        assert set(current) == {"control", "loss", "stall"}
        for a, r in current.items():
            assert (r["method"], int(r["mode"])) == METHODS[a]
            assert (
                int(r["sent_bytes"]) <= int(r["limit_bytes"])
                and int(r["max_behind_ms"]) <= 3000
            )
            assert int(r["skipped"]) == 0 and float(r["wait_ms"]) == 0
            assert r["poll_budget"] == old["poll_budget"]
            (d,) = [x for x in detail if key(x) == key(r) and x["arm"] == a]
            assert d["binary"] == r["binary"] and 0 <= int(d["later_repairs"]) <= int(
                r["repair_tx"]
            )
            for field in [
                "observations",
                "channel",
                "schedule",
                "generated",
                "eligible",
                "limit_bytes",
                "motion",
                "intent",
                "cue",
                "mobility",
                "poll_budget",
                "probes",
                "pc5_tx",
                "deadline_s",
            ]:
                assert r[field] == current["control"][field]


if __name__ == "__main__":
    if "--run" in sys.argv:
        run()
        run("stall_test", range(601, 606), ("control", "loss", "stall"))
    check("--run" in sys.argv)
    check_stall()

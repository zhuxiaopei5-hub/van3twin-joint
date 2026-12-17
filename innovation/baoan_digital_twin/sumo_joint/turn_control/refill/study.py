"""Same observations, same net-benefit selector, different grant timing."""

import os
import sys
from concurrent.futures import ThreadPoolExecutor
from statistics import mean

from channels import INPUT, ready, sha
from check_refill import METHOD, OUT
from continuous.stream_audit import load
from effects import directory
from experiment import stream
from joint import cases
from run_net import LOCAL, focus, run
from summary import save
from turn_build import ROOT
from verify_net import read

EXE = ROOT / "refill/controller"
POLICIES = METHOD


def inputs(names):
    info = {r["case"]: r for r in read("geometry")}
    plan = []
    for case in cases(ready()):
        key = case["label"]
        if key not in names:
            continue
        d = LOCAL / key
        assert (
            sha(d / "mobility.csv")
            == sha(INPUT / key / "mobility.csv")
            == info[key]["ego"]
        )
        assert sha(d / "ekf.csv") == sha(INPUT / key / "ekf.csv")
        assert sha(d / "channels.csv") == info[key]["channel"]
        assert sha(d / "obstacle.txt") == info[key]["cue"]
        plan.append((case, d, stream(case)))
    if "pass45" in names:
        plan.append(focus("pass45"))
    assert len(plan) == len(names)
    return plan


def simulate(item):
    r = run(item, binary=EXE, arms=POLICIES, refill=True)
    d = directory({k: str(v) for k, v in r.items()})
    packets = load(d, "packets.csv")
    reports = {}
    timed = []
    last = 0
    for x in packets:
        t = float(x["time_s"])
        seq = x["seq"]
        if x["event"] == "PC5_RX" and x["kind"] == "3":
            reports[seq] = x
            last = max(last, int(seq))
        if x["event"] == "WIRE_TX" and int(x["target"]):
            report = reports[seq]
            if t > float(report["time_s"]) + 1e-6:
                assert (
                    x["kind"] == "5"
                    and 0
                    < int(x["bitmap"])
                    <= 600 * ((int(report["bitmap"]) >> 24) & 7)
                    and int(seq) == last
                )
                assert 0 < t - float(report["send_time_s"]) < 0.100001 and int(
                    report["bitmap"]
                ) & (1 << 24)
                timed.append(t)
    r["refills"] = len(timed)
    print(
        "done",
        r["case"],
        r["period_ms"],
        r["arm"],
        r["run"],
        r["goodput_mbps"],
        r["switches"],
        r["repair_tx"],
        len(timed),
        flush=True,
    )
    return r


def batch(name, names, seeds, arms):
    tasks = [(c, p, s) for c in inputs(names) for p in [150, 200] for s in seeds]
    data = []
    with ThreadPoolExecutor(int(os.environ.get("JOBS", "12"))) as pool:
        for group in (["control"], arms):
            data.extend(pool.map(simulate, [(*t, a) for t in tasks for a in group]))
    save(OUT / (name + ".csv"), data)
    for p in (150, 200):
        for a in ["control", *arms]:
            z = [r for r in data if r["arm"] == a and r["period_ms"] == p]
            print(
                p,
                a,
                *[
                    round(mean(r[k] for r in z), 3)
                    for k in (
                        "goodput_mbps",
                        "switches",
                        "repair_tx",
                        "ontime_pct",
                        "refills",
                    )
                ],
            )
    return data


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Assertions required")
    if sys.argv[1] == "pilot":
        batch(
            "pilot",
            ["pass45", "R2", "R4"],
            [361],
            ["net", "joint", "batch", "paced", "wide", "safe"],
        )
    elif sys.argv[1] == "validate":
        from check_refill import CONFIRM, VALID, gate

        batch("validation", ["pass45", "R2", "R4"], CONFIRM, VALID[1:])
        gate()
        from check_refill import read as source
        from check_refill import verify_actions
        from reconcile import inspect

        validation = source("validation")
        verify_actions(validation, inspect(validation))
    elif sys.argv[1] == "ablate":
        from check_refill import CONFIRM, DEV, STEPS, check, gate
        from check_refill import read as source

        assert gate() == sha(EXE)
        cases_to_run = inputs(["pass45", "R2", "R4"])
        jobs = [
            (c, p, s, a)
            for c in cases_to_run
            for p in [150, 200]
            for s in CONFIRM
            for a in STEPS[1:-1]
        ]
        with ThreadPoolExecutor(int(os.environ.get("JOBS", "12"))) as pool:
            save(OUT / "ablation.csv", list(pool.map(simulate, jobs)))
        check(
            source("validation") + source("ablation"),
            DEV,
            CONFIRM,
            ["control", "joint", "rssi", *STEPS],
        )
    elif sys.argv[1] == "sensitivity":
        from check_refill import TEST, gate
        from verify_net import ROADS

        assert gate("paced") == sha(EXE)
        jobs = [
            (c, p, s, "paced") for c in inputs(ROADS) for p in [150, 200] for s in TEST
        ]
        with ThreadPoolExecutor(int(os.environ.get("JOBS", "10"))) as pool:
            save(OUT / "sensitivity.csv", list(pool.map(simulate, jobs)))
        from reconcile import sensitivity

        sensitivity()
    elif sys.argv[1] == "routes":
        from check_refill import ARMS as GROUP
        from check_refill import TEST, gate
        from verify_net import ROADS

        assert gate() == sha(EXE)
        from check_refill import read as source
        from check_refill import verify_actions
        from reconcile import inspect

        validation = source("validation")
        verified = inspect(validation)
        verify_actions(validation, verified)
        batch("routes", ROADS, TEST, GROUP[1:])
        save(OUT / "audit.csv", verified + inspect(source("routes")))
    else:
        raise ValueError(sys.argv[1])

"""Exact paired observation replay. Keep decodes, debt and data feedback endogenous."""

import hashlib
import os
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from channels import INPUT, ready, sha, signature
from continuous.stream_audit import load
from experiment import job, stream
from joint import cases
from layout import WORK
from summary import save
from trial import BASE, audit
from turn_build import ROOT

HERE = Path(__file__).resolve().parent
OUT = HERE / "results"
LOCAL = ROOT.parent / "net_gain"
ARMS = {
    "control": (BASE, 0),
    "rssi": ("RSSI", 0),
    "dist": ("DIST", 0),
    "joint": (BASE, 15),
    "net": (BASE, 100),
    "select": (BASE, 36),
    "no_geom": (BASE, 96),
}
BINARY = ROOT / "net_gain/controller"


def run(
    args, *, binary=BINARY, arms=ARMS, refill=False, ordering=None, poll_reference=None
):
    (case, inp, path), p, s, a = args
    m, mode = arms[a]
    folder = ROOT / sha(binary)[:16] / str(p) / str(s) / case["label"]
    control = folder / "control" / BASE
    d = folder / a / m
    cue = inp / "obstacle.txt"
    opts = {
        "input": inp,
        "arm": a,
        "wide": 0,
        "wait": 0,
        "mode": mode,
        "live": int(poll_reference is not None and a == "control"),
        "recovery": binary == ROOT / "recovery/controller",
        "urgent": binary == ROOT / "urgent/controller",
        "coverage": binary == ROOT / "coverage_guard/controller",
        "due": binary == ROOT / "due/controller",
        "age_slack": binary == ROOT / "age_slack/controller",
        "rate_queue": binary == ROOT / "rate_queue/controller",
        "confidence": binary == ROOT / "confidence/controller",
        "loss": binary == ROOT / "loss/controller",
        "loss_radio": binary == ROOT / "loss_radio/controller",
        "rolling": binary == ROOT / "rolling/controller",
        "capacity": binary == ROOT / "capacity/controller",
        "horizon": {
            ROOT / "horizon/controller": 1,
            ROOT / "horizon2/controller": 2,
            ROOT / "yield_control/controller": 3,
            ROOT / "yield_v2/controller": 4,
            ROOT / "yield_v3/controller": 5,
            ROOT / "decision/controller": 6,
        }.get(binary, 0),
        "cue": cue,
        "tape": poll_reference if a == "control" else control / "common.txt",
        "net_gain": True,
        "refill": refill,
        "timely": ordering is not None,
        "queue_limits": binary == ROOT / "queue_limits/controller",
    }
    if opts["horizon"] == 6:
        from opportunity.design_mpc import FLAGS

        opts["plan"] = FLAGS.get(a, 0)
    r = job((case, s, m, path, True), period_ms=p, service=opts)
    if opts["horizon"] == 6:
        r["plan"] = opts["plan"]
    r.update(
        arm=a,
        mode=mode,
        channel=signature(inp)["channels.csv"],
        observations=sha(d / "common.txt"),
        cue=sha(cue),
        motion=sha(inp / "ekf.csv"),
        intent=sha(path),
        actions=sha(d / "action.csv"),
        wait_ms=0,
    )
    if opts["horizon"]:
        r.update(cut_source=0, cut_extra=0, revision=opts['horizon'])
    r, _ = audit(r, d, [], ordering=ordering)
    dec = load(d, "decisions.csv")
    signals = load(d, "action.csv")
    tape = (d / "common.txt").read_text().splitlines()
    flags = cue.read_text().splitlines()
    assert r["observations"] == sha(control / "common.txt")
    assert (
        len(dec)
        == len(signals)
        == len(flags)
        == len(tape)
        == len(range(316, round(case["seconds"] * 100), 10))
    )
    for o, t, f, c in zip(tape, dec, signals, flags):
        obs = o.split()
        now = float(obs[0])
        assert obs[1] == t["poll_bits"] and abs(now - float(t["t"])) < 1e-7
        assert all(float(stamp) <= now for stamp in obs[2::2])
        time, mask, *steps = c.split()
        assert (
            0 <= now - float(time) <= 0.101
            and mask == f["now"]
            and steps[-1] == f["future"]
        )
        assert f["site"] == t["site"]
        i = int(t["site"])
        if i:
            assert abs(float(obs[2 * i - 1]) - float(t["rssi"])) < 0.001
            assert now - float(obs[2 * i - 2]) < 0.35 and float(obs[2 * i - 1]) > -85
    packets = load(d, "packets.csv")
    tx = [
        (x["event"], x["time_s"], x["src"], x["packet_bytes"])
        for x in packets
        if x["event"] in ("PROBE_TX", "PC5_TX")
    ]
    assert all(int(z) == (32 if e == "PC5_TX" else 48) for e, _, _, z in tx)
    assert len(tx) == r["probes"] + r["pc5_tx"]
    r["schedule"] = hashlib.sha256(repr(tx).encode()).hexdigest()
    r["caps"] = sum(
        float(x["time_to_block"]) < 1 and int(x["limit"]) < int(x["prior"])
        for x in signals
    )
    r["ap4_repairs"] = sum(
        int(x["bitmap"])
        for x in packets
        if x["event"] == "WIRE_TX"
        and x["target"] == "4"
        and x["kind"] == "8"
        and 30 <= float(x["time_s"]) < 35
    )
    return r


def focus(label):
    return (
        {"label": "R2_" + label, "route": 2, "seconds": 50.5, "offset": 0},
        WORK / label,
        WORK / "radar/intent.csv",
    )


def batch(name, inputs, seeds, arms):
    data = []
    todo = [(q, p, s) for q in inputs for p in [150, 200] for s in seeds]
    # Launch uncached simulations before re-auditing finished ones. Sort
    # the output independently of cache state for reproducible CSV files.
    root = ROOT / sha(BINARY)[:16]

    def finished(item):
        (case, _, _), p, seed, arm = item
        path = root / str(p) / str(seed) / case["label"] / arm / ARMS[arm][0]
        return (path / "manifest.json").is_file()

    with ThreadPoolExecutor(int(os.environ.get("JOBS", "8"))) as pool:
        for group in [["control"], arms]:
            items = [(*task, a) for task in todo for a in group]
            order = sorted(range(len(items)), key=lambda i: finished(items[i]))
            results = pool.map(run, [items[i] for i in order])
            data.extend(row for _, row in sorted(zip(order, results, strict=True)))
    for k in (
        "schedule",
        "observations",
        "motion",
        "channel",
        "intent",
        "cue",
        "limit_bytes",
        "binary",
    ):
        matched = {}
        for r in data:
            key = (r["case"], r["period_ms"], r["run"])
            assert matched.setdefault(key, r[k]) == r[k], (key, k)
    save(OUT / (name + ".csv"), data)
    from statistics import mean

    for p in [150, 200]:
        for a in ["control", *arms]:
            rows = [r for r in data if r["period_ms"] == p and r["arm"] == a]
            print(
                p,
                a,
                *(
                    round(mean(r[k] for r in rows), 3)
                    for k in (
                        "goodput_mbps",
                        "repair_tx",
                        "switches",
                        "ontime_pct",
                        "ap4_repairs",
                    )
                ),
                flush=True,
            )
    return data


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Checks require assertions")
    if sys.argv[1] == "pilot":
        batch(
            "pilot",
            [focus("pass45")],
            range(321, 324),
            ["joint", "rssi", "net", "select"],
        )
    elif sys.argv[1] == "validate":
        from verify_net import FOCUS, SEEDS, require_gate

        batch("validation", [focus("pass45")], SEEDS, FOCUS[1:])
        require_gate()
    elif sys.argv[1] == "routes":
        from verify_net import ROUTE, TEST, read, require_gate

        assert require_gate() == sha(BINARY)
        info = {r["case"]: r for r in read("geometry")}
        plan = []
        for case in cases(ready()):
            if "bend" in case:
                continue
            key = case["label"]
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
        assert len(plan) == 6
        import fcntl

        with (LOCAL / "study.lock").open("a") as lock:
            fcntl.flock(lock, fcntl.LOCK_EX)
            batch("routes", plan, TEST, ROUTE[1:])
    else:
        raise ValueError(sys.argv[1])

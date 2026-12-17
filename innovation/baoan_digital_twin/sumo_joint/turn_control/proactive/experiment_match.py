"""Pair policies by network run, traffic and observation tape."""

import os
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from channels import sha, signature
from continuous.stream_audit import load
from experiment import job
from layout import WORK
from scenes import prepare
from summary import save
from trial import BASE, audit
from turn_build import ROOT

HERE = Path(__file__).resolve().parent
OUT = HERE / "results"
CASE = {"label": "R2_follow", "route": 2, "seconds": 50.5, "offset": 0}
BINARY = ROOT / "proactive/controller"


def directory(p, s, a, m, label):
    return ROOT / sha(BINARY)[:16] / str(p) / str(s) / label / a / m


def run(args):
    p, s, a, m, mode, live, cue = args
    inp = cue.parent
    label = "R2_" + inp.name
    case = {**CASE, "label": label}
    control = directory(p, s, "control", BASE, label)
    tape = None if a == "control" else control / "common.txt"
    opts = {
        "input": inp,
        "arm": a,
        "wide": 0,
        "wait": 0,
        "mode": mode,
        "live": live,
        "cue": cue,
        "tape": tape,
    }
    r = job((case, s, m, WORK / "radar/intent.csv", True), period_ms=p, service=opts)
    d = directory(p, s, a, m, label)
    r.update(
        arm=a,
        mode=mode,
        live=live,
        channel=signature(inp)["channels.csv"],
        observations=sha(d / "common.txt"),
        cue=sha(cue),
        motion=sha(inp / "ekf.csv"),
        intent=sha(WORK / "radar/intent.csv"),
        actions=sha(d / "action.csv"),
        wait_ms=0,
    )
    r, _ = audit(r, d, [])
    if not live:
        assert r["observations"] == sha(control / "common.txt")
    dec = load(d, "decisions.csv")
    signals = load(d, "action.csv")
    mask = [x.split() for x in (d / "common.txt").read_text().splitlines()]
    ref = [x.split() for x in (control / "common.txt").read_text().splitlines()]
    flags = cue.read_text().splitlines()
    assert len(mask) == len(ref) == len(dec) == len(signals) == len(flags) == 474
    for i, (o, b, t, f, c) in enumerate(zip(mask, ref, dec, signals, flags)):
        assert (
            o[:2] == b[:2]
            and int(o[1]) == int(t["poll_bits"])
            and abs(float(o[0]) - float(t["t"])) < 1e-7
        )
        assert all(float(stamp) <= float(o[0]) for stamp in o[2::2])
        observed, now, *steps = c.split()
        future = steps[-1]
        assert (
            0 <= float(o[0]) - float(observed) <= 0.101
            and now == f["now"]
            and future == f["future"]
        )
        assert f["site"] == t["site"]
        n = int(t["site"])
        if n:
            assert abs(float(o[2 * n - 1]) - float(t["rssi"])) < 0.001
    packets = load(d, "packets.csv")
    probes = [(x["time_s"], x["src"]) for x in packets if x["event"] == "PROBE_TX"]
    assert probes == [
        (x["time_s"], x["src"]) for x in load(control, "packets.csv") if x["event"] == "PROBE_TX"
    ]
    assert all(x["packet_bytes"] == "32" for x in packets if x["event"] == "PC5_TX")
    r["site_override"] = sum(x["original"] != x["site"] for x in signals) if m == BASE else 0
    r["limit_override"] = sum(x["prior"] != x["limit"] for x in signals)
    grants = [
        x for x in packets if x["event"] == "WIRE_TX" and x["kind"] == "5" and int(x["target"])
    ]
    r["onset_ticks"] = sum(float(x["time_to_block"]) < 1 for x in signals)
    r["onset_caps"] = sum(
        float(x["time_to_block"]) < 1 and int(x["limit"]) < int(x["prior"]) for x in signals
    )
    r["onset_grants"] = sum(
        float(signals[int(x["seq"]) // 8192]["time_to_block"]) < 1 for x in grants
    )
    r["first4"] = next(
        (x["time_s"] for x in grants if x["target"] == "4" and float(x["time_s"]) > 33.4), 0
    )
    for key, l, h in [("mid", 20, 26), ("weak", 26, 32), ("release", 33.46, 36.46)]:
        z = [x for x in packets if l <= float(x["time_s"]) < h]
        r[key + "_decoded"] = sum(x["event"] == "DECODE_DONE" for x in z)
        r[key + "_repairs"] = sum(
            int(x["bitmap"]) for x in z if x["event"] == "WIRE_TX" and x["kind"] == "8"
        )
    print(
        p,
        s,
        a,
        m,
        *[
            r[k]
            for k in [
                "goodput_mbps",
                "ontime_pct",
                "repair_tx",
                "switches",
                "first4",
                "mid_decoded",
                "site_override",
                "limit_override",
            ]
        ],
        flush=True,
    )
    return r


ARMS = [
    ("rssi", "RSSI", 0, 0),
    ("dist", "DIST", 0, 0),
    ("radio", BASE, 11, 0),
    ("joint", BASE, 15, 0),
    ("actual", BASE, 15, 1),
]


def batch(name, label, seeds, arms):
    cue = prepare(label)
    with ThreadPoolExecutor(int(os.environ.get("JOBS", "8"))) as pool:
        refs = list(
            pool.map(run, [(p, s, "control", BASE, 0, 0, cue) for s in seeds for p in (150, 200)])
        )
        main = list(
            pool.map(
                run,
                [(p, s, a, m, v, l, cue) for s in seeds for p in (150, 200) for a, m, v, l in arms],
            )
        )
    save(OUT / (name + ".csv"), refs + main)
    return refs + main


def study(label):
    pilot = batch(label + "_pilot", label, [302], ARMS)
    assert all(r["tail_ok"] for r in pilot)
    if "full" in sys.argv:
        batch(label, label, range(311, 316), ARMS)


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Assertions required")
    for scene in sys.argv[1:]:
        if scene != "full":
            study(scene)

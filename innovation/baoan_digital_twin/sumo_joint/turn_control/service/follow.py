"""Check the new following trajectory, prepare causal cues and run the R2 paired replay."""

import csv
import os
from concurrent.futures import ThreadPoolExecutor

import numpy as np
from channels import POS, sha, signature
from continuous.stream_audit import load
from experiment import intent, job
from layout import OUT, WORK
from shadow import intersects
from summary import save
from traffic import HERE
from trial import BASE, audit
from turn_build import ROOT


def prepare():
    with (HERE / "traffic.csv").open() as f:
        poses = list(csv.DictReader(f))
    state = np.loadtxt(WORK / "radar/R2.csv", delimiter=",")
    raw = np.loadtxt(WORK / "radar/R2_z.csv", delimiter=",")[1:]
    assert state.shape == (2524, 18) and np.isfinite(state).all() and np.all(state[:, 17] == 4)
    times = raw[:, 0].reshape(-1, 4)
    assert np.allclose(times[:, -1], state[:, 0]) and np.allclose(times.mean(axis=1), state[:, 1])
    assert np.allclose(state[:, 11:14].sum(axis=1), 1)
    xy = np.stack(
        [
            np.interp(state[:, 1], [float(p["t"]) for p in poses], [float(p[k]) for p in poses])
            for k in ["ego_x", "ego_y"]
        ],
        axis=1,
    )
    rmse = np.sqrt(np.mean(np.sum((xy - state[:, 4:6]) ** 2, axis=1)))
    assert rmse < 6
    tick = np.arange(316, 5050, 10) / 100.0
    index = np.searchsorted(state[:, 0], tick, side="right") - 1
    data = np.c_[tick, state[index, :2], state[index, 4:8]]
    assert np.all(data[:, 1] <= tick) and np.all(tick - data[:, 1] < 0.021)
    path = WORK / "radar/intent.csv"
    np.savetxt(path, [intent(state, t, 0) for t in tick], fmt="%.12g", delimiter=",")
    signals = []
    for t in tick:
        r = poses[int(t * 10)]
        observed = float(r["t"])
        assert 0 <= t - observed < 0.101
        now = sum(1 << (i - 2) for i in range(2, 7) if intersects(r, POS[i], 0))
        future = sum(1 << (i - 2) for i in range(2, 7) if intersects(r, POS[i], 1))
        signals.append(
            {
                "decision": t,
                "observed": observed,
                "current": now,
                "predicted": future,
                "crossing": now ^ future,
            }
        )
    save(OUT / "cues.csv", signals)
    for scene in ["clear", "truck"]:
        d = WORK / scene
        d.mkdir(parents=True, exist_ok=True)
        np.savetxt(d / "ekf.csv", data, fmt="%.12g", delimiter=",")
        with (d / "forecast.txt").open("w") as f:
            for r in signals:
                print(r["observed"], r["crossing"], file=f)
    print(
        "R2 following EKF RMSE",
        rmse,
        "m, crossing flags",
        sum(bool(x["crossing"]) for x in signals),
        flush=True,
    )
    return path, signals


def main():
    path, signals = prepare()
    assert signature(WORK / "truck")["mobility.csv"] == signature(WORK / "clear")["mobility.csv"]
    for name in ("clear", "truck"):
        (WORK / name / "READY").write_text("complete\n")
    case = {"label": "R2_follow", "route": 2, "seconds": 50.5, "offset": 0}

    def simulate(item):
        s, p, m, arm = item
        inp = WORK / ("clear" if arm == "clear" else "truck")
        option = {
            "arm": arm,
            "input": inp,
            "wide": 0,
            "wait": 0,
            "moving": True,
            "forecast": arm == "forecast",
        }
        r = job((case, s, m, path, True), period_ms=p, service=option)
        d = ROOT / r["binary"][:16] / str(p) / str(s) / case["label"] / arm / m
        r.update(
            arm=arm,
            wait_ms=0,
            wide=0,
            channel=signature(inp)["channels.csv"],
            admissions=sha(d / "admission.csv"),
        )
        r, _ = audit(r, d, [])
        ticks = load(d, "decisions.csv")
        assert len(ticks) == len(signals)
        crossing = {x["seq"] for x, c in zip(ticks, signals) if c["crossing"]}
        changed = [x for x in load(d, "exit.csv") if x["seq"] in crossing]
        r["crossing_decisions"] = len(crossing)
        r["crossing_grants"] = sum(int(x["fit"]) > 0 for x in changed)
        r["crossing_max"] = max((int(x["fit"]) for x in changed), default=0)
        r["crossing_polled"] = sum(
            bool(int(x["poll_bits"]) & 4) for x in ticks if x["seq"] in crossing
        )
        r["crossing_blocks"] = sum(int(x["limit"]) for x in changed)
        packets = load(d, "packets.csv")
        t0 = min(c["decision"] for c in signals if c["crossing"])
        grants = [
            x
            for x in packets
            if x["event"] == "WIRE_TX"
            and x["kind"] == "5"
            and int(x["target"])
            and float(x["time_s"]) >= t0
        ]
        r["first_ap4"] = next((x["time_s"] for x in grants if x["target"] == "4"), "")
        r["crossing_sites"] = "-".join(x["target"] for x in grants if x["seq"] in crossing)
        if arm == "forecast":
            assert r["crossing_max"] <= 2 and r["crossing_polled"] == len(crossing)
        return r

    def batch(seeds):
        plan = [
            (s, p, m, a)
            for s in seeds
            for p in [150, 200]
            for m, a in [(BASE, "clear"), (BASE, "truck"), (BASE, "forecast"), ("RSSI", "truck")]
        ]
        with ThreadPoolExecutor(int(os.environ.get("JOBS", "5"))) as pool:
            return list(pool.map(simulate, plan))

    pilot = batch([290])
    save(OUT / "follow_pilot.csv", pilot)
    assert all(x["tail_ok"] for x in pilot)
    save(OUT / "follow.csv", batch(range(291, 296)))


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Assertions required")
    main()

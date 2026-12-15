import concurrent.futures as cf
import csv
import json
import os
import subprocess

import mobility as m
import numpy as np
from audit import evidence, table
from channels import INPUT, ready, sha, signature
from joint import EXE, METHODS, RUNS, cases, paths
from summary import save
from turn_build import BIN, HERE, ROOT

OUT = HERE / "results"
FOCUS = ["R3_turn1", "R4_turn2"]
PILOT = [141, 142, 143]
TEST = list(range(151, 156))


def intent(a, t, offset):
    j = np.searchsorted(a[:, 0], t + offset, side="right") - 1
    assert j >= 100 and 0 <= t + offset - a[j, 0] < 0.0201
    history = a[j - 99 : j + 1]
    vx, vy = history[-15:, 6:8].mean(axis=0)
    x, y = history[-65:-50, 6:8].mean(axis=0)
    speed = np.hypot(vx, vy)
    delta = np.arctan2(x * vy - y * vx, x * vx + y * vy)
    left, right = history[-1, 12:14]
    # A braking cue does not identify direction. Blend signed changes with LBS intent.
    approach = np.clip((np.hypot(x, y) - speed) / 1.5, 0, 1) * np.clip((10 - speed) / 3, 0, 1)
    yaw = np.clip(0.7 * delta + 0.3 * (left - right) * speed / 12, -0.42, 0.42) if speed > 2 else 0
    return [t, a[j, 0] - offset, left, right, approach, yaw]


def stream(case):
    label = case["label"]
    i = case["route"]
    source = m.RAW / f"radar/R{i}.csv"
    assert sha(source) == json.loads((m.OUT / "radar.json").read_text())["routes"][str(i)]["state"]
    a = np.loadtxt(source, delimiter=",")
    ekf = np.loadtxt(INPUT / label / "ekf.csv", delimiter=",")
    data = [intent(a, t, case["offset"]) for t in ekf[:, 0]]
    assert np.allclose(np.array(data)[:, 1], ekf[:, 1])
    for row in data[::31]:
        partial = a[a[:, 0] <= row[0] + case["offset"]]
        assert intent(partial, row[0], case["offset"]) == row
    dest = ROOT / (label + ".csv")
    if not dest.exists() or not np.allclose(
        np.loadtxt(dest, delimiter=","), data, atol=1e-10, rtol=1e-10
    ):
        np.savetxt(dest, data, fmt="%.12g", delimiter=",")
    return dest


def job(item, *, period_ms=0, service=None):
    case, seed, method, path, extended = item
    label = case["label"]
    end = case["seconds"]
    inp = INPUT / label if service is None else service["input"]
    variant = {"BRAKE": 7, "SEPARATE": 5, "GUARD": 7, "TURN": 3, "NO_INTENT": 2, "NO_BATCH": 1}.get(
        method, 0
    )
    exit_control = method.startswith("EXIT")
    stable = method.startswith("COST") or exit_control
    trust = method.startswith("LINK") or stable
    if exit_control:
        flags = int(method[4:])
        assert 0 <= flags < 32 or (period_ms and flags in (55, 119))
        variant = 226495 | (flags << 18)
    elif trust:
        variant = int(method[4:])
        assert variant & 7 == 7 and 7 < variant < (262144 if stable else 128)
    base = "EKF" if variant else method
    exe = (ROOT / "trust/controller") if trust else (BIN if variant else EXE)
    if stable:
        exe = ROOT / "stability/controller"
        if exit_control:
            exe = ROOT / "exit_control/controller"
        elif variant & 65536:
            assert variant in (95423, 226495)
            exe = ROOT / "selective/controller"
    frames, limit = 65536, 150000000
    if period_ms:
        assert period_ms > 0 and "bend" not in case
        blocks = (round(1000 * end) - 3160 + period_ms - 1) // period_ms
        assert 0 < blocks <= 511
        frames, limit = 600 * blocks, 2208 * 671 * blocks
        exe = ROOT / ("bounded" if method == "EXIT119" else "continuous") / "controller"
        d = ROOT / sha(exe)[:16] / str(period_ms) / str(seed) / label / method
    elif not variant and seed in PILOT:
        d = RUNS / str(seed) / label / base
    else:
        d = ROOT / sha(exe)[:16] / str(seed) / label / method
    matched = service is not None and "cue" in service
    if service is not None:
        assert period_ms and method in ("COST226495", "RSSI", "DIST", "LINK63")
        exe = ROOT / ("forecast" if service.get("moving") else "service") / "controller"
        if matched:
            exe = ROOT / ("net_gain/controller" if service.get("net_gain") else "proactive/controller")
        if service.get("refill"):
            exe = ROOT / "refill/controller"
        if service.get("timely"):
            exe = ROOT / "timely/controller"
        if service.get("queue_limits"):
            exe = ROOT / "queue_limits/controller"
        if service.get("recovery"):
            exe = ROOT / "recovery/controller"
        if service.get("urgent"):
            exe = ROOT / "urgent/controller"
        if service.get("coverage"):
            exe = ROOT / "coverage_guard/controller"
        if service.get("due"):
            exe = ROOT / "due/controller"
        if service.get("age_slack"):
            exe = ROOT / "age_slack/controller"
        if service.get("rate_queue"):
            exe = ROOT / "rate_queue/controller"
        if service.get("confidence"):
            exe = ROOT / "confidence/controller"
        if service.get("loss"):
            exe = ROOT / "loss/controller"
        if service.get("loss_radio"):
            exe = ROOT / "loss_radio/controller"
        if service.get("rolling"):
            exe = ROOT / "rolling/controller"
        if service.get("capacity"):
            exe = ROOT / "capacity/controller"
        if service.get("horizon") == 6:
            exe = ROOT / "decision/controller"
        elif service.get("horizon") in (4, 5):
            exe = ROOT / f"yield_v{service['horizon'] - 2}/controller"
        elif service.get("horizon") == 3:
            exe = ROOT / "yield_control/controller"
        elif service.get("horizon"):
            exe = ROOT / ("horizon2/controller" if service["horizon"] == 2 else "horizon/controller")
        d = ROOT / sha(exe)[:16] / str(period_ms) / str(seed) / label / service["arm"] / method
    args = [
        f"--run={seed}",
        f"--totalFrames={frames}",
        f"--appStop={end}",
        f"--simStop={end + 1:.1f}",
        "--extraLossDb=0",
        "--brief=1",
        f"--dataBudgetBytes={limit}",
        "--probeMode=1",
        "--rescue=2",
        "--initialParity=8",
        "--deadlineMode=7",
        *METHODS[base],
    ]
    if period_ms:
        args.append(f"--periodMs={period_ms}")
    if service is not None:
        args.extend([f"--wideScan={service['wide']}", f"--maxWaitMs={service['wait']}"])
    meta = {"args": args, "binary": sha(exe), "inputs": signature(inp)}
    if service and service.get("forecast"):
        meta["forecast"] = sha(inp / "forecast.txt")
        args.append("--forecastFile=" + str(inp / "forecast.txt"))
    if matched:
        meta["cue"] = sha(service["cue"])
        args.extend(
            [
                f"--cuePath={service['cue']}",
                f"--mode={service['mode']}",
                f"--live={service['live']}",
            ]
        )
        if "plan" in service:
            args.append(f"--plan={service['plan']}")
        if service["tape"]:
            args.append(f"--commonTape={service['tape']}")
            meta["tape"] = sha(service["tape"])
    if base == "EKF" or matched:
        meta["motion"] = sha(inp / "ekf.csv")
        args.append("--motionFile=" + str(inp / "ekf.csv"))
    if variant or matched:
        args.extend(["--variant=" + str(variant), "--intentFile=" + str(path)])
        meta["intent"] = sha(path)
    record = d / "manifest.json"
    if not record.exists():
        assert not d.exists() and (variant or seed not in PILOT)
        d.parent.mkdir(parents=True, exist_ok=True)
        with (d.parent / (method + ".log")).open("w") as f:
            subprocess.run(
                [str(exe), "--input=" + str(inp), "--output=" + str(d), *args],
                cwd=d.parent,
                env=dict(os.environ, LD_LIBRARY_PATH=paths.LIBS),
                stdout=f,
                stderr=f,
                check=True,
            )
        names = [
            "packets.csv",
            "budget.csv",
            "mobility-replayed.csv",
            "decisions.csv",
            "deadline.txt",
            "run-summary.json",
        ]
        if matched:
            names.extend(["common.txt", "action.csv"])
        if base == "EKF" or matched:
            names.append("motion-used.csv")
        if variant:
            names.append("turn.csv")
        if trust:
            names.append("links.csv")
        if stable:
            names.append("cost.csv")
        if exit_control or period_ms:
            names.append("exit.csv")
        if service is not None:
            names.append("admission.csv")
        if period_ms:
            names.append("service.csv")
        meta["outputs"] = {k: sha(d / k) for k in names}
        record.write_text(json.dumps(meta, indent=2) + "\n")
    old = json.loads(record.read_text())
    assert all(old[k] == v for k, v in meta.items())
    pose = table(inp / "mobility.csv", [0, 1, 3, 4, 5, 6, 7, 8])[:-7]
    row = evidence(
        case,
        seed,
        base,
        pose,
        directory=d,
        input_dir=inp,
        common_motion=matched,
        executable=exe,
        frames_total=frames,
        limit_bytes=limit,
    )
    if period_ms:
        row.update(period_ms=period_ms, generated=frames, limit_bytes=limit)
    row["method"] = method
    with (d / "packets.csv").open() as f:
        events = [r for r in csv.DictReader(f) if r["event"] == "WIRE_TX" and int(r["target"])]
    grants = [r for r in events if r["kind"] == "5"]
    repairs = [r for r in events if r["kind"] == "8"]
    row.update(
        grants=len(grants),
        single=sum(r["bitmap"] == "600" for r in grants),
        repairs=len(repairs),
        repair_frames=sum(int(r["bitmap"]) for r in repairs),
        probes=json.loads((d / "run-summary.json").read_text())["counts"]["PROBE_TX"],
    )
    if extended:
        counts = json.loads((d / "run-summary.json").read_text())["counts"]
        row["repair_tx"] = counts.get("repair_tx", 0)
        assert row["repair_tx"] <= row["repair_frames"]
    if stable:
        with (d / "cost.csv").open() as stream_cost:
            cost_rows = list(csv.DictReader(stream_cost))
        for tick in cost_rows:
            assert np.isfinite([float(v) for v in tick.values()]).all()
            assert 0 <= float(tick["loss"]) <= 1 and float(tick["last_data"]) <= float(tick["t"])
    if variant:
        a = table(d / "turn.csv")
        assert np.allclose(a[:, :3], np.loadtxt(path, delimiter=",")[:, [0, 2, 3]], atol=1e-6)
        assert np.all(a[:, 7] == table(d / "decisions.csv")[:, 3])
        with (d / "decisions.csv").open() as f:
            ticks = list(csv.DictReader(f))
        byseq = {r["seq"]: int(r["blocks"]) for r in ticks}
        if trust or method in ["GUARD", "BRAKE", "SEPARATE"]:
            for j, r in enumerate(ticks):
                if not a[j, 10]:
                    byseq[r["seq"]] = 7
        assert all(int(r["bitmap"]) <= 600 * byseq[r["seq"]] for r in grants)
    print(label, seed, method, row["decoded"], row["switches"], row["repair_frames"], flush=True)
    return row


def batch(labels, seeds, methods, name, *, output=OUT, extended=False):
    output.mkdir(exist_ok=True, parents=True)
    plan = [r for r in cases(ready()) if r["label"] in labels]
    assert len(plan) == len(labels)
    streams = {r["label"]: stream(r) for r in plan}
    if "BRAKE" in methods:
        for label, path in streams.items():
            v = np.loadtxt(path, delimiter=",")
            v[:, 2:4] = 0
            v[:, 5] = 0
            np.savetxt(ROOT / (label + "_brake.csv"), v, fmt="%.12g", delimiter=",")
    jobs = [
        (
            r,
            i,
            k,
            ROOT / (r["label"] + "_brake.csv") if k == "BRAKE" else streams[r["label"]],
            extended,
        )
        for i in seeds
        for r in plan
        for k in methods
    ]
    with cf.ThreadPoolExecutor(int(os.getenv("JOBS", "5"))) as pool:
        rows = list(pool.map(job, jobs))
    save(output / (name + ".csv"), rows)
    return rows


def gate(rows, seeds, candidate="TURN"):
    for label in FOCUS:

        def group(method, label=label):
            sub = [r for r in rows if r["case"] == label and r["method"] == method]
            assert [r["run"] for r in sub] == seeds
            return sum(r["decoded"] for r in sub), sum(r["complete"] for r in sub)

        a, b = group(candidate)
        for control in ["EKF", "RSSI"]:
            x, y = group(control)
            assert a > x and b >= y, (label, control, a, x, b, y)

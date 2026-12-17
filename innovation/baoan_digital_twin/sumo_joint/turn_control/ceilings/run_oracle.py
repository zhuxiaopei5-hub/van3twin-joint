"""Information-value and resource interventions, using stage 10 loss manifests."""

import csv
import hashlib
import itertools
import json
import os
import subprocess
from concurrent.futures import ThreadPoolExecutor
from math import ceil
from pathlib import Path

from trace_audit import directory, table
from verify_rolling import matched

OUT = Path(__file__).resolve().parent / "results"
ROOT = OUT.parents[2] / "local/turn/ceilings"
EXE = ROOT / "controller"
OPTIONS = {"loss": 0, "power": 1, "now": 2, "look": 4, "joint": 5, "floor": 8}
ID = ("case", "period_ms", "run")


def sha(f):
    return hashlib.sha256(f.read_bytes()).hexdigest()


def save(name, rows):
    with (OUT / (name + ".csv")).open("w") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]), lineterminator="\n")
        w.writeheader()
        w.writerows(rows)


def baseline():
    if not __debug__:
        raise ValueError("Assertions required")
    return [r for r in matched("routes") if r["arm"] == "loss"]


def simulate(task):
    from turn_build import paths

    r, arm = task
    d = directory(dict(r, period_ms=r.get("original", r["period_ms"])))
    meta = json.loads((d / "manifest.json").read_text())
    assert meta["binary"] == r["binary"]
    opts = dict(x.split("=", 1) for x in meta["args"])
    inp = Path(opts["--motionFile"]).parent
    assert all(sha(inp / f) == h for f, h in meta["inputs"].items())
    for arg, item in [
        ("commonTape", "tape"),
        ("intentFile", "intent"),
        ("motionFile", "motion"),
        ("cuePath", "cue"),
    ]:
        assert sha(Path(opts["--" + arg])) == meta[item]
    assert meta["tape"] == r["observations"]
    run = (
        ROOT
        / sha(EXE)[:16]
        / r["period_ms"]
        / r["run"]
        / r["case"]
        / ("bytes125" if arm == "bytes" else arm)
    )
    run.mkdir(parents=True, exist_ok=True)
    out = run / "raw"
    if arm.startswith("load") or arm == "bytes":
        changes = {"--dataBudgetBytes": int(r["limit_bytes"])}
        if arm.startswith("load"):
            changes = {
                "--periodMs": int(arm[4:]),
                "--totalFrames": (int(r["generated"])),
            }
        opts.update({k: str(v) for k, v in changes.items()})
        meta["args"] = [k + "=" + v for k, v in opts.items()]
    params = [
        str(EXE),
        "--input=" + str(inp),
        "--output=" + str(out),
        *meta["args"],
        "--intervention="
        + str(0 if arm.startswith("load") or arm == "bytes" else OPTIONS[arm]),
    ]
    receipt = run / "receipt.json"
    if not receipt.exists():
        with (run / "run.log").open("w") as log:
            subprocess.run(
                params,
                env=dict(os.environ, LD_LIBRARY_PATH=paths.LIBS),
                stdout=log,
                stderr=log,
                cwd=run,
                check=True,
            )
        receipt.write_text(
            json.dumps(
                {
                    "params": params,
                    "inputs": meta,
                    "outputs": {f.name: sha(f) for f in out.iterdir() if f.is_file()},
                }
            )
        )
    cached = json.loads(receipt.read_text())
    assert params == cached["params"] and cached["inputs"] == meta
    assert all(sha(out / f) == h for f, h in cached["outputs"].items())
    if arm == "loss":
        for f in (
            "admission.csv",
            "packets.csv",
            "action.csv",
            "decisions.csv",
            "budget.csv",
        ):
            assert sha(out / f) == meta["outputs"][f], f
    return out


def measure(r, arm, d):
    counts = json.loads((d / "run-summary.json").read_text())["counts"]
    (budget,) = table(d / "budget.csv")
    assert budget["limit_bytes"] == r["limit_bytes"] and int(
        budget["sent_bytes"]
    ) <= int(r["limit_bytes"])
    assert sha(d / "common.txt") == r["observations"]
    for k, f in [("pc5_tx", "PC5_TX"), ("probes", "PROBE_TX")]:
        assert counts[f] == int(r[k]), (k, counts[f], r[k])
    p = int(r["period_ms"])
    stop = round(float(r["deadline_s"]) * 1000)
    src = [int(x["source"]) for x in table(d / "admission.csv")]
    assert len(set(src)) == len(src) == int(budget["issued_frames"]) // 600
    assert max((j - i) * p for j, i in enumerate(src)) <= 3000
    packets = table(d / "packets.csv")
    dec = {}
    sites = []
    for x in packets:
        if (
            x["event"] == "WIRE_TX"
            and int(x["target"])
            and x["kind"] in ("5", "8")
            and (not sites or sites[-1] != x["target"])
        ):
            sites.append(x["target"])
        if x["event"] == "DECODE_DONE" and float(x["time_s"]) * 1000 <= stop:
            i = src[int(x["chunk"]) // 600]
            assert i not in dec
            dec[i] = float(x["time_s"]) * 1000
    stamps = [3160, *dec.values(), stop]
    delays = sorted(t - 3160 - p * i for i, t in dec.items())
    n = int(r["eligible"])
    ok = sum(i < n and t <= 4160 + i * p for i, t in dec.items())
    row = {
        "issued": len(src) * 600,
        "decoded": len(dec) * 600,
        "ontime": ok,
        "ontime_pct": round(100 * ok / n, 6),
        "p95_ms": round(delays[ceil(0.95 * len(dec)) - 1], 3),
        "goodput_mbps": round(len(dec) * 600 * 2176 * 8 / ((stop - 3160) * 1000), 6),
        "repair_tx": counts.get("repair_tx", 0),
        "switches": len(sites) - 1,
        "max_gap_s": round(max(b - a for a, b in itertools.pairwise(stamps)) / 1000, 6),
        "sent_bytes": int(budget["sent_bytes"]),
    }
    if arm == "loss":
        for k, v in row.items():
            assert abs(v - float(r[k])) < 1.1e-6, (k, v, r[k])
    return {
        **{
            k: r[k]
            for k in (
                *ID,
                "observations",
                "channel",
                "poll_budget",
                "probes",
                "pc5_tx",
                "limit_bytes",
                "eligible",
                "generated",
                "deadline_s",
            )
        },
        "arm": arm,
        **row,
        "binary": r["binary"] if d == directory(r) else sha(EXE),
        "packet_hash": sha(d / "packets.csv"),
        "action_hash": sha(d / "action.csv"),
    }


def one(task):
    d = simulate(task)
    row = measure(*task, d)
    print(*(row[k] for k in (*ID, "arm", "ontime_pct", "goodput_mbps")), flush=True)
    return row


def run():
    rows = baseline()
    pilot = [r for r in rows if r["case"] in ("R5_dual", "R4") and r["run"] == "621"]
    with ThreadPoolExecutor(int(os.getenv("JOBS", "18"))) as pool:
        pilot_results = list(pool.map(one, [(r, a) for r in pilot for a in OPTIONS]))
        assert len(pilot_results) == 24
        print("pilot matched", flush=True)
        save("mirror", [x for x in pilot_results if x["arm"] == "loss"])
        results = [measure(r, "loss", directory(r)) for r in rows]
        results.extend(
            pool.map(one, [(r, a) for r in rows for a in OPTIONS if a != "loss"])
        )
    save("radio", results)


if __name__ == "__main__":
    run()

"""Launch the unchanged VaN3Twin packet engine only after both validation gates."""

import concurrent.futures as cf
import csv
import json
import os
import subprocess
import sys
import time

import mobility as m
from channels import INPUT, ready, sha, signature

VAN = m.ROOT.parents[1] / "van3twin"
sys.path.insert(0, str(VAN))
import paths

EXE = VAN / "enhanced"
METHODS = {
    "DIST": ["--policy=dist", "--windowChunks=7"],
    "RSSI": ["--policy=rssi", "--windowChunks=7"],
    "T7": ["--policy=predict", "--adaptive=1"],
}
METHODS["EKF"] = METHODS["T7"]
RUNS = m.RAW / "runs"


def cases(rows):
    for info in rows:
        i = info["route"]
        yield {"label": f"R{i}", "route": i, "offset": 0, "seconds": info["seconds"]}
        for index, bend in enumerate(info["turns"], 1):
            yield {
                "label": f"R{i}_turn{index}",
                "route": i,
                "offset": round(bend["start"] - 9.2, 1),
                "seconds": 22.5,
                "bend": bend,
            }


def prepare(rows):
    plan = list(cases(rows))
    for case in plan:
        d = INPUT / case["label"]
        if case["offset"]:
            src = INPUT / ("R" + str(case["route"]))
            d.mkdir(exist_ok=True)
            for filename, width in [("channels.csv", 32), ("mobility.csv", 7)]:
                with (src / filename).open() as f, (d / filename).open("w") as g:
                    reader = csv.reader(f)
                    w = csv.writer(g, lineterminator="\n")
                    w.writerow(next(reader))
                    count = 0
                    for row in reader:
                        step = round((float(row[0]) - case["offset"]) * 10)
                        if 0 <= step <= 235:
                            assert step == count // width
                            w.writerow([step / 10, *row[1:]])
                            count += 1
                    assert count == 236 * width
        (d / "READY").write_text("complete\n")
    from radar import estimates

    estimates(plan)
    return plan


def launch(job):
    info, method, seed, binary = job
    i = info["label"]
    end = info["seconds"]
    inp = INPUT / i
    args = [
        f"--run={seed}",
        "--totalFrames=65536",
        f"--appStop={end}",
        f"--simStop={end + 1:.1f}",
        "--extraLossDb=0",
        "--brief=1",
        "--dataBudgetBytes=150000000",
        "--probeMode=1",
        "--rescue=2",
        "--initialParity=8",
        "--deadlineMode=7",
        *METHODS[method],
    ]
    key = {"args": args, "binary": binary, "inputs": signature(inp)}
    if method == "EKF":
        key["motion"] = sha(inp / "ekf.csv")
        args.append("--motionFile=" + str(inp / "ekf.csv"))
    d = RUNS / str(seed) / i / method
    d.parent.mkdir(exist_ok=True, parents=True)
    manifest = d / "manifest.json"
    if manifest.exists():
        r = json.loads(manifest.read_text())
        if all(r[k] == v for k, v in key.items()) and all(
            sha(d / k) == v for k, v in r["outputs"].items()
        ):
            return
    if d.exists():
        d.rename(d.with_name(f"{method}-prior-{time.time_ns()}"))
    start = time.monotonic()
    with (d.parent / (method + ".log")).open("w") as stream:
        subprocess.run(
            [str(EXE), "--input=" + str(inp), "--output=" + str(d), *args],
            cwd=d.parent,
            env=dict(os.environ, LD_LIBRARY_PATH=paths.LIBS),
            stdout=stream,
            stderr=stream,
            check=True,
        )
    key["outputs"] = {
        name: sha(d / name)
        for name in (
            "packets.csv",
            "mobility-replayed.csv",
            "run-summary.json",
            "budget.csv",
            "deadline.txt",
            "decisions.csv",
        )
    }
    if method == "EKF":
        key["outputs"]["motion-used.csv"] = sha(d / "motion-used.csv")
    manifest.write_text(json.dumps(key, indent=2) + "\n")
    print(
        seed,
        i,
        method,
        round(time.monotonic() - start, 2),
        (d / "deadline.txt").read_text().strip(),
        flush=True,
    )


def run(seeds):
    rows = prepare(ready())
    meta = json.loads((VAN / "enhanced.json").read_text())
    assert all(sha(VAN / p) == h for p, h in meta["src"].items()) and sha(EXE) == meta["binary"]
    jobs = [
        (row, method, seed, meta["binary"]) for seed in seeds for row in rows for method in METHODS
    ]
    launch(jobs[0])
    with cf.ThreadPoolExecutor(int(os.getenv("JOBS", "4"))) as pool:
        list(pool.map(launch, jobs[1:]))


if __name__ == "__main__":
    run([int(a) for a in sys.argv[1:]] or [141, 142, 143])

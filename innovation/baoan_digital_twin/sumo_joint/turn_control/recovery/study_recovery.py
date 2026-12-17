import hashlib
import itertools
import os
import shutil
import sys
from concurrent.futures import ThreadPoolExecutor

from channels import INPUT, sha
from continuous.stream_audit import load
from run_net import run
from run_study import inputs
from settings import ARMS, BASE, EXTRA, OLD, OUT, ROUTES
from study_limits import replay
from summary import save
from turn_build import ROOT

EXE = ROOT / "recovery/controller"


def clear_input(inp):
    dest = ROOT.parent / "recovery" / "clear"
    dest.mkdir(exist_ok=True, parents=True)
    for file in ["ekf.csv", "mobility.csv"]:
        shutil.copyfile(inp / file, dest / file)

    def time(line):
        return float(line.split(",")[0])

    with (dest / "channels.csv").open("w") as f:
        for line in (INPUT / "R5/channels.csv").read_text().splitlines():
            if line.startswith("time_s") or time(line) < 46.7:
                print(line, file=f)
        for line in (inp / "channels.csv").read_text().splitlines()[1:]:
            if time(line) >= 46.7:
                print(line, file=f)
    with (dest / "obstacle.txt").open("w") as f:
        for line in (inp / "obstacle.txt").read_text().splitlines():
            t = line.split()[0]
            print(t + " 0" * 11 if float(t) < 46.7 else line, file=f)
    (dest / "READY").write_text("complete\n")
    return dest


def one(job, *, binary=EXE, methods=None):
    (case, inp, _), p, s, a = job
    name = case["label"]
    shared = not name.endswith(("_old", "_clear"))
    folder = ROOT / sha(binary)[:16] / str(p) / str(s)
    ref = folder / (name + "_old") / "control" / BASE / "common.txt" if shared else None
    r = run(
        job,
        binary=binary,
        arms=(methods or {**ARMS, **EXTRA}) if shared else OLD,
        refill=True,
        ordering=replay,
        poll_reference=ref,
    )
    r["mobility"] = sha(inp / "mobility.csv")
    d = folder / name / a / r["method"]
    t = (d / "common.txt").read_text().splitlines()

    def budget(rows):
        return [(x.split()[0], int(x.split()[1]).bit_count()) for x in rows]

    b = budget(t)
    if shared:
        assert b == budget(ref.read_text().splitlines())
    packets = load(d, "packets.csv")
    end = float(r["deadline_s"])
    dec = (
        [3.16]
        + [
            float(x["time_s"])
            for x in packets
            if x["event"] == "DECODE_DONE" and float(x["time_s"]) <= end
        ]
        + [end]
    )
    gap, start, stop = max(
        (y - x, x, y) for x, y in itertools.pairwise(dec) if x < 21 and y > 17
    )
    q = [x for x in packets if 17 <= float(x["time_s"]) < 21]
    wire = [x for x in q if x["event"] == "WIRE_TX" and int(x["target"])]
    r.update(
        poll_budget=hashlib.sha256(repr(b).encode()).hexdigest(),
        gap_s=round(gap, 6),
        gap_start=start,
        gap_end=stop,
        window_blocks=sum(17 <= x < 21 for x in dec),
        window_new=sum(int(x["bitmap"]) // 600 for x in wire if x["kind"] == "5"),
        window_repairs=sum(int(x["bitmap"]) for x in wire if x["kind"] == "8"),
        window_reports=sum(x["event"] == "PC5_RX" and x["kind"] == "3" for x in q),
        window_tx=sum(x["event"] == "PROBE_TX" for x in q),
        window_rx=sum(x["event"] == "PROBE_RX" for x in q),
    )
    gaps = [y - x for x, y in itertools.pairwise(dec)]
    r.update(max_gap_s=round(max(gaps), 6), gaps_over_1s=sum(v > 1 for v in gaps))
    if methods is not None:
        return r
    print(
        name,
        p,
        s,
        a,
        *(
            round(float(r[k]), 3)
            for k in (
                "gap_s",
                "window_blocks",
                "window_repairs",
                "goodput_mbps",
                "ontime_pct",
                "switches",
                "repair_tx",
                "tail_ok",
            )
        ),
        flush=True,
    )
    return r


def batch(phase):
    if phase == "ablation":
        from verify_recovery import gate

        assert gate() == sha(EXE)
        scene = inputs(["R5_dual"])[0]
        jobs = [
            (scene, p, s, a) for p in [150, 200] for s in range(422, 426) for a in EXTRA
        ]
        with ThreadPoolExecutor(int(os.environ.get("JOBS", "6"))) as pool:
            save(OUT / "ablation.csv", list(pool.map(one, jobs)))
        return
    if phase == "routes":
        from verify_recovery import gate

        assert gate() == sha(EXE)
    scenes = inputs(ROUTES if phase == "routes" else ["R5_dual"])
    seeds = {"pilot": [421], "validation": range(422, 426), "routes": range(431, 436)}[
        phase
    ]
    old = []
    shared = []
    clear = []
    for case, inp, path in scenes:
        if phase != "routes":
            static = clear_input(inp)
        for p in [150, 200]:
            for s in seeds:
                for a in OLD if phase != "routes" else ["control"]:
                    old.append(
                        (
                            ({**case, "label": case["label"] + "_old"}, inp, path),
                            p,
                            s,
                            a,
                        )
                    )
                for a in ARMS:
                    shared.append(((case, inp, path), p, s, a))
                if phase != "routes":
                    for a in ["control", "adaptive"]:
                        clear.append(
                            (
                                ({**case, "label": "R5_dual_clear"}, static, path),
                                p,
                                s,
                                a,
                            )
                        )
    rows = []
    with ThreadPoolExecutor(int(os.environ.get("JOBS", "10"))) as pool:
        for group in [
            [j for j in old + clear if j[-1] == "control"],
            [j for j in shared if j[-1] == "control"]
            + [j for j in old + clear if j[-1] != "control"],
            [j for j in shared if j[-1] != "control"],
        ]:
            rows.extend(pool.map(one, group))
    save(OUT / (phase + ".csv"), rows)


if __name__ == "__main__":
    batch(sys.argv[1])

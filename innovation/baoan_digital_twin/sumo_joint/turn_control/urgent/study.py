"""Run the same probes and exogenous inputs with independent data queues."""

import itertools
import os
import sys
from concurrent.futures import ThreadPoolExecutor

from channels import sha
from continuous.stream_audit import load
from design import MODES, OUT, STAGES
from run_study import inputs
from study_recovery import one
from summary import save
from turn_build import ROOT

EXE = ROOT / "urgent/controller"


def simulate(job, *, binary=EXE, methods=MODES):
    (case, _, _), p, s, a = job
    r = one(job, binary=binary, methods=methods)
    d = ROOT / r["binary"][:16] / str(p) / str(s) / case["label"] / a / r["method"]
    stop = float(r["deadline_s"])
    events = load(d, "packets.csv")
    clocks = (
        [3.16]
        + [
            float(x["time_s"])
            for x in events
            if x["event"] == "DECODE_DONE" and float(x["time_s"]) <= stop
        ]
        + [stop]
    )
    assert sorted(clocks) == clocks and len(clocks) - 2 == r["decoded"] // 600
    gap, start, finish = max(
        (y - x, x, y) for x, y in itertools.pairwise(clocks) if y > stop - 3
    )
    wires = [
        x
        for x in events
        if x["event"] == "WIRE_TX"
        and int(x["target"])
        and float(x["time_s"]) >= stop - 3
    ]
    r.update(
        end_gap_s=round(gap, 6),
        gap_left=start,
        gap_right=finish,
        end_blocks=sum(t >= stop - 3 for t in clocks[1:-1]),
        end_repairs=sum(
            int(x["repair"])
            for x in load(d, "service.csv")
            if int(x["tick"]) >= round(10 * stop) - 30
        ),
        end_sites="-".join(k for k, _ in itertools.groupby(x["target"] for x in wires)),
    )
    print(
        case["label"],
        p,
        s,
        a,
        *(
            round(float(r[k]), 4)
            for k in [
                "end_gap_s",
                "max_gap_s",
                "end_blocks",
                "goodput_mbps",
                "ontime_pct",
                "repair_tx",
                "switches",
                "tail_blocks",
            ]
        ),
        r["end_sites"],
        flush=True,
    )
    return r


def batch(phase):
    if phase == "routes":
        from verify_urgent import gate

        assert gate() == sha(EXE)
    labels, seeds, arms = STAGES[phase]
    scenes = inputs(labels)
    rows = []

    def jobs(scene, p, s):
        case, inp, path = scene
        yield (({**case, "label": case["label"] + "_old"}, inp, path), p, s, "control")
        for a in arms:
            yield (scene, p, s, a)

    tasks = [list(jobs(i, p, s)) for i in scenes for p in [150, 200] for s in seeds]
    with ThreadPoolExecutor(int(os.environ.get("JOBS", "10"))) as pool:
        for section in [slice(0, 1), slice(1, 2), slice(2, None)]:
            rows.extend(
                pool.map(simulate, [j for group in tasks for j in group[section]])
            )
    save(OUT / (phase + ".csv"), rows)


if __name__ == "__main__":
    batch(sys.argv[1])

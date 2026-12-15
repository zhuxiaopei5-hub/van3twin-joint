import itertools
import os
import sys
from concurrent.futures import ThreadPoolExecutor

from channels import sha
from continuous.stream_audit import load
from coverage_guard.coding import parity
from plan import MODES, OUT, STAGES
from run_study import inputs
from study import simulate
from summary import save
from turn_build import ROOT

EXE = ROOT / "coverage_guard/controller"


def trial(job, *, binary=EXE, methods=MODES):
    r = simulate(job, binary=binary, methods=methods)
    d = (
        ROOT
        / r["binary"][:16]
        / str(r["period_ms"])
        / str(r["run"])
        / r["case"]
        / r["arm"]
        / r["method"]
    )
    first = [
        parity(r["mode"], x["seq"])
        for x in load(d, "exit.csv")
        for _ in range(int(x["limit"]))
    ]
    assert len(first) * 600 == r["issued"]
    extra = sum(first) - 8 * len(first)
    r.update(
        tier8=first.count(8),
        tier32=first.count(32),
        tier64=first.count(64),
        extra_fec=extra,
        non_payload=r["repair_tx"] + sum(first) + 2 * len(first),
        total_fec_repairs=r["repair_tx"] + sum(first),
    )
    r["non_payload"] -= r.get("cut_extra", 0)
    assert 2208 * (r["non_payload"] + r["issued"] - r.get("cut_source", 0)) == r["sent_bytes"]
    events = load(d, "packets.csv")
    dec = (
        [3.16]
        + [
            float(x["time_s"])
            for x in events
            if x["event"] == "DECODE_DONE"
            and float(x["time_s"]) <= float(r["deadline_s"])
        ]
        + [float(r["deadline_s"])]
    )
    n = r["case"].split("_")[0]
    start, stop = {"R3": (44, 47), "R4": (66, 71.6)}.get(
        n, (3.16, float(r["deadline_s"]))
    )
    cut = [d for d in dec[1:-1] if start <= d < stop]
    prev = [d for d in dec[1:-1] if start - 2 <= d < start]
    gap = max(y - x for x, y in itertools.pairwise(dec) if x < stop and y > start)
    r.update(
        critical_gap_s=round(gap, 6), critical_blocks=len(cut), before_blocks=len(prev)
    )
    return r


def batch(phase):
    if phase not in ("pilot", "validation", "routes", "diagnostic"):
        raise ValueError("The rejected iteration is archived only.")
    if phase == "routes":
        from verify_coverage import gate

        assert gate() == sha(EXE)
    names, seeds, arms = STAGES[phase]
    scenes = inputs(names)
    pairs = [(scene, p, s) for scene in scenes for p in [150, 200] for s in seeds]
    rows = []
    with ThreadPoolExecutor(int(os.environ.get("JOBS", "12"))) as pool:
        rows.extend(
            pool.map(
                trial,
                [
                    (({**c, "label": c["label"] + "_old"}, d, t), p, s, "control")
                    for (c, d, t), p, s in pairs
                ],
            )
        )
        for group in [arms[:1], arms[1:]]:
            rows.extend(
                pool.map(trial, [(i, p, s, a) for i, p, s in pairs for a in group])
            )
    save(OUT / (phase + ".csv"), rows)


if __name__ == "__main__":
    batch(sys.argv[1])

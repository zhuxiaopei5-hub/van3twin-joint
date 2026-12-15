"""Paired 2x2 ablation of queue and repair controls."""

import sys
from pathlib import Path

from horizon_config import ARMS as OLD
from settings import ROUTES

OUT = Path(__file__).resolve().parent / "results"
ARMS = {k: OLD[k] for k in ("control", "capacity", "horizon")}
method, flags = ARMS["horizon"]
assert not flags & (1 | 262144)
ARMS["repair"] = method, flags | 262144
ARMS["queue"] = method, flags | 1
ARMS["joint_yield"] = method, flags | 1 | 262144
PILOT = list(ARMS)
ARMS.update({k: OLD[k] for k in ("rssi", "dist")})
STAGES = {
    "draft": (["R4", "R6"], range(701, 703), PILOT),
    "target2": (["R4", "R6"], range(703, 705), PILOT),
    "target": (["R4", "R6"], range(705, 707), PILOT),
    "focus2": (["R1", "R2", "R3", "R4", "R6"], range(703, 705), PILOT),
    "focus": (["R1", "R2", "R3", "R4", "R6"], range(705, 707), PILOT),
    "routes": (ROUTES, range(711, 716), list(ARMS)),
}


def run(phase):
    from study_conf import run_batch
    from turn_build import ROOT, sha

    exe = (
        ROOT
        / (
            "yield_control"
            if phase == "draft"
            else "yield_v2"
            if phase.endswith("2")
            else "yield_v3"
        )
        / "controller"
    )
    if phase == "routes":
        from verify_yield import gate

        if gate() != sha(exe):
            raise ValueError("Revalidate the executable")
    run_batch(phase, STAGES, ARMS, OUT, exe)


if __name__ == "__main__":
    run(sys.argv[1])

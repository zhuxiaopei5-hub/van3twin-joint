import os
import sys
from concurrent.futures import ThreadPoolExecutor
from functools import partial

from conf_config import ARMS, OUT, STAGES
from experiment_coverage import trial
from run_study import inputs
from summary import save
from turn_build import ROOT, sha

EXE = ROOT / "confidence/controller"


def batch(phase):
    if not __debug__:
        raise RuntimeError("Enable assertions for trace verification")
    if phase == "routes":
        from verify_conf import gate

        if gate() != sha(EXE):
            raise ValueError("Revalidate this executable first")
    scenes, seeds, arms = STAGES[phase]
    jobs = [
        (scene, p, s) for scene in inputs(scenes) for p in (150, 200) for s in seeds
    ]
    old = [
        (({**c, "label": c["label"] + "_old"}, d, t), p, s, "control")
        for (c, d, t), p, s in jobs
    ]
    rows = []
    with ThreadPoolExecutor(int(os.environ.get("JOBS", "12"))) as pool:
        for tasks in (
            old,
            [(i, p, s, "control") for i, p, s in jobs],
            [(i, p, s, a) for i, p, s in jobs for a in arms[1:]],
        ):
            rows.extend(pool.map(partial(trial, binary=EXE, methods=ARMS), tasks))
    OUT.mkdir(exist_ok=True)
    save(OUT / (phase + ".csv"), rows)


if __name__ == "__main__":
    batch(sys.argv[1])

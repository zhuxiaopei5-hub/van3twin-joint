import sys

from horizon_config import ARMS, OUT, STAGES
from study_conf import run_batch
from turn_build import ROOT, sha


def run(phase):
    exe = ROOT / (
        "horizon/controller"
        if phase in ("target", "focus", "cross")
        else "horizon2/controller"
    )
    if phase == "routes":
        from verify_horizon import gate

        if gate() != sha(exe):
            raise ValueError("Revalidate the current executable on focus first")
    run_batch(phase, STAGES, ARMS, OUT, exe)


if __name__ == "__main__":
    run(sys.argv[1])

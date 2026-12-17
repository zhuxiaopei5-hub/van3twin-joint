import sys

from rolling_config import ARMS, OUT, STAGES
from study_conf import run_batch
from turn_build import ROOT, sha

EXE = ROOT / "rolling/controller"


def run(phase):
    if phase == "routes":
        from verify_rolling import gate

        if gate() != sha(EXE):
            raise ValueError("Revalidate the current executable on focus first")
    run_batch(phase, STAGES, ARMS, OUT, EXE)


if __name__ == "__main__":
    run(sys.argv[1])

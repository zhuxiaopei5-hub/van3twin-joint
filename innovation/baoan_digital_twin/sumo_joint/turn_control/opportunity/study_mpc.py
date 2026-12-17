import sys

from design_mpc import ARMS, OUT, STAGES
from study_conf import run_batch
from turn_build import ROOT, sha


def run(phase):
    exe = ROOT / "decision/controller"
    if phase == "routes":
        from verify_mpc import gate

        if gate() != sha(exe):
            raise ValueError("Revalidate the binary before running six routes")
    run_batch(phase, STAGES, ARMS, OUT, exe)


if __name__ == "__main__":
    run(sys.argv[1])

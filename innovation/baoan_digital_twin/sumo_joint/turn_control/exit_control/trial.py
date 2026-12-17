"""Replay and qualify before expanding to the six full routes."""

import sys

from design import OUT, checked, plans
from experiment import batch


def run(full):
    if not __debug__:
        raise RuntimeError("Enable assertions")
    for name, (labels, seeds, methods) in plans().items():
        if name == "full" and not full:
            return
        batch(labels, seeds, methods, name, output=OUT, extended=True)
        checked(name)
        print("verified", name, flush=True)


if __name__ == "__main__":
    run("full" in sys.argv)

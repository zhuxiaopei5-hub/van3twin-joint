"""Fixed R4 diagnostic, with disjoint runs to check whether the stall recurs."""

from run_stream import run

if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Enable assertions")
    run(["R4"], [251], [150], ["EXIT55", "EXIT119"], "stall")
    run(["R4"], range(261, 266), [150], ["EXIT55", "EXIT119"], "stall_repeat")

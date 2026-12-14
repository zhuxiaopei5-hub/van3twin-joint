"""Remove only the burst-triggered single-block limit, preserving the risk gate."""

from metrics import ABL, CASES, CHECK, gate, preflight, study
from trial import trial


def run():
    repeat, confirm = preflight()
    gate(repeat, candidate=ABL)
    trial(CASES, CHECK, [ABL], "ablation_check")
    try:
        gate(confirm + study("ablation_check", CHECK, CASES, [ABL]), focus=True, candidate=ABL)
    except ValueError as exc:
        print("Focus-only control did not qualify", exc)
        return
    print("Focus-only control qualified")


if __name__ == "__main__":
    run()

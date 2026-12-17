import sys
from statistics import mean

from channels import ready
from experiment import batch
from joint import cases
from study import DEV, FOCUS, OUT

CHOICE = "LINK63"
CHECK = list(range(171, 181))
FULL = list(range(181, 186))


def compare(rows, seeds):
    def score(k):
        a = [x for x in rows if x["method"] == k]
        assert [x["run"] for x in a] == seeds and all(x["case"] == "R3_turn1" for x in a)
        v = [
            mean(x[f] for x in a) for f in ("turn_decoded", "decoded_pct", "repair_tx", "complete")
        ]
        print(k, v, flush=True)
        return v

    n = score(CHOICE)
    for k in ("RSSI", "GUARD"):
        b = score(k)
        if not (n[0] > b[0] and n[1] > b[1] and n[2] < b[2] and n[3] >= b[3]):
            raise ValueError(("R3 gate failed", k, n, b))


def execute():
    for seeds, name in [(DEV, "dev"), (CHECK, "confirm")]:
        rows = batch(FOCUS, seeds, ["GUARD", "RSSI", CHOICE], name, output=OUT, extended=True)
        compare(rows, seeds)
    print("R3 PASS", flush=True)
    if "all" in sys.argv:
        labels = [x["label"] for x in cases(ready())]
        batch(
            labels,
            FULL,
            ["GUARD", "RSSI", "DIST", "EKF", CHOICE],
            "full",
            output=OUT,
            extended=True,
        )


if __name__ == "__main__":
    execute()

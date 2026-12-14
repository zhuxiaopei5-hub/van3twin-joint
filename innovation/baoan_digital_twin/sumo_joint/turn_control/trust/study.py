import statistics
from pathlib import Path

from experiment import batch

OUT = Path(__file__).resolve().parent / "results"
DEV = list(range(161, 166))
FOCUS = ["R3_turn1"]


def pilot():
    methods = ["RSSI", "GUARD", "LINK15", "LINK31", "LINK63", "LINK95", "LINK127"]
    rows = batch(FOCUS, DEV, methods, "pilot", output=OUT)
    for k in methods:
        g = [r for r in rows if r["method"] == k]
        print(
            k,
            *[
                round(statistics.mean(r[x] for r in g), 3)
                for x in ("turn_decoded", "decoded_pct", "repair_frames", "switches", "sent_bytes")
            ],
        )


if __name__ == "__main__":
    pilot()

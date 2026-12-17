"""Reconcile the old episode and the earlier repair burst from the original trial."""

from pathlib import Path
from statistics import mean

from continuous.stream_audit import load
from summary import save
from turn_build import ROOT, sha

HERE = Path(__file__).resolve().parent
OUT = HERE / "results"


def main():
    data = load(HERE.parent / "service/results", "follow.csv")
    phases = []
    for row in data:
        if row["arm"] == "clear":
            continue
        d = (
            ROOT
            / row["binary"][:16]
            / row["period_ms"]
            / row["run"]
            / row["case"]
            / row["arm"]
            / row["method"]
        )
        assert sha(d / "packets.csv") == row["packet_sha256"]
        packets = load(d, "packets.csv")
        for key, l, h in [
            ("mid", 20, 26),
            ("weak", 26, 32),
            ("cue", 33.46, 34.46),
            ("release", 33.46, 36.46),
        ]:
            events = [r for r in packets if l <= float(r["time_s"]) < h]
            phases.append(
                {
                    "method": row["method"],
                    "arm": row["arm"],
                    "period_ms": row["period_ms"],
                    "run": row["run"],
                    "phase": key,
                    "decoded_blocks": sum(e["event"] == "DECODE_DONE" for e in events),
                    "requested_repair": sum(
                        int(e["bitmap"])
                        for e in events
                        if e["event"] == "WIRE_TX" and e["kind"] == "8"
                    ),
                    "first4": row["first_ap4"],
                    "polls4": row["crossing_polled"],
                    "granted_in_cue": row["crossing_blocks"],
                }
            )
    save(OUT / "diagnosis.csv", phases)
    for k in ["mid", "weak", "cue"]:
        for m in ["RSSI", "COST226495"]:
            a = [
                r
                for r in phases
                if r["phase"] == k
                and r["period_ms"] == "150"
                and r["method"] == m
                and r["arm"] == "truck"
            ]
            print(
                k, m, mean(x["requested_repair"] for x in a), mean(x["decoded_blocks"] for x in a)
            )


if __name__ == "__main__":
    main()

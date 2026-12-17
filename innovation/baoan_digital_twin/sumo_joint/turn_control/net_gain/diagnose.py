"""Locate oscillations in the previous 45 m run from logged commands."""

from continuous.stream_audit import load
from summary import save
from turn_build import ROOT, sha
from verify_net import OUT


def main():
    source = OUT.parents[1] / "proactive/results"
    records = []
    for row in load(source, "pass45.csv"):
        if row["arm"] not in ["joint", "rssi", "control"]:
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
        events = [
            r
            for r in load(d, "packets.csv")
            if r["event"] == "WIRE_TX" and int(r["target"])
        ]
        sequence = []
        for r in events:
            station = int(r["target"])
            if not sequence or sequence[-1][0] != station:
                sequence.append((station, float(r["time_s"])))
        assert len(sequence) - 1 == int(row["switches"])
        for lo, hi in [(15, 20), (20, 25), (25, 30), (30, 35), (35, 40)]:
            changes = [(i, t) for i, t in sequence[1:] if lo <= t < hi]
            phase = [
                r for r in events if lo <= float(r["time_s"]) < hi and r["kind"] == "8"
            ]
            records.append(
                {
                    "run": row["run"],
                    "period_ms": row["period_ms"],
                    "arm": row["arm"],
                    "start": lo,
                    "end": hi,
                    "changes": len(changes),
                    "targets": " ".join(f"{i}@{t:.3f}" for i, t in changes),
                    "repair_requested": sum(int(r["bitmap"]) for r in phase),
                    "ap4_requested": sum(
                        int(r["bitmap"]) for r in phase if r["target"] == "4"
                    ),
                }
            )
    save(OUT / "diagnosis.csv", records)


if __name__ == "__main__":
    main()

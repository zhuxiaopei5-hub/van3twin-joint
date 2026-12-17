"""Trace the original left-turn losses and check the added PC5 request bit."""

import csv
import itertools
from collections import defaultdict

from analyze import read
from experiment import FOCUS, OUT
from joint import RUNS
from summary import save
from turn_build import BIN, ROOT, sha


def data(p):
    with p.open() as f:
        return list(csv.DictReader(f))


def main():
    diag = []
    moments = []
    for label in FOCUS:
        for method in ["EKF", "RSSI"]:
            d = RUNS / "141" / label / method
            decisions = data(d / "decisions.csv")
            packets = data(d / "packets.csv")
            arrivals = [
                float(r["time_s"]) for r in packets if r["event"] == "PC5_RX" and r["kind"] == "3"
            ]
            gap, a, b = max((b - a, a, b) for a, b in itertools.pairwise(arrivals))
            for t in [10.36, 11.56, 13.96, 14.36, 15.16]:
                r = next(x for x in decisions if float(x["t"]) == t)
                moments.append(
                    {
                        "case": label,
                        "method": method,
                        "run": 141,
                        "t": t,
                        "node": r["site"],
                        "rssi_dbm": r["rssi"] if int(r["site"]) else "",
                        "probe_s": r["probe_time"] if int(r["site"]) else "",
                        "longest_gap_s": round(gap, 4),
                        "from_s": round(a, 4),
                        "until_s": round(b, 4),
                    }
                )
    save(OUT / "diagnosis.csv", moments)
    for row in read("full"):
        if row["method"] != "GUARD":
            continue
        d = ROOT / sha(BIN)[:16] / row["run"] / row["case"] / "GUARD"
        log = data(d / "turn.csv")
        decisions = data(d / "decisions.csv")
        packets = data(d / "packets.csv")
        assert len(log) == len(decisions) == int(row["decisions"])
        sent = {int(r["seq"]): r for r in packets if r["event"] == "PC5_TX" and r["kind"] == "3"}
        active = []
        prepoll = 0
        lead_select = 0
        for x, r in zip(log, decisions):
            seq = int(r["seq"])
            flag = int(x["active"])
            if seq in sent:
                assert ((int(sent[seq]["bitmap"]) >> 17) & 1) == flag and int(
                    sent[seq]["packet_bytes"]
                ) == 32
            if flag:
                active.append(float(x["t"]))
                lead, site = int(x["lead"]), int(x["site"])
                if seq in sent and lead != site and (int(r["poll_bits"]) & (1 << (lead - 2))):
                    prepoll += 1
                if site == lead and int(x["reference"]) != site:
                    lead_select += 1
        batches = defaultdict(list)
        for p in packets:
            if p["event"] == "WIRE_TX" and int(p["target"]):
                batches[int(p["seq"])].append(p)
        mixed = 0
        for seq, events in batches.items():
            if len({r["kind"] for r in events}) == 2:
                assert (int(sent[seq]["bitmap"]) >> 17) & 1
                assert events[-1]["kind"] == "5" and int(events[-1]["bitmap"]) <= 1800
                assert 0 < sum(int(r["bitmap"]) for r in events[:-1]) < 320
                mixed += 1
        diag.append(
            {
                "case": row["case"],
                "run": row["run"],
                "first_active_s": active[0] if active else "",
                "active_ticks": len(active),
                "candidate_polls": prepoll,
                "lead_overrides": lead_select,
                "mixed_reports": mixed,
                "turn_sha256": sha(d / "turn.csv"),
            }
        )
    save(OUT / "activation.csv", diag)
    print("Checked decision, PC5 flag and combined grants:", len(diag))


if __name__ == "__main__":
    main()

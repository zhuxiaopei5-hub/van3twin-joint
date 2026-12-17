"""Reconstruct the R3 timeline and audit every active trust decision against received probes."""

import csv
from collections import defaultdict
from statistics import mean

from study import OUT
from summary import save
from turn_build import ROOT
from validate import sha


def read(path):
    with path.open() as f:
        return list(csv.DictReader(f))


def folder(r):
    return ROOT / r["binary"][:16] / r["run"] / r["case"] / r["method"]


def check(r):
    d = folder(r)
    events = read(d / "packets.csv")
    assert sha(d / "packets.csv") == r["packet_sha256"]
    probes = {(p["src"], round(float(p["time_s"]), 7)) for p in events if p["event"] == "PROBE_RX"}
    turns = {float(p["t"]): p for p in read(d / "turn.csv") if int(p["active"])}
    data = read(d / "links.csv")
    assert set(turns) == {float(p["t"]) for p in data} and len(turns) == len(data)
    rejected = discount = short = 0
    for row in data:
        t = float(row["t"])
        lead = row["lead"]
        site = row["site"]
        power = {}
        for n in "23456":
            when = float(row["time" + n])
            assert when <= t
            if when >= 0:
                assert (n, round(when, 7)) in probes
            if t - when <= 0.18 and float(row["dbm" + n]) > -85:
                power[n] = float(row["dbm" + n])
        best = max(power, key=power.get) if power else "0"
        assert best == row["strongest"] and site == turns[t]["site"]
        support = 0
        if best != "0" and t - float(row["time" + lead]) <= 0.18:
            support = max(0, min(1, 1 - (power[best] - float(row["dbm" + lead])) / 2))
        prior = float(row["prior"])
        weight = float(row["weight"])
        assert abs(prior * support - weight) < 1e-7 and 0 <= weight <= prior <= 1
        if site != "0":
            assert t - float(row["time" + site]) < 0.35 and float(row["dbm" + site]) > -85
        discount += int(weight < prior - 0.00001)
        rejected += int(prior >= 0.5 and weight == 0)
        short += int(row["proposal"] == "1" and site != "0")
    return {
        "case": r["case"],
        "run": r["run"],
        "active": len(data),
        "discounted": discount,
        "veto_high_prior": rejected,
        "short_grants_requested": short,
        "sha256": sha(d / "links.csv"),
    }


def diagnose(rows):
    groups = defaultdict(list)
    timeline = []
    for row in rows:
        d = folder(row)
        events = read(d / "packets.csv")
        assert sha(d / "packets.csv") == row["packet_sha256"]
        for lo, hi in [(3.16, 9.2), (9.2, 12.2), (12.2, 14.3), (14.3, 22.5)]:
            fragment = [p for p in events if lo <= float(p["time_s"]) < hi]
            frames = sum(
                min(600, 65536 - int(p["chunk"])) for p in fragment if p["event"] == "DECODE_DONE"
            )
            repair = sum(
                int(p["bitmap"])
                for p in fragment
                if p["event"] == "WIRE_TX" and p["kind"] == "8" and int(p["target"])
            )
            groups[(row["method"], lo, hi)].append((frames, repair))
        if row["run"] == "161":
            link = {p["t"]: p for p in read(d / "links.csv")} if row["method"] == "LINK63" else {}
            for p in read(d / "decisions.csv"):
                t = p["t"]
                x = link.get(t, {})
                if 12.2 <= float(t) < 14.3:
                    timeline.append(
                        {
                            "method": row["method"],
                            "t": t,
                            "site": p["site"],
                            "dbm": p["rssi"],
                            "prior": x.get("prior", ""),
                            "weight": x.get("weight", ""),
                            "dbm4": x.get("dbm4", ""),
                            "dbm5": x.get("dbm5", ""),
                            "proposal": p["blocks"],
                        }
                    )
    save(OUT / "r3_timeline.csv", timeline)
    save(
        OUT / "r3_phases.csv",
        [
            {
                "method": k,
                "start_s": a,
                "end_s": b,
                "decoded": mean(x for x, _ in v),
                "repair_requested": mean(y for _, y in v),
            }
            for (k, a, b), v in groups.items()
        ],
    )


def main():
    dev = read(OUT / "dev.csv")
    diagnose(dev)
    rows = dev + read(OUT / "confirm.csv")
    if (OUT / "full.csv").exists():
        rows += read(OUT / "full.csv")
    checked = [check(r) for r in rows if r["method"] == "LINK63"]
    print(
        "Audited", len(checked), "runs and", sum(r["active"] for r in checked), "active decisions"
    )
    save(OUT / "trust_audit.csv", checked)


if __name__ == "__main__":
    main()

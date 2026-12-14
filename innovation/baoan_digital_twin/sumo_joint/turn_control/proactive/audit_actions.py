"""Cross-check the transmitted schedule and diagnose exposure to newly blocked paths."""

import hashlib

from channels import sha
from continuous.stream_audit import load
from report_match import OUT, SCENES, read
from summary import save
from turn_build import ROOT


def fingerprint(rows):
    return hashlib.sha256(repr(rows).encode()).hexdigest()


def scan(label):
    links = read(label + "_links")
    links_by_time = {(round(float(x["t"]) * 10), x["node"]): int(x["blocked"]) for x in links}
    onset = {}
    for x in links:
        if x["node"] != "1" and x["blocked"] == "1":
            onset.setdefault(x["node"], float(x["t"]))
    data = read(label) + read(label + "_ablate")
    result = []
    schedules = {}
    for r in data:
        p, s, a = r["period_ms"], r["run"], r["arm"]
        d = ROOT / r["binary"][:16] / p / s / r["case"] / a / r["method"]
        assert (
            sha(d / "packets.csv") == r["packet_sha256"]
            and sha(d / "common.txt") == r["observations"]
        )
        assert sha(d / "action.csv") == r["actions"]
        packets = load(d, "packets.csv")
        probes = [
            (x["time_s"], x["src"], x["packet_bytes"]) for x in packets if x["event"] == "PROBE_TX"
        ]
        reports = [
            (x["time_s"], x["src"], x["packet_bytes"]) for x in packets if x["event"] == "PC5_TX"
        ]
        assert len(probes) == int(r["probes"]) and len(reports) == int(r["pc5_tx"])
        same = fingerprint(probes + reports)
        assert schedules.setdefault((p, s), same) == same
        grants = [
            x for x in packets if x["event"] == "WIRE_TX" and int(x["target"]) and x["kind"] == "5"
        ]
        crossing = 0
        pending = 0
        blocked = 0
        for x in grants:
            n = x["target"]
            t = float(x["time_s"])
            span = int(x["bitmap"]) // 600 * 610 * 0.000243734286969
            if n in onset and t < onset[n] <= t + 0.012 + span:
                crossing += 1
                pending += max(0.0, span - max(0.0, onset[n] - t - 0.012))
            if links_by_time.get((int(t * 10), n), False):
                blocked += 1
        result.append(
            {
                "scene": label,
                "period_ms": p,
                "run": s,
                "arm": a,
                "schedule_sha256": same,
                "probes": len(probes),
                "pc5": len(reports),
                "wire_grants": len(grants),
                "grants_during_block": blocked,
                "estimated_crossings": crossing,
                "estimated_exposed_ms": round(1000 * pending, 3),
            }
        )
    return result


def main():
    rows = []
    for label in SCENES:
        rows.extend(scan(label))
    save(OUT / "exposure.csv", rows)


if __name__ == "__main__":
    main()

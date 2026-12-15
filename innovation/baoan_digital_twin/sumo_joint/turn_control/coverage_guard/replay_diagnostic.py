"""Paired postmortem of the original failed R4 runs, excluded from the gate."""

import sys
from statistics import mean

from verify_coverage import export, validated


def check(write=False):
    old = {
        (r["period_ms"], r["run"], r["arm"]): r
        for r in validated("rejected")
        if r["case"] == "R4"
    }
    rows = []
    for r in validated("diagnostic"):
        p, s, a = r["period_ms"], r["run"], r["arm"]
        prev = old[p, s, a]
        for k in (
            "channel",
            "motion",
            "intent",
            "mobility",
            "cue",
            "poll_budget",
            "probes",
            "pc5_tx",
            "limit_bytes",
            "deadline_s",
            "observations",
            "schedule",
        ):
            assert prev[k] == r[k], (p, s, a, k)
        if a == "control":
            for k in (
                "packet_sha256",
                "repair_tx",
                "decoded",
                "sent_bytes",
                "max_gap_s",
                "sites",
            ):
                assert prev[k] == r[k], (p, s, a, k)
            continue
        q = {"period_ms": p, "run": s}
        for k in (
            "critical_gap_s",
            "goodput_mbps",
            "non_payload",
            "repair_tx",
            "critical_blocks",
        ):
            q["before_" + k] = prev[k]
            q["after_" + k] = r[k]
            q["delta_" + k] = round(float(r[k]) - float(prev[k]), 6)
        rows.append(q)
    export("diagnostic_pairs", rows, write)
    for p in ("150", "200"):
        subset = [r for r in rows if r["period_ms"] == p]
        print(
            "R4 replay",
            p,
            *[
                round(mean(float(r[k]) for r in subset), 4)
                for k in (
                    "before_critical_gap_s",
                    "after_critical_gap_s",
                    "delta_goodput_mbps",
                    "delta_non_payload",
                    "delta_critical_blocks",
                )
            ],
        )


if __name__ == "__main__":
    check("--write" in sys.argv)

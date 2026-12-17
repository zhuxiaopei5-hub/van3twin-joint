"""Paired intervention on the no-end radio, holding the queue policy fixed."""

import sys
from statistics import mean

from verify_due import key
from verify_horizon import export, matched, read

FIELDS = (
    "goodput_mbps",
    "repair_tx",
    "switches",
    "max_gap_s",
    "ontime_pct",
    "p95_ms",
    "sent_bytes",
)
COMMON = (
    "observations",
    "probes",
    "pc5_tx",
    "channel",
    "intent",
    "motion",
    "mobility",
    "schedule",
    "limit_bytes",
    "deadline_s",
    "generated",
    "eligible",
)


def run(write=False):
    a, b = ({(key(r), r["arm"]): r for r in matched(q)} for q in ["cross", "target2"])
    assert a.keys() == b.keys()
    for (k, arm), x in a.items():
        y = b[k, arm]
        assert x["binary"] != y["binary"] and all(x[t] == y[t] for t in COMMON)
        if arm in ("control", "loss", "capacity"):
            assert all(
                x[t] == y[t] for t in (*FIELDS, "admission", "wire", "decode_clock")
            )
    diff = []
    for (k, m), x in a.items():
        if m != "blind":
            continue
        y = b[k, m]
        diff.append(
            {
                "case": k[0],
                "period_ms": k[1],
                "run": k[2],
                **{f: round(float(y[f]) - float(x[f]), 6) for f in FIELDS},
            }
        )
    export("radio_delta", diff, write)
    out = []
    for p in ("150", "200"):
        for c in ("R4", "R6", "all"):
            group = [x for x in diff if x["period_ms"] == p and c in ("all", x["case"])]
            out.append(
                {
                    "period_ms": p,
                    "case": c,
                    "n": len(group),
                    **{f: round(mean(x[f] for x in group), 6) for f in FIELDS},
                }
            )
    export("radio_means", out, write)
    # Determine how much of the R6 deficit is in deadlines near the actual cutoff.
    for phase in ("focus", "focus2"):
        rows = matched(phase)
        idx = {(key(x), x["arm"]): x for x in rows}
        out = []
        for x in read(phase + "_replay"):
            rev = "v1" if phase == "focus" else "v2"
            if (x["radio"], x["queue"]) not in [
                ("capacity", "capacity"),
                ("blind", rev),
            ]:
                continue
            arm = "capacity" if x["queue"] == "capacity" else "horizon"
            live = idx[key(x), arm]
            assert live["ontime"] == x["ontime"]
            out.append(
                {
                    **{
                        k: x[k]
                        for k in [
                            "case",
                            "period_ms",
                            "run",
                            "eligible",
                            "ontime",
                            "last5",
                            "worst_ms",
                        ]
                    },
                    "arm": arm,
                    "earlier": int(x["ontime"]) - int(x["last5"]),
                    "cut_source": live["cut_source"],
                    "cut_extra": live["cut_extra"],
                    "cut_repairs": int(live["repair_frames"]) - int(live["repair_tx"]),
                }
            )
        assert len(out) == 2 * len({key(x) for x in rows})
        export(phase + "_boundary", out, write)
    print("Paired radio intervention verified")


if __name__ == "__main__":
    run("--write" in sys.argv)

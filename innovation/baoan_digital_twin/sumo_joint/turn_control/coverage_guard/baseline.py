"""Measure the feasible queue before weak coverage in the previous held-out runs."""

import csv
from pathlib import Path
from statistics import mean

from plan import OUT
from summary import save
from turn_build import ROOT


def table(path):
    with path.open() as f:
        return list(csv.DictReader(f))


def run():
    previous = Path(__file__).resolve().parents[1] / "urgent/results"
    rows = []
    for x in table(previous / "routes.csv"):
        case = x["case"]
        if x["arm"] != "extended" or case not in ("R3", "R4"):
            continue
        d = (
            ROOT
            / x["binary"][:16]
            / x["period_ms"]
            / x["run"]
            / case
            / x["arm"]
            / x["method"]
        )
        p = int(x["period_ms"])
        cut, end = (44, 47) if case == "R3" else (66, 71.6)
        issued = [r for r in table(d / "admission.csv") if float(r["time_s"]) < cut]
        released = 1 + int((cut * 1000 - 3160 - 1) // p)
        queued = set(range(released)) - {int(r["source"]) for r in issued}
        assert len(queued) == released - len(issued)
        timely = sum(3160 + i * p + 1000 > cut * 1000 for i in queued)
        events = table(d / "packets.csv")
        blocks = [
            float(e["time_s"])
            for e in events
            if e["event"] == "DECODE_DONE"
            and float(e["time_s"]) <= float(x["deadline_s"])
        ]
        obs = [r for r in table(d / "decisions.csv") if cut <= float(r["t"]) < end]
        rows.append(
            {
                "case": case,
                "period_ms": p,
                "run": x["run"],
                "cut_s": cut,
                "released": released,
                "issued": len(issued),
                "queued": len(queued),
                "not_expired": timely,
                "pre_blocks": sum(cut - 2 <= t < cut for t in blocks),
                "in_blocks": sum(cut <= t < end for t in blocks),
                "no_site": sum(int(r["site"]) == 0 for r in obs),
                "critical_repair_tx": sum(
                    int(r["repair"])
                    for r in table(d / "service.csv")
                    if cut * 10 <= int(r["tick"]) < end * 10
                ),
            }
        )
    assert len(rows) == 20
    save(OUT / "prior_queues.csv", rows)
    for c in ["R3", "R4"]:
        for p in [150, 200]:
            q = [x for x in rows if x["case"] == c and x["period_ms"] == p]
            print(
                c,
                p,
                *[
                    mean(x[k] for x in q)
                    for k in [
                        "queued",
                        "not_expired",
                        "pre_blocks",
                        "in_blocks",
                        "no_site",
                        "critical_repair_tx",
                    ]
                ],
            )


if __name__ == "__main__":
    run()

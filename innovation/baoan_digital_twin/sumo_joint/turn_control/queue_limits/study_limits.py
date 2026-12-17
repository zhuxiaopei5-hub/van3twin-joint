"""Actual ns-3 transmissions and independent reconstruction at the RSU."""

import os
import sys
from concurrent.futures import ThreadPoolExecutor
from statistics import mean

from continuous.stream_audit import load
from horizon.accounting import no_end
from run_net import run
from run_study import inputs, order
from summary import save
from turn_build import ROOT, sha
from verify_limits import ARMS, OUT, PILOT, ROUTES, SEEDS

EXE = ROOT / "queue_limits/controller"


def replay(r, d, grants, admissions):
    reports = {}
    radio = load(d, "packets.csv")
    for x in radio:
        if x["event"] == "PC5_RX" and x["kind"] == "3":
            reports[x["seq"]] = (float(x["time_s"]), int(x["bitmap"]))
    p = int(r["period_ms"])
    windows = []

    def cap(g, serial, total):
        stamp, word = reports[g["seq"]]
        assert stamp <= float(g["time_s"])
        limit = 1000
        quality = (word >> 24) & 7
        if (
            int(r["mode"]) & 131072
            and not (word >> 22) & 3
            and 1000 < (total - serial) * p <= 4000
        ):
            if quality == 3:
                limit = 2000
            if quality == 7:
                limit = 3000
        windows.append(limit)
        return limit

    # Horizon uses bit 16 of the mode word for the radio intervention.
    # Other families use it for LimitAdvance. The 3 s arrears check below
    # is shared by both families.
    horizon_radio = no_end(r) and int(r["mode"]) & 16
    bounded = bool(int(r["mode"]) & 65536) and not horizon_radio
    src = order(r, d, grants, admissions, advance_limit=cap if bounded else None)
    eligible = (round(float(r["deadline_s"]) * 1000) - 4160) // p + 1
    drift = [(i - j) * p for j, i in enumerate(src)]
    r.update(
        max_ahead_ms=max(drift),
        max_behind_ms=-min(drift),
        two_sec=windows.count(2000),
        three_sec=windows.count(3000),
        over_one=sum(x > 1000 for x in drift),
        unissued_eligible=eligible - sum(i < eligible for i in src),
    )
    behind = 1500 if int(r["mode"]) & (1 << 26) else 1000
    if int(r["mode"]) & (1 << 29):
        behind = 3000
    assert -min(drift) <= behind
    if bounded:
        assert len(windows) == len(src) and all(x <= y for x, y in zip(drift, windows))
    return src


def one(job):
    r = run(job, binary=EXE, arms=ARMS, refill=True, ordering=replay)
    r["mobility"] = sha(job[0][1] / "mobility.csv")
    print(
        "done",
        *(
            r[k]
            for k in [
                "case",
                "run",
                "period_ms",
                "arm",
                "ontime_pct",
                "p95_ms",
                "over_one",
            ]
        ),
        flush=True,
    )
    return r


def batch(name, scenes, seeds):
    cases = inputs(scenes)
    jobs = [
        (x, p, s, a) for x in cases for p in (150, 200) for s in seeds for a in ARMS
    ]
    rows = []
    with ThreadPoolExecutor(int(os.environ.get("JOBS", "12"))) as pool:
        for flag in (True, False):
            rows.extend(
                pool.map(one, [j for j in jobs if (j[-1] == "control") == flag])
            )
    save(OUT / (name + ".csv"), rows)
    for p in (150, 200):
        for a in ARMS:
            z = [r for r in rows if r["period_ms"] == p and r["arm"] == a]
            print(
                p,
                a,
                *(
                    round(mean(r[k] for r in z), 3)
                    for k in ("goodput_mbps", "ontime_pct", "p95_ms", "over_one")
                ),
            )


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Assertions required")
    if sys.argv[1] == "pilot":
        batch("pilot", PILOT, [391])
    elif sys.argv[1] == "routes":
        from verify_limits import gate

        assert gate() == sha(EXE)
        batch("routes", ROUTES, SEEDS)
    else:
        raise ValueError(sys.argv[1])

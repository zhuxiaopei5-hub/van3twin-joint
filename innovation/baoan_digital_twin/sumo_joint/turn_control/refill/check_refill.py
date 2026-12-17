"""Pairing, gate and summary calculations. Only standard Python required."""

import csv
import sys
from pathlib import Path
from statistics import mean

import verify_net as prior

OUT = Path(__file__).resolve().parent / "results"
METHOD = {
    **prior.METHOD,
    **{
        a: ("COST226495", v)
        for a, v in {"batch": 1764, "paced": 5860, "wide": 7908, "safe": 5348}.items()
    },
}
NEW = "wide"
PILOT = ["control", "net", "joint", "batch", "paced", "wide", "safe"]
STEPS = ["net", "batch", "paced", NEW]
VALID = ["control", "net", "joint", "rssi", NEW]
ARMS = ["control", "net", "joint", "rssi", "dist", NEW]
DEV = ["R2_pass45", "R2", "R4"]
CONFIRM = range(371, 374)
TEST = range(381, 386)


def read(name):
    with (OUT / (name + ".csv")).open() as f:
        return list(csv.DictReader(f))


def check(rows, scenes, seeds, arms):
    prior.check(rows, scenes, seeds, arms, METHOD)
    for x in rows:
        assert 0 <= int(x["refills"]) <= int(x["grants"])
        assert (
            0
            <= int(x["tail_blocks"])
            <= int(x["last5_decoded"])
            <= int(x["decoded"]) // 600
        )
        end = float(x["deadline_s"])
        gap = end - float(x["last_decode_s"])
        assert gap >= 0 and abs(gap - float(x["decode_gap_s"])) < 1e-6
        assert (gap < 5) == (int(x["last5_decoded"]) > 0)
        assert (gap < 1) == (int(x["tail_blocks"]) > 0)
        assert int(x["tail_ok"]) == int(float(x["last_tx_s"]) > end - 1)
        if not int(x["mode"]) & 128:
            assert int(x["refills"]) == 0


def gate(candidate=None):
    candidate = candidate or NEW
    rows = read("validation")
    if candidate == "paced":
        rows = [
            r for r in rows + read("ablation") if r["arm"] in VALID[:-1] + [candidate]
        ]
        check(rows, DEV, CONFIRM, VALID[:-1] + [candidate])
    else:
        check(rows, DEV, CONFIRM, VALID)
    for period in [150, 200]:
        samples = [r for r in rows if int(r["period_ms"]) == period]

        def avg(a, field, focus=False, samples=samples):
            return mean(
                float(r[field])
                for r in samples
                if r["arm"] == a and (not focus or r["case"] == "R2_pass45")
            )

        good = "goodput_mbps"
        # Preserve 45 m checks. Assess the extra scheduling benefit on all three cases.
        margin = avg(candidate, good, True) - avg("rssi", good, True)
        assert margin > 0 if period == 150 else margin >= 0, ("45 m", period, margin)
        assert avg(candidate, "switches", True) <= avg("rssi", "switches", True)
        assert avg(candidate, "switches", True) < avg("joint", "switches", True)
        assert avg(candidate, "tail_ok", True) == 1
        assert avg(candidate, good) >= avg("net", good), ("throughput", period)
        if period == 150:
            assert avg(candidate, good) > avg("net", good)
        assert avg(candidate, "switches") < avg("joint", "switches")
        assert avg(candidate, "switches") <= avg("net", "switches") + 0.5, (
            "switches",
            period,
        )
        assert avg(candidate, "repair_tx") <= avg("net", "repair_tx"), (
            "repairs",
            period,
        )
    print("45 m gate and matched three-case checks passed")
    return rows[0]["binary"]


def output(name, rows, write):
    if write:
        with (OUT / (name + ".csv")).open("w") as f:
            writer = csv.DictWriter(f, fieldnames=list(rows[0]), lineterminator="\n")
            writer.writeheader()
            writer.writerows(rows)
    else:
        assert read(name) == [{k: str(v) for k, v in r.items()} for r in rows]


def verify_actions(rows, actions, candidate=NEW):
    mapping = {
        (r["case"], r["period_ms"], r["run"]): r for r in rows if r["arm"] == candidate
    }
    baseline = {
        (r["case"], r["period_ms"], r["run"]): r for r in rows if r["arm"] == "net"
    }
    for entry in actions:
        key = entry["case"], str(entry["period_ms"]), str(entry["run"])
        row = mapping.pop(key)
        base = baseline[key]
        assert (
            entry["actions"] == row["actions"]
            and entry["net_actions"] == base["actions"]
        )
        assert (
            int(entry["decisions_checked"]) == int(row["decisions"])
            and int(entry["different_sites"]) == 0
        )
        assert (
            int(entry["single"]) + int(entry["multi"])
            == int(row["refills"])
            == int(entry["refills"])
        )
        assert float(entry["max_age_ms"]) <= 100.001
        assert (
            int(entry["refills"]) <= int(entry["blocks"]) <= int(row["issued"]) // 600
        )
    assert not mapping


def verify_timing(rows, timing):
    indexed = {
        (r["case"], r["period_ms"], r["run"], r["arm"]): r
        for r in rows
        if r["arm"] in ("net", "joint", NEW)
    }
    for t in timing:
        r = indexed.pop((t["case"], t["period_ms"], t["run"], t["arm"]))
        assert 600 * int(t["issued_blocks"]) == int(r["issued"])
        assert 600 * int(t["decoded"]) == int(r["decoded"])
        assert (
            0
            <= int(t["zero_limit_repair_frames"])
            <= int(t["repairs"])
            == int(r["repair_tx"])
        )
        assert t["grants"] == r["grants"] and t["single"] == r["single"]
        assert 0 <= int(t["zero"]) <= int(r["decisions"])
        assert 0 <= float(t["short_gap_ms"]) <= int(t["short_gaps"]) * 100
        assert 0 <= float(t["long_gap_ms"]) <= float(r["deadline_s"]) * 1000
    assert not indexed


def report(write):
    binary = gate()
    pilot = read("pilot")
    valid = read("validation")
    routes = read("routes")
    check(pilot, DEV, [361], PILOT)
    extra = read("ablation")
    check(valid + extra, DEV, CONFIRM, ["control", "joint", "rssi", *STEPS])
    check(routes, prior.ROADS, TEST, ARMS)
    assert gate("paced") == binary
    sensitivity = read("sensitivity")
    check(routes + sensitivity, prior.ROADS, TEST, [*ARMS, "paced"])
    assert all(x["binary"] == binary for x in pilot + routes)
    geometry = {r["case"]: r for r in prior.read("geometry")}
    for r in valid + routes:
        if r["case"] in geometry:
            g = geometry[r["case"]]
            assert r["channel"] == g["channel"] and r["cue"] == g["cue"]
            assert float(r["deadline_s"]) == float(g["seconds"])
    verify_actions(valid + routes, read("audit"))
    verify_actions(
        valid + extra + routes + sensitivity, read("sensitivity_audit"), "paced"
    )
    verify_timing(routes, read("timing"))
    fields = [
        *prior.FIELDS,
        "refills",
        "decode_gap_s",
        "last5_decoded",
        "last5_reports",
        "last5_probes_rx",
    ]
    for data, cases, arms, prefix in (
        (valid, DEV, VALID, "validation_"),
        (routes, prior.ROADS, ARMS, ""),
        (
            [r for r in routes if r["arm"] == NEW] + sensitivity,
            prior.ROADS,
            ["paced", NEW],
            "sensitivity_",
        ),
        ([x for x in valid + extra if x["arm"] in STEPS], DEV, STEPS, "ablation_"),
    ):
        s, d = prior.aggregate(data, cases, arms, NEW, fields)
        output(prefix + "summary", s, write)
        output(prefix + "paired", d, write)
        for r in s:
            if r["scene"] == "all":
                print(
                    prefix,
                    r["period_ms"],
                    r["arm"],
                    *(
                        r[k]
                        for k in [
                            "goodput_mbps",
                            "switches",
                            "repair_tx",
                            "ontime_pct",
                            "refills",
                        ]
                    ),
                )
    print(
        "Verified",
        len(pilot),
        "pilot,",
        len(valid),
        "validation,",
        len(extra),
        "ablation and",
        len(routes),
        "route simulations plus",
        len(sensitivity),
        "additional comparisons.",
    )


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Assertions required")
    report("--write" in sys.argv)

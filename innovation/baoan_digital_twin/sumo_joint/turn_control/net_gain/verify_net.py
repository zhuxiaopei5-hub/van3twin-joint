"""Recompute the predefined 45 m checks and paired results using standard Python."""

import csv
from pathlib import Path
from statistics import mean

from horizon.accounting import no_end

OUT = Path(__file__).resolve().parent / "results"
ROADS = [f"R{i}" for i in range(1, 7)]
METHOD = {
    "control": ("COST226495", 0),
    "rssi": ("RSSI", 0),
    "dist": ("DIST", 0),
    "joint": ("COST226495", 15),
    "net": ("COST226495", 100),
    "select": ("COST226495", 36),
    "no_geom": ("COST226495", 96),
}
FOCUS = ["control", "rssi", "dist", "joint", "net", "select", "no_geom"]
ROUTE = ["control", "rssi", "dist", "joint", "net", "no_geom"]
SEEDS = range(351, 356)
TEST = range(341, 346)
FIELDS = [
    "goodput_mbps",
    "switches",
    "repair_tx",
    "ontime_pct",
    "p95_ms",
    "sent_bytes",
    "decoded_pct",
    "tail_ok",
    "retransmit_pct",
    "caps",
    "ap4_repairs",
]


def read(name):
    with (OUT / (name + ".csv")).open() as f:
        return list(csv.DictReader(f))


def check(data, scenes, seeds, arms, methods=METHOD, *, periods=(150, 200)):
    todo = {
        (s, p, r, a) for s in scenes for p in periods for r in seeds for a in arms
    }
    paired = {}
    assert len({r["binary"] for r in data}) == 1
    for row in data:
        s, p, r, a = row["case"], int(row["period_ms"]), int(row["run"]), row["arm"]
        todo.remove((s, p, r, a))
        assert (row["method"], int(row["mode"])) == methods[a]
        x = {
            k: float(row[k])
            for k in [
                *FIELDS,
                "decoded",
                "deadline_s",
                "generated",
                "issued",
                "eligible",
                "ontime",
                "limit_bytes",
                "unserved",
                "skipped",
                "decisions",
                "wait_ms",
            ]
        }
        length = round(x["deadline_s"] * 1000) - 3160
        blocks = (length + p - 1) // p
        assert x["decisions"] == (length + 99) // 100 and x["generated"] == blocks * 600
        assert (
            x["limit_bytes"] == blocks * 671 * 2208
            and x["sent_bytes"] <= x["limit_bytes"]
        )
        assert 0 < x["decoded"] <= x["issued"] <= x["generated"]
        assert (
            x["skipped"] == x["wait_ms"] == 0
            and x["unserved"] == blocks - x["issued"] / 600
        )
        extra = int(row["extra_fec"]) if int(row["mode"]) & (1 << 25) else 0
        assert extra >= 0
        truncated = 0
        if no_end(row) and "cut_source" in row:
            from horizon.accounting import validate

            truncated = validate(row)
        assert x["sent_bytes"] == (
            x["issued"] / 600 * 610 + x["repair_tx"] + extra - truncated
        ) * 2208
        assert x["switches"] == row["sites"].count("-")
        assert abs(x["goodput_mbps"] - x["decoded"] * 2176 * 8 / (length * 1000)) < 1e-6
        assert x["eligible"] == (length - 1000) // p + 1 and x["ontime"] <= min(
            x["eligible"], x["decoded"] / 600
        )
        assert abs(x["ontime_pct"] - x["ontime"] * 100 / x["eligible"]) < 1e-6
        for k in (
            "observations",
            "schedule",
            "binary",
            "channel",
            "motion",
            "intent",
            "cue",
            "limit_bytes",
            "probes",
            "pc5_tx",
            "deadline_s",
        ):
            assert row[k] and paired.setdefault((s, p, r, k), row[k]) == row[k], (
                s,
                p,
                r,
                k,
            )
    assert not todo


def require_gate():
    rows = read("validation")
    check(rows, ["R2_pass45"], SEEDS, FOCUS)
    for p in [150, 200]:

        def avg(a, k, p=p):
            return mean(
                float(r[k]) for r in rows if r["arm"] == a and int(r["period_ms"]) == p
            )

        gain = avg("net", "goodput_mbps") - avg("rssi", "goodput_mbps")
        assert gain > 0 if p == 150 else gain >= 0, (p, gain)
        assert avg("net", "switches") <= avg("rssi", "switches")
        assert avg("net", "switches") < avg("joint", "switches")
        assert avg("net", "tail_ok") == 1
    print(
        "45 m passed: high-load throughput gain, no low-load regression, fewer switches than joint and no more than RSSI."
    )
    return rows[0]["binary"]


def aggregate(rows, scenes, arms, candidate="net", fields=FIELDS):
    summary = []
    deltas = []
    for scene in scenes + (["all"] if len(scenes) > 1 else []):
        for p in [150, 200]:
            group = [
                r
                for r in rows
                if int(r["period_ms"]) == p and (scene == "all" or scene == r["case"])
            ]
            index = {}
            for arm in arms:
                subset = [r for r in group if r["arm"] == arm]
                index[arm] = {(r["case"], r["run"]): r for r in subset}
                assert len(index[arm]) == len(subset) > 0
                pooled = (
                    100
                    * sum(int(r["decoded"]) * 2176 for r in subset)
                    / sum(int(r["sent_bytes"]) for r in subset)
                )
                summary.append(
                    dict(
                        scene=scene,
                        period_ms=p,
                        arm=arm,
                        n=len(subset),
                        **{
                            k: round(mean(float(r[k]) for r in subset), 6)
                            for k in fields
                        },
                        payload_efficiency_pct=round(pooled, 6),
                    )
                )
            for arm in arms:
                if arm == candidate:
                    continue
                for k in fields:
                    diff = [
                        round(float(v[k]) - float(index[arm][key][k]), 6)
                        for key, v in index[candidate].items()
                    ]
                    deltas.append(
                        {
                            "scene": scene,
                            "period_ms": p,
                            "arm": candidate,
                            "baseline": arm,
                            "metric": k,
                            "delta": round(mean(diff), 6),
                            "positive": sum(d > 0 for d in diff),
                            "tied": diff.count(0),
                            "negative": sum(d < 0 for d in diff),
                        }
                    )
    return summary, deltas


def output(name, rows, write):
    if write:
        with (OUT / (name + ".csv")).open("w") as f:
            w = csv.DictWriter(f, fieldnames=list(rows[0]), lineterminator="\n")
            w.writeheader()
            w.writerows(rows)
    else:
        assert read(name) == [{k: str(v) for k, v in r.items()} for r in rows], name


def report(write=False):
    import hashlib

    binary = require_gate()
    pilot = read("pilot")
    check(
        pilot,
        ["R2_pass45"],
        range(321, 324),
        ["control", "rssi", "net", "select", "joint"],
    )
    focus = read("validation")
    routes = read("routes")
    check(routes, ROADS, TEST, ROUTE)
    assert all(r["binary"] == binary for r in pilot + routes)
    controls = {
        (x["case"], x["period_ms"], x["run"], x["arm"]): x for x in focus + routes
    }
    expected = {key[:3] for key in controls if key[3] == "net"}
    for row in read("effects"):
        key = row["case"], row["period_ms"], row["run"]
        expected.remove(key)
        new, previous = (controls[(*key, a)] for a in ["net", "no_geom"])
        assert (
            row["net_actions"] == new["actions"]
            and row["other_actions"] == previous["actions"]
        )
        assert row["decisions_checked"] == new["decisions"]
        if int(row["proactive_changes"]):
            assert float(row["min_proactive_margin"]) >= 0
        else:
            assert row["min_proactive_margin"] == ""
        n = int(row["different_decisions"])
        assert 0 <= int(row["used_different_decisions"]) <= n <= int(new["decisions"])
        assert int(row["combined_grants"]) <= int(new["grants"])
        assert (
            max(int(row["different_site_ticks"]), int(row["different_limit_ticks"]))
            <= n
        )
        if n == 0:
            assert int(row["different_new_grants"]) == 0
            assert all(
                new[k] == previous[k]
                for k in ("switches", "goodput_mbps", "repair_tx", "ontime_pct")
            )
    assert not expected
    geometry = read("geometry")
    assert [r["case"] for r in geometry] == ROADS
    for g in geometry:
        key = g["case"]
        raw = OUT / (key + "_traffic.csv")
        assert hashlib.sha256(raw.read_bytes()).hexdigest() == g["traffic"]
        traffic = read(key + "_traffic")
        assert len(traffic) == round(10 * float(g["seconds"])) + 1
        assert all(
            float(r["gap"]) > 0 and abs(float(r["t"]) - j / 10) < 1e-6
            for j, r in enumerate(traffic)
        )
        for r in routes:
            if r["case"] == key:
                assert float(r["deadline_s"]) == float(g["seconds"])
                assert r["channel"] == g["channel"] and r["cue"] == g["cue"]
    a, b = aggregate(focus, ["R2_pass45"], FOCUS)
    c, d = aggregate(routes, ROADS, ROUTE)
    output("summary", a + c, write)
    output("paired", b + d, write)
    print(
        "Verified",
        len(pilot),
        "pilots,",
        len(focus),
        "validation and",
        len(routes),
        "route simulations.",
    )
    for r in a + c:
        if r["scene"] in ("R2_pass45", "all"):
            print(
                *(
                    r[k]
                    for k in [
                        "scene",
                        "period_ms",
                        "arm",
                        "goodput_mbps",
                        "switches",
                        "repair_tx",
                        "ontime_pct",
                    ]
                )
            )


if __name__ == "__main__":
    import sys

    if not __debug__:
        raise RuntimeError("Assertions required")
    report("--write" in sys.argv)

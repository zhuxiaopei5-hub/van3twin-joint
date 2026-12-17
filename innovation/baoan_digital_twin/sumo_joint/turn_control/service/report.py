"""Recompute counts, grouped means and within-run contrasts from portable logs."""

import csv
import sys
from pathlib import Path
from statistics import mean

OUT = Path(__file__).resolve().parent / "results"
BASE = "COST226495"
FIELDS = [
    "goodput_mbps",
    "ontime_pct",
    "decoded_pct",
    "repair_tx",
    "probes",
    "switches",
    "skipped",
    "unserved",
    "p95_ms",
    "tail_s",
    "tail_ok",
    "decode_gap_s",
    "tail_blocks",
    "last5_reports",
    "last5_probes_rx",
    "last5_decoded",
]
ROADS = ["R1", "R2", "R3", "R4", "R5", "R6"]
SEEDS = range(281, 286)
ARMS = ["base", "scan", "pc", "pc_scan", "ap", "both", "age", "both_age"]


def read(name):
    with (OUT / (name + ".csv")).open() as f:
        return list(csv.DictReader(f))


def emit(name, rows, write):
    if write:
        with (OUT / (name + ".csv")).open("w") as f:
            w = csv.DictWriter(f, fieldnames=list(rows[0]), lineterminator="\n")
            w.writeheader()
            w.writerows(rows)
    else:
        assert read(name) == [{k: str(v) for k, v in r.items()} for r in rows], name


def arm(r):
    return r["arm"] if r["method"] == BASE else r["method"]


def check(name, seeds, options):
    data = read(name)
    expected = {
        (c, s, p, m)
        for c, methods in options.items()
        for s in seeds
        for p in (150, 200)
        for m in methods
    }
    assert len({r["binary"] for r in data}) == 1
    for r in data:
        c = r["case"]
        p = int(r["period_ms"])
        s = int(r["run"])
        expected.remove((c, s, p, arm(r)))
        if r["method"] != BASE:
            assert r["arm"] == ("truck" if c == "R2_follow" else "both_age")
        end = float(r["deadline_s"])
        n = (round(end * 1000) - 3160 + p - 1) // p
        assert n * 600 == int(r["generated"]) and int(r["issued"]) % 600 == 0
        assert 0 < int(r["decoded"]) <= int(r["unique"]) <= int(r["issued"]) <= n * 600
        assert int(r["issued"]) // 600 + int(r["skipped"]) + int(r["unserved"]) == n
        assert int(r["wait_ms"]) == (650 if r["arm"] in ("age", "both_age") else 0)
        if not int(r["wait_ms"]):
            assert not int(r["skipped"])
        assert int(r["wide"]) == ("scan" in r["arm"])
        assert (
            int(r["sent_bytes"])
            == 2208 * (int(r["issued"]) // 600 * 610 + int(r["repair_tx"]))
            <= int(r["limit_bytes"])
            == 2208 * 671 * n
        )
        assert (
            abs(float(r["goodput_mbps"]) - int(r["decoded"]) * 2176 * 8 / 1e6 / (end - 3.16)) < 1e-6
        )
        assert int(r["eligible"]) == (round(1000 * end) - 4160) // p + 1
        assert 0 <= int(r["ontime"]) <= min(int(r["eligible"]), int(r["decoded"]) // 600)
        assert abs(100 * int(r["ontime"]) / int(r["eligible"]) - float(r["ontime_pct"])) < 1e-6
        assert abs(100 * int(r["decoded"]) / (600 * n) - float(r["decoded_pct"])) < 1e-6
        assert int(r["tail_ok"]) == (float(r["last_tx_s"]) > end - 1)
        assert abs(float(r["last_tx_s"]) + float(r["tail_s"]) - end) < 1e-6
        assert abs(float(r["last_decode_s"]) + float(r["decode_gap_s"]) - end) < 1e-6
        assert (int(r["tail_blocks"]) > 0) == (float(r["last_decode_s"]) > end - 1)
        assert 0 <= int(r["tail_blocks"]) <= int(r["last5_decoded"])
        if arm(r) == "forecast":
            assert int(r["crossing_max"]) <= 2
    assert not expected
    if "follow" not in name:
        expected = {
            (r["case"], r["period_ms"], r["run"], r["method"], r["arm"], i + 1)
            for r in data
            for i in range([1, 0, 1, 2, 1, 2][ROADS.index(r["case"])])
        }
        for x in read(name + "_turns"):
            expected.remove(
                (x["case"], x["period_ms"], x["run"], x["method"], x["arm"], int(x["turn"]))
            )
            assert int(x["decoded"]) > 0 and int(x["source_tx"]) > 0
        assert not expected
    return data


def aggregate(name, data, comparisons, summary, pairs):
    for p in ("200", "150"):
        sets = {}
        for r in data:
            if r["period_ms"] == p:
                sets.setdefault(arm(r), {})[r["case"], r["run"]] = r
        for a, group in sets.items():
            rows = list(group.values())
            summary.append(
                dict(
                    study=name,
                    period_ms=p,
                    variant=a,
                    n=len(group),
                    tail_decoded_runs=sum(int(r["tail_blocks"]) > 0 for r in rows),
                    **{k: round(mean(float(x[k]) for x in rows), 6) for k in FIELDS},
                )
            )
        for a, b in comparisons:
            assert sets[a].keys() == sets[b].keys()
            if (a, b) in [
                ("age", "base"),
                ("both_age", "both"),
                ("forecast", "truck"),
                ("both_age", "RSSI"),
                ("both_age", "DIST"),
            ]:
                assert all(sets[a][i]["channel"] == sets[b][i]["channel"] for i in sets[a])
            for k in FIELDS:
                ds = [float(sets[a][i][k]) - float(sets[b][i][k]) for i in sets[a]]
                pairs.append(
                    {
                        "study": name,
                        "period_ms": p,
                        "variant": a,
                        "control": b,
                        "field": k,
                        "delta": round(mean(ds), 6),
                        "positive": sum(d > 0 for d in ds),
                        "equal": ds.count(0),
                        "negative": sum(d < 0 for d in ds),
                    }
                )


def main(write):
    if not __debug__:
        raise RuntimeError("Assertions required")
    check("pilot", [271], {"R3": ["base", "age"], "R5": ARMS})
    r5 = check("r5", SEEDS, {"R5": ARMS + ["DIST", "RSSI"]})
    roads = check("routes", SEEDS, {r: ["base", "age"] for r in ROADS})
    assert [x for x in r5 if arm(x) in ("base", "age")] == [x for x in roads if x["case"] == "R5"]
    opts = {"R2_follow": ["clear", "truck", "forecast", "RSSI"]}
    check("follow_pilot", [290], opts)
    follow = check("follow", range(291, 296), opts)
    samples = read("moving")
    frames = {(float(x["t"]), int(x["node"])): x for x in samples}
    assert len(frames) == len(samples) == 506 * 6
    assert set(frames) == {(i / 10, j) for i in range(506) for j in range(1, 7)}
    assert all(int(x["band"]) == (x["node"] == "1") for x in samples)
    old = OUT.parents[1] / "continuous/blockage/channels.csv"
    discrepancies = []
    with old.open() as f:
        for x in csv.DictReader(f):
            r = frames[float(x["t"]), int(x["ap"])]
            for before, after in [("static", "clear"), ("dynamic", "truck")]:
                assert x[before + "_los"] == r[after + "_los"]
                delta = abs(float(x[before + "_db"] or -300) - float(r[after + "_db"]))
                assert delta < 0.01
                if delta >= 0.001:
                    discrepancies.append(
                        {
                            "t": x["t"],
                            "node": x["ap"],
                            "scene": before,
                            "delta_db": str(round(delta, 6)),
                        }
                    )
    assert read("rt_check") == discrepancies
    site = read("site8")
    assert len(site) == 660 and all(
        float(x["t"]) == j / 10 and int(x["remote"]) == (float(x["y"]) >= 160.3)
        for j, x in enumerate(site)
    )
    for x in follow:
        if arm(x) == "forecast":
            assert x["crossing_polled"] == x["crossing_decisions"]
    cues = read("cues")
    assert all(
        0 <= float(c["decision"]) - float(c["observed"]) < 0.101
        and int(c["current"]) ^ int(c["predicted"]) == int(c["crossing"])
        for c in cues
    )
    assert all(
        int(x["crossing_decisions"]) == sum(bool(int(c["crossing"])) for c in cues) for x in follow
    )
    summary = []
    pairs = []
    aggregate(
        "layout",
        r5,
        [(x, "base") for x in ARMS[1:6]] + [("both_age", x) for x in ("both", "DIST", "RSSI")],
        summary,
        pairs,
    )
    for group in ["routes", *ROADS]:
        aggregate(
            group,
            [r for r in roads if group == "routes" or r["case"] == group],
            [("age", "base")],
            summary,
            pairs,
        )
    aggregate(
        "follow",
        follow,
        [("truck", "clear"), ("forecast", "truck"), ("forecast", "RSSI")],
        summary,
        pairs,
    )
    emit("summary", summary, write)
    emit("paired", pairs, write)
    print("Verified 200 unique main route/layout runs, 40 following runs and 28 pilots")
    for r in summary:
        if r["study"] in ["routes", "follow"]:
            print(*list(r.values())[:10])


if __name__ == "__main__":
    main("--write" in sys.argv)

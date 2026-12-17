"""Offline verification: shared sensor streams, costs and within-seed deltas."""

import csv
import sys
from pathlib import Path
from statistics import mean

OUT = Path(__file__).resolve().parent / "results"
SCENES = ["truck", "pass45", "pass70"]
CORE = ["control", "rssi", "dist", "radio", "joint", "actual"]
EXTRA = ["persist", "live_rssi", "live_dist", "live_radio"]
FIELDS = [
    "goodput_mbps",
    "ontime_pct",
    "decoded_pct",
    "repair_tx",
    "retransmit_pct",
    "switches",
    "sent_bytes",
    "probes",
    "p95_ms",
    "mid_decoded",
    "mid_repairs",
    "onset_caps",
    "onset_grants",
    "tail_blocks",
]
PAIRS = {
    "joint": ["rssi", "dist", "control", "radio", "persist"],
    "actual": ["live_rssi", "live_dist", "control", "live_radio"],
}


def read(name):
    with (OUT / (name + ".csv")).open() as f:
        return list(csv.DictReader(f))


def output(name, data, write):
    if write:
        with (OUT / (name + ".csv")).open("w") as f:
            w = csv.DictWriter(f, fieldnames=list(data[0]), lineterminator="\n")
            w.writeheader()
            w.writerows(data)
    else:
        assert read(name) == [{k: str(v) for k, v in r.items()} for r in data], name


def check(scene, pilot=False):
    rows = read(scene + ("_pilot" if pilot else ""))
    arms = CORE
    if not pilot:
        rows += read(scene + "_ablate")
        arms = arms + EXTRA
    expected = {
        (p, s, a) for p in [150, 200] for s in ([302] if pilot else range(311, 316)) for a in arms
    }
    groups = {}
    for r in rows:
        p = int(r["period_ms"])
        s = int(r["run"])
        a = r["arm"]
        expected.remove((p, s, a))
        groups.setdefault((p, s), {})[a] = r
        assert r["case"] == "R2_" + scene and r["decisions"] == "474" and r["deadline_s"] == "50.5"
        assert r["method"] == (
            "DIST" if a.endswith("dist") else "RSSI" if a.endswith("rssi") else "COST226495"
        )
        assert int(r["mode"]) == (
            15 if a in ("joint", "actual", "persist") else 11 if a.endswith("radio") else 0
        )
        assert int(r["live"]) == (a.startswith("live_") or a == "actual")
        n = (50500 - 3160 + p - 1) // p
        assert int(r["generated"]) == n * 600 and int(r["limit_bytes"]) == n * 671 * 2208
        assert 0 < int(r["decoded"]) <= int(r["unique"]) <= int(r["issued"]) <= 600 * n
        assert (
            int(r["sent_bytes"])
            == 2208 * (int(r["issued"]) // 600 * 610 + int(r["repair_tx"]))
            <= int(r["limit_bytes"])
        )
        assert int(r["skipped"]) == int(r["wait_ms"]) == 0
        assert int(r["unserved"]) == n - int(r["issued"]) // 600
        assert int(r["eligible"]) == (50500 - 4160) // p + 1
        assert int(r["ontime"]) <= min(int(r["eligible"]), int(r["decoded"]) // 600)
        assert abs(float(r["goodput_mbps"]) - int(r["decoded"]) * 2176 * 8 / 47.34e6) < 1e-6
        assert abs(float(r["ontime_pct"]) - int(r["ontime"]) * 100 / int(r["eligible"])) < 1e-6
        assert abs(float(r["decoded_pct"]) - int(r["decoded"]) * 100 / (n * 600)) < 1e-6
        assert int(r["tail_ok"]) == (float(r["last_tx_s"]) > 49.5)
        assert bool(int(r["tail_blocks"])) == (float(r["last_decode_s"]) > 49.5)
        assert int(r["switches"]) == r["sites"].count("-")
        if pilot:
            assert int(r["tail_ok"])
    assert not expected
    for group in groups.values():
        for k in [
            "channel",
            "motion",
            "intent",
            "binary",
            "probes",
            "pc5_tx",
            "limit_bytes",
            "generated",
            "eligible",
        ]:
            assert len({r[k] for r in group.values()}) == 1, (scene, k)
        assert len({r["observations"] for r in group.values() if r["live"] == "0"}) == 1
        assert len({r["cue"] for r in group.values() if r["arm"] != "persist"}) == 1
    return rows


def aggregate(scene, rows, summary, pairs):
    for p in [200, 150]:
        index = {}
        for a in CORE + EXTRA:
            sub = [r for r in rows if r["arm"] == a and int(r["period_ms"]) == p]
            index[a] = {(r["case"], r["run"]): r for r in sub}
            assert len(index[a]) == len(sub)
            summary.append(
                dict(
                    scene=scene,
                    period_ms=p,
                    arm=a,
                    n=len(sub),
                    **{k: round(mean(float(x[k]) for x in sub), 6) for k in FIELDS},
                )
            )
        for a, controls in PAIRS.items():
            for b in controls:
                assert index[a].keys() == index[b].keys()
                for field in FIELDS:
                    ds = [float(x[field]) - float(index[b][k][field]) for k, x in index[a].items()]
                    pairs.append(
                        {
                            "scene": scene,
                            "period_ms": p,
                            "arm": a,
                            "control": b,
                            "metric": field,
                            "delta": round(mean(ds), 6),
                            "positive": sum(v > 0 for v in ds),
                            "tied": ds.count(0),
                            "negative": sum(v < 0 for v in ds),
                        }
                    )


def main(write):
    if not __debug__:
        raise RuntimeError("Assertions required")
    full = []
    summary = []
    pairs = []
    for scene in SCENES:
        check(scene, True)
        rows = check(scene)
        aggregate(scene, rows, summary, pairs)
        full += rows
        links = read(scene + "_links")
        assert len(links) == 506 * 6
        assert all(
            int(x["blocked"]) == (int(x["clear_los"]) and not int(x["truck_los"])) for x in links
        )
    assert len({r["binary"] for r in full}) == 1 and len({r["channel"] for r in full}) == 3
    assert len({r["motion"] for r in full}) == len({r["intent"] for r in full}) == 1
    aggregate("all", full, summary, pairs)
    exposure = read("exposure")
    assert len(exposure) == len(full)
    costs = {}
    remaining = {(x["case"][3:], x["period_ms"], x["run"], x["arm"]): x for x in full}
    for x in exposure:
        key = (x["scene"], x["period_ms"], x["run"])
        ref = remaining.pop((*key, x["arm"]))
        assert (
            x["probes"] == ref["probes"]
            and x["pc5"] == ref["pc5_tx"]
            and x["wire_grants"] == ref["grants"]
        )
        assert costs.setdefault(key, x["schedule_sha256"]) == x["schedule_sha256"]
    assert not remaining
    output("summary", summary, write)
    output("paired", pairs, write)
    print("Verified", len(full), "runs,", len(CORE) * 6, "pilots")
    for r in pairs:
        if r["scene"] == "all" and r["metric"] == "goodput_mbps":
            print(*r.values())


if __name__ == "__main__":
    main("--write" in sys.argv)

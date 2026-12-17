"""Post-run diagnostics. Future masks and clear-channel gains are audit-only."""

import csv
import hashlib
import itertools
import json
from statistics import mean

from channels import POS
from layout import SITE
from settings import OUT, ROUTES
from shadow import intersects
from verify_recovery import export, read

LOCAL = OUT.parents[2] / "local"


def table(path):
    with path.open() as f:
        return list(csv.DictReader(f))


def directory(row):
    return (
        LOCAL
        / "turn"
        / row["binary"][:16]
        / row["period_ms"]
        / row["run"]
        / row["case"]
        / row["arm"]
        / row["method"]
    )


def data(scene):
    return LOCAL / ("timely/dual" if scene == "R5_dual" else "net_gain/" + scene)


def channel(path):
    return {
        (round(float(x["time_s"]) * 10), int(x["tx"])): float(x["gain_db"])
        for x in table(path / "channels.csv")
        if x["rx"] == "0"
    }


def masks(scene):
    return [
        (round(float(x[0]) * 10), list(map(int, x[1:])))
        for x in (
            line.split()
            for line in (data(scene) / "obstacle.txt").read_text().splitlines()
        )
    ]


def forecasts():
    rows = []
    for name in ROUTES:
        frames = dict(masks(name))
        # Reconstruct every 11-sample cue from the single pose available at
        # the decision. Independent of the later channel or truck trajectory.
        poses = table(
            OUT.parents[1] / "net_gain" / "results" / (name[:2] + "_traffic.csv")
        )
        for j, supplied in frames.items():
            pose = poses[j]
            assert abs(float(pose["t"]) - j / 10) < 1e-7
            sites = dict(POS)
            if name == "R5_dual" and j >= 467:
                sites[4] = SITE
            regenerated = [
                sum(
                    1 << (ap - 2)
                    for ap in range(2, 7)
                    if intersects(pose, sites[ap], k / 10)
                )
                for k in range(11)
            ]
            assert supplied == regenerated, (name, j, supplied, regenerated)
        for h in (1, 3, 5, 10):
            y = [
                (pred[h] & (1 << i) > 0, frames[j + h][0] & (1 << i) > 0)
                for j, pred in frames.items()
                if j + h in frames
                for i in range(5)
            ]
            tp = sum(a and b for a, b in y)
            fp = sum(a and not b for a, b in y)
            fn = sum(not a and b for a, b in y)
            rows.append(
                {
                    "case": name,
                    "horizon_from_pose_ms": 100 * h,
                    "lead_from_decision_ms": 100 * h - 60,
                    "n": len(y),
                    "tp": tp,
                    "fp": fp,
                    "fn": fn,
                    "tn": len(y) - tp - fp - fn,
                    "precision": round(tp / (tp + fp), 5) if tp + fp else "",
                    "recall": round(tp / (tp + fn), 5) if tp + fn else "",
                }
            )
    export("forecast", rows, True)


def example():
    dynamic = channel(data("R5_dual"))
    static = channel(LOCAL / "inputs/R5")
    cue = dict(masks("R5_dual"))
    rows = []
    for tick in range(160, 221):
        g = {"pose_s": tick / 10, "mask_now": cue[tick][0], "mask_300ms": cue[tick][3]}
        for i in range(1, 7):
            g["gain_db_" + str(i)] = round(dynamic[tick, i], 3)
            g["clear_db_" + str(i)] = round(static[tick, i], 3)
        rows.append(g)
    export("r5_channel", rows, True)
    print(
        "Mean AP5 attenuation dB",
        mean(static[j, 5] - dynamic[j, 5] for j in range(173, 215)),
    )
    events = []
    for r in read("pilot"):
        if r["period_ms"] != "150" or (r["case"], r["arm"]) not in [
            ("R5_dual_old", "adaptive"),
            ("R5_dual", "recover"),
        ]:
            continue
        d = directory(r)
        for x in table(d / "packets.csv"):
            if not 16.6 <= float(x["time_s"]) < 21.4:
                continue
            if x["event"] == "WIRE_TX" and int(x["target"]) > 0:
                kind = "grant" if x["kind"] == "5" else "repair"
            elif x["event"] == "DECODE_DONE":
                kind = "decode"
            else:
                continue
            events.append(
                {
                    "case": r["case"],
                    "arm": r["arm"],
                    "run": r["run"],
                    "time_s": x["time_s"],
                    "kind": kind,
                    "ap": x["target"] if kind != "decode" else "",
                    "first_transport_frame": x["chunk"],
                    "frames": x["bitmap"] if kind != "decode" else 600,
                }
            )
    export("r5_events", events, True)


def attribution():
    rows = []
    for label in ("validation", "routes"):
        runs = read(label)
        for r in runs:
            if r["arm"] != "recover" or r["case"] not in ROUTES:
                continue

            def match(arm, case, runs=runs, r=r):
                return next(
                    x
                    for x in runs
                    if x["case"] == case
                    and x["arm"] == arm
                    and x["period_ms"] == r["period_ms"]
                    and x["run"] == r["run"]
                )

            d = directory(r)
            peer = directory(match("adaptive", r["case"]))
            orig = directory(match("control", r["case"] + "_old"))
            old = table(peer / "action.csv")
            new = table(d / "action.csv")
            raw = [
                int(s.split()[1])
                for s in (orig / "common.txt").read_text().splitlines()
            ]
            risk = [
                int(s.split()[1]) for s in (d / "common.txt").read_text().splitlines()
            ]
            assert len(old) == len(new) == len(raw) == len(risk)
            assert all(a.bit_count() == b.bit_count() for a, b in zip(raw, risk))

            def count(condition, old=old, new=new):
                return sum(condition(x, y) for x, y in zip(old, new))

            rows.append(
                {
                    "phase": label,
                    "case": r["case"],
                    "period_ms": r["period_ms"],
                    "run": r["run"],
                    "ticks": len(old),
                    "poll_changes": sum(a != b for a, b in zip(raw, risk)),
                    "site_changes": count(lambda x, y: x["site"] != y["site"]),
                    "before_onset": count(
                        lambda x, y: (
                            x["site"] != y["site"]
                            and 0 < float(x["time_to_block"]) < 0.45
                            and int(y["site"]) > 0
                        )
                    ),
                    "same_site_shorter": count(
                        lambda x, y: (
                            x["site"] == y["site"] and int(x["limit"]) > int(y["limit"])
                        )
                    ),
                    "same_site_restart": count(
                        lambda x, y: (
                            x["site"] == y["site"]
                            and x["limit"] == "0"
                            and int(y["limit"]) > 0
                        )
                    ),
                }
            )
    export("actions", rows, True)


def audit(phase):
    rows = []
    intervals = []
    for r in read(phase):
        d = directory(r)
        manifest = json.loads((d / "manifest.json").read_text())
        assert r["binary"] == manifest["binary"]
        for name, expected in manifest["outputs"].items():
            assert hashlib.sha256((d / name).read_bytes()).hexdigest() == expected, (
                d,
                name,
            )
        packets = table(d / "packets.csv")
        end = float(r["deadline_s"])
        times = (
            [3.16]
            + [
                float(x["time_s"])
                for x in packets
                if x["event"] == "DECODE_DONE" and float(x["time_s"]) <= end
            ]
            + [end]
        )
        gap, left, right = max((y - x, x, y) for x, y in itertools.pairwise(times))
        assert round(gap, 6) == float(r["max_gap_s"])
        assert sorted(times) == times and len(times) - 2 == int(r["decoded"]) // 600
        assert sum(x < 21 and x >= 17 for x in times) == int(r["window_blocks"])
        intervals.append(
            {
                **{k: r[k] for k in ("case", "arm", "period_ms", "run")},
                "from_s": left,
                "to_s": right,
                "max_gap_s": round(gap, 6),
            }
        )
        if r["case"] not in ("R5_dual", "R5_dual_old"):
            continue
        # First service after the AP3 geometric reopening, irrespective of serving AP.
        t0 = 19.3
        assert (
            dict(masks("R5_dual"))[192][0] & 2
            and not dict(masks("R5_dual"))[193][0] & 2
        )
        next_decode = min(
            float(x["time_s"])
            for x in packets
            if x["event"] == "DECODE_DONE" and float(x["time_s"]) >= t0
        )
        polls = [
            x
            for x in packets
            if x["event"] == "PROBE_TX" and 17 <= float(x["time_s"]) < 21
        ]
        sent = sum(
            int(x["repair"])
            for x in table(d / "service.csv")
            if 170 <= int(x["tick"]) < 210
        )
        assert len(polls) == int(r["window_tx"])
        rows.append(
            {
                "phase": phase,
                "case": r["case"],
                "arm": r["arm"],
                "period_ms": r["period_ms"],
                "run": r["run"],
                "after_clear_ms": round(1000 * (next_decode - t0), 4),
                "window_repair_sent": sent,
                "ap4_polls": sum(
                    x["src"] == "4" and 17.3 <= float(x["time_s"]) < 19.3 for x in polls
                ),
                "ap3_polls": sum(
                    x["src"] == "3" and t0 <= float(x["time_s"]) < 20.5 for x in polls
                ),
            }
        )
    if phase == "routes":
        export("intervals", intervals, True)
    return rows


def radio():
    rows = []
    for phase in ("pilot", "validation", "ablation", "routes"):
        if (OUT / (phase + ".csv")).exists():
            rows.extend(audit(phase))
    export("service_window", rows, True)


if __name__ == "__main__":
    radio()
    example()
    forecasts()
    if (OUT / "routes.csv").exists():
        attribution()

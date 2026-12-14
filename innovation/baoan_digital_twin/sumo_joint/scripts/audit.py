"""Audit clocks, grants, block completions and byte budgets from live ns-3 output."""

import csv
import json
from collections import Counter

import mobility as m
import numpy as np
from channels import INPUT, ready, sha, signature
from joint import EXE, METHODS, RUNS, cases
from summary import SEEDS, N, save, summarize


def table(path, cols=None):
    return np.loadtxt(path, delimiter=",", skiprows=1, usecols=cols)


def evidence(
    case,
    run,
    method,
    pose,
    *,
    directory=None,
    input_dir=None,
    common_motion=False,
    executable=EXE,
    frames_total=N,
    limit_bytes=150000000,
):
    label = case["label"]
    end = case["seconds"]
    inp = INPUT / label if input_dir is None else input_dir
    d = directory if directory is not None else RUNS / str(run) / label / method
    manifest = json.loads((d / "manifest.json").read_text())
    assert manifest["binary"] == sha(executable) and signature(inp) == manifest["inputs"]
    assert all(sha(d / k) == v for k, v in manifest["outputs"].items())
    assert all(a in manifest["args"] for a in METHODS[method])
    assert np.allclose(table(d / "mobility-replayed.csv"), pose, rtol=0, atol=1e-7)
    dec = table(d / "decisions.csv")
    ticks = np.arange(316, round(end * 100), 10) / 100
    assert (
        np.allclose(ticks, dec[:, 0])
        and (dec[:, 6] <= ticks).all()
        and (dec[:, 8] <= ticks + 0.00001).all()
    )
    if method == "EKF" or common_motion:
        assert sha(inp / "ekf.csv") == manifest["motion"]
        stream = np.loadtxt(inp / "ekf.csv", delimiter=",")
        used = table(d / "motion-used.csv")
        assert np.array_equal(stream, used[:, 2:]) and np.allclose(used[:, 1], ticks)
        assert (
            (used[:, 4] <= used[:, 3]).all()
            and (used[:, 3] <= ticks).all()
            and np.allclose(dec[:, 6], used[:, 4], atol=0.00006)
        )
    else:
        assert np.allclose(dec[:, 6], ticks - 0.06) and "motion" not in manifest
    obj = json.loads((d / "run-summary.json").read_text())
    assert (
        obj["run"] == run
        and obj["seed"] == 1
        and obj["app_stop_s"] == end
        and obj["extra_loss_db"] == 0
    )
    c = Counter(obj["counts"])
    with (d / "budget.csv").open() as f:
        b = next(csv.DictReader(f))
    sent = int(b["sent_bytes"])
    unique = int((d / "deadline.txt").read_text())
    assert sent == 2208 * (c["WIFI_TX"] + c["PARITY_TX"] + c["TAIL_TX"]) == 2208 * c["NIC_RELEASE"]
    assert 0 < sent <= int(b["limit_bytes"]) == limit_bytes and float(b["last_tx_s"]) < end
    assert (
        c["WIFI_RX"] + c["fec_recovered"] == c["unique_frames"]
        and c["object_frames"] == frames_total
    )
    assert c["PROBE_TX"] == 10 + c["POLL_TX"]
    issued = decoded = turn_frames = turn_reports = 0
    finish = 0
    grant = {}
    seen = set()
    started = set()
    sites = []
    counts = Counter()
    with (d / "packets.csv").open() as f:
        for x in csv.DictReader(f):
            t = float(x["time_s"])
            ev = x["event"]
            counts[ev] += 1
            inside = "bend" in case and 9.2 <= t < round(case["bend"]["end"] - case["offset"], 3)
            if ev == "PC5_RX" and x["kind"] == "3":
                grant[x["seq"]] = (t, int(x["target"]) & 7)
                turn_reports += int(inside)
            elif ev == "WIRE_TX" and int(x["target"]):
                report, site = grant[x["seq"]]
                assert report <= t and site == int(x["target"]) == int(x["dst"])
                if x["kind"] == "5":
                    assert int(x["chunk"]) == issued
                    issued += int(x["bitmap"])
                else:
                    assert x["kind"] == "8"
                if not sites or sites[-1] != site:
                    sites.append(site)
            elif ev == "DECODE_START" and t <= end:
                base = int(x["chunk"])
                assert base not in started
                started.add(base)
            elif ev == "DECODE_DONE" and t <= end:
                base = int(x["chunk"])
                assert (
                    0 <= base < frames_total
                    and base % 600 == 0
                    and base not in seen
                    and base in started
                )
                seen.add(base)
                frames = min(600, frames_total - base)
                decoded += frames
                if inside:
                    turn_frames += frames
            elif ev == "OBJECT_COMPLETE" and t <= end:
                finish = t
    for ev in ["PC5_RX", "PC5_TX", "WIRE_TX", "HANDOVER", "DECODE_DONE", "PROBE_TX"]:
        assert counts[ev] == c[ev]
    assert c["HANDOVER"] == len(sites) - 1 and c["PC5_TX"] >= c["PC5_RX"] > 0
    assert (
        decoded + sum(min(600, frames_total - base) for base in started - seen)
        <= unique
        <= issued
        == int(b["issued_frames"])
        <= frames_total
    )
    assert bool(finish) == (decoded == frames_total)
    return {
        "case": label,
        "run": run,
        "method": method,
        "offset_s": case["offset"],
        "deadline_s": end,
        "decoded": decoded,
        "decoded_pct": round(100 * decoded / frames_total, 6),
        "goodput_mbps": round(decoded * 2176 * 8 / (end - 3.16) / 1e6, 6),
        "complete": int(bool(finish)),
        "finish_s": finish,
        "issued": issued,
        "unique": unique,
        "sent_bytes": sent,
        "last_tx_s": b["last_tx_s"],
        "pc5_tx": c["PC5_TX"],
        "pc5_rx": c["PC5_RX"],
        "wifi_rx": c["WIFI_RX"],
        "switches": c["HANDOVER"],
        "sites": "-".join(map(str, sites)),
        "turn_decoded": turn_frames if "bend" in case else "",
        "turn_reports": turn_reports if "bend" in case else "",
        "decisions": len(ticks),
        "packet_sha256": manifest["outputs"]["packets.csv"],
        "binary": manifest["binary"],
    }


def main():
    rows = []
    for case in cases(ready()):
        inp = INPUT / case["label"]
        pose = table(inp / "mobility.csv", [0, 1, 3, 4, 5, 6, 7, 8])[:-7]
        assert len(pose) == round((case["seconds"] + 1) * 10) * 7
        for run in SEEDS:
            for method in METHODS:
                try:
                    rows.append(evidence(case, run, method, pose))
                except Exception:
                    print("Failed", case["label"], run, method)
                    raise
        print(case["label"], "OK", flush=True)
    save(m.OUT / "runs.csv", rows)
    summarize(m.OUT, rows, write=True)


if __name__ == "__main__":
    main()

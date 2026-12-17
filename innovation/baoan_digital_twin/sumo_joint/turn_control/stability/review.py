"""Extract audited authorized-AP timelines and check the controller's causal decisions."""

import csv

from experiment import ROOT, sha
from metrics import (
    BENDS,
    BEST,
    CASES,
    FINAL,
    FRESH,
    FULL,
    LATCH,
    METHODS,
    R3,
    ROUTES,
    report,
    study,
)


def trace(r):
    d = ROOT / r["binary"][:16] / r["run"] / r["case"] / r["method"]
    assert sha(d / "packets.csv") == r["packet_sha256"]
    changes = []
    repair = [0, 0, 0]
    decoded = [0, 0, 0]
    with (d / "packets.csv").open() as f:
        for p in csv.DictReader(f):
            if r["case"] == R3:
                t = float(p["time_s"])
                index = int(t >= 9.2) + int(t >= 14.3)
                if p["event"] == "WIRE_TX" and p["kind"] == "8" and int(p["target"]):
                    repair[index] += int(p["bitmap"])
                if p["event"] == "DECODE_DONE" and t <= 22.5:
                    decoded[index] += min(600, 65536 - int(p["chunk"]))
            if (
                p["event"] == "WIRE_TX"
                and int(p["target"])
                and (not changes or changes[-1][1] != p["target"])
            ):
                changes.append((p["time_s"], p["target"]))
    assert "-".join(s for _, s in changes) == r["sites"]
    row = {k: r[k] for k in ["case", "run", "method", "packet_sha256"]}
    row.update(
        authorized_at="|".join(t for t, _ in changes),
        active="",
        holds="",
        pressured="",
        first_pressure_s="",
    )
    for i, phase in enumerate(["before", "inside", "after"]):
        row["repair_" + phase] = repair[i] if r["case"] == R3 else ""
        row["decoded_" + phase] = decoded[i] if r["case"] == R3 else ""
    if r["method"] not in [BEST, LATCH]:
        return row

    def load(name):
        with (d / name).open() as f:
            return list(csv.DictReader(f))

    active = [p for p in load("turn.csv") if int(p["active"])]
    costs = load("cost.csv")
    links = load("links.csv")
    assert len(costs) == len(active) == len(links)
    pressure = []
    holds = 0
    limited = r["method"] == BEST
    for p, c, l in zip(active, costs, links):
        t = float(c["t"])
        assert t == float(p["t"]) == float(l["t"])
        assert int(c["chosen"]) == int(l["site"]) == int(p["site"])
        assert (
            float(c["last_data"]) <= t
            and 0 <= float(c["loss"]) <= 1
            and 0 <= float(c["peak_loss"]) <= 1
        )
        risk = float(c["peak_loss"]) >= 0.10 or int(c["peak_debt"]) >= 60
        if risk:
            pressure.append(t)
        else:
            assert not pressure
        serving = c["serving"]
        if serving != "0":
            age = t - float(l["time" + serving])
            assert age >= -1e-6
        eligible = (
            not risk
            and int(c["next"]) > 0
            and serving != "0"
            and serving != c["next"]
            and t - float(c["last_data"]) < 0.5
            and age < 0.24
            and float(l["dbm" + serving]) > -69
            and int(c["samples"]) >= 80
            and float(c["loss"]) < 0.025
        )
        stay = eligible and float(c["gain"]) < float(c["cost"])
        assert c["chosen"] == (serving if stay else c["next"])
        holds += stay
        if (
            risk
            and serving == c["chosen"]
            and serving != "0"
            and int(c["samples"]) >= 80
            and t - float(c["last_data"]) < 0.5
            and float(c["loss"]) > 0.02
        ):
            if abs(float(p["yaw"])) > 0.15 and float(l["dbm" + serving]) <= float(
                l["ema" + serving]
            ):
                limited = True
            if limited:
                assert p["proposal"] == "1"
    row.update(
        active=len(active),
        holds=holds,
        pressured=len(pressure),
        first_pressure_s=pressure[0] if pressure else "",
    )
    return row


if __name__ == "__main__":
    rows = study("full", FULL, ROUTES + BENDS, METHODS)
    rows += study("fresh", FRESH, CASES, FINAL)
    report("evidence", [trace(r) for r in rows], True)

"""Check paired obstruction truth and score held-state versus 1 s geometric prediction."""

import csv
from statistics import median

from channels import POS
from shadow import intersects
from traffic import HERE


def load(name):
    with (HERE / name).open() as f:
        return list(csv.DictReader(f))


def main():
    rows = load("channels.csv")
    poses = {float(r["t"]): r for r in load("traffic.csv")}
    frames = {(float(r["t"]), int(r["ap"])): r for r in rows}
    assert len(frames) == len(rows) == 5 * ((len(poses) + 4) // 5)
    losses = []
    count = 0
    for (t, ap), r in frames.items():
        assert int(r["geometry"]) == int(intersects(poses[t], POS[ap], 0))
        assert int(r["forecast_1s"]) == int(intersects(poses[t], POS[ap], 1))
        assert int(r["blocked"]) == int(int(r["static_los"]) and not int(r["dynamic_los"]))
        assert int(r["dynamic_los"]) == int(int(r["static_los"]) and not int(r["geometry"]))
        if int(r["blocked"]):
            count += 1
            if r["dynamic_db"] and r["static_db"]:
                losses.append(float(r["static_db"]) - float(r["dynamic_db"]))
    print(
        "Paired snapshots",
        len(rows),
        "direct paths blocked",
        count,
        "finite pairs",
        len(losses),
        "median loss",
        round(median(losses), 3),
    )
    for key in ["blocked", "forecast_1s"]:
        confusion = [[0, 0], [0, 0]]
        for (t, ap), r in frames.items():
            if (t + 1, ap) not in frames:
                continue
            truth = int(frames[t + 1, ap]["blocked"])
            confusion[truth][int(r[key])] += 1
        print(key, "rows actual / columns predicted", confusion)


if __name__ == "__main__":
    main()

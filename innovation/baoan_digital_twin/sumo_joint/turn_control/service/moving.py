"""Build matched R2 replay tables at 100 ms for both radios. The ego path is fixed."""

import csv
import math

from channels import INPUT, POS, ready, signature
from layout import OUT, WORK
from paired_rt import dr, solve
from summary import save
from traffic import HERE


def scene(rows, truck, *, directory=None):
    d = directory if directory is not None else WORK / ("truck" if truck else "clear")
    d.mkdir(exist_ok=True, parents=True)
    links = [solve(rows, truck, band=b, detailed=True) for b in (0, 1)]
    with (INPUT / "R2/channels.csv").open() as f:
        reader = csv.reader(f)
        header = next(reader)
        fixed = [next(reader)[1:] for _ in range(20)]
    assert all("0" not in r[1:3] for r in fixed)
    with (d / "channels.csv").open("w") as f, (d / "mobility.csv").open("w") as g:
        ch = csv.writer(f, lineterminator="\n")
        mob = csv.writer(g, lineterminator="\n")
        ch.writerow(header)
        mob.writerow(["time_s", "node", "name", "active", "x", "y", "z", "speed_mps", "angle_deg"])
        for k in range(len(rows) + 10):
            t = k / 10
            j = min(k, len(rows) - 1)
            r = rows[j]
            mob.writerow(
                [
                    t,
                    0,
                    "veh1",
                    1,
                    r["ego_x"],
                    r["ego_y"],
                    1.8,
                    r["ego_speed"] if k < len(rows) else 0,
                    (90 - math.degrees(float(r["ego_yaw"]))) % 360,
                ]
            )
            for a in fixed:
                ch.writerow([t, *a])
            for i, pos in POS.items():
                mob.writerow([t, i, "rsu" if i == 1 else f"wifi{i - 1}", 1, *pos, 0, 0])
                b = int(i == 1)
                for x, y in [(i, 0), (0, i)]:
                    ch.writerow([t, b, x, y, *links[b][j, i]])
    print(d, signature(d))
    return links


def main():
    ready()
    dr.set_thread_count(2)
    with (HERE / "traffic.csv").open() as f:
        rows = list(csv.DictReader(f))
    assert len(rows) == 506 and all(float(r["t"]) == j / 10 for j, r in enumerate(rows))
    scene(rows, False)
    scene(rows, True)
    verify()


def verify():
    def read(name):
        with (WORK / name / "channels.csv").open() as f:
            return {
                (round(float(r["time_s"]) * 10), int(r["tx"])): r
                for r in csv.DictReader(f)
                if r["rx"] == "0" and float(r["time_s"]) <= 50.5
            }

    clear = read("clear")
    truck = read("truck")
    assert len(clear) == len(truck) == 506 * 6
    matched = []
    for (j, i), s in clear.items():
        d = truck[j, i]
        matched.append(
            {
                "t": j / 10,
                "node": i,
                "band": s["radio"],
                "clear_db": s["gain_db"],
                "truck_db": d["gain_db"],
                "clear_los": s["los"],
                "truck_los": d["los"],
            }
        )
    differences = []
    with (HERE / "channels.csv").open() as f:
        for r in csv.DictReader(f):
            key = round(10 * float(r["t"])), int(r["ap"])
            for a, c in [("static", clear), ("dynamic", truck)]:
                v = c[key]
                assert r[a + "_los"] == v["los"] and r[a + "_paths"] == v["paths"]
                diff = abs(float(r[a + "_db"] or -300) - float(v["gain_db"]))
                if diff >= 0.001:
                    differences.append(
                        {"t": r["t"], "node": r["ap"], "scene": a, "delta_db": round(diff, 6)}
                    )
                assert diff < 0.01
    with (OUT / "rt_check.csv").open("w") as f:
        w = csv.DictWriter(f, fieldnames=["t", "node", "scene", "delta_db"], lineterminator="\n")
        w.writeheader()
        w.writerows(differences)
    save(OUT / "moving.csv", matched)
    print("510 Wi-Fi pairs, LOS and paths matched. Differences >=0.001 dB", differences)


if __name__ == "__main__":
    main()

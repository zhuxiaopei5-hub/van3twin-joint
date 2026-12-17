"""Replay the moving-truck channel with zone-switched radio heads at LBS 8."""

import csv
import shutil
from pathlib import Path

from channels import POS, sha, track
from layout import BOUNDARY, SITE, WORK
from paired_rt import dr, solve
from run_net import LOCAL
from run_net import OUT as NET
from shadow import intersects
from summary import save

OUT = Path(__file__).resolve().parent / "results"
CACHE = LOCAL.parent / "timely"


def inside(x, y):
    return float(x) >= 250 and float(y) >= BOUNDARY


def generate():
    dr.set_thread_count(2)
    for route in range(1, 7):
        q = track(route)
        assert any(inside(r.x, r.y) for r in q) == (route == 5)
    with (NET / "R5_traffic.csv").open() as f:
        rows = list(csv.DictReader(f))
    with (NET / "geometry.csv").open() as f:
        original = next(r for r in csv.DictReader(f) if r["case"] == "R5")
    source = LOCAL / "R5"
    for name, key in [
        ("channels.csv", "channel"),
        ("mobility.csv", "ego"),
        ("obstacle.txt", "cue"),
    ]:
        assert sha(source / name) == original[key]
    assert sha(NET / "R5_traffic.csv") == original["traffic"]
    OUT.mkdir(exist_ok=True)
    indices = [j for j, r in enumerate(rows) if inside(r["ego_x"], r["ego_y"])]
    start = indices[0]
    assert indices == list(range(start, len(rows)))
    print("R5 entry", start, len(indices), flush=True)
    old = POS.copy()
    try:
        POS[1] = POS[4] = SITE
        links = [solve(rows[start:], True, band=b, detailed=True) for b in [0, 1]]
    finally:
        POS.update(old)
    save(
        OUT / "site8.csv",
        [
            {
                "t": rows[j]["t"],
                "wifi_db": links[0][j - start, 4][2],
                "pc5_db": links[1][j - start, 1][2],
                "wifi_los": links[0][j - start, 4][5],
                "pc5_los": links[1][j - start, 1][5],
            }
            for j in indices
        ],
    )
    fixed = {}
    with (WORK / "ap/channels.csv").open() as f:
        for r in list(csv.reader(f))[1:21]:
            if "4" in r[2:4]:
                fixed[tuple(r[2:4])] = r[4:]
    assert len(fixed) == 8
    report = []
    for name, pc, ap in [
        ("pc", True, False),
        ("ap", False, True),
        ("dual", True, True),
    ]:
        d = CACHE / name
        d.mkdir(exist_ok=True, parents=True)
        shutil.copyfile(source / "ekf.csv", d / "ekf.csv")
        for fname in ["mobility.csv", "channels.csv"]:
            with (source / fname).open() as f, (d / fname).open("w") as g:
                data = csv.reader(f)
                w = csv.writer(g, lineterminator="\n")
                w.writerow(next(data))
                for r in data:
                    j = min(round(float(r[0]) * 10), len(rows) - 1)
                    if j >= start:
                        if fname == "mobility.csv":
                            if (ap and r[1] == "4") or (pc and r[1] == "1"):
                                r[4:7] = SITE
                        elif r[1] == "0" and ap and "4" in r[2:4]:
                            r[4:] = (
                                links[0][j - start, 4]
                                if "0" in r[2:4]
                                else fixed[tuple(r[2:4])]
                            )
                        elif r[1] == "1" and pc:
                            assert set(r[2:4]) == {"0", "1"}
                            r[4:] = links[1][j - start, 1]
                    w.writerow(r)
        with (d / "obstacle.txt").open("w") as f:
            for line in (source / "obstacle.txt").read_text().splitlines():
                t, *m = line.split()
                j = round(float(t) * 10)
                if ap and j >= start:
                    m = [
                        (int(mask) & ~4)
                        | (4 if intersects(rows[j], SITE, h / 10) else 0)
                        for h, mask in enumerate(m)
                    ]
                print(t, *m, file=f)
        (d / "READY").write_text("complete\n")
        report.append(
            {
                "layout": name,
                "start_s": start / 10,
                "site_x": SITE[0],
                "site_y": SITE[1],
                "site_z": SITE[2],
                "channel": sha(d / "channels.csv"),
                "mobility": sha(d / "mobility.csv"),
                "cue": sha(d / "obstacle.txt"),
            }
        )
    save(OUT / "layouts.csv", report)


if __name__ == "__main__":
    generate()

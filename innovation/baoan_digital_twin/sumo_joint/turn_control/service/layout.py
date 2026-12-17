"""Independent LBS site 8 radio-head and AP relocation scenarios on R5."""

import csv
import shutil
from pathlib import Path

import channels as ch
from channels import INPUT, POS, antenna, ready, solve, track
from mobility import lbs
from summary import save

HERE = Path(__file__).resolve().parent
OUT = HERE / "results"
WORK = INPUT.parent / "service"
SITE = tuple(lbs["sites"][7])
BOUNDARY = lbs["waypoints"][4][-2][1]


def trace():
    ready()
    q = track(5)
    # New radio paths to the existing LBS site, keeping the receiver antenna offsets.
    key = 8
    assert key not in POS
    POS[key] = SITE
    try:
        mobile = []
        for b in (0, 1):
            points = list(dict.fromkeys(antenna(r, b) for r in q))
            mobile.append(solve(b, [key], points))
        fixed = solve(0, [key], [POS[i] for i in [2, 3, 5, 6]])
    finally:
        del POS[key]
    with (INPUT / "R5/channels.csv").open() as f:
        ref = list(csv.reader(f))
    with (INPUT / "R5/mobility.csv").open() as f:
        mob = list(csv.reader(f))
    sampled = []
    for k, r in enumerate(q):
        a = mobile[0][key, antenna(r, 0)]
        b = mobile[1][key, antenna(r, 1)]
        sampled.append(
            {
                "t": k / 10,
                "y": r.y,
                "remote": int(r.y >= BOUNDARY),
                "wifi8_db": a[2],
                "pc58_db": b[2],
                "wifi8_los": a[5],
                "pc58_los": b[5],
            }
        )
    save(OUT / "site8.csv", sampled)
    for name, wifi, pc5 in [("pc", 0, 1), ("ap", 1, 0), ("both", 1, 1)]:
        d = WORK / name
        d.mkdir(exist_ok=True, parents=True)
        shutil.copyfile(INPUT / "R5/ekf.csv", d / "ekf.csv")
        with (d / "mobility.csv").open("w") as f:
            w = csv.writer(f, lineterminator="\n")
            w.writerow(mob[0])
            for row in mob[1:]:
                w.writerow([*row[:4], *SITE, *row[7:]] if wifi and row[1] == "4" else row)
        with (d / "channels.csv").open("w") as f:
            w = csv.writer(f, lineterminator="\n")
            w.writerow(ref[0])
            for row in ref[1:]:
                k = round(float(row[0]) * 10)
                r = q[min(k, len(q) - 1)]
                radio, i, j = map(int, row[1:4])
                link = None
                if wifi and radio == 0 and 4 in (i, j):
                    other = j if i == 4 else i
                    link = fixed[key, POS[other]] if other else mobile[0][key, antenna(r, 0)]
                if pc5 and radio == 1 and r.y >= BOUNDARY:
                    link = mobile[1][key, antenna(r, 1)]
                w.writerow(row if link is None else [*row[:4], *link])
        (d / "READY").write_text("complete\n")
        print(name, ch.signature(d), flush=True)


if __name__ == "__main__":
    trace()

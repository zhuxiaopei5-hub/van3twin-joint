"""Recompute matched contrasts without the simulator or third-party packages."""

import csv
from pathlib import Path
from statistics import mean

from verify_net import FIELDS, aggregate, check

OUT = Path(__file__).resolve().parent / "results"
ARMS = {
    a: ("COST226495", mode)
    for a, mode in [
        ("control", 0),
        ("wide", 7908),
        ("ordered", 7908 + 8192),
        ("guard", 7908 + 8192 + 16384),
    ]
}
ARMS.update(
    bound=("COST226495", 7908 + 8192 + 16384 + 32768),
    rssi=("RSSI", 0),
    dist=("DIST", 0),
)
FOCUS = ["R2_pass45", "R5", "R5_dual"]
SINGLE = ["R5_ap", "R5_pc"]
PILOT = [
    (FOCUS, ["control", "wide", "ordered", "guard", "bound", "rssi"]),
    (SINGLE, ["control", "wide"]),
]
ROUTES = ["R1", "R2", "R3", "R4", "R5_dual", "R6"]
TEST = range(401, 406)


def read(name):
    with (OUT / (name + ".csv")).open() as f:
        return list(csv.DictReader(f))


def validate(rows, groups, seeds):
    assert len({r["binary"] for r in rows}) == 1
    assert {r["case"] for r in rows} == {name for names, _ in groups for name in names}
    joins = {}
    for names, arms in groups:
        sub = [r for r in rows if r["case"] in names]
        check(sub, names, seeds, arms, ARMS)
        for r in sub:
            key = r["case"], r["period_ms"], r["run"]
            assert joins.setdefault(key, r["mobility"]) == r["mobility"]
            assert int(r["reordered"]) <= int(r["issued"]) // 600
            assert int(r["tail_blocks"]) <= int(r["last5_decoded"])
            assert (int(r["tail_blocks"]) > 0) == (float(r["decode_gap_s"]) < 1)
            if r["arm"] not in ("ordered", "guard", "bound"):
                assert not int(r["reordered"])
        for r in sub:
            if r["arm"] not in ("ordered", "guard", "bound"):
                continue
            base = next(
                z
                for z in sub
                if z["arm"] == "wide"
                and all(z[k] == r[k] for k in ("case", "period_ms", "run"))
            )
            for key in [
                "actions",
                "wire",
                "decode_clock",
                "sent_bytes",
                "issued",
                "decoded",
                "switches",
                "repair_tx",
                "unserved",
                "tail_blocks",
            ]:
                assert base[key] == r[key], (r["case"], r["run"], key)
    return rows[0]["binary"]


def gate():
    data = read("pilot")
    binary = validate(data, PILOT, [391])
    for p in ("150", "200"):
        for s in FOCUS:
            group = {
                r["arm"]: r for r in data if r["case"] == s and r["period_ms"] == p
            }
            w = group["wide"]
            new = group["bound"]
            assert float(new["p95_ms"]) <= float(w["p95_ms"]) + 1000.001
            assert float(new["ontime_pct"]) > float(w["ontime_pct"]), (p, s)
            if s == "R5_dual":
                assert (
                    int(new["tail_blocks"]) > 0
                    and int(new["last5_reports"]) > 0
                    and int(new["last5_probes_rx"]) > 0
                )
            if s == "R2_pass45":
                assert float(w["goodput_mbps"]) >= float(group["rssi"]["goodput_mbps"])
                assert int(w["switches"]) <= int(group["rssi"]["switches"])
    return binary


MAIN = ["control", "wide", "bound", "rssi", "dist"]
R5GROUP = [(["R5_dual"], MAIN), (["R5", *SINGLE], ["control", "wide"])]
REST = [([s for s in ROUTES if s != "R5_dual"], MAIN)]


def confirm():
    data = read("coverage")
    assert validate(data, R5GROUP, TEST) == gate()
    for p in ("150", "200"):
        paired = [r for r in data if r["case"] == "R5_dual" and r["period_ms"] == p]
        for a in ("wide", "bound"):
            g = [r for r in paired if r["arm"] == a]
            assert all(
                min(
                    int(r[k])
                    for k in (
                        "last5_decoded",
                        "last5_reports",
                        "last5_probes_rx",
                        "tail_blocks",
                    )
                )
                > 0
                for r in g
            )

        def avg(a, k, paired=paired):
            return mean(float(r[k]) for r in paired if r["arm"] == a)

        assert avg("bound", "ontime_pct") > avg("wide", "ontime_pct")
        assert avg("bound", "p95_ms") <= avg("wide", "p95_ms") + 1000.001
        assert avg("bound", "goodput_mbps") >= avg("rssi", "goodput_mbps")
    return data[0]["binary"]


DETAIL = [
    *FIELDS,
    "median_ms",
    "reordered",
    "unserved",
    "decode_gap_s",
    "tail_blocks",
    "last5_decoded",
    "last5_probes_rx",
    "last5_reports",
    "overdue_at_admit",
]


def output(name, rows, write):
    if write:
        with (OUT / (name + ".csv")).open("w") as f:
            w = csv.DictWriter(f, fieldnames=list(rows[0]), lineterminator="\n")
            w.writeheader()
            w.writerows(rows)
    else:
        assert read(name) == [{k: str(v) for k, v in x.items()} for x in rows], name


def channel_check(rows):
    import verify_net

    base = {r["case"]: r for r in verify_net.read("geometry")}
    layouts = {"R5_" + r["layout"]: r for r in read("layouts")}
    for x in rows:
        name = x["case"]
        g = base[name.split("_")[0]]
        assert float(g["seconds"]) == float(x["deadline_s"])
        if name in layouts:
            assert all(layouts[name][k] == x[k] for k in ["channel", "mobility", "cue"])
        else:
            assert (
                g["channel"] == x["channel"]
                and g["ego"] == x["mobility"]
                and g["cue"] == x["cue"]
            )
    for key in ("intent", "motion", "limit_bytes", "deadline_s"):
        for p in ("150", "200"):
            assert (
                len(
                    {
                        r[key]
                        for r in rows
                        if r["case"].startswith("R5") and r["period_ms"] == p
                    }
                )
                == 1
            )


def checked_replay(rows, queue):
    keys = ("case", "period_ms", "run", "arm")
    index = {tuple(x[k] for k in keys): x for x in rows}
    todo = {(key, rule) for key in index for rule in ("fifo", "bound", "symmetric")}
    groups = {}
    for q in queue:
        key = tuple(q[k] for k in keys)
        rule = q["rule"]
        todo.remove((key, rule))
        r = index[key]
        assert int(q["eligible"]) == int(r["eligible"])
        assert 0 <= int(q["ontime"]) <= int(q["eligible"]) - int(q["unissued_eligible"])
        assert (
            abs(float(q["ontime_pct"]) - 100 * int(q["ontime"]) / int(q["eligible"]))
            < 1e-6
        )
        assert 0 <= float(q["median_ms"]) <= float(q["p95_ms"])
        assert int(q["max_behind_ms"]) <= 1000
        if rule == "symmetric":
            assert int(q["max_ahead_ms"]) <= 1000
        if rule == ("bound" if r["arm"] == "bound" else "fifo"):
            assert all(r[k] == q[k] for k in ["ontime", "p95_ms", "median_ms"])
        if r["arm"] in ["bound", "wide"]:
            token = (key[:3], rule)
            data = {k: v for k, v in q.items() if k != "arm"}
            assert groups.setdefault(token, data) == data
    assert not todo


def check_gaps(data):
    index = {
        (x["case"], x["period_ms"], x["run"]): x
        for x in data
        if x["arm"] == "wide" and x["case"].startswith("R5")
    }
    todo = {(key, start) for key in index for start in ("3.16", "46.7")}
    for r in read("gaps"):
        key = r["case"], r["period_ms"], r["run"]
        todo.remove((key, r["start"]))
        a, b = float(r["from_s"]), float(r["to_s"])
        assert float(r["start"]) <= a < b <= float(index[key]["deadline_s"])
        assert abs(b - a - float(r["gap_s"])) < 2e-6
        assert float(r["gap_s"]) + 1e-6 >= float(index[key]["decode_gap_s"])
    assert not todo
    times = {(key, round(65.9 - j * 0.5, 1)) for key in index for j in range(48)}
    tail = {key: 0 for key in index}
    for r in read("bins"):
        key = r["case"], r["period_ms"], r["run"]
        t = float(r["end_s"])
        times.remove((key, t))
        if t > 60.9:
            tail[key] += int(r["decoded"])
    assert not times
    assert all(count == int(index[key]["last5_decoded"]) for key, count in tail.items())


def summarize(write=False):
    binary = confirm()
    other = read("remaining")
    assert validate(other, REST, TEST) == binary
    data = read("coverage") + other
    channel_check(data)
    check_gaps(data)
    queue = read("queue_replay")
    checked_replay(data, queue)
    main = [x for x in data if x["case"] in ROUTES]
    check(main, ROUTES, TEST, MAIN, ARMS)
    summary, paired = aggregate(main, ROUTES, MAIN, "bound", DETAIL)
    output("summary", summary, write)
    output("paired", paired, write)
    radio = []
    for s in ["R5", "R5_pc", "R5_ap", "R5_dual"]:
        for p in ["150", "200"]:
            z = [
                x
                for x in data
                if x["case"] == s and x["period_ms"] == p and x["arm"] == "wide"
            ]
            assert len(z) == len(TEST)
            radio.append(
                dict(
                    layout=s,
                    period_ms=p,
                    n=len(z),
                    last_second=sum(int(x["tail_blocks"]) > 0 for x in z),
                    **{
                        k: round(mean(float(x[k]) for x in z), 6)
                        for k in [
                            "decode_gap_s",
                            "goodput_mbps",
                            "last5_reports",
                            "last5_probes_rx",
                            "last5_decoded",
                            "last5_tx_probes",
                            "tail_blocks",
                            "switches",
                            "repair_tx",
                        ]
                    },
                )
            )
    output("coverage_summary", radio, write)
    sensitivity = []
    for p in ["150", "200"]:
        for a in ["control", "rssi", "dist", "wide"]:
            for policy in ("fifo", "bound", "symmetric"):
                z = [
                    r
                    for r in queue
                    if r["case"] in ROUTES
                    and r["period_ms"] == p
                    and r["arm"] == a
                    and r["rule"] == policy
                ]
                assert len(z) == len(ROUTES) * len(TEST)
                sensitivity.append(
                    dict(
                        period_ms=p,
                        arm=a,
                        policy=policy,
                        n=len(z),
                        **{
                            k: round(mean(float(x[k]) for x in z), 6)
                            for k in [
                                "ontime_pct",
                                "median_ms",
                                "p95_ms",
                                "past_deadline_before_grant",
                                "unissued_eligible",
                            ]
                        },
                    )
                )
    output("queue_summary", sensitivity, write)
    for x in summary:
        if x["scene"] == "all":
            print(
                *(
                    x[k]
                    for k in [
                        "period_ms",
                        "arm",
                        "goodput_mbps",
                        "switches",
                        "repair_tx",
                        "ontime_pct",
                        "median_ms",
                        "p95_ms",
                    ]
                )
            )
    print(
        "Verified",
        len(read("pilot")),
        "pilot,",
        len(data),
        "fresh simulations,",
        len(main),
        "six-route main runs and",
        len(queue),
        "queue replays.",
    )


if __name__ == "__main__":
    import sys

    if not __debug__:
        raise RuntimeError("Assertions required")
    summarize("--write" in sys.argv)

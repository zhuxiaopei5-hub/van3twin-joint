"""R4 recovery only, outside the primary comparison."""

import sys
from concurrent.futures import ThreadPoolExecutor
from functools import partial
from statistics import mean

from rolling_config import RADIO
from settings import OLD
from verify_loss import INVARIANTS
from verify_net import check as check_resources
from verify_rolling import export, read

SEEDS = range(641, 646)


def run():
    from experiment_coverage import trial
    from run_study import inputs
    from study_rolling import EXE
    from turn_build import sha
    from verify_rolling import gate

    if gate() != sha(EXE):
        raise ValueError("Revalidate the current executable on focus first")

    jobs = [(scene, 200, s) for scene in inputs(["R4"]) for s in SEEDS]
    rows = []
    with ThreadPoolExecutor(8) as pool:
        for group in (
            [
                (({**c, "label": "R4_old"}, d, t), p, s, "control")
                for (c, d, t), p, s in jobs
            ],
            [(*j, "control") for j in jobs],
            [(*j, a) for j in jobs for a in RADIO if a != "control"],
        ):
            rows.extend(pool.map(partial(trial, binary=EXE, methods=RADIO), group))
    export("weak", rows, True)
    trace()


def trace():
    from audit_due import count
    from repair_trace import severe
    from replay_due import positions
    from trace_audit import directory, table

    tails = []
    events = []
    for r in read("weak"):
        if r["case"] != "R4":
            continue
        count(r, "weak")
        if r["arm"] in ("rolling", "stall", "adaptive", "recover"):
            events.extend(severe(r))
            schedule, decoded = positions(r)
            last = len(schedule) - 1
            sources = table(directory(r) / "admission.csv")
            assert len(sources) == len(schedule)
            source = int(sources[last]["source"])
            cmds = [
                x
                for x in table(directory(r) / "packets.csv")
                if x["event"] == "WIRE_TX"
                and x["kind"] == "8"
                and int(x["target"])
                and int(x["chunk"]) // 600 == last
            ]
            tails.append(
                {
                    **{k: r[k] for k in ("arm", "run", "binary")},
                    "last_slot": last,
                    "source": source,
                    "source_due_ms": 4160 + source * int(r["period_ms"]),
                    "repair_times_s": " ".join(x["time_s"] for x in cmds),
                    "repair_frames": " ".join(x["bitmap"] for x in cmds),
                    "remaining_ms": round(
                        1000 * (float(r["deadline_s"]) - float(cmds[0]["time_s"])), 3
                    )
                    if cmds
                    else "",
                    "last_slot_decode_ms": round(decoded[last], 3)
                    if last in decoded
                    else "",
                    "missing_slots": " ".join(
                        map(str, sorted(set(range(last + 1)) - decoded.keys()))
                    ),
                }
            )
    export("weak_feedback", events, True)
    export("weak_tail", tails, True)


def check(write=False):
    if not __debug__:
        raise RuntimeError("Use assertions")
    rows = read("weak")
    assert len(rows) == len(SEEDS) * (1 + len(RADIO))
    assert {r["binary"] for r in rows} == {read("focus")[0]["binary"]}
    main = [r for r in rows if r["case"] == "R4"]
    budget = [r for r in rows if r["case"] == "R4_old"]
    check_resources(main, ["R4"], SEEDS, RADIO.keys(), RADIO, periods=(200,))
    check_resources(budget, ["R4_old"], SEEDS, ["control"], OLD, periods=(200,))
    for s in SEEDS:
        (old,) = [r for r in budget if r["run"] == str(s)]
        group = {r["arm"]: r for r in main if r["run"] == str(s)}
        for r in group.values():
            assert int(r["max_behind_ms"]) <= 3000
            assert all(
                r[f] == old[f]
                for f in (
                    "mobility",
                    "poll_budget",
                    "probes",
                    "pc5_tx",
                    "channel",
                    "motion",
                    "intent",
                    "cue",
                )
            )
            assert int(r["total_fec_repairs"]) == int(r["repair_tx"]) + int(
                r["issued"]
            ) // 600 * 8 + int(r["extra_fec"])
        assert all(group["rolling"][f] == group["loss"][f] for f in INVARIANTS)
    events = read("weak_feedback")
    assert {(r["arm"], int(r["run"])) for r in events} == {
        (a, s) for a in ("rolling", "adaptive", "stall", "recover") for s in SEEDS
    }
    for x in events:
        assert x["binary"] == rows[0]["binary"] and 0 < int(x["frames"]) <= 320
        assert 0 < int(x["missing"]) <= 600
        if int(x["stall"]) and x["arm"] == "stall":
            assert int(x["frames"]) <= 64
        if int(x["stall"]) and x["arm"] == "adaptive":
            assert int(x["frames"]) <= min(256, max(96, (int(x["missing"]) + 1) // 2))
    tails = read("weak_tail")
    assert len(tails) == 4 * len(SEEDS)
    records = {
        (x["arm"], x["run"]): x
        for x in rows
        if x["case"] == "R4" and x["arm"] in ("rolling", "stall", "adaptive", "recover")
    }
    for x in tails:
        r = records.pop((x["arm"], x["run"]))
        last = int(x["last_slot"])
        assert x["binary"] == r["binary"] and (last + 1) * 600 == int(r["issued"])
        assert 0 <= int(x["source"]) < int(r["generated"]) // 600
        assert int(x["source_due_ms"]) == 4160 + int(x["source"]) * int(r["period_ms"])
        missing = set(map(int, x["missing_slots"].split()))
        assert missing <= set(range(last + 1)) and len(missing) * 600 == int(
            r["issued"]
        ) - int(r["decoded"])
        assert (last in missing) == (not x["last_slot_decode_ms"])
        if last not in missing:
            assert (
                0
                < float(x["last_slot_decode_ms"])
                <= round(float(r["last_decode_s"]) * 1000, 3)
            )
        times = list(map(float, x["repair_times_s"].split()))
        frames = list(map(int, x["repair_frames"].split()))
        assert len(times) == len(frames) and times == sorted(times)
        assert all(0 < f <= 320 for f in frames)
        if times:
            assert float(x["remaining_ms"]) == round(
                1000 * (float(r["deadline_s"]) - times[0]), 3
            )
    assert not records
    means = []
    for a in RADIO:
        g = [r for r in rows if r["case"] == "R4" and r["arm"] == a]
        fields = (
            "ontime_pct",
            "p95_ms",
            "repair_tx",
            "total_fec_repairs",
            "goodput_mbps",
            "switches",
            "max_gap_s",
            "sent_bytes",
        )
        means.append(
            dict(
                arm=a,
                n=len(g),
                **{f: round(mean(float(r[f]) for r in g), 6) for f in fields},
            )
        )
    export("weak_means", means, write)


if __name__ == "__main__":
    if "--run" in sys.argv:
        run()
    elif "--traces" in sys.argv:
        trace()
    check("--write" in sys.argv or "--run" in sys.argv)

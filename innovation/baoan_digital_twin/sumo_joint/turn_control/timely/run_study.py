"""Matched dynamic-channel runs, switching deployment independently of queueing."""

import hashlib
import os
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from statistics import mean

from channels import ready, sha
from continuous.stream_audit import load
from experiment import stream
from joint import cases
from run_net import LOCAL, focus, run
from summary import save
from turn_build import ROOT
from verify_timely import ARMS, PILOT

OUT = Path(__file__).resolve().parent / "results"
EXE = ROOT / "timely/controller"


def order(r, d, grants, admissions, *, advance_limit=None):
    p = int(r["period_ms"])
    scheduled = bool(int(r["mode"]) & 8192)
    reserve = 169.949926 if int(r["mode"]) & 16384 else 0
    src = []
    nominal = []
    grant_history = []
    horizon = None
    pending = []
    generation = 0
    exits = {x["seq"]: int(x["prefix"]) for x in load(d, "exit.csv")}
    flags = int(r["mode"])
    joint = int(r.get("revision", 0)) in (3, 4, 5, 6) and flags & 8 and flags & 65536
    if joint:
        flags &= ~(262144 | 1)
    if flags & (1 << 30):
        reports = {
            x["seq"]: int(x["bitmap"])
            for x in load(d, "packets.csv")
            if x["event"] == "PC5_RX" and x["kind"] == "3"
        }
    for g in grants:
        t = float(g["time_s"]) * 1000
        released = 1 + (round(t, 5) - 3160) // p
        pending.extend(range(generation, int(released)))
        generation = int(released)
        frames_per_block = 610
        if int(r["mode"]) & (1 << 25):
            from coverage_guard.coding import parity

            frames_per_block = 602 + parity(r["mode"], g["seq"])
        for j in range(int(g["bitmap"]) // 600):
            finish = (
                t + 12 + (exits[g["seq"]] + (j + 1) * frames_per_block) * 0.243734286969 + reserve
            )
            nominal.append(finish)
            spare = p > 12 + 610 * 0.243734286969
            if flags & (1 << 30) and spare and (reports[g["seq"]] >> 24) & 7 == 7:
                finish -= 150
            if flags & (1 << 31) and flags & 1 and spare and (reports[g["seq"]] >> 24) & 7 == 3:
                finish -= 20
            loss_aware = (flags & (1 << 31)) and (flags & 2)
            if loss_aware:
                word = reports[g["seq"]]
                if j > 0 and (word >> 24) & 7 == 3 and (word >> 29) & 3 == 0:
                    finish += 340
            choice = pending[0]
            if scheduled:
                choice = next((i for i in pending if 4160 + p * i >= finish), choice)
            if advance_limit is not None:
                cap = advance_limit(g, len(src), generation)
                if (choice - len(src)) * p > cap:
                    choice = pending[0]
            debt_ms = 1000
            if int(r["mode"]) & (1 << 26):
                debt_ms = 1500
                if int(r["mode"]) & (1 << 27):
                    backlog_ms = len(pending) * p
                    debt_ms = min(1500, max(p, (9000 - backlog_ms) // 3))
            if flags & (1 << 28):
                remaining = float(r["deadline_s"]) * 1000 - t
                age = finish - 3160 - pending[0] * p
                if age <= 4500:
                    debt_ms = 3000 if flags & (1 << 29) else 1500
                elif spare or remaining <= 9000:
                    debt_ms = 0
                else:
                    allowance = 10500 if remaining > 24000 else 8500
                    debt_ms = max(0, min(1500, (allowance - len(pending) * p) // 3))
            if flags & (1 << 31) and not spare:
                quality = (reports[g["seq"]] >> 29) & 3
                work = len(pending) * p
                if quality == 1 and remaining > 9000 and work <= 6000:
                    debt_ms = max(debt_ms, 1800 if flags & 1 and age > 6750 else 2100)
                if flags & 1 and quality == 1 and work <= 4500 and age <= 4650:
                    debt_ms = max(debt_ms, 2700)
                if quality == 2 and work > 4500:
                    debt_ms = 0
            if loss_aware:
                stop = float(r["deadline_s"]) * 1000
                due = min(stop, 4160 + choice * p)
                next_slot = finish + 12 + frames_per_block * 0.243734286969
                if not spare and remaining > 2000 and age > 8500:
                    debt_ms = 0
                if not spare and remaining <= 2000 and finish <= due < next_slot:
                    debt_ms = max(debt_ms, 1200)
                if flags & 8 and len(nominal) > 10:
                    growth = finish - nominal[-11] - 10 * p
                    if not spare and growth > 900 and age <= 8500 and finish <= due < next_slot:
                        debt_ms = 3000
                    if spare and j > 0 and growth > 600 and age > 4300:
                        debt_ms = 0
                if finish > stop:
                    choice = pending[0]
            if int(r["mode"]) & 32768 and (len(src) - pending[0] + 1) * p > debt_ms:
                choice = pending[0]
            if loss_aware and flags & 16 and not flags & 262144:
                from capacity.capacity_model import predict, select
                from horizon.policy import Horizon

                if not j:
                    slow = len(src) >= 10 and t - grant_history[-10] > 2100
                    service_rate = predict(p, word, slow)
                grant_history.append(t)
                if flags & 8:
                    if horizon is None:
                        if int(r.get("plan", 0)) & 4:
                            from opportunity.window import Window

                            horizon = Window(p, bool(int(r["plan"]) & 8))
                        elif joint and int(r["mode"]) & 1:
                            from yield_control.yield_policy import AgeQueue

                            horizon = AgeQueue(p, min(5, int(r["revision"])))
                        else:
                            horizon = Horizon(p, 2 if joint else int(r.get("revision", 1)))
                    choice = horizon.choose(t, nominal[-1], word, j, pending)
                else:
                    choice = select(
                        p, t, nominal[-1], word, j, len(src), pending, service_rate,
                        t + 120000 if flags & 65536 else stop,
                    )
            x = admissions[len(src)]
            assert int(x["transport"]) == len(src) and int(x["released"]) == released
            assert (
                int(x["source"]) == choice and abs(float(x["time_s"]) * 1000 - t) < 1e-6
            )
            pending.remove(choice)
            src.append(choice)
    assert len(src) == len(set(src))
    events = load(d, "packets.csv")
    dec = [
        x
        for x in events
        if x["event"] == "DECODE_DONE" and float(x["time_s"]) <= float(r["deadline_s"])
    ]
    if scheduled:
        assert all(int(x["bitmap"]) - 2 == src[int(x["chunk"]) // 600] for x in dec)
    outstanding = set(range(int(r["generated"]) // 600)) - set(src)
    r.update(
        reordered=sum(i != v for i, v in enumerate(src)),
        admission=sha(d / "admission.csv"),
        wire=hashlib.sha256(
            str(
                [
                    (x["time_s"], x["target"], x["kind"], x["chunk"], x["bitmap"])
                    for x in events
                    if x["event"] == "WIRE_TX"
                ]
            ).encode()
        ).hexdigest(),
        decode_clock=hashlib.sha256(
            str([(x["time_s"], x["chunk"]) for x in dec]).encode()
        ).hexdigest(),
        overdue_at_admit=sum(
            float(x["time_s"]) * 1000 > 4160 + p * i for i, x in zip(src, admissions)
        ),
        oldest_pending_ms=round(
            max(
                [0]
                + [float(r["deadline_s"]) * 1000 - 3160 - i * p for i in outstanding]
            ),
            4,
        ),
        last5_tx_probes=sum(
            x["event"] == "PROBE_TX" and float(x["time_s"]) > float(r["deadline_s"]) - 5
            for x in events
        ),
    )
    return src


def one(job):
    r = run(job, binary=EXE, arms=ARMS, refill=True, ordering=order)
    r["mobility"] = sha(job[0][1] / "mobility.csv")
    print(
        "done",
        *(
            r[k]
            for k in [
                "case",
                "period_ms",
                "run",
                "arm",
                "goodput_mbps",
                "ontime_pct",
                "p95_ms",
                "tail_blocks",
                "last5_decoded",
                "decode_gap_s",
            ]
        ),
        flush=True,
    )
    return r


def inputs(names):
    base = {c["label"]: c for c in cases(ready())}
    out = []
    for name in names:
        if name == "R2_pass45":
            out.append(focus("pass45"))
        else:
            label, *layout = name.split("_")
            c = base[label]
            data = LOCAL.parent / "timely" / layout[0] if layout else LOCAL / label
            out.append(({**c, "label": name}, data, stream(c)))
    return out


def batch(name, groups, seeds):
    jobs = []
    for names, arms in groups:
        jobs.extend(
            (i, p, s, a)
            for i in inputs(names)
            for p in [150, 200]
            for s in seeds
            for a in arms
        )
    rows = []
    with ThreadPoolExecutor(int(os.getenv("JOBS", "12"))) as pool:
        for control in [True, False]:
            rows.extend(
                pool.map(one, [j for j in jobs if (j[-1] == "control") == control])
            )
    save(OUT / (name + ".csv"), rows)
    for s in dict.fromkeys(r["case"] for r in rows):
        for p in (150, 200):
            for a in ARMS:
                q = [
                    r
                    for r in rows
                    if r["case"] == s and r["period_ms"] == p and r["arm"] == a
                ]
                if q:
                    print(
                        s,
                        p,
                        a,
                        *(
                            round(mean(x[k] for x in q), 3)
                            for k in [
                                "goodput_mbps",
                                "ontime_pct",
                                "p95_ms",
                                "tail_blocks",
                                "decode_gap_s",
                            ]
                        ),
                    )


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("assertions required")
    if sys.argv[1] == "pilot":
        batch("pilot", PILOT, [391])
    elif sys.argv[1] == "coverage":
        from verify_timely import R5GROUP, TEST, confirm, gate

        assert gate() == sha(EXE)
        batch("coverage", R5GROUP, TEST)
        confirm()
    elif sys.argv[1] == "routes":
        from verify_timely import REST, TEST, confirm, read, validate

        assert confirm() == sha(EXE)
        batch("remaining", REST, TEST)
        validate(read("remaining"), REST, TEST)
    else:
        raise ValueError(sys.argv[1])

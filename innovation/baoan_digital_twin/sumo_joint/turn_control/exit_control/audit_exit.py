"""Check RSU decisions against received reports and match repairs to source grants."""

import csv
from collections import Counter

from design import OUT, R3, checked, plans
from experiment import ROOT, sha
from summary import save


def read(path):
    with path.open() as f:
        return list(csv.DictReader(f))


def verify_feedback(d, feedback):
    """Reconstruct the OBU code from local measurements at each report tick."""
    links = iter(read(d / "links.csv"))
    costs = iter(read(d / "cost.csv"))
    armed = False
    for turn, decision in zip(read(d / "turn.csv"), read(d / "decisions.csv"), strict=True):
        t = float(decision["t"])
        assert t == float(turn["t"])
        site = turn["site"]
        code = 0
        if int(turn["active"]):
            c = next(costs)
            l = next(links)
            assert t == float(l["t"]) == float(c["t"]) and site == c["chosen"] == l["site"]
            if site != "0":
                power = float(l["dbm" + site])
                delta = power - float(l["ema" + site])
                age = t - float(l["time" + site])
                assert age >= 0
                yaw = abs(float(turn["yaw"]))
                pressure = int(c["peak_debt"]) >= 60 or float(c["peak_loss"]) >= 0.1
                if (
                    pressure
                    and site == c["serving"]
                    and int(c["samples"]) >= 80
                    and t - float(c["last_data"]) < 0.5
                    and float(c["loss"]) > 0.02
                    and yaw > 0.15
                    and delta <= 0
                ):
                    armed = True
                if armed and yaw <= 0.22:
                    if power < -67.5 or (power < -66 and delta < -0.85):
                        code = 3
                    elif delta < -0.20 or age > 0.18:
                        code = 2
                    else:
                        code = 1
        if decision["seq"] in feedback:
            p = feedback[decision["seq"]]
            assert float(p["send_time_s"]) == t and (int(p["bitmap"]) >> 18) == code, (d, t, code)
    assert next(costs, None) is None and next(links, None) is None


def fits(k, start, prefix, reserve, capacity):
    n = min(65536 - start, k * 600)
    return prefix + reserve + n + (n * 8 + 599) // 600 + 2 * k <= capacity


def verify_limits(r, d, feedback, grants, repairs):
    verify_feedback(d, feedback)
    log = read(d / "exit.csv")
    assert len({x["seq"] for x in log}) == len(log)
    limits = {x["seq"]: x for x in log}
    assert grants.keys() <= limits.keys()
    edits = Counter()
    flags = int(r["method"][4:])
    for x in log:
        key = x["seq"]
        p = feedback[key]
        assert float(p["time_s"]) <= float(x["t"]) + 1e-8
        assert int(p["packet_bytes"]) == 32
        risk = int(x["risk"])
        count = int(p["bitmap"])
        assert risk == (count >> 18) & 3
        assert not risk or count & (1 << 17)
        start = int(x["issued"])
        last = int(p["chunk"])
        pending = []
        if (last & 127) * 600 < start:
            pending.append((int(key) >> 3) & 1023)
            for i in range(2):
                deficit = (last >> (7 + 10 * i)) & 1023
                if deficit and ((count >> (7 * i)) & 127) * 600 < start:
                    pending.append(deficit)
        assert int(x["pending"]) == len(pending) and int(x["debt"]) == sum(pending)
        prefix = int(x["prefix"])
        assert prefix == repairs[key] and 0 <= prefix <= sum(pending)
        fit = int(x["fit"])
        assert 0 <= fit <= (count >> 14) & 7
        cap = fit
        reserve = 0
        if risk:
            if flags & 1 and risk >= 2:
                cap = min(cap, 5 if flags & 8 else 3)
            if flags & 16 and risk == 1:
                cap = min(cap, 5)
            if flags & 2 and risk == 3:
                cap = 0
            if flags & 4:
                reserve = sum(pending) - prefix
                if risk >= 2:
                    reserve += min(600, 160 * max(1, len(pending)))
                if len(pending) > 1:
                    cap = min(cap, 1)
                if reserve:
                    before = cap
                    cap = max(
                        [0]
                        + [
                            k
                            for k in range(1, cap + 1)
                            if fits(k, start, prefix, reserve, int(x["capacity"]))
                        ]
                    )
                    edits["budget_cut"] += int(cap < before)
        assert reserve == int(x["reserve"]) and cap == int(x["limit"])
        assert (cap > 0) == (key in grants)
        if cap:
            assert int(grants[key]["chunk"]) == start
            assert int(grants[key]["bitmap"]) == min(65536 - start, cap * 600)
        edits["changed"] += int(cap < fit)
        edits["deferred"] += int(fit > 0 and not cap)
    return {k: edits[k] for k in ["changed", "deferred", "budget_cut"]}


def parse(r, name, blocks):
    d = ROOT / r["binary"][:16] / r["run"] / r["case"] / r["method"]
    assert sha(d / "packets.csv") == r["packet_sha256"]
    changes = []
    source = {}
    feedback = {}
    grants = {}
    repairs = Counter()
    decoded = set()
    for p in read(d / "packets.csv"):
        t = float(p["time_s"])
        seq = p["seq"]
        base = int(p["chunk"])
        if p["event"] == "PC5_RX" and p["kind"] == "3":
            feedback[seq] = p
        if p["event"] == "DECODE_DONE" and t <= float(r["deadline_s"]):
            assert base in source and base not in decoded
            decoded.add(base)
        target = int(p["target"])
        if p["event"] != "WIRE_TX" or not target:
            continue
        if not changes or changes[-1][1] != target:
            changes.append((t, target))
        n = int(p["bitmap"])
        if p["kind"] == "5":
            assert seq not in grants
            grants[seq] = p
            for b in range(base, base + n, 600):
                assert b not in source
                source[b] = {
                    "study": name,
                    "run": r["run"],
                    "method": r["method"],
                    "block": b // 600,
                    "first_s": t,
                    "ap": target,
                    "grant_blocks": (n + 599) // 600,
                    "before": 0,
                    "inside": 0,
                    "after": 0,
                }
        else:
            assert p["kind"] == "8" and base in source
            repairs[seq] += n
            source[base]["before" if t < 9.2 else "inside" if t < 14.3 else "after"] += n
    assert (
        len(changes) == int(r["switches"]) + 1
        and "-".join(str(a) for t, a in changes) == r["sites"]
    )
    assert sum(repairs.values()) == int(r["repair_frames"])
    assert sum(min(600, 65536 - b) for b in decoded) == int(r["decoded"])
    if r["case"] == R3 and name != "pilot":
        blocks.extend(dict(x, decoded=int(b in decoded)) for b, x in source.items())
    result = {k: r[k] for k in ["case", "run", "method", "packet_sha256"]}
    result.update(
        study=name,
        times="|".join(str(t) for t, _ in changes),
        changed="",
        deferred="",
        budget_cut="",
    )
    if r["method"].startswith("EXIT"):
        result.update(verify_limits(r, d, feedback, grants, repairs))
    return result


def run(names):
    blocks = []
    result = []
    for name in names:
        for r in checked(name):
            result.append(parse(r, name, blocks))
    save(OUT / "evidence.csv", result)
    save(OUT / "r3_blocks.csv", blocks)


if __name__ == "__main__":
    run(plans())

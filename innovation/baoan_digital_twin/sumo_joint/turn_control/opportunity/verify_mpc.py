"""Check identical external inputs and the original stage-13 acceptance rule."""

import csv
import sys
from statistics import mean

from design_mpc import ARMS, FLAGS, OUT, STAGES
from verify_due import key
from verify_loss import validate_pairs, verify_tables
from verify_rate import evaluate

FULL = "planner"


def read(name):
    with (OUT / (name + ".csv")).open() as f:
        return list(csv.DictReader(f))


def export(name, rows, write):
    if not write:
        assert read(name) == [{k: str(v) for k, v in row.items()} for row in rows], name
        return
    with (OUT / (name + ".csv")).open("w") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]), lineterminator="\n")
        w.writeheader()
        w.writerows(rows)


def matched(phase):
    # The repair decision reads the source ID. Only the pure queue ablation
    # should have invariant wire and decoder clocks.
    rows = validate_pairs(phase, STAGES, ARMS, read, "horizon", "slots")
    for r in rows:
        assert int(r["revision"]) == 6
        assert int(r["plan"]) == FLAGS.get(r["arm"], 0)
        if r["arm"] in ("capacity", "control", "dist", "rssi"):
            assert int(r["cut_source"]) == int(r["cut_extra"]) == 0
    return rows


def verify(phase, write=False):
    rows = matched(phase)
    fingerprint, ok = verify_tables(
        phase, write, rows, STAGES, read, export, "capacity", FULL, ("capacity", FULL)
    )
    checks = []
    for base, candidate in [
        ("capacity", FULL),
        ("horizon", FULL),
        ("joint_yield", FULL),
        ("joint_yield", "batch"),
        ("horizon", "slots"),
        ("slots", FULL),
        ("batch", "fixed_site"),
        ("fixed_site", FULL),
        ("fixed_rate", FULL),
    ]:
        checks.extend(
            dict(baseline=base, candidate=candidate, **r)
            for r in evaluate(rows, candidate, base)
        )
    export(phase + "_comparisons", checks, write)

    if phase == "target":
        return fingerprint, ok

    def metric(arm, c, field):
        return mean(
            float(x[field])
            for x in rows
            if x["arm"] == arm and x["case"] == c and x["period_ms"] == "150"
        )

    goals = []
    for c, field, sign in [("R4", "ontime_pct", 1), ("R6", "p95_ms", -1)]:
        for a in ("horizon", "joint_yield", *FLAGS):
            base, actual = metric("capacity", c, field), metric(a, c, field)
            goals.append(
                {
                    "case": c,
                    "arm": a,
                    "metric": field,
                    "capacity": round(base, 6),
                    "candidate": round(actual, 6),
                    "passed": int(sign * (actual - base) > 0),
                }
            )
    export(phase + "_objectives", goals, write)
    return fingerprint, ok and all(r["passed"] for r in goals if r["arm"] == FULL)


def subsets():
    small = {(key(r), r["arm"]): r for r in read("target")}
    for r in read("focus"):
        idx = key(r), r["arm"]
        if idx in small:
            assert r == small.pop(idx)
    assert not small


def gate():
    from replay_mpc import verify as replay

    first, _ = verify("target")
    digest, ok = verify("focus")
    subsets()
    for phase in ("target", "focus"):
        replay(phase)
    if first != digest or not ok:
        raise ValueError("Focus failed. Do not start the six-route study.")
    return digest


if __name__ == "__main__":
    phase = sys.argv[1]
    if "--audit" in sys.argv:
        from audit_conf import audit_phase

        audit_phase(
            phase, matched, export, reference="capacity", forecasts=("capacity", FULL)
        )
    digest, ok = verify(phase, "--write" in sys.argv)
    print(phase, "gate", ok)
    if phase == "routes":
        assert digest == gate()

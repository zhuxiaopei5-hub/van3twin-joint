"""Trace timing, paired deadlines, short reversals and independent predictions."""

import sys

from audit_due import count
from audit_rate import pacing
from forecast_audit import inspect
from verify_conf import export, matched
from verify_due import key


def run(phase):
    audit_phase(phase, matched, export, fifo_ids=True)


def audit_phase(
    phase,
    load_rows,
    save,
    *,
    fifo_ids=False,
    reference="rate",
    forecasts=("rate", "conf"),
):
    out = []
    baseline = {}
    fifo = []
    for r in sorted(load_rows(phase), key=lambda x: x["arm"] != reference):
        states, worst = count(r, phase)
        if r["arm"] == reference:
            baseline[key(r)] = states
        if (
            fifo_ids
            and phase == "routes"
            and r["period_ms"] == "150"
            and r["arm"] in ("control", "rssi", "dist")
        ):
            fifo.append(
                {
                    **{k: r[k] for k in ("case", "period_ms", "run", "arm", "binary")},
                    "on_time_ids": " ".join(
                        str(i) for i, state in enumerate(states) if state == "ok"
                    ),
                }
            )
        pairs = list(zip(baseline[key(r)], states, strict=True))
        out.append(
            {
                **{k: r[k] for k in ("case", "period_ms", "run", "arm", "binary")},
                **{
                    k: states.count(k)
                    for k in (
                        "ok",
                        "expired_at_admit",
                        "late_in_flight",
                        "unissued",
                        "undecoded",
                    )
                },
                "rescued": sum(a != "ok" and b == "ok" for a, b in pairs),
                "displaced": sum(a == "ok" and b != "ok" for a, b in pairs),
                "worst_ms": round(worst, 3),
                **pacing(r),
            }
        )
    if fifo:
        save(phase + "_fifo", fifo, True)
    save(phase + "_audit", out, True)
    save(
        phase + "_forecast",
        [a for r in load_rows(phase) if r["arm"] in forecasts for a in inspect(r)],
        True,
    )
    print(phase, len(out), "traces reconciled")


if __name__ == "__main__":
    run(sys.argv[1])

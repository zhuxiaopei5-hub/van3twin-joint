"""Offline consistency checks for conditional replay and forecast observations."""

import sys
from statistics import mean

from verify_rate import export, key, matched, read


def summary(phase, write):
    rows = {(key(r), r["arm"]): r for r in matched(phase)}
    audit = {(key(r), r["arm"]): r for r in read(phase + "_audit")}
    assert set(audit) == set(rows)
    replay = read(phase + "_replay")
    expected = {k for k in rows if k[1] in ("age", "instant", "rate")}
    for a in replay:
        k = key(a), a["arm"]
        expected.remove(k)
        r = rows[k]
        assert r["binary"] == a["binary"] and r["eligible"] == a["eligible"]
        assert sum(int(a[b + "_repair"]) for b in ("strong", "mid", "weak")) == int(
            r["repair_tx"]
        )
        assert 600 * sum(
            int(a[b + "_blocks"]) for b in ("strong", "mid", "weak")
        ) == int(r["issued"])
        assert 0 <= int(a["changed_slots"]) <= int(r["issued"]) // 600
        assert 0 <= int(a["replay_ok"]) <= int(r["eligible"])
        assert round(100 * int(a["replay_ok"]) / int(r["eligible"]), 6) == float(
            a["replay_pct"]
        )
        assert int(r["ontime"]) - int(a["replay_ok"]) == int(a["queue_delta_blocks"])
        assert round(float(r["p95_ms"]) - float(a["replay_p95_ms"]), 3) == float(
            a["queue_delta_ms"]
        )
        if a["period_ms"] == "200" or a["arm"] == "age":
            assert (
                int(a["changed_slots"])
                == int(a["queue_delta_blocks"])
                == float(a["queue_delta_ms"])
                == 0
            )
    assert not expected
    forecast = read(phase + "_forecast")
    expected = {(k, q) for k in rows if k[1] in ("rate", "instant") for q in range(3)}
    for a in forecast:
        k = key(a), a["arm"]
        expected.remove((k, int(a["quality"])))
        assert a["binary"] == rows[k]["binary"]
        assert (
            0
            <= int(a["weak"])
            <= int(a["observed"])
            <= int(a["reports"])
            <= int(rows[k]["decisions"])
        )
        assert min(float(a[k]) for k in ["abs_error", "hold_error"]) >= 0
        if a["arm"] == "instant":
            assert a["abs_error"] == a["hold_error"]
    assert not expected
    totals = []
    quality = []
    for p in ("150", "200"):
        for arm in ("age", "instant", "rate"):

            def subset(data, p=p, arm=arm):
                return [a for a in data if a["period_ms"] == p and a["arm"] == arm]

            g = subset(replay)
            if not g:
                continue
            d = subset(audit.values())
            totals.append(
                dict(
                    period_ms=p,
                    arm=arm,
                    n=len(g),
                    **{
                        name: sum(int(r[name]) for r in d)
                        for name in (
                            "ok",
                            "unissued",
                            "undecoded",
                            "expired_at_admit",
                            "late_in_flight",
                            "rescued",
                            "displaced",
                            "fast",
                            "normal",
                            "slow",
                            "shortened",
                        )
                    },
                    **{
                        name: round(mean(float(r[name]) for r in d), 6)
                        for name in ("issued_mbps", "worst_ms", "mean_gap_ms")
                    },
                    **{
                        name: round(mean(float(r[name]) for r in g), 6)
                        for name in (
                            "replay_pct",
                            "replay_p95_ms",
                            "queue_delta_blocks",
                            "queue_delta_ms",
                        )
                    },
                )
            )
            if arm == "age":
                continue
            for q in ("0", "1", "2", "all"):
                samples = [x for x in subset(forecast) if q in (x["quality"], "all")]
                report, n, weak = [
                    sum(int(x[k]) for x in samples)
                    for k in ("reports", "observed", "weak")
                ]
                if not report:
                    continue
                quality.append(
                    dict(
                        period_ms=p,
                        arm=arm,
                        quality=q,
                        reports=report,
                        n=n,
                        weak=weak,
                        weak_pct=round(weak * 100 / n, 4) if n else "",
                        **{
                            k: round(sum(float(x[field]) for x in samples) / n, 6)
                            if n
                            else ""
                            for k, field in [
                                ("forecast_mae", "abs_error"),
                                ("hold_mae", "hold_error"),
                            ]
                        },
                    )
                )
    export(phase + "_effects", totals, write)
    export(phase + "_quality", quality, write)


if __name__ == "__main__":
    for phase in [x for x in sys.argv[1:] if not x.startswith("--")]:
        summary(phase, "--write" in sys.argv)

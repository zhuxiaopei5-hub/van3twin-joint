"""Validate the reduced per-source and counterfactual tables without simulator caches."""

from statistics import mean

from verify_coverage import read as prior
from verify_due import export, key, matched, read


def verify(phase, write=False):
    rows = (
        matched(phase)
        if phase != "prior"
        else [r for r in prior("routes") if r["arm"] == "joint"]
    )
    idx = {(key(x), x["arm"]): x for x in rows}
    left = set(idx)
    for x in read(phase + "_audit"):
        pair = (key(x), x["arm"])
        left.remove(pair)
        row = idx[pair]
        ref = idx[key(x), "joint"]
        for k in (
            "ok",
            "unissued",
            "undecoded",
            "expired_at_admit",
            "late_in_flight",
            "rescued",
            "displaced",
        ):
            assert int(x[k]) >= 0
        assert (
            x["eligible"] == row["eligible"]
            and x["ok"] == row["ontime"]
            and x["unissued"] == row["unissued_eligible"]
        )
        assert sum(
            int(x[k])
            for k in (
                "ok",
                "unissued",
                "undecoded",
                "expired_at_admit",
                "late_in_flight",
            )
        ) == int(row["eligible"])
        assert int(x["ok"]) - int(ref["ontime"]) == int(x["rescued"]) - int(
            x["displaced"]
        )
        assert int(x["displaced"]) <= int(ref["ontime"]) and int(x["rescued"]) <= int(
            x["ok"]
        )
        assert float(x["worst_decoded_ms"]) >= float(row["p95_ms"])
    assert not left
    if phase == "prior":
        keys = {key(r) for r in rows}
        for x in read("prior_bound"):
            keys.remove(key(x))
            ref = idx[key(x), "joint"]
            assert x["delivered"] == ref["ontime"] and x["eligible"] == ref["eligible"]
            assert (
                int(x["delivered"])
                <= int(x["adaptive"])
                <= int(x["three_sec"])
                <= int(x["eligible"])
            )
        assert not keys
    modes = ("one", "fixed", "strict", "due")
    left = {(key(r), a) for r in rows if r["arm"] == "joint" for a in modes}
    replay = read(phase + "_replay")
    for x in replay:
        pair = (key(x), x["arm"])
        left.remove(pair)
        assert x["eligible"] == idx[key(x), "joint"]["eligible"]
        assert round(100 * int(x["ontime"]) / int(x["eligible"]), 6) == float(
            x["ontime_pct"]
        )
        assert int(x["online_match"]) == int(pair in idx)
        if pair in idx:
            assert all(x[k] == idx[pair][k] for k in ["ontime", "p95_ms", "ontime_pct"])
    assert not left
    groups = []
    for p in ("150", "200"):
        for a in ("joint", *modes):
            data = rows if a == "joint" else replay
            selected = [x for x in data if x["period_ms"] == p and x["arm"] == a]
            groups.append(
                {
                    "period_ms": p,
                    "arm": a,
                    "n": len(selected),
                    "online": int(
                        a == "joint" or all(int(r["online_match"]) for r in selected)
                    ),
                    **{
                        k: round(mean(float(r[k]) for r in selected), 6)
                        for k in ("ontime_pct", "p95_ms")
                    },
                }
            )
    export(phase + "_replay_means", groups, write)
    print(phase, "source counts and offline replay verified")


if __name__ == "__main__":
    import sys

    for phase in ("prior", "focus", "routes"):
        verify(phase, "--write" in sys.argv)

"""Separate policy differences from differences that reached an actual grant."""

from continuous.stream_audit import load
from decision import replay
from summary import save
from turn_build import ROOT, sha
from verify_net import OUT, read


def directory(r):
    return (
        ROOT
        / r["binary"][:16]
        / r["period_ms"]
        / r["run"]
        / r["case"]
        / r["arm"]
        / r["method"]
    )


def actions(r):
    d = directory(r)
    assert (
        sha(d / "action.csv") == r["actions"]
        and sha(d / "packets.csv") == r["packet_sha256"]
    )
    a = load(d, "action.csv")
    grants = {}
    repairs = set()
    for x in load(d, "packets.csv"):
        if x["event"] != "WIRE_TX" or not int(x["target"]):
            continue
        tick = int(x["seq"]) // 8192
        assert x["target"] == a[tick]["site"]
        assert float(a[tick]["time"]) <= float(x["time_s"])
        if x["kind"] == "5":
            assert tick not in grants and 0 < int(x["bitmap"]) <= 600 * int(
                a[tick]["limit"]
            )
            grants[tick] = (x["target"], int(x["bitmap"]))
        else:
            assert x["kind"] == "8"
            repairs.add(tick)
    assert len(grants) == int(r["grants"])
    return a, grants, repairs


def compare(data):
    base = {
        (r["case"], r["period_ms"], r["run"]): r for r in data if r["arm"] == "no_geom"
    }
    output = []
    for r in data:
        if r["arm"] != "net":
            continue
        key = r["case"], r["period_ms"], r["run"]
        other = base.pop(key)
        assert (
            other["observations"] == r["observations"]
            and other["schedule"] == r["schedule"]
        )
        a, g, repairs = actions(r)
        b, h, other_repairs = actions(other)
        assert len(a) == len(b) == int(r["decisions"])
        assert all(
            x["time"] == y["time"]
            and x["now"] == y["now"]
            and x["future"] == y["future"]
            for x, y in zip(a, b)
        )
        sites = {t for t in range(len(a)) if a[t]["site"] != b[t]["site"]}
        limits = {t for t in range(len(a)) if a[t]["limit"] != b[t]["limit"]}
        differing = sites | limits
        if not differing:
            assert g == h and repairs == other_repairs
            assert all(
                r[k] == other[k]
                for k in ("goodput_mbps", "switches", "repair_tx", "ontime_pct")
            )
        output.append(
            {
                "case": key[0],
                "period_ms": key[1],
                "run": key[2],
                **replay(r, directory(r), a),
                "net_actions": r["actions"],
                "other_actions": other["actions"],
                "different_site_ticks": len(sites),
                "different_limit_ticks": len(limits),
                "different_decisions": len(differing),
                "used_different_decisions": len(
                    differing & (g.keys() | h.keys() | repairs | other_repairs)
                ),
                "different_new_grants": sum(
                    g.get(t) != h.get(t) for t in g.keys() | h.keys()
                ),
                "deferred_new_ticks": sum(
                    int(x["site"]) > 0 and x["limit"] == "0" for x in a
                ),
                "combined_grants": len(g.keys() & repairs),
                "combined_without_geometry": len(h.keys() & other_repairs),
            }
        )
    assert not base
    return output


if __name__ == "__main__":
    save(OUT / "effects.csv", compare(read("validation") + read("routes")))

"""Measure responses to the 300 ms truth injection, downstream of the controller."""

from run_oracle import EXE, ID, ROOT, baseline, save, sha
from trace_audit import directory, table


def profile(r, arm):
    d = (
        directory(r)
        if arm == "loss"
        else ROOT / sha(EXE)[:16] / r["period_ms"] / r["run"] / r["case"] / arm / "raw"
    )
    packets = table(d / "packets.csv")
    reports = [
        x
        for x in packets
        if x["event"] == "PC5_TX" and x["kind"] == "3" and (int(x["target"]) & 7)
    ]
    grants = [
        x
        for x in packets
        if x["event"] == "WIRE_TX" and x["kind"] == "5" and int(x["target"])
    ]
    tier = [(int(x["bitmap"]) >> 29) & 3 for x in reports]
    sizes = [int(x["bitmap"]) // 600 for x in grants]
    fec = [(int(x["seq"]) >> 13) & 3 for x in grants]
    return {
        **{k: r[k] for k in ID},
        "arm": arm,
        "reports": len(reports),
        "fast": tier.count(1),
        "slow": tier.count(2),
        "one_cap": sum((int(x["bitmap"]) >> 18) & 7 == 1 for x in reports),
        "refill_allowed": sum(bool((int(x["bitmap"]) >> 24) & 7) for x in reports),
        "issued_blocks": sum(sizes),
        "grants": len(sizes),
        "single": sizes.count(1),
        "extra_fec": sum(k * (0, 24, 56)[t] for k, t in zip(sizes, fec, strict=True)),
        "packet_hash": sha(d / "packets.csv"),
    }


if __name__ == "__main__":
    save(
        "decisions",
        [profile(r, a) for r in baseline() for a in ("loss", "power", "look")],
    )

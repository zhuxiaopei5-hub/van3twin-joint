"""Draw one panel for each independent comparison. Positive always favours joint."""

import sys
from pathlib import Path

from plot_urgent import GRAY, GREEN, NAVY, RED, plt, setup
from verify_coverage import OUT, read


def plot(phase):
    setup()
    rows = read(phase + "_paired")
    if phase == "validation":
        scenes = ["R3", "R4", "all"]
        title = "R3 和 R4 关键区间验证"
        labels = ["仅调度", "仅冗余", "上版", "RSSI"]
        keys = ["advance", "coded", "extended", "rssi"]
        gap = "critical_gap_s"
    else:
        scenes = ["R1", "R2", "R3", "R4", "R5_dual", "R6", "all"]
        title = "宝安六路线全程对照"
        labels = ["工程方案", "DIST", "上版", "RSSI"]
        keys = ["control", "dist", "extended", "rssi"]
        gap = "max_gap_s"
    fig, axes = plt.subplots(1, 3, figsize=(12.6, 6.9))
    fig.subplots_adjust(top=0.775, bottom=0.12, left=0.13, right=0.98, wspace=0.26)
    fig.text(
        0.027,
        0.925,
        title + "   /   联合策略相对各基线的平均变化",
        fontsize=18,
        weight="bold",
    )
    fig.text(
        0.027,
        0.864,
        "每个基线的上行表示高负载（150 ms），下行表示低负载（200 ms）。正数表示联合策略改善，负数表示退化。",
        fontsize=11,
        color=GRAY,
    )
    for ax, k, label, sign in zip(
        axes,
        ["goodput_mbps", gap, "non_payload"],
        [
            "有效吞吐增加量  /  Mbps",
            "最长解码间隔缩短量  /  s",
            "非载荷帧减少量  /  千帧",
        ],
        [1, -1, -0.001],
    ):
        data = {
            (r["baseline"], r["period_ms"]): sign * float(r["delta"])
            for r in rows
            if r["scene"] == "all" and r["metric"] == k
        }
        maxabs = max(abs(x) for x in data.values()) or 1
        ax.set_title(label, fontsize=12.5, pad=14, weight="bold", color=NAVY)
        ax.set_xlim(-1.52 * maxabs, 1.52 * maxabs)
        ax.set_ylim(-0.62, 10.7)
        ax.set_xticks([])
        ax.axvline(0, c="#abbecb", lw=1, zorder=1)
        ticks = []
        for i, base in enumerate(keys):
            y = 9.85 - 3 * i
            if i:
                ax.axhline(y + 1, c="#e4eaef", lw=1, zorder=0)
            for j, p in enumerate(("150", "200")):
                t = y - j
                ticks.append(t)
                v = data[base, p]
                color = GREEN if v >= 0 else RED
                ax.barh(t, v, 0.60, color=color, zorder=2, alpha=1 if not j else 0.69)
                ax.text(
                    v + (0.04 if v >= 0 else -0.04) * maxabs,
                    t,
                    f"{v:+.3f}",
                    va="center",
                    ha="left" if v >= 0 else "right",
                    color=color,
                    fontsize=10.3,
                )
        ax.spines["bottom"].set_visible(False)
        ax.tick_params(axis="y", length=0)
        ax.set_yticks(
            ticks,
            labels=[b + "  " + p for b in labels for p in ("高", "低")]
            if ax == axes[0]
            else [""] * 8,
        )
    n = (len(scenes) - 1) * 5
    fig.text(
        0.027,
        0.043,
        f"每档 {n} 对，按路线和运行号等权平均。非载荷帧包括首次校验、尾帧和实际补发帧。",
        color=GRAY,
        fontsize=10,
    )
    path = Path(OUT) / (phase + ".svg")
    fig.savefig(path, metadata={"Date": None})
    path.write_text("".join(x.rstrip() + "\n" for x in path.read_text().splitlines()))
    fig.savefig(path.with_suffix(".png"), dpi=140)
    plt.close(fig)


if __name__ == "__main__":
    for phase in sys.argv[1:]:
        plot(phase)

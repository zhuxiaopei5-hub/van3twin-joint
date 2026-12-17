"""Plot measured deltas without combining unlike objectives into one score."""

import os

import matplotlib as mpl
import matplotlib.pyplot as plt
from metrics import BENDS, OUT, read


def plot():
    font = os.getenv("BAOAN_FONT", "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc")
    if os.path.isfile(font):
        mpl.font_manager.fontManager.addfont(font)
        mpl.rcParams["font.family"] = mpl.font_manager.FontProperties(fname=font).get_name()
    mpl.rcParams["svg.hashsalt"] = "baoan-cost"
    mpl.rcParams["axes.unicode_minus"] = False
    ink = "#1a3650"
    colors = ["#00796b", "#ae5620"]
    fig, axes = plt.subplots(1, 4, figsize=(12.8, 6.2))
    fig.subplots_adjust(left=0.144, right=0.987, top=0.745, bottom=0.135, wspace=0.18)
    fig.text(0.04, 0.914, "转弯窗口内的切换与交付变化", fontsize=19, color=ink, weight="bold")
    fig.text(
        0.04,
        0.849,
        "运行号 201–205，每个窗口做 5 次配对。图中数值为联合方案 COST29887 减去各对照方案的均值。",
        color=ink,
        fontsize=11,
    )
    groups = BENDS + ["turn"]
    labels = [
        "R1 第一次",
        "R3 左转",
        "R4 第一次",
        "R4 第二次",
        "R5 第一次",
        "R6 第一次",
        "R6 第二次",
        "七窗口平均",
    ]
    rows = {
        (r["group"], r["control"], r["metric"]): float(r["delta"])
        for r in read("paired")
        if r["group"] in groups and r["control"] in ["LINK63", "RSSI"]
    }
    for j, (key, title) in enumerate(
        [
            ("switches", "切换次数 ↓"),
            ("repair_tx", "补发帧数 ↓"),
            ("turn_decoded", "弯中解码帧 ↑"),
            ("decoded_pct", "窗口解码率（百分点）↑"),
        ]
    ):
        ax = axes[j]
        ax.set_title(title, fontsize=11, color=ink, pad=11)
        extent = max(abs(rows[g, k, key]) for k in ["LINK63", "RSSI"] for g in groups) or 1
        ax.set_xlim(-1.65 * extent, 1.65 * extent)
        ax.set_ylim(7.55, -0.55)
        ax.axvline(0, color="#81909e", lw=0.85)
        ax.axhspan(6.52, 7.5, color="#eef3f6")
        ax.set_xticks([])
        ax.set_yticks(range(8), labels if j == 0 else [""] * 8, color=ink, fontsize=10.4)
        ax.tick_params(length=0)
        ax.spines[:].set_visible(False)
        for i, g in enumerate(groups):
            ax.axhline(i - 0.5, color="#d6e1e5", lw=0.6)
            for k, method in enumerate(["LINK63", "RSSI"]):
                delta = rows[g, method, key]
                y = i + (k - 0.5) * 0.39
                ax.plot([0, delta], [y, y], color=colors[k], lw=1.4)
                ax.plot(delta, y, marker="o" if k == 0 else "D", ms=5, color=colors[k])
                value = f"{delta:+.2f}".rstrip("0").rstrip(".") if delta else "0"
                ax.annotate(
                    value,
                    (delta, y),
                    xytext=(6 if delta >= 0 else -6, 0),
                    textcoords="offset points",
                    ha="left" if delta >= 0 else "right",
                    va="center",
                    color=colors[k],
                    fontsize=9,
                )
    fig.text(
        0.04,
        0.058,
        "绿色圆点   对比 LINK63          棕色菱形   对比 RSSI          ↓ 越低越好，↑ 越高越好。R4、R5、R6 第一次右转共享进场路段。",
        fontsize=10,
        color=ink,
    )
    fig.savefig(OUT / "tradeoff.png", dpi=170)
    target = OUT / "tradeoff.svg"
    fig.savefig(target, metadata={"Date": None})
    target.write_text("".join(line.rstrip() + "\n" for line in target.read_text().splitlines()))
    plt.close(fig)


if __name__ == "__main__":
    plot()

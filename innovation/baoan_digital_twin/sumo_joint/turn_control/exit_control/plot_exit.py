"""Plot the held-out R3 phase audit and paired turnaround-window effects."""

import os
from statistics import mean

import matplotlib as mpl
import matplotlib.pyplot as plt
from design import CANDIDATE, OUT, read
from stability.metrics import BENDS, LATCH


def plot():
    font = os.getenv("BAOAN_FONT", "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc")
    if os.path.isfile(font):
        mpl.font_manager.fontManager.addfont(font)
        mpl.rcParams["font.family"] = mpl.font_manager.FontProperties(fname=font).get_name()
    mpl.rcParams.update({"svg.hashsalt": "baoan-exit", "axes.unicode_minus": False})
    navy = "#15354c"
    green = "#007967"
    warm = "#ab4d21"
    grey = "#496174"
    fig = plt.figure(figsize=(12.5, 6.5))
    fig.text(0.05, 0.907, "出弯后的补发开销与整窗交付", color=navy, fontsize=20, weight="bold")
    fig.text(
        0.05,
        0.846,
        "独立全路线批次  /  运行号 231–235，每个窗口 5 次配对。右侧为 EXIT23 减去上一版 COST226495 的均值。",
        color=grey,
        fontsize=11,
    )
    rows = read("phases")
    ax = fig.add_axes([0.076, 0.217, 0.336, 0.478])
    ax.set_title("R3 左转各阶段的补发授权（帧）", loc="left", fontsize=12, color=navy, pad=20)
    groups = ["RSSI", "LINK63", LATCH, CANDIDATE]
    colors = ["#a6bfd2", "#f2c375", green]
    totals = [0.0] * 4
    for k, (field, label) in enumerate(
        [("before", "弯前"), ("inside", "弯中"), ("after", "出弯后")]
    ):
        data = [
            mean(int(r[field]) for r in rows if r["method"] == m and r["study"] == "full")
            for m in groups
        ]
        ax.bar(range(4), data, bottom=totals, width=0.66, color=colors[k], label=label)
        for i, value in enumerate(data):
            if k == 2:
                ax.text(
                    i,
                    totals[i] + value / 2,
                    f"{value:,.0f}",
                    ha="center",
                    va="center",
                    color="white",
                    fontsize=10,
                    weight="bold",
                )
            totals[i] += value
    for i, value in enumerate(totals):
        ax.text(i, value + 120, f"{value:,.0f}", ha="center", color=navy, fontsize=10)
    ax.set_ylim(0, max(totals) * 1.15)
    ax.set_xticks(range(4), groups, fontsize=9)
    ax.legend(loc="upper center", bbox_to_anchor=(0.5, -0.085), ncol=3, frameon=False, fontsize=9)
    ax.spines[:].set_visible(False)
    ax.tick_params(length=0, colors=grey)
    ax.set_axisbelow(True)
    ax.grid(axis="y", color="#e1eaef")
    pairs = {
        (r["group"], r["metric"]): float(r["delta"])
        for r in read("paired")
        if r["control"] == LATCH
    }
    labels = [
        "R1 第一次",
        "R3 左转",
        "R4 第一次",
        "R4 第二次",
        "R5 第一次",
        "R6 第一次",
        "R6 第二次",
        "平均",
    ]
    for j, (key, title) in enumerate(
        [("repair_tx", "实际补发帧数 ↓"), ("decoded_pct", "解码率（百分点）↑")]
    ):
        ax = fig.add_axes([0.529 + j * 0.24, 0.192, 0.197, 0.529])
        ax.set_title(title, color=navy, fontsize=12, pad=8)
        values = [pairs["full_" + c, key] for c in BENDS] + [pairs["turns", key]]
        bound = max(map(abs, values)) or 1
        ax.set_xlim(-bound * 2.3, bound * 1.8)
        ax.set_ylim(7.55, -0.55)
        ax.axvline(0, color="#8499a9", lw=1)
        ax.set_yticks(range(8), labels if j == 0 else [""] * 8, fontsize=10, color=navy)
        ax.set_xticks([])
        ax.spines[:].set_visible(False)
        ax.tick_params(length=0)
        ax.axhspan(6.52, 7.5, color="#eaf2f6", zorder=-1)
        for i, x in enumerate(values):
            color = grey if not x else green if (x > 0) == bool(j) else warm
            ax.axhline(i - 0.5, color="#dfe8ec", lw=0.7)
            ax.plot([0, x], [i, i], lw=2, color=color)
            ax.scatter([x], [i], s=34, c=color, zorder=3)
            text = f"{x:+,.{1 if j == 0 else 2}f}" if x else "0"
            ax.annotate(
                text,
                (x, i),
                xytext=(6 if x >= 0 else -6, 0),
                textcoords="offset points",
                va="center",
                ha="left" if x >= 0 else "right",
                color=color,
                fontsize=9,
            )
    fig.text(
        0.05,
        0.045,
        "左图按路侧授权时刻划分阶段。右图绿色为改善，棕色为回退。R4、R5、R6 的第一次右转共享进场路段。",
        color=grey,
        fontsize=10,
    )
    fig.savefig(OUT / "exit.png", dpi=140)
    svg = OUT / "exit.svg"
    fig.savefig(svg, metadata={"Date": None})
    svg.write_text("".join(line.rstrip() + "\n" for line in svg.read_text().splitlines()))
    plt.close(fig)


if __name__ == "__main__":
    plot()

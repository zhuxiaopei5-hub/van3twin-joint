"""Plot paired goodput deltas by comparator, using the six-route batch only."""

import os

import matplotlib as mpl

mpl.use("Agg")
import matplotlib.pyplot as plt
from stream_report import OUT, ROUTES, read


def main():
    font = os.getenv("BAOAN_FONT", "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc")
    if os.path.isfile(font):
        mpl.font_manager.fontManager.addfont(font)
        mpl.rcParams["font.family"] = mpl.font_manager.FontProperties(fname=font).get_name()
    mpl.rcParams.update({"svg.hashsalt": "baoan-stream", "axes.unicode_minus": False})
    navy = "#15354c"
    grey = "#526c80"
    fig = plt.figure(figsize=(12, 6.8))
    fig.text(
        0.05,
        0.912,
        "宝安持续业务  |  出弯调度对全程有效吞吐的影响",
        color=navy,
        fontsize=20,
        weight="bold",
    )
    fig.text(
        0.05,
        0.85,
        "每个点取同一路线、同一负载下 5 次配对差的均值。横轴单位为 Mbps，向右表示 EXIT55 更快。",
        color=grey,
        fontsize=11,
    )
    pairs = {
        (r["control"], r["group"], r["period_ms"]): float(r["delta"])
        for r in read("paired")
        if r["method"] == "EXIT55" and r["metric"] == "goodput_mbps"
    }
    for i, (control, title, limits) in enumerate(
        [
            ("RSSI", "与接收信号强度选站 RSSI 相比", (-0.25, 4.9)),
            ("COST226495", "与已有工程方案 COST226495 相比", (-0.98, 0.55)),
        ]
    ):
        ax = fig.add_axes([0.09 + 0.49 * i, 0.19, 0.37, 0.53])
        ax.set_title(title, loc="left", color=navy, pad=13, fontsize=13)
        ax.set_xlim(*limits)
        ax.set_ylim(6.5, -0.6)
        ax.axhspan(5.5, 6.5, color="#eef3f7")
        ax.set_yticks(range(7), ROUTES + ["均值"])
        ax.spines[:].set_visible(False)
        ax.tick_params(colors=grey, length=0, pad=7)
        ax.grid(axis="x", color="#e1eaf1")
        ax.axvline(0, color="#8da2b2", lw=1.2)
        for p, label, dy, color in [
            ("200", "52.22 Mbps", -0.18, "#007e72"),
            ("150", "69.63 Mbps", 0.18, "#b54a23"),
        ]:
            for j, case in enumerate([*ROUTES, "routes"]):
                value = pairs[control, case, p]
                ax.plot([0, value], [j + dy] * 2, color=color, alpha=0.55, lw=2)
                ax.scatter(
                    [value], [j + dy], color=color, s=31, label=label if not j else None, zorder=4
                )
                ax.annotate(
                    f"{value:+.2f}" if value else "0.00",
                    (value, j + dy),
                    xytext=(7 if value >= 0 else -7, 0),
                    textcoords="offset points",
                    color=color,
                    fontsize=9.5,
                    va="center",
                    ha="right" if value < 0 else "left",
                )
    fig.legend(
        *ax.get_legend_handles_labels(),
        loc="upper right",
        bbox_to_anchor=(0.96, 0.829),
        ncol=2,
        frameon=False,
        fontsize=10,
    )
    fig.text(
        0.05,
        0.064,
        "运行号 251–255   ·   统计包含全部末段断流记录   ·   两图横轴刻度不同   ·   独立的货车遮挡试验未计入本图",
        fontsize=10,
        color=grey,
    )
    fig.savefig(OUT / "stream.png", dpi=150)
    svg = OUT / "stream.svg"
    fig.savefig(svg, metadata={"Date": None})
    svg.write_text("\n".join(line.rstrip() for line in svg.read_text().splitlines()) + "\n")
    plt.close(fig)


if __name__ == "__main__":
    main()

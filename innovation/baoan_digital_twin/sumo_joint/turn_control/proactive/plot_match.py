"""Show both the total gain and the incremental effect of predictive inputs."""

import os

import matplotlib as mpl

mpl.use("Agg")
import matplotlib.pyplot as plt
from report_match import OUT, SCENES, read


def main():
    font = os.getenv("BAOAN_FONT", "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc")
    if os.path.isfile(font):
        mpl.font_manager.fontManager.addfont(font)
        mpl.rcParams["font.family"] = mpl.font_manager.FontProperties(fname=font).get_name()
    mpl.rcParams.update({"svg.hashsalt": "matched-R2", "axes.unicode_minus": False})
    data = {
        (r["scene"], r["control"], r["metric"]): float(r["delta"])
        for r in read("paired")
        if r["arm"] == "joint" and r["period_ms"] == "150"
    }
    fig = plt.figure(figsize=(12.5, 6.5))
    dark = "#15354c"
    gray = "#556c7f"
    fig.text(0.045, 0.91, "动态遮挡下的主动切换与传输调度", fontsize=20, color=dark, weight="bold")
    fig.text(
        0.045,
        0.847,
        "R2 高负载 69.63 Mbps   /   同一组观测与探测计划，每个场景 5 对运行。正值代表新方案表现更好。",
        fontsize=11,
        color=gray,
    )
    colors = ["#577796", "#007865", "#bc552c"]
    names = ["原跟车", "侧方经过 45 m", "侧方经过 70 m"]
    labels = ["RSSI", "DIST", "工程方案", "仅当前遮挡", "仅链路判断"]
    controls = ["rssi", "dist", "control", "persist", "radio"]
    for j, (metric, title, factor) in enumerate(
        [("goodput_mbps", "有效吞吐增加量（Mbps）", 1), ("repair_tx", "实际补发减少量（帧）", -1)]
    ):
        ax = fig.add_axes([0.133 + 0.456 * j, 0.19, 0.35, 0.488])
        ax.set_title(title, color=dark, fontsize=13, loc="left", pad=12)
        ax.set_yticks(range(5), labels)
        ax.set_ylim(4.46, -0.46)
        ax.spines[:].set_visible(False)
        ax.tick_params(colors=gray, length=0, pad=7)
        ax.grid(axis="x", color="#e3ebef")
        ax.axvline(0, color="#8195a4", lw=1)
        ax.axhline(2.5, color="#c2d0d8", lw=1, ls="--")
        values = [factor * data[s, c, metric] for s in SCENES for c in controls]
        span = max(values + [0]) - min(values + [0])
        ax.set_xlim(min(values + [0]) - 0.22 * span, max(values + [0]) + 0.22 * span)
        for k, (s, name, color) in enumerate(zip(SCENES, names, colors)):
            for i, c in enumerate(controls):
                v = factor * data[s, c, metric]
                y = i + (k - 1) * 0.25
                ax.hlines(y, 0, v, color=color, lw=2, alpha=0.5)
                ax.scatter(v, y, s=28, color=color, label=name if not i else None, zorder=4)
                label = "0" if not v else f"{v:+.2f}" if not j else f"{v:+,.0f}"
                ax.annotate(
                    label,
                    (v, y),
                    xytext=(6 if v >= 0 else -6, 0),
                    textcoords="offset points",
                    color=color,
                    fontsize=9,
                    va="center",
                    ha="left" if v >= 0 else "right",
                )
    fig.legend(
        *ax.get_legend_handles_labels(),
        loc="upper right",
        bbox_to_anchor=(0.957, 0.823),
        ncol=3,
        frameon=False,
        fontsize=10,
    )
    fig.text(
        0.045,
        0.065,
        "虚线上方为三种基线，下方为去掉外推或全部遮挡信息的对照。45 m 和 70 m 为合成货车起始落后距离。",
        fontsize=10,
        color=gray,
    )
    fig.savefig(OUT / "matched.png", dpi=130)
    svg = OUT / "matched.svg"
    fig.savefig(svg, metadata={"Date": None})
    svg.write_text("\n".join(x.rstrip() for x in svg.read_text().splitlines()) + "\n")
    plt.close(fig)


if __name__ == "__main__":
    main()

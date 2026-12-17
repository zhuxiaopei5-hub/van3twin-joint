"""Show the observed service/tail tradeoff under the same grants."""

import os

import matplotlib as mpl

mpl.use("Agg")
from matplotlib import font_manager
from matplotlib import pyplot as plt
from verify_limits import OUT, read


def draw():
    font = os.getenv(
        "BAOAN_FONT", "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc"
    )
    if os.path.exists(font):
        font_manager.fontManager.addfont(font)
        mpl.rcParams["font.family"] = font_manager.FontProperties(fname=font).get_name()
    navy = "#102f4b"
    grey = "#536983"
    colors = ["#8697ab", "#386595", "#008574", "#b35b23"]
    mpl.rcParams.update(
        {
            "svg.hashsalt": "baoan-window",
            "font.size": 11,
            "text.color": navy,
            "xtick.color": grey,
            "ytick.color": navy,
            "axes.unicode_minus": False,
        }
    )
    fig = plt.figure(figsize=(12, 7.75))
    fig.text(
        0.06, 0.924, "宝安六路线   /   1 秒按时率与尾部时延", fontsize=21, weight="bold"
    )
    fig.text(
        0.06,
        0.868,
        "每档 30 对仿真，同一选站、授权、补发和解码时刻。虚线为本轮目标，空心点为固定传输时刻的离线上限。",
        color=grey,
    )
    summary = {
        (x["period_ms"], x["arm"]): x for x in read("summary") if x["scene"] == "all"
    }
    ceilings = {
        x["period_ms"]: x for x in read("ceiling_summary") if x["scene"] == "all"
    }
    for i, p in enumerate(["150", "200"]):
        bottom = 0.505 - i * 0.357
        for j, metric in enumerate(["ontime_pct", "p95_ms"]):
            left, width = (0.155, 0.377) if j == 0 else (0.61, 0.32)
            ax = fig.add_axes([left, bottom, width, 0.24])
            target = [[30, 9.8], [58, 5.1]][i][j]
            title = (
                ["高负载", "低负载"][i]
                + "  ·  "
                + ["按时率（%） ↑", "P95 时延（秒） ↓"][j]
                + f"    目标 {target:g}"
            )
            ax.set_title(title, loc="left", size=12, color=navy, pad=11)
            ax.set_xlim(0, [[40, 13], [73, 7.1]][i][j])
            ax.set_ylim(3.52, -0.52)
            ax.set_axisbelow(True)
            ax.grid(axis="x", color="#e4eaf1", lw=0.8)
            ax.spines[:].set_visible(False)
            ax.tick_params(length=0, pad=7)
            for y, a in enumerate(["wide", "bound", "symmetric", "adaptive"]):
                v = float(summary[p, a][metric]) / (1000 if j else 1)
                ax.barh(y, v, color=colors[y], height=0.55)
                if j == 0 and a in ceilings[p]:
                    ax.scatter(
                        float(ceilings[p][a]),
                        y,
                        marker="o",
                        s=49,
                        facecolor="white",
                        edgecolor=colors[y],
                        linewidth=1.7,
                        zorder=5,
                    )
                ax.text(
                    1.016,
                    y,
                    f"{v:.2f}" if not j else f"{v:.3f}",
                    va="center",
                    ha="left",
                    color=colors[y],
                    transform=ax.get_yaxis_transform(),
                )
            ax.axvline(target, color=navy, lw=1.2, ls=(0, (3, 3)))
            ax.set_yticks(
                range(4),
                ["先进先出", "仅限落后", "固定双向", "动态双向"] if not j else [""] * 4,
            )
    fig.text(
        0.06,
        0.042,
        "高、低业务负载分别为 69.632 和 52.224 Mbps。P95 仅统计已解码块，先按每次运行计算，再取均值。",
        color=grey,
        fontsize=10,
    )
    fig.savefig(OUT / "comparison.png", dpi=120)
    svg = OUT / "comparison.svg"
    fig.savefig(svg, metadata={"Date": None})
    svg.write_text(
        "".join(line.rstrip() + "\n" for line in svg.read_text().splitlines())
    )
    plt.close(fig)


if __name__ == "__main__":
    draw()

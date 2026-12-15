"""Chart six-route means from the retained CSV, including the tail cost."""

from due_config import OUT, ROUTES
from matplotlib.lines import Line2D
from plot_urgent import GRAY, GREEN, NAVY, RED, plt, setup
from verify_due import read


def plot():
    setup()
    rows = {(x["scene"], x["period_ms"], x["arm"]): x for x in read("routes_means")}
    fig, axes = plt.subplots(2, 2, figsize=(13, 8.9))
    fig.subplots_adjust(
        top=0.81, bottom=0.11, left=0.08, right=0.955, wspace=0.28, hspace=0.39
    )
    fig.text(
        0.034,
        0.938,
        "宝安六路线  /  1 秒按时交付率与尾部时延",
        fontsize=19,
        weight="bold",
    )
    fig.text(
        0.034,
        0.883,
        "圆点表示每条路线 5 次运行的平均值。最下行按 6 条路线等权汇总。右侧数字为新策略减上一版。",
        color=GRAY,
        fontsize=11,
    )
    fig.legend(
        handles=[
            Line2D(
                [],
                [],
                marker="o",
                color=GRAY,
                ls="",
                label="上一版",
                mfc="white",
                mew=1.5,
            ),
            Line2D([], [], marker="o", color=GREEN, ls="", label="时限调度"),
            Line2D([], [], color=NAVY, ls="--", lw=1.1, label="汇总验收门槛"),
        ],
        loc="upper right",
        bbox_to_anchor=(0.97, 0.966),
        frameon=False,
        ncol=3,
        handletextpad=0.4,
        columnspacing=1.3,
    )
    for i, p in enumerate(("150", "200")):
        for j, k in enumerate(("ontime_pct", "p95_ms")):
            ax = axes[i, j]
            text = (
                ("高负载" if i == 0 else "低负载")
                + "    "
                + ("按时率  /  %   ↑" if j == 0 else "P95 时延  /  s   ↓")
            )
            ax.set_title(
                text, fontsize=13, color=NAVY, loc="left", pad=10, weight="bold"
            )
            threshold = ((30, 9.8), (58, 5.1))[i][j]
            ax.axvline(threshold, color=NAVY, ls="--", zorder=1, lw=1)
            ax.axhspan(-0.36, 0.36, color="#EAF1F5", zorder=0)
            ax.grid(axis="x", color="#E1E7EC", lw=0.75)
            top = (80, 110)[i] if j == 0 else (16, 7)[i]
            ax.set_xlim(0, top * 1.16)
            ax.set_xticks(range(0, top + 1, (20 if not j else (4 if not i else 1))))
            ax.set_ylim(-0.5, 6.5)
            ax.set_yticks(
                range(6, -1, -1), labels=["R1", "R2", "R3", "R4", "R5", "R6", "均值"]
            )
            ax.tick_params(axis="both", length=0, pad=5)
            for y, label in enumerate(["all"] + ROUTES[::-1]):
                v, w = [
                    float(rows[label, p, a][k]) / (1000 if j else 1)
                    for a in ("joint", "due")
                ]
                ax.plot([v, w], [y, y], color="#A3B7C4", lw=2.2, zorder=2)
                ax.scatter(
                    v, y, s=54, edgecolors=GRAY, facecolors="white", lw=1.5, zorder=3
                )
                ax.scatter(w, y, s=29, color=GREEN, zorder=4)
                color = GREEN if (w - v) * (-1 if j else 1) > 0 else RED
                ax.text(
                    top * 1.145,
                    y,
                    f"{w - v:+.2f}" if abs(w - v) >= 0.005 else "0.00",
                    color=color if abs(w - v) >= 0.005 else GRAY,
                    va="center",
                    ha="right",
                    weight="bold" if not y else "normal",
                    fontsize=10,
                )
    fig.text(
        0.034,
        0.026,
        "按时率差值单位为百分点，时延差值单位为秒。P95 仅包含已解码块，按时率分母包含未交付且已满 1 秒的块。",
        fontsize=10,
        color=GRAY,
    )
    path = OUT / "routes.svg"
    fig.savefig(path, metadata={"Date": None})
    path.write_text("".join(x.rstrip() + "\n" for x in path.read_text().splitlines()))
    fig.savefig(OUT / "routes.png", dpi=135)
    plt.close(fig)


if __name__ == "__main__":
    plot()

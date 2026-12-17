"""Paired effects relative to the no-endpoint controller, by route."""

from plot_urgent import GRAY, GREEN, NAVY, RED, plt, setup
from verify_mpc import OUT, read


def plot():
    setup()
    rows = read("focus_paired")
    cases = ["R1", "R2", "R3", "R4", "R6", "all"]
    fig, axes = plt.subplots(3, 2, figsize=(12, 8.8))
    fig.subplots_adjust(
        left=0.082, right=0.97, top=0.82, bottom=0.10, wspace=0.22, hspace=0.65
    )
    fig.text(
        0.046,
        0.922,
        "宝安五路配对试验   /   滚动选站、补发停止与队列调度",
        fontsize=19,
        weight="bold",
    )
    fig.text(
        0.046,
        0.872,
        "完整模型与上轮 joint_yield 比较，双方均不读取服务终点。每条路线 2 个运行号，末列为 10 组均值。",
        color=GRAY,
    )
    for c, (period, load) in enumerate([("150", "高负载"), ("200", "低负载")]):
        for j, (field, title, sign) in enumerate(
            [
                ("ontime_pct", "按时率变化（百分点）", 1),
                ("p95_ms", "P95 缩短量（毫秒）", -1),
                ("repair_tx", "减少的补发帧数（帧）", -1),
            ]
        ):
            ax = axes[j, c]
            delta = {
                x["scene"]: sign * float(x["delta"])
                for x in rows
                if x["metric"] == field
                and x["period_ms"] == period
                and x["baseline"] == "joint_yield"
            }
            vals = [delta[s] for s in cases]
            low, high = min([0] + vals), max([0] + vals)
            pad = max(0.01, high - low) * 0.29
            ax.set_ylim(low - pad, high + pad)
            ax.axvspan(4.5, 5.5, color="#edf4f7")
            ax.axhline(0, color=GRAY, lw=0.75)
            ax.set_title(
                load + "   ·   " + title, loc="left", color=NAVY, weight="bold"
            )
            ax.set_xticks(range(6), cases[:-1] + ["平均"])
            for i, v in enumerate(vals):
                color = GREEN if v > 0 else RED if v < 0 else GRAY
                ax.bar(i, v, width=0.53, color=color)
                text = f"{v:+.2f}" if not j else f"{v:+.1f}"
                ax.annotate(
                    text if v else "0",
                    (i, v),
                    xytext=(0, 4 if v >= 0 else -4),
                    textcoords="offset points",
                    ha="center",
                    va="bottom" if v >= 0 else "top",
                    weight="bold",
                    color=color,
                )
    fig.text(
        0.046,
        0.026,
        "绿色为改善，橙色为退化。按时率包含未交付的到期块，P95 仅统计已解码块。补发按实际发帧计。",
        color=GRAY,
        fontsize=10,
    )
    fig.savefig(OUT / "pilot.png", dpi=130)
    svg = OUT / "pilot.svg"
    fig.savefig(svg, metadata={"Date": None})
    svg.write_text("".join(x.rstrip() + "\n" for x in svg.read_text().splitlines()))
    plt.close(fig)


if __name__ == "__main__":
    plot()

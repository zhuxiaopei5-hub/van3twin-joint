"""Route-wise paired effects versus the previous controller on the same inputs."""

from plot_urgent import GRAY, GREEN, NAVY, RED, plt, setup
from verify_horizon import OUT, read


def plot():
    setup()
    rows = read("focus2_paired")
    scenes = ["R1", "R2", "R3", "R4", "R6", "all"]
    fig, axes = plt.subplots(2, 2, figsize=(12, 7))
    fig.subplots_adjust(
        left=0.084, bottom=0.135, top=0.78, right=0.975, wspace=0.24, hspace=0.66
    )
    fig.text(
        0.043,
        0.91,
        "深圳宝安五路小样本   /   移除服务终点提示后的交付变化",
        weight="bold",
        fontsize=19,
    )
    fig.text(
        0.043,
        0.853,
        "第 2 版与已知终点的 capacity 配对。每条路线 2 个运行号，末列为 10 组等权平均。绿色表示改善。",
        color=GRAY,
    )
    for col, (p, load) in enumerate([("150", "高负载"), ("200", "低负载")]):
        for row, (metric, label, sign) in enumerate(
            [
                ("ontime_pct", "按时率变化（百分点）", 1),
                ("p95_ms", "P95 缩短量（毫秒）", -1),
            ]
        ):
            a = axes[row, col]
            m = {
                x["scene"]: sign * float(x["delta"])
                for x in rows
                if x["baseline"] == "capacity"
                and x["metric"] == metric
                and x["period_ms"] == p
            }
            values = [m[c] for c in scenes]
            span = max(values + [0]) - min(values + [0])
            a.axvspan(4.5, 5.5, color="#edf4f7")
            a.bar(
                range(6),
                values,
                width=0.56,
                color=[GREEN if v > 0 else RED for v in values],
            )
            a.axhline(0, lw=0.8, color=GRAY)
            a.set_xticks(range(6), scenes[:-1] + ["平均"])
            a.set_title(
                load + "   ·   " + label, loc="left", color=NAVY, weight="bold", pad=10
            )
            a.set_ylim(min(values + [0]) - 0.23 * span, max(values + [0]) + 0.23 * span)
            for j, v in enumerate(values):
                a.annotate(
                    (f"{v:+.1f}" if row else f"{v:+.2f}") if v else "0",
                    (j, v),
                    xytext=(0, 5 if v >= 0 else -5),
                    textcoords="offset points",
                    ha="center",
                    va="bottom" if v >= 0 else "top",
                    color=GREEN if v > 0 else RED if v < 0 else GRAY,
                    weight="bold",
                )
    fig.text(
        0.043,
        0.039,
        "按时率计入未授权和未解码的到期块。P95 只统计已解码块。两项指标需同时解读。",
        color=GRAY,
        fontsize=10,
    )
    fig.savefig(OUT / "pilot.png", dpi=130)
    svg = OUT / "pilot.svg"
    fig.savefig(svg, metadata={"Date": None})
    svg.write_text(
        "".join(line.rstrip() + "\n" for line in svg.read_text().splitlines())
    )
    plt.close(fig)


if __name__ == "__main__":
    plot()

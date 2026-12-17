"""Plot per-route paired outcomes and common-probe estimates from retained tables."""

from conf_config import OUT, ROUTES
from plot_urgent import GRAY, GREEN, NAVY, RED, plt, setup
from verify_conf import read


def plot(phase="routes", dest=OUT):
    setup()
    metrics = {
        (x["period_ms"], x["scene"], x["metric"]): float(x["delta"])
        for x in read(phase + "_paired")
        if x["baseline"] == "rate"
    }
    diagnostic = {(x["period_ms"], x["scene"]): x for x in read(phase + "_diagnosis")}
    scenes = [s for s in ROUTES if ("150", s) in diagnostic] + ["all"]
    names = [s.split("_")[0] if s != "all" else "总体" for s in scenes]
    fig, axes = plt.subplots(2, 2, figsize=(12.8, 8.2))
    fig.subplots_adjust(
        top=0.82, left=0.073, right=0.97, bottom=0.11, wspace=0.24, hspace=0.52
    )
    fig.text(
        0.04, 0.929, "深圳宝安   |   覆盖预测误差与通信结果", weight="bold", fontsize=19
    )
    fig.text(
        0.04,
        0.882,
        "按时率、时延为新方案相对上一版的变化。预测误差按同站、同一时刻的可评分样本计算。",
        fontsize=11,
        color=GRAY,
    )

    def style(ax, title):
        ax.set_title(
            title, loc="left", pad=12, fontsize=13, fontweight="bold", color=NAVY
        )
        ax.grid(axis="y", color="#dde6ee", lw=0.7)
        ax.set_axisbelow(True)
        ax.tick_params(length=0, pad=6)

    for ax, p in zip(axes[0], ["150", "200"], strict=True):
        text = "高负载" if p == "150" else "低负载"
        style(ax, text + "   ·   1 秒按时率变化（百分点）")
        values = [metrics[p, s, "ontime_pct"] for s in scenes]
        span = max(0.1, max(map(abs, values)))
        ax.set_ylim(
            min(0, min(values)) - 0.24 * span, max(0, max(values)) + 0.24 * span
        )
        ax.axhline(0, lw=0.8, color=GRAY)
        ax.set_xticks(range(len(values)), names)
        ax.bar(
            range(len(values)),
            values,
            color=[GREEN if v >= 0 else RED for v in values],
            width=0.56,
        )
        for j, v in enumerate(values):
            ax.text(
                j,
                v + (0.045 if v >= 0 else -0.045) * span,
                f"{v:+.2f}" if v else "0",
                ha="center",
                va="bottom" if v >= 0 else "top",
                color=GREEN if v >= 0 else RED,
                fontsize=10,
                weight="bold",
            )
    ax = axes[1, 0]
    style(ax, "P95 时延变化（ms）  ·  负值表示缩短")
    ax.axhline(0, color=GRAY, lw=0.8)
    ax.set_xticks(range(len(scenes)), names)
    for p, offset, label, color in zip(
        ["150", "200"],
        [-0.16, 0.16],
        ["高负载", "低负载"],
        [NAVY, "#c58027"],
        strict=True,
    ):
        ax.bar(
            [i + offset for i in range(len(scenes))],
            [metrics[p, s, "p95_ms"] for s in scenes],
            width=0.31,
            color=color,
            label=label,
        )
    ax.margins(y=0.24)
    ax.legend(frameon=False, ncols=2, loc="lower center", bbox_to_anchor=(0.5, -0.32))
    ax = axes[1, 1]
    style(ax, "300 ms 后的功率预测平均绝对误差（dB）")
    ax.set_xticks([0, 1], ["高负载", "低负载"])
    for col, offset, label, color in zip(
        ["hold_mae", "rate_mae", "conf_mae"],
        [-0.25, 0, 0.25],
        ["沿用当前值", "上一版预测", "新版预测"],
        ["#9cb5c7", NAVY, GREEN],
        strict=True,
    ):
        vals = [float(diagnostic[p, "all"][col]) for p in ("150", "200")]
        ax.bar([offset, 1 + offset], vals, width=0.215, color=color, label=label)
        for j, v in enumerate(vals):
            ax.text(
                j + offset,
                v + 0.025,
                f"{v:.3f}",
                ha="center",
                fontsize=10,
                weight="bold",
            )
    ax.set_ylim(0, max(float(x["rate_mae"]) for x in diagnostic.values()) * 1.12)
    ax.legend(frameon=False, ncols=3, loc="lower center", bbox_to_anchor=(0.5, -0.32))
    path = dest / (phase + ".svg")
    fig.savefig(path, metadata={"Date": None})
    path.write_text(
        "".join(line.rstrip() + "\n" for line in path.read_text().splitlines())
    )
    fig.savefig(dest / (phase + ".png"), dpi=145)
    plt.close(fig)


if __name__ == "__main__":
    plot()

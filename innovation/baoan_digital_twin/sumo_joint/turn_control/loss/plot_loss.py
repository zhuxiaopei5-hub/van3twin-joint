"""Route-level paired effects, and counts from the same eligible block cohort."""

from loss_config import OUT, ROUTES
from plot_urgent import GRAY, GREEN, NAVY, RED, plt, setup
from verify_loss import read


def plot(phase="routes", dest=OUT, read=read, baseline="rate"):
    setup()
    effects = {
        (x["scene"], x["period_ms"], x["metric"]): float(x["delta"])
        for x in read(phase + "_paired")
        if x["baseline"] == baseline
    }
    data = read(phase + "_windows")
    scenes = [x for x in ROUTES if (x, "150", "ontime_pct") in effects] + ["all"]
    names = ["总体" if x == "all" else x.split("_")[0] for x in scenes]
    fig, axes = plt.subplots(2, 2, figsize=(13, 8.4))
    fig.subplots_adjust(
        left=0.08, right=0.967, bottom=0.19, top=0.79, hspace=0.57, wspace=0.22
    )
    fig.text(
        0.04,
        0.918,
        "深圳宝安   /   截止时间调度对按时交付和尾部时延的影响",
        fontsize=19,
        weight="bold",
    )
    fig.text(
        0.04,
        0.868,
        f"与 {baseline} 逐次配对。两行均为正值代表改善，负值代表退化。无线授权、补发、切换和解码时刻逐次相同。",
        color=GRAY,
        fontsize=11,
    )
    for col, p in enumerate(["150", "200"]):
        label = "高负载" if p == "150" else "低负载"
        for row, (metric, title, scale) in enumerate(
            [
                ("ontime_pct", "按时率变化（百分点）", 1),
                ("p95_ms", "P95 缩短量（ms）", -1),
            ]
        ):
            ax = axes[row, col]
            vals = [scale * effects[s, p, metric] for s in scenes]
            height = max(max(vals + [0]) - min(vals + [0]), 0.01)
            ax.set_ylim(
                min(vals + [0]) - 0.17 * height, max(vals + [0]) + 0.21 * height
            )
            ax.set_title(
                label + "   ·   " + title,
                loc="left",
                fontsize=13,
                pad=10,
                weight="bold",
            )
            ax.grid(axis="y", color="#e0e9ed", lw=0.7)
            ax.set_axisbelow(True)
            ax.axhline(0, color=GRAY, lw=0.8)
            ax.axvspan(
                len(scenes) - 1.46, len(scenes) - 0.54, color="#edf3f7", zorder=-2
            )
            ax.tick_params(length=0, pad=5)
            ax.set_xticks(range(len(vals)), names)
            for i, v in enumerate(vals):
                color = GREEN if v > 0 else RED if v < 0 else GRAY
                ax.bar(i, v, width=0.55, color=color)
                fmt = "+.2f" if row == 0 else "+.1f"
                txt = format(v, fmt) if v else "0"
                if v and float(txt) == 0:
                    txt = ">0" if v > 0 else "<0"
                ax.text(
                    i,
                    v + (0.035 if v >= 0 else -0.035) * height,
                    txt,
                    va="bottom" if v >= 0 else "top",
                    ha="center",
                    fontsize=10,
                    color=color,
                    weight="bold",
                )
            ax.get_xticklabels()[-1].set_weight("bold")

        def delta(w, period=p):
            return sum(
                int(x["new"]) - int(x["old"])
                for x in data
                if x["period_ms"] == period and x["window"] == w
            )

        body, last = delta("body"), delta("last")
        fig.text(
            0.08 + 0.487 * col,
            0.092,
            f"{label}按时块净变化    前段 {body:+d}    末段 {last:+d}    合计 {body + last:+d}",
            weight="bold",
            color=NAVY,
        )
    fig.text(
        0.08,
        0.045,
        "末段按源块的 1 秒期限是否落在服务结束前最后 2 秒划分。图中总体为逐次等权均值，底部为源块直接计数。",
        color=GRAY,
        fontsize=10,
    )
    path = dest / (phase + ".svg")
    fig.savefig(path, metadata={"Date": None})
    path.write_text(
        "".join(line.rstrip() + "\n" for line in path.read_text().splitlines())
    )
    fig.savefig(dest / (phase + ".png"), dpi=145)
    plt.close(fig)


if __name__ == "__main__":
    plot()

"""Route-level paired changes and joint wins from saved experimental data."""

from age_config import OUT
from plot_urgent import GRAY, GREEN, NAVY, RED, plt, setup
from settings import ROUTES
from verify_age import read


def plot():
    setup()
    labels = ROUTES + ["all"]
    pairs = {
        (r["period_ms"], r["scene"], r["metric"]): float(r["delta"])
        for r in read("routes_paired")
        if r["baseline"] == "due"
    }
    fig, axes = plt.subplots(2, 2, figsize=(12.5, 8.4))
    fig.subplots_adjust(
        left=0.095, right=0.97, bottom=0.11, top=0.81, hspace=0.39, wspace=0.25
    )
    fig.text(
        0.035,
        0.938,
        "宝安六路线  /  按时交付与长时延的变化",
        fontsize=19,
        weight="bold",
    )
    fig.text(
        0.035,
        0.876,
        "对照为上一版时限调度。向右为改善，向左为退化。每条路线取 5 次配对实验的平均差值。",
        color=GRAY,
        fontsize=11.5,
    )
    for i, p in enumerate(["150", "200"]):
        for j, k in enumerate(["ontime_pct", "p95_ms"]):
            ax = axes[i, j]
            values = [pairs[p, r, k] * (1 if j == 0 else -1) for r in labels]
            top = max(1, max(abs(v) for v in values))
            ax.set_xlim(-1.35 * top, 1.35 * top)
            ax.set_ylim(-0.5, 6.5)
            ax.set_yticks(
                range(6, -1, -1), labels=["R1", "R2", "R3", "R4", "R5", "R6", "均值"]
            )
            ax.set_xticks([])
            ax.tick_params(axis="both", length=0, pad=6)
            ax.axhspan(-0.42, 0.42, color="#edf3f7")
            ax.axvline(0, color="#96A8B9", lw=1)
            ax.spines["bottom"].set_visible(False)
            ax.set_title(
                ("高负载" if i == 0 else "低负载")
                + (
                    "    按时率上升  /  百分点"
                    if j == 0
                    else "    P95 时延缩短  /  毫秒"
                ),
                fontsize=13,
                color=NAVY,
                weight="bold",
                pad=12,
                loc="left",
            )
            for y, v in enumerate(values[::-1]):
                color = GREEN if v > 0 else RED if v < 0 else GRAY
                ax.barh(y, v, height=0.47, color=color)
                precision = 2 if j == 0 else 1
                s = f"{v:+.{precision}f}" if v else "0"
                ax.text(
                    v + (0.03 if v >= 0 else -0.03) * top,
                    y,
                    s,
                    va="center",
                    ha="left" if v >= 0 else "right",
                    fontsize=10.5,
                    color=color,
                    weight="bold" if y == 0 else "normal",
                )
    fig.text(
        0.035,
        0.038,
        "两档负载分别采用独立横轴。按时率分母包含未交付且已满 1 秒的块。P95 仅统计已解码块。",
        color=GRAY,
        fontsize=10.5,
    )
    file = OUT / "routes.svg"
    fig.savefig(file, metadata={"Date": None})
    file.write_text("".join(x.rstrip() + "\n" for x in file.read_text().splitlines()))
    fig.savefig(OUT / "routes.png", dpi=128)
    plt.close(fig)


if __name__ == "__main__":
    plot()

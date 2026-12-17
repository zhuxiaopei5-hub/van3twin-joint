"""Plot empirical comparisons using the stored six-route aggregates."""

from plot_urgent import GRAY, GREEN, NAVY, RED, plt, setup
from rate_config import OUT, ROUTES
from verify_rate import read


def plot():
    setup()
    data = {(x["period_ms"], x["scene"], x["arm"]): x for x in read("routes_means")}
    arms = ["rssi", "dist", "control", "age", "rate"]
    labels = ["RSSI", "DIST", "工程方案", "当前方案", "联合控制"]
    colors = ["#a6b7c7", "#a6b7c7", "#819aae", NAVY, GREEN]
    fig, axes = plt.subplots(2, 2, figsize=(12, 7.8))
    fig.subplots_adjust(
        top=0.84, bottom=0.115, left=0.08, right=0.96, wspace=0.23, hspace=0.5
    )
    fig.text(
        0.035,
        0.938,
        "深圳宝安六路线   |   预测覆盖质量后，按时交付如何变化？",
        weight="bold",
        fontsize=18,
    )
    fig.text(
        0.035,
        0.89,
        "每档负载 30 组配对运行，等权平均。R5 使用双覆盖配置。虚线标出原验收门槛。",
        color=GRAY,
    )

    def grid(ax, title):
        ax.set_title(
            title, loc="left", fontsize=13, fontweight="bold", color=NAVY, pad=12
        )
        ax.grid(axis="y", color="#e2e8ed")
        ax.set_axisbelow(True)
        ax.tick_params(length=0, pad=6)

    for ax, p, name, gate in zip(
        axes[0], ["150", "200"], ["高负载", "低负载"], [30, 58], strict=True
    ):
        values = [float(data[p, "all", a]["ontime_pct"]) for a in arms]
        grid(ax, name + "   ·   1 秒按时率（%）")
        ax.bar(labels, values, width=0.62, color=colors)
        ax.set_ylim(0, max(values) * 1.23)
        ax.axhline(gate, color=RED, ls="--", lw=1.2)
        for i, v in enumerate(values):
            ax.text(
                i,
                v + max(values) * 0.025,
                f"{v:.2f}",
                ha="center",
                color=GREEN if i == 4 else NAVY,
                weight="bold",
                bbox={"facecolor": "white", "edgecolor": "none", "pad": 0.2},
            )
    for ax, field, title, sign in zip(
        axes[1],
        ["ontime_pct", "p95_ms"],
        ["按时率变化（百分点）", "P95 时延缩短量（秒）"],
        [1, -0.001],
        strict=True,
    ):
        diff = [
            sign
            * (
                float(data["150", s, "rate"][field])
                - float(data["150", s, "age"][field])
            )
            for s in ROUTES
        ]
        scale = max(max(map(abs, diff)), 0.01)
        grid(ax, "高负载   ·   " + title)
        ax.axhline(0, color=GRAY, lw=0.8)
        ax.bar(
            range(6), diff, width=0.58, color=[GREEN if v >= 0 else RED for v in diff]
        )
        ax.set_xticks(range(6), [s.split("_")[0] for s in ROUTES])
        ax.set_ylim(min(0, min(diff)) - 0.19 * scale, max(0, max(diff)) + 0.22 * scale)
        for i, v in enumerate(diff):
            ax.text(
                i,
                v + (0.04 if v >= 0 else -0.04) * scale,
                f"{v:+.2f}",
                va="bottom" if v >= 0 else "top",
                ha="center",
                color=GREEN if v >= 0 else RED,
                weight="bold",
            )
    fig.text(
        0.035,
        0.026,
        "下排以当前方案为参照。正值代表改善，负值代表退化。按时率计入所有具备完整 1 秒窗口的生成块，P95 只统计已解码块。",
        color=GRAY,
        fontsize=10,
    )
    path = OUT / "routes.svg"
    fig.savefig(path, metadata={"Date": None})
    path.write_text(
        "".join(line.rstrip() + "\n" for line in path.read_text().splitlines())
    )
    fig.savefig(OUT / "routes.png", dpi=150)
    plt.close(fig)


if __name__ == "__main__":
    plot()

"""Separate same-clock scheduling bounds from radio interventions."""

from check_bounds import read
from plot_urgent import BLUE, GRAY, GREEN, NAVY, RED, plt, setup
from run_oracle import OUT


def plot():
    setup()
    queue = {r["period_ms"]: r for r in read("queue_means") if r["scene"] == "all"}
    radio = {
        (r["period_ms"], r["arm"]): r for r in read("means") if r["scene"] == "all"
    }
    fig, axes = plt.subplots(1, 2, figsize=(13, 6.4))
    fig.subplots_adjust(left=0.164, right=0.966, top=0.72, bottom=0.21, wspace=0.70)
    fig.text(
        0.04, 0.905, "深圳宝安六路线   /   按时交付的改进空间", size=20, weight="bold"
    )
    fig.text(
        0.04,
        0.839,
        "各负载 30 组配对，按运行等权平均。每个源块的按时期限为 1 秒。",
        color=GRAY,
        size=12,
    )
    groups = [
        ("actual", "当前 loss"),
        ("protected_feasible", "保留 P95 上限"),
        ("bounded", "放开 P95 限制"),
        ("relaxed", "再取消让位上限"),
    ]
    arms = [
        ("bytes", "字节预算增加 25%"),
        ("power", "已知 300 ms 后功率"),
        ("now", "按当前真实功率选站"),
        ("look", "按未来平均代价选站"),
        ("joint", "未来选站和功率预测"),
        ("floor", "抬高链路功率下限"),
    ]
    for col, ax in enumerate(axes):
        items = groups if col == 0 else arms
        ax.set_title(
            ["固定解码时刻的按时率（%）", "重新仿真相对 loss 的变化（百分点）"][col],
            weight="bold",
            loc="left",
            pad=15,
            size=12,
        )
        ax.set_yticks(range(len(items)), [v for _, v in items])
        ax.invert_yaxis()
        ax.grid(axis="x", color="#dae3eb", linewidth=0.7)
        ax.set_axisbelow(True)
        ax.tick_params(length=0, pad=7)
        values = []
        for p, offset, color, label in [
            ("150", -0.18, BLUE, "高负载"),
            ("200", 0.18, GREEN, "低负载"),
        ]:
            x = [
                float(queue[p][k] if col == 0 else radio[p, k]["delta_pp"])
                for k, _ in items
            ]
            values.extend(x)
            y = [i + offset for i in range(len(items))]
            ax.barh(y, x, height=0.29, color=color, label=label)
            for v, j in zip(x, y):
                ax.annotate(
                    format(v, "+.2f" if col and v else ".2f"),
                    (v, j),
                    xytext=(4 if v >= 0 else -4, 0),
                    textcoords="offset points",
                    va="center",
                    ha="left" if v >= 0 else "right",
                    size=10,
                    color=RED if v < 0 else NAVY,
                )
        if col:
            ax.set_xlim(min(0, min(values)) - 0.21 * max(values), 1.26 * max(values))
            ax.axvline(0, color=GRAY, linewidth=0.7)
        else:
            ax.set_xlim(0, 106)
            ax.legend(
                loc="lower left", bbox_to_anchor=(-0.03, -0.26), ncol=2, frameon=False
            )
    fig.text(
        0.04,
        0.043,
        "左图后三项使用未来解码记录。右图改变信息或资源条件，单项效果不能相加，也不代表在线部署收益。",
        size=10,
        color=GRAY,
    )
    svg = OUT / "bounds.svg"
    fig.savefig(svg, metadata={"Date": None})
    svg.write_text("".join(x.rstrip() + "\n" for x in svg.read_text().splitlines()))
    fig.savefig(OUT / "bounds.png", dpi=145)
    plt.close(fig)


if __name__ == "__main__":
    plot()

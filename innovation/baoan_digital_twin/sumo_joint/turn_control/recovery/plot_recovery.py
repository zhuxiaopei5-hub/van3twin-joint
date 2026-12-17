"""Regenerate the report from the retained CSV files."""

import os

import matplotlib as mpl

mpl.use("Agg")
from matplotlib import font_manager
from matplotlib import pyplot as plt
from verify_recovery import OUT, read

ink = "#143451"
muted = "#526b83"
orange = "#bd5328"
teal = "#00796c"
blue = "#3969a4"


def style():
    fp = os.getenv(
        "BAOAN_FONT", "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc"
    )
    if os.path.exists(fp):
        font_manager.fontManager.addfont(fp)
        mpl.rcParams["font.family"] = font_manager.FontProperties(fname=fp).get_name()
    mpl.rcParams.update(
        {
            "svg.hashsalt": "baoan-recovery",
            "font.size": 11,
            "text.color": ink,
            "xtick.color": muted,
            "ytick.color": ink,
            "axes.unicode_minus": False,
            "axes.labelcolor": muted,
            "axes.spines.top": False,
            "axes.spines.left": False,
            "axes.spines.right": False,
            "axes.edgecolor": "#bacad6",
        }
    )


def save(fig, name):
    fig.savefig(OUT / (name + ".svg"), metadata={"Date": None})
    fig.savefig(OUT / (name + ".png"), dpi=145)
    svg = OUT / (name + ".svg")
    svg.write_text("".join(line.rstrip() + "\n" for line in svg.read_text().splitlines()))
    plt.close(fig)


def focus():
    fig = plt.figure(figsize=(12.4, 8))
    fig.text(0.06, 0.92, "R5   /   遮挡下的链路与交付", fontsize=21, weight="bold")
    fig.text(
        0.06,
        0.867,
        "上图为 5 号站信道增益，竖线代表成功解码一个数据块。下图按相同负载下的 4 个验证运行号取均值。",
        color=muted,
    )
    g = fig.add_axes([0.16, 0.62, 0.77, 0.18])
    q = read("r5_channel")
    for field, label, color, ls in [
        ("clear_db_5", "无货车", muted, "--"),
        ("gain_db_5", "动态货车", orange, "-"),
    ]:
        g.plot(
            [float(r["pose_s"]) for r in q],
            [float(r[field]) for r in q],
            lw=2.4,
            color=color,
            ls=ls,
            label=label,
        )
    g.set(
        xlim=(16.6, 21.4),
        ylabel="增益（dB）",
        ylim=(-116, -77),
        yticks=[-110, -100, -90, -80],
    )
    g.tick_params(labelbottom=False)
    g.grid(axis="y", alpha=0.18)
    g.legend(ncol=2, loc="lower left", frameon=False, bbox_to_anchor=(0.54, 0.92))
    a = fig.add_axes([0.16, 0.46, 0.77, 0.15], sharex=g)
    ev = read("r5_events")
    old, new = [
        next(
            x
            for x in read("pilot")
            if x["period_ms"] == "150" and x["arm"] == a and x["case"] == n
        )
        for n, a in [("R5_dual_old", "adaptive"), ("R5_dual", "recover")]
    ]
    for y, arm, c in [(1, "adaptive", orange), (0, "recover", teal)]:
        t = [
            float(x["time_s"]) for x in ev if x["arm"] == arm and x["kind"] == "decode"
        ]
        a.vlines(t, y - 0.31, y + 0.31, color=c, lw=2.3)
    a.set(
        ylim=(-0.6, 1.6),
        yticks=[0, 1],
        yticklabels=["联合方案", "原探测＋上一版"],
        xticks=[17, 18, 19, 20, 21],
    )
    a.text(
        19.2,
        1,
        f"{float(old['gap_s']):.2f} s 内未解码",
        color=orange,
        ha="center",
        va="center",
        fontsize=12,
    )
    fig.text(
        0.16,
        0.398,
        f"仿真时间（s）   ·   试跑 421，高负载。联合方案在 {float(new['gap_end']):.2f} s 恢复解码，原探测下为 {float(old['gap_end']):.2f} s。",
        fontsize=10,
        color=muted,
    )
    fig.text(
        0.06, 0.323, "17–21 s 窗口内的最长解码间隔（s）", fontsize=15, weight="bold"
    )
    stages = [
        ("R5_dual_old", "adaptive", "原探测＋上一版"),
        ("R5_dual", "adaptive", "风险探测＋上一版"),
        ("R5_dual", "early", "再加提前选站"),
        ("R5_dual", "restore", "仅加调度与恢复"),
        ("R5_dual", "recover", "全部联合"),
    ]
    table = read("r5")
    for j, (period, label) in enumerate([("150", "高负载"), ("200", "低负载")]):
        a = fig.add_axes([0.19 + 0.405 * j, 0.094, 0.33, 0.18])
        for i, (name, arm, _) in enumerate(stages):
            v = next(
                float(x["gap_s"])
                for x in table
                if x["phase"] == "validation"
                and x["period_ms"] == period
                and x["case"] == name
                and x["arm"] == arm
            )
            c = orange if i == 0 else teal if i == 4 else blue
            a.barh(4 - i, v, 0.55, color=c)
            a.text(v + 0.075, 4 - i, f"{v:.2f}", color=c, va="center", fontsize=11)
        a.set(
            xlim=(0, 4.55),
            yticks=range(5),
            yticklabels=[] if j else [x[2] for x in reversed(stages)],
            xticks=[],
        )
        a.tick_params(length=0)
        a.spines["bottom"].set_visible(False)
        a.set_title(label, loc="left", fontsize=11, color=ink)
    fig.text(
        0.06,
        0.037,
        "后四组均采用风险探测。各方案每个时刻的探测数量一致，原探测与风险探测的目标站不同。",
        color=muted,
        fontsize=10,
    )
    save(fig, "recovery")


def comparison():
    q = read("summary")
    fig = plt.figure(figsize=(13, 7.4))
    fig.text(
        0.055,
        0.915,
        "深圳宝安六路线   /   同观测、同预算下的交付表现",
        fontsize=21,
        weight="bold",
    )
    fig.text(
        0.055,
        0.857,
        "每档每种策略 30 次。各组使用同一份风险探测记录。每个点为一条路线的 5 次均值，深色竖线为六路线平均。",
        color=muted,
    )
    methods = [
        ("control", "工程方案"),
        ("rssi", "RSSI"),
        ("dist", "DIST"),
        ("adaptive", "上一版"),
        ("recover", "联合方案"),
    ]
    for j, (field, title) in enumerate(
        [
            ("goodput_mbps", "有效吞吐（Mbps）"),
            ("ontime_pct", "1 秒按时率（%）"),
            ("max_gap_s", "全程最长间隔（s）"),
            ("repair_tx", "补发帧数"),
        ]
    ):
        high = max(float(x[field]) for x in q) * 1.06
        for k, period in enumerate(["150", "200"]):
            ax = fig.add_axes([0.145 + 0.213 * j, 0.516 - 0.36 * k, 0.153, 0.236])
            if not k:
                ax.set_title(title, loc="left", fontsize=12, pad=14, color=ink)
            for i, (arm, _) in enumerate(methods):
                g = [r for r in q if r["period_ms"] == period and r["arm"] == arm]
                avg = next(float(x[field]) for x in g if x["scene"] == "all")
                c = teal if arm == "recover" else blue if arm == "adaptive" else muted
                y = 4 - i
                ax.hlines(y, 0, avg, lw=3, color=c, alpha=0.27)
                ax.scatter(
                    [float(x[field]) for x in g if x["scene"] != "all"],
                    [y] * 6,
                    s=16,
                    alpha=0.43,
                    edgecolors="none",
                    color=c,
                )
                ax.vlines(avg, y - 0.16, y + 0.16, lw=2.2, color=c)
                ax.text(
                    high * 1.02,
                    y,
                    f"{avg:.2f}" if j < 3 else f"{avg:,.0f}",
                    va="center",
                    color=c,
                    fontsize=10,
                )
            if j == 0:
                fig.text(
                    0.055,
                    0.77 - 0.36 * k,
                    ["高负载", "低负载"][k],
                    fontsize=13,
                    color=ink,
                    weight="bold",
                )
            ax.set(
                xlim=(0, high),
                ylim=(-0.5, 4.5),
                yticks=range(5),
                yticklabels=[] if j else [x[1] for x in reversed(methods)],
            )
            ax.tick_params(length=0, labelsize=10)
            ax.xaxis.set_major_locator(mpl.ticker.MaxNLocator(3))
            ax.grid(axis="x", alpha=0.16)
    fig.text(
        0.055,
        0.053,
        "最长间隔计入业务起止边界，越短越好。补发按全程实际发送帧计。高、低负载分别为 69.632 和 52.224 Mbps。",
        color=muted,
        fontsize=10,
    )
    save(fig, "routes")


if __name__ == "__main__":
    style()
    focus()
    comparison()

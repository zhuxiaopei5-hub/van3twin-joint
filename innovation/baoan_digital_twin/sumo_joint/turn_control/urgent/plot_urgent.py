"""Render all labels from retained experiment records."""

import os
from pathlib import Path

import matplotlib as mpl

mpl.use("Agg")
from statistics import mean

from matplotlib import font_manager
from matplotlib import pyplot as plt
from verify_urgent import read, validated

OUT = Path(__file__).parent / "results"
NAVY = "#17354d"
GREEN = "#007563"
BLUE = "#3B6FA3"
RED = "#B44927"
GRAY = "#566b80"


def setup():
    path = os.getenv(
        "BAOAN_FONT", "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc"
    )
    if os.path.exists(path):
        font_manager.fontManager.addfont(path)
        mpl.rcParams["font.family"] = font_manager.FontProperties(fname=path).get_name()
    mpl.rcParams.update(
        {
            "font.size": 11,
            "text.color": NAVY,
            "xtick.color": GRAY,
            "ytick.color": NAVY,
            "axes.unicode_minus": False,
            "axes.labelcolor": GRAY,
            "axes.spines.top": False,
            "axes.spines.left": False,
            "axes.spines.right": False,
            "axes.edgecolor": "#c2d0db",
            "svg.hashsalt": "baoan-urgent",
        }
    )


def save(fig, name):
    path = OUT / (name + ".svg")
    fig.savefig(path, metadata={"Date": None})
    path.write_text("".join(x.rstrip() + "\n" for x in path.read_text().splitlines()))
    fig.savefig(OUT / (name + ".png"), dpi=130)
    plt.close(fig)


def focus():
    fig = plt.figure(figsize=(11.8, 7.1))
    fig.text(
        0.05,
        0.915,
        "R2   /   末段链路变弱时，何时转站和补发",
        fontsize=20,
        weight="bold",
    )
    fig.text(
        0.05,
        0.85,
        "高负载试跑 441   ·   竖线为成功解码一个数据块，三角形为首次向 5 号站下发数据或补发指令。",
        color=GRAY,
    )
    ax = fig.add_axes([0.162, 0.563, 0.776, 0.235])
    events = read("r2_events")
    for j, (a, c) in enumerate([("urgent", GREEN), ("recover", RED), ("rssi", GRAY)]):
        group = [x for x in events if x["arm"] == a]
        ax.hlines(j, 40.3, 43.3, color="#d8e2e8", linewidth=0.8)
        ax.vlines(
            [float(x["t"]) for x in group if x["event"] == "decode"],
            j - 0.28,
            j + 0.28,
            color=c,
            linewidth=2.5,
        )
        switches = [float(x["t"]) for x in group if x["site"] == "5"]
        if switches:
            ax.scatter(min(switches), j + 0.35, s=52, marker="v", color=c, zorder=4)
    ax.set(
        yticks=[0, 1, 2],
        yticklabels=["末段联合", "上一版", "RSSI"],
        xticks=[40.3, 40.8, 41.3, 41.8, 42.3, 42.8, 43.3],
        xlim=(40.3, 43.3),
        ylim=(-0.6, 2.6),
    )
    ax.tick_params(axis="y", length=0)
    ax.set_xlabel("仿真时间（s）")
    fig.text(0.05, 0.409, "最后 3 秒内的最长解码间隔（s）", fontsize=15, weight="bold")
    v = validated("validation")
    items = [
        ("recover", "上一版"),
        ("service", "仅调度"),
        ("escape", "仅选站"),
        ("urgent", "末段联合"),
        ("extended", "扩展触发"),
        ("rssi", "RSSI"),
    ]
    for j, (p, title) in enumerate([("150", "高负载"), ("200", "低负载")]):
        ax = fig.add_axes([0.162 + j * 0.412, 0.105, 0.336, 0.243])
        for i, (a, _) in enumerate(items):
            g = [
                float(x["end_gap_s"])
                for x in v
                if x["period_ms"] == p and x["arm"] == a
            ]
            c = (
                GREEN
                if a in ("urgent", "extended")
                else RED
                if a == "recover"
                else GRAY
                if a == "rssi"
                else BLUE
            )
            ax.barh(5 - i, mean(g), height=0.58, color=c)
            ax.text(
                1.04 if 0.72 < mean(g) < 1 else mean(g) + 0.04,
                5 - i,
                f"{mean(g):.3f}",
                va="center",
                fontsize=10,
                color=c,
            )
        ax.axvline(1, ls="--", color=NAVY, linewidth=0.9)
        ax.set(
            yticks=range(6),
            yticklabels=[] if j else [label for _, label in reversed(items)],
            xticks=[],
            xlim=(0, 2.72),
        )
        ax.tick_params(length=0)
        ax.spines["bottom"].set_visible(False)
        ax.set_title(title, fontsize=11, color=NAVY, loc="left", pad=5)
    fig.text(
        0.05,
        0.042,
        "独立验证 442–446   ·   每档每种策略 5 次均值。虚线标示 1 s。最长间隔和单块 1 s 按时率分别统计。",
        color=GRAY,
        fontsize=10,
    )
    save(fig, "r2")


def compare():
    fig = plt.figure(figsize=(12.5, 7.6))
    fig.text(
        0.05,
        0.92,
        "六路线   /   扩展触发与 RSSI 的配对比较",
        fontsize=20,
        weight="bold",
    )
    fig.text(
        0.05,
        0.859,
        "正数统一表示改善。吞吐使用扩展触发减 RSSI，补发及最长间隔使用 RSSI 减扩展触发。",
        color=GRAY,
    )
    names = ["R1", "R2", "R3", "R4", "R5_dual", "R6", "all"]
    rows = read("routes_paired")
    values = {
        (x["scene"], x["period_ms"], x["metric"]): float(x["delta"])
        for x in rows
        if x["arm"] == "extended" and x["baseline"] == "rssi"
    }
    for j, (k, label, direction) in enumerate(
        [
            ("goodput_mbps", "有效吞吐增加（Mbps）", 1),
            ("repair_tx", "补发减少（帧）", -1),
            ("max_gap_s", "全程最长间隔缩短（s）", -1),
        ]
    ):
        limit = max(abs(x) for (_, _, m), x in values.items() if m == k) or 1
        for i, p in enumerate(["150", "200"]):
            ax = fig.add_axes([0.14 + j * 0.292, 0.507 - i * 0.345, 0.245, 0.248])
            if not i:
                ax.set_title(label, fontsize=12, color=NAVY, pad=15)
            if j == 0:
                fig.text(
                    0.047,
                    0.768 - i * 0.345,
                    "高负载" if i == 0 else "低负载",
                    fontsize=12,
                    weight="bold",
                )
            ax.axhspan(-0.48, 0.48, color="#edf3f7", zorder=0)
            for y, n in enumerate(reversed(names)):
                delta = values[n, p, k] * direction
                c = GREEN if delta >= 0 else RED
                ax.barh(y, delta, color=c, height=0.55, zorder=2)
                val = f"{delta:+,.0f}" if j == 1 else f"{delta:+.3f}"
                ax.text(
                    delta + (0.035 if delta >= 0 else -0.035) * limit,
                    y,
                    val,
                    ha="left" if delta >= 0 else "right",
                    va="center",
                    fontsize=10,
                    color=c,
                )
            ax.axvline(0, color=NAVY, lw=0.7)
            ax.set(
                xlim=(-1.54 * limit, 1.54 * limit),
                ylim=(-0.6, 6.6),
                xticks=[],
                yticks=range(7),
                yticklabels=[] if j else ["均值", "R6", "R5", "R4", "R3", "R2", "R1"],
            )
            ax.tick_params(length=0)
            ax.spines["bottom"].set_visible(False)
    fig.text(
        0.05,
        0.067,
        "运行号 451–455   ·   每条路线 5 对，均值行 30 对。相同观测、业务、资源和信道条件下，数据队列各自演化。",
        color=GRAY,
    )
    save(fig, "comparison")


if __name__ == "__main__":
    setup()
    focus()
    compare()

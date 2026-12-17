"""Plot deployment changes separately from within-deployment ordering."""

import os

import matplotlib as mpl

mpl.use("Agg")
from matplotlib import font_manager
from matplotlib import pyplot as plt
from verify_timely import OUT, ROUTES, read

INK = "#122e48"
GRAY = "#526579"
TEAL = "#02766c"
RED = "#bd512a"
GRID = "#dde6ec"


def draw():
    font = os.environ.get(
        "BAOAN_FONT", "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc"
    )
    if os.path.exists(font):
        font_manager.fontManager.addfont(font)
        mpl.rcParams["font.family"] = font_manager.FontProperties(fname=font).get_name()
    mpl.rcParams.update(
        {
            "svg.hashsalt": "baoan-latency",
            "axes.unicode_minus": False,
            "text.color": INK,
            "xtick.color": GRAY,
            "ytick.color": GRAY,
            "font.size": 11,
        }
    )
    fig = plt.figure(figsize=(13, 8.4))
    fig.text(
        0.055, 0.938, "宝安六路线   /   末段覆盖与按时交付", fontsize=21, weight="bold"
    )
    fig.text(
        0.055,
        0.891,
        "上图固定选站和先进先出队列，仅改变覆盖。下图使用同一部署，比较两种队列的 1 秒按时率。",
        color=GRAY,
    )
    layout = read("coverage_summary")
    full = read("summary")
    for col, (p, load) in enumerate(
        [("150", "高负载   69.632 Mbps"), ("200", "低负载   52.224 Mbps")]
    ):
        left = 0.094 + col * 0.485
        ax = fig.add_axes([left, 0.585, 0.36, 0.195])
        ax.set_title(
            load + "    /    R5 末段无解码时长（秒）", fontsize=12, loc="left", pad=10
        )
        for i, k in enumerate(["R5", "R5_pc", "R5_ap", "R5_dual"]):
            v = float(
                next(
                    r["decode_gap_s"]
                    for r in layout
                    if r["period_ms"] == p and r["layout"] == k
                )
            )
            c = TEAL if i == 3 else "#738da4"
            ax.barh(i, v, color=c, height=0.58)
            ax.text(v + 0.26, i, f"{v:.2f}", va="center", color=c)
        ax.set_xlim(0, 17)
        ax.set_xticks([0, 5, 10, 15])
        ax.set_yticks(range(4), ["原部署", "仅 PC5", "仅 Wi-Fi", "双链路"])
        ax.invert_yaxis()
        bx = fig.add_axes([left, 0.16, 0.36, 0.294])
        bx.set_title("六路线   /   按时率变化（%）", fontsize=12, loc="left", pad=10)
        for j, s in enumerate(ROUTES + ["all"]):
            values = {
                r["arm"]: float(r["ontime_pct"])
                for r in full
                if r["scene"] == s and r["period_ms"] == p
            }
            a, b = values["wide"], values["bound"]
            bx.plot([a, b], [j, j], color="#afbfca", lw=2, zorder=1)
            bx.scatter(
                a, j, s=42, facecolor="white", edgecolor=RED, linewidth=1.7, zorder=2
            )
            bx.scatter(b, j, s=25, c=TEAL, zorder=3)
            bx.text(
                113,
                j,
                f"{b - a:+.1f}" if abs(a - b) > 0.05 else "0.0",
                ha="right",
                va="center",
                color=TEAL if b >= a else RED,
            )
        bx.set_xlim(-1, 114)
        bx.set_xticks([0, 25, 50, 75, 100])
        bx.set_yticks(range(7), ["R1", "R2", "R3", "R4", "R5", "R6", "均值"])
        bx.set_ylim(6.52, -0.5)
        bx.axhline(5.5, color=GRID, ls="--")
        for a in [ax, bx]:
            a.set_axisbelow(True)
            a.spines[:].set_visible(False)
            a.grid(axis="x", color=GRID, lw=0.65)
            a.tick_params(length=0, pad=7)
    fig.text(0.055, 0.074, "○  先进先出", color=RED)
    fig.text(0.178, 0.074, "●  限制插队", color=TEAL)
    fig.text(
        0.297,
        0.074,
        "右列为提升的百分点。每条路线、每档负载各 5 对实验，均值按路线等权。",
        color=GRAY,
    )
    fig.text(
        0.055,
        0.03,
        "按时率包含到期前未交付的块。提高按时率可能延长部分旧块的等待，P95 时延见报告。",
        fontsize=10,
        color=GRAY,
    )
    fig.savefig(OUT / "comparison.png", dpi=125)
    path = OUT / "comparison.svg"
    fig.savefig(path, metadata={"Date": None})
    path.write_text(
        "".join(line.rstrip() + "\n" for line in path.read_text().splitlines())
    )
    plt.close(fig)


if __name__ == "__main__":
    draw()

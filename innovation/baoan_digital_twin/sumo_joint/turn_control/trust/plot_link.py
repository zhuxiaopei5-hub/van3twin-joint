"""Display measured probes and the trade-off on held-out runs, as SVG and PNG."""

import os

import matplotlib as mpl
import matplotlib.pyplot as plt
from verify_link import BENDS, OUT, read


def main():
    font = os.getenv("BAOAN_FONT", "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc")
    if os.path.isfile(font):
        mpl.font_manager.fontManager.addfont(font)
        mpl.rcParams["font.family"] = mpl.font_manager.FontProperties(fname=font).get_name()
    mpl.rcParams["svg.hashsalt"] = "baoan-trust"
    mpl.rcParams["axes.unicode_minus"] = False
    navy = "#173852"
    teal = "#047968"
    orange = "#ac5025"
    fig = plt.figure(figsize=(11, 6.5))
    fig.text(
        0.045,
        0.91,
        "转弯选站  /  预测站与实测链路冲突时，减小预测权重",
        fontsize=18,
        color=navy,
        weight="bold",
    )
    fig.text(
        0.045,
        0.855,
        "左图为 R3 左转运行号 161 的探测记录。右图为新运行号 181–185 下相对原 GUARD 的配对差值。",
        fontsize=10.8,
        color="#486375",
    )
    ax = fig.add_axes([0.095, 0.40, 0.36, 0.32])
    trace = [r for r in read("r3_timeline") if r["method"] == "LINK63"]
    t = [float(x["t"]) for x in trace]
    for key, name, color in [("dbm4", "节点 4", navy), ("dbm5", "节点 5", teal)]:
        ax.plot(t, [float(x[key]) for x in trace], lw=2.2, color=color, label=name)
    ax.set_ylabel("探测功率（dBm）")
    ax.set_title("R3 出弯前的功率变化", loc="left", pad=13, color=navy)
    ax.legend(loc="lower right", frameon=False, ncol=2)
    ax.tick_params(labelbottom=False)
    b = fig.add_axes([0.095, 0.19, 0.36, 0.139], sharex=ax)
    b.plot(t, [float(r["prior"]) for r in trace], lw=1.8, ls="--", color=navy, label="原权重")
    b.plot(t, [float(r["weight"]) for r in trace], lw=2.2, color=orange, label="调整后")
    b.set_ylabel("预测权重")
    b.set_xlabel("转弯窗口内的仿真时刻（秒）")
    b.set_ylim(-0.1, 1.12)
    b.set_xlim(t[0], t[-1])
    b.legend(loc="lower left", frameon=False, ncol=2, fontsize=9)
    for a in [ax, b]:
        a.spines[:].set_visible(False)
        a.grid(axis="y", color="#dbe4ea")
        a.axvline(13.66, ls=":", lw=1, color="#9aafbc")
        a.tick_params(length=0, pad=5, labelcolor=navy)
    s = {(r["group"], r["method"]): r for r in read("summary")}
    a = fig.add_axes([0.50, 0.145, 0.47, 0.64])
    a.set_axis_off()
    a.text(0, 0.96, "七个转弯窗口", fontsize=13, color=navy)
    for j, label in enumerate(["转弯路段", "弯中解码帧", "窗口补发帧"]):
        a.text(
            [0.015, 0.58, 0.96][j], 0.84, label, ha="left" if j == 0 else "right", color="#486375"
        )
    for j, key in enumerate(BENDS):
        yy = 0.735 - j * 0.102
        if j % 2 == 0:
            a.axhspan(yy - 0.043, yy + 0.051, color="#eef4f8", zorder=-1)
        label = [
            "R1  右转",
            "R3  左转",
            "R4  第一次右转",
            "R4  第二次左转",
            "R5  右转",
            "R6  第一次右转",
            "R6  第二次右转",
        ][j]
        a.text(0.015, yy, label, va="center", color=navy)
        for k, x in [("turn_decoded", 0.58), ("repair_tx", 0.96)]:
            delta = float(s[key, "LINK63"][k]) - float(s[key, "GUARD"][k])
            color = teal if (delta > 0) == (k == "turn_decoded") else orange
            a.text(
                x,
                yy,
                f"{delta:+,.1f}" if delta else "0",
                ha="right",
                va="center",
                color=color if delta else navy,
                fontsize=11,
            )
    a.set_ylim(0, 1)
    fig.text(
        0.045,
        0.045,
        "绿色表示改善。弯中解码只计航向变化期间，补发按整个 19.34 秒业务窗口内实际发送的修复帧计。",
        color="#486375",
        fontsize=10,
    )
    svg = OUT / "comparison.svg"
    fig.savefig(svg, metadata={"Date": None})
    svg.write_text("".join(l.rstrip() + "\n" for l in svg.read_text().splitlines()))
    fig.savefig(OUT / "comparison.png", dpi=120)


if __name__ == "__main__":
    main()

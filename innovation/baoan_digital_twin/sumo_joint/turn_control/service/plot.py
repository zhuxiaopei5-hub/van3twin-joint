"""Independent R5 deployment and six-route admission contrasts."""

import os

import matplotlib as mpl

mpl.use("Agg")
import matplotlib.pyplot as plt
from report import OUT, read


def main():
    font = os.getenv("BAOAN_FONT", "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc")
    if os.path.exists(font):
        mpl.font_manager.fontManager.addfont(font)
        mpl.rcParams["font.family"] = mpl.font_manager.FontProperties(fname=font).get_name()
    mpl.rcParams.update({"svg.hashsalt": "baoan-service", "axes.unicode_minus": False})
    data = {(x["study"], x["period_ms"], x["variant"]): x for x in read("summary")}
    fig = plt.figure(figsize=(12, 6))
    navy = "#142f49"
    grey = "#476079"
    fig.text(
        0.045,
        0.895,
        "宝安车路传输   /   覆盖与队列分别影响什么？",
        fontsize=19,
        weight="bold",
        color=navy,
    )
    fig.text(
        0.045,
        0.824,
        "每档负载使用 5 个网络运行号。左图只改部署或探测范围，右图固定原部署，只改排队规则。",
        fontsize=11,
        color=grey,
    )
    for i, (study, key, title, names, labels, limit) in enumerate(
        [
            (
                "layout",
                "tail_s",
                "R5 末段无发送时长（秒）",
                ["base", "scan", "pc", "ap", "both"],
                ["原部署", "扩大探测", "补 PC5", "调 Wi-Fi", "同时调整"],
                18,
            ),
            (
                "routes",
                "ontime_pct",
                "六路线 1 秒内按时解码率（%）",
                ["base", "age"],
                ["原队列", "替换旧块"],
                110,
            ),
        ]
    ):
        ax = fig.add_axes([0.128 + i * 0.467, 0.215, 0.345, 0.455])
        ax.set_title(title, fontsize=13, loc="left", pad=13, color=navy)
        ax.set_yticks(range(len(labels)), labels)
        ax.set_ylim(len(labels) - 0.53, -0.54)
        ax.set_xlim(0, limit)
        ax.set_xticks([0, 5, 10, 15] if i == 0 else [0, 25, 50, 75, 100])
        ax.spines[:].set_visible(False)
        ax.tick_params(length=0, pad=7, colors=grey)
        ax.set_axisbelow(True)
        ax.grid(axis="x", color="#e4eaf1")
        for p, dy, color, label in [
            ("200", -0.18, "#00796e", "52.22 Mbps"),
            ("150", 0.18, "#b65929", "69.63 Mbps"),
        ]:
            for j, n in enumerate(names):
                x = float(data[study, p, n][key])
                ax.barh(j + dy, x, height=0.27, color=color, label=label if j == 0 else None)
                ax.annotate(
                    f"{x:.2f}",
                    (x, j + dy),
                    xytext=(5, 0),
                    textcoords="offset points",
                    va="center",
                    color=color,
                    fontsize=10,
                )
    fig.legend(
        *ax.get_legend_handles_labels(),
        loc="upper right",
        bbox_to_anchor=(0.95, 0.814),
        ncol=2,
        frameon=False,
        fontsize=10,
    )
    fig.text(
        0.045,
        0.063,
        "旧块仍计入按时率分母。替换旧块后，低、高负载下的平均有效吞吐分别减少 1.51、0.41 Mbps。",
        fontsize=10,
        color=grey,
    )
    fig.savefig(OUT / "service.png", dpi=130)
    svg = OUT / "service.svg"
    fig.savefig(svg, metadata={"Date": None})
    svg.write_text("\n".join(x.rstrip() for x in svg.read_text().splitlines()) + "\n")
    plt.close(fig)


if __name__ == "__main__":
    main()

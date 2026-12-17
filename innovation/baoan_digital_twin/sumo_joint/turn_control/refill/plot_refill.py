"""Show only the incremental effect of grant scheduling."""

from check_refill import OUT, read
from figure import draw

if __name__ == "__main__":
    draw(
        OUT,
        read("paired"),
        "net",
        "宝安六路线  /  固定选站后的调度收益",
        "原净收益策略",
    )

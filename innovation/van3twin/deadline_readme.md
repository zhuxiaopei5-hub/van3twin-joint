# v1.2 截止时间与数据块调度实验

旧版已冻结在本地标签 v1.1（499f28e）。本轮代码位于 dev 工作目录。deadline_results/report.md 为本轮报告，deadline_plan.md 记录导入正式组前的判断规则。编译工具链、输入场景、路径配置见根目录 README。

## 只核验配对数据

在 `innovation/van3twin` 目录运行以下命令。此操作不需要 ns-3 或重新编译，默认使用标准库，Python 3.11 及以上。

```bash
python3 deadline_verify.py
python3 deadline_report.py
```

核验会重算指标、配对差值和时间分解。只靠汇总表不能重新执行物理层仿真。

## 从源代码复跑

在新副本中执行。需要本机 VaN3Twin / ns-3 导出库，外部库未打包。准备工作沿用 README 的环境变量或 paths_local.py。本轮默认运行目录为 deadline_raw，已从 Git 排除。已有结果的目录会校验命令行和二进制摘要。更换构建时，应使用新的工作副本或设置新的 DEADLINE_ROOT。

```bash
python3 prepare.py
python3 build2.py
export DEADLINE_WORKERS=6
python3 deadline_run.py pilot
python3 deadline_stats.py pilot
python3 deadline_run.py confirm
python3 deadline_stats.py confirm
python3 deadline_run.py stress
python3 deadline_stats.py stress
python3 deadline_diagnose.py
python3 deadline_verify.py
python3 deadline_report.py
```

每次启动都会先对照 v1.1 的 JC8、D8、R8 第 21 号精简逐包日志哈希。原版时间分解用预算实验原始日志计算，缺少旧版原始日志时沿用仓库中 baseline_timing.csv。更换操作系统、编译选项或无线库后哈希可能不同，请先检查基线，不宜跳过检查。

## 参数和反馈字段

使用 rescue.cc 和 deadline.inc。deadlineMode 默认 0，保持旧行为。新模式兼容本实验的 8 个初始校验帧、缺口修复、每块最多 600 帧、最多 127 个块的配置。PC5 反馈仍为 32 字节，要求车辆和路侧单元同时支持新字段语义。

- seq 的高位为反馈周期号，低 3 位为原有授权建议，中间 10 位为最早未收齐块的解码缺口。
- last 的低 7 位为最早未收齐的块编号，127 表示完成。随后两个 10 位域为另外两个已部分接收块的缺口。count 的低 14 位为两个块编号，随后 3 位为车辆推荐的可连续发送块数。
- 启用选项 1 时，优先选择缺口最小的已接收部分数据的块。RSU 过滤未授权的块，然后按缺口从小到大派发真实的有线修复指令。每个反馈周期共享 320 帧额度。同一周期同一块只发一条修复指令，追加校验编号独立于初始编号。
- 启用选项 2 时，按缺口分配校验量，保留每轮总上限。选项 4 限制授权和修复，仅在最后能够安排完整数据块时新开授权。车辆根据最近的位置和探测值外推每批结束时的电平，最多看 7 个块。当第一个块的预测值就低于 −65 dBm 时，只建议试发 1 块。RSU 按全站共享剩余字节、发送时间与解码时延收紧建议值。该设计假设 RSU 可实时得知共享预算余额，未模拟独立的余额同步信令。
- 在选项 4 下，RSU 不再沿用旧的 4 或 7 块授权长度。原预测控制器仍用于选站和探测。T7、D7new、R7new 分别以预测、距离、带滞回的 RSSI 选站，三者使用同一套新调度。
- 增加的指令计入控制开销。时间估计沿用原模型的注入与恢复参数，不能保证在突发衰落下所有已授权块都能完成。若实际不足一个整块而仅能补发，调度器可以留有余额。

## 数据与结果索引

- pilot、confirm 和 stress 分别为初试、确认及边界检查。每组 runs.csv 为逐轮记录，summary.csv 为各方法均值，deltas.csv 为 T7 减对照，pairs.csv 为配对不确定性和胜平负。所有比较固定运行号和场景，差值基于未舍入的数值。
- 解码比例和吞吐基于 22.50 s 之前解码完成的块。数据量从所有交给 WiFi 的数据报文扣除，包括重传、校验、尾帧及应用头。控制量按 PC5、探测和回传报文另计。cap_hit 表示剩余不足 2,208 B，equal_usage 为实际发送字节数相等的配对数。
- partial 只统计已拥有但未达到解码条件的源帧，decoding 表示已启动解码但尚未完成的源帧。repair_ticks 为发出修复指令的反馈周期数，multi 表示其中一次指挥修复多个块的周期数。末次发送时间 last_tx_s 与对象完成时间不同。
- baseline_timing.csv 与 confirm_timing.csv 采用不重叠的分段方法。名义发送时间按相邻调度事件中前一条新数据授权估算，超出的部分归入等待，前一条为修复指令时归入修复周期。末次调度到末次发包单独计算。多个块共享同一反馈时只计一次调度。

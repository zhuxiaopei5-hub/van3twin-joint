# VaN3Twin 车路协同下载实验

所有命令都在本目录执行。从仓库根目录进入时先运行 `cd innovation/van3twin`。若已有项目级配置，请将 paths_local.py 放在本目录，或设置下文的环境变量。

| 版本 | 运行说明 | 离线核验 |
|---|---|---|
| v1.0 选站与补发 | 下方基础实验 | `python3 verify.py` |
| v1.1 发送预算 | [预算实验](budget_readme.md) | `python3 budget_verify.py` |
| v1.2 授权与限时修复 | [调度实验](deadline_readme.md) | `python3 deadline_verify.py` |
| v1.3 直路感知融合 | [运动预测实验](motion_readme.md) | `python3 motion_verify.py` |

## 离线复核
在 `innovation/van3twin` 目录运行以下命令，无需启动仿真。verify.py 核对输入与结果清单、逐组均值、已保存的逐包哈希及十份跨编译重复对照。重新计算逐包哈希需使用原始工作目录或重新仿真。

```bash
python3 verify.py
python3 report.py
```

## 数据与指标
- summary.csv、runs.csv、grants.csv、paired_deltas.csv 对应第一阶段。extra_ 前缀对应第二阶段。pin_ 前缀对应限制原站补发的消融。各阶段差值取 J、JC、JC 分别减去同运行号的对照，单位与原指标相同。cross_site.csv 来自对 JC 追加校验帧发站的逐帧追溯。
- F 为固定 WiFi 1，D 为距离，R 为 RSSI 加 3 dB 滞回，P 为预测。数字为固定块数，A 表示 4 和 7 之间自适应，Q 为定向探测，RR 为每轮轮询两个站。J 为预测加自适应和定向探测。C 后缀表示按缺口补校验，JB 为固定校验，JS 为连续重发。Home 强制回到原始授权站补发。未标注探测的基线每轮测五站。RSU 在收到有效报告后才发指令。
- decoded_pct 与 goodput 分别为 22.5 秒前解码块所占源帧百分比及其固定窗口 Mbps。unique_pct 包含恢复和未完成解码的已收源帧。finish 是按时完成标记。finish_s 为任何时刻完成事件的仿真时间，缺失值不参与该列汇总，晚于 22.5 秒仍判失败。old_mbps 用历史分母并采用仿真结束时计数，仅用于回溯。
- switch 为发站改变次数，aba 为压缩连续重复站号后的 A-B-A 次数，无时间限制。probe、poll、pc5、wire 为发出的各类应用消息数。ctrl_bytes 等于 48 × probe 加 32 × (poll + pc5 + wire)，未计协议栈下层开销。topups 只计发出的追加校验。data_tx_mb 含全部数据、冗余与尾帧。eff 为解码有效字节与数据面应用发送字节之比。P95 为首次收到的直接源帧从提交到接收的时延，按最近秩计算。队列、发送、恢复时延沿用 calibration.h。
- 每轮 meta.json 留有实际命令、二进制和逐包摘要。evidence 下含 320 轮决策、截止快照、计数和清单。完整逐包日志仍在本机原实验目录，未加入仓库。实际 PC5 报告序号按时隙与缺口等字段复用，实验协议两端同时更新。控制头没有增大，不代表可以直接接入标准设备。
- 只使用一条直路，固定 SUMO 和 Sionna 输入。用 ns-3 随机运行号配对，链路随策略发生改变，不能当作独立场景。此实现使用理想擦除恢复模型，不执行实际纠删编码。

## 从源码运行
在新克隆的副本执行。需已有匹配的 VaN3Twin / ns-3 导出库、C++17 编译器和运行依赖。运行前设置环境变量 VAN3TWIN_NS（ns-3-dev 目录）、VAN3TWIN_U（依赖库所在的 usr 目录）与 VAN3TWIN_COMPAT（links.json 中两个兼容库文件所在的目录）。也可在本机未跟踪的 paths_local.py 中填写 NS、U、COMPAT 三个路径。脚本与原机系统 Python 3.14、g++ 15 配套。仓库内不含第三方库或容器。构建使用 reference-libraries.json 的 30 个库名，首轮对照使用历史哈希。所有配置与运行编号见 design.json、additional.json、pin-design.json。未压缩的仿真输出建议预留约 26 GB。compact.py 对本次生成的两种辅助物理层 CSV 进行 zstd 无损压缩，逐字节校验通过后仅留压缩副本。

```bash
python3 prepare.py
python3 build.py && python3 run.py check
python3 run.py main stress && python3 analyze.py
python3 build2.py && python3 run2.py && python3 analyze2.py
python3 build3.py && python3 run3.py && python3 analyze3.py
python3 cross.py
python3 verify.py
python3 report.py
```

若只需重跑一个小组，完成 prepare.py 和 build2.py 后，在全新的克隆副本使用下列命令。目录名依次为 extra、额外损耗、运行号、策略。程序按现有 meta.json 跳过已完成试验。

```bash
python3 -c "from run2 import run; [run((8,6,k)) for k in ('J','JB','JC')]"
```

原实验目录保留运行时版本的构建与校验脚本。本仓库使用相对路径记录证据清单，依赖路径单独配置，保留历史基线哈希和库清单。若只需阅读报告，可直接打开 PDF。report.py 使用已有 CSV 生成内嵌矢量图的 HTML，也可通过支持中文的浏览器按 A4、无页边距、打印背景色导出。

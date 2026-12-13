# 等发送预算实验复跑指南

本轮在 van3twin-joint 的 dev 工作目录开发，冻结标签 v1.0 保留。依赖参见项目 README。原始仿真输出保存在 budget_raw，汇总保存在 budget_results。三档主实验用于相同上限下的横向对照，170 MB 单独统计。

## 只检查报告数据

在 `innovation/van3twin` 目录运行以下命令。仅用 Python 标准库，无需启动 ns-3。第一条核验旧版 320 次实验，第二条从新版逐轮 CSV 重新计算所有配对结果，包括预算约束和吞吐口径。

```bash
python3 verify.py
python3 budget_verify.py
```

## 从源码重跑

本机的 paths_local.py 提供依赖路径。换机时按项目 README 配置 NS、U 与 COMPAT。以下命令适用于新检出的副本。若原目录已有结果，请在独立输出目录复跑，以免与旧二进制产生的清单混用。

```bash
python3 prepare.py
python3 build2.py
export BUDGET_ROOT="$PWD/budget_raw/recheck"
export BUDGET_WORKERS=6
python3 budget_run.py check
python3 budget_run.py pilot plus parity holdout pacing
python3 budget_analyze.py pilot
python3 budget_analyze.py plus
python3 budget_analyze.py parity
python3 budget_analyze.py holdout
python3 budget_analyze.py pacing
```

- check 先比对 6 份不设预算的 8 dB 逐包日志，再用 90 MB 在完整记录模式和精简模式各跑一次，要求实际发包字节、计数和解码事件一致。其他场景在仿真内部实时限制所有发站合计字节数。主实验只减少日志量，完整保存控制消息和解码结束事件。
- pilot 对应运行号 11–15，plus 用同一组号补跑 170 MB。parity 对应 16–20。holdout 对应 21–50，专门验证 8 dB 和 150 MB。pacing 复用这 30 个 JC8 对照，并单独补跑固定旧授权等待时间的 JC8old。每次使用相同随机种子 1，不同运行号改变 ns-3 随机流。阶段内对照用同一运行号，轨迹和回放信道保持相同。
- 重新计算后 budget_results 中同名表格会更新。每个任务只读已完成且参数和二进制一致的缓存。需要保留所有旧统计时，可在另一份副本运行。
- 数据预算由 --dataBudgetBytes 指定，0 为不限。--initialParity 为每个满块起始校验帧数，默认 82，取 8 为固定低冗余，取 -1 为按预测信号分档。只有缺口修复模式启用非默认值。准备数据时必须实际使用匹配的输入哈希。

## 如何读表

每个阶段中，runs.csv 每行是一次仿真。summary.csv 汇总五轮或三十轮，deltas.csv 是同运行号的差值，pairs.csv 汇总差值和胜平负。pilot 与 plus 用 JC 减去对照，parity 用 Jvar 减去对照，holdout 和 pacing 用 JC8 减去对照。正的解码百分比差表示该方法多解码了数据，正的字节差表示花费更多。95% 区间按单个场景的配对 t 计算，无多重性校正，不能代表道路间不确定性。

| 字段 | 含义 |
|---|---|
| decoded_pct / goodput_mbps | 截止前完成解码块内的源帧占比、对应的固定窗口有效吞吐 |
| complete / completed | 单轮整对象按时完成标志、汇总表中按时完成次数 |
| data_bytes / cap_hit / hits | 数据面实际发送字节、剩余不足一帧的标志、触及上限的轮数 |
| efficiency_pct | 已解码有效载荷字节除以实际数据面发送字节，以百分数表示 |
| overhead_pct | 初始和追加校验、尾帧及重发源帧占数据面发送字节的百分比 |
| switch / probes | 选定数据发送站变更次数、全会话实际发出的探测帧数 |
| ctrl_bytes | 应用层控制字节，含探测、PC5、轮询及调度指令，不含下层封装 |
| equal_usage | 实际数据面发送字节完全相等的配对数 |
| last_tx_s | 最后一次释放数据帧的仿真时刻，不代表对象完成时刻 |

每个数据面报文含 2,176 B 载荷和 32 B 应用头。全站共享余额，不允许拆帧。余额不足时禁止继续发送数据和发放新的数据授权，已发报文仍然能到达并解码。反馈和探测继续到 22.5 s。控制字节另计。数据面预算与空口资源占用时间不能直接等同。

## 生成文字报告

完成各阶段的分析后执行以下命令。确认组对原 JC 的差值同时涉及首发冗余和调度等待，需结合 JC8old 理解。报告正文描述本次已完成的具体实验，变更设计后应复核正文中的结论。

```bash
python3 budget_verify.py
python3 budget_report.py
```

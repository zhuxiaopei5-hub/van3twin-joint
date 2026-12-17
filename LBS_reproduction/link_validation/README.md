# LBS 链路核查与六路线独立实验

[14 页原图对照](output/pdf/LBS_link.pdf) · [实验摘要](output/results.md) · [逐点对照](output/comparison.csv) · [预设方案](protocol.md) · [开发组验收](dev/checks.csv)

本文对应 Li 等的 [Look Before Switch，arXiv v1](https://arxiv.org/abs/2511.05195v1)。复用本地论文源文件，图 5 为单例图形对照，图 6 至 9 通过原始 PDF 的矢量坐标近似读数，表 III 取自 TeX。文件与哈希见 paper/provenance.json。所有实验均为 35 GHz 深圳宝安 OSM 重建场景下的 LBS 链路仿真，未使用 VaN3Twin 网络实验结果和道路实测数据。

## 执行顺序

在仓库根目录运行 `python3 LBS_reproduction/verify_experiments.py` 可在临时目录复算结果。查看[复核与重跑说明](../reports/experiments.md)了解依赖、独立重跑和历史校验记录。

## 代码和数据

- ptc_step.m、map_policy.m 等七个文件由 devgate.py 与上一轮逐字节比较。PROB 使用 algorithm2 分模型累计规则，换站后清空计数，当前目标有效且达到阈值才可触发。DIST 保留每邻站连续计数。K 取 0、2、4、8、16、32。感知算法 K=0 也要求首个可执行观测。A3 的 K 表示 K 个 20 ms 周期。
- make_scene.m 和 coherent.m 保存同场景的旧相位与几何相位信道。旧版逐块增加随机反射相位。修订版使用负的缓存延迟相位与正的来波方向位移相位。最近射线点之间采用局部平面波近似，未保证跨缓存点的相位连续性。
- run_prob.m 和 run_radio.m 记录决策时可得信息。beams.m 只离线评估链路，预测时使用块前信息，换站时用触发时的源站位置估计。首次启动没有历史时使用码本。车端面板以仿真航向为参考。A3 沿用首径参考接收，基站端在新信道上重新扫描。DIST 用 KF 估计高度。没有使用未来车位来选站。
- payload.m 以完整可发传输块计算。落在中断中的块计为中断损失，已发块按查表 BLER 计算期望解码损失。计划容量为 255.2544 Mbps，采用 on_ssb_prb_cdm1_s6 配置。图 8 原版按已连接时间与旧表计算。修订主口径按实际尝试发送的传输块载荷比特加权，普通下行、SSB 重叠和特殊时隙各自查表。两组表 III 和吞吐始终采用同一分资源口径。旧表为 CDM2，分表为 CDM1。图 8 的统计分母是复现实验的选择。
- evaluate.m 每档分别运行四种方法的两个版本，再对修订版两种感知方法多计算一个接收方向消融。每个种子有 6 × 10 条读数，120 组共 7,200 条。它们共享场景，不能当作 7,200 个独立样本。final/prob.csv 为 R6 的时刻、直行、左转、右转、更新标志。final/events.csv 是触发、命令、中断完成、源站和目标站。
- output/runs.csv 中 legacy 为旧实现，修订组 A3 使用 coh_legacy，DIST3D 和 PROB 使用 coh_both，coh_prior 为修订发射与旧接收。losPct、ber2Pct、ber3Pct 按连接时间计，payloadLoS、payload2、payload3 按载荷计。gt16 和 lt10 分别为已连接时 SNR 超过 16 dB 和低于 10 dB 的时间百分比。avgBeamLoss 仅为分段几何发射方向损失诊断，未按时长加权。channelErr 为原接收参考下两种阵列计算的最大绝对差，单位 dB。
- analyze.py 验证种子集合、时长和载荷守恒、PROB 站序不变等。output/comparison.csv 保存 168 个原文目标和新旧偏差。fig8_grid.csv 与 fig8_points.csv 是二乘二交叉核查，channel_bundle 为 1 表示链路联合修订，bit_weight_and_LUT 为 1 表示改为比特加权及分表。两因素各自内部仍有多项变动。ranking.csv、paired.csv 给出按路线分层的配对区间，重抽种子 20261216，5,000 次，未做多重比较调整。
- replay.m、split_check.py 和 examples.m 负责事后诊断。K 为 16、32。按事件边界的并集划分两边均在线且同站、两边均在线且异站、仅本侧在线三个区域。保持调度和中断不变，将区域外已连接时段的 SNR 置于查表零损失端，读取区域内解码损失，并断言各区域之和等于原始值。几何方向仅作离线对照。partition.csv 的 route=0 为六路等权，节省均按 DIST 损失减 PROB 损失。partition_raw.csv 的 arm=1 为 PROB，2 为 DIST，损失为本侧正值，浮点余量可能约为 1e-11 Mbps。
- audit/examples.csv 记录每路首个正式种子的所有站对时段。站号 0 表示中断。audit/geometry.csv 为固定缓存位置复核。output/position_audit.csv 按路线每 20 ms 起点对所有基站检查，不表示服务站失效率。audit/bounds.csv 检验同分母假设。

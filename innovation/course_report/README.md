# LBS 复现与 VaN3Twin 联合调度课程汇报

2026 年 12 月 15 日，深圳大学课程汇报，26 页。

[可编辑 PPTX](LBS_VaN3Twin.pptx)　[PDF 预览](LBS_VaN3Twin.pdf)　[逐页讲稿](speaker_notes.docx)

| 页码 | 内容 | 证据与实现 |
|---|---|---|
| 1–11 | 单站雷达、六维模型、原文图表与本地复现 | [差异分析](../../LBS_reproduction/reports/paper_comparison.md) · [逐次结果](../../LBS_reproduction/reports/main_profile_all_cases.csv) |
| 12–14 | 直路仿真与 VAHST 实车收帧对照 | [实验说明](../van3twin/straight_road_gps/) · [接收链诊断](../van3twin/straight_road_gps/diagnostics/median.csv) |
| 15–19 | 宝安建模、转向与遮挡风险选站 | [宝安场景](../baoan_digital_twin/) · [净收益实验](../baoan_digital_twin/sumo_joint/turn_control/net_gain/) |
| 20–26 | 预测服务量、按时交付与消融 | [调度机制](../baoan_digital_twin/sumo_joint/turn_control/capacity/) · [六路线汇总](../baoan_digital_twin/sumo_joint/turn_control/capacity/results/routes_means.csv) |

实车数据仅用于直路收帧对照。宝安按时率来自仿真。原论文 35 GHz NR 复现与 Wi-Fi 数据传输实验的吞吐口径不同，分别比较各自的基线。第 19 页为早期选站实验，第 23 页为正式调度实验，两个批次的收益不能相加。

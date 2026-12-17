# 创新实验

| 子目录 | 研究问题 | 建议起点 |
|---|---|---|
| [link_timing](link_timing/) | PROB 确定目标后，何时换站，是否经过中间站 | [六路线配对结果](link_timing/results/REPORT.md) · [测量消融](link_timing/results/tables.md) |
| [window_risk](window_risk/) | 固定探测成本和时延时，何时观测邻站、如何根据报告和 100 ms 服务窗口决定切换 | [v13 主算法](window_risk/v13/src/plan_information_handover.m) · [维护版](window_risk/v13_m1/) |
| [van3twin](van3twin/) | 车辆接近多个 WiFi 发送站时，如何通过 PC5 控制和跨站修复提高限时交付 | [直路融合指南](van3twin/motion_readme.md) · [调度程序](van3twin/rescue.cc) |
| [baoan_digital_twin](baoan_digital_twin/) | 宝安建筑遮挡如何改变六条路线的直达和反射路径 | [Blender 模型](baoan_digital_twin/blender/baoan.blend) · [Sionna RT](baoan_digital_twin/rt/scene.xml) |
| [直路与实车对照](van3twin/straight_road_gps/) | GPS 分区授权能否重现实车收帧顺序和功率分布 | [离线验证](van3twin/straight_road_gps/verify_snapshot.py) |
| [宝安联合调度](baoan_digital_twin/sumo_joint/) | 有限的发送机会该留给哪些数据块 | [正式结果](baoan_digital_twin/sumo_joint/turn_control/capacity/) · [未知终点研究](baoan_digital_twin/sumo_joint/turn_control/opportunity/) |
| [课程汇报](course_report/) | 如何对照原论文、真实接收记录与六路线实验 | [演示文稿](course_report/LBS_VaN3Twin.pptx) · [讲稿](course_report/speaker_notes.docx) |

窗口风险与直路实验共享运动估计思路。VaN3Twin v1.3 接入几何六维状态估计，使用直路 SUMO 轨迹与 Sionna 离线信道，未接入完整的 NR 窗口规划器或宝安三维路口。做对照时分别使用各自的基线、时限和吞吐分母。

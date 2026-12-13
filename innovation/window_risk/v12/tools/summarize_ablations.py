#!/usr/bin/env python3
from pathlib import Path
import csv,json,sys
r=Path(__file__).resolve().parent.parent;o=r/'experiments/pilot'/sys.argv[1];s=json.loads((o/'summary.json').read_text());pairs=list(csv.DictReader((o/'ablations.csv').open()))
lines=['# 已确认恢复分支消融','', 'NO_RECOVERY关闭持续低质时的恢复选测量和已确认邻站恢复，保留相同窗口、观测、运动估计、报告重规划和预算；方法轮换执行顺序。', '', '| 条件 | 吞吐差 Mbps [95%道路聚类区间] | 未达标比例差 [95%区间] |','|---|---:|---:|']
for reg in ['nominal','margin6','sensor_bias','stress_pooled']:
 q={x['metric']:x for x in pairs if x['dataset']=='both' and x['regime']==reg and x['baseline']=='NO_RECOVERY'}
 def fmt(metric):
  z=q[metric];return f"{float(z['difference']):+.6f} [{float(z['ciLow']):+.6f}, {float(z['ciHigh']):+.6f}]"
 lines.append(f"| {reg} | {fmt('throughputMbps')} | {fmt('serviceOutageFraction')} |")
lines+=['','预算上限相同，实际探测量见means.csv；该模块可能改变后续轨迹和测量，不能解释为固定轨迹上的单步效应。']
(o/'ABLATIONS.md').write_text('\n'.join(lines)+'\n')
print('RECOVERY_ABLATION_WRITTEN')

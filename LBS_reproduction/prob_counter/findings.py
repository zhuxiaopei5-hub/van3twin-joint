from recheck import *
import sys
b=D/('tmp/preview' if '--preview' in sys.argv else 'output')
def idx(table,*cols):
    return {tuple(z[c] for c in cols):z for z in read(b/(table+'.csv'))}
O=idx('summary','method','K')
P=idx('comparison','method','K','metric')
Z=idx('contrasts','method','baseline','K','metric')
E=idx('mae','method','metric')
F=idx('losses','baseline','K','group')
T,G,V,C=modes+['DIST']
names=['连续计数','算法 2 分模型累计','有效累计']
text=[]
add=text.append
n=int(O[G,'16']['n'])
add('# PROB 计数方式实验结论\n')
add(f'本地六条路线，每条 {n//6} 个新种子，共 {n} 个独立场景，{n*36:,} 行结果。同一场景内各方法和各档 K 成对比较。论文数值来自 [Li 等，arXiv v1](https://arxiv.org/abs/2511.05195v1)。图中数值为近似读图，表 III 为原表值。')
add('\n## 1. 高阈值结果\n')
add('| K | 方案 | 匹配参考站序 | 少切 | 等次数异序 | 多切 | 乒乓次数 | 平均 BER | 有效吞吐 Mbps |')
add('|---:|---|---:|---:|---:|---:|---:|---:|---:|')
for k in ('16','32'):
    for m,label in zip(modes,names):
        z=O[m,k]
        add(f"| {k} | {label} | {z['match']}/{n} | {z['missing']} | {z['wrong']} | {z['extra']} | {z['pingpong']} | {float(z['BER']):.6g} | {float(z['Mbps']):.3f} |")
    for m,label in [(C,'本地 DIST'),(G,'原文 PROB'),(C,'原文 DIST')]:
        col='paper' if label.startswith('原文') else 'local'
        add(f"| {k} | {label} | — | — | — | — | — | {float(P[m,k,'BER'][col]):.6g} | {float(P[m,k,'Mbps'][col]):.3f} |")
add('\n站序是上轮独立于本批种子的 K=8 本地诊断参照，不代表作者提供的最优站序。匹配、少切、等次数异序和多切按行程计，四项和为总行程数。乒乓按 1.5 秒内切回上一站的事件计，与前四列可能重叠。')
add('\n## 2. 分模型累计相对各对照的吞吐差\n')
add('| K | 对照 | 吞吐差 Mbps | 95% 配对区间 | 改善 / 持平 / 回落 | 解码损失节省 Mbps | 中断损失节省 Mbps |')
add('|---:|---|---:|---|---:|---:|---:|')
for k in ('16','32'):
    for m,label in zip([T,V,C],['连续计数','有效累计','DIST']):
        z=Z[G,m,k,'Mbps'];q=F[m,k,'all']
        add(f"| {k} | {label} | {float(z['pairedDelta']):+.4f} | [{float(z['low']):+.4f}, {float(z['high']):+.4f}] | {z['positive']} / {z['ties']} / {z['negative']} | {float(q['crcSavingMbps']):+.4f} | {float(q['interruptionSavingMbps']):+.4f} |")
add('\n先按各自路线时长把损失比特换成速率，再用对照组减分模型累计组。两类节省之和为净吞吐差。区间由路线内种子配对重采样 5,000 次得到，反映当前六路线的种子波动。')
add('\n## 3. 与论文的差距\n')
add('| 论文位置 | 六个 K 的平均绝对误差 | 连续计数 | 分模型累计 | 有效累计 |')
add('|---|---|---:|---:|---:|')
for f,no,label in [('rate','图 6','切换率，次/s'),('intPct','图 7','中断占比，百分点'),('losPct','图 8','非视距，百分点'),('ber2Pct','图 8','BER > 0.01，百分点'),('ber3Pct','图 8','BER > 0.001，百分点'),('BER','表 III','平均 BER'),('Mbps','图 9','吞吐量，Mbps')]:
    add(f'| {no} | {label} | '+' | '.join(f"{float(E[m,f]['allK']):.6g}" for m in modes)+' |')
add('\n曲线差异不能仅用一个 K 点判定。图 5 在报告中对照完整概率曲线。图 8 沿用连接时长权重与分段查表，表 III 按发送载荷比特加权，图 9 计整块 CRC 成功的期望有效载荷。')
add('\n## 4. 逐路线诊断\n')
add('| 路线 | K | 连续匹配 | 累计匹配 | 有效累计匹配 | 连续 Mbps | 分模型累计 Mbps | 有效累计 Mbps | DIST Mbps |')
add('|---|---:|---:|---:|---:|---:|---:|---:|---:|')
R=idx('routes','route','K','method')
for i in range(1,7):
    for k in ('16','32'):
        line=[f'R{i}',k]+[R[str(i),k,m]['match'] for m in modes]+[f"{float(R[str(i),k,m]['Mbps']):.3f}" for m in modes+[C]]
        add('| '+' | '.join(line)+' |')
add('\n[返回实验说明](../README.md) · [完整 PDF](pdf/LBS_PTC.pdf) · [全部图表逐点数据](comparison.csv) · [分组损失分解](losses.csv)')
(b/'results.md').write_text('\n'.join(text)+'\n')

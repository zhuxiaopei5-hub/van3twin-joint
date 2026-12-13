"""Generate the short report from the audit CSVs. Python stdlib only."""
from budget_verify import read_rows,HERE
from statistics import mean
from pathlib import Path
folder=HERE/'budget_results'
def get(st,what):return list(read_rows(folder/st/(what+'.csv')))
def find(st,l,m,key='summary'):
    return {x.get('policy',x.get('control')):x for x in get(st,key)
            if x['loss_db']==l and x['cap_mb']==m}
def table(labels,rows):
    head=labels.split('|')
    return '\n'.join(['| '+' | '.join(map(str,row))+' |' for row in [head,[':---']+['---:']*(len(head)-1)]+list(rows)])
def fmt(v,n=2):return f'{v:.{n}f}'
def vs(v):return f'{v:+.2f}'
def rec(r):return f"{r['wins']}/{r['ties']}/{r['losses']}"
def interval(r):return f"{vs(r['low95'])} 至 {vs(r['high95'])}"
def performance(s,order):
    return table('策略|解码 %|Mbps|按时完成|发送 MB|效率 %|追加校验帧|切换|控制 kB',[
      [k,fmt(r['decoded_pct']),fmt(r['goodput_mbps']),f"{r['completed']}/{r['n']}",fmt(r['data_bytes']/1e6),fmt(r['efficiency_pct']),fmt(r['topup'],1),fmt(r['switch'],2),fmt(r['ctrl_bytes']/1000)]
      for k in order for r in [s[k]]])
def delta_table(p,methods):
    return table('JC8 对照|解码差（百分点）|配对 95% 区间|胜/平/负|同字节配对',[
      [k,vs(p[k]['decoded_pct']),interval(p[k]),rec(p[k]),str(p[k]['equal_usage'])+'/30'] for k in methods])
def report():
    H=find('holdout',8,150);P=find('holdout',8,150,'pairs')
    H.update(find('pacing',8,150));P.update(find('pacing',8,150,'pairs'))
    z=H['JC8'];ref=P['JC']
    best=max(('D8','R8'),key=lambda k:H[k]['decoded_pct'])
    alt=H[best]
    assert all(H[k]['decoding']==0 for k in ('JC8','D8','R8'))
    lines=[]
    for l in [0,4,8,12]:
        for m in [90,120,150]:
            s=find('pilot',l,m)
            lines.append([l,m]+[fmt(s[k]['decoded_pct']) for k in ('J','JS','JB','D7QC','R7QC','JC')]+[str(sum(x['hits'] for x in s.values()))+'/30'])
    pilot=table('损耗 dB|上限 MB|位图 J|重发 JS|固定 JB|距离 D7QC|RSSI R7QC|联合 JC|触顶次数',lines)
    trial=[]
    for l,m in [(0,150),(8,90),(8,120),(8,150),(12,150)]:
        s=find('parity',l,m)
        trial.append([l,m]+[fmt(s[k]['decoded_pct']) for k in ['JC','JC8','Jvar','Dvar','Rvar']]+[str(s['JC8']['completed'])+'/5',str(s['JC8']['hits'])+'/5'])
    trial_table=table('损耗 dB|上限 MB|原 JC|固定低冗余 JC8|分档 Jvar|分档 Dvar|分档 Rvar|JC8 按时|JC8 触顶',trial)
    plus=[]
    for l in (0,4,8,12):
        s=find('plus',l,170)
        plus.append([l]+[str(s[k]['completed'])+'/5' for k in ('J','JS','JB','D7QC','R7QC','JC')]+[fmt(s['JC']['decoded_pct']),fmt(s['JC']['data_bytes']/1e6)])
    plus_table=table('损耗 dB|J|JS|JB|D7QC|R7QC|JC|JC 解码 %|JC 发送 MB',plus)
    grant_cost=H['JC8old']['decoded_pct']-H['JC']['decoded_pct']
    first=lambda w:w['parity_tx']-w['topup']
    print('holdout',performance(H,['JC','JC8','D8','R8','Jvar','Dvar','Rvar','JC8old']))
    print(delta_table(P,['JC','D8','R8','Jvar','Dvar','Rvar','JC8old']))
    md=f"""# VaN3Twin 车路协同下载等预算实验

2026 年 12 月 12 日 · dev 工作目录 · 冻结基线 v1.0（722759c）

## 结论

在 8 dB 额外损耗、150 MB 数据面上限下，将首发校验从 82 帧降到 8 帧，按新块长调整授权等待并保留后续按缺口补发，30 轮平均解码比例从 **{fmt(H['JC']['decoded_pct'])}% 提高到 {fmt(z['decoded_pct'])}%**，差值 {vs(ref['decoded_pct'])} 个百分点。平均有效吞吐变化 {vs(ref['goodput_mbps'])} Mbps。JC8 按时完成整个对象 {z['completed']}/30。

相同首发校验配置下，JC8 相对距离策略 D8 的差值为 {vs(P['D8']['decoded_pct'])} 个百分点，相对 RSSI 策略 R8 为 {vs(P['R8']['decoded_pct'])} 个百分点。应分别评价冗余调度和选站，不能把相对原 JC 的全部增益归给预测选站。

## 1　确认实验 · 30 个新运行号

使用运行号 21–50，只验证 8 dB、150 MB。各组都按解码缺口补发。JC 是原联合方案，每满块固定首发 82 个校验帧。JC8、D8、R8 每满块均发 8 个校验帧，分别采用预测动态授权、距离固定 7 块和 RSSI 固定 7 块。Jvar、Dvar、Rvar 按预测信号分档。JC8old 仅用于分离授权等待时间的影响。

{performance(H,['JC','JC8','D8','R8','Jvar','Dvar','Rvar','JC8old'])}

“追加校验帧”仅计修复阶段额外发出的校验帧。效率按每轮的解码有效载荷除以实际数据面字节后取均值。数据面发送字节计入应用头，吞吐量只计算有效载荷。控制量另列。

{delta_table(P,['JC','D8','R8','Jvar','Dvar','Rvar','JC8old'])}

差值取同一运行号 JC8 减对照。胜平负按已解码源帧数判断。同字节配对指两种方法实际发出的应用层数据字节完全一致。95% 区间采用配对差值的 t 区间，仅用于描述本条轨迹内的随机变化，多项比较未校正。所有差值均由未舍入的数据计算。

### 增益从哪里来

- 原 JC 与 JC8 的平均首发校验帧分别为 {fmt(first(H['JC']),1)} 和 {fmt(first(z),1)}，后续补发从 {fmt(H['JC']['topup'],1)} 变为 {fmt(z['topup'],1)} 帧。平均总校验帧变化 {z['parity_tx']-H['JC']['parity_tx']:+.1f} 帧，源帧发送数变化 {z['source_tx']-H['JC']['source_tx']:+.1f} 帧。
- 只改首发校验并保持原等待时间，JC8old 相对 JC 为 {vs(grant_cost)} 个百分点。再根据较短的数据块调整授权间隔，JC8 相对 JC8old 为 {vs(P['JC8old']['decoded_pct'])} 个百分点。分解对应此处的顺序，不能外推为两个完全独立的效应。
- 当前 150 MB 只能容纳 67,934 个完整数据面报文。将 65,536 个源帧全部送达，即使忽略首发校验和尾帧，最多仅剩 2,398 个报文的空间。强损耗下，修复和冗余仍会挤占这部分预算。

### 同样采用 8 个首发校验帧，哪一步还有差距

比较 JC8 和两个同配置基线中解码比例较高的 {best}。以下按每轮平均源帧数核算。已接收包括按擦除模型恢复的源帧。未完成整块解码既可能来自剩余缺帧，也可能来自解码还未结束。

{table('方案|末次发送时刻 s|截止已接收|已接收但未完成块解码|已解码',[[k,fmt(H[k]['last_tx_s'],3),fmt(H[k]['unique'],1),fmt(H[k]['unique']-H[k]['decoded'],1),fmt(H[k]['decoded'],1)] for k in ('JC8','D8','R8')])}

JC8 比 {best} 平均少解码 {fmt(alt['decoded']-z['decoded'],1)} 帧。其中 {fmt(alt['unique']-z['unique'],1)} 帧来自截止时已接收数量差，另有 {fmt((z['unique']-z['decoded'])-(alt['unique']-alt['decoded']),1)} 帧来自已接收但未计入整块解码的差额。逐轮核对解码开始和完成事件后发现，JC8、D8 和 R8 共 90 次运行在截止时均没有已启动但还没结束的解码任务。因此这部分差额对应尚未收齐的数据块。该分解只定位损失发生的环节，尚未证明发送时序是原因。下一轮应在相同首发配置下单独更改最后几次授权，比较优先补齐接近解码的数据块与继续发新块的得失。

## 2　原方案的公平性检查

运行号 11–15，表中数值均为截止解码百分比。每个单元格取 5 轮平均。触顶次数按 6 种方案合计 30 次统计。J 每次修复最早的 32 帧位图，JS 连续重发，JB 固定追加最多 320 帧校验。三者与 JC 共享选站及探测规则。D7QC 和 R7QC 均获得与 JC 相同的缺口修复和定向探测。此表每满块的初始校验均为 82 帧。

{pilot}

- 0 dB 时，同一预算内六种方法的解码量相同。8 dB、90 MB 时，JC 低于 J 和 JS。8 dB、150 MB 时，JC 超过两个采用相同修复机制的选站基线约 0.92 个百分点。12 dB、150 MB 时则略低于两者。
- 8 dB、150 MB 下，J 在 5 轮中均未触顶。此时 JC 相比 J 的差值包含更充分利用发送机会的作用。不能将其表述为实际消耗完全相同条件下的节省。

## 3　为何补跑 170 MB

冻结版使用 109 个满块及 1 个 136 源帧的尾块。按 82 个初始校验帧、尾块同比例取整和每块 2 个尾帧计算，单轮完整发出所有原始报文需要约 164.97 MB。另设 170 MB，专门看有空间发完时能否赶上截止时刻。各方案列为整对象完成次数。

{plus_table}

8 dB 下，JC 和 JB 平均都解码 90.82%，平均数据面发送量分别为 159.65 和 166.74 MB。两者均未按时交付完整对象。

## 4　如何改进首发冗余

探索组使用新运行号 16–20。保留原有缺口反馈，在首发时比较固定 8 帧和信号分档。分档读取上一次成功探测并根据前后位置估计首尾 RSSI，取较弱值。达到 −54 dBm 发 8 帧，达到 −58 dBm 发 32 帧，更弱时保留 82 帧。分档结果通过既有 32 字节反馈头传递，未查询未来信道。每次授权的等待时长随块长调整。阈值和候选值均为探索配置。

{trial_table}

0 dB、150 MB 下，JC8 五轮均按时完成，平均发送 147.12 MB。8 dB 下，较低首发冗余让更多预算留给源帧和后续修复。12 dB 下需要同时关注剩余预算和截止前可用时间。这里每个单元格只有五轮，确认试验仅覆盖其中一个条件。

## 5　测量与边界

- 五个发送站共享一个数据面上限。每个数据面报文计 2,176 字节载荷和 32 字节应用头。新数据、重发、初始和追加校验、尾帧均在交给 WiFi 发送前扣费。余额不足一个完整报文便停止放行，在途帧仍可接收和解码。探测、PC5 和有线控制指令另计。
- 以 3.16 至 22.50 秒为固定窗口。解码比例按截止前解码完成的数据块所含源帧数除以 65,536。有效吞吐为这些源帧的载荷比特数除以 19.34 秒。首发与追加校验均经过队列和无线链路。控制字节和数据字节都不代表物理层空口时长。
- 关闭预算时，6 份基准逐包日志与冻结证据哈希一致。90 MB 下，完整日志与精简日志的控制统计、实际发送量、截止快照和解码事件相符。主实验 360 次，170 MB 补充 120 次，首发冗余探索 175 次，确认 210 次，等待时间消融另加 30 次。合计 895 次，不重复计算共享对照，不含回归测试。
- 各组使用同一条直路、5 m/s 和相同的 SUMO / Sionna 回放。额外损耗同时施加于两条无线链路。运行号改变 ns-3 随机流，不能等同为多条道路。FEC 沿用理想擦除计数模型。8 帧仅是已试配置，尚未证明最优。该实验未覆盖真实编码、路口转向和多车竞争。
"""
    (folder/'report.md').write_text(md)
if __name__=='__main__':report()

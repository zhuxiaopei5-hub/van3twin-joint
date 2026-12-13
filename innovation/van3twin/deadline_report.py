"""Render a Markdown experiment note using only frozen and new local CSVs."""
from deadline_verify import OUT,read_rows
import statistics as st
import csv

def tables(stage,source='summary',l=8,m=150):
    return {r.get('policy',r.get('control')):r for r in read_rows(OUT/stage/(source+'.csv')) if r['loss_db']==l and r['cap_mb']==m}
def table(header,rows):
    return '\n'.join('| '+' | '.join(map(str,r))+' |' for r in [header.split('|'),[':---']+['---:']*header.count('|'),*rows])
def f(v,n=2):return f'{v:.{n}f}'
def s(v):return f'{v:+.2f}'
def metrics(db,keys):
    return table('方法|已解码 %|Mbps|发送 MB|效率 %|未收齐帧|补发周期|切换|控制 kB|整对象按时',
      [[k,f(r['decoded_pct']),f(r['goodput_mbps']),f(r['data_bytes']/1e6),f(r['efficiency_pct']),f(r['partial'],1),f(r['repair_ticks']),f(r['switch']),f(r['ctrl_bytes']/1000),str(r['completed'])+'/'+str(r['n'])] for k in keys for r in (db[k],)])
def report():
    pilot=tables('pilot');main=tables('confirm');pairs=tables('confirm','pairs')
    t=main['T7'];jc=main['JC8'];one=main['T1']
    order=['JC8','D8','R8','T1','D7new','R7new','T7']
    paired=table('T7 减对照|解码差（百分点）|配对 95% 区间|胜/平/负|吞吐差 Mbps|发送差 MB',
        [[k,s(r['decoded_pct']),f"{s(r['low95'])} 至 {s(r['high95'])}",f"{r['wins']}/{r['ties']}/{r['losses']}",s(r['goodput_mbps']),s(r['data_bytes']/1e6)] for k in order[:-1] for r in (pairs[k],)])
    cases=[]
    for l,m in [(0,150),(12,150),(8,90),(8,170)]:
        a=tables('stress','summary',l,m)
        cases.append([l,m]+[f(a[k]['decoded_pct']) for k in order[:4]+['T7']]+[f(a['T7']['data_bytes']/1e6),str(a['T7']['completed'])+'/5'])
    context=table('损耗 dB|上限 MB|JC8 %|D8 %|R8 %|T1 %|T7 %|T7 发送 MB|T7 完成',cases)
    note=f"""# VaN3Twin 截止时间与多块修复实验

2026 年 12 月 13 日 · 本地 dev 工作目录 · 对照版本 v1.1（499f28e）

## 1　核心结论

在 8 dB 额外损耗、150 MB 数据面上限、22.50 s 截止的直路仿真中，完整方案 T7 的 30 轮平均解码比例为 **{f(t['decoded_pct'])}%**，有效吞吐为 **{f(t['goodput_mbps'])} Mbps**。相对原联合方案 JC8 提高 {f(pairs['JC8']['decoded_pct'])} 个百分点，相对原距离选站 D8 和 RSSI 选站 R8 分别变化 {s(pairs['D8']['decoded_pct'])} 和 {s(pairs['R8']['decoded_pct'])} 个百分点。

最值得保留的是一次反馈修复多个块。仅做批量修复的 T1 已达 {f(one['decoded_pct'])}%。给 RSSI 同样的批量修复和授权机制后，T7 与它的差值为 {s(pairs['R7new']['decoded_pct'])} 个百分点。完整方案的整对象按时完成为 {t['completed']}/30。解码比例衡量交付数据量，不能当作对象完成率。

## 2　原方案的 237 毫秒差距

复核 v1.1 运行号 21–50 的原始日志。JC8 与 R8 的平均末次发送时刻分别为 22.035 s 和 21.798 s。两者差值按调度事件拆分如下。

| 时间段 | JC8 减 R8，毫秒 |
|:---|---:|
| 非末次新数据授权的名义占用 | +11.37 |
| 名义占用之后到下一次调度的等待 | +83.79 |
| 修复指令到下一次调度 | +68.99 |
| 末次指令到末次发送 | +73.02 |
| 合计 | +237.17 |

两组首个指令的平均到达时刻相同。JC8 平均每轮有 1.23 次 4 块短授权，修复占 22.50 个反馈周期，R8 的对应值为 0 和 21.77。旧版每个周期只处理最早未完成块，即使首次修复只需少量帧，也要等下一轮才能处理另一个块。上述分段描述等待位置，单项因果贡献还需要消融验证。

## 3　改动与初次验证

1. **批量修复。** 继续使用 32 B 的 PC5 反馈头。车辆报告最早缺口及另外最多两个部分收齐块的缺口，RSU 仅处理已授权块，按缺口从小到大安排补发。每轮合计仍最多发送 320 个校验帧，有线指令逐条计入控制量。
2. **精确补发。** 按当前缺口分配，不再预加原先的 14% 与额外两帧。补发在仿真中仍可能丢失。
3. **限定新授权长度。** 车辆从最近成功探测和位置变化预测各块结束时的信号。以 −65 dBm 为启发式门槛，最多外推 7 块，极弱时建议 1 块试发。RSU 再按可用字节、截止时间和解码时延限制批量，避免开始注定装不下的整块。修复时也检查时间和字节余额。此处估计短期可用块数，未训练独立的断链时刻预测器。

运行号 51–55。T1、T2、T4 分别只开上述第 1、2、3 项。T3 打开前两项。T7 三项全开。各行均为 5 轮平均值，最后一列为计数。

{metrics(pilot,['JC8','D8','R8','T1','T2','T3','T4','T7'])}

预设放行规则为 T7 平均解码比例超过 JC8、D8、R8，整对象完成率不降低，并符合预算。首轮通过后锁定二进制，用新运行号确认。

## 4　30 轮确认实验

运行号 56–85。三种旧对照均为每 600 个源帧初始配 8 个校验帧，保留原有按需探测和缺口修复。JC8 为原预测选站，D8 为距离选站，R8 为带滞回的 RSSI。D7new 和 R7new 将同一套 T7 调度分别交给距离与 RSSI 选站，用来区分选站和调度的收益。

{metrics(main,order)}

“未收齐帧”表示已接收到但所在块尚未满足解码条件的源帧数量。控制量含 PC5、探测、轮询和回传消息，按应用层统计。效率为各轮解码载荷除以实际数据面发送字节再取平均。

{paired}

配对差值从未舍入数据计算。每行统计相同运行号上的解码胜平负。区间使用配对 t 法，未做多重比较校正，只描述固定轨迹和信道下的随机变化。相同的是可用预算上限，实际消耗可以不同。

- T7 平均每轮有 {f(t['multi'])} 次反馈实际指挥了多个块的补发。补发周期由 JC8 的 {f(jc['repair_ticks'])} 次变为 {f(t['repair_ticks'])} 次。最后发包平均提前 {f((jc['last_tx_s']-t['last_tx_s'])*1000,1)} ms。
- 对比只做批量修复的 T1，完整方案平均少发送 {f((one['data_bytes']-t['data_bytes'])/1e6)} MB，未收齐帧由 {f(one['partial'],1)} 变为 {f(t['partial'],1)}。较早停发也可能是余额装不下另一整块，不能据此推断文件已完成。

## 5　边界条件

运行号 86–90，四个额外条件均未重新调参。每格 5 轮，独立于确认组统计。

{context}

### 哪里仍然受限

- 在 12 dB、150 MB 下，T7 比 JC8 多解码 3.84 个百分点。在 8 dB、90 MB 下两者持平。后者的 T1 反而下降，说明不能单独依赖批量修复。
- 在 8 dB、170 MB 下，T7 平均只发送 156.10 MB，五次均已对整个对象发出源数据授权。截止时一次全部完成，两次缺 136 帧，两次缺 600 帧。此时还有剩余发送预算，应优先检查弱链路末段的补发机会。不能将平均解码 99.55% 解读为接近 100% 的文件完成率。
- T7 相比使用相同新调度的 RSSI 少切换约 1.07 次，但多发送约 0.33 MB。解码差值区间包含零，证据不足以断言预测选站独立占优。建议下一轮在不同速度和遮挡轨迹上测试尾块补发的反馈时机，并保持相同的发送上限。

## 6　复核范围

共计 40 次初试、210 次确认和 100 次边界检查，共 350 次仿真。另用运行号 21 核对三种旧对照，逐包记录的 SHA-256 均与 v1.1 相同。检查项包括控制指令晚于或同刻收到反馈、授权区间连续、每轮补发总额、无重复块以及截止解码和实际发送字节。

固定 5 m/s、单条直路、一份 SUMO / Sionna 回放、5 个 WiFi 发送站。接收完成时间以解码结束事件为准。有效吞吐按已解码源帧数乘以 2,176 B 和 8，再除以 19.34 s 和 10⁶。数据面上限按十进制 MB，单帧收费 2,208 B，含校验、重发、尾帧和应用头，控制另计。

该实验沿用理想擦除恢复模型，假设 RSU 可即时获得共享预算余额。运动外推采用直路速度信息，尚未涵盖六维转向预测、实际编码器、真实测量开销与多车运行。研究主张应聚焦反馈与授权调度，跨路线泛化需要另行试验。
"""
    (OUT/'report.md').write_text(note)
    print(paired,context,sep='\n')
if __name__=='__main__':report()

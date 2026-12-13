from details import *
import math
A=table('summary');B=table('extra_summary')
U=list(csv.DictReader(open('extra_runs.csv')))
def col(db,k,x,l=8):return float(db[str(l),k][x])
def vals(k,x,l=8):return [float(r[x]) for r in U if r['policy']==k and int(r['loss'])==l]
def f(x,n=2):return f'{x:.{n}f}'
def dec(k,x='decoded_pct'):return col(B,k,x)
def pct(a,b,x):return f((1-dec(a,x)/dec(b,x))*100)
def diff(a,b,x='decoded_pct'):return f(dec(a,x)-dec(b,x))
def ft(a,b,c):return f(col(A,a,c,0)-col(A,b,c,0))
def num(x):return f(x,1).removesuffix('.0')
def page(topic,over,title,body,first=False):
 n=len(pages)+1;tag='h1' if first else 'h2'
 pages.append(f'<section><header><b>VaN3Twin　/　V2X 实验研究</b><span>{topic}　·　2026.12.12</span></header><main><div class="over">{over}</div><{tag}>{title}</{tag}>{body}</main><footer><span>直路场景　 /　 NR-PC5 控制与 WiFi 数据传输</span><span>实验与创新报告　　 {n:02d}　/　06</span></footer></section>')
def tbl(cols,rows,em=(),tight=False):
 return '<table class="'+('tight' if tight else '')+'"><tr>'+''.join('<th>'+x+'</th>' for x in cols.split('|'))+'</tr>'+''.join(('<tr class="em">' if i in em else '<tr>')+''.join('<td>'+str(x)+'</td>' for x in r)+'</tr>' for i,r in enumerate(rows))+'</table>'
def txt(x,y,t,sz=14,color='#284b60',anchor='start',bold=0):
 return f'<text x="{x}" y="{y}" font-size="{sz}" font-weight="{700 if bold else 400}" fill="{color}" text-anchor="{anchor}">{t}</text>'
def rect(x,y,w,h,c,rad=0):return f'<rect x="{x}" y="{y}" width="{w}" height="{h}" fill="{c}" rx="{rad}"/>'
def svg(h,s):return f'<svg viewBox="0 0 690 {h}" xmlns="http://www.w3.org/2000/svg">{s}</svg>'
teal='#00786e';navy='#27516b';muted='#7c98ab';amber='#b6651a'
def bars(data,lim=100,unit='%',pitch=35):
 s=''
 for i,(lab,val,c) in enumerate(data):
  y=i*pitch+4
  s+=txt(0,y+16,lab,14)+rect(170,y,430,21,'#edf2f4')+rect(170,y,430*val/lim,21,c)+txt(686,y+16,f(val)+unit,14,c,'end',1)
 return svg(len(data)*pitch,s)
pages=[]
page('研究结论','实验 01–02　/　320 次分组仿真','车路协同下载中的预测选站<br>与按解码缺口补发',f'''
<p class="lead">车辆经过五个路侧发送点时，如何在有限的接触时间内交付更多可用数据？我们把 LBS 中的预测选站和按需探测思路接入 VaN3Twin，并在弱链路下检验了四种数据修复方式。</p>
<div class="split metric">
<div><b>常规场景按时完成</b><strong>{B['0','JC']['completed']} / 5</strong>全部 110 个数据块解码</div>
<div><b>受压场景解码比例</b><strong>{f(dec('JC'))}%</strong>比位图修复高 {diff('JC','J')} 个百分点</div>
<div><b>追加校验帧减少</b><strong>{pct('JC','JB','topups')}%</strong>与固定补冗余方案相比</div>
</div>
<h3>同样的选站与授权规则，修复方式改变了交付量</h3>
<p class="caption">图 1　额外损耗 8 dB，运行号 6–10。各条显示截止前完成解码的源帧占比，满刻度为 100%。</p>
{bars([(lab,dec(k),c) for lab,k,c in [('原 32 位位图','J',muted),('连续重发源帧','JS',navy),('固定追加校验帧','JB',navy),('按缺口追加校验帧','JC',teal)]])}
<h3>建议把研究重点放在解码缺口反馈上</h3>
<p>常规直路上，距离选站配合固定 7 块授权已能按时完成。预测选站的独立收益有限。真正拉开差距的环节出现在弱链路下，原协议每周期只能反馈一小组缺帧，后续新数据必须等待。</p>
<p>本轮实验中，车辆改为反馈当前数据块还差多少个有效编码帧，任一获选发送点都能补足所需冗余。按缺口补发与固定补冗余在五轮中的解码量逐轮相同，前者平均少发 {f(dec('JB','data_tx_mb')-dec('JC','data_tx_mb'))} MB 数据面报文。</p>
<div class="box warn"><b>适用范围　</b>额外损耗下，按缺口补发仍为 0/5 按时完成。90.82% 衡量已解码的数据量。实验只使用一条直路和同一份信道回放，尚需独立道路和真实编码器验证。</div>
''',True)
flow=svg(120,''.join(rect(i*177,4,155,76,'#e5f3f0' if i in (0,3) else '#edf3f6',5)+txt(i*177+77,32,a,15,teal if i in (0,3) else navy,'middle',1)+txt(i*177+77,59,b,12.5,navy,'middle')+(txt(i*177+165,48,'→',17,navy,'middle') if i<3 else '') for i,(a,b) in enumerate([('车辆估计','位置、速度与探测值'),('PC5 反馈','选站、块数与缺口'),('RSU 有线指令','授权、修复或探测'),('WiFi 广播','源帧与独立校验帧')]))+txt(345,106,'接收端更新数据块状态和测量值，供下一次 100 ms 反馈使用',13,teal,'middle',1))
page('实验设计','01　/　问题与控制链路','一次授权覆盖多长时间，下一站由谁接手？',f'''
<p class="lead">车辆沿直路连续下载一个 136 MiB 对象。路侧单元通过 NR-PC5 接收车辆报告，经有线回传指令调度 WiFi 广播。这里的切换指数据发送点变更。</p>
{flow}
<h3>保持原直路工程的通信与业务参数</h3>
{tbl('设置|本轮采用的参数',[
('交通与位置','1 辆车，5 m/s，5 个发送点间隔 15 m，位置每 100 ms 更新'),
('传播与无线','Sionna 信道回放，WiFi 5.29 GHz / 80 MHz，802.11ax MCS 7'),
('控制链路','PC5 5.89 GHz / 10 MHz，有线回传 1 Gbps，单程 1 ms'),
('数据对象','65,536 个源帧，每帧 2,176 B，满块 600 源帧、82 校验帧和 2 尾帧'),
('时间与压力','仿真 24 s，首次车辆报告 3.16 s，截止 22.50 s，双链路额外损耗 0 或 8 dB')])}
<p class="caption">SUMO 轨迹和 7,712 条信道记录固定。不同运行号改变 ns-3 随机流。PC5 频段和带宽沿用工程假设，未经硬件校准。</p>
<h3>预测选站与授权如何联动</h3>
<p>车辆根据最近两个位置估算速度，匀速外推至授权结束。候选站最近一次成功探测须在 350 ms 内，且 RSSI 高于 −85 dBm。联合方案枚举候选站和 4、7 两种块数。</p>
<div class="formula"><i>S</i> = 120<i>k</i> / ⌈<i>h</i> / 0.1⌉ − 0.8<i>r</i> − 0.85<i>o</i> − 10 log₁₀(<i>d</i>₀ <i>d</i>ₕ) + <i>I</i></div>
<p class="note"><i>h</i> 为预计服务秒数，<i>k</i> 为块数，<i>d</i> 为距离（米）。用对数距离变化外推 RSSI。<i>r</i> 为首尾较弱信号低于 −56 dBm 的差值，<i>o</i> 为期末比最近站多出的距离超过 1 m 的部分，两者均取非负值。上次反馈推荐过该站时 <i>I</i> 取 1。系数为启发式设定。</p>
<div class="box"><b>测量有成本　</b>初始两轮全站探测。此后优先请求 0.35 s 后的最近站，推荐站不同时也请求它。链路偏弱或邻站距离接近时加测候选，每轮至多两个站。探测请求经 PC5 和有线链路传递，后续报告才能使用返回值。规划器不查询未来信道。</div>
''')
def origin(k,label):
 a=A['0',k]
 return [label,f(float(a['unique_pct'])),f(float(a['decoded_pct'])),f(float(a['goodput'])),str(a['completed'])+'/5',num(float(a['switch'])),num(float(a['probe']))]
page('第一阶段','02　/　运行号 1–5，17 种策略 × 2 种损耗','常规直路上，增大授权先解决了发送瓶颈',f'''
<p class="lead">原 RSSI 策略每轮下发 49 次新数据授权，每次 1,200 帧，合计 58,800 帧。即使全部到达，仍比对象总量少 6,736 帧。只改选站无法填补这部分缺口。</p>
<h3>授权周期为何影响交付上限</h3>
<p>每次授权后，RSU 按预计发送时间等待，再在下一次有效报告到达时调度。两块预计用时 346 ms，通常需要等待四轮报告。增大批量可以减少等待空档。</p>
{tbl('每次授权|估计占用|理想报告间隔|名义发送速率',[
('2 块','346 ms','400 ms','3,000 源帧/s'),('4 块','681 ms','700 ms','3,429 源帧/s'),('7 块','1,182 ms','1,200 ms','3,500 源帧/s')])}
<p class="caption">按 100 ms 取整估算，不含控制抖动、补发和最后不足一块的影响。完整交付至少需平均每秒 3,389 个源帧。</p>
<h3>表 1　常规场景的关键对照</h3>
{tbl('方案|已接收 %|已解码 %|Mbps|按时|切换|探测',[origin(k,lab) for k,lab in [('F2','固定 WiFi 1 · 2 块'),('R2','RSSI · 2 块'),('D2','距离 · 2 块'),('P2','预测 · 2 块'),('R4','RSSI · 4 块'),('R7','RSSI · 7 块'),('D7','距离 · 7 块'),('D7Q','距离 · 7 块按需'),('PA','预测 · 动态全探测'),('RR','预测 · 动态轮询'),('J','联合方案 J')]],(1,6,10),True)}
<p class="caption">已接收按截止前去重接收和 FEC 恢复的源帧计。已解码只计解码完成的块。Mbps 采用固定 19.34 s 窗口。切换和探测均为每轮平均次数。RSSI 基线带 3 dB 滞回。</p>
<div class="box"><b>归因　</b>J 相对原 RSSI 的解码吞吐提高 {ft('J','R2','goodput')} Mbps，切换由 22.4 次降至 4 次。相对距离固定 7 块，J 的探测减少 71.28%。给距离策略同样的按需探测后，仅剩 284 与 280 次的差别，两者交付持平。</div>
''')
def repair(k,lab):
 return [lab,f(dec(k)),f(dec(k,'goodput')),num(dec(k,'repairs')),num(dec(k,'topups')),f(dec(k,'data_tx_mb')),f(dec(k,'eff'))]
page('第二阶段','03　/　运行号 6–10，13 种策略 × 2 种损耗','把反馈粒度从一组缺帧扩展到整个数据块',f'''
<p class="lead">第一阶段加 8 dB 后，J 平均下发 77.8 次修复命令，解码比例降至 60.06%。全站探测的预测动态方案达到 63.90%。因此，我们保留选站规则，转而检验修复机制。</p>
<h3>为什么位图会拖慢后续传输</h3>
<p>旧协议每 100 ms 反馈最早未收齐的 32 帧分组。当缺帧分布在一个 600 帧数据块的多个分组时，系统要多次等待下一轮报告。在首个缺口消失前，RSU 优先修复已授权数据，推迟新数据授权。</p>
<h3>车辆报告剩余缺口，发送点按量追加校验帧</h3>
<div class="formula"><i>D</i> = max(0, <i>K</i> − <i>N</i><sub>s</sub> − <i>N</i><sub>p</sub>)　　　 <i>B</i> = min(320, ⌈1.14<i>D</i>⌉ + 2)</div>
<p>对最早缺帧所在块，<i>K</i> 表示源帧总数，<i>N</i><sub>s</sub> 和 <i>N</i><sub>p</sub> 分别为已拥有的源帧数和不同校验帧数。车辆将缺口 <i>D</i> 编入 32 字节反馈头的序号字段。进入修复时，发送点追加 <i>B</i> 个编号互异的校验帧，仍需排队并经过无线信道。1.14 和上限 320 是本轮工程参数。</p>
<h3>表 2　相同联合控制器下的四种修复方式</h3>
{tbl('修复策略|解码 %|Mbps|修复次数|追加帧|发送 MB|效率 %',[repair(k,lab) for k,lab in [('J','位图 J'),('JS','连续重发 JS'),('JB','固定冗余 JB'),('JC','缺口冗余 JC')]],(3,))}
<p class="caption">固定冗余每次最多发 320 个校验帧，尾块不超过块长。连续重发从首个缺帧开始，按相同缺口公式发源帧，到块尾停止。追加帧只统计额外校验。发送量含源帧、校验帧、尾帧和应用头，按十进制 MB 统计。效率为解码载荷除以这些字节数。</p>
<div class="box"><b>收益与代价　</b>JC 比 J 少用了 {pct('JC','J','repairs')}% 的修复命令，平均新授权量由 39,600 增至 63,480 源帧，解码吞吐提高 {diff('JC','J','goodput')} Mbps。同时，数据面发送量增加 {f(dec('JC','data_tx_mb')-dec('J','data_tx_mb'))} MB。与 JB 相比，JC 少发 {pct('JC','JB','topups')}% 的追加校验帧，总发送量减少 {pct('JC','JB','data_tx_mb')}%。</div>
''')
def pairplot():
 s=''
 for j,x in enumerate([50,60,70,80,90,100]):
  u=100+101*j;s+=rect(u,19,1,151,'#d2dfe2')+txt(u,13,str(x)+'%',12,navy,'middle')
 for j,(a,b) in enumerate(zip(vals('J','decoded_pct'),vals('JC','decoded_pct'))):
  y=38+29*j;u=100+10.1*(a-50);v=100+10.1*(b-50)
  s+=txt(0,y+5,'运行 '+str(j+6),13)+rect(u,y-1.5,v-u,3,'#b6d5d1')
  for cx,c in [(u,muted),(v,teal)]:s+=f'<circle cx="{cx}" cy="{y}" r="5" fill="{c}"/>'
  s+=txt(685,y+5,'+'+f(b-a),13,teal,'end',1)
 return svg(177,s)
def strong(k,lab):
 return [lab,f(dec(k)),f(dec(k,'goodput')),num(dec(k,'switch')),num(dec(k,'probe')),f(dec(k,'ctrl_bytes')/1000),f(dec(k,'p95_ms'))]
C=table('pin_summary')
home=col(C,'Home','decoded_pct')
page('独立贡献','04　/　受压场景的配对结果与消融','让所有选站策略都能按缺口补发',f'''
<p class="lead">第二阶段，JC 在五次配对中均优于原位图方案。让距离和 RSSI 策略使用相同修复机制后，选站策略之间的差距缩小到约一个百分点以内。</p>
<h3>图 2　五轮解码比例的变化</h3>
<p class="caption">灰点代表原位图 J，绿点代表缺口补发 JC。横轴从 50% 起，右侧为逐轮差值，单位为百分点。</p>
{pairplot()}
<h3>表 3　相同损耗、相同运行号下的强对照</h3>
{tbl('策略|解码 %|Mbps|切换|探测|控制 kB|P95 ms',[strong(k,lab) for k,lab in [('R2','原 RSSI · 2 块'),('D7','距离 · 7 块'),('D7C','距离 · 7 块加修复'),('D7QC','距离 · 按需加修复'),('R7C','RSSI · 7 块加修复'),('R7QC','RSSI · 按需加修复'),('JC','联合方案 JC')]],(6,),True)}
<p class="caption">控制量按应用层累计，含探测、PC5、回传指令及轮询消息，单位为十进制 kB。P95 为直接收到且首次计入的源帧从提交到接收的时延分位数，再取五轮均值，不含等待授权和恢复帧。</p>
<p>与距离按需加修复相比，JC 平均多解码 {diff('JC','D7QC')} 个百分点，4 胜 1 平。与 RSSI 固定 7 块加修复相比，JC 平均解码比例相同，探测从 975 降到 301.6 次，控制字节数减少 {pct('JC','R7C','ctrl_bytes')}%。</p>
<div class="box warn"><b>必须由新站接手吗？　</b>五轮中，16,767 个追加校验帧里有 2,843 个由其他站发出。强制原站修复时解码比例为 {f(home)}%，允许跨站时为 {f(dec('JC'))}%。本组证据支持按缺口补发，未显示跨站本身带来稳定优势。</div>
''')
page('审计与建议','05　/　证据边界与后续工作','如何复核结果，如何判断下一步价值',f'''
<h3><span class="num">01</span>统一交付和时延口径</h3>
<p>主指标用 22.50 s 前已触发解码完成事件的数据块所含源帧数 <i>N</i> 计算。末块按实际 136 帧计。全部 110 块解码且出现对象完成事件，才记为按时完成。吞吐量分母固定，提前完成也不缩短窗口。</p>
<div class="formula"><i>R</i> = 100 × <i>N</i> / 65,536　%　　　 <i>G</i> = 8 × 2,176 × <i>N</i> / (19.34 × 10⁶)　Mbps</div>
<p>历史 RSSI 结果为 88.71% 和 52.35 Mbps，按仿真结束时的去重源帧数和首帧起算。本报告同一批逐包记录按截止解码计为 87.89% 和 51.85 Mbps。第二阶段常规场景 JC 在五次运行中均完成，平均完成时刻 21.92 s，未触发追加校验。</p>
<h3><span class="num">02</span>实验完整性与可重复性</h3>
<p>第一阶段 170 次，第二阶段 130 次，原站限制消融 20 次，共 320 次。消融包含 10 次重复对照。五个运行号共用一条轨迹和同一份信道，不能视作五条独立道路。所有比较按损耗和运行号配对，阶段间不混算。</p>
<p>使用本机导出的 VaN3Twin / ns-3 库重编译。30 个链接库中有 6 个与历史清单哈希不同。固定 WiFi 1 与原 RSSI 共 10 份逐包日志均与历史记录逐字节一致。消融重复的 10 份 JC 日志也与第二阶段一致。程序核验了探测因果顺序、授权范围、解码计数和追加校验编号。</p>
<h3><span class="num">03</span>建议的研究题目与下一轮验收</h3>
<div class="box"><b>面向间歇车路连接的解码缺口反馈与自适应冗余调度</b><br>将低开销探测作为辅助机制。下一轮在相同发送字节预算下，与固定补冗余和距离选站加同款修复配对，换用独立路口、不同速度和突发遮挡，并纳入真实编码、计算时延及跨站缓存开销。优先检验受压场景的整对象按时完成率。</div>
<p class="note">当前 FEC 按不同校验帧数量抽象恢复，假设各站可取得同一对象。尚未实现实际编码矩阵与缓存同步。直路版沿用 LBS 的选站思路，未移植六维转向识别、毫米波 gNB 切换或 100 ms 服务风险定价。此处 100 ms 是反馈周期。</p>
<h3>相关研究与本轮贡献范围</h3>
<div class="refs">平台见 <a href="https://doi.org/10.1109/TWC.2026.3685710">Pegurri 等，VaN3Twin，IEEE TWC</a>。预测式 V2X 孪生已有<a href="https://re.public.polimi.it/handle/11311/1310341">实时验证</a>，按解码自由度反馈也见 <a href="https://web.mit.edu/medard/www/mpapers/randomlinear.pdf">Lucani 等的网络编码工作</a>。本轮贡献集中在既有 PC5 反馈头内传递缺口，以及对选站、批量和修复成本的分离验证。</div>
''')
Path('report.html').write_text('<!doctype html><html lang="zh-CN"><meta charset="utf-8"><title>VaN3Twin 车路协同下载实验与创新报告</title><style>'+Path('design.css').read_text()+'</style><body>'+''.join(pages)+'</body></html>')

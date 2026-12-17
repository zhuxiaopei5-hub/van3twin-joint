"""Typeset a compact vector report with the five original paper panels from the local TeX archive."""
from devgate import D,rows as read,methods
from analyze import ks
from pathlib import Path
import os, sys, math, re
import numpy as np
from reportlab.pdfgen.canvas import Canvas
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.lib.colors import HexColor
from pypdf import PdfReader,PdfWriter,Transformation
from pypdf.generic import RectangleObject
preview='--preview' in sys.argv
base=D/('tmp/preview' if preview else 'output')
temp=D/'tmp/pdfs'
temp.mkdir(parents=True,exist_ok=True)
dest=base/'pdf'
dest.mkdir(exist_ok=True)
def idx(file,fields):
    return {tuple(int(x[k]) if k in ('K','route') else x[k] for k in fields):x for x in read(base/(file+'.csv'))}
P=idx('comparison',['method','K','metric'])
R=idx('routes',['K','route'])
E=idx('mae',['method','metric'])
arms=methods
A,B,C,G=arms
M=idx('summary',['method','bundle','K'])
Z={int(a['K']):a for a in read(base/'ranking.csv')}
F={(int(a['channel_bundle']),int(a['bit_weight_and_LUT']),a['metrics']):float(a['mae']) for a in read(base/'fig8_grid.csv') if a['Kgroup']=='full'}
n=int(Z[16]['n'])
names=['A3 1 dB','A3 3 dB','DIST','PROB']
colors=['#1976AE','#D9501B','#DEAA16','#79408C']
def val(a,k,f,w='new'):return float(P[a,k,f][w])
def z(k,f):return float(Z[k][f])
def met(a,k,f):return float(M[a,'1',k][f])
def ci(k,change=False):
 return '[%+.3f, %+.3f]'%tuple(z(k,f) for f in (['changeLo','changeHi'] if change else ['lo','hi']))
ink='#102F48'; muted='#536C7C';teal='#00776A';rust='#AE4519';rule='#D5E1E7';light='#F0F6F7'
pdfmetrics.registerFont(TTFont('CN','/usr/share/fonts/truetype/droid/DroidSansFallbackFull.ttf'))
W,H=1000,690
can=Canvas(str(temp/'layout.pdf'),pagesize=(W,H),pageCompression=1)
refs={};pg=0
def txt(x,y,s,sz=13,col=ink,b=False,align='l',maxw=None):
    parts=[(a,'CN' if ord(a[0])>127 else ('Helvetica-Bold' if b else 'Helvetica')) for a in re.findall(r'[\x00-\x7f]+|[^\x00-\x7f]+',str(s))]
    width=sum(pdfmetrics.stringWidth(a,f,sz) for a,f in parts)
    if maxw and width>maxw:sz*=maxw/width;width=maxw
    x-=width*{'l':0,'r':1,'c':.5}[align]
    assert x>=0 and x+width<=1000.1,(s,x,width)
    can.setFillColor(HexColor(col))
    for a,f in parts:
        can.setFont(f,sz);can.drawString(x,H-y,a);x+=pdfmetrics.stringWidth(a,f,sz)
def line(x,y,x2,y2,c=rule,w=.8):
    can.setStrokeColor(HexColor(c));can.setLineWidth(w);can.line(x,H-y,x2,H-y2)
def rect(x,y,w,h,c):
    can.setFillColor(HexColor(c));can.rect(x,H-y-h,w,h,stroke=0,fill=1)
def page(section,title,sub):
    global pg
    if pg:can.showPage()
    pg+=1
    txt(44,34,'LBS    /    BAO-AN     +     35 GHz      /      '+section,11,teal,True)
    txt(955,34,'深圳宝安    ·    六路线配对仿真       |       %02d'%pg,11,muted,False,'r')
    txt(43,80,title,26,ink,True);txt(44,111,sub,13.2,muted,maxw=906)
    line(44,130,956,130)
    line(44,647,956,647)
    txt(44,670,'论文图表来源    Li et al.    /    Look Before Switch: Sensing-Assisted Handover in 5G NR V2I Networks    /    arXiv:2511.05195v1',10,muted)
    txt(956,670,('预览' if preview else 'LBS 复现核查')+'    /    2026.12.16',10,muted,False,'r')
def table(x,y,widths,rows,dh=31,fs=13,highlight=()):
    for i,row in enumerate(rows):
        yy=y+i*dh
        rect(x,yy,sum(widths),dh,ink if i==0 else ('#DDF2F0' if i in highlight else (light if i%2 else '#FFFFFF')))
        xx=x
        for j,(s,w) in enumerate(zip(row,widths,strict=True)):
            txt(xx+w/2,yy+dh*.5+fs*.34,s,fs,'#FFFFFF' if i==0 else teal if i in highlight else ink,i==0 or i in highlight,'c',w-9);xx+=w
    line(x,y+dh*len(rows),x+sum(widths),y+dh*len(rows))
def note(y,title,body):
    txt(45,y,title,14,teal,True);txt(177,y,body,13,ink,maxw=776)
def legend(x,y,ids=(0,1,2,3),step=85):
    for j,i in enumerate(ids):
        xx=x+j*step;rect(xx,y-9,12,9,colors[i]);txt(xx+16,y,names[i],11,ink)
def panel(name,x,y,w,h):
    refs[pg-1]=(name,x,y,w,h)
def axes(x,y,w,h,low,high,ticks):
    def yy(v):return y+h-(v-low)*h/(high-low)
    for v in ticks:
        line(x,yy(v),x+w,yy(v));txt(x-7,yy(v)+3,f'{v:g}',10,muted,False,'r')
    line(x,y+h,x+w,y+h,muted)
    return yy

def plot(x,y,w,h,f,hi,ticks,low=0,ids=range(4),curve=False,caption=True):
    yy=axes(x,y,w,h,low,hi,ticks);step=w/6
    for j,k in enumerate(ks):
        xx=x+step*(j+.5);txt(xx,y+h+16,str(k),10,muted,False,'c')
        for q,i in enumerate(ids):
            a=arms[i];v=val(a,k,f);assert low<=v<=hi,(v,f)
            if curve:
                if j:line(xx-step,yy(val(a,ks[j-1],f)),xx,yy(v),colors[i],1.8)
                can.setFillColor(HexColor(colors[i]));can.circle(xx,H-yy(v),2.8,stroke=0,fill=1)
            else:
                bw=step*.099;rect(xx+(q-(len(ids)-1)/2)*bw*1.32-bw/2,yy(v),bw,yy(low)-yy(v),colors[i])
    if caption:txt(x+w/2,y+h+37,'K    /    A3 等待 K × 20 ms，感知方案计数门槛为 K',11,muted,False,'c')
page('RESULTS','PROB 缩小了与 DIST 的吞吐差距，排序仍与论文相反','深圳宝安 OSM 路网  |  六条固定路线，每条 %d 个新种子  |  旧版与修订版逐场景配对  |  PROB 固定算法 2 的分模型累计计数'%(n//6))
txt(44,166,'有效吞吐差    /    PROB 减 DIST，正值表示 PROB 占优，单位 Mbps',16,teal)
body=[['K','论文图 9 约值','旧版','修订版','修订版 95% 区间','变化量','变化的 95% 区间']]
for k in ks:body.append([k,*['%+.3f'%z(k,f) for f in ['paper','legacy','new']],ci(k),'%+.3f'%z(k,'change'),ci(k,True)])
table(44,187,[58,127,103,106,194,120,204],body,34,13,(5,6))
note(464,'排序','六档 K 的均值均为 DIST 更高。K = 16、32 时，PROB 分别有 %d 和 %d 组吞吐高于 DIST，共 %d 组。'%(z(16,'nBetter'),z(32,'nBetter'),n))
note(505,'图 8','两个 BER 面板的平均绝对误差从 %.3f 降至 %.3f 个百分点。方法间改善不均，详见第 8、9 页。'%(F[0,0,'BER_both'],F[1,1,'BER_both']))
note(546,'统计范围','按路线分层，层内对种子配对重采样 5,000 次。逐档取 2.5%% 和 97.5%% 分位数，区间仅反映六条固定路线的随机波动。'.replace('%%','%'))
note(587,'对照依据','表 III 为作者 TeX 原值。图 6 至图 9 共 144 个矢量图近似读数。论文图 5 只做单轨迹对照。')
note(622,'解释限制','图中未公开逐次试验数据和完整统计权重。变化量为修订版减旧版，原文读数误差不计入置信区间。')
page('PHYSICAL MODEL','链路核查覆盖几何、信道、波束和解码','35 GHz，208 个资源块，子载波间隔 120 kHz，基站 4 × 4 阵列、车端 2 × 2 阵列。保留原有功率、噪声、帧结构及中断抽样。')
body=[['检查项','独立核查','本轮处理'],
 ['视距','9 站 × 486 点，建筑棱柱与射线缓存全部一致','保留视距标记，未补造遮挡'],
 ['首径','2,949 条直射链路，路径损耗偏差最大 0.0395 dB','方向角总偏差最大 0.411 度'],
 ['相位','首径相位与正延迟的误差小于 0.000001 rad','负延迟相位叠加位移相位，去除逐块随机重置'],
 ['阵列增益','单位范数导向矢量，峰值功率增益 18.06 dB','用逐射线点积交叉核验，误差须小于 0.01 dB'],
 ['感知波束','基站使用块前预测，车端按航向转换接收方向','目标站首次捕获使用源站在触发时估计的位置'],
 ['距离与 A3','DIST 用估计高度算三维距离，A3 重新扫描八波束码本','A3 保留以首径为参考的接收简化'],
 ['误码查表','全下行、特殊时隙、SSB 重叠分别插值','图 8 保留旧统计，并增加与表 III 同源的统计']]
table(44,154,[116,400,396],body,39,13,(3,5))
note(510,'本地假设','发射功率 23.5 dBm，噪声系数 9 dB，接收噪声约 -80.24 dBm。表 II 未给出这两个链路预算参数。')
note(550,'控制变量','同一场景复用阴影、测量噪声、雷达噪声及中断抽样。几何相位按缓存点附近的平面波近似更新。')
note(590,'简化边界','车端航向作为本机坐标参考。A3 接收端仍有理想化成分。未按算法调整衰减，未重建作者的私有信道。')
note(623,'对照范围','新版联合修订相位、几何与预测波束。只有第 12 页的接收端消融和离线回放能进一步隔离部分影响。')
page('BER LOOKUP','失效概率和平均 BER 能否用同一组样本解释？','设 B 为译码后的误码率。只要样本、权重一致，就能用图 8 的两条尾部概率给表 III 的平均值设下界。')
rect(44,151,912,82,light)
txt(63,182,'E[B]  >=  0.009 P(B > 0.01)  +  0.001 P(B > 0.001)',19,ink,True)
txt(63,214,'每个超过 0.001 的样本至少贡献 0.001，其中超过 0.01 的再加 0.009。代入时先把百分数除以 100。',13,muted)
note(269,'DIST，K = 16','论文约 8.863% 和 14.248%，下界为 0.000940，表 III 仅 0.000547。24 组中有 9 组不满足同口径假设。')
note(305,'如何理解','可能涉及不同的采样单位、加权或 BER 定义。仅凭公开图表无法确定是哪一种。下表给出本地查表结果。')
body=[['本地数据表','BER = 0.01 时 SNR','BER = 0.001 时 SNR','9 dB 译码后 BER','9 dB 译码前 BER']]
for code,lab in zip(['legacy','phy1','phy3','phy4'],['旧链路查表','特殊时隙','全下行','SSB 重叠']):
 u=[float(a['snr_dB']) for a in read(D/'audit/crossings.csv') if a['table']==code and a['metric']=='decoded']
 a=np.loadtxt(D/('audit/'+code+'.csv'),delimiter=',');b=a[a[:,0]==9][0]
 body.append([lab,*['%.3f dB'%v for v in u],'%.6f'%b[1],'%.6f'%b[3]])
table(44,335,[136,200,206,185,185],body,35,13,(3,))
note(548,'阈值翻转','9 dB 时旧表低于 0.01，全下行表高于 0.01。换表会影响边界样本，不能把译码前误码直接代入译码后统计。')
note(584,'独立校验','与留存的 80 次试验验证表相比，三类资源最大 BER 绝对差分别为 0.00126、0.00060、0.00091。')
note(620,'表外处理','SNR 在查表边界截断。16 dB 处三表译码后 BER 和 BLER 均为零，译码前 BER 仍高于 0.001。')
page('VALIDATION','第一版未通过，第二版换样本复核后放行','先检查每路一个历史样本，再用两批互不重叠的开发样本。每批 6 路 × 3 个种子，K 为 16、32，四种方法共 144 条旧版回归。')
body=[['开发批次','指标','旧版','候选','判定']]
for i,where in enumerate(['v1/dev','dev']):
 for row in read(D/where/'checks.csv')[1:]:
  body.append([['第一版','第二版'][i],{'gap16':'K = 16 吞吐差（Mbps）','gap32':'K = 32 吞吐差（Mbps）','Fig8_BER_MAE':'图 8 双阈值 MAE（百分点）'}[row['test']],*['%.4f'%float(row[v]) for v in ['old','new']],['未通过','通过'][int(row['passed'])]])
table(44,155,[144,318,150,150,150],body,35,14,(4,5,6))
note(437,'第一版','先改预测波束、三维距离和统计口径。K = 32 差距扩大，停止该版，保留失败结果。')
note(474,'第二版','加入相位修订和跨站位置共享。K = 16、32 吞吐差都向原图靠近，两个 BER 面板的联合误差下降。')
note(511,'固定条件','选站映射、计数代码保持一致。开发集 PROB 站序不变，无额外乒乓。先锁定代码和验证记录，再运行正式组。')
note(548,'独立种子','983000 + 100 × 路线号 + j，j 为 1 至 20。各路线等权。所有 K 共用同一场景，不把各档当成独立试验。')
note(585,'放行含义','门槛要求两项差值和整体误差改善。能否反转排序、各方案是否都更接近作者结果，在独立组另行检查。')
note(622,'资源守恒','每个场景的有效吞吐、中断损失、解码损失之和均为 255.2544 Mbps，全部按行程总时长归一。')
page('FIG. 5','R6 在 40 秒内完成三次切换','左侧为论文原图，右侧为预选样本 983601，K = 16。实线表示更新，虚线表示暂停更新，中断期间不连线。')
panel('IMM_probability',42,194,422,305);txt(44,166,'作者原图   /   R6',14,teal)
xx=528;yy0=220;w=411;h=220
txt(502,166,'本地   /   三模型概率',14,teal)
y=axes(xx,yy0,w,h,0,1,[0,.25,.5,.75,1])
for tick in range(0,41,5):txt(xx+w*tick/40,yy0+h+15,str(tick),10,muted,False,'c')
data=np.loadtxt(D/'final/prob.csv',delimiter=',')
for i,c in enumerate(['#884299','#DC6723','#007C80']):
 rect(540+115*i,187,14,9,c);txt(562+115*i,196,['直行','左转','右转'][i],11)
 for go in [False,True]:
  path=can.beginPath();pen=False
  for t,v,upd in data[:,[0,i+1,4]]:
   if not np.isfinite(v) or bool(upd)!=go:pen=False;continue
   u=xx+w*t/40
   if pen:path.lineTo(u,H-y(v))
   else:path.moveTo(u,H-y(v))
   pen=True
  can.setLineWidth(.52 if go else 1.3);can.setStrokeColor(HexColor(c))
  if not go:can.setDash(4,3)
  can.drawPath(path);can.setDash()
txt(938,481,'时间（秒）',11,muted,False,'r')
ev=np.loadtxt(D/'final/events.csv',delimiter=',')
note(534,'本地完成时刻','1 到 3 号站 %.3f s，3 到 6 号站 %.3f s，6 到 9 号站 %.3f s。'%tuple(ev[:,2]))
note(576,'差异','论文图中三次切换约在 4、19、35 秒。重建路线、采样位置和观测噪声均可能影响具体时刻。')
note(618,'控制检查','新旧组的 PROB 站序、切换次数、乒乓次数与中断损失逐一相同。曲线仅为选定单例。')
def compare(no,title,source,f,unit,hi,ticks,low=0,curve=False):
 page('FIG. '+str(no),title,'左侧为作者原图，右侧为本轮独立样本的修订版均值。各方案配色对应原图，逐点读数见 comparison.csv。')
 txt(44,163,'作者原图',14,teal);txt(507,163,'本地六路线复跑   /   '+unit,14,teal)
 panel(source,45,175,421,306);line(483,154,483,480)
 legend(509,193,step=110);plot(544,211,396,215,f,hi,ticks,low,curve=curve)
 for j,a in enumerate([C,G]):
  note(520+39*j,a+'，K = 16','论文约 %.5g，旧版 %.5g，修订版 %.5g。修订版六档平均绝对误差 %.5g。'%(*[val(a,16,f,v) for v in ['paper','legacy','new']],float(E[a,f]['new'])))
compare(6,'感知方案的切换率低于论文','HO_rate1','rate','切换率（次/s）',.8,[0,.2,.4,.6,.8])
note(600,'统计范围','每条行程内完成的切换次数除以行程秒数，再等权平均。A3 在相位修订后重新扫描码本，切换次数随之变化。')
compare(7,'切换中断与解码失败分别记账','Interruption_percentage_cropped','intPct','中断时间占比（%）',3.2,[0,.8,1.6,2.4,3.2])
note(600,'时间口径','用实际中断总时长除以行程时长。失去的下行比特还受时隙位置影响，因此不能直接用中断占比换算吞吐。')
page('FIG. 8','图 8 的主要偏差集中在 DIST 的两个误码阈值','上排为论文原图。下排按本地实际尝试发送的载荷比特加权，纵轴为百分比，横轴为 K。各面板使用单独刻度。')
panel('Outage_probability1_cropped',226,134,548,235)
legend(285,390,step=115)
for j,(f,label) in enumerate([('losPct','无直射路径'),('ber2Pct','BER > 0.01'),('ber3Pct','BER > 0.001')]):
 x=74+304*j
 txt(x+120,419,label,12,teal,True,'c')
 mx=max(val(a,k,f) for a in arms for k in ks)
 hi=max(.02,math.ceil(mx*2)/2)
 if mx<.02:hi=.02
 plot(x,435,245,106,f,hi,[0,hi/2,hi],caption=False)
 if j==0:txt(x+122,478,'本地最高 %.4f%%'%mx,11,muted,False,'c')
for j,m in enumerate([C,G]):
 note(592+j*34,m+'，K = 16','论文两项约 %.3f%%、%.3f%%，本地 %.3f%%、%.3f%%。'%tuple(val(m,16,f,v) for v in ['paper','new'] for f in ['ber2Pct','ber3Pct']))
page('FIG. 8   /   ABLATION','分开计算物理模型和统计口径的影响','各项均为相对原图的平均绝对误差，单位为百分点。每个面板含 4 种方法 × 6 档 K，双阈值合并 48 点，三项合并 72 点。')
body=[['链路版本','统计口径','无直射','BER > 0.01','BER > 0.001','双阈值','三项合并']]
for a,b in [(0,0),(0,1),(1,0),(1,1)]:
 body.append([['旧版','修订版'][a],['连接时间与旧表','载荷比特与分表'][b],*['%.4f'%F[a,b,f] for f in ['LoS','BER2','BER3','BER_both','all']]])
table(44,151,[111,193,103,130,135,120,120],body,33,13,(4,))
note(352,'同口径比较','固定旧表和连接时间，双阈值误差变化 %+.4f。再换到分资源查表和比特加权，额外变化 %+.4f。'%(F[1,0,'BER_both']-F[0,0,'BER_both'],F[1,1,'BER_both']-F[1,0,'BER_both']))
body=[['方案','双阈值旧版','双阈值修订版','误差变化','吞吐旧版 MAE','吞吐修订版 MAE']]
for m,lab in zip(arms,names):
 x,y=[np.mean([float(E[m,f][v]) for f in ['ber2Pct','ber3Pct']]) for v in ['legacy','new']]
 body.append([lab,'%.4f'%x,'%.4f'%y,'%+.4f'%(y-x),*['%.4f'%float(E[m,'Mbps'][v]) for v in ['legacy','new']]])
table(44,380,[128,143,153,138,165,185],body,33,13,(3,4))
note(580,'单项核查','下表右两列的单位为 Mbps。吞吐计算始终使用相同的分资源查表，单换图 8 的统计口径不会改变吞吐。')
note(621,'结论边界','合并误差下降并不意味着每种算法都接近论文。特别要核对 DIST 和 PROB 的绝对值，并同时比较两者之差。')
page('TABLE III','论文与独立样本的平均 BER 对照','数值统一按科学计数法展示。下表为每次行程内按发送比特计算的平均译码后 BER，再按场景等权平均。')
for j,v in enumerate(['paper','new']):
 y=162+j*205;txt(44,y,['论文表 III   /   作者 TeX 原值','本地复跑   /   修订版'][j],14,teal)
 body=[['方法  /  K',*ks]]
 for m,lab in zip(arms,names):body.append([lab,*['%.2e'%val(m,k,'BER',v) for k in ks]])
 table(44,y+14,[132]+[130]*6,body,31,13,(4,))
note(580,'排序','论文 K = 16 时 PROB 的 BER 低于 DIST，K = 32 时却高于 DIST。不能预设每一档 BER 都是 PROB 更低。')
note(619,'分母','中断期间没有发送的比特只进入中断损失。译码失败造成的吞吐损失按 BLER 计算，与平均 BER 分开报告。')
compare(9,'两种感知方案的吞吐都偏高，DIST 偏差更大','Throughput','Mbps','有效吞吐（Mbps）',256,[240,244,248,252,256],240,True)
note(600,'纵轴与单位','右图采用 240 至 256 Mbps 的局部纵轴。吞吐定义为通过 CRC 的期望载荷比特除以行程总时长。')
S=idx('partition',['K','route'])
def q(k,key,r=0):return float(S[k,r][key])
page('REPLAY','吞吐差距主要出现在两种方案连接不同基站的时段','逐场景合并两条切换时间线，保留原始资源与传输块。所有损失均折算为全程 Mbps，正值表示 PROB 节省损失。')
txt(44,162,'分解一    /    中断节省与解码节省相加得到净吞吐差',15,teal)
body=[['K','中断节省','解码节省','净吞吐差','同站解码','异站解码','单侧中断时解码']]
for k in [16,32]:
 body.append([k,*['%+.4f'%z(k,f) for f in ['gapSaving','crcSaving','new']],*['%+.4f'%q(k,f) for f in ['same','different','otherGap']]])
table(44,181,[72,126,126,126,126,126,210],body,35,14,(2,))
note(321,'分解口径','后三列合计为解码节省。异站时长按两边都连接且基站不同统计，K = 16、32 分别为 %.3f、%.3f 秒/行程。'%tuple(q(k,'differentSeconds') for k in [16,32]))
txt(44,368,'分解二    /    固定站序和切换时刻，只改变波束方向，比较 PROB 减 DIST',15,teal)
body=[['K','修订发射与旧接收','修订收发方向','真实几何方向回放','几何回放减修订版']]
for k in [16,32]:body.append([k,*['%+.5f'%v for v in [z(k,'prior'),z(k,'new'),q(k,'geometric'),q(k,'geoChange')]]])
table(44,385,[72,210,180,225,225],body,34,14,(2,))
note(534,'诊断边界','真实几何方向只在离线回放中使用。它能消除几何角度估计误差，但没有优化多径合并，不能当作最优波束。')
note(577,'读数解释','两种方案在同站时的解码损失差很小。提前或延后进入某个站，会改变经历弱信号区的时间。')
note(619,'核对方法','回放前先检查每条吞吐记录与正式结果相同，再核查三个时间区间的解码损失之和。容差为 0.000001 Mbps。')
page('ROUTES','按路线区分提前换站和跳过中间站','下表按路线给出 PROB 减 DIST 的有效吞吐差，单位 Mbps。站序为 K = 16 各自出现次数最多的一条，完整频数见 station_paths.csv。')
st=read(base/'station_paths.csv')
def mode(r,m):
 return max([a for a in st if a['method']==m and int(a['route'])==r and int(a['K'])==16 and a['bundle']=='1'],key=lambda a:int(a['count']))['path']
body=[['路线','PROB 站序','DIST 站序','K16 旧版','K16 修订','K32 旧版','K32 修订']]
for r in range(1,7):body.append(['R%d'%r,mode(r,G),mode(r,C),*['%+.3f'%float(R[k,r][v]) for k in [16,32] for v in ['legacy','new']]])
table(44,155,[68,165,167,128,128,128,128],body,33,14,(1,5,6))
txt(44,426,'R1 单例    /    983101，K = 16，两种方法都从 1 号切至 2 号',15,teal)
for j,(lab,a,b) in enumerate([('PROB',6.865,6.882782878),('DIST',8.2875,8.305282878)]):
 yy=450+38*j
 txt(48,yy+17,lab,13,ink,True)
 def tr(v):return 140+(v-6.5)*344
 rect(140,yy,tr(a)-140,24,colors[0]);rect(tr(b),yy,tr(8.85)-tr(b),24,colors[3])
 txt(151,yy+17,'1 号站',12,'#FFFFFF');txt(tr(b)+10,yy+17,'2 号站',12,'#FFFFFF')
for t in [6.5,6.865,7.5,8.2875,8.85]:
 txt(tr(t),529,'%g s'%t,11,muted,False,'c')
note(571,'异站窗口','6.883 至 8.288 秒，PROB 已接入 2 号站，DIST 仍在 1 号站。这段时间 PROB 多损失了折合全程 0.242 Mbps。')
note(614,'下一项核查','R1 先对齐同一目标的切换时机，R5、R6 先核对 7 号站沿路覆盖。仅凭站序无法确定哪次换站更优。')
pos=read(base/'position_audit.csv')
a=sum(int(i['links']) for i in pos);b=sum(int(i['cacheOnly'])+int(i['positionOnly']) for i in pos)
page('GEOMETRY','地图采样误差与高信噪比需要分开处理','缓存约每 3 m 一个采样点。对每条路线每个 20 ms 块的起点重算 9 站直射可见性，检查最近采样点带来的偏差。')
body=[['路线','站与时刻组合','仅缓存可见','仅当前位置可见','最大位置偏差','有差异的时刻数']]
for v in pos:body.append(['R'+v['route'],v['links'],v['cacheOnly'],v['positionOnly'],'%.3f m'%float(v['maxDisplacement']),v['blocksWithError']])
table(44,152,[82,160,144,180,157,189],body,31,13)
note(405,'位置复核','共 %d 对，%d 对不一致，占 %.3f%%。这是全站几何检查，不能直接作为实际服务站的失效概率。'%(a,b,b/a*100))
note(443,'接收信噪比','K = 16 时，DIST 和 PROB 各有 %.2f%% 和 %.2f%% 的连接时间超过 16 dB，均落在解码查表的高端。'%(met(C,16,'gt16'),met(G,16,'gt16')))
note(481,'低信噪区','K = 16 时，低于 10 dB 的时间占比为 DIST %.3f%%、PROB %.3f%%。本地样本进入高误码区的时间很少。'%(met(C,16,'lt10'),met(G,16,'lt10')))
note(519,'保留偏差','A3 1 dB 的切换率和中断比例误差都扩大。需要独立核对码本方向、测量采样和接收参考，保留旧版便于对照。')
note(557,'后续验证','优先加密异站窗口内的射线路径，复算方向、路径损耗和遮挡，单独检查链路预算。计数和验收指标保持冻结。')
note(595,'适用范围','使用重建路网和本地仿真参数。缺少作者的逐点射线、接收功率与统计脚本，无法判断哪种权重完全对应原图。')
can.save()
reader=PdfReader(temp/'layout.pdf');writer=PdfWriter()
for j,p in enumerate(reader.pages):
    if j in refs:
        name,x,y,w,h=refs[j]
        panelpage=PdfReader(Path(os.environ['LBS_PAPER_DIR'])/(name+'.pdf')).pages[0]
        bb=panelpage.cropbox;ow,oh=float(bb.width),float(bb.height)
        scale=min(w/ow,h/oh)
        tr=Transformation().translate(-float(bb.left),-float(bb.bottom)).scale(scale).translate(x+(w-ow*scale)/2,H-y-h+(h-oh*scale)/2)
        p.merge_transformed_page(panelpage,tr)
    writer.add_page(p)
writer.add_metadata({'/Title':'LBS 失效概率与吞吐排序核查','/Subject':'35 GHz · Fig. 5–9 · Table III'})
writer.write(dest/'LBS_link.pdf')
print(dest/'LBS_link.pdf')

"""Typeset a compact vector report with the five original paper panels from the local TeX archive."""
from gate import D,read
from analyze import arms,ks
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
M=idx('summary',['method','K'])
R=idx('routes',['method','K','route'])
E=idx('mae',['method','metric'])
Z=idx('contrasts',['method','baseline','K','metric'])
A,B,C,T,G,V=arms
n=int(M[G,16]['n'])
names=['A3 1 dB','A3 3 dB','DIST','连续','分模型累计','有效累计']
colors=['#2566A5','#C68621','#55657D','#C44338','#007A6A','#724597']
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
def val(a,k,f,w='local'):return float(P[a,k,f][w])
def pap(k,f):return val(G,k,f,'paper')
def num(a,k,f):return int(M[a,k][f])
def legend(x,y,ids=(0,1,2,3,4),step=85):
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

def plot(x,y,w,h,f,hi,ticks,low=0,ids=range(5),curve=False,caption=True):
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
    if caption:txt(x+w/2,y+h+37,'K    /    A3 等待 K × 20 ms，感知方案确认 K 次',11,muted,False,'c')
def compare(no,title,source,f,unit,hi,ticks,low=0,curve=False):
    page('FIG. '+str(no),title,'左侧为论文原图，右侧为相同场景下的复跑均值。连续和分模型累计均采用相同的 PROB 目标映射。有效累计组详见逐点数据。')
    txt(44,163,'作者原图',14,teal);txt(507,163,'六路线复跑   /   '+unit,14,teal)
    panel(source,45,175,421,306)
    line(483,154,483,480)
    legend(505,193,step=86)
    plot(544,211,396,215,f,hi,ticks,low,curve=curve)
    note(520,'K = 32','论文 PROB 约 %.5g，连续 %.5g，分模型累计 %.5g，有效累计 %.5g。'%(pap(32,f),*[val(a,32,f) for a in [T,G,V]]))
    note(559,'六点平均绝对误差','连续 %.5g，分模型累计 %.5g，有效累计 %.5g。'%(tuple(float(E[a,f]['allK']) for a in [T,G,V])))
def delta(k,m=G,b=T,f='Mbps'):
    z=Z[m,b,k,f]
    return '%+.3f  [%+.3f, %+.3f]'%tuple(float(z[w]) for w in ['pairedDelta','low','high'])
page('OVERVIEW','分模型累计缓解了高阈值下的漏切','35 GHz  |  深圳宝安 OSM 重建  |  六条路线，每路 %d 个独立种子  |  同一场景内配对  |  表中为全部 %d 组均值或次数'%(n//6,n))
body=[['PROB 指标','K','论文','连续计数','分模型累计','只累计有效目标']]
for k in [16,32]:
    for f,label,fmt in [('missing','切换次数不足的行程',''),('match','符合参考站序的行程',''),('BER','平均 BER','.3g'),('Mbps','有效吞吐（Mbps）','.3f')]:
        u=[format(val(a,k,f),fmt) if fmt else str(num(a,k,f))+'/'+str(n) for a in [T,G,V]]
        body.append([label,k,format(pap(k,f),fmt) if fmt else '未报告',*u])
table(44,154,[226,56,148,150,150,182],body,33,13,(4,5,8))
note(488,'计数收益','K = 16 和 32 时，分模型累计相对连续计数的吞吐增量分别为 %+.3f、%+.3f Mbps。'%tuple(val(G,k,'Mbps')-val(T,k,'Mbps') for k in [16,32]))
note(530,'相对 DIST','K = 16 时，本地分模型累计减 DIST 为 %+.3f Mbps。论文图 9 中 PROB 减 DIST 约为 %+.3f Mbps。'%(val(G,16,'Mbps')-val(C,16,'Mbps'),pap(16,'Mbps')-val(C,16,'Mbps','paper')))
note(572,'解释范围','参考站序来自上轮 K = 8 的本地观测，仅用于离线诊断。切换少于参考次数、次数相同但站序不同分开统计。')
note(614,'论文依据','表 III 为 TeX 原表值，图 6 至图 9 为矢量图近似读数。论文没有发布每个种子的站序，累计规则是对伪代码的一种解释。')
page('DESIGN','只改计数规则，保持选站和物理层一致','每 20 ms 处理四次观测。六维 IMM-EKF、观测噪声、航向估计、目标站映射、A3 滤波、逐事件中断时长及吞吐资源账本保持一致。')
body=[['规则','主导模型改变','暂无有效目标','同模型更换候选站','触发条件'],
      ['正文连续','清零后重计','清零','该模型重计','连续 K 次有效'],
      ['算法 2 分模型累计','各自保留','转向加一，直行暂停','该模型继续累计','当前有效且计数达标'],
      ['有效累计对照','各自保留','暂停','该模型重计','当前有效且计数达标']]
table(44,154,[180,138,207,182,205],body,37,13,(2,))
note(337,'统一约定','只在允许更新时计数，暂停更新时连续组清零，累计组保留。触发要有可执行的目标，完成换站后重新开始。')
note(372,'未公开细节','正文强调连续性，算法 2 没列明中途清零规则。两组均采用达到 K 即触发，K = 0 也必须有合格观测。')
line(44,398,956,398)
txt(44,430,'小规模验证   /   R2、R5、R6 各 5 个旧种子，独立于正式实验',16,teal)
note(465,'K = 16','匹配参考站序从 9/15 提升到 15/15。连续组有 3 例次数不足、3 例次数相同但站序不同。')
note(501,'K = 32','连续组在 R2、R5、R6 分别有 5、5、4 例次数不足。分模型累计全部恢复参考站序，未增加多切或乒乓。')
note(537,'检查顺序','先对照旧版连续组 30 条记录，核验指定的 4 个问题案例和分路线结果。17 项准入通过后锁定代码，再换用新种子。')
note(573,'独立复核','用 Python 重算开发集 90 条计数轨迹，共 670,320 次采样和 220 次切换触发，逐时刻与 MATLAB 输出一致。')
note(609,'正式种子','972000 + 100 × 路线编号 + j，j 从 1 到 20。每个场景 6 种方法、6 档 K。路线和建筑相同，随机噪声及反射相位重新生成。')
page('TRACE','R6 首次切换为何会错过 3 号站？','正式样本 972601，K = 32。左右对照使用同一组观测，只画到累计组首次触发。计数为各自直行模型保留的确认次数。')
s=972601
for j,a in enumerate([T,G]):
    x=81+459*j; y=208;h=196;w=389
    txt(x-34,165,['连续计数    /    首次换站前反复归零','分模型累计    /    保留直行观测'][j],15,colors[3+j])
    data=np.loadtxt(D/f'final/p_{s}_32_{a}.csv',delimiter=',')
    yy=axes(x,y,w,h,0,36,[0,8,16,24,32])
    can.setDash(4,3);line(x,yy(32),x+w,yy(32),teal,1);can.setDash()
    for t in [7.10,7.14,7.18,7.22,7.26,7.30]:
        txt(x+w*(t-7.10)/.20,y+h+17,'%.2f'%t,10,muted,False,'c')
    z=data[(data[:,0]>=7.1)&(data[:,0]<=7.30001)]
    for l,r in zip(z,z[1:]):
        a1=x+w*(l[0]-7.1)/.20;a2=x+w*(r[0]-7.1)/.20
        line(a1,yy(l[9]),a2,yy(l[9]),colors[3+j],1.8)
        line(a2,yy(l[9]),a2,yy(r[9]),colors[3+j],1.8)
    txt(x+w*.5,445,'时间（秒）',11,muted,False,'c')
note(487,'首次触发','累计组在 7.3000 秒达到 32 次，切至 3 号站。连续组前 11 秒最多连续 20 次，直到 18.9013 秒才触发，直接切至 6 号站。')
note(527,'最终站序','连续组 1-6-9，累计组和有效累计组均为 1-3-6-9。该案例第一次触发只用有效直行观测，保留历史已有收益。')
note(567,'隐藏的差异','累计组第二次触发时右转计数为 126，其中 125 次当时没有合格目标。只累计有效目标时，第二次触发晚约 159 ms。')
note(607,'如何理解','K 表示运动模型的证据次数。采用算法 2 的解读时，达到 K 并不保证当前目标站已被连续确认 K 次。')
page('FIG. 5','R6 同样完成三次切换，时刻和模型概率仍有差异','作者原图与本轮固定样本 972601，K = 16。两幅本地曲线均显示原始概率，虚线表示暂停更新，切换中断时不连线。')
panel('IMM_probability',43,197,422,319);txt(44,166,'作者原图   /   R6',14,teal)
for j,(a,lab) in enumerate([(T,'连续计数'),(G,'分模型累计')]):
    xx=527;yy0=182+j*202;w=416;h=132
    txt(502,yy0-20,lab,14,teal)
    y=axes(xx,yy0,w,h,0,1,[0,.5,1])
    for tick in range(0,41,5):
        txt(xx+w*tick/40,yy0+h+15,str(tick),10,muted,False,'c')
    data=np.loadtxt(D/f'final/p_972601_16_{a}.csv',delimiter=',')
    for i,c in enumerate(['#884299','#DC6723','#007C80']):
        rect(705+75*i,yy0-30,10,9,c);txt(721+75*i,yy0-20,['直行','左转','右转'][i],11)
        for go in [False,True]:
            path=can.beginPath();pen=False
            for t,v,upd in data[:,[0,i+1,4]]:
                if not np.isfinite(v) or bool(upd)!=go:pen=False;continue
                u=xx+w*t/40
                if pen:path.lineTo(u,H-y(v))
                else:path.moveTo(u,H-y(v))
                pen=True
            can.setLineWidth(.42 if go else 1.2);can.setStrokeColor(HexColor(c))
            if not go:can.setDash(4,3)
            can.drawPath(path);can.setDash()
    txt(938,yy0+h+31,'时间（秒）',10,muted,False,'r')
note(581,'完成时刻','连续组为 7.844、18.846、31.966 秒，累计组为 7.203、18.767、31.903 秒。原图约为 4、19、35 秒。')
note(616,'解释范围','两组均为 1-3-6-9。计数修正能改变换站时刻，不能消除重建轨迹和概率曲线本身的差异。')
compare(6,'切换率在高阈值下是否保持稳定？','HO_rate1','rate','切换率（次/s）',.55,[0,.1,.2,.3,.4,.5])
note(601,'对照解释','结合第 10 页站序统计检查是否漏切。未完成的切换不计入每秒切换次数。')
compare(7,'恢复切换后，中断时间增加了多少？','Interruption_percentage_cropped','intPct','行程中断占比（%）',2.25,[0,.5,1,1.5,2])
note(601,'时长口径','K = 32 累计组每次完成切换的平均中断为 %.2f ms。中断占比按行程内实际中断时长除以行程总时长，误差单位为百分点。'%float(M[G,32]['eventWeightedMs']))
page('FIG. 8','高误码时间与无视距时间分开看','上排为论文原图，下排为同一组本地试验。指标可以重叠。横轴为 K，纵轴均为时间百分比。')
panel('Outage_probability1_cropped',226,135,548,241)
legend(265,397,step=98)
for j,(f,label) in enumerate([('losPct','无直射路径'),('ber2Pct','BER > 0.01'),('ber3Pct','BER > 0.001')]):
    x=74+304*j
    txt(x+120,425,label,12,teal,True,'c')
    plot(x,439,245,106,f,15,[0,5,10,15],caption=False)
    if j==0:txt(x+122,486,'本地最高 %.4f%%'%max(val(a,k,f) for a in arms[:5] for k in ks),11,muted,False,'c')
note(593,'K = 32','BER > 0.01 的占比在连续组为 %.3f%%，累计组为 %.3f%%，原文 PROB 约为 %.3f%%。'%(val(T,32,'ber2Pct'),val(G,32,'ber2Pct'),pap(32,'ber2Pct')))
note(625,'剩余偏差','图 8 沿用分段链路查表并按连接时间加权，表 III 按发送载荷比特加权。较低的本地失效比例不能证明模型更准确。')
page('TABLE III','平均 BER 对照','上表来自论文 TeX，下表为相同场景的独立复跑。前三行作为公共对照，后三行仅改变 PROB 计数规则。')
for j,ids in enumerate([[0,1,2,4],range(6)]):
    y=163+j*206;txt(44,y,['论文表 III    /    平均 BER','本地六路线复跑    /    平均 BER'][j],14,teal)
    body=[['方法  /  K',*ks]]
    for i in ids:
        name='PROB' if j==0 and i==4 else ('PROB '+names[i] if i>=3 else names[i])
        body.append([name,*['%.2e'%val(arms[i],k,'BER','paper' if j==0 else 'local') for k in ks]])
    table(44,y+14,[174]+[123]*6,body,29,13,((4,) if j==0 else (5,)))
note(622,'读数提示','K = 32 累计组 BER 为论文值的 %.2f 倍。比较复现误差时，无论偏高或偏低，都用绝对差统计。'%(val(G,32,'BER')/pap(32,'BER')))
compare(9,'高阈值下的吞吐损失能否恢复？','Throughput','Mbps','有效吞吐（Mbps）',256,[230,235,240,245,250,255],230,True)
note(601,'比较范围','左右纵轴不同。以整块 CRC 成功的期望有效载荷除以行程时长，资源上限 255.2544 Mbps。两组均计入切换中断。')
page('ROUTES','六条路线的站序与吞吐变化','每条路线各 %d 组。匹配列表示与该路线参考站序完全一致的行程数，吞吐差为分模型累计减连续计数。'%(n//6))
body=[['路线','K=16 连续','K=16 累计','差值 Mbps','K=32 连续','K=32 累计','差值 Mbps']]
for r in range(1,7):
    row=['R'+str(r)]
    for k in [16,32]:
        a,b=[R[m,k,r] for m in [T,G]]
        row.extend([a['match'],b['match'],'%+.3f'%(float(b['Mbps'])-float(a['Mbps']))])
    body.append(row)
table(44,155,[90]+[137]*6,body,37,14,(2,5,6))
txt(44,457,'分模型累计相对各对照的吞吐差   /   Mbps，方括号为 95% 配对自助区间',15,teal)
body=[['K','减连续计数','减有效累计','减 DIST']]+[[k,*[delta(k,b=b) for b in [T,V,C]]] for k in [16,32]]
table(44,476,[87]+[275]*3,body,33,13,(2,))
note(615,'统计边界','各路线内按种子配对重采样 5,000 次，六路线等权。区间只反映本地图中的随机性，未涵盖地图和物理层标定误差。')
page('INTERPRETATION','分模型累计与有效累计各说明了什么？','有效累计组保留各模型的历史次数，但遇到不同候选站会重新确认。两种累计组的差别包含这两项处理。')
body=[['K','论文 PROB','连续计数','分模型累计','有效累计','DIST']]
for k in ks:body.append([k,'%.3f'%pap(k,'Mbps'),*['%.3f'%val(a,k,'Mbps') for a in [T,G,V,C]]])
txt(44,163,'有效吞吐（Mbps）',14,teal)
table(44,178,[87]+[165]*5,body,32,13,(5,6))
note(448,'有效累计','K = 32 有效累计匹配 %d/%d 组，分模型累计匹配 %d/%d 组。两者均保留模型历史，目标有效性要求不同。'%(num(V,32,'match'),n,num(G,32,'match'),n))
note(490,'开发回放','K = 32 时，累计组 40 次触发中有 31 次使用了当时没有合格目标的历史计数。不能把模型累计次数当作目标站确认次数。')
note(532,'对照论文','K = 32 分模型累计比论文高 %+.3f Mbps，DIST 比论文高 %+.3f Mbps。仍应单独核查链路与有效时隙口径。'%(val(G,32,'Mbps')-pap(32,'Mbps'),val(C,32,'Mbps')-val(C,32,'Mbps','paper')))
note(574,'结论边界','这次试验能检验计数规则在本地平台的影响。论文未提供逐观测计数和候选站日志，不能由均值接近确定作者的实现。')
note(616,'数据说明','逐点对照见 comparison.csv，配对差见 contrasts.csv，站序分布见 paths.csv。K = 0 已核验三组 PROB 结果一致。')
page('LOSS ACCOUNTING','恢复切换后，吞吐增量来自哪里？','同一条路线、同一个随机种子和相同的计划载荷。先将各项损失除以行程时长，再计算分模型累计相对对照的均值差。')
L=idx('losses',['K','baseline','group'])
def loss(k,b,f,g='all'):return float(L[k,b,g][f])
body=[['K','对照方法','解码损失节省','中断损失节省','吞吐净增量']]
for k in [16,32]:
    for b in [T,V,C]:
        body.append([k,names[arms.index(b)],*['%+.4f'%loss(k,b,f) for f in ['crcSavingMbps','interruptionSavingMbps','netMbps']]])
table(44,156,[75,195,220,222,200],body,34,14,(1,4))
txt(46,419,'单位为 Mbps。正值表示分模型累计减少了损失，负值表示损失增加。两项相加即吞吐净增量，四舍五入可能导致尾数不同。',11,muted)
note(458,'与连续组比较','K = 32 解码损失节省 %.3f Mbps，因切换中断多损失 %.3f Mbps，净增 %.3f Mbps。'%(loss(32,T,'crcSavingMbps'),-loss(32,T,'interruptionSavingMbps'),loss(32,T,'netMbps')))
note(500,'按原始站序分组','连续组 K = 32 时，有 %d 组切换次数不足，贡献了总体均值变化中的 %+.3f Mbps。这是事后分组的描述性统计。'%(int(loss(32,T,'n','missing')),loss(32,T,'contributionMbps','missing')))
note(542,'与 DIST 比较','K = 16 累计组比 DIST 中断损失节省 %.3f Mbps，解码损失增加 %.3f Mbps。中断节省不足以弥补该差距。'%(loss(16,C,'interruptionSavingMbps'),-loss(16,C,'crcSavingMbps')))
note(584,'复现偏差','图 8 中 BER > 0.01 的六点平均绝对误差由 %.3f 变为 %.3f 个百分点。吞吐接近原图不代表失效概率也更接近。'%(float(E[T,'ber2Pct']['allK']),float(E[G,'ber2Pct']['allK'])))
note(620,'下一项核查','固定本轮计数，把 DIST 与 PROB 的分段误码查表、传输块误码查表和视距标记放到同一条时间线上核对。')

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
writer.add_metadata({'/Title':'LBS 连续计数与分模型累计计数对照','/Subject':'35 GHz · Fig. 5–9 · Table III'})
writer.write(dest/'LBS_PTC.pdf')
print(dest/'LBS_PTC.pdf')

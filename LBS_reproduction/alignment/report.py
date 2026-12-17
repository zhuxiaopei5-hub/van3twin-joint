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
P={(x['method'],int(x['K']),x['metric']):x for x in read(base/'comparison.csv')}
M={(x['method'],int(x['K'])):x for x in read(base/'means.csv')}
R={(x['method'],int(x['route'])):x for x in read(base/'route16.csv')}
E={(x['method'],x['metric']):x for x in read(base/'mae.csv')}
n=int(M['mapped',16]['n'])
A,B,C,T=list(arms)
names=['A3  1 dB','A3  3 dB','DIST','PROB']
colors=['#0A6898','#BF501B','#9A7200','#764292']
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
def value(a,k,f,which='new'):return float(P[a,k,f][which])
def pair(a,k,f):return [value(a,k,f,q) for q in ['paper','old','new']]
def legend(y,x=530):
    for j,(name,col) in enumerate(zip(names,colors)):
        xx=x+112*j;rect(xx,y-9,12,9,col);txt(xx+17,y,name,11,ink)
def panel(name,x,y,w,h):
    refs[pg-1]=(name,x,y,w,h)
def axes(x,y,w,h,low,high,ticks):
    def yy(v):return y+h-(v-low)*h/(high-low)
    for v in ticks:
        line(x,yy(v),x+w,yy(v));txt(x-7,yy(v)+3,f'{v:g}',10,muted,False,'r')
    line(x,y+h,x+w,y+h,muted)
    return yy
def compare_plot(x,y,w,h,f,limit,ticks,curve=False):
    low=limit[0];hi=limit[1];yy=axes(x,y,w,h,low,hi,ticks);step=w/6
    for j,k in enumerate(ks):
        xx=x+(j+.5)*step;txt(xx,y+h+17,str(k),11,muted,False,'c')
        for a,m in enumerate(arms):
            v=value(m,k,f);assert low<=v<=hi,(v,f)
            if curve:
                if j:line(xx-step,yy(value(m,ks[j-1],f)),xx,yy(v),colors[a],1.9)
                can.setFillColor(HexColor(colors[a]));can.circle(xx,H-yy(v),3,stroke=0,fill=1)
            else:
                bw=step*.112;rect(xx+(a-1.5)*1.32*bw-bw/2,yy(v),bw,y+h-yy(v),colors[a])
    txt(x+w/2,y+h+37,'K    /    A3 等待 K × 20 ms，感知方案确认 K 次',10,muted,False,'c',w+20)
def comp_fig(no,title,f,file,axis,limit,ticks,tip,detail,curve=False):
    page('FIG. '+no,title,'左侧为作者原图，右侧为修正后结果。各方法对相同的 %d 个路线与种子组合等权平均。MAE 为六个 K 的平均绝对误差。'%n)
    txt(45,157,'作者原图',14,teal);txt(511,157,'独立种子复跑   /   '+axis,14,teal)
    panel(file,46,170,415,310)
    legend(189,510)
    compare_plot(548,208,395,230,f,limit,ticks,curve)
    line(483,155,483,487)
    note(525,'关键读数',tip);note(562,'差异来源',detail)
    errors='      '.join(name+'   %.4g / %.4g'%(float(E[a,f]['maeOld']),float(E[a,f]['maeNew'])) for name,a in zip(names,arms))
    note(601,'六点 MAE（前/后）',errors)
page('OVERVIEW','A3 频繁切换减少，PROB 在高阈值下仍会漏切','原论文复现专用实验    /    深圳宝安 OSM、9 个基站、六条路线、每路 %d 个新种子。未使用 VaN3Twin 的 Wi-Fi 结果。'%(n//6))
rows=[['比较项','K','论文','修正前','修正后','修正后减论文']]
for a,k,f,desc,fmt in [(A,0,'rate','A3  1 dB   切换率（次/s）',4),(A,0,'intPct','A3  1 dB   中断占比（%）',3),(B,0,'intPct','A3  3 dB   中断占比（%）',3),(T,16,'BER','PROB   平均 BER',7),(C,16,'BER','DIST   平均 BER',7),(T,16,'Mbps','PROB   有效吞吐（Mbps）',3),(C,16,'Mbps','DIST   有效吞吐（Mbps）',3)]:
    p,o,v=pair(a,k,f);rows.append([desc,k,*[f'{x:.{fmt}f}' for x in [p,o,v]],f'{v-p:+.{fmt}f}'])
table(44,153,[258,60,139,146,146,163],rows,37,14,(2,4,6))
note(493,'对照设计','修正前后使用相同的路线和随机种子。DIST 共用一组对照。图中论文数值为矢量读图近似值，表 III 为原表数值。')
note(536,'相对排序','K = 16 时，论文 PROB 的吞吐比 DIST 高约 0.67 Mbps。本地修正后的差值为 %+.3f Mbps。'%(value(T,16,'Mbps')-value(C,16,'Mbps')))
note(579,'误差含义','单看吞吐量接近可能掩盖选站错误。应同时看 BER、每秒切换次数、切换中断占比和各条路线的差异。')
note(620,'取样范围','更换了信道和观测的随机种子，道路与建筑仍为同一组重建场景。结果不代表新城区或实车道路测试。')
page('METHOD','三项修正和小样本准入标准','保留原式六维 IMM-EKF、四次观测共同先验、20 ms 块时钟、连续 PTC 计数、3 m 距离偏置及既有资源账本。')
for i,(name,desc1,desc2) in enumerate([
 ('A3 测量','只处理完整、可用的 SS 窗口。首次取当前功率，之后每站在 dBm 域按旧值 7/8、新值 1/8 平滑。','切换条件仍须连续满足 K × 20 ms。权重是本地假设，未发现作者给出相同参数。'),
 ('中断时长','保留前 64 个共同样本，后续以独立随机流继续生成。按触发序号索引，越界直接报错。','A3 和感知方案分别取样，协议组件和 PRACH 周期假设保持原样，未用论文平均时长反推。'),
 ('PROB 目标站','按照观测位置估计近期行驶方向。转向标签与观测变化一致才外推转向分支，沿原方向需满足距离条件。','在前方一个街区内筛选相符站点，取三维距离最近者。保留原始模型概率，不增加独立距离恢复。')]):
    y=167+89*i;note(y,name,desc1);txt(177,y+26,desc2,12,muted,maxw=770)
line(44,403,956,403);txt(44,433,'开发集检查    /    与正式种子分开',16,teal)
note(468,'常规样本','R1、R2、R5、R6 各 2 次。两档 A3 的零等待切换率与中断占比误差至少减半，K = 0、16 的平均误差下降。')
note(504,'概率方案','K = 16 的 BER 由 0.002437 降至 0.000697，吞吐从 251.08 升至 253.20 Mbps。两次 R6 各完成 3 次切换。')
note(540,'故障回放','另外 3 个已知失败样本分别验证，未计入常规均值。前三版未通过，第四版通过全部 15 项后固定源码与配置。')
note(576,'正式复跑','运行号 961000 + 100 × 路线编号 + j，j 为 1 至 20。每组含 7 个版本、6 个 K。正式样本不参与调参。')
note(612,'物理层','单层 16QAM，208 RB，120 kHz。重建配置采用 SSB 按 PRB 复用、CDM1、特殊时隙 6 个下行符号。')
page('FIG. 5','R6 的切换次数和时刻要分开看','固定展示第一个新种子 961601，CTT = 16。实线为允许更新的观测，虚线为暂停更新，切换中断不连线。')
txt(45,163,'作者原图    /    R6',14,teal);panel('IMM_probability',43,187,433,313)
txt(509,163,'本地复跑    /    R6',14,teal)
series=np.genfromtxt(D/'final/prob_961601_mapped.csv',delimiter=',')
events=np.atleast_2d(np.loadtxt(D/'final/ho_961601_mapped.csv',delimiter=','))
assert series.shape==(8000,5)
assert np.nanmax(abs(series[:,1:4].sum(axis=1)-1))<1e-8
xx=536;yy=221;w=411;h=239
y=axes(xx,yy,w,h,0,1,[0,.2,.4,.6,.8,1])
for j in range(0,41,5):
    x=xx+w*j/40;txt(x,yy+h+17,str(j),10,muted,False,'c');line(x,yy,x,yy+h,rule,.5)
for j in range(3):
    c=['#884299','#DC6723','#007C80'][j];rect(541+j*81,187,11,9,c);txt(557+j*81,196,['直行','左转','右转'][j],11)
    for go in [False,True]:
        path=can.beginPath();pen=False
        for t,v,upd in series[:,[0,j+1,-1]]:
            if not np.isfinite(v) or bool(upd)!=go:
                pen=False;continue
            u=xx+w*t/40
            if pen:path.lineTo(u,H-y(v))
            else:path.moveTo(u,H-y(v))
            pen=True
        can.setLineWidth(.55 if go else 1.45);can.setStrokeColor(HexColor(c))
        if not go:can.setDash(4,3)
        can.drawPath(path);can.setDash()
txt(741,497,'仿真时间（秒）',11,muted,False,'c')
note(539,'切换完成','本地连接序列 1-3-6-9，完成时间为 '+ '、'.join(f'{v:.3f}' for v in events[:,2])+' 秒。论文图中约为 4、19 和 35 秒。')
note(574,'跨种子检查','R6 的 %d 次独立复跑中，%s 次完成三次切换。虚线包含接近服务站以及初始化等未更新时段。'%(n//6,R['mapped',6]['threeHO']))
note(608,'解释范围','本地路线按重建坐标行驶。模型分数、首次转向标签和暂停时刻均有差异，不能据单个案例判定整条轨迹一致。')
comp_fig('6','A3 零等待时的切换频率大幅下降','rate','HO_rate1','切换率（次/s）',(0,.55),[0,.1,.2,.3,.4,.5],
    'A3 1 dB 在 K = 0 的论文值约为 %.3f 次/s，复跑由 %.3f 降至 %.3f 次/s。'%tuple(pair(A,0,'rate')),
    '平滑抑制短时功率波动。K = 16 时，本地 A3 1 dB 为 %.3f 次/s，仍低于论文的 %.3f 次/s。'%(value(A,16,'rate'),value(A,16,'rate','paper')))
comp_fig('7','切换中断占比由次数与单次时长共同决定','intPct','Interruption_percentage_cropped','中断时间占比（%）',(0,2.2),[0,.5,1,1.5,2],
    'A3 1 dB 在 K = 0 时，论文约 %.3f%%，复跑由 %.3f%% 降至 %.3f%%。分母为完整行程时长。'%tuple(pair(A,0,'intPct')),
    'K = 16 的 A3 1 dB 与 PROB 单次中断均值为 %.2f、%.2f ms，论文约为 43、20 ms。下列误差单位为百分点。'%(float(M['filtered_1dB',16]['eventWeightedMs']),float(M['mapped',16]['eventWeightedMs'])))
page('FIG. 8','失去视距与高误码时间占比仍有差异','上排为作者原图，下排为本地复跑。三种判据对应的时间可以重叠，不可相加。纵轴为百分比，均从零开始。')
panel('Outage_probability1_cropped',242,137,516,236)
legend(390,292)
for j,(f,label) in enumerate([('losPct','无直射路径'),('ber2Pct','BER > 0.01'),('ber3Pct','BER > 0.001')]):
    x=72+306*j;txt(x+124,417,label,12,teal,True,'c')
    compare_plot(x,430,246,105,f,(0,15),[0,5,10,15])
    if j==0:txt(x+123,476,"最高占比 %.4f%%"%max(value(a,k,f) for a in arms for k in ks),11,muted,False,"c")
note(598,'分母与权重','沿用冻结版图 8 的连接时长口径，使用分段链路查表。表 III 使用实际发送的 PDSCH 载荷比特加权。')
note(625,'读图提示','K = 16 时 DIST 的 BER > 0.01 占比为 %.3f%%，论文约为 %.3f%%。目前无法确认作者两项指标是否采用相同权重。'%(value(C,16,'ber2Pct'),value(C,16,'ber2Pct','paper')))
page('TABLE III','平均误码率的偏差随阈值变化','按论文行列顺序列出四种方案。A3 的 K 表示等待时间除以 20 ms，DIST 与 PROB 的 K 为确认次数。粗体色行标出 PROB。')
for j,(source,label) in enumerate([('paper','论文表 III    /    原表数值'),('new','本地重建    /    修正后')]):
    y=162+j*215;txt(45,y,label,15,teal)
    body=[['方法  /  K',*ks]]
    for a,lbl in zip(arms,names):
        body.append([lbl,*[f'{value(a,k,"BER",source):.2e}' for k in ks]])
    table(44,y+15,[162]+[125]*6,body,32,13,(4,))
note(584,'K = 16','PROB 由 %.3g 降至 %.3g，仍为论文值的 %.2f 倍。同一组样本的 DIST 为 %.3g。'%(value(T,16,'BER','old'),value(T,16,'BER'),value(T,16,'BER')/value(T,16,'BER','paper'),value(C,16,'BER')))
note(620,'K = 32','PROB 平均 BER 为 %.3g。确认次数增加时，模型标签或候选站改变会重置连续计数，部分样本未能及时切换。'%value(T,32,'BER'))
comp_fig('9','较高计数阈值下，PROB 吞吐下降','Mbps','Throughput','有效吞吐（Mbps）',(230,256),[230,235,240,245,250,255],
    'PROB 在 K = 16 的论文值约为 %.2f Mbps；复跑由 %.2f 提升至 %.2f Mbps。左右图纵轴范围不同。'.replace('；','，')%tuple(pair(T,16,'Mbps')),
    'K = 32 时，PROB 吞吐降至 %.2f Mbps。吞吐为整块 CRC 成功的期望载荷比特除以行程时间，资源上限 255.2544 Mbps。'%value(T,32,'Mbps'),True)
page('ROUTES','按路线检查概率方案的收益与代价','CTT = 16，每行取该路线所有新种子的均值。切换次数只计行程结束前完成的事件，失败样本完整保留。')
body=[['路线','原 BER','修正 BER','原 Mbps','修正 Mbps','原切换次数','修正切换次数']]
for i in range(1,7):
    row=['R'+str(i)]
    for f,fmt in [('BER','.3g'),('Mbps','.3f'),('nHO','.2f')]:
        for m in ['original','mapped']:row.append(format(float(R[m,i][f]),fmt))
    body.append(row)
table(44,157,[84,139,139,133,133,142,142],body,36,14,(2,5))
txt(44,456,'配对差异    /    修正后减修正前',16,teal)
for j,(f,lab,fmt) in enumerate([('BER','平均 BER','+.3g'),('Mbps','有效吞吐 Mbps','+.3f')]):
    x=P[T,16,f];v=[format(float(x[k]),fmt) for k in ['pairedDelta','deltaLow','deltaHigh']]
    note(493+j*32,lab,f'{v[0]}，按路线分层的 95% 配对自助区间为 [{v[1]}, {v[2]}]。')
note(569,'统计边界','各路线内按种子配对重采样 2,000 次，六条路线等权。区间不含地图重建、PHY 标定及论文读图误差。')
note(608,'路线差异','R2 的增益最大，但 R3、R4 略有退化。下一页用计数回放分析高阈值下的漏切。')
page('DIAGNOSIS','高门槛下，连续计数在哪一步中断？','下列 5 个窗口用于事后定位。只记录实际用于触发的概率计数器 PTC，回放的切换次数、BER 和吞吐均与正式结果一致。')
rows=[['路线 / 种子','K','观察窗口（秒）','最高计数','计数下降','同时换标签','全程 Mbps']]
for z in read(D/'diagnosis/maxcounts.csv'):
    r=(int(z['seed'])-961000)//100
    rows.append(['R%d / '%r+z['seed'],z['K'],f"{float(z['from_s']):g} - {float(z['to_s']):g}",z['maxCount'],z['nResets'],z['modelChangesAtReset'],f"{float(z['Mbps']):.3f}"])
table(44,151,[161,61,156,126,130,144,134],rows,32,13,(3,4))
txt(45,367,'只统计当前允许更新且前一次计数小于 K 的下降事件。标签变化与计数下降可能同时伴随候选站改变。',11,muted)
note(401,'R6 两次回放','同一种子下，K = 16 在 7.223 秒触发首次切换，路径为 1-3-6-9。K = 32 未在前 11 秒达标，路径缩短为 1-6-9。')
note(437,'R2 与 R5','两个后半程窗口的最高计数分别为 14 和 15，均低于门槛 16。计数下降时，大部分伴随主导模型变化。')
note(473,'六路线范围','K = 16 时 R2 仅 12/20 次走完 1-3-4。K = 32 时 R2 有 5/20 次全程未完成切换，R6 有 13/20 次走 1-6-9。')
line(44,495,956,495)
txt(44,525,'A3 的两处改动分别影响了什么？',16,teal)
note(560,'抽样修正','旧版 1 dB 和 3 dB 各 720 个运行中，分别有 109 个和 100 个用到第 65 次及之后的时长，旧实现会循环取值。')
note(598,'滤波作用','修正后两组最多分别触发 28、12 次。前 64 个时长完全相同，所以本批滤波结果未使用扩展样本。')
note(627,'剩余偏差','3 dB、K = 0 的中断占比低于论文约 0.37 个百分点。应单独检验滤波强度和时延分布，避免两项误差抵消。')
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
writer.add_metadata({'/Title':'深圳宝安 LBS 复现与论文图表对照','/Subject':'35 GHz · Fig. 5–9 · Table III'})
writer.write(dest/'LBS_comparison.pdf')
print(dest/'LBS_comparison.pdf')

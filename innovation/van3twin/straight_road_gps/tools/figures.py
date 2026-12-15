"""Produce the three WiFi comparison panels from the audited trace, without gap filling."""
import csv, sys, json, math, hashlib
from pathlib import Path
from collections import defaultdict
import matplotlib as mpl
mpl.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.font_manager import fontManager, FontProperties
from matplotlib.lines import Line2D
from matplotlib.ticker import FixedLocator
import numpy as np
from fontTools.ttLib import TTFont
root=Path(__file__).resolve().parents[1]
run=root/(sys.argv[1] if len(sys.argv)>1 else 'run1')
out=root/(sys.argv[2] if len(sys.argv)>2 else 'graphics')
out.mkdir(exist_ok=True)
audit=json.loads((run/'validation.json').read_text())
def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()
assert sha(run/'vehicle_rx.csv')==audit['logs']['vehicle_rx.csv']
for w in ['Regular','Bold']:
    dst=root/'src/build'/('SC-'+w+'.otf')
    dst.parent.mkdir(exist_ok=True,parents=True)
    if not dst.exists(): TTFont('/usr/share/fonts/opentype/noto/NotoSansCJK-'+w+'.ttc',fontNumber=2).save(dst)
    fontManager.addfont(str(dst))
face=FontProperties(fname=str(dst)).get_name()
mpl.rcParams.update({'font.family':face,'font.size':13,'svg.fonttype':'path','pdf.fonttype':3,'axes.unicode_minus':True})
ink='#18384E'; text='#4F697B';rule='#D8E2E9'; navy='#214E75'; colors=['#00888F','#DE7016','#396ED1','#A0449F','#469339']
def read(path):
    with path.open() as f:yield from csv.DictReader(f)
def write(path,head,rows):
    with path.open('w') as f:
        w=csv.writer(f);w.writerow(head);w.writerows(rows)
def base(title,caption,topname,subname,limit,ticks,xtitle,foot):
    fig=plt.figure(figsize=(16,9),facecolor='white')
    a=fig.add_axes([.081,.415,.888,.347]);b=fig.add_axes([.081,.153,.888,.157])
    def label(x,y,s,size,bold=False,c=ink):
        fig.text(x,y,s,fontsize=size,color=c,fontweight='bold' if bold else 'normal',va='center')
    label(.045,.942,title,25,True)
    label(.046,.883,caption,14,False,text)
    fig.lines.append(Line2D([.046,.97],[.847,.847],transform=fig.transFigure,color=rule,lw=1.1))
    label(.046,.804,topname,15.5,True)
    label(.046,.355,subname,15.5,True)
    label(.046,.037,foot,12.2,False,text)
    for ax in [a,b]:
        for s in ax.spines.values():s.set_visible(False)
        ax.spines['bottom'].set_visible(True);ax.spines['bottom'].set_color('#A5B8C6')
        ax.set_xlim(0,limit);ax.set_xticks(ticks);ax.set_axisbelow(True)
        ax.tick_params(axis='both',colors=text,length=0,labelsize=12,pad=8)
        ax.grid(axis='y',color=rule,lw=.85)
        ax.grid(axis='x',color='#ECF1F4',lw=.75)
    a.tick_params(labelbottom=False)
    b.set_xlabel(xtitle,color=ink,fontsize=13,labelpad=6)
    handles=[Line2D([],[],color=c,lw=3,label=f'WiFi {j}') for j,c in enumerate(colors,1)]
    fig.legend(handles=handles,loc='center right',bbox_to_anchor=(.977,.805),ncol=5,frameon=False,fontsize=13,labelcolor=ink,columnspacing=1.4,handlelength=1.55,handletextpad=.47)
    return fig,a,b
def save(fig,name):
    for ext in ('png','svg','pdf'):fig.savefig(out/(name+'.'+ext),dpi=160,facecolor='white')
    plt.close(fig)
def channels():
    fig,a,b=base('Sionna RT  ·  车辆行驶期间的全链路信道增益',
      'SUMO 直路场景   /   车速 5 m/s   /   每 0.1 秒计算一次，车辆在场期间共 230 个时刻',
      'WiFi 下行带宽平均功率增益（dB）','PC5 带宽平均功率增益（dB）',23,[0,3,6,9,12,15,18,21,23],'仿真时间（s）',
      'WiFi 采用 5.29 GHz、80 MHz，PC5 采用 5.89 GHz、10 MHz。五条 WiFi 曲线表示各节点到车辆的传播条件，实际发送节点由 RSU 授权。')
    parts=defaultdict(list)
    for r in read(root/'inputs/channels.csv'):
        if float(r['time_s'])>=23:continue
        radio,tx,rx=map(int,(r['radio'],r['tx'],r['rx']))
        if radio==0 and rx!=0:continue
        no=tx-1 if not radio else 6+tx
        parts[no].append((float(r['time_s']),float(r['gain_db']) if int(r['paths']) else np.nan))
    assert all(len(parts[n])==230 for n in range(1,8))
    for n,c in enumerate(colors,1):a.plot(*zip(*parts[n]),color=c,lw=1.9)
    a.set_ylim(-99,-51);a.set_yticks([-95,-85,-75,-65,-55])
    b.plot(*zip(*parts[6]),color=navy,lw=2.1,label='车辆 → RSU（位置上报）')
    b.plot(*zip(*parts[7]),color='#BD7843',lw=1.65,ls=(0,(4,3)),label='RSU → 车辆（信道参考）')
    b.set_ylim(-116,-55);b.set_yticks([-110,-95,-80,-65])
    b.legend(loc='center right',bbox_to_anchor=(1.01,1.29),ncol=2,frameon=False,labelcolor=ink,fontsize=12.3)
    save(fig,'01_sionna')
    write(out/'01_sionna.csv',['time_s',*[f'wifi{n}_dl_db' for n in range(1,6)],'pc5_ul_db','pc5_dl_db'],
          [[parts[1][i][0],*[parts[n][i][1] for n in range(1,8)]] for i in range(230)])
def power(sim):
    label='02_ns3' if sim else '03_road'
    path=run/'vehicle_rx.csv' if sim else root/'reference/wifi_real.csv'
    key='signal_dbm' if sim else 'rssi1_dbm'
    vals=defaultdict(list);group=defaultdict(list)
    for r in read(path):
        ns,n,p=int(r['rx_ns']),int(r['wifi']),float(r[key])
        vals[n,ns//200000000].append(p);group[n].append((ns/1e9,p))
    size=sum(map(len,group.values()))
    assert size==(audit['delivered'] if sim else json.loads((root/'reference/audit.json').read_text())['rx_count'])
    tmax=23 if sim else math.ceil(json.loads((root/'reference/audit.json').read_text())['last_gps_ns']/200000000)/5
    ticks=[0,3,6,9,12,15,18,21,23] if sim else list(range(0,33,4))
    title='ns-3  ·  GPS 分区授权下的车辆接收功率' if sim else '道路实测  ·  GPS 分区授权下的车辆接收功率'
    caption=('SUMO 直路轨迹   /   车辆成功接收 {:,} 帧   /   RSU 通过 PC5 接收位置，再通过有线链路授权 WiFi 节点' if sim else '2026 年 6 月 4 日   /   车辆成功记录 {:,} 帧   /   VAHST 五节点道路试验，日志后缀 2022').format(size)
    fig,a,b=base(title,caption,'车端 WiFi 接收功率（dBm）' if sim else '车端 WiFi 接收链 1 的 RSSI（dBm）',
        '每 0.2 秒收到的探测帧数（帧）',tmax,ticks,'仿真时间（s）' if sim else '车端记录时间（s）',
        '实线为每 0.2 秒的中位数，浅色带为第 10～90 百分位。没有收帧的时间窗留空。'+('虚线标出 RSU 切换授权的时刻。' if sim else '不同颜色重叠表示该时段记录到了多个节点的帧。'))
    if sim:
        for t,n,x in audit['activations_s_id_m'][1:]:
            for ax in (a,b):ax.axvline(t,color='#708599',linestyle=(0,(3,4)),linewidth=1,zorder=1)
            a.text(t,-31.7,f'{t:.1f} s',ha='center',va='center',color=text,fontsize=11.1,bbox=dict(facecolor='white',edgecolor='none',pad=1))
    a.set_ylim(-95,-28);a.set_yticks(range(-90,-29,10))
    b.set_ylim(0,900);b.set_yticks([0,200,400,600,800])
    x=(np.arange(round(tmax*5))+.5)/5;bottom=np.zeros_like(x)
    rows=[];summary=[]
    for n,c in enumerate(colors,1):
        data=group[n]
        med=np.median([p for t,p in data])
        summary.append([label,n,len(data),min(data)[0],max(data)[0],round(float(med),4)])
        q=np.full((3,len(x)),np.nan)
        cnt=np.zeros(len(x))
        for j,t in enumerate(x):
            vs=vals.get((n,j),[])
            cnt[j]=len(vs)
            if vs:q[:,j]=np.percentile(vs,[10,50,90])
            rows.append([n,j/5,(j+1)/5,round(t,1),len(vs),*[float(u) if np.isfinite(u) else '' for u in q[:,j]]])
        a.fill_between(x,q[0],q[2],alpha=.18,color=c,lw=0)
        a.plot(x,q[1],color=c,lw=2.15,marker='o',ms=3.7,mew=0)
        b.bar(x,cnt,width=.18,bottom=bottom,color=c,alpha=.9,linewidth=0);bottom+=cnt
    assert sum(bottom)==size and max(bottom)<900
    write(out/(label+'.csv'),['wifi','start_s','end_s','center_s','samples','p10_dbm','median_dbm','p90_dbm'],rows)
    save(fig,label);return summary
channels()
s=power(True)+power(False)
write(out/'summary.csv',['source','wifi','rx_frames','first_s','last_s','all_frames_median_dbm'],s)
for r in s:print(*r)

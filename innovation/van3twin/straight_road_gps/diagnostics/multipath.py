"""Run with the real vehicle WiFi CSV as argument. Existing experiments are read only."""
import csv,sys,hashlib,json
from pathlib import Path
from collections import defaultdict
from statistics import median
import matplotlib
matplotlib.use('Agg')
from matplotlib import pyplot as plt
from matplotlib.font_manager import fontManager,FontProperties
out=Path(__file__).resolve().parent
root=out.parent
real=Path(sys.argv[1])
info=json.loads((root/'reference/audit.json').read_text())
assert any(k.endswith('/'+real.name) and v==hashlib.sha256(real.read_bytes()).hexdigest() for k,v in info['sha256'].items())
def read(path):
    with path.open() as f:yield from csv.DictReader(f)
def write(name,head,records):
    with (out/name).open('w') as f:
        w=csv.writer(f);w.writerow(head);w.writerows(records)
g={(int(x['tx'])-1,round(float(x['time_s'])*10)):x for x in read(root/'inputs/channels.csv') if x['radio']=='0' and x['rx']=='0'}
tx={(int(i['wifi']),int(i['seq'])):int(i['t_ns'])//100000000 for i in read(root/'run1/probes.csv') if i['event']=='PHY_TX'}
sim=defaultdict(list);raw=defaultdict(list);w=defaultdict(list)
for x in read(root/'run1/vehicle_rx.csv'):
    n=int(x['wifi']); r=g[n,tx[n,int(x['seq'])]]
    assert abs(float(x['signal_dbm'])-(20+float(r['gain_db'])))<1e-6
    sim[n].append((float(x['signal_dbm']),20+float(r['incoherent_gain_db'])))
for x in read(real):
    n=int(x['node_id']); val=(int(x['rssi1']),int(x['rssi2']))
    raw[n].append(val)
    if n==5:w[int(x['rx_mono_ns'])//50000000].append(val)
stats=[]
for n in range(1,6):
    p,q=map(median,zip(*sim[n]));a,b=map(median,zip(*raw[n]))
    stats.append([n,len(sim[n]),p,q,p-q,len(raw[n]),a,b,p-a])
print(stats)
write('median.csv',['wifi','sim_count','sim_dbm','same_rx_no_phase_dbm','median_delta_db','road_count','chain1_dbm','chain2_dbm','gap_to_chain1_db'],stats)
sx=[]
for i in range(21,36):
    a=g[1,i];sx.append((i/10,20+float(a['gain_db']),20+float(a['incoherent_gain_db']),a['paths']))
rx=[]
for i in range(537,568):
    assert w[i]
    a,b=map(median,zip(*w[i]))
    rx.append((i/20,(i+1)/20,(i+.5)/20,a,b,len(w[i])))
write('sim_wifi1.csv',['time_s','coherent_dbm','incoherent_dbm','paths'],sx)
write('road_wifi5.csv',['start_s','end_s','center_s','chain1_dbm','chain2_dbm','frames'],rx)
for style in ['Regular','Bold']:
    fp=root/'src/build'/('SC-'+style+'.otf');fontManager.addfont(str(fp))
plt.rcParams.update({'font.family':FontProperties(fname=str(fp)).get_name(),'svg.fonttype':'path','font.size':12})
ink='#18384E';teal='#008783';rust='#CC5A20';gray='#496980'
fig,ax=plt.subplots(1,2,figsize=(14.8,6.45))
fig.subplots_adjust(left=.065,right=.97,bottom=.231,top=.696,wspace=.195)
def title(x,y,s,size=13,c=ink,weight='normal'):
    fig.text(x,y,s,color=c,weight=weight,fontsize=size)
title(.041,.912,'同样是短时波谷，仿真和实测能说明什么？',23,ink,'bold')
title(.042,.849,'左图比较同一组仿真路径的两种功率算法，右图比较实机同一批帧的两条接收链。两段时间独立选取。',13,gray)
for a in ax:
    a.grid(axis='y',color='#DEE7EC');a.set_axisbelow(True)
    for s in a.spines.values():s.set_visible(False)
    a.tick_params(axis='both',colors=gray,length=0,pad=8)
    a.set_yticks(range(-70,-39,5));a.set_ylim(-74,-39)
    a.set_ylabel('接收功率（dBm）',color=ink)
l,r=ax
l.set_title('仿真 WiFi 1   /   两条路径的相位相消',loc='left',color=ink,weight='bold',fontsize=15,pad=31)
r.set_title('实测 WiFi 5   /   接收链 1 的短时衰落',loc='left',color=ink,weight='bold',fontsize=15,pad=31)
t,p,q,_=zip(*sx)
l.plot(t,p,color=teal,lw=2.5,marker='o',ms=4,label='计入路径相位')
l.plot(t,q,color=gray,lw=2,ls='--',label='直接相加各路径功率')
l.set_xticks([2.2,2.4,2.6,2.8,3,3.2,3.4]);l.set_xlim(2.1,3.5)
l.annotate('',(2.8,p[7]),(2.8,q[7]),arrowprops=dict(arrowstyle='<->',color=rust,lw=1.7))
l.text(2.97,-60,'低 21.6 dB',color=rust,weight='bold')
l.set_xlabel('仿真时间（s）',labelpad=9,color=ink)
_,_,x,a,b,_=zip(*rx)
r.plot(x,a,color=teal,lw=2.4,marker='o',ms=4,label='接收链 1')
r.plot(x,b,color=gray,lw=1.9,ls='--',label='接收链 2')
r.set_xticks([27,27.2,27.4,27.6,27.8,28,28.2,28.4]);r.set_xlim(26.85,28.45)
r.set_xlabel('车端记录时间（s）',labelpad=9,color=ink)
for x0,y0,x1,y1 in [(27.425,-55,27.22,-47),(27.725,-70,27.11,-67),(28.025,-61,28.07,-52)]:
    r.annotate('−%d dBm'%abs(y0),(x0,y0),(x1,y1),color=rust,fontsize=12,arrowprops=dict(arrowstyle='->',lw=1.15,color=rust))
for a in ax:a.legend(frameon=False,ncol=2,loc='lower left',bbox_to_anchor=(0,1.002),borderaxespad=0,fontsize=11.6,labelcolor=ink)
title(.042,.057,'仿真每 0.1 秒取一个信道快照，发射功率为 20 dBm。实测按 50 ms 取 RSSI 中位数，未对缺失样本插值。',12.5,gray)
for ext in ['svg','png']:fig.savefig(out/('multipath.'+ext),dpi=165)

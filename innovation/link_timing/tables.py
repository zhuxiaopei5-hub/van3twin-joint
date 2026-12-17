"""Format the frozen paired outputs for inspection. No simulated values are fitted here."""
from pathlib import Path
from statistics import mean
from quick import rows

out=Path('results')
summary=rows(out/'test_summary.csv')
paired=rows(out/'test_paired.csv')
ss=rows(out/'noSS_paired.csv')
runs=rows(out/'test_runs.csv')+rows(out/'noSS_runs.csv')
ks=('16','32')


def fmt(x):
    return f"{float(x['delta']):+.4f} [{float(x['lo']):+.4f}, {float(x['hi']):+.4f}]"


def diff(k,method,base,r=0):
    return next(x for x in paired if x['route']==str(r) and x['K']==k and x['arm']==method and x['vs']==base)


def md(head,rows):
    return ['| '+' | '.join(x)+' |' for x in [head,['---']+['---:']*(len(head)-1),*rows]]+['']


lines=['# 逐项核对','', '六条路线等权。区间为逐项 95% 配对区间，吞吐和损失单位为 Mbps。对照的方向均为前者减后者。','',
       '## 资源与误码','']
table=[]
for k in ks:
    for arm in ['PROB','DIST','phase','direct','online','noSS']:
        a=[v for v in runs if v['K']==k and v['arm']==arm]
        assert len(a)==120
        def avg(f):return mean(float(v[f]) for v in a)
        table.append([f'{arm} / {k}', *[f'{avg(f):.4f}' for f in ['Mbps','gap','crc']],
                      f'{avg("BER"):.4g}', f'{avg("out2"):.4f}%', f'{avg("out3"):.4f}%',
                      str(sum(int(v['count']) for v in a)),str(sum(int(v['pp']) for v in a))])
lines+=md(['方案 / K','吞吐','中断损失','解码损失','BER','超 0.01','超 0.001','切换总数','乒乓总数'],table)
lines+=['## 完整方案对基线','']
table=[]
for k in ks:
    for arm in ['PROB','DIST']:
        d=diff(k,'online',arm)
        table.append([f'online − {arm} / {k}',fmt(d),f"{d['win']} / {120-int(d['win'])-int(d['loss'])} / {d['loss']}",
                      f"{-float(d['gap']):+.4f}",f"{-float(d['crc']):+.4f}"])
lines+=md(['方案 / K','吞吐增量','胜 / 平 / 负','节省中断损失','节省解码损失'],table)
lines+=['## 逐步增加机制','', '前三项按上述顺序相加等于 online 相对 PROB 的增量。最后一项单独移除 SS 测量，不能与前三项相加。','']
table=[]
for name,a,b in [('块首执行','phase','PROB'),('风险评估与延后','direct','phase'),('增加备选站','online','direct')]:
    table.append([name]+[fmt(diff(k,a,b)) for k in ks])
table.append(['实时测量修正']+[fmt(x) for x in ss if x['route']=='0'])
lines+=md(['顺序增量','K = 16','K = 32'],table)
lines+=['## 分路线比较','']
for k in ks:
    lines+=['### K = '+k,'']
    table=[]
    for r in range(1,7):
        s=next(x for x in ss if x['K']==k and x['route']==str(r))
        table.append([f'R{r}',fmt(diff(k,'online','PROB',r)),fmt(diff(k,'online','DIST',r)),fmt(s)])
    lines+=md(['路线','online − PROB','online − DIST','online − noSS'],table)
lines+=['## 去掉单条路线的敏感性检查','',
        '仅对其余五条已测路线重新求均值，历史图和控制器不变。这项检查不能证明新道路泛化能力。','']
table=[]
for omit in range(1,7):
    table.append([f'去掉 R{omit}']+[f"{mean(float(diff(k,'online',b,r)['delta']) for r in range(1,7) if r!=omit):+.4f}"
                                    for k in ks for b in ['PROB','DIST']])
lines+=md(['条件','相对 PROB / 16','相对 DIST / 16','相对 PROB / 32','相对 DIST / 32'],table)
(out/'tables.md').write_text('\n'.join(lines).rstrip()+'\n')

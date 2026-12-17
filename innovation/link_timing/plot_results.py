"""Draw route-level paired differences and pointwise intervals without external graphics libraries."""
from pathlib import Path
from quick import rows
from math import floor, ceil

data = rows(Path('results/test_paired.csv'))
sel = {(int(a['route']), a['vs'], int(a['K'])): a for a in data
       if a['arm']=='online' and a['vs'] in ('PROB','DIST')}
svg = ['<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1200 650" width="1200" height="650">',
       '<title>六路线吞吐差及配对区间</title><rect width="1200" height="650" fill="white"/>',
       '<g font-family="Arial,Noto Sans CJK SC,Microsoft YaHei,sans-serif" fill="#193351">']


def label(x,y,t,size=18,anchor='middle',weight=400):
    svg.append(f'<text x="{x}" y="{y}" font-size="{size}" text-anchor="{anchor}" font-weight="{weight}">{t}</text>')


def line(x1,y1,x2,y2,color,width=1):
    svg.append(f'<path d="M{x1:.2f},{y1:.2f} L{x2:.2f},{y2:.2f}" fill="none" stroke="{color}" stroke-width="{width}"/>')


label(38,47,'在线联合方案的有效吞吐增量',29,'start',700)
label(38,81,'深圳宝安六条固定路线  /  各 20 个独立种子  /  横线为配对重抽样 95% 区间',17,'start')
colors = ['#007D73','#BC4E26']
for i,k in enumerate([16,32]):
    x=920+i*130
    line(x,55,x+28,55,colors[i],3)
    label(x+39,61,f'K = {k}',18,'start',600)
for panel,(vs,step) in enumerate([('PROB',0.2),('DIST',0.1)]):
    x=115+panel*552
    z=[a for a in sel.values() if a['vs']==vs]
    low=floor(min(0,min(float(a['lo']) for a in z))/step)
    high=ceil(max(0,max(float(a['hi']) for a in z))/step)
    def pos(v):return x+485*(v/step-low)/(high-low)
    label(x+240,133,f'相对 {vs} 的增量（Mbps）',21,'middle',600)
    svg.append(f'<rect x="{x}" y="153" width="485" height="57" fill="#EFF4F9"/>')
    for j in range(low,high+1):
        p=pos(j*step)
        line(p,153,p,559,'#758599' if not j else '#D4DDE5',1.6 if not j else 1)
        label(p,586,f'{j*step:.1f}',15)
    for r in range(7):
        y=182+58*r
        if panel==0:label(86,y+6,'六路' if not r else 'R'+str(r),18,'end',600)
        for i,k in enumerate([16,32]):
            a=sel[r,vs,k]
            v,l,h=[pos(float(a[key])) for key in ['delta','lo','hi']]
            yy=y+(-9 if not i else 9)
            line(l,yy,h,yy,colors[i],2.6)
            for p in (l,h):line(p,yy-4,p,yy+4,colors[i],1.7)
            svg.append(f'<circle cx="{v:.2f}" cy="{yy}" r="5" fill="{colors[i]}"/>')
label(38,627,'零线右侧表示在线方案更快。两图横轴刻度不同，区间只反映给定路网内的随机变化。',17,'start')
svg.append('</g></svg>')
Path('results/gains.svg').write_text('\n'.join(svg)+'\n')

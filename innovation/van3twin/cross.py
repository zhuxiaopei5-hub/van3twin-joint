from pathlib import Path
from collections import Counter
import csv
rows=[]
for l in (0,8):
 for i in range(6,11):
  d=Path(f'extra/{l}/{i}/JC')
  src={};total=sw=vol=0;ps=set();times=[]
  for line in (d/'packets.csv').open('rb'):
   if b',WIRE_TX,' in line:
    a=line.decode().split(',');w=int(a[13])
    if not w:continue
    if a[3]=='5':
     for start in range(int(a[10]),int(a[10])+int(a[9]),600):src[start]=w
   if b',PARITY_TX,' in line:
    a=line.decode().split(',');n=int(a[6])
    if n<82:continue
    base=int(a[10]);total+=1
    if int(a[4])!=src[base]:
     sw+=1;ps.add(base);times.append(float(a[0]))
  rows.append(dict(loss=l,run=i,total=total,other_site=sw,other_site_blocks=len(ps),first_s=min(times) if times else ''))
with open('cross_site.csv','w') as f:
 w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)

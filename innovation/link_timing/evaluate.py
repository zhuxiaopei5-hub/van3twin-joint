"""Validate local trials and paired differences. No model fitting takes place here."""
import csv,sys,hashlib,itertools,math
from pathlib import Path
import numpy as np
from collections import Counter
from statistics import mean
from quick import load,rows
arms=['PROB','DIST','phase','direct','online']
def write(path,items):
 with open(path,'w') as f:
  w=csv.DictWriter(f,fieldnames=list(items[0]),lineterminator='\n');w.writeheader();w.writerows(items)
def fingerprint(files):
 return ''.join(hashlib.sha256(p.read_bytes()).hexdigest()+'  '+p.as_posix()+'\n' for p in sorted(files))
def validate(data,seeds):
 db={(int(x['seed']),int(x['K']),x['arm']):x for x in data}
 assert len(db)==len(data) and set(db)==set(itertools.product(seeds,[16,32],arms))
 for (s,k,m),x in db.items():
  assert int(x['route'])==s%1000//100
  assert abs(sum(float(x[z]) for z in ['Mbps','gap','crc'])-255.2544)<1e-6
  assert 0<=float(x['out2'])<=float(x['out3'])<=100
  t=[float(v) for v in x['triggers'].split('|') if v]
  path=x['path'].strip('-').split('-')
  assert len(path)-1==len(t)==int(x['count']) and all(a!=b for a,b in zip(path,path[1:]))
  if m in arms[2:]:
   assert all(abs(u/.02-round(u/.02))<1e-6 for u in t)
   assert all(b-a>=.4 for a,b in zip(t,t[1:]))
  if m=='online':
   assert path[-1]==db[s,k,'PROB']['path'].strip('-').split('-')[-1],(s,k,path)
 return db
def test(stage):
 n=3 if stage=='dev' else 20
 prefix=984000 if stage=='dev' else 991000
 seeds=[prefix+100*r+j for r in range(1,7) for j in range(1,n+1)]
 data=load(stage)
 db=validate(data,seeds)
 out=Path('results');out.mkdir(exist_ok=True)
 if stage=='dev':
  ref={(int(x['seed']),int(x['K']),{'1':'PROB','2':'DIST'}[x['arm']]):x for x in rows(Path('pilot_ref.csv'))}
  done=0
  for x in load('pilot'):
   s=int(x['seed']);k=int(x['K']);m=x['arm']
   if m not in ['PROB','DIST']:continue
   assert abs(float(x['Mbps'])-float(ref[s,k,m]['Mbps']))<1e-6;done+=1
  assert done==48
 else:
  assert stage=='test' and not (set(seeds)&{int(x['seed']) for x in load('dev')})
  for line in Path('gate.lock').read_text().splitlines():
   sha,file=line.split('  ');assert hashlib.sha256(Path(file).read_bytes()).hexdigest()==sha
 summary=[];delta=[];passed=True;pathCounts=Counter()
 for r in range(7):
  ss=[s for s in seeds if r==0 or s%1000//100==r]
  rng=np.random.default_rng(1712991)
  weights=np.hstack([rng.multinomial(n,np.ones(n)/n,5000) for _ in range(len(ss)//n)])/len(ss)
  for k in [16,32]:
   def values(m,f):return np.array([float(db[s,k,m][f]) for s in ss])
   for m in arms:
    summary.append(dict(route=r,K=k,arm=m,n=len(ss),**{f:values(m,f).mean() for f in ['Mbps','gap','crc','count','pp','extra','BER','out2','out3']}))
    if r: pathCounts.update((r,k,m,db[s,k,m]['path'].strip('-')) for s in ss)
   for m,b in [('online','PROB'),('online','DIST'),('online','phase'),('online','direct'),('phase','PROB'),('direct','phase')]:
    x=values(m,'Mbps')-values(b,'Mbps')
    lo,hi=np.percentile(weights@x,[2.5,97.5])
    a=dict(route=r,K=k,arm=m,vs=b,n=len(ss),delta=x.mean(),lo=lo,hi=hi,win=int((x>1e-6).sum()),loss=int((x< -1e-6).sum()),**{f:mean(values(m,f)-values(b,f)) for f in ['crc','gap','count','pp','BER','out2','out3']})
    assert abs(a['delta']+a['crc']+a['gap'])<1e-6
    delta.append(a)
    if not r and m=='online':
     print(k,b,'delta,lo,hi,dHO,dPP',*[round(a[f],6) for f in ('delta','lo','hi','count','pp')])
     if b=='PROB':passed &= x.mean()>0 and (stage=='dev' or lo>0)
     if b=='DIST':passed &= (stage=='dev' or x.mean()>0) and a['count']<=0 and a['pp']<=0
 write(out/(stage+'_runs.csv'),data);write(out/(stage+'_summary.csv'),summary);write(out/(stage+'_paired.csv'),delta)
 write(out/(stage+'_paths.csv'),[dict(route=r,K=k,arm=m,path=p,n=count) for (r,k,m,p),count in sorted(pathCounts.items())])
 if not passed:raise SystemExit('Gate failed')
 if stage=='dev':
  sig=fingerprint([*Path().glob('*.m'),Path('atlas.csv'),Path('protocol.md'),Path('evaluate.py'),Path('quick.py'),Path('run.sh'),Path('pilot_ref.csv'),*Path('results').glob('dev*.csv')])
  if Path('gate.lock').exists():assert Path('gate.lock').read_text()==sig
  else:Path('gate.lock').write_text(sig)
 print(stage,'PASS')
if __name__=='__main__':test(sys.argv[1])

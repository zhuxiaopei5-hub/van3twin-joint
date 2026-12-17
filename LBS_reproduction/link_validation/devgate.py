from pathlib import Path
import hashlib,subprocess,sys,csv,math
from statistics import mean
from itertools import product
from pilot_results import read
D=Path(__file__).resolve().parent
P=D.parent/'prob_counter'
L=D.parent
def rows(p):
 with open(p) as f:return list(csv.DictReader(f))
def save(p,x):
 with open(p,'w') as f:
  w=csv.DictWriter(f,fieldnames=x[0]);w.writeheader();w.writerows(x)
def digest(paths):return ''.join(hashlib.sha256(p.read_bytes()).hexdigest()+'  '+str(p.relative_to(D))+'\n' for p in sorted(paths))
paper={(v['algorithm'],int(v['K']),v['metric']):float(v['value']) for v in rows(D/'paper/paper_targets.csv')}
methods=['A3_1dB','A3_3dB','DIST','PROB']
def get(stage):
 for folder,file in [(P,'verified.lock'),(P,'raw.sha256'),(L,'SHA256SUMS'),(D,'design.sha256')]:
  subprocess.run(['sha256sum','-c','--quiet',file],cwd=folder,check=True)
 for f in ['ptc_step.m','map_policy.m','select_station.m','observed_heading.m','setup_lbs.m','extra_times.m','filter_ss.m']:
  assert (D/f).read_bytes()==(P/f).read_bytes()
 assert (D/'paper/paper_targets.csv').read_bytes()==(P/'paper/paper_targets.csv').read_bytes()
 d=read(D/stage);db={(int(x['seed']),int(x['K']),x['method'],x['variant']):x for x in d}
 assert len(db)==len(d) and not list((D/stage).glob('*.part'))
 for (s,k,m,v),x in db.items():
  assert int(x['route'])==s%1000//100
  assert abs(sum(float(x[f]) for f in ('Mbps','gapMbps','crcMbps'))-255.2544)<1e-6
  assert abs(int(x['events'])/float(x['seconds'])-float(x['rate']))<1e-8
  assert 0<=int(x['triggered'])-int(x['events'])<=1
  assert float(x['channelErr'])<.01
  assert 0<=float(x['payload2'])<=float(x['payload3'])<=100.0001 and 0<=float(x['ber2Pct'])<=float(x['ber3Pct'])<=100.0001
  assert float(x['BER'])+1e-8>=(.009*float(x['payload2'])+.001*float(x['payload3']))/100
  if m=='PROB':assert all(db[s,k,m,'legacy'][f]==x[f] for f in ('path','events','intPct','pingpong','gapMbps'))
 return db
def sel(m,new):
 if not new:return m,'legacy'
 if m=='PROB':return m,'coh_both'
 if m=='DIST':return 'DIST3D','coh_both'
 return m,'coh_legacy'
variants=[(m,'legacy') for m in methods]+[(m,'coh_legacy') for m in methods[:2]]+list(product(['PROB','DIST3D'],['coh_both','coh_prior']))
def gate():
 db=get('dev');ss=[972000+100*r+j for r in range(1,7) for j in [3,8,14]]
 ks=[16,32]; assert set(db)=={(s,k,m,v) for s,k in product(ss,ks) for m,v in variants}
 orig={(int(x['seed']),int(x['K']),x['method']):x for x in rows(P/'output/runs.csv')}
 assert not {s for s,k,m in orig} & {983000+100*r+j for r in range(1,7) for j in range(1,21)}
 checks=[]
 def check(name,o,n,good):
  checks.append(dict(test=name,old=o,new=n,passed=int(good)));print(name,o,n,good)
 for s,k,m in product(ss,ks,methods):
  q=orig[s,k,'algorithm2' if m=='PROB' else m];x=db[s,k,m,'legacy']
  assert x['path']==q['path']
  for f in ['Mbps','BER','rate','intPct','ber2Pct','ber3Pct','losPct','pingpong']:
   assert math.isclose(float(x[f]),float(q[f]),abs_tol=1e-7,rel_tol=1e-7),(s,k,m,f,x[f],q[f])
  if m=='PROB':assert int(x['pingpong'])==0
 check('regression',144,144,True)
 def agg(m,k,f,n):return mean(float(db[s,k,*sel(m,n)][f]) for s in ss)
 for k in ks:
  gap=[agg('PROB',k,'Mbps',j)-agg('DIST',k,'Mbps',j) for j in (0,1)]
  target=paper['PROB',k,'throughputMbps']-paper['DIST',k,'throughputMbps']
  check('gap'+str(k),*gap,abs(gap[1]-target)<abs(gap[0]-target))
 ma=[mean(abs(agg(m,k,('payload' if n else 'ber')+str(j)+('' if n else 'Pct'),n)-paper[m,k,'outageBER1e%dPercent'%j]) for m,k,j in product(methods,ks,[2,3])) for n in (0,1)]
 check('Fig8_BER_MAE',*ma,ma[1]<ma[0])
 save(D/'dev/checks.csv',checks)
 if not all(x['passed'] for x in checks):raise SystemExit(1)
 sig=digest([D/'design.sha256',D/'dev/checks.csv',*D.glob('*.m'),D/'workers.sh',D/'devgate.py',D/'protocol.md',*list((D/'dev').glob('s[0-9]*.csv'))])
 lock=D/'verified.lock'
 if lock.exists():assert sig==lock.read_text()
 else:lock.write_text(sig)
if __name__=='__main__':gate()

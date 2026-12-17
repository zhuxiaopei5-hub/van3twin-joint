from pathlib import Path
import csv,hashlib,itertools,sys
import numpy as np
from functools import lru_cache
def read(p):
 with open(p) as f:return list(csv.DictReader(f))
def save(p,a):
 with open(p,'w') as f:
  w=csv.DictWriter(f,fieldnames=list(a[0]));w.writeheader();w.writerows(a)
def vec(s,t=float):return np.array([t(x) for x in s.strip('|').split('|')])
def plan(x):return tuple(np.rint(vec(x['times'])*8000).astype(int)),tuple(vec(x['targets'],int)-1)
masks=np.loadtxt('raw/masks.csv',delimiter=',',dtype=int)
tables=[np.loadtxt(f'raw/table{i}.csv',delimiter=',') for i in [3,1,4]]
assert masks.shape==(160,3) and (masks.sum(1)<=1).all()
ref={(int(x['seed']),int(x['K']),['','P','D'][int(x['arm'])]):x for x in read('../link_validation/output/partition_raw.csv')}
class Link:
 def __init__(self,snr,delays):
  self.n,self.g=snr.shape;self.end=self.n*160;self.sec=self.n*.02
  self.slots=(np.arange(self.n)[:,None]*160+np.arange(4)*10).ravel()
  self.dur=np.ceil(delays*8000-1e-8).astype(int)
  self.r=np.stack([np.interp(snr,x[:,0],1-x[:,1])*x[0,3] for x in tables],axis=-1)
  self.mask=np.vstack((np.zeros((1,3)),masks.cumsum(0)))
  self.cum=np.vstack((np.zeros((1,self.g)),(self.r@self.mask[-1]).cumsum(0)))
  assert abs(self.cum[0,0])<1e-8 and abs(self.mask[-1]@np.array([t[0,3] for t in tables])/.02/1e6-255.2544)<1e-6
  self.cache={}
 def at(self,t):
  # All switch commands are at full-slot boundaries, arrivals round up to the next whole slot.
  t=np.minimum(np.array(t,dtype=int),self.end)
  b,r=np.divmod(t,160)
  return self.cum[b]+np.einsum('...gc,...c->...g',self.r[b.clip(max=self.n-1)],self.mask[r])
 def score(self,t,g):
  t=np.asarray(t,int);g=np.asarray((0,)+tuple(g));u=t+40;v=u+self.dur[:len(t)]
  assert len(t)==len(g)-1 and np.all(g[1:]!=g[:-1]) and np.all(v<self.end) and np.all(t[1:]>=v[:-1])
  assert np.all(np.isin(t,self.slots))
  return (self.at(np.r_[u,self.end])-self.at(np.r_[0,v]))[np.arange(len(g)),g].sum()/1e6/self.sec
 def oracle(self,N,path=None,fixed=None,cap=False,terminal=None):
  # V at each start is delivered bits before arrival minus the new cell prefix at arrival.
  key=(N,path,fixed,cap,terminal)
  if key in self.cache:return self.cache[key]
  ts=self.slots;g=self.g;I=np.arange(len(ts));inc=self.at(ts+40)
  prev=np.full((len(ts),g),-np.inf);prev[:,0]=0
  links=[];solutions=[]
  if (cap or N==0) and terminal in (None,0):solutions.append((self.cum[-1,0],0,-1,0))
  for j in range(N):
   end=ts+40+self.dur[j]
   pre=prev+inc
   best=pre.argmax(1);first=pre[I,best].copy();pre[I,best]=-np.inf
   alt=pre.argmax(1)
   after=np.repeat(first[:,None],g,axis=1);after[I,best]=pre[I,alt]
   before=np.repeat(best[:,None],g,axis=1);before[I,best]=alt
   after-=self.at(end);after[end>=self.end]=-np.inf
   if path is not None:after[:,np.arange(g)!=path[j]]=-np.inf
   if fixed is not None:after[ts!=fixed[j]]=-np.inf
   if cap or j==N-1:
    total=after+self.cum[-1]
    if terminal is not None:total[:,np.arange(g)!=terminal]=-np.inf
    a,b=np.unravel_index(total.argmax(),total.shape)
    solutions.append((total[a,b],j+1,a,b))
   # Prefix max over feasible prior triggers, retaining the corresponding backpointer.
   acc=np.maximum.accumulate(after,axis=0)
   ptr=np.maximum.accumulate(np.where(after==acc,I[:,None],-1),axis=0)
   ix=np.searchsorted(end,ts,side='right')-1
   prev=acc[ix];prev[ix<0]=-np.inf
   back=ptr[ix];back[ix<0]=-1
   links.append((before,back))
  bits,count,i,b=max(solutions,key=lambda z:z[0]);assert np.isfinite(bits)
  t=[];p=[]
  for j in reversed(range(count)):
   assert i>=0;t.append(ts[i]);p.append(b);b=links[j][0][i,b]
   if j:i=links[j-1][1][i,b]
  assert b==0
  t=tuple(t[::-1]);p=tuple(p[::-1]);v=self.score(t,p)
  assert abs(v-bits/1e6/self.sec)<1e-6
  self.cache[key]=(v,t,p);return v,t,p
def brute():
 rng=np.random.default_rng(111)
 for _ in range(5):
  h=Link(rng.uniform(7,13,(8,3)),np.array([.0181,.0174]))
  for path,fixed,cap,terminal in [(None,None,True,None),((1,2),None,False,None),(None,(0,480),False,None),(None,None,True,2)]:
   vals=[]
   for k in range(0 if cap else 2,3):
    for t in itertools.combinations(h.slots,k):
     if fixed and t!=fixed:continue
     if k and (t[-1]+40+h.dur[k-1]>=h.end or (k==2 and t[0]+40+h.dur[0]>t[1])):continue
     for p in itertools.product(range(3),repeat=k):
      if path and p!=path:continue
      if terminal and (not p or p[-1]!=terminal):continue
      if any(a==b for a,b in zip((0,)+p,p)):continue
      vals.append(h.score(t,p))
   assert abs(h.oracle(2,path,fixed,cap,terminal)[0]-max(vals))<1e-6
def trial(seed):
 raw=read(f'raw/s{seed}.csv');h=Link(np.fromfile(f'raw/s{seed}.bin','<f8').reshape(-1,9),vec(raw[0]['delays']))
 result=[];sched=[]
 for k in [16,32]:
  a={r['arm']:r for r in raw if int(r['K'])==k}
  t,p=plan(a['P']);u,d=plan(a['D']);n=len(t);m=len(u)
  assert n<=m<=n+1 and p[-1]==d[-1] and tuple(u[d.index(i)] for i in p)==plan(a['T'])[0]
  row=dict(seed=seed,route=seed%1000//100,K=k,N=n,M=m,blocked=int(m>n and plan(a['S'])==(t,p)))
  for arm in ['P','D','T','S','Dtrack','Tfirst','Sfirst','next']:
   r=a[arm] if arm in a else a[{'Tfirst':'T','Sfirst':'S','next':'P'}[arm]]
   assert int(r['seed'])==seed and r['delays']==raw[0]['delays']
   for f in ['Mbps','gap','crc','BER','out2','out3']:row[arm+('' if f=='Mbps' else '_'+f)]=float(r[f])
   assert abs(row[arm]+row[arm+'_gap']+row[arm+'_crc']-255.2544)<1e-6
   row['geo_'+arm]=h.score(*plan(r))
   if arm in ['P','D']:
    q=ref[seed,k,arm]
    assert abs(row[arm]-float(q['Mbps']))<1e-6 and abs(row['geo_'+arm]-float(q['geoMbps']))<1e-6
  if 'identity' in a:assert abs(float(a['identity']['Mbps'])-row['P'])<1e-6
  assert plan(a['Dtrack'])==(u,d)
  assert plan(a['T'])[1]==p
  if not row['blocked']:
   assert plan(a['S'])[1]==d and tuple(plan(a['S'])[0][d.index(i)] for i in p)==t
  if m>n:
   assert plan(a['Tfirst'])==(u[:n],p) and plan(a['Sfirst'])==(t+u[n:],d) and plan(a['next'])==(t,d[:n])
  opts={'opt_time':h.oracle(n,path=p),'opt_target':h.oracle(n,fixed=t),'joint':h.oracle(n,cap=True),'joint_end':h.oracle(n,cap=True,terminal=p[-1]),'joint_Dcap':h.oracle(m,cap=True),'opt_Dtime':h.oracle(m,path=d),'joint_exact':h.oracle(n,terminal=p[-1])}
  for label,(v,when,cells) in opts.items():
   row[label]=v;sched.append(dict(seed=seed,K=k,case=label,Mbps=v,times='|'.join(str(i/8000) for i in when),targets='|'.join(str(i+1) for i in cells)))
  assert row['joint']+1e-6>=max(row['opt_time'],row['opt_target'],row['joint_end']) and row['joint_Dcap']+1e-6>=max(row['joint'],row['opt_Dtime'],row['geo_D'])
  assert min(row['opt_time'],row['opt_target'],row['joint_exact'])+1e-6>=row['geo_P']
  assert row['opt_time']+1e-6>=row['geo_T']
  result.append(row)
 return result,sched
if __name__=='__main__':
 check=sys.argv[1]=='check'
 if check:brute()
 ss=[983101,983201,983501,983601] if check else [983000+r*100+i for r in range(1,7) for i in range(1,21)]
 out=[];paths=[]
 for seed in ss:
  a,b=trial(seed);out+=a;paths+=b
 print(len(out),'groups, conflicts',sum(x['blocked'] for x in out))
 save('output/'+('check' if check else 'pairs')+'.csv',out)
 if check:
  files=['plan.md','run.sh','collect.m','force_build.py','forced_track.m','optimize.py','output/check.csv','raw/masks.csv',*map(str,Path('raw').glob('table*')),*[f'raw/s{s}.{a}' for s in ss for a in ['csv','bin']]]
  sig=''.join(hashlib.sha256(Path(p).read_bytes()).hexdigest()+'  '+p+'\n' for p in sorted(files))
  if Path('gate.lock').exists():assert Path('gate.lock').read_text()==sig
  else:Path('gate.lock').write_text(sig)
 else:save('output/oracle.csv',paths)

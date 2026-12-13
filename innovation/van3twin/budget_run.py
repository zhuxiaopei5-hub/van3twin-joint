"""Capped live simulations. Each job is a new ns-3 process."""
from run2 import HERE, LIBS, P as BASE_POLICIES, sha
import os, csv, time, sys, json, subprocess, concurrent.futures as cf
from itertools import product
from pathlib import Path
from collections import Counter

P=dict(BASE_POLICIES)
POLICIES=('J','JS','JB','D7QC','R7QC','JC')
LOSSES=(8,0,4,12)
LIMITS=(90,120,150)
ROOT=Path(os.getenv('BUDGET_ROOT',HERE/'budget_raw')).resolve()
EXE=HERE/os.getenv('BUDGET_BINARY','enhanced')
PARITY=('JC','JC8','D7QC','R7QC','Dvar','Rvar','Jvar')
for key,base in [('Dvar','D7QC'),('Rvar','R7QC'),('Jvar','JC')]:
    P[key]=P[base]+['--initialParity=-1']
P['JC8']=P['JC']+['--initialParity=8']
P['D8']=P['D7QC']+['--initialParity=8']
P['R8']=P['R7QC']+['--initialParity=8']
HOLDOUT=('JC','D8','R8','Dvar','Rvar','Jvar','JC8')
P['JC8old']=P['JC8']+['--legacyPacing=1']
PACE=('JC8old','JC8')
CASES=((8,90),(8,150),(0,150),(12,150),(8,120))


def validate(d,loss,seed,method,mb,brief):
    obj=json.loads((d/'run-summary.json').read_text())
    assert obj['seed']==1 and obj['run']==seed and obj['extra_loss_db']==loss
    assert obj['app_stop_s']==22.5
    c=Counter(obj['counts'])
    b=next(csv.DictReader((d/'budget.csv').open()))
    used=int(b['sent_bytes'])
    assert used==2208*(c['WIFI_TX']+c['PARITY_TX']+c['TAIL_TX'])==2208*c['NIC_RELEASE']
    assert int(b['limit_bytes'])==mb*10**6 and (not mb or used<=mb*10**6)
    assert c['extra_parity_tx']<=c['PARITY_TX']
    assert c['WIFI_RX']+c['fec_recovered']==c['unique_frames']
    assert c['object_frames']==65536
    assert int((d/'deadline.txt').read_text())<=int(b['issued_frames'])<=65536
    if not brief:
        with open(d/'packets.csv','rb') as f:
            total=sum(int(line.rsplit(b',',2)[1]) for line in f
                      if line.split(b',',2)[1] in (b'WIFI_TX',b'PARITY_TX',b'TAIL_TX'))
        assert total==used
        if not mb:
            ref=HERE/'evidence'/'extra'/str(loss)/str(seed)/method/'meta.json'
            assert sha(d/'packets.csv')==json.loads(ref.read_text())['packets'], d
    return used

def directory(loss,seed,k,mb,brief=True):
    return ROOT/('brief' if brief else 'full')/str(mb)/str(loss)/str(seed)/k

def run(job):
    loss,seed,k,mb,brief=job
    d=directory(*job)
    d.parent.mkdir(parents=True,exist_ok=True)
    args=['--totalFrames=65536','--run='+str(seed),'--extraLossDb='+str(loss),
          '--dataBudgetBytes='+str(mb*1000000),'--brief='+str(int(brief)),*P[k]]
    meta=d/'manifest.json'
    key=dict(binary=sha(EXE),args=args)
    if meta.exists():
        old=json.loads(meta.read_text())
        assert all(old[x]==key[x] for x in key), 'Stale results '+str(d)
        return
    start=time.monotonic()
    with open(d.parent/(k+'.log'),'w') as f:
        subprocess.run([str(EXE),'--input='+str(HERE/'input'),'--output='+str(d),*args],
                       cwd=d.parent,env=dict(os.environ,LD_LIBRARY_PATH=LIBS),
                       stdout=f,stderr=f,check=True)
    used=validate(d,*job)
    key['packets']=sha(d/'packets.csv')
    meta.write_text(json.dumps(key,indent=2))
    print(*job,used,round(time.monotonic()-start,1),flush=True)

def jobs(stage):
    if stage=='parity':
        return [(l,i,m,k) for l,m in CASES for i in range(16,21) for k in PARITY]
    if stage=='check':
        return [(8,6,k,0,False) for k in POLICIES]+[(8,6,'JC',90,q) for q in (False,True)]
    if stage=='pilot':return list(product(LOSSES,range(11,16),LIMITS,POLICIES))
    if stage=='plus':return list(product(LOSSES,range(11,16),(170,),POLICIES))
    if stage=='pacing':return list(product((8,),range(21,51),(150,),PACE))
    if stage=='holdout':return list(product((8,),range(21,51),(150,),HOLDOUT))
    raise ValueError(stage)

def compare():
    a,b=[directory(8,6,'JC',90,t) for t in (False,True)]
    for item in ('run-summary.json','deadline.txt','budget.csv','decisions.csv'):
        assert sha(a/item)==sha(b/item),item
    def dec(d):
        with open(d/'packets.csv','rb') as f:return [l for l in f if b',DECODE_DONE,' in l]
    assert dec(a)==dec(b)
    assert next(csv.DictReader((a/'budget.csv').open()))['sent_bytes']==str(40760*2208)
    print('Full and brief agree. Uncapped hashes and live gate verified.',flush=True)

if __name__=='__main__':
    assert __debug__
    build=json.loads(EXE.with_suffix('.json').read_text())
    assert sha(EXE)==build['binary'] and all(sha(HERE/k)==v for k,v in build['src'].items())
    assert all(sha(HERE/'input'/k)==v for k,v in json.loads((HERE/'additional.json').read_text())['inputs'].items())
    for stage in sys.argv[1:] or ['check','pilot','plus']:
        plan=jobs(stage)
        if stage!='check':
            compare()
            plan=[(l,i,k,m,True) for l,i,m,k in plan]
            # JC8 is shared with the confirmation study; do not count it twice.
            if stage=='pacing':
                for task in plan:
                    if task[2]=='JC8':
                        assert (directory(*task)/'manifest.json').exists(), 'Run holdout first'
                plan=[t for t in plan if t[2]!='JC8']
        with cf.ThreadPoolExecutor(int(os.getenv('BUDGET_WORKERS','10'))) as pool:
            list(pool.map(run,plan))
        if stage=='check':compare()
        print(stage,len(plan),'passed',flush=True)

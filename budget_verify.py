"""Recompute the published tables offline from one row per simulation."""
from pathlib import Path
import csv, tempfile, math
from budget_analyze import aggregate, jobs, HERE, POLICIES, PARITY, HOLDOUT, PACE

def read_rows(path):
    with path.open() as f:
        for row in csv.DictReader(f):
            for key,value in row.items():
                if key not in ('policy','control','binary','packet_sha256'):
                    row[key]=float(value) if ('.' in value or 'e' in value) else int(value)
            yield row

def verify(stage,methods):
    directory=HERE/'budget_results'/stage
    data=list(read_rows(directory/'runs.csv'))
    expected=set(jobs(stage))
    observed=set()
    for a in data:
        obs=a['loss_db'],a['run'],a['cap_mb'],a['policy']
        assert obs not in observed
        observed.add(obs)
        total=2208*(a['source_tx']+a['parity_tx']+a['tail_tx'])
        assert a['data_bytes']==total<=a['cap_mb']*1000000
        assert a['cap_hit']==int(total+2208>a['cap_mb']*1000000)
        n=a['decoded']
        assert 0<=n<=a['unique']<=65536 and (n%600==0 or n%600==136)
        assert n+a['decoding']+a['partial']==a['unique'] and a['partial']>=0
        assert a['complete']==int(n==65536)
        assert math.isclose(n*100/65536,a['decoded_pct'])
        assert math.isclose(n*2176*8/19.34e6,a['goodput_mbps'])
        assert math.isclose(n*217600/total,a['efficiency_pct'])
        assert a['ctrl_bytes']==48*a['probes']+32*(a['wire']+a['poll']+a['pc5'])
        assert a['topup']<=a['repair_tx'] and a['topup']<=a['parity_tx']
        assert a['last_tx_s']<22.5 and len(a['packet_sha256'])==64
    assert observed==expected,(stage,len(observed),len(expected))
    with tempfile.TemporaryDirectory() as tmp:
        out=Path(tmp)
        aggregate(data,out,methods)
        for name in ['summary.csv','deltas.csv','pairs.csv']:
            with (out/name).open() as af,(directory/name).open() as bf:
                for x,y in zip(csv.DictReader(af),csv.DictReader(bf),strict=True):
                    for k,v in x.items():
                        assert v==y[k] or math.isclose(float(v),float(y[k]),abs_tol=1e-9)
    return len(data)

if __name__=='__main__':
    assert __debug__
    total=sum(verify(k,methods) for k,methods in [('pilot',POLICIES),('plus',POLICIES),('parity',PARITY),('holdout',HOLDOUT)])
    shared=verify('pacing',PACE)
    a=[r for r in read_rows(HERE/'budget_results/holdout/runs.csv') if r['policy']=='JC8']
    b=[r for r in read_rows(HERE/'budget_results/pacing/runs.csv') if r['policy']=='JC8']
    assert a==b and len(b)==30
    total+=shared-len(b)
    print('Validated',total,'simulation records, matching and budget bounds.')

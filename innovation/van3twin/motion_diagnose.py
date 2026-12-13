"""Match every new data assignment by source frame and each 100 ms choice by tick."""
from motion_stats import *

def events(s,i,k):
    d=folder(s,i,k)
    with (d/'decisions.csv').open() as f:
        decisions=list(csv.DictReader(f))
    assigned=[]
    grants=[]
    with (d/'packets.csv').open() as f:
        for r in csv.DictReader(f):
            if r['event']!='WIRE_TX' or r['kind']!='5' or r['target']=='0':continue
            start,count=int(r['chunk']),int(r['bitmap'])
            assert start==len(assigned) and count>0 and r['dst']==r['target']
            assigned.extend([int(r['target'])]*count)
            grants.append((float(r['time_s']),count))
    assert len(decisions)==194 and 0<len(assigned)<=65536
    return decisions,assigned,grants

def diagnose(stage,destination=None):
    loc=OUT/stage
    with (loc/'runs.csv').open() as f:
        index={(int(r['run']),r['policy']):r for r in csv.DictReader(f)}
    rows=[]
    for i in range(111,141):
        s='variable' if stage=='confirm' else 'stress'
        a,b,g=events(s,i,'EKF')
        for k in ('FD','LS','T7'):
            x,y,h=events(s,i,k)
            common=min(len(b),len(y))
            diff=lambda key:sum(u[key]!=v[key] for u,v in zip(a,x))
            delta=lambda key:int(index[i,'EKF'][key])-int(index[i,k][key])
            rows.append(dict(run=i,control=k,site_diff=diff('site'),proposal_diff=diff('blocks'),
                poll_diff=diff('poll_bits'),common_assigned=common,site_diff_frames=sum(u!=v for u,v in zip(b,y)),
                ekf_assigned=len(b),control_assigned=len(y),ekf_grants=len(g),control_grants=len(h),
                ekf_last_grant=g[-1][0],control_last_grant=h[-1][0],
                repair_delta=delta('repair_tx'),source_delta=delta('source_tx'),
                partial_delta=delta('partial'),decoded_delta=delta('decoded')))
    audit.save((destination or loc)/'choices.csv',rows)
    for k in ('FD','LS','T7'):
        group=[r for r in rows if r['control']==k]
        print(stage,k,[(c,round(st.mean(r[c] for r in group),3)) for c in ('site_diff','poll_diff','proposal_diff','site_diff_frames','repair_delta','source_delta','partial_delta','decoded_delta')])
if __name__=='__main__':
    for stage in sys.argv[1:] or ('confirm','stress'):diagnose(stage)

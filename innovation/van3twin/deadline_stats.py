from deadline_run import sim,audit,PHASES,batch,BASES
import sys,statistics as st,csv
from collections import defaultdict
def read(loss,i,k,mb,brief):
    d=sim.directory(loss,i,k,mb,brief)
    rec=audit.measure(loss,i,mb,k)
    rows=list(csv.DictReader((d/'packets.csv').open()))
    reports={a['seq']:a for a in rows if a['event']=='PC5_RX' and a['kind']=='3'}
    commands=[a for a in rows if a['event']=='WIRE_TX' and int(a['target'])]
    repairs=defaultdict(list)
    new=0;four=0;wait=0
    for j,r in enumerate(commands):
        if r['kind']=='8':
            repairs[r['seq']].append(r)
            continue
        size=int(r['bitmap'])
        new+=1;four+=int(size==2400)
        if j+1<len(commands):
            wait+=float(commands[j+1]['time_s'])-float(r['time_s'])-(.012+size/600*612*.000243734286969)
    mode=next((int(s.split('=')[1]) for s in sim.P[k] if s.startswith('--deadlineMode=')),0)
    batch_calls=0
    if mode:
        for seq,group in repairs.items():
            rep=reports[seq];last=int(rep['chunk']);mask=int(rep['bitmap'])
            reported={(last&127)*600:(int(seq)>>3)&1023}
            for ix in range(2):
                gap=last>>(7+ix*10)&1023
                if gap:reported[(mask>>(7*ix)&127)*600]=gap
            assert len(set(r['chunk'] for r in group))==len(group)<=3
            assert sum(int(r['bitmap']) for r in group)<=320
            needs=[reported[int(r['chunk'])] for r in group]
            assert needs==sorted(needs)
            if mode & 2:assert all(int(a['bitmap'])<=b for a,b in zip(group,needs))
            batch_calls+=len(group)>1
    hashes={key:rec.pop(key) for key in ("packet_sha256","binary")}
    return dict(**rec,grants=new,short4=four,repair_ticks=len(repairs),multi=batch_calls,grant_slack=wait,**hashes)
def summarize(phase,partial=False):
    ids,methods=PHASES[phase]
    data=[read(*arg) for arg in batch(phase) if not partial or (sim.directory(*arg)/'manifest.json').exists()]
    for k in methods:
        a=[r for r in data if r['policy']==k]
        if a:print(k,len(a),*(round(st.mean(r[x] for r in a),3)for x in ['decoded_pct','topup','partial','last_tx_s','repair_ticks','multi','grant_slack','switch']),' '.join(str(r['decoded']//600) for r in a[:5]))
    if not partial:
        audit.aggregate(data,sim.HERE/'deadline_results'/phase,methods)
    return data
if __name__=='__main__':
    for stage in sys.argv[1:]:
        if stage!='partial':summarize(stage,'partial' in sys.argv)

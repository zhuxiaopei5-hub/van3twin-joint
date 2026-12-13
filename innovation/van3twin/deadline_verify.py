"""Offline verification of v1.2 CSV results. No external dependencies."""
import csv, hashlib, json, math, tempfile
from pathlib import Path
from deadline_run import sim, audit, PHASES, batch, BASES
from budget_verify import read_rows
from deadline_diagnose import OUT

def validate_phase(stage):
    loc=OUT/stage
    records=list(read_rows(loc/'runs.csv'))
    plan={(l,i,k,b) for l,i,k,b,_ in batch(stage)}
    assert len(records)==len(plan)
    assert {(x['loss_db'],x['run'],x['policy'],x['cap_mb']) for x in records}==plan
    assert len({x['binary'] for x in records})==1
    for r in records:
        decoded=r['decoded']
        assert 0<=decoded<=r['unique']<=65536
        assert r['unique']==decoded+r['partial']+r['decoding']
        assert decoded%600 in (0,136)
        assert r['complete']==int(decoded==65536)
        assert r['data_bytes']==2208*(r['source_tx']+r['parity_tx']+r['tail_tx'])<=r['cap_mb']*1000000
        assert r['cap_hit']==int(r['data_bytes']+2208>r['cap_mb']*1000000)
        assert r['last_tx_s']<22.5
        assert r['ctrl_bytes']==48*r['probes']+32*(r['wire']+r['poll']+r['pc5'])
        assert math.isclose(r['decoded_pct'],100*decoded/65536)
        assert math.isclose(r['goodput_mbps'],decoded*2176*8/19.34e6)
        assert math.isclose(r['efficiency_pct'],decoded*217600/r['data_bytes'])
        assert 0<=r['multi']<=r['repair_ticks']
        assert r['repair_tx']==r['topup']<=r['parity_tx']
        assert len(r['packet_sha256'])==64
    with tempfile.TemporaryDirectory() as tmp:
        audit.aggregate(records,Path(tmp),PHASES[stage][1])
        for filename in ('pairs.csv','summary.csv','deltas.csv'):
            with open(Path(tmp)/filename) as a, open(loc/filename) as b:
                for x,y in zip(csv.DictReader(a),csv.DictReader(b),strict=True):
                    assert x.keys()==y.keys()
                    for f,v in x.items():assert v==y[f] or math.isclose(float(v),float(y[f]),abs_tol=1e-8)
    return records

def timing(name):
    with open(OUT/name) as f:rows=list(csv.DictReader(f))
    for x in rows:
        total=sum(float(x[k]) for k in ('first_ms','nominal_ms','extra_wait_ms','repair_ms','after_last_ms'))
        assert abs(total-float(x['last_tx_ms']))<1e-5
    return len(rows)

if __name__=='__main__':
    assert __debug__
    records=[r for s in PHASES for r in validate_phase(s)]
    assert len({r['binary'] for r in records})==1
    assert timing('baseline_timing.csv')==90 and timing('confirm_timing.csv')==210
    print('Verified',len(records),'runs, all paired differences and 300 timing decompositions')

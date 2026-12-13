"""Paired v1.2 experiments. Keep v1.1 runs in a separate directory."""
import os
from pathlib import Path
os.environ['BUDGET_ROOT']=os.getenv('DEADLINE_ROOT',str(Path(__file__).resolve().parent/'deadline_raw'))
import budget_run as sim
import budget_analyze as audit
import concurrent.futures as cf
import json,sys
from itertools import product

BASES=('JC8','D8','R8')
for j in range(1,8):
    sim.P['T'+str(j)]=sim.P['JC8']+['--deadlineMode='+str(j)]
for b in ('D','R'):
    sim.P[b+'7new']=sim.P[b+'8']+['--deadlineMode=7']
PHASES={'pilot':(range(51,56),BASES+('T1','T2','T3','T4','T7'))}
PHASES['confirm']=(range(56,86),BASES+('T1','D7new','R7new','T7'))
PHASES['stress']=(range(86,91),BASES+('T1','T7'))
STRESS=((0,150),(12,150),(8,90),(8,170))
def gate():
    rows=list(audit.csv.DictReader((sim.HERE/'deadline_results/pilot/summary.csv').open()))
    group={r['policy']:r for r in rows}
    assert all(int(r['n'])==5 for r in rows) and set(group)==set(PHASES['pilot'][1])
    for method in BASES:
        assert float(group['T7']['decoded_pct'])>float(group[method]['decoded_pct'])
        assert int(group['T7']['completed'])>=int(group[method]['completed'])
    assert all(row['binary']==sim.sha(sim.EXE) for row in audit.csv.DictReader((sim.HERE/'deadline_results/pilot/runs.csv').open()))
def batch(stage):
    ids,methods=PHASES[stage]
    conditions=STRESS if stage=='stress' else [(8,150)]
    return [(loss,i,k,mb,True) for (loss,mb),i,k in product(conditions,ids,methods)]

def launch(plan):
    with cf.ThreadPoolExecutor(int(os.getenv('DEADLINE_WORKERS',8))) as pool:
        list(pool.map(sim.run,plan))

def regression():
    cases=[(8,21,k,150,True) for k in BASES]
    launch(cases)
    import csv
    refs=list(csv.DictReader((sim.HERE/'budget_results/holdout/runs.csv').open()))
    for item in cases:
        old=next(x for x in refs if x['policy']==item[2] and x['run']=='21')
        assert sim.sha(sim.directory(*item)/'packets.csv')==old['packet_sha256']
    print('All three v1.1 packet hashes match',flush=True)

if __name__=='__main__':
    assert __debug__
    build=json.loads(sim.EXE.with_suffix('.json').read_text())
    assert sim.sha(sim.EXE)==build['binary'] and all(sim.sha(sim.HERE/k)==v for k,v in build['src'].items())
    assert all(sim.sha(sim.HERE/'input'/k)==v for k,v in json.loads((sim.HERE/'additional.json').read_text())['inputs'].items())
    regression()
    for phase in sys.argv[1:] or ['pilot']:
        if phase in ('confirm','stress'):gate()
        launch(batch(phase))

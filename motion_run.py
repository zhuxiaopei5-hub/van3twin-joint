"""Live ns-3 jobs, paired motion inputs and shared controls for identical worlds."""
import os,sys,time,concurrent.futures as cf,subprocess
from motion_inputs import *
from deadline_run import sim
SCENES=('variable','nominal','double','delay','block','slow')
METHODS=('D8','R8','T7','IDEAL','FD','LS','EKF')
def plan(stage):
    if stage=='pilot':return [(s,i,k) for s in SCENES for i in range(101,106) for k in METHODS]
    if stage in ('confirm','stress'):return [('stress' if stage=='stress' else 'variable',i,k) for i in range(111,141) for k in ('FD','LS','EKF','T7')]
    raise ValueError(stage)
def physical(scene,k):
    if scene in ('double','delay') and k in ('D8','R8','T7','IDEAL'):return 'nominal'
    return scene
def folder(scene,i,k):return RAW/'runs'/physical(scene,k)/str(i)/k
def run(job):
    scene,i,k=job;d=folder(*job)
    world=scene_dir(scene)
    key=k if k in ('D8','R8','T7') else 'T7'
    loss=12 if scene=='stress' else 8
    args=['--totalFrames=65536',f'--run={i}',f'--extraLossDb={loss}','--dataBudgetBytes=150000000','--brief=1',*sim.P[key]]
    trace=estimate_file(scene,i,k) if k!=key else None
    meta=dict(args=args,binary=digest(sim.EXE),motion=digest(trace) if trace else None,
              world=[digest(world/f) for f in ('mobility.csv','channels.csv')])
    manifest=d/'manifest.json'
    if manifest.exists():
        old=json.loads(manifest.read_text());assert all(old[j]==meta[j] for j in meta),d
        return
    d.parent.mkdir(parents=True,exist_ok=True)
    cmd=[str(sim.EXE),'--input='+str(world),'--output='+str(d),*args]
    if trace:cmd.append('--motionFile='+str(trace))
    with open(d.parent/(k+'.log'),'w') as f:
        subprocess.run(cmd,cwd=d.parent,env=dict(os.environ,LD_LIBRARY_PATH=sim.LIBS),stdout=f,stderr=f,check=True)
    used=sim.validate(d,loss,i,k,150,True)
    meta['packets']=digest(d/'packets.csv')
    if trace:
        with open(d/'motion-used.csv') as f,open(trace) as t:
            usedrows=list(csv.reader(f))[1:];est=list(csv.reader(t))
            assert len(usedrows)==len(est)==194
            for j,(r,q) in enumerate(zip(usedrows,est)):
                assert int(r[0])==j and float(r[1])==float(q[0]) and r[2:]==q
                assert float(q[2])<=float(q[1])<=float(q[0])
    manifest.write_text(json.dumps(meta,indent=1))
    print(*job,used,flush=True)
def regression():
    run(('nominal',56,'T7'))
    ref=next(r for r in csv.DictReader(open(H/'deadline_results/confirm/runs.csv')) if r['policy']=='T7' and r['run']=='56')
    assert ref['packet_sha256']==digest(folder('nominal',56,'T7')/'packets.csv')
    print('v1.2 T7 packet hash identical',flush=True)
if __name__=='__main__':
    assert __debug__
    build=json.loads((H/'enhanced.json').read_text())
    assert digest(sim.EXE)==build['binary'] and all(digest(H/k)==v for k,v in build['src'].items())
    regression()
    for stage in sys.argv[1:] or ['pilot']:
        tasks=[j for j in plan(stage) if physical(j[0],j[2])==j[0]]
        if stage in ('confirm','stress'):
            loc=H/'motion_results/pilot'
            flag=json.loads((loc/'verified.json').read_text())
            assert flag['binary']==digest(sim.EXE) and flag['runs']==digest(loc/'runs.csv') and flag['n']==210
        with cf.ThreadPoolExecutor(int(os.getenv('MOTION_WORKERS',10))) as pool:list(pool.map(run,tasks))
        print(stage,len(tasks),'simulations',flush=True)

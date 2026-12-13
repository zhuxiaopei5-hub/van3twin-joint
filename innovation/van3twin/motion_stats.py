"""Per-run causal estimation and transport metrics. Truth used only for scoring."""
from motion_run import *
from deadline_run import audit
from collections import defaultdict

OUT=H/'motion_results'
def estimates(scene,i,k):
    if k in ('D8','R8','T7'):
        for j in range(194):
            t=round(3.16+.1*j,8);u=round(t-.06,8)
            x,_=trajectory(scene,u);prev,_=trajectory(scene,u-.1)
            yield t,u,u,x,-1.75,(x-prev)*10,0.
    else:
        with open(estimate_file(scene,i,k)) as f:
            for row in csv.reader(f):yield tuple(map(float,row))
def errors(scene,i,k):
    obs=list(estimates(scene,i,k));assert len(obs)==194
    sq=[[],[],[]];vel=[];age=[]
    a=table(scene,i)
    labels=[];stable=[];imm=[]
    for index,(t,ready,ref,x,y,u,v) in enumerate(obs):
        assert abs(t-3.16-index*.1)<1e-8 and ref<=ready<=t+1e-10
        age.append(t-ref)
        vel.append((u-trajectory(scene,t)[1])**2+v*v)
        for h,out in zip((0,.5,1),sq):
            if t+h>22.5:continue
            dt=t+h-ref
            out.append((x+dt*u-trajectory(scene,t+h)[0])**2+(y+dt*v+1.75)**2)
        if k=='EKF':
            block=a[round((ref-.001875)/.02)-1]
            assert abs(block[0]+(.2 if scene=='delay' else 0)-ready)<1e-7
            assert list(block[4:8])==[x,y,u,v]
            stable.append(block[14])
            if block[14]:labels.append(int(block[11]==max(block[11:14])))
            imm.append(int(block[8]==max(block[8:11])))
    rmse=lambda vals:math.sqrt(st.mean(vals))
    return dict(pos_m=rmse(sq[0]),look05_m=rmse(sq[1]),look1_m=rmse(sq[2]),speed_rmse=rmse(vel),age_ms=1000*st.mean(age),
        ready_ticks=sum(stable),straight_ticks=sum(labels),imm_straight_ticks=sum(imm))
def row(scene,i,k):
    d=folder(scene,i,k)
    meta=json.loads((d/'manifest.json').read_text())
    assert meta['world']==[digest(scene_dir(scene)/f) for f in ('mobility.csv','channels.csv')]
    if k not in ('T7','D8','R8'):
        assert meta['motion']==digest(estimate_file(scene,i,k))
    audit.directory=lambda *args:d
    m=audit.measure(12 if scene=='stress' else 8,i,150,k)
    done=[float(r['time_s']) for r in csv.DictReader(open(d/'packets.csv')) if r['event']=='OBJECT_COMPLETE' and float(r['time_s'])<=22.5]
    assert len(done)==m['complete']
    m['deadline_margin_s']=22.5-done[0] if done else 0.
    decisions=list(csv.DictReader(open(d/'decisions.csv')))
    assert len(decisions)==194
    for x,obs in zip(decisions,estimates(scene,i,k)):
        assert abs(float(x['pose_time'])-obs[2])<.00011 and abs(float(x['vx'])-obs[5])<.001
    opts=[int(x['site']) for x in decisions]
    changes=sum(p!=q for p,q in zip(opts,opts[1:]))
    return dict(scene=scene,physical=physical(scene,k),**m,**errors(scene,i,k),recommend_changes=changes)
def summarize(data,stage,root):
    root.mkdir(exist_ok=True,parents=True)
    audit.save(root/'runs.csv',data)
    groups=defaultdict(list);cell=defaultdict(dict)
    for r in data:
        groups[r['scene'],r['policy']].append(r)
        cell[r['scene'],r['run']][r['policy']]=r
    agg=[];pairs=[];delta=[]
    fields=['decoded_pct','goodput_mbps','efficiency_pct','switch','probes','ctrl_bytes','data_bytes','look1_m','pos_m','speed_rmse','partial','recommend_changes']
    for (scene,k),sub in groups.items():
        a=dict(scene=scene,policy=k,n=len(sub),completed=sum(q['complete'] for q in sub))
        for key in sub[0]:
            if key not in ('run','scene','physical','policy','binary','packet_sha256'):
                a[key]=st.mean(q[key] for q in sub)
        agg.append(a)
        if k=='EKF':continue
        diff=[]
        for q in sub:
            z=cell[scene,q['run']]['EKF']
            assert z['binary']==q['binary']
            v={c:z[c]-q[c] for c in fields}
            diff.append(v);delta.append(dict(scene=scene,run=q['run'],control=k,**v))
        n=len(sub);vals=[v['decoded_pct'] for v in diff]
        ci={5:2.776445105,30:2.045229642}[n]*st.stdev(vals)/math.sqrt(n)
        pairs.append(dict(scene=scene,control=k,n=n,wins=sum(v>0 for v in vals),ties=vals.count(0),losses=sum(v<0 for v in vals),
          low95=st.mean(vals)-ci,high95=st.mean(vals)+ci,**{c:st.mean(v[c] for v in diff) for c in fields}))
    audit.save(root/'summary.csv',agg);audit.save(root/'deltas.csv',delta);audit.save(root/'pairs.csv',pairs)
    return agg
def process(stage):
    data=[row(*job) for job in plan(stage)]
    folder_out=OUT/stage
    agg=summarize(data,stage,folder_out)
    print('verified',stage,len(data),'records from',len(set((x['physical'],x['run'],x['policy']) for x in data)),'runs')
    for scene in sorted({x['scene'] for x in agg}):
        print(scene,' '.join('%s %.3f/%.3f'%(x['policy'],x['look1_m'],x['decoded_pct']) for x in agg if x['scene']==scene))
    if stage=='pilot':
        scores={x['policy']:x['look1_m'] for x in agg if x['scene']=='variable'}
        assert scores['EKF']<scores['FD']
    (folder_out/'verified.json').write_text(json.dumps(dict(binary=digest(sim.EXE),runs=digest(folder_out/'runs.csv'),n=len(data)),indent=2))
if __name__=='__main__':
    for stage in sys.argv[1:] or ['pilot']:process(stage)

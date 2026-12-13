"""Offline audit. Raw ns-3 traces are verified separately by motion_stats.py."""
from motion_stats import *
import tempfile

def read(path):
    with path.open() as f:
        for r in csv.DictReader(f):
            for k,v in r.items():
                if k not in ('scene','physical','policy','control','binary','packet_sha256'):
                    r[k]=float(v) if any(s in v for s in '.eE') else int(v)
            yield r

def radar_manifest():
    for profile in ('variable','nominal','double','slow'):
        ids=list(range(101,106))
        if profile=='variable':ids.extend(range(111,141))
        for i in ids:
            p=RAW/'radar'/profile
            zfile=p/f'{i}_z.csv'
            with zfile.open() as f:
                z=[list(map(float,r)) for r in csv.reader(f)]
            assert len(z)==4497 and z[0][0]==0
            for j,row0 in enumerate(table(profile,i),1):
                obs=z[4*j-3:4*j+1]
                assert all(abs(v[0]-j*.02-.00125*k)<1e-8 for k,v in enumerate(obs))
                assert abs(row0[0]-obs[-1][0])<1e-8 and abs(row0[1]-st.mean(v[0] for v in obs))<1e-8
                assert row0[16]==j and abs(row0[15]-obs[0][0])<1e-8
                for c,(g,fun) in enumerate(((-4,math.cos),(4.65,math.sin))):
                    xy=g+st.mean(v[3]*math.cos(v[2])*fun(v[1]) for v in obs)
                    assert abs(row0[c+2]-xy)<1e-8
                for c in (8,11):
                    assert abs(sum(row0[c:c+3])-1)<1e-8 and min(row0[c:c+3])>=0
            yield dict(profile=profile,run=i,z_sha256=digest(zfile),state_sha256=digest(p/f'{i}.csv'))

def verify(stage,radar,evidence=False):
    loc=OUT/stage
    flag=json.loads((loc/'verified.json').read_text())
    assert flag['runs']==digest(loc/'runs.csv')
    rows=list(read(loc/'runs.csv'))
    assert [(r['scene'],r['run'],r['policy']) for r in rows]==plan(stage)
    assert len(rows)==flag['n']
    unique={}
    for r in rows:
        s,i,k=r['scene'],r['run'],r['policy']
        key=physical(s,k),i,k
        assert key[0]==r['physical'] and flag['binary']==r['binary']
        assert r['loss_db']==(12 if s=='stress' else 8) and r['cap_mb']==150
        assert unique.setdefault(key,r['packet_sha256'])==r['packet_sha256']
        n=r['decoded']
        assert 0<=n<=r['unique']<=65536 and n%600 in (0,136)
        assert r['unique']==n+r['partial']+r['decoding']
        assert r['complete']==int(n==65536)
        assert 0<=r['deadline_margin_s']<=19.34*r['complete']
        assert r['data_bytes']==2208*(r['source_tx']+r['parity_tx']+r['tail_tx'])<=150000000
        assert r['cap_hit']==int(r['data_bytes']+2208>150000000)
        assert r['last_tx_s']<22.5 and r['probes']==10+r['poll']
        assert r['ctrl_bytes']==48*r['probes']+32*(r['wire']+r['poll']+r['pc5'])
        assert math.isclose(r['decoded_pct'],100*n/65536)
        assert math.isclose(r['goodput_mbps'],n*2176*8/19.34e6)
        assert math.isclose(r['efficiency_pct'],n*217600/r['data_bytes'])
        assert r['repair_tx']==r['topup']<=r['parity_tx']
        if radar:
            for field,v in errors(s,i,k).items():assert math.isclose(r[field],v,abs_tol=1e-9)
    with tempfile.TemporaryDirectory() as t:
        if evidence:
            from motion_diagnose import diagnose
            for r in rows:
                job=r['scene'],r['run'],r['policy']
                replay=row(*job)
                for key,value in r.items():
                    assert replay[key]==value or math.isclose(replay[key],value,abs_tol=1e-9), (job,key)
                if job[2] in ('FD','LS','EKF','IDEAL'):
                    with open(folder(*job)/'motion-used.csv') as f,open(estimate_file(*job)) as e:
                        used=csv.reader(f)
                        next(used)
                        for j,(a,b) in enumerate(zip(used,csv.reader(e),strict=True)):
                            assert int(a[0])==j and float(a[1])==float(b[0]) and a[2:]==b
            if stage!='pilot':
                diagnose(stage,Path(t))
                assert digest(Path(t)/'choices.csv')==digest(loc/'choices.csv')
        summarize(rows,stage,Path(t))
        for name in ('pairs.csv','summary.csv','deltas.csv'):
            with open(Path(t)/name) as a, open(loc/name) as b:
                for x,y in zip(csv.DictReader(a),csv.DictReader(b),strict=True):
                    assert x.keys()==y.keys()
                    for f,v in x.items():assert v==y[f] or math.isclose(float(v),float(y[f]),abs_tol=1e-9)
    print(stage,len(rows),'rows,',len(unique),'simulations OK')
    return flag['binary']

if __name__=='__main__':
    if not __debug__:raise RuntimeError('Run without -O')
    radar=(RAW/'radar').is_dir()
    if radar:
        with (OUT/'observations.csv').open() as f:
            assert list(csv.DictReader(f))==[{**r,'run':str(r['run'])} for r in radar_manifest()]
        print('50 radar traces verified')
        # Regenerate inputs in a temporary directory, independent of cached estimates.
        import motion_inputs as mi
        with tempfile.TemporaryDirectory() as t:
            original=mi.RAW
            (Path(t)/'radar').symlink_to(original/'radar',target_is_directory=True)
            mi.RAW=Path(t)
            for scene,i in sorted({(s,i) for stg in ('pilot','confirm') for s,i,k in plan(stg)}):
                generate(scene,i)
            import motion_run as mr
            archive=H/'motion_evidence'
            evidence=archive.is_dir() or (original/'runs').is_dir()
            if evidence:
                if archive.is_dir():mr.RAW=archive
                for scenario in ('variable','block','slow'):mi.prepare_world(scenario)
                ref=next(r for r in csv.DictReader(open(H/'deadline_results/confirm/runs.csv')) if r['policy']=='T7' and r['run']=='56')
                assert ref['packet_sha256']==digest(folder('nominal',56,'T7')/'packets.csv')
                print('v1.2 regression and event log audit enabled')
            assert len({verify(stage,True,evidence) for stage in ('pilot','confirm','stress')})==1
            mi.RAW=original
    else:
        print('No radar inputs, checking published tables only')
        assert len({verify(stage,False) for stage in ('pilot','confirm','stress')})==1

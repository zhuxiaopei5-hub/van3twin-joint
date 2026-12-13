#!/usr/bin/env python3
"""Verify source pins, physical pairing, resource accounting and saved evidence."""
import argparse,csv,hashlib,json
from pathlib import Path

parser=argparse.ArgumentParser();parser.add_argument('run_id');parser.add_argument('--phase',default='pilot',choices=['pilot','full']);args=parser.parse_args()
root=Path(__file__).resolve().parent.parent;out=root/'experiments'/args.phase/args.run_id
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
summary=json.loads((out/'summary.json').read_text());assert summary['complete']
rev=summary['sourceRevision']
for row in rev['files']:assert sha(root/row['path'])==row['sha256'],row['path']
rows=[];world_hashes={};groups={}
for path in sorted(out.glob('*/per_scene_metrics.csv')):
    assert json.loads((path.parent/'revision.json').read_text())==rev
    for row in csv.DictReader(path.open()):
        key=tuple(row[k] for k in ['dataset','regime','route','seed']);groups.setdefault(key,[]).append(row)
        world=path.parent/f"world_{row['regime']}_route{row['route']}_seed{row['seed']}.mat"
        if world not in world_hashes:world_hashes[world]=sha(world)
        assert world_hashes[world]==row['sceneHash'],world
        bits=lambda k:float(row[k])
        assert abs(bits('scheduledBits')-sum(bits(k) for k in ['deliveredBits','crcLostBits','handoverLostBits','probeLostBits']))<1
        assert bits('reservedProbeBits')<=.001*bits('scheduledBits')+1
        assert bits('probeLostBits')<=bits('reservedProbeBits')+1
        rows.append(row)
for key,rs in groups.items():assert {r['method'] for r in rs}==set(summary['methods']) and len(rs)==len(summary['methods']),key
assert len(rows)==summary['rows'] and len(groups)==summary['physicalWorlds']
# Independent module analysis keeps fixed protocol latency; primary gate is untouched.
controlled=root/'experiments/controlled'/args.run_id
if args.phase=='pilot' and (controlled/'summary.json').exists():
    cs=json.loads((controlled/'summary.json').read_text());assert cs['rows']==216 and cs['physicalWorlds']==72
    cr=[]
    primary={tuple(x[k] for k in ['dataset','regime','route','seed']):x for x in rows if x['method']=='DIST'}
    for p in sorted(controlled.glob('*/per_scene_metrics.csv')):
        protocol=json.loads((p.parent/'protocol.json').read_text());assert protocol['sourceRevision']==rev
        assert protocol['enforceMeasuredDeadline'] is False
        assert protocol['runnerSha256']==sha(root/'tools/run_controlled_ablations.m')
        for x in csv.DictReader(p.open()):
            k=tuple(x[v] for v in ['dataset','regime','route','seed']);assert x['sceneHash']==primary[k]['sceneHash']
            assert float(x['probeResourceFraction'])<=.001+1e-10
            assert abs(float(x['scheduledBits'])-sum(float(x[v]) for v in ['deliveredBits','crcLostBits','handoverLostBits','probeLostBits']))<1
            trace=p.parent/f"trace_{x['regime']}_route{x['route']}_seed{x['seed']}_{x['method']}.mat";assert trace.is_file()
            cr.append(x)
    assert len(cr)==216 and len({tuple(x[k] for k in ['dataset','regime','route','seed','method']) for x in cr})==216
    for m in ['VALUE','NO_EVIDENCE','NO_QUERY_VALUE']:assert sum(x['method']==m for x in cr)==72
    audit=list(csv.DictReader((out/'decision_audit.csv').open()));assert len(audit)==216
    assert len({(x['dataset'],x['method'],x['trace']) for x in audit})==216
# Check the unpacked, pinned reference without an external release directory.
reference_root=(root/'reference/lbs_handover').resolve().parent
manifest=reference_root/'SHA256SUMS'
assert sha(manifest)=='096ca5b19b7e8552cb347c8208ec91a6dbb2f164b2f192a136cb87edc98eb11f'
for record in manifest.read_text().splitlines():
    digest,name=record.split('  ',1)
    assert sha(reference_root/name)==digest,name
validation=json.loads((root/'experiments/calibration/validation.json').read_text());assert validation['passed']
model=root/'experiments/calibration/link_model.json'
if model.exists():
    m=json.loads(model.read_text());assert sha(root/'experiments/calibration/link_observations.csv')==m['observationSha256']
print(json.dumps({'sourceFiles':len(rev['files']),'referenceFiles':155,'methodRows':len(rows),'pairedWorlds':len(groups),'validation':validation,'performanceGatePassed':summary['passed'],'status':'verified'},ensure_ascii=False))

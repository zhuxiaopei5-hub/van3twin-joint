"""Compile and run the isolated experiment with the existing local SDK."""
from pathlib import Path
import json, os, sys, subprocess, time
from build_network import build_target, digest, ROOT
target=ROOT/'src'
if '--build' in sys.argv: build_target(target)
report=json.loads((target/'build-report.json').read_text())
for k,v in report['source_sha256'].items(): assert digest(target/k)==v, 'Rebuild changed sources'
assert digest(report['binary'])==report['binary_sha256']
inputs=ROOT/'inputs'
cfg=json.loads((inputs/'input-config.json').read_text())
for name in ['channels','mobility']: assert digest(inputs/(name+'.csv'))==cfg[name+'_sha256']
out=ROOT/sys.argv[1]
assert not out.exists(), 'Choose a fresh output folder'
cmd=[report['binary'],'--input='+str(inputs),'--output='+str(out),'--stations='+str(ROOT/'reference/stations.txt')]
start=time.monotonic()
p=subprocess.run(cmd,cwd=target/'build',capture_output=True,text=True,env=dict(os.environ,LD_LIBRARY_PATH=report['runtime_library_path']))
print(p.stdout,p.stderr[-1800:])
if out.exists():
    (out/'run.json').write_text(json.dumps(dict(cmd=cmd,returncode=p.returncode,wall_s=time.monotonic()-start,build=report['binary_sha256'],source=report['source_sha256'],stations=digest(ROOT/'reference/stations.txt'),input=cfg),indent=2))
    (out/'stdout.log').write_text(p.stdout)
    (out/'stderr.log').write_text(p.stderr)
sys.exit(p.returncode)

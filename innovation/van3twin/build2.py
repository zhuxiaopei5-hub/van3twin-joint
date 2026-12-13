from paths import *
import subprocess,os,json,hashlib
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
a=dict(protected_before_sha256=json.loads((HERE/'reference-libraries.json').read_text()));libs=NS/'build/lib'
args=['g++','-std=gnu++17','-O2','-DNDEBUG','-DNS3_BUILD_PROFILE_OPTIMIZED','-DHAVE_GSL','-DHAVE_LIBXML2','-DHAVE_SQLITE3','-Iinclude','-I'+str(U/'include/libxml2'),'-I'+str(U/'include/opencv4'),'-idirafter',str(U/'include'),'-include','cstdint','-include','limits','-include','algorithm','rescue.cc','-o','enhanced','-Wl,-rpath-link,'+LIBS,'-Wl,--no-as-needed']+[str(libs/k) for k in sorted(set(Path(z).name for z in a['protected_before_sha256'] if 'libns3-dev-' in z and z.endswith('.so')))]
with open('enhanced.log','w') as log:r=subprocess.run(args,stdout=log,stderr=log)
if r.returncode:print(Path('enhanced.log').read_text()[:2400]);exit(1)
src=[*HERE.glob('*.inc'),*HERE.glob('*.cc'),*HERE.glob('*.h')]
Path('enhanced.json').write_text(json.dumps(dict(args=args,src={f.name:sha(f) for f in src},binary=sha(Path('enhanced')),libraries={p.name:sha(p) for p in libs.glob('*.so')}),indent=2))

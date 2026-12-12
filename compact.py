# Compress only the two large auxiliary PHY traces created here. Validate roundtrip.
from paths import HERE
import subprocess,concurrent.futures,hashlib
def shrink(src):
 if not src.is_file():return
 target=src.with_suffix('.csv.zst')
 if target.exists():return
 subprocess.run(['zstd','-q','-1',str(src),'-o',str(target)],check=True)
 raw=subprocess.check_output(['zstd','-dc',str(target)])
 if raw==src.read_bytes():src.unlink()
 else:raise ValueError(target)
if __name__=='__main__':
 paths=[m.parent/f for sub in ['runs','extra','ablation'] for m in (HERE/sub).glob('*/*/*/meta.json') for f in ['channel-applied.csv','wifi-phy.csv']]
 with concurrent.futures.ThreadPoolExecutor(2) as pool:list(pool.map(shrink,paths))
 print(len(paths))

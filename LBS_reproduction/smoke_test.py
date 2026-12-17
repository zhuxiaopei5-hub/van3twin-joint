"""Rebuild one formal seed per stage in an isolated copy. Requires MATLAB on PATH."""
import concurrent.futures
from pathlib import Path
import shutil
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parent
# w=1 is R1. The timing study adds an identity replay for this seed in its check stage.
CASES = {
    'alignment': ("tests_local; run_cases('final',1,120)", ['final/s961101.csv']),
    'prob_counter': ("tests; batch_ptc('final',1,120)", ['final/s972101.csv']),
    'link_validation': ("evaluate('final',1,120); addpath('diagnostics'); replay(1,120)",
                        ['final/s983101.csv', 'split/s983101.csv']),
    'timing_analysis': ("collect(1,120,'check'); crosscheck", ['raw/s983101.csv', 'raw/s983101.bin']),
}


def replay(name):
    command, outputs = CASES[name]
    with tempfile.TemporaryDirectory() as temp:
        dest = Path(temp)
        for folder in ['lbs_handover', 'reports', name]:
            def skip(src, files):
                return [f for f in files if f == '__pycache__' or
                        Path(src)/f in [ROOT/name/x for x in outputs]]
            shutil.copytree(ROOT/folder, dest/folder, ignore=skip)
        if name == 'timing_analysis':
            shutil.copytree(ROOT/'link_validation', dest/'link_validation')
        shutil.copyfile(ROOT/'SHA256SUMS', dest/'SHA256SUMS')
        subprocess.run(['matlab','-singleCompThread','-nojvm','-nodisplay','-batch',command],
                       cwd=dest/name, check=True)
        for f in outputs:
            if (dest/name/f).read_bytes() != (ROOT/name/f).read_bytes():
                raise ValueError(f'{name}/{f} differs from the archived bytes')
        print(name, 'OK', *outputs, flush=True)


if __name__ == '__main__':
    with concurrent.futures.ThreadPoolExecutor(max_workers=2) as pool:
        list(pool.map(replay, CASES))

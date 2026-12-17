"""Re-run one historical MATLAB experiment in a new directory, leaving Git data untouched."""
import argparse
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parent
STAGES = ('alignment','prob_counter','link_validation','timing_analysis')


def main():
    args = argparse.ArgumentParser(description=__doc__)
    args.add_argument('stage', choices=STAGES)
    args.add_argument('--workers', type=int, default=2)
    opts = args.parse_args()
    if opts.workers < 1 or not __debug__ or os.getenv('PYTHONOPTIMIZE'):
        args.error('Use at least one worker and enable Python assertions')
    stage = opts.stage
    n = str(opts.workers)
    env = dict(os.environ, PY=sys.executable, OPENBLAS_NUM_THREADS='1', PYTHONDONTWRITEBYTECODE='1')
    for manifest in ['SHA256SUMS','reports/experiments.sha256']:
        subprocess.run(['sha256sum','--quiet','-c',manifest], cwd=ROOT, check=True)
    work = Path(tempfile.mkdtemp(prefix='lbs-repeat-'))/'LBS_reproduction'
    print('New run:', work/stage, flush=True)
    def skip(folder, files):
        if Path(folder) == ROOT/stage:
            return ['logs','dev','final','pilot','split','audit','raw','output','verified.lock',
                    'raw.sha256','split.sha256','gate.lock','tmp']
        if Path(folder) == ROOT/stage/'diagnosis':
            return [f for f in files if f.endswith('.csv')]
        return ['__pycache__']
    shutil.copytree(ROOT, work, ignore=skip)
    d = work/stage
    for sub in ['output','logs','dev','final','pilot','split','audit','raw']:
        (d/sub).mkdir(exist_ok=True)
    def run(*command):
        subprocess.run(command, cwd=d, env=env, check=True)
    def py(*command):
        run(sys.executable, *command)
    def matlab(code):
        run('matlab','-singleCompThread','-nojvm','-nodisplay','-batch',code)
    if stage == 'timing_analysis':
        run('bash','run.sh','check',n)
        py('optimize.py','check')
        run('bash','run.sh','full',n)
        run('bash','verify.sh')
        import csv
        with (d/'output/oracle.csv').open() as f, (d/'output/crosscheck_plan.csv').open('w') as g:
            rows = csv.DictReader(f)
            w = csv.DictWriter(g, fieldnames=rows.fieldnames)
            w.writeheader()
            w.writerows(x for x in rows if int(x['seed']) % 100 == 1)
        matlab('crosscheck')
        return
    if stage == 'link_validation':
        matlab('inspect_link; inspect_phase')
        py('geometry.py')
        py('phasecheck.py')
        run('bash','workers.sh','pilot',n)
    run('bash','workers.sh','dev',n)
    py(dict(zip(STAGES[:3],['gate.py','recheck.py','devgate.py']))[stage])
    run('bash','workers.sh','final',n)
    py('analyze.py')
    if stage == 'alignment':
        matlab("addpath('diagnosis'); trace_limits")
        py('diagnosis/check.py')
    if stage == 'prob_counter':
        for part in ('dev','final'):
            py('audit.py',part)
        py('losses.py')
        py('findings.py')
    if stage == 'link_validation':
        run('bash','replay.sh',n)
        matlab("addpath('diagnostics'); examples")
        py('split_check.py')
    if env.get('LBS_PAPER_DIR'):
        py('report.py')


if __name__ == '__main__':
    main()

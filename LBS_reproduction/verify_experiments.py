"""Recompute all four published comparisons in a temporary copy, without MATLAB."""
import csv
import math
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

from pypdf import PdfReader

ROOT = Path(__file__).resolve().parent
STAGES = ('alignment', 'prob_counter', 'link_validation', 'timing_analysis')
ENV = dict(os.environ, PY=sys.executable, OPENBLAS_NUM_THREADS='1', PYTHONDONTWRITEBYTECODE='1')
CHECKS = (
    ['gate.py', 'analyze.py', 'diagnosis/check.py'],
    ['recheck.py', 'audit.py dev', 'audit.py final', 'analyze.py', 'losses.py', 'validate.py'],
    ['geometry.py', 'phasecheck.py', 'devgate.py', 'analyze.py', 'split_check.py'],
    ['optimize.py check', 'verify.sh'],
)


def read(p):
    with p.open(newline='') as stream:
        return list(csv.DictReader(stream))


def compare(a, b):
    if a.read_bytes() == b.read_bytes():
        return
    x, y = read(a), read(b)
    assert len(x) == len(y) and x, b
    for i, (old, new) in enumerate(zip(x, y)):
        assert old.keys() == new.keys()
        for k, v in old.items():
            if v != new[k]:
                assert math.isclose(float(v), float(new[k]), rel_tol=1e-10, abs_tol=1e-10), (a,i,k,v,new[k])


def check_hashes(folder, filename):
    subprocess.run(['sha256sum','--quiet','-c',filename], cwd=folder, check=True)


def verify(base):
    check_hashes(base, 'SHA256SUMS')
    check_hashes(base, 'reports/experiments.sha256')
    paper = base/'lbs_handover/assets/paper_reference'
    prior = set()
    for i, name in enumerate(STAGES):
        d = base/name
        print('Recomputing', name, flush=True)
        for lock in ('verified.lock','design.sha256','raw.sha256','split.sha256','gate.lock'):
            if (d/lock).is_file():
                check_hashes(d, lock)
        if i < 3:
            for filename in ('paper_targets.csv','provenance.json'):
                assert (d/'paper'/filename).read_bytes() == (paper/filename).read_bytes()
            pdf, = (d/'output/pdf').glob('*.pdf')
            assert len(PdfReader(pdf).pages) == (10,12,14)[i]
        # Force recreation of output tables. Keep only the plans and locked pilot data.
        tables = sorted((ROOT/name/'output').glob('*.csv'))
        for archived in tables:
            if archived.name not in ('check.csv','crosscheck_plan.csv'):
                (d/'output'/archived.name).unlink()
        for cmd in CHECKS[i]:
            exe = 'bash' if cmd.endswith('.sh') else sys.executable
            result = subprocess.run([exe, *cmd.split()], cwd=d, env=ENV, stdout=subprocess.PIPE,
                                    stderr=subprocess.STDOUT, text=True)
            if result.returncode:
                print(result.stdout)
                result.check_returncode()
        for archived in tables:
            compare(archived, d/'output'/archived.name)
        if i < 3:
            runs = read(d/'output/runs.csv')
            prefix = [961000,972000,983000][i]
            seeds = {prefix+100*r+j for r in range(1,7) for j in range(1,21)}
            assert len(runs) == [5040,4320,7200][i]
            assert seeds == {int(a['seed']) for a in runs} and prior.isdisjoint(seeds)
            assert len(read(d/'output/comparison.csv')) == [168,252,168][i]
            prior.update(seeds)
        else:
            runs = read(d/'output/pairs.csv')
            assert len(runs) == 240 and {(int(a['seed']),int(a['K'])) for a in runs} == {
                (s,k) for s in seeds for k in (16,32)}
            expected = [a for a in read(d/'output/oracle.csv') if int(a['seed']) % 100 == 1]
            assert len(expected) == 84
            for a,b in zip(expected,read(d/'output/crosscheck_plan.csv'),strict=True):
                assert (a['seed'],a['K'],a['case'],a['times'],a['targets']) == (
                    b['seed'],b['K'],b['case'],b['times'],b['targets'])
                assert abs(float(a['Mbps'])-float(b['Mbps'])) < 1e-6
        print(f'{name} OK | {len(runs)} records, {len(tables)} CSV tables', flush=True)
    print('OK | 360 independent scene seeds across the first three stages. Stage 4 reuses stage 3.')


if __name__ == '__main__':
    if not __debug__ or os.getenv('PYTHONOPTIMIZE'):
        sys.exit('Enable Python assertions for verification')
    with tempfile.TemporaryDirectory() as parent:
        base = Path(parent)/'LBS_reproduction'
        shutil.copytree(ROOT, base, ignore=shutil.ignore_patterns('__pycache__','tmp','*.part'))
        verify(base)

"""Recalculate paired reports in a temporary directory using only the committed results."""
import hashlib
import math
import os
import shutil
import tempfile
from pathlib import Path
import evaluate
from ablation import summarize
from quick import rows

root = Path(__file__).resolve().parent


def compare(file, computed):
    stored = rows(root / 'results' / file)
    assert len(computed) == len(stored), file
    for old, new in zip(stored, computed):
        assert old.keys() == new.keys()
        for field, v in old.items():
            if v != str(new[field]):
                assert math.isclose(float(v), float(new[field]), rel_tol=1e-10, abs_tol=1e-10), (file, field)


def check():
    if not __debug__:
        raise RuntimeError('Run without -O to enable audit assertions')
    for name in ['gate.lock', 'published.sha256']:
        for line in (root / name).read_text().splitlines():
            digest, f = line.split('  ', 1)
            assert hashlib.sha256((root / f).read_bytes()).hexdigest() == digest, f
    banks = {stage: rows(root / 'results' / (stage + '_runs.csv')) for stage in ['pilot','dev','test','noSS']}
    assert len(banks['pilot']) == 96
    assert len({(a['seed'],a['K'],a['arm']) for a in banks['pilot']}) == 96
    history = {983000+100*r+j for r in range(1,7) for j in range(1,21)}
    for stage in ('dev','test'):
        assert not history.intersection(int(a['seed']) for a in banks[stage])
    with tempfile.TemporaryDirectory() as d:
        os.chdir(d)
        try:
            for f in ['atlas.csv','protocol.md','pilot_ref.csv','run.sh','evaluate.py','quick.py']:
                shutil.copyfile(root / f, f)
            for f in root.glob('*.m'):
                shutil.copyfile(f, f.name)
            evaluate.load = lambda s: banks[s]
            for stage in ['dev','test']:
                evaluate.test(stage)
                for suffix in ['paired','summary','paths']:
                    filename = f'{stage}_{suffix}.csv'
                    compare(filename, rows(Path('results') / filename))
            compare('noSS_paired.csv', summarize(banks['test'], banks['noSS']))
        finally:
            os.chdir(root)
    print('OK | baseline regression, locked inputs, paired results, secondary SS diagnostic')


if __name__ == '__main__':
    check()

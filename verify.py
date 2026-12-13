"""Verify the checked-in results. Run from any directory with Python 3.11+."""
import csv
import hashlib
import json
import math
import statistics
import subprocess
import sys
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent
LBS = ROOT / 'LBS_reproduction'
WINDOW = ROOT / 'innovation/window_risk'
VAN = ROOT / 'innovation/van3twin'


def rows(path):
    with path.open(encoding='utf-8-sig', newline='') as stream:
        return list(csv.DictReader(stream))


def check_hash(path, digest):
    assert hashlib.sha256(path.read_bytes()).hexdigest() == digest, path


def check_lbs():
    entries = (LBS / 'SHA256SUMS').read_text().splitlines()
    assert len(entries) == 155
    for line in entries:
        digest, name = line.split('  ', 1)
        check_hash(LBS / name, digest)
    report = LBS / 'reports'
    cases = rows(report / 'main_profile_all_cases.csv')
    means = rows(report / 'main_results_k16.csv')
    assert len(cases) == 7200 and len(means) == 10
    assert len({(a['dataset'], a['method']) for a in means}) == 10
    for avg in means:
        group = [c for c in cases if c['K'] == avg['K'] == '16'
                 and c['dataset'] == avg['dataset'] and c['method'] == avg['method']]
        assert len({(r['route'], r['seed']) for r in group}) == len(group) == 120
        for metric in ('BER', 'throughputMbps', 'handovers'):
            actual = statistics.mean(float(c[metric]) for c in group)
            assert math.isclose(actual, float(avg[metric]), abs_tol=1e-12), (avg, metric)
    print('LBS OK | 155 frozen files, 7200 cases, 10 K=16 means', flush=True)


def check_windows():
    for version in ('v9', 'v12', 'v13', 'v13_m1', 'v15', 'v29', 'v30', 'v31', 'v32'):
        base = WINDOW / version
        assert (base / 'reference/lbs_handover').samefile(LBS / 'lbs_handover'), version
        cal = base / 'experiments/calibration'
        fit = json.loads((cal / 'link_model.json').read_text())
        check_hash(cal / 'link_observations.csv', fit['observationSha256'])
        if version == 'v13_m1':
            matched = rows(base / 'published/equivalence/equivalence.csv')
            assert len(matched) == 12 and all(r['eventsExactlyEqual'] == '1' for r in matched)
            print(version, 'OK | 12 equivalence cases')
            continue
        records = sorted((base / 'published').glob('*/*/protocol.json'))
        records += sorted((base / 'published').glob('pilot/*/summary.json'))
        assert records, version
        for path in records:
            info = json.loads(path.read_text())
            for entry in info['sourceRevision']['files']:
                check_hash(base / entry['path'], entry['sha256'])
            if path.name == 'protocol.json':
                assert rows(path.parent / 'per_scene_metrics.csv')
                print(version, path.parent.name, 'OK | screen source pins')
                continue
            assert info['complete'] and info == json.loads((path.parent / 'gate.json').read_text())
            groups = defaultdict(list)
            for file in path.parent.glob('*/per_scene_metrics.csv'):
                for row in rows(file):
                    key = tuple(row[k] for k in ('dataset', 'regime', 'route', 'seed'))
                    groups[key].append(row)
                    spent = sum(float(row[k]) for k in
                                ('deliveredBits', 'crcLostBits', 'handoverLostBits', 'probeLostBits'))
                    assert abs(float(row['scheduledBits']) - spent) < 1, (path, key)
                    assert float(row['probeResourceFraction']) <= .001 + 1e-10
            assert len(groups) == info['physicalWorlds']
            assert sum(map(len, groups.values())) == info['rows']
            for group in groups.values():
                assert sorted(r['method'] for r in group) == sorted(info['methods'])
                assert len({r['sceneHash'] for r in group}) == 1
            print(version, 'OK |', info['rows'], 'paired records, performance gate =', info['passed'])


if __name__ == '__main__':
    if not __debug__:
        sys.exit('Assertions are required. Run without -O.')
    check_lbs()
    check_windows()
    for name in ('verify', 'budget_verify', 'deadline_verify', 'motion_verify'):
        print('VaN3Twin:', name, flush=True)
        subprocess.run([sys.executable, '-B', name + '.py'], cwd=VAN, check=True)
    print('All repository checks passed.')

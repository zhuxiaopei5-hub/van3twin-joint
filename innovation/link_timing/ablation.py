"""Secondary comparison using the same 991 trials and paired route bootstrap."""
import numpy as np
from pathlib import Path
from evaluate import load, rows, write


def summarize(a, b):
    def index(data, method):
        lookup = {(int(x['seed']), int(x['K'])): x for x in data if x['arm'] == method}
        assert len(lookup) == len([x for x in data if x['arm'] == method]) == 240
        return lookup

    full = index(a, 'online')
    blind = index(b, 'noSS')
    assert set(full) == set(blind)
    for key, row in blind.items():
        assert row['route'] == full[key]['route']
        assert abs(sum(float(row[z]) for z in ['Mbps','gap','crc']) - 255.2544) < 1e-6
        assert int(row['count']) == row['path'].count('-') - 1 == row['triggers'].count('|')
    output = []
    for r in range(7):
        for k in (16, 32):
            keys = sorted(i for i in full if i[1] == k and (not r or int(full[i]['route']) == r))
            n = len(keys)
            rng = np.random.default_rng(1712991)
            w = np.hstack([rng.multinomial(20, np.ones(20)/20, 5000) for _ in range(n//20)]) / n
            d = np.array([float(full[i]['Mbps']) - float(blind[i]['Mbps']) for i in keys])
            lo, hi = np.percentile(w @ d, [2.5, 97.5])
            def changes(field):
                return sum(full[i][field] != blind[i][field] for i in keys)
            output.append(dict(route=r, K=k, n=n, delta=d.mean(), lo=lo, hi=hi,
                               paths_changed=changes('path'), times_changed=changes('triggers'),
                               wins=int((d > 1e-6).sum()), losses=int((d < -1e-6).sum())))
    return output


if __name__ == '__main__':
    data = load('ablation')
    out = summarize(rows(Path('results/test_runs.csv')), data)
    write('results/noSS_runs.csv', data)
    write('results/noSS_paired.csv', out)
    print(out[:2])

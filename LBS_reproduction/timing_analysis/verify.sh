#!/bin/bash
set -eu
cd "$(dirname "$0")"
mkdir -p logs
PY=${PY:-python3}
export OPENBLAS_NUM_THREADS=1
sha256sum --quiet -c gate.lock
"$PY" optimize.py full
"$PY" timing.py
"$PY" stats.py
"$PY" view.py
"$PY" enumerate_cells.py
"$PY" digest.py >logs/digest.log
"$PY" - <<'PY'
from pathlib import Path
s=Path("output/routes.html").read_text().split('<script>')[1].split('</script>')[0]
Path('logs/view_test.js').write_text("""const document={getElementById:id=>({value:'0',setAttribute(){}})};\n"""+s+"""
for(let n of [16,32])for(r=0;r<6;r++){setK(n);if(db[n][r].shift.length!=301||db[n][r].shift[150]!==0)throw Error('plot data');}
console.log('all 12 profiles rendered')
""")
PY
node logs/view_test.js

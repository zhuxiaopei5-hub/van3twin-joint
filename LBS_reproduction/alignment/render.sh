#!/bin/bash
set -eu
pdftoppm -png -scale-to 780 "$1" tmp/pdfs/view
python3 - <<'PY'
from PIL import Image
from pathlib import Path
a=Image.new('RGB',(3*402,3*287),'#cedde1')
for i,p in enumerate(sorted(Path('tmp/pdfs').glob('view-*.png'))):
 x=Image.open(p);x.thumbnail((396,281));a.paste(x,(i%3*402+3,i//3*287+3))
a.save('tmp/pdfs/pages.png')
PY

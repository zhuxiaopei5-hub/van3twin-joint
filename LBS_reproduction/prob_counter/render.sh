#!/bin/bash
set -eu
mkdir -p tmp/pdfs/full
pdftoppm -png -scale-to 1000 "${1:-output/pdf/LBS_PTC.pdf}" tmp/pdfs/full/p
python3 - <<'PY'
from PIL import Image
from pathlib import Path
a=Image.new('RGB',(2*484,6*336),'#cedde1')
for i,p in enumerate(sorted(Path('tmp/pdfs/full').glob('p-*.png'))):
 x=Image.open(p);x.thumbnail((480,332));a.paste(x,(i%2*484+2,i//2*336+2))
a.save('tmp/pdfs/pages-final.png')
PY

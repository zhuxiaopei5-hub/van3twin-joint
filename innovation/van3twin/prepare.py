from paths import *
import json
m=json.loads((HERE/'links.json').read_text())
for folder,files,root in [('include/ns3',m['headers'],NS),('libs',m['libs'],COMPAT)]:
 out=HERE/folder
 out.mkdir(parents=True,exist_ok=True)
 for name,relative in files.items():
  target=root/relative
  if not target.exists():raise FileNotFoundError(target)
  dst=out/name
  if dst.is_symlink():assert dst.resolve()==target.resolve()
  else:dst.symlink_to(target)
print('Prepared',len(m['headers']),'headers')

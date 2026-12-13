from pathlib import Path
import os

HERE=Path(__file__).resolve().parent
try:
    import paths_local as local
except ModuleNotFoundError:
    local=None

def location(key, default):
    return Path(os.getenv("VAN3TWIN_"+key, getattr(local,key,default))).expanduser().resolve()

NS=location("NS", HERE.parents[2]/"ns-3-dev")
U=location("U", "/usr")
COMPAT=location("COMPAT", U/"lib/x86_64-linux-gnu")
LIBS=":".join(str(j) for j in [HERE/"libs",NS/"build/lib",U/"lib/x86_64-linux-gnu",U/"lib"])

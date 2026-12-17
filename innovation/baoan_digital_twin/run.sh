#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
tools="$(cd ../../.. && pwd)/baoan_env"
py=python3
blender=blender
if [[ -x "$tools/py/bin/python" ]]; then py="$tools/py/bin/python"; fi
if [[ -x "$tools/blender-4.5.17-linux-x64/blender" ]]; then blender="$tools/blender-4.5.17-linux-x64/blender"; fi
py="${BAOAN_PYTHON:-$py}"
blender="${BLENDER_BIN:-$blender}"
if [[ -z "${DRJIT_LIBLLVM_PATH:-}" && -e /usr/lib/x86_64-linux-gnu/libLLVM-21.so ]]; then
    export DRJIT_LIBLLVM_PATH=/usr/lib/x86_64-linux-gnu/libLLVM-21.so
fi
export OPENBLAS_NUM_THREADS=1
mkdir -p inputs results previews blender rt
model_scene() {
    "$py" scripts/geometry.py
    "$blender" -b -t 6 --factory-startup --python-exit-code 1 -P scripts/model.py
}
read_blender() {
    "$blender" -b blender/baoan.blend -t 6 --python-exit-code 1 -P "scripts/$1.py"
}
solve_rt() {
    read_blender read_blend
    "$py" scripts/export_rt.py
    "$py" scripts/trace.py
    "$py" scripts/example.py
    "$py" verify.py
}
case "${1:-check}" in
    check) "$py" verify.py ;;
    open) exec "$blender" blender/baoan.blend ;;
    model) model_scene ;;
    render) read_blender render ;;
    rt) solve_rt ;;
    all) model_scene; read_blender render; solve_rt ;;
    *) echo "Usage: ./run.sh {check|open|model|render|rt|all}" >&2; exit 2 ;;
esac

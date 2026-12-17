#!/bin/bash
set -eu
cd "$(dirname "$0")/.."
sha256sum --quiet -c gate.lock
mkdir -p ablation logs
n=$1
pids=()
for ((w=1;w<=n;w++)); do
 matlab -singleCompThread -nojvm -nodisplay -batch "addpath('tools'); without_ss($w,$n)" >"logs/ablation$w.log" 2>&1 &
 pids+=("$!")
done
ret=0
for pid in "${pids[@]}"; do wait "$pid" || ret=1; done
tail -n 3 logs/ablation*.log
exit $ret

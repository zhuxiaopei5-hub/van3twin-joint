#!/bin/bash
set -eu
cd "$(dirname "$0")"
mkdir -p logs dev final output
stage=$1
n=$2
if [ "$stage" = final ]; then sha256sum --quiet -c verified.lock; else [[ $stage == dev || $stage == pilot ]]; fi
pids=()
for ((w=1;w<=n;w++)); do
  check=""
  if [ "$w" = 1 ] && [ "$stage" = dev ]; then check=""; fi
  matlab -singleCompThread -nojvm -nodisplay -batch "${check}evaluate('$stage',$w,$n)" >"logs/${stage}$w.log" 2>&1 &
  pids+=("$!")
done
ret=0
for pid in "${pids[@]}"; do wait "$pid" || ret=1; done
tail -n 8 logs/"$stage"*.log
exit $ret

#!/bin/bash
set -eu
cd "$(dirname "$0")"
stage=$1
n=$2
case "$stage" in test) sha256sum --quiet -c gate.lock;;pilot|dev) :;;*) exit 2;;esac
mkdir -p "$stage" logs
pids=()
for ((w=1;w<=n;w++)); do
 matlab -singleCompThread -nojvm -nodisplay -batch "batch_timing('$stage',$w,$n)" >"logs/$stage$w.log" 2>&1 &
 pids+=("$!")
done
ret=0
for pid in "${pids[@]}";do wait "$pid" || ret=1;done
tail -n 4 logs/$stage*.log
exit $ret

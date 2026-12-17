#!/bin/bash
set -eu
cd "$(dirname "$0")"
mkdir -p split logs
n=$1
pids=()
for ((w=1;w<=n;w++)); do
 matlab -singleCompThread -nojvm -nodisplay -batch "addpath('diagnostics'); replay($w,$n)" >"logs/split$w.log" 2>&1 &
 pids+=("$!")
done
ret=0
for pid in "${pids[@]}";do wait "$pid" || ret=1;done
tail -n 3 logs/split*.log
exit $ret

#!/bin/bash
set -eu
cd "$(dirname "$0")"
(cd ../link_validation && for f in verified.lock design.sha256 raw.sha256 split.sha256; do sha256sum -c --quiet "$f";done)
stage=$1
n=$2
if [ "$stage" = full ];then sha256sum -c --quiet gate.lock;else test "$stage" = check;fi
mkdir -p logs raw output
pids=()
for ((w=1;w<=n;w++));do
 matlab -singleCompThread -nojvm -nodisplay -batch "collect($w,$n,'$stage')" >"logs/$stage$w.log" 2>&1 &
 pids+=("$!")
done
status=0
for pid in "${pids[@]}"; do wait "$pid" || status=1;done
tail -n 4 logs/$stage*.log
exit $status

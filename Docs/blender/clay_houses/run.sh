#!/bin/bash
# run.sh <build|bake|check> "<houses>" [VAR=value ...] : builds two at a time (memory), bakes one after another (graphics card), logs beside the staging folder
B="/c/Program Files/Blender Foundation/Blender 4.5/blender.exe"; L=/c/Users/nomisum/Documents/Shashpul_clay_houses; D="$(cygpath -m "$(cd "$(dirname "$0")" && pwd)")"
w=$1; hs=$2; shift 2; case $w in build) n=${JOBS:-2};; bake) n=1;; *) n=3;; esac
for h in $hs; do
  while [ $(jobs -rp | wc -l) -ge $n ]; do wait -n; done
  env CH_HOUSE=$h "$@" "$B" --factory-startup -b --python-exit-code 1 --python "$D/ch_$w.py" -- $h > $L/${w}_$h.log 2>&1 &
done; wait
for h in $hs; do echo "== $h"; grep -a -v "leaked\|nanobind\|^$" $L/${w}_$h.log | tail -n ${TAILN:-5} | cut -c1-${WIDE:-600}; done

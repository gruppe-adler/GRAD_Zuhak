#!/bin/bash
# cave_link_batch.sh <work folder OUTSIDE the addon> <installed fbx>...     (links)
# Per link: reduce the installed model to the zone densities -> normal map + mask bake -> seam-free wrap -> <work>/final/<model>/ for cave_bake_apply.py.
# <work>/mask_ramp.json must exist (the 256 colour ramp of TT_Shell_MASK.tif).
W="$1"; shift
cd "$(dirname "$0")/../../.." || exit 1
B="${BLENDER:-C:/Program Files/Blender Foundation/Blender 4.5/blender.exe}"
run() { "$B" --factory-startup -b --python-exit-code 1 --python "$@"; }
one() {
  f="$1"; m=$(basename "$f" .fbx); d="$W/$m"; mkdir -p "$d"
  run Docs/blender/caves/cave_rebake_prep.py -- "$f" "$d" > "$d/prep.log" 2>&1 || { echo "FAIL $m prep"; return; }
  CAVE_NMO_RES=2048 run Docs/blender/caves/cave_shell_bake.py -- "$d/$m.fbx" "$d/${m}_high.fbx" "$W/mask_ramp.json" "$d/baked" "$m" > "$d/bake.log" 2>&1 || { echo "FAIL $m bake"; return; }
  out="$W/final/$m"; mkdir -p "$out"
  run Docs/blender/caves/cave_tube_uv.py -- "$d/baked/$m.fbx" "$d/${m}_high.fbx" "$out/$m.fbx" "$out/${m}_uv.json" link > "$d/uv.log" 2>&1 || { echo "FAIL $m wrap"; return; }
  cp "$d/baked/${m}_NMO.tif" "$d/baked/${m}_MASK.tif" "$out/"
  echo "DONE $m"
}
for f in "$@"; do
  while [ "$(jobs -rp | wc -l)" -ge "${JOBS:-3}" ]; do wait -n; done
  one "$f" &
done
wait
echo BATCHDONE

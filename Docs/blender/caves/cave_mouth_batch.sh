#!/bin/bash
# cave_mouth_batch.sh <work folder OUTSIDE the addon> <preset>...     (mouthpieces; presets 1..10)
# Per preset: ring builder (zone densities) -> normal map + mask bake -> seam-free wrap -> <work>/final/<model>/ for cave_bake_apply.py.
# <work>/mask_ramp.json must exist (the 256 colour ramp of TT_Shell_MASK.tif).
W="$1"; shift
cd "$(dirname "$0")/../../.." || exit 1
B="${BLENDER:-C:/Program Files/Blender Foundation/Blender 4.5/blender.exe}"
run() { "$B" --factory-startup -b --python-exit-code 1 --python "$@"; }
one() {
  n="$1"; d="$W/$n"; mkdir -p "$d"
  MOUTH_MODE=link MOUTH_INNER_KEEP=1.5 MOUTH_RENDER=0 run Docs/blender/caves/cave_mouth_ring.py -- "$d" "$n" > "$d/gen.log" 2>&1 || { echo "FAIL $n gen"; return; }
  f=$(ls "$d"/TT_Cave_Mouthpiece_*_high.fbx) || { echo "FAIL $n no high mesh"; return; }
  m=$(basename "$f" _high.fbx)
  CAVE_NMO_RES=2048 run Docs/blender/caves/cave_shell_bake.py -- "$d/$m.fbx" "$f" "$W/mask_ramp.json" "$d/baked" "$m" > "$d/bake.log" 2>&1 || { echo "FAIL $n bake"; return; }
  out="$W/final/$m"; mkdir -p "$out"
  run Docs/blender/caves/cave_tube_uv.py -- "$d/baked/$m.fbx" "$f" "$out/$m.fbx" "$out/${m}_uv.json" > "$d/uv.log" 2>&1 || { echo "FAIL $n wrap"; return; }
  cp "$d/baked/${m}_NMO.tif" "$d/baked/${m}_MASK.tif" "$out/"
  echo "DONE $n $m"
}
for n in "$@"; do
  while [ "$(jobs -rp | wc -l)" -ge "${JOBS:-3}" ]; do wait -n; done
  one "$n" &
done
wait
echo BATCHDONE

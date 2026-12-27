#!/usr/bin/env bash
# Gate pipeline to the point where Workbench takes over: plaque textures, geometry, bake, export, verification renders.
# Everything goes to staging folders (_scratch/tex_out, _scratch/export); nothing is written into the prefab folder
# and Workbench is not touched (it imports a file the moment it changes there).
cd "$(dirname "$0")" || exit 1
B="${BLENDER:-/c/Program Files/Blender Foundation/Blender 5.2/blender.exe}"
LOG=_scratch/finish_gate.log
: > "$LOG"
run() {
    "$B" --background --factory-startup -t 5 --python-exit-code 1 "$@" > _scratch/step.log 2>&1
    cat _scratch/step.log >> "$LOG"
    if grep -q Traceback _scratch/step.log; then echo "FAILED: $*"; grep -A10 Traceback _scratch/step.log | head -n 30; exit 1; fi
    echo "ok: $* $(date +%H:%M:%S)"
}
mkdir -p _scratch/tex_out _scratch/export previews
rm -f _scratch/tex_out/*.tif _scratch/export/*.fbx _scratch/export/Windows/*.fbx
export GATE_TEX_OUT="$(pwd -W)/_scratch/tex_out"
export GATE_FBX_OUT="$(pwd -W)/_scratch/export"
run --python make_textures.py
run --python build_gate.py
python - <<'PYEOF'
import json
a = json.load(open("_scratch/geo_metrics_before_uv.json")); b = json.load(open("_scratch/geo_metrics.json"))
same = all(a["tris"][k] == b["tris"][k] for k in ("Gate_Brick", "Gate_Trim", "Gate_Plinth")) and \
       all(abs(a["uv_metres_per_uv"][k] - b["uv_metres_per_uv"][k]) < 1e-3 for k in ("Brick", "Trim", "Plinth"))
print("brick/trim/plinth geometry and UVs unchanged by the plaque fix:", same)
print("plaque tris before/after:", a["tris"].get("Gate_Plaque"), b["tris"].get("Gate_Plaque"))
print("collider triangles:", b.get("collider_tris"))
if (b.get("collider_tris") or 0) < 1000:
    print("FAILED: the collider is broken (a masonry collider has thousands of triangles; the last good export had 5734)")
    raise SystemExit(1)
PYEOF
[ $? -eq 0 ] || exit 1
run _scratch/gate_geo.blend --python bake_masks_ao.py
run FarewellGate_01.blend --python export_engine.py
run FarewellGate_01.blend --python export_windows.py
run FarewellGate_01.blend --python render_verification.py
echo "done $(date +%H:%M:%S)"

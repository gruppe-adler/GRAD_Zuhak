#!/usr/bin/env bash
# After a mesh-stage rebuild: bake, paint, export, write the Workbench files, copy, rebuild, verify.
# (the lighting step is skipped on purpose: volumes.json holds the hand-tuned boxes)
cd "$(dirname "$0")" || exit 1
BLENDER="${BLENDER:-/c/Program Files/Blender Foundation/Blender 4.5/blender.exe}"
LOG=_scratch/finish.log
: > "$LOG"

run() {
    "$BLENDER" --background --factory-startup --python "$@" > _scratch/step.log 2>&1
    cat _scratch/step.log >> "$LOG"
    if grep -q Traceback _scratch/step.log; then echo "FAILED: $*"; grep -A8 Traceback _scratch/step.log; exit 1; fi
    echo "ok: $* $(date +%H:%M:%S)"
}

mkdir -p _scratch/tex_out
rm -f _scratch/tex_out/*.tif
export TEX_DIR="$(pwd -W 2>/dev/null || pwd)/_scratch/tex_out"
run build_game.py -- bake
run build_game.py -- paint
unset TEX_DIR
# textures are written to a staging folder first (Workbench imports a .tif as soon as it appears)
cp _scratch/tex_out/*.tif ../../../Prefabs/Structures/ZohakCastle_01/
mkdir -p _scratch/export
EXPORT_DIR="$(pwd -W 2>/dev/null || pwd)/_scratch/export" run export_engine.py
python write_wb.py >> "$LOG" 2>&1 || { echo "FAILED: write_wb"; tail -8 "$LOG"; exit 1; }
cp _scratch/export/*.fbx ../../../Prefabs/Structures/ZohakCastle_01/
for f in ../../../Prefabs/Structures/ZohakCastle_01/Data/*[0-9].emat; do
    [ -e "$f" ] || continue
    if [ "$(tr -d '[:space:]' < "$f")" = "MatPBRBasic{}" ]; then rm "$f" "$f.meta"; echo "removed blank $(basename "$f")"; fi
done
python rebuild_missing.py 2>&1 | tee -a "$LOG"
python check_built.py | tee -a "$LOG"

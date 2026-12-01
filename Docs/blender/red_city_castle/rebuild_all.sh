#!/usr/bin/env bash
# Whole castle from the reference to the built Workbench resources, then the self checks.
# About 35 minutes. Needs _scratch/00_reference.blend, _scratch/tex and a running Workbench.
cd "$(dirname "$0")" || exit 1
BLENDER="${BLENDER:-/c/Program Files/Blender Foundation/Blender 4.5/blender.exe}"
LOG=_scratch/full.log
: > "$LOG"

run() {
    "$BLENDER" --background --factory-startup --python "$@" > _scratch/step.log 2>&1
    cat _scratch/step.log >> "$LOG"
    ! grep -q Traceback _scratch/step.log || { echo "FAILED: $*"; grep -A8 Traceback _scratch/step.log; exit 1; }
    echo "ok: $* $(date +%H:%M:%S)"
}

run run_headless.py
run build_game.py -- mesh
run lighting.py
run trim_leaks.py
run check_lighting.py
run build_game.py -- bake
run build_game.py -- paint
# models go to a staging folder first: Workbench imports an FBX the moment it changes, which must not
# happen before write_wb.py has written the matching xob.meta
mkdir -p _scratch/export
EXPORT_DIR="$(pwd -W 2>/dev/null || pwd)/_scratch/export" run export_engine.py
python write_wb.py >> "$LOG" 2>&1 || { echo "FAILED: write_wb"; tail -8 "$LOG"; exit 1; }
cp _scratch/export/*.fbx ../../../Prefabs/Structures/ZohakCastle_01/

# blank materials Workbench invents for slots it did not know yet
for f in ../../../Prefabs/Structures/ZohakCastle_01/Data/*[0-9].emat; do
    [ -e "$f" ] || continue
    if [ "$(tr -d '[:space:]' < "$f")" = "MatPBRBasic{}" ]; then rm "$f" "$f.meta"; echo "removed blank $(basename "$f")"; fi
done

python rebuild_wb.py 2>&1 | tee -a "$LOG"
python check_built.py | tee -a "$LOG"
run check_holes.py
run render_game.py -- base base_rear front
run diag_markers.py -- look uvmap_issue uvmap_issue2 boxvol_leak3 light_leak

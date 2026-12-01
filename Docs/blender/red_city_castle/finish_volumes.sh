#!/usr/bin/env bash
# After a change to volumes.json only: export the models, write the Workbench files, copy, rebuild, verify.
cd "$(dirname "$0")" || exit 1
BLENDER="${BLENDER:-/c/Program Files/Blender Foundation/Blender 4.5/blender.exe}"
LOG=_scratch/finish_volumes.log
: > "$LOG"
mkdir -p _scratch/export
rm -f _scratch/export/*.fbx
EXPORT_DIR="$(pwd -W 2>/dev/null || pwd)/_scratch/export" "$BLENDER" --background --factory-startup --python export_engine.py > _scratch/step.log 2>&1
cat _scratch/step.log >> "$LOG"
if grep -q Traceback _scratch/step.log; then echo "FAILED: export_engine"; grep -A8 Traceback _scratch/step.log; exit 1; fi
echo "ok: export $(date +%H:%M:%S)"
python write_wb.py >> "$LOG" 2>&1 || { echo "FAILED: write_wb"; tail -8 "$LOG"; exit 1; }
echo "ok: write_wb"
cp _scratch/export/*.fbx ../../../Prefabs/Structures/ZohakCastle_01/
python rebuild_missing.py 2>&1 | tee -a "$LOG"
python check_built.py | tee -a "$LOG"

#!/bin/bash
# One-go fix for the "hairline stripes everywhere" problem on ALL single-UV cliffs.
#
#   phase 1  rebake_cliff_nmo_zones.py  -> NMO.tif of 16 Meshy + 23 older cliffs, fine notches only in height zones
#                                          (touches ONLY *_NMO.tif; MASK is restored; resumable)
#   phase 2  apply_cliffs_option_d2.py  -> D2b colour beds (MCR + MASK + emat) on all cliffs
#                                          (reads the pre-D2 MASK backup, so it is safe to re-run)
#   phase 3  apply_cliffs_option_d2.py --preview  -> overview / mid / 40 cm renders of a sample set
#
# Usage:  bash Docs/blender/cliffs/fix_all_cliff_lines.sh [phase1] [phase2] [phase3]     (default: all three)
# Logs:   <scratch>/fix_all_logs/phaseN.log     Check progress with:  grep -E "=== |DONE|Error|Trace" <log>
# Run in the background and do not stop it halfway: Blender must not run twice at once (GPU).
set -u
ADDON="C:/Users/nomisum/Documents/my games/ArmaReforgerWorkbench/addons/Shashpul"
BLENDER="C:/Program Files/Blender Foundation/Blender 5.2/blender.exe"
LOGDIR="C:/Users/nomisum/.gemini/antigravity/brain/fd129480-ef92-42c0-9507-aab2ba2b6533/scratch/fix_all_logs"
SAMPLES="Cliff_ErodedSandstoneWall,Cliff_DesertCliffSolid04,Cliff_CrimsonSentinel,Cliff_DesertRockSpire02,Cliff_RedRockCliff04,Cliff_DesertFortress"

mkdir -p "$LOGDIR"
cd "$ADDON" || exit 1
PHASES="${*:-phase1 phase2 phase3}"

if tasklist | grep -qi "blender.exe"; then
    echo "A Blender process is already running - stop it first (GPU / file conflicts)."; exit 2
fi

run() { # name, args...
    local name="$1"; shift
    echo "[$(date +%H:%M:%S)] $name starting"
    "$BLENDER" -b --factory-startup --python-exit-code 1 "$@" > "$LOGDIR/$name.log" 2>&1
    local rc=$?
    echo "[$(date +%H:%M:%S)] $name finished, exit code $rc"
    return $rc
}

for ph in $PHASES; do
    case "$ph" in
        phase1) run phase1 -P Docs/blender/cliffs/rebake_cliff_nmo_zones.py -- --all || exit 1 ;;
        phase2) run phase2 -P Docs/blender/cliffs/apply_cliffs_option_d2.py -- --all --variant d2b || exit 1 ;;
        phase3) run phase3 -P Docs/blender/cliffs/apply_cliffs_option_d2.py -- --preview "$SAMPLES" || exit 1 ;;
        *) echo "unknown phase $ph"; exit 3 ;;
    esac
done
echo "[$(date +%H:%M:%S)] ALL_PHASES_DONE"

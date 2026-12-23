#!/bin/bash
# Dirt walls, refinement: every piece with all its states, WORKERS Blenders at a time.
#   refine_all.sh <staging dir> [piece ...]
BLENDER="${BLENDER:-/c/Program Files/Blender Foundation/Blender 4.5/blender.exe}"
HERE="$(cd "$(dirname "$0")" && pwd -W)"; S="$1"; shift
PIECES="${*:-GateWide RoundL RoundR Gate LongL LongR LongBL LongBR ShortL ShortR ShortBL ShortBR XS XSC XSB XXS}"
export BLENDER HERE S
echo $PIECES | tr ' ' '\n' | xargs -P "${WORKERS:-4}" -I{} bash -c \
 '"$BLENDER" -b --factory-startup --python-exit-code 1 -P "$HERE/refine_walls.py" -- "$S" {} > "$S/work_refine/log_{}.txt" 2>&1; echo "{} exit $?"'

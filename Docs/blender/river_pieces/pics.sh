#!/bin/bash
# builds the wooden pieces side by side, then renders all pieces one after another (one graphics card); sheet = pics/sheet.jpg
B="/c/Program Files/Blender Foundation/Blender 4.5/blender.exe"; L="$HOME/Documents/Shashpul_river_pieces"; D="$(cygpath -m "$(cd "$(dirname "$0")" && pwd)")"; P="$(cygpath -m "$L")/pics"; mkdir -p "$P"; F="--factory-startup -b --python-exit-code 1"
[ -z "$ONLYPICS" ] && { for n in GZ_PoleBridge_01 GZ_PoleBridge_02 GZ_BrushDam_01 GZ_LogSill_01; do "$B" $F --python "$D/rp_build.py" -- $n > "$L/$n.log" 2>&1 & done; wait; grep -ahE "DONE|Error" "$L"/GZ_*.log | cut -c1-420; }
r() { "$B" $F --python "$D/rp_render.py" -- $1 "$P" "${@:2}" > "$L/pic_$1.log" 2>&1 || grep -aE "Error|line " "$L/pic_$1.log"; }
r GZ_PoleBridge_01 far=2.6,-2.9,1.7,0,0,0,52 close=0.75,-1.5,0.62,0.2,-1.0,0.12,60
r GZ_PoleBridge_02 far=3.4,-3.6,1.7,0,0,-.1,52 close=0.55,-2.95,0.55,0.05,-2.5,0.05,60
r GZ_BrushDam_01 far=2.4,3.2,1.6,0,0,0,50 up=-2.2,-3.2,1.5,0,0,0,50 close=0.4,0.75,0.45,0.1,0,0.1,60
r GZ_LogSill_01 far=3.6,4.6,1.9,0,0.2,0,56 close=1.2,0.9,0.55,0.9,0.1,0.02,60
r GZ_SteppingStones_01 far=2.4,-3.4,1.7,0,0,0,52
r GZ_SteppingStones_02 far=3.6,-5.0,1.9,0,-0.3,0,56

"""Dirt walls: take the big grey stone patches off the wall faces.

  blender -b --factory-startup --python-exit-code 1 -P tame_stone.py -- <blend> <maps dir> <backup dir> [apply] [only=a,b]

The stone channel (G of the MASK map) comes from the colour of the Tripo scan. On some pieces (LongR is the worst) it
covers a whole 1 x 2 m rectangle with a straight edge, and the engine shows it as a grey patch with a hard border.
Stone belongs at the foot, between the pebbles, so G is faded out between z = 0.5 m and 1.2 m.
Without `apply` it only prints how much of each model's upper face is stone. The maps it changes are first copied
to <backup dir>, once, so the step can be repeated.
"""
import os
import shutil
import sys

import bpy
import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import damage_common as dc

args = sys.argv[sys.argv.index("--") + 1:]
BLEND, MAPS, BACKUP = args[:3]
APPLY = "apply" in args
ONLY = next((a[5:].split(",") for a in args if a.startswith("only=")), None)
LOW, HIGH = 0.5, 1.2
B = dc.borrow("blend_ends.py", {"raster", "positions", "read", "write", "halve"},
              extra={"log": lambda m: dc.log("STONE", m)})


def smooth(t):
    t = np.clip(t, 0.0, 1.0)
    return t * t * (3.0 - 2.0 * t)


bpy.ops.wm.open_mainfile(filepath=BLEND)
os.makedirs(BACKUP, exist_ok=True)
for ob in sorted((o for o in bpy.data.objects if o.name.startswith("DirtWall_") and o.type == "MESH"), key=lambda o: o.name):
    key = ob.name[len("DirtWall_"):]
    path = f"{MAPS}/DirtWall_{key}_MASK.tif"
    if (ONLY and key not in ONLY) or not os.path.exists(path):
        continue
    mask = B.read(path)
    pos, filled = B.positions(ob, mask.shape[0])
    upper = filled & (pos[..., 2] > HIGH)
    cover = float((mask[..., 1][upper] > 0.25).mean()) if upper.any() else 0.0
    face = filled & (pos[..., 2] > 0.4)
    total = float((mask[..., 1][face] > 0.25).mean()) if face.any() else 0.0
    print(f"{key:24s} stone above 1.2 m: {cover * 100:5.1f} %   above 0.4 m: {total * 100:5.1f} %", flush=True)
    if APPLY and cover > 0.02:
        backup = f"{BACKUP}/DirtWall_{key}_MASK.tif"
        if not os.path.exists(backup):
            shutil.copy(path, backup)
        factor = 1.0 - smooth((pos[..., 2] - LOW) / (HIGH - LOW))
        mask[..., 1] = np.where(filled, mask[..., 1] * factor, mask[..., 1])
        B.write(path, mask)
        print(f"{key:24s}   -> faded", flush=True)

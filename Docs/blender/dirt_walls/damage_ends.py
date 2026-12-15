"""Dirt walls, damage states, step 2c: blend the maps towards the OUTER end into the shared end pattern (dw_ends.py).

  blender -b --factory-startup --python-exit-code 1 -P damage_ends.py -- <work_dir> <piece> [<piece> ...]

Same as blend_ends.py apply, on the models of DirtWall_textured_<piece>.blend, with one difference: a half only
meets a neighbouring wall at its outer end, so only that end is blended. The inner end is the expansion joint, where
both halves already carry the same plate and dirt pattern (same noise, same seed). The untouched maps are kept in
<work_dir>/maps_orig on first use, so the step can be repeated. Needs <work_dir>/dirt_profile.json (copy of the
profile of the full walls).
"""
import json
import os
import shutil
import sys

import bpy
import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import damage_common as dc
import dw_ends as ends

args = sys.argv[sys.argv.index("--") + 1:]
WORK, PIECES = args[0], args[1:]
ORIG = f"{WORK}/maps_orig"
B = dc.borrow("blend_ends.py", {"raster", "positions", "read", "write", "halve"},
              extra={"log": lambda m: dc.log("ENDS", m), "ends": ends})
profile = json.load(open(f"{WORK}/dirt_profile.json"))
os.makedirs(ORIG, exist_ok=True)

for piece in PIECES:
    bpy.ops.wm.open_mainfile(filepath=f"{WORK}/DirtWall_textured_{piece}.blend")
    info = json.load(open(f"{WORK}/shapes/{piece}.json"))
    lo, hi, side = info["lo"], info["hi"], info["side"]
    plaster = info["family"].startswith("Plaster")
    for ob in sorted((o for o in bpy.data.objects if o.name.startswith("DirtWall_")), key=lambda o: o.name):
        key = ob.name[len("DirtWall_"):]
        names = {kind: f"DirtWall_{key}_{kind}.tif" for kind in ("MASK", "DIRT", "NMO")}
        for name in names.values():
            if not os.path.exists(f"{ORIG}/{name}"):
                shutil.copy(f"{WORK}/{name}", f"{ORIG}/{name}")
        mask, dirt, nmo = (B.read(f"{ORIG}/{names[k]}") for k in ("MASK", "DIRT", "NMO"))
        big = nmo.shape[0]
        pos, filled = B.positions(ob, big)
        if side < 0:
            d = pos[..., 0] - lo
        elif side > 0:
            d = hi - pos[..., 0]
        else:
            d = ends.end_distance(pos[..., 0], lo, hi)
        w = np.where(filled, ends.weight(d, ends.FADE_MAP), 0.0)[..., None]
        nmo[..., 0:2] = nmo[..., 0:2] * (1 - w) + 0.5 * w
        nmo[..., 3:4] = nmo[..., 3:4] * (1 - w) + 0.92 * w
        if plaster:
            B.write(f"{WORK}/{names['NMO']}", nmo)
            dc.log("ENDS", f"{key}: normals only")
            continue
        if mask.shape[0] != big:
            pos, filled, d = B.halve(pos), B.halve(filled[..., None].astype(np.float32))[..., 0] > 0.5, B.halve(d[..., None])[..., 0]
        w2 = np.where(filled, ends.weight(d, ends.FADE_MAP), 0.0)
        sel = w2 > 0.004
        yy, xx = np.nonzero(sel)
        plates = ends.canonical_plates(d[sel], pos[..., 1][sel], pos[..., 2][sel])
        mask[yy, xx, 0] = mask[yy, xx, 0] * (1 - w2[sel]) + plates * w2[sel]
        shared = ends.canonical_dirt(pos[..., 2][sel], profile["z"], profile["dirt"])
        for c in range(3):
            dirt[yy, xx, c] = dirt[yy, xx, c] * (1 - w2[sel]) + shared * w2[sel]
        for kind, data in (("MASK", mask), ("DIRT", dirt), ("NMO", nmo)):
            B.write(f"{WORK}/{names[kind]}", data)
        dc.log("ENDS", f"{key}: {int(sel.sum())} texels blended, outer end side {side}")

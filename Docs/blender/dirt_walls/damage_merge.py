"""Dirt walls, damage states, step 2b: join the per-piece blends of damage_texture.py.

  blender -b --factory-startup --python-exit-code 1 -P damage_merge.py -- <work_dir> <piece> <piece> ...

Writes <work_dir>/DirtWall_textured.blend (objects in the frame of the source wall: a left half ends at the joint, the
right half starts there) and report.json, for the overview renders.
"""
import json
import sys

import bpy

WORK, *PIECES = sys.argv[sys.argv.index("--") + 1:]
report = json.load(open(f"{WORK}/report_{PIECES[0]}.json"))
report["pieces"] = {PIECES[0]: report.pop("piece")}
bpy.ops.wm.open_mainfile(filepath=f"{WORK}/DirtWall_textured_{PIECES[0]}.blend")
for piece in PIECES[1:]:
    part = json.load(open(f"{WORK}/report_{piece}.json"))
    report["models"].update(part["models"])
    report["pieces"][piece] = part["piece"]
    with bpy.data.libraries.load(f"{WORK}/DirtWall_textured_{piece}.blend", link=False) as (src, dst):
        dst.objects = [n for n in src.objects if n.startswith("DirtWall_")]
    for o in dst.objects:
        bpy.context.scene.collection.objects.link(o)
missing = [n for n in report["models"] if n not in bpy.data.objects]
assert not missing, missing
json.dump(report, open(f"{WORK}/report.json", "w"), indent=1)
bpy.ops.wm.save_as_mainfile(filepath=f"{WORK}/DirtWall_textured.blend")
print(f"[MERGE] {len(report['models'])} models", flush=True)

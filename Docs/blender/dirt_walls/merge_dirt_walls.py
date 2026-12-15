"""Dirt walls, step 2b: join the parts that texture_dirt_walls.py built side by side.

  blender -b --factory-startup --python-exit-code 1 -P merge_dirt_walls.py -- <work_dir> <tag> <tag> ...

Writes DirtWall_textured.blend and report.json from DirtWall_textured_<tag>.blend and report_<tag>.json.
"""
import json
import sys

import bpy

WORK, *TAGS = sys.argv[sys.argv.index("--") + 1:]
report = json.load(open(f"{WORK}/report_{TAGS[0]}.json"))
bpy.ops.wm.open_mainfile(filepath=f"{WORK}/DirtWall_textured_{TAGS[0]}.blend")
for tag in TAGS[1:]:
    part = json.load(open(f"{WORK}/report_{tag}.json"))
    report["models"].update(part["models"])
    report["tile_m"].update(part["tile_m"])          # a layer added later (plaster) is only in the later reports
    with bpy.data.libraries.load(f"{WORK}/DirtWall_textured_{tag}.blend", link=False) as (src, dst):
        dst.objects = [n for n in src.objects if n.startswith("DirtWall_")]
    for o in dst.objects:
        old = bpy.data.objects.get(o.name.split(".")[0]) if o.name.endswith(".001") else None
        if old:                                  # a part rebuilt later replaces the model of the same name
            bpy.data.objects.remove(old)
            o.name = o.name[:-4]
        bpy.context.scene.collection.objects.link(o)
missing = [n for n in report["models"] if n not in bpy.data.objects]
assert not missing, missing
json.dump(report, open(f"{WORK}/report.json", "w"), indent=1)
bpy.ops.wm.save_as_mainfile(filepath=f"{WORK}/DirtWall_textured.blend")
print(f"[MERGE] {len(report['models'])} models", flush=True)

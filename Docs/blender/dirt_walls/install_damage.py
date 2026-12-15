"""Dirt walls, damage states: bring the halves built by the damage_*.py scripts into the normal work folder.

    python install_damage.py <work_damage dir> <work dir>

Copies the FBX into <work>/engine, the per-model NMO/MASK/DIRT maps into <work>, and merges the model entries of
export_<piece>.json into <work>/engine/export.json. After that write_wb.py handles the halves like any other model
(textures, materials, models, prefabs, generator). Safe to repeat.
"""
import glob
import json
import os
import shutil
import sys

SRC, WORK = sys.argv[1], sys.argv[2]
path = os.path.join(WORK, "engine", "export.json")
export = json.load(open(path))
added = 0
for file in sorted(f for f in glob.glob(os.path.join(SRC, "export_*.json")) if "Plaster" not in f):   # the plaster walls were discarded
    for key, model in json.load(open(file))["models"].items():
        export["models"][key] = model
        added += 1
        shutil.copyfile(os.path.join(SRC, "engine", f"DirtWall_01_{key}.fbx"),
                        os.path.join(WORK, "engine", f"DirtWall_01_{key}.fbx"))
        for tag in ("NMO", "MASK", "DIRT"):
            shutil.copyfile(os.path.join(SRC, f"DirtWall_{key}_{tag}.tif"), os.path.join(WORK, f"DirtWall_{key}_{tag}.tif"))
# the old single breach of the columns is replaced by BreachedA / BreachedB
for key in ("XS_Breached", "XXS_Breached", "XSB_Breached", "XSC_Breached"):
    if export["models"].pop(key, None) is not None:
        print("dropped the old model", key)
        for leftover in [os.path.join(WORK, "engine", f"DirtWall_01_{key}.fbx")] + \
                [os.path.join(WORK, f"DirtWall_{key}_{tag}.tif") for tag in ("NMO", "MASK", "DIRT")]:
            if os.path.exists(leftover):
                os.remove(leftover)
json.dump(export, open(path, "w"), indent=1)
print(added, "models merged,", len(export["models"]), "in total")

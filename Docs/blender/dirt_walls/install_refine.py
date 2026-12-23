"""Dirt walls, refinement: take the refined models over into the normal work folder, so write_wb.py can install them.

    python install_refine.py <staging dir>

The files that are replaced are kept in <staging>/work_prerefine (first run only), together with export.json and the wall
generator prefab. After this: write_wb.py textures, check, materials, models, prefabs, generator. The prefabs get the
wall length, slope foot and overlap that GZ_TunnelCollapseComponent needs to breach a wall together with its neighbours.
"""
import glob
import json
import os
import shutil
import sys

S = sys.argv[1]
WORK, NEW, OLD = f"{S}/work", f"{S}/work_refine", f"{S}/work_prerefine"
GENERATOR = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "Prefabs",
                                          "WEGenerators", "Walls", "GZ_WG_DirtWall.et"))
os.makedirs(f"{OLD}/engine", exist_ok=True)


def keep(path, rel):
    if not os.path.exists(f"{OLD}/{rel}"):
        shutil.copy2(path, f"{OLD}/{rel}")


keep(f"{WORK}/engine/export.json", "engine/export.json")
keep(GENERATOR, "GZ_WG_DirtWall.et.bak")
export = json.load(open(f"{WORK}/engine/export.json"))
export["tile_m"].update({"Mud": 2.0, "Plates": 1.0, "Broken": 1.3, "Stone": 2.0, "Straw": 1.0})     # = TILE in refine_walls.py
done = []
for file in glob.glob(f"{NEW}/export_*.json"):
    report = json.load(open(file))
    for section in ("models", "variants"):
        for key, model in report[section].items():
            old = export[section][key]
            assert model["slots"] == old["slots"], (key, model["slots"], old["slots"])
            if "body_m" in old:                              # placed walls and the tool count on the length
                assert abs(model.get("body_m", old["body_m"]) - old["body_m"]) < 0.02, (key, model.get("body_m"), old["body_m"])
            export[section][key] = {**old, **model, **({"body_m": old["body_m"]} if "body_m" in old else {})}
            files = [f"engine/DirtWall_01_{key}.fbx"]
            if section == "models":
                files += [f"DirtWall_{key}_{tag}.tif" for tag in ("NMO", "MASK", "DIRT")]
            for rel in files:
                keep(f"{WORK}/{rel}", rel)
                shutil.copy2(f"{NEW}/{rel}", f"{WORK}/{rel}")
            done.append(key)
missing = [k for k in (*export["models"], *export["variants"]) if k not in done]
assert not missing, f"not refined: {missing} (layers have a new scale, so all models must change together)"
json.dump(export, open(f"{WORK}/engine/export.json", "w"), indent=1)
print(len(done), "models taken over; the old ones are in", OLD)

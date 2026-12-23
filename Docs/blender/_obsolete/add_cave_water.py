"""Idempotently adds scaled TT_Cave_WaterPlane.et child entities to water-bearing cave prefabs.
Run: python Docs/blender/caves/add_cave_water.py
"""
import hashlib
import os
import re

ADDON = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", ".."))
PREFABS = os.path.join(ADDON, "Prefabs", "Tunnels", "TT")
WATER_PREFAB = "{9A4B2E1F7C08D314}Prefabs/Tunnels/Caves/Parts/Cave_WaterPlane.et"
WATER_RECT_PREFAB = "{9A4B2E1F7C08D414}Prefabs/Tunnels/TT/TT_Cave_WaterPlane_Rect.et"

# (prefab_name, [(coords_str, scale), ...])  -- Enfusion space: X right, Y up, Z forward
PLACEMENTS = {
    "TT_Cave_Room_SwimThrough": [("0 -1.000 0", 28.0)],
    "TT_Cave_Hall_Lake": [("0 -1.400 0", 16.0)],
    "TT_Cave_Pass_Flooded": [("0 -0.350 -3.2", 5.2), ("0 -0.350 3.2", 5.2)],
    "TT_Cave_Grotto_Sump": [("0 -0.650 2.5", 6.0)],
    "TT_Cave_Hall_ThreeTier": [("0.5 0.080 -7.5", 5.0)],
    "TT_Room_Drip_A": [("0 0.060 0", 3.2)],
    "TT_Room_Drip_C": [("0 -0.250 0", 4.0)],
    "TT_Bamiyan_Grotto_Travertine": [("-0.5 -0.350 -2.0", 3.2), ("-0.5 -0.700 1.2", 3.0), ("-0.5 -1.000 3.4", 2.4)],
    "TT_Bamiyan_Pass_Karez": [("0 -0.550 0", 2.8), ("-0.55 -0.350 -6.0", 1.0, WATER_RECT_PREFAB), ("-0.55 -0.350 0.0", 1.0, WATER_RECT_PREFAB), ("-0.55 -0.350 6.0", 1.0, WATER_RECT_PREFAB)],
}


def guid(key):
    return hashlib.md5(("SP_WATER_" + key).encode()).hexdigest()[:16].upper()


def inject_water(name, items):
    path = os.path.join(PREFABS, name + ".et")
    if not os.path.exists(path):
        print("SKIP (missing):", name)
        return
    txt = open(path, encoding="utf-8").read()
    if WATER_PREFAB in txt:
        print("SKIP (already has water):", name)
        return

    blocks = []
    for i, item in enumerate(items):
        coords, sc = item[0], item[1]
        pref = item[2] if len(item) > 2 else WATER_PREFAB
        blocks.append("\n".join([
            f'  GenericEntity : "{pref}" {{',
            f'   ID "{guid(f"{name}.{i}")}"',
            f'   coords {coords}',
            f'   scale {sc:.3f}',
            f'  }}',
        ]))
    insert = "\n".join(blocks) + "\n"

    # Insert before the last closing brace of the children block
    idx = txt.rfind("\n }\n}")
    if idx != -1:
        txt = txt[:idx + 1] + insert + txt[idx + 1:]
    else:
        idx2 = txt.rfind("}")
        txt = txt[:idx2] + " {\n" + insert + " }\n}\n"

    with open(path, "w", newline="\n", encoding="utf-8") as f:
        f.write(txt)
    print(f"ADDED {len(items)} water plane(s) -> {name}.et")


if __name__ == "__main__":
    for nm, pts in PLACEMENTS.items():
        inject_water(nm, pts)

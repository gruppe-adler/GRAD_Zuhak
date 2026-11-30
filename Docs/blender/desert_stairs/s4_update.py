"""After rebuilding the stones: material tiling/tint, generator widths and sink limit. usage: python s4_update.py <addon root>"""
import json
import os
import re
import sys

root = sys.argv[1]
d = os.path.join(root, "Prefabs/Rocks/StairStones/Data")
rep = json.load(open(os.path.join(d, "SP_StairStones_report.json")))
mpu = rep["m_per_uv"]
for key, repeat in (("Tan", 1.6), ("Grey", 1.6), ("Red", 2.0)):
    p = os.path.join(d, f"SP_StairStone_{key}.emat")
    s = open(p, encoding="utf-8").read()
    for i, r in ((1, repeat),):
        t = round(mpu / r, 2)
        s, n = re.subn(r"(UVTransform_%d MatUVTransform[^{]*\{\s*TilingU )[\d.]+(\s*TilingV )[\d.]+" % i,
                       lambda m: f"{m.group(1)}{t}{m.group(2)}{t}", s)
        assert n == 1, (p, i)
    if key == "Tan" and "Color_1" not in s:
        s = s.replace(" UVTransform_1", " Color_1 0.72 0.66 0.58 1\n UVTransform_1", 1)
    open(p, "w", encoding="utf-8", newline="\n").write(s)
    print("material", key, "ok")

widths = [round(rep["stones"][k]["width"], 3) for k in sorted(rep["stones"])]
p = os.path.join(root, "Scripts/Game/Generators/SP_StoneStairGeneratorEntity.c")
s = open(p, encoding="utf-8").read()
s, n = re.subn(r"(STONE_WIDTHS = \{ )[^}]*( \};)", lambda m: m.group(1) + ", ".join(str(w) for w in widths) + m.group(2), s)
assert n == 1
old = "ground - 0.025, ground + 0.04)"
if old in s:
    s = s.replace(old, "ground - 0.025, ground + 0.01)")
else:
    assert "ground - 0.025, ground + 0.01)" in s
open(p, "w", encoding="utf-8", newline="\n").write(s)
print("generator widths", widths)

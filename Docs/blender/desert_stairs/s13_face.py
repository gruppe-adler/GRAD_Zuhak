"""Front faces: own UV-mapped texture matched to the painted ground (no top-down stretching), terrain on the treads.
Stones: Sink and Row Level work in step mode. usage: python s13_face.py <s9_earth.py> <addon root>"""
import os
import random
import re
import shutil
import sys

import numpy as np
from PIL import Image

s9, root = sys.argv[1:]
backup = os.path.join(os.path.dirname(s9), "..", "backup_stones")
shutil.copy(s9, os.path.join(backup, "s9_earth_slanted.py"))

# ---- the face texture: the painted ground's own scan (red_dirt_mud), graded to the colour measured in the screenshots
REL = "Prefabs/Rocks/StairStones/Earth"
data = os.path.join(root, REL, "Data")
name = "SP_StairEarth_Ground_BCR"
Image.MAX_IMAGE_PIXELS = None
src = Image.open(os.path.join(root, "Assets/Structures/Castle3/Textures/red_dirt_mud_01_diff_4k.jpg")).convert("RGB").resize((2048, 2048), Image.LANCZOS)
lin_lut = np.where(np.arange(256) / 255 <= 0.04045, np.arange(256) / 255 / 12.92, ((np.arange(256) / 255 + 0.055) / 1.055) ** 2.4).astype(np.float32)
lin = lin_lut[np.asarray(src)]
target = np.array((0.36, 0.20, 0.10), np.float32)
out = lin * (target / lin.reshape(-1, 3).mean(0))
clipped = float((out > 1).mean())
out = np.clip(out, 0, 1)
enc = np.where(out <= 0.0031308, out * 12.92, 1.055 * np.power(out, 1 / 2.4) - 0.055)
rgba = np.dstack([(enc * 255 + 0.5).astype(np.uint8), np.full(out.shape[:2], 242, np.uint8)])    # alpha = roughness
Image.fromarray(rgba, "RGBA").save(os.path.join(data, name + ".tif"), compression="tiff_lzw")
print("texture mean", out.reshape(-1, 3).mean(0).round(3), "clipped share", round(clipped, 4))

guid = "".join(random.choice("0123456789ABCDEF") for _ in range(16))
meta = open(os.path.join(root, "Prefabs/Rocks/Cliffs/_Layers/CliffLayer_StoneTan_BCR.edds.meta"), encoding="utf-8").read()
meta = re.sub(r'Name "\{[0-9A-F]+\}[^"]*"', f'Name "{{{guid}}}{REL}/Data/{name}.edds"', meta, count=1)
mp = os.path.join(data, name + ".edds.meta")
assert not os.path.exists(mp)
open(mp, "w", encoding="utf-8", newline="\n").write(meta)

# both slots: terrain material whose own texture (vertex red = 1) is the matched ground
for slot in ("Top", "Face"):
    p = os.path.join(data, f"SP_StairEarth_{slot}.emat")
    shutil.copy(p, os.path.join(backup, f"SP_StairEarth_{slot}_before_face.emat"))
    s = open(p, encoding="utf-8").read()
    s, a = re.subn(r' BCRMap "[^"]*"', f' BCRMap "{{{guid}}}{REL}/Data/{name}.edds"', s)
    s = s.replace(" MaterialBlendUseTerrainDistance 0", " MaterialBlendUseTerrainDistance 0\n GlobalMapsUVTransform MatUVTransform {\n  TilingU 0.67\n  TilingV 0.67\n }") if "GlobalMapsUVTransform" not in s else s
    assert a == 1
    open(p, "w", encoding="utf-8", newline="\n").write(s)

# ---- mesh: near-vertical fronts, red = 0 (terrain) on the tread, fading to 1 (own texture) over the front lip
s = open(s9).read()


def swap(old, new):
    global s
    assert s.count(old) == 1, old
    s = s.replace(old, new)


swap("lean = -(0.7 + 0.5 * smooth(0.0, 0.7, outward(x))) * min(-z_rel, 0.3)\n",
     "lean = -(0.2 + 0.6 * smooth(0.0, 0.7, outward(x))) * min(-z_rel, 0.3)\n")
swap("                loop[col] = (0.0, 1.0, 1.0, 1.0)\n            else:                        # front and sides, a little darker towards the foot of the riser\n" if "front and sides, a little darker" in s and "                loop[col] = (0.0, 1.0, 1.0, 1.0)\n            else:                        #" in s else
     "            if f in topset:              # R: 1 = own dirt texture (at the front lip), 0 = the painted terrain\n",
     "            if f in topset:              # R: 1 = own texture (front lip), 0 = the painted terrain\n")
a = s.index("            if f in topset:              # R: 1 = own texture")
b = s.index("    bmesh.ops.triangulate(bm, faces=bm.faces[:])", a)
s = s[:a] + '''            if f in topset:              # R: 1 = own texture (front lip), 0 = the painted terrain
                loop[col] = (1.0 - smooth(0.015, 0.11, p.y - corner(p.x)), 1.0, 1.0, 1.0)
            else:                        # front and sides: own texture, no stretching
                loop[col] = (1.0, 1.0, 1.0, 1.0)
''' + s[b:]
swap("        pts.append((x, -0.15, z - 0.25))\n", "        pts.append((x, -0.05, z - 0.25))\n")
open(s9, "w").write(s)

# ---- generator
p = os.path.join(root, "Scripts/Game/Generators/SP_StoneStairGeneratorEntity.c")
g = open(p, encoding="utf-8").read()


def gswap(old, new):
    global g
    assert g.count(old) == 1, old
    g = g.replace(old, new)


gswap("direction * (STONE_DEPTHS[stone] * scale * 0.08)", "direction * (STONE_DEPTHS[stone] * scale * 0.2)")
gswap("position[1] = level + 0.04 - STONE_ABOVE[stone] * scale + m_fJitter * (random.RandFloat01() - 0.5) * 0.01;",
      "// Row Level 1: all tops on the tread's line; 0: stones dip with the ground where it lies lower\n"
      "\t\t\t\t\tfloat line = Math.Lerp(Math.Min(level, ground + 0.03), level, m_fRowLevel);\n"
      "\t\t\t\t\tposition[1] = line + 0.02 - STONE_ABOVE[stone] * scale - m_fSink + m_fJitter * (random.RandFloat01() - 0.5) * 0.01;")
g, n = re.subn(r'desc: "Extra depth the stones are pushed into the ground \[m\]", params: "[^"]*"',
               'desc: "Extra depth the stones are pushed into the ground (or into the step) [m]", params: "-0.05 0.25 0.005"', g)
assert n == 1
open(p, "w", encoding="utf-8", newline="\n").write(g)

m = os.path.join(root, "Docs/StoneStairGenerator.md")
d = open(m, encoding="utf-8").read()
a = d.index("- The whole piece uses `MatTerrainObject`")
b = d.index("- Build: `s9_earth.py`", a)
d = d[:a] + ("- Both slots are `MatTerrainObject`. Treads show the painted terrain (vertex colour R 0) and fade over the front lip\n"
             "  into the material's own UV-mapped texture (R 1), `SP_StairEarth_Ground_BCR`: the `red_dirt_mud` scan graded to the\n"
             "  ground colour measured in screenshots. Showing terrain on the fronts was tried: it projects from above and smears.\n"
             "  If the ground there is repainted, retune `Color` in the two emats.\n") + d[b:]
open(m, "w", encoding="utf-8", newline="\n").write(d)
print("done")

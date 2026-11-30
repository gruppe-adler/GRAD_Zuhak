"""Softer front texture, blended top and foot; stone height/forward range and gap randomness. usage: python s14_soft.py <s9_earth.py> <addon root>"""
import os
import random
import re
import shutil
import sys

import numpy as np
from PIL import Image, ImageFilter

s9, root = sys.argv[1:]
backup = os.path.join(os.path.dirname(s9), "..", "backup_stones")
Image.MAX_IMAGE_PIXELS = None
REL = "Prefabs/Rocks/StairStones/Earth"
data = os.path.join(root, REL, "Data")
bcr_path = os.path.join(data, "SP_StairEarth_Ground_BCR.tif")
shutil.copy(s9, os.path.join(backup, "s9_earth_s13.py"))
shutil.copy(bcr_path, os.path.join(backup, "SP_StairEarth_Ground_BCR_s13.tif"))

# ---- colour: the soft clay scan painted there (lehm3), contrast pulled down, graded to the measured ground
lut = np.where(np.arange(256) / 255 <= 0.04045, np.arange(256) / 255 / 12.92, ((np.arange(256) / 255 + 0.055) / 1.055) ** 2.4).astype(np.float32)
src = Image.open(os.path.join(root, "Assets/Structures/Castle3/Textures/lehm3_albedo.png")).convert("RGB")
src = src.resize((4096, 4096), Image.LANCZOS).filter(ImageFilter.GaussianBlur(0.8))
lin = lut[np.asarray(src)]
mean = lin.reshape(-1, 3).mean(0)
lin = mean + (lin - mean) * 0.7
lin *= np.array((0.35, 0.195, 0.11), np.float32) / mean
lin = np.clip(lin, 0, 1)
enc = np.where(lin <= 0.0031308, lin * 12.92, 1.055 * np.power(lin, 1 / 2.4) - 0.055)
Image.fromarray(np.dstack([(enc * 255 + 0.5).astype(np.uint8), np.full((4096, 4096), 242, np.uint8)]), "RGBA").save(bcr_path, compression="tiff_lzw")
luma = enc @ np.array((0.2126, 0.7152, 0.0722), np.float32)
print("colour: mean", lin.reshape(-1, 3).mean(0).round(3), "contrast", round(float(luma.std() / luma.mean()), 3))
del lin, enc, luma

# ---- normal: the soft sand layer, relief halved, occlusion lifted
n = np.asarray(Image.open(os.path.join(root, "Prefabs/Rocks/Cliffs/_Layers/CliffLayer_Sand_NMO.tif")).convert("RGBA"), np.float32)
out = n.copy()
out[..., 0] = 127.5 + (n[..., 0] - 127.5) * 0.45
out[..., 1] = 127.5 + (n[..., 1] - 127.5) * 0.45
out[..., 2] = 0
out[..., 3] = 255 - (255 - n[..., 3]) * 0.4
nname = "SP_StairEarth_Ground_NMO"
Image.fromarray((out + 0.5).astype(np.uint8), "RGBA").save(os.path.join(data, nname + ".tif"), compression="tiff_lzw")
del n, out
mp = os.path.join(data, nname + ".edds.meta")
assert not os.path.exists(mp)
guid = "".join(random.choice("0123456789ABCDEF") for _ in range(16))
meta = open(os.path.join(root, "Prefabs/Rocks/Cliffs/_Layers/CliffLayer_Sand_NMO.edds.meta"), encoding="utf-8").read()
meta = re.sub(r'Name "\{[0-9A-F]+\}[^"]*"', f'Name "{{{guid}}}{REL}/Data/{nname}.edds"', meta, count=1)
open(mp, "w", encoding="utf-8", newline="\n").write(meta)

for slot in ("Top", "Face"):
    p = os.path.join(data, f"SP_StairEarth_{slot}.emat")
    s = open(p, encoding="utf-8").read()
    s, a = re.subn(r' NMOMap "[^"]*"', f' NMOMap "{{{guid}}}{REL}/Data/{nname}.edds"', s)
    s, b = re.subn(r"TilingU [\d.]+\n  TilingV [\d.]+", "TilingU 0.5\n  TilingV 0.5", s)    # 4 m repeat
    assert a == 1 and b == 1
    open(p, "w", encoding="utf-8", newline="\n").write(s)

# ---- mesh: rounder lip, terrain again at the foot of the face, a small apron into the tread below
s = open(s9).read()


def swap(old, new, count=1):
    global s
    assert s.count(old) == count, (old, s.count(old))
    s = s.replace(old, new)


swap("        z -= 0.03 * lip * lip\n", "        z -= 0.045 * lip * lip\n")
swap("        lip = max(0.0, 1.0 - y / 0.09)\n", "        lip = max(0.0, 1.0 - y / 0.12)\n")
swap("    depths = [0.035, 0.08, 0.14, 0.22, SKIRT]\n", "    depths = [0.03, 0.06, 0.09, 0.12, 0.16, 0.23, SKIRT]\n")
swap(" + 0.03 * smooth(0.0, 0.25, -z_rel) + lean\n",
     " + 0.03 * smooth(0.0, 0.25, -z_rel) + lean - 0.07 * smooth(0.07, 0.17, -z_rel)\n")
swap("                loop[col] = (1.0, 1.0, 1.0, 1.0)\n",
     "                below = top(p.x, 0.0) - p.z                      # distance under the front edge\n"
     "                loop[col] = (1.0 - smooth(0.04, 0.13, below), 1.0, 1.0, 1.0)\n")
open(s9, "w").write(s)

# ---- generator
p = os.path.join(root, "Scripts/Game/Generators/SP_StoneStairGeneratorEntity.c")
g = open(p, encoding="utf-8").read()


def gswap(old, new):
    global g
    assert g.count(old) == 1, old
    g = g.replace(old, new)


g, k = re.subn(r'desc: "Extra depth the stones are pushed into the ground \(or into the step\) \[m\]", params: "[^"]*"',
               'desc: "Stone height [m]: positive pushes them down, negative lifts them", params: "-0.3 0.3 0.005"', g)
assert k == 1
gswap('\t[Attribute(defvalue: "0.7", uiwidget: UIWidgets.Slider, desc: "0 = every stone follows',
      '\t[Attribute(defvalue: "0", uiwidget: UIWidgets.Slider, desc: "Stone forward/back [m]: positive moves them out towards the front of the step, negative back into it", params: "-0.3 0.3 0.005", category: "Stones")]\n'
      '\tprotected float m_fStoneForward;\n\n'
      '\t[Attribute(defvalue: "0.02", uiwidget: UIWidgets.Slider, desc: "Each gap between stones varies by up to this much either way [m]", params: "0 0.2 0.005", category: "Stones")]\n'
      '\tprotected float m_fGapRandom;\n\n'
      '\t[Attribute(defvalue: "0.7", uiwidget: UIWidgets.Slider, desc: "0 = every stone follows')
gswap("offset += width + m_fGap;", "offset += width + m_fGap + (random.RandFloat01() - 0.5) * 2 * m_fGapRandom;")
gswap("				float yaw = direction.ToYaw() + m_fYawOffset", "				float lift = position[1];\n				float yaw = direction.ToYaw() + m_fYawOffset")
gswap("				float lift = position[1];\n", "")
marker = "				IEntitySource entity = api.CreateEntity(StonePrefab(random, stone)"
gswap(marker, "				// forward is towards the front of the step, i.e. against the climbing direction\n"
              "				position = position - direction * m_fStoneForward;\n\n" + marker)
open(p, "w", encoding="utf-8", newline="\n").write(g)

m = os.path.join(root, "Docs/StoneStairGenerator.md")
d = open(m, encoding="utf-8").read()
a = d.index("  into the material's own UV-mapped texture (R 1)")
b = d.index("  If the ground there is repainted", a)
d = d[:a] + ("  into the material's own UV-mapped texture (R 1), and back to terrain at the foot of the face.\n"
             "  `SP_StairEarth_Ground_BCR/_NMO`: the soft `lehm3` clay scan, low contrast, flat normal, graded to the ground colour\n"
             "  measured in screenshots. A sharp gravel texture was tried first and stood out (2.8x the ground's contrast).\n") + d[b:]
open(m, "w", encoding="utf-8", newline="\n").write(d)
print("done")

"""CliffLayer_ScreeWarm_BCR: the Scree (red_laterite_soil_stones) albedo scaled to the mean colour of RockPorous."""
import numpy as np, sys, os, re, random
from PIL import Image
cl = sys.argv[1]; L = cl + "/_Layers"
dst = L + "/CliffLayer_ScreeWarm_BCR.tif"
if os.path.exists(dst): sys.exit("exists already")
src = np.asarray(Image.open(L + "/CliffLayer_Scree_BCR.tif"))
lin = lambda v: np.where(v <= 0.04045, v / 12.92, ((v + 0.055) / 1.055) ** 2.4)
enc = lambda v: np.where(v <= 0.0031308, v * 12.92, 1.055 * np.power(v, 1 / 2.4) - 0.055)
lut = lin(np.arange(256) / 255.0).astype(np.float32)
rgb = lut[src[..., :3]]
mean = rgb.reshape(-1, 3).mean(0)
target = np.array([0.3028, 0.1177, 0.0631])
out = np.clip(rgb * (target / mean).astype(np.float32), 0, 1)
print("gain", (target / mean).round(2), "clipped share", round(float((rgb * target / mean > 1).mean()), 4), "new mean", out.reshape(-1, 3).mean(0).round(3))
rgba = np.dstack([(enc(out) * 255 + 0.5).astype(np.uint8), src[..., 3]])
Image.fromarray(rgba, "RGBA").save(dst, compression="tiff_lzw")
guid = "".join(random.choice("0123456789ABCDEF") for _ in range(16))
meta = open(L + "/CliffLayer_Scree_BCR.edds.meta", encoding="utf-8").read()
meta = re.sub(r'Name "\{[0-9A-F]+\}[^"]*"', f'Name "{{{guid}}}Prefabs/Rocks/Cliffs/_Layers/CliffLayer_ScreeWarm_BCR.edds"', meta, count=1)
open(L + "/CliffLayer_ScreeWarm_BCR.edds.meta", "w", encoding="utf-8", newline="\n").write(meta)
emat = cl + "/Stairs_DesertStone_01/Data/Stairs_DesertStone_01.emat"
s = open(emat).read()
s = re.sub(r' BCR_1 "[^"]*"', f' BCR_1 "{{{guid}}}Prefabs/Rocks/Cliffs/_Layers/CliffLayer_ScreeWarm_BCR.edds"', s)
s = re.sub(r' NMO_1 "[^"]*"', ' NMO_1 "{5AA05137943156AA}Prefabs/Rocks/Cliffs/_Layers/CliffLayer_Scree_NMO.edds"', s)
open(emat, "w", newline="\n").write(s)
print("guid", guid)

import numpy as np
import sys
from PIL import Image

w, d = sys.argv[1:]
for src, name, mode in (("st_mask.npy", "SP_StairStones_MASK.tif", "RGB"), ("st_nmo.npy", "SP_StairStones_NMO.tif", "RGBA")):
    a = np.clip(np.load(w + "/" + src).astype(np.float32), 0, 1)[::-1]
    Image.fromarray((a * 255 + 0.5).astype(np.uint8), mode).save(d + "/Data/" + name, compression="tiff_lzw")
print("written")

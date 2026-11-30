import numpy as np, sys
from PIL import Image
w, out = sys.argv[1:]
def save(a, path, mode):
    a = np.clip(a.astype(np.float32), 0, 1)[::-1]            # Blender rows run bottom-up
    Image.fromarray((a * 255 + 0.5).astype(np.uint8), mode).save(path, compression="tiff_lzw")
save(np.load(w + "/mask.npy"), out + "/Stairs_DesertStone_01_MASK.tif", "RGB")
save(np.load(w + "/nmo.npy"), out + "/Stairs_DesertStone_01_NMO.tif", "RGBA")
Image.open(out + "/Stairs_DesertStone_01_MASK.tif").resize((900, 900)).save(w + "/mask_small.png")
Image.open(out + "/Stairs_DesertStone_01_NMO.tif").convert("RGB").resize((900, 900)).save(w + "/nmo_small.png")
print("written")

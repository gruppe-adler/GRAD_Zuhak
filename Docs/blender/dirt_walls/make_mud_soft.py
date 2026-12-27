"""Calmer version of the wall earth (DirtWallLayer_Mud -> DirtWallLayer_MudSoft): python make_mud_soft.py <mud folder> <out folder>

The same scan, no paint: cracks shallower and less dark, and the few things the eye finds again at every joint (white pebbles, the deepest
cracks, brighter and darker areas) levelled out. The mean colour stays. Read with PIL: cv2 multiplies the colour by the alpha of these files."""
import sys

import numpy as np
from PIL import Image

SRC, OUT = sys.argv[1], sys.argv[2]
DARK, DARK_MAX = 0.95, 0.40      # fine grain stays, only the strong cracks are held back: share kept, and the most one may darken
BRIGHT_MAX = 0.18                # the same for pebbles
LEVEL = 0.65                     # share of the large light and dark areas taken out
RELIEF, RELIEF_MAX = 0.95, 0.55  # the same for the slopes of the relief


def blur(a, sigma):
    """Gaussian on a tiling picture."""
    f = [np.exp(-2 * (np.pi * np.fft.fftfreq(n) * sigma) ** 2) for n in a.shape[:2]]
    return np.real(np.fft.ifft2(np.fft.fft2(a, axes=(0, 1)) * (f[0][:, None] * f[1])[..., None], axes=(0, 1)))


def limit(x, share, top):
    return top * np.tanh(x * share / top)


rgba = np.asarray(Image.open(SRC + "/DirtWallLayer_Mud_BCR.tif").convert("RGBA")).astype(np.float64) / 255
rgb, rough = rgba[..., :3], rgba[..., 3:]
lin = np.where(rgb <= 0.04045, rgb / 12.92, ((rgb + 0.055) / 1.055) ** 2.4)
mean = lin.mean((0, 1))
near, far = np.maximum(blur(lin, 45), 1e-4), np.maximum(blur(lin, 220), 1e-4)
grey = (lin / near).mean(-1, keepdims=True)
tone = np.where(grey < 1, 1 - limit(1 - grey, DARK, DARK_MAX), 1 + limit(grey - 1, 0.95, BRIGHT_MAX))
hue = np.clip((lin / near) / np.maximum(grey, 1e-3), 0.88, 1.12)          # blue and white specks lose their own colour
area = near / far * (far / mean) ** (1 - LEVEL)
lin = mean * area ** (1 - 0.5 * LEVEL) * tone * hue
lin *= mean / lin.mean((0, 1))
rgb = np.where(lin <= 0.0031308, lin * 12.92, 1.055 * np.clip(lin, 0, 1) ** (1 / 2.4) - 0.055)
Image.fromarray((np.clip(np.concatenate([rgb, rough], -1), 0, 1) * 255 + 0.5).astype(np.uint8), "RGBA").save(OUT + "/DirtWallLayer_MudSoft_BCR.tif", compression="tiff_lzw")

nmo = np.asarray(Image.open(SRC + "/DirtWallLayer_Mud_NMO.tif").convert("RGBA")).astype(np.float64) / 255
xy = nmo[..., :2] * 2 - 1
size = np.maximum(np.hypot(xy[..., 0], xy[..., 1])[..., None], 1e-6)
nmo[..., :2] = (xy / size * limit(size, RELIEF, RELIEF_MAX) + 1) / 2
nmo[..., 3] = 1 - limit(1 - nmo[..., 3], 0.85, 0.5)
Image.fromarray((np.clip(nmo, 0, 1) * 255 + 0.5).astype(np.uint8), "RGBA").save(OUT + "/DirtWallLayer_MudSoft_NMO.tif", compression="tiff_lzw")
print("mean colour", mean.round(3), "darkest 1 % of the tone", np.percentile(grey, 1).round(2), "->", np.percentile(tone, 1).round(2),
      "mean slope", size.mean().round(3), "->", limit(size, RELIEF, RELIEF_MAX).mean().round(3))

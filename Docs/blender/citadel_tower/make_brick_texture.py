"""Packs the mud-brick surface layer of CitadelTower_01 (CC0 scan: Poly Haven clay_block_wall, 2 m square).

    python -I make_brick_texture.py <source_dir>      (<source_dir>/clay_block_wall/: Diffuse, nor_dx, Rough, AO)

The scan is brown; it is graded so bricks sit a little lighter and warmer than the red mud mortar.
BCR: RGB = albedo, A = roughness.  NMO: R = normal X, G = normal Y (DirectX), B = metal (0), A = AO.
"""
import glob, os, sys

import numpy as np
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.normpath(os.path.join(HERE, "..", "..", "..", "Prefabs", "Structures", "CitadelTower_01", "_Layers"))
STEM = "CitadelTowerLayer_MudBrick"
# mean albedo wanted (linear): the mortar layer with its tint is about (0.21, 0.08, 0.05)
TARGET = (0.262, 0.110, 0.062)
# softened: the cracks should only just set bricks apart, and stretched brick sides should not smear
CONTRAST, RELIEF = 0.62, 0.60


def read(src, key):
    a = np.array(Image.open(glob.glob(os.path.join(src, "clay_block_wall", key + ".*"))[0]))
    top = 65535.0 if a.dtype != np.uint8 else 255.0
    return a.astype(np.float32) / top


def to_linear(v):
    return np.where(v <= 0.04045, v / 12.92, ((v + 0.055) / 1.055) ** 2.4)


def to_srgb(v):
    return np.where(v <= 0.0031308, v * 12.92, 1.055 * np.maximum(v, 0) ** (1 / 2.4) - 0.055)


def grey(a):
    return a if a.ndim == 2 else a[..., 0]


def save(name, rgb, alpha):
    rgba = (np.clip(np.dstack([rgb, alpha]), 0, 1) * 255 + 0.5).astype(np.uint8)
    path = os.path.join(OUT, "%s_%s.tif" % (STEM, name))
    Image.fromarray(rgba, "RGBA").save(path, compression="tiff_lzw")
    print("saved", path, rgba.shape[:2])


def main(src):
    os.makedirs(OUT, exist_ok=True)
    colour = to_linear(read(src, "Diffuse")[..., :3])
    mean = colour.reshape(-1, 3).mean(0)
    colour = colour * (np.array(TARGET, np.float32) / mean)
    print("scan mean (linear)", mean.round(3), "-> graded", colour.reshape(-1, 3).mean(0).round(3))
    colour = np.array(TARGET, np.float32) + (colour - np.array(TARGET, np.float32)) * CONTRAST
    normal = read(src, "nor_dx")[..., :2]
    normal = 0.5 + (normal - 0.5) * RELIEF
    ao = grey(read(src, "AO"))
    save("BCR", to_srgb(np.clip(colour, 0, 1)), grey(read(src, "Rough")))
    save("NMO", np.dstack([normal[..., 0], normal[..., 1], np.zeros_like(ao)]), ao)


if __name__ == "__main__":
    main(sys.argv[1])

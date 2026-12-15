"""Gate timber ends: DirtWallLayer_WoodEnd_{BCR,NMO}.tif, two sawn cuts of real logs stacked in one 1024 x 1024 atlas.

usage: python -I make_end_grain.py <ambientCG dir with TreeEnd004/ and TreeEnd005/, 2K-JPG unzipped> <out dir (staging tex)>

Upper half = lintel end at the low end (TreeEnd005, weathered, with radial drying checks), lower half = lintel end
at the high end (TreeEnd004). Each cell is 1024 x 512 for a cut of about 32 x 16 cm, so more than 3000 px/m.
The scans are graded towards the sun-bleached gate timber (DirtWallLayer_Wood): less saturated, darker, greyer
towards the rim. gate_frame.py maps the end caps into these two cells.
"""
import os
import sys

import numpy as np
from PIL import Image, ImageFilter

SRC, OUT = sys.argv[1], sys.argv[2]
CELL = (1024, 512)
SATURATION = 0.55                     # the fresh cut is weathered: silver
TARGET = np.array((0.51, 0.485, 0.45), np.float32)   # mean colour of an end: a little darker than the side grain (0.59 0.57 0.54)
BLEND = 150                           # px (about 5 cm) over which the rim of an end turns into the side grain
LUMA = np.array((0.2126, 0.7152, 0.0722), np.float32)


def read(tree, kind):
    path = os.path.join(SRC, tree, f"{tree}_2K-JPG_{kind}.jpg")
    return np.asarray(Image.open(path).convert("RGB"), np.float32) / 255.0


def crop(a, x0, y0, w, h):
    window = a[y0:y0 + h, x0:x0 + w]
    img = Image.fromarray((np.clip(window, 0, 1) * 255 + 0.5).astype(np.uint8))
    return np.asarray(img.resize(CELL, Image.LANCZOS), np.float32) / 255.0


def _smooth(t):
    return t * t * (3 - 2 * t)


def side_grain(kind, seed):
    """A cell-sized piece of the gate's own side grain, so that the rim of the end can turn into it."""
    img = np.asarray(Image.open(os.path.join(OUT, f"DirtWallLayer_Wood_{kind}.tif")).convert("RGBA"), np.float32) / 255.0
    rng = np.random.RandomState(seed)
    x0, y0 = rng.randint(0, 2048 - 1024), rng.randint(0, 2048 - 512)
    return img[y0:y0 + CELL[1], x0:x0 + CELL[0]]


def cell(tree, centre, width, rotate, seed):
    """One graded cell: colour, roughness, normal (DirectX), ao."""
    height = width // 2
    x0, y0 = centre[0] - width // 2, centre[1] - height // 2
    # rotated windows would need a bigger crop; the scans are rotated whole instead
    colour = read(tree, "Color")
    rough = read(tree, "Roughness")[..., :1].repeat(3, 2)
    normal = read(tree, "NormalGL")
    if rotate:
        colour, rough, normal = (np.rot90(a, rotate) for a in (colour, rough, normal))
    colour, rough, normal = (crop(a, x0, y0, width, height) for a in (colour, rough, normal))
    luma = colour @ LUMA
    colour = luma[..., None] + (colour - luma[..., None]) * SATURATION
    colour = colour * (TARGET / colour.reshape(-1, 3).mean(0))
    mean = colour.reshape(-1, 3).mean(0)
    colour = np.clip(mean + (colour - mean) * 1.3, 0.0, 1.0)     # the growth rings should read from a distance
    yy, xx = np.mgrid[0:CELL[1], 0:CELL[0]].astype(np.float32)
    rim = np.minimum.reduce([xx, CELL[0] - 1 - xx, (yy), (CELL[1] - 1 - yy)]) / 90.0
    rim = np.clip(rim, 0.0, 1.0)
    edge = np.clip((np.minimum.reduce([xx, CELL[0] - 1 - xx, yy, CELL[1] - 1 - yy]) - 40) / BLEND, 0.0, 1.0)   # the rim of the cut sits about 55 px inside the cell
    edge = 1.0 - _smooth(edge)          # 1 at the border of the cell, 0 inside
    rng = np.random.RandomState(seed)
    stain = np.asarray(Image.fromarray((rng.rand(16, 32) * 255).astype(np.uint8)).resize(CELL, Image.BICUBIC),
                       np.float32) / 255.0
    grey = np.clip(0.30 * (1 - rim) + 0.22 * stain, 0, 1)[..., None]     # the rim and some patches weather greyer
    colour = colour * (1 - grey * 0.30) + luma[..., None] * grey * 0.15
    normal[..., 1] = 1.0 - normal[..., 1]                                # GL -> DirectX
    soft = np.asarray(Image.fromarray((luma * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(5)),
                      np.float32) / 255.0
    ao = np.clip(1.0 - np.maximum(soft - luma, 0.0) * 3.0, 0.5, 1.0)
    # the rim becomes the side grain: no hard line where one material ends and the other begins
    bcr, nmo = side_grain("BCR", seed), side_grain("NMO", seed + 7)
    e = edge[..., None] * 0.85
    colour = colour * (1 - e) + bcr[..., :3] * e
    rough_out = rough[..., 0] * (1 - edge * 0.85) + bcr[..., 3] * edge * 0.85
    normal = normal * (1 - e) + nmo[..., :3] * e
    ao = ao * (1 - edge * 0.85) + nmo[..., 3] * edge * 0.85
    return colour, rough_out, normal, ao


def save(name, rgb, alpha):
    rgba = np.dstack([rgb[..., :3], alpha])
    path = os.path.join(OUT, f"DirtWallLayer_{name}.tif")
    Image.fromarray((np.clip(rgba, 0, 1) * 255 + 0.5).astype(np.uint8), "RGBA").save(path, compression="tiff_lzw")
    print("saved", path)


# 005: disc 61..2006 x 101..1897; 004: 119..1903 x 120..1912. The windows stay inside the discs.
cells = [cell("TreeEnd005", (1010, 1010), 1500, 0, 1), cell("TreeEnd004", (1000, 1010), 1400, 1, 2)]
colour = np.concatenate([c[0] for c in cells], 0)
rough = np.concatenate([c[1] for c in cells], 0)
normal = np.concatenate([c[2] for c in cells], 0)
ao = np.concatenate([c[3] for c in cells], 0)
save("WoodEnd_BCR", colour, rough)
save("WoodEnd_NMO", np.dstack([normal[..., 0], normal[..., 1], np.zeros_like(ao)]), ao)

"""Packs the scanned wood of CitadelTower_01 into Enfusion BCR / NMO textures.

    python -I make_wood_textures.py <source_dir>

Sources (both CC0 photo scans), 2K PNG:
  <source_dir>/TreeEnd002/      ambientCG TreeEnd002, unzipped (the sawn cut with growth rings and bark rim)
  <source_dir>/bark_willow_02/  Poly Haven bark_willow_02: Diffuse, nor_dx, Rough, AO (the beam sides)

BCR: RGB = albedo, A = roughness.  NMO: R = normal X, G = normal Y (DirectX), B = metal (0), A = AO.
Also writes wood_end_outline.json: the radius of the cut disc per angle in UV units, which the beam
builder uses to map each end onto the bark rim.
"""
import glob, json, math, os, sys

import numpy as np
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.normpath(os.path.join(HERE, "..", "..", "..", "Prefabs", "Structures", "CitadelTower_01"))
NAME = "CitadelTower_01"
END_RES, BARK_RES = 1024, 2048
# the fresh scan is weathered a little: old, sun-bleached cuts are greyer and darker
END_SATURATION, END_VALUE = 0.80, 0.60


def read(path):
    """Any PNG as float 0..1, (h, w) or (h, w, c)."""
    a = np.array(Image.open(path))
    top = 65535.0 if a.dtype != np.uint8 else 255.0
    return a.astype(np.float32) / top


def grey(a):
    return a if a.ndim == 2 else a[..., 0]


def resize(a, res):
    planes = [a] if a.ndim == 2 else [a[..., i] for i in range(a.shape[2])]
    done = [np.array(Image.fromarray(p.astype(np.float32), "F").resize((res, res), Image.LANCZOS)) for p in planes]
    return np.clip(done[0] if a.ndim == 2 else np.stack(done, -1), 0.0, 1.0)


def save(tag, rgb, alpha):
    rgba = np.dstack([rgb[..., :3], alpha])
    path = os.path.join(OUT, "%s_%s.tif" % (NAME, tag))
    Image.fromarray((np.clip(rgba, 0, 1) * 255 + 0.5).astype(np.uint8), "RGBA").save(path, compression="tiff_lzw")
    print("saved", path, rgba.shape[:2])


def fill_outside(a, inside):
    """Grow the disc colours into the surroundings so mip maps do not pull in background."""
    a = a.copy()
    done = inside.copy()
    while not done.all():
        total = np.zeros_like(a)
        count = np.zeros(done.shape, np.float32)
        for shift, axis in ((1, 0), (-1, 0), (1, 1), (-1, 1)):
            d = np.roll(done, shift, axis)
            total += np.roll(a * done[..., None], shift, axis)
            count += d
        grow = ~done & (count > 0)
        a[grow] = total[grow] / count[grow][:, None]
        done |= grow
    return a


def outline(inside, steps=96):
    """Radius from the disc centre to its edge per angle (counter-clockwise, v up), in UV units."""
    ys, xs = np.nonzero(inside)
    cx, cy = xs.mean(), ys.mean()
    h, w = inside.shape
    radii = []
    for i in range(steps):
        a = i / steps * 2 * math.pi
        last, gap = 0, 0
        for r in range(1, w):
            x, y = int(cx + r * math.cos(a)), int(cy - r * math.sin(a))
            if not (0 <= x < w and 0 <= y < h):
                break
            if inside[y, x]:
                last, gap = r, 0
            else:
                gap += 1
                if gap > 6:
                    break
        radii.append(last * 0.985 / w)
    return [(cx + 0.5) / w, 1.0 - (cy + 0.5) / h], radii


def wood_end(src):
    def one(kind):
        return read(glob.glob(os.path.join(src, "TreeEnd002", "*_%s.png" % kind))[0])

    opacity = grey(one("Opacity"))
    ys, xs = np.nonzero(opacity > 0.5)
    side = int(max(xs.max() - xs.min(), ys.max() - ys.min()) * 1.03)
    x0 = int((xs.max() + xs.min() - side) // 2)
    y0 = int((ys.max() + ys.min() - side) // 2)

    def crop(a):
        pad = side
        wide = np.pad(a, ((pad, pad), (pad, pad)) + (((0, 0),) if a.ndim == 3 else ()), mode="edge")
        return resize(wide[y0 + pad:y0 + pad + side, x0 + pad:x0 + pad + side], END_RES)

    inside = crop(opacity) > 0.9
    colour = crop(one("Color")[..., :3])
    luma = colour @ np.array((0.2126, 0.7152, 0.0722), np.float32)
    colour = (luma[..., None] + (colour - luma[..., None]) * END_SATURATION) * END_VALUE
    colour = fill_outside(colour, inside)
    rough = fill_outside(crop(grey(one("Roughness")))[..., None], inside)[..., 0]
    normal = fill_outside(crop(one("NormalDX")[..., :3]), inside)
    # no AO map in this scan: take it from the dark cracks of the height map
    height = crop(grey(one("Displacement")))
    soft = resize(resize(height, END_RES // 32), END_RES)
    ao = np.clip(1.0 - np.maximum(soft - height, 0.0) * 4.0, 0.45, 1.0)
    save("WoodEnd_BCR", colour, rough)
    save("WoodEnd_NMO", np.dstack([normal[..., 0], normal[..., 1], np.zeros_like(ao)]), ao)
    centre, radii = outline(inside)
    with open(os.path.join(HERE, "wood_end_outline.json"), "w") as f:
        json.dump({"centre": centre, "radii": [round(r, 5) for r in radii]}, f)
    print("outline radius %.3f .. %.3f" % (min(radii), max(radii)))


def bark(src):
    def one(key):
        return resize(read(glob.glob(os.path.join(src, "bark_willow_02", key + ".*"))[0]), BARK_RES)

    colour = one("Diffuse")[..., :3]
    normal = one("nor_dx")
    rough = grey(one("Rough"))
    ao = grey(one("AO"))
    save("Bark_BCR", colour, rough)
    save("Bark_NMO", np.dstack([normal[..., 0], normal[..., 1], np.zeros_like(ao)]), ao)


if __name__ == "__main__":
    wood_end(sys.argv[1])
    bark(sys.argv[1])

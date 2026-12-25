"""Poplar 6: the four bark sheets of the poplars and the tint of every tree (system Python with numpy + Pillow).

    python p6_barkset.py [output folder]          default: the stage folder

GZ_Poplar_Bark[_VarB/_VarC/_VarD]_BCR.tif  RGB albedo, A roughness
GZ_Poplar_Bark[_VarB/_VarC/_VarD]_NMO.tif  R normal x, G normal y (DirectX), B 0, A ambient occlusion

All four come from the scans of the purchased tree (trunk, bark1); they differ in the part of the scan, its
direction and the tone. p6_textures.py uses tone() and TREES for the trunks on the billboards, p6_wb.py for the emats.

Brightness: a wood of light trunks reads as white stripes from afar, so the mean is set as a number (TARGET), next to the
vanilla poplar bark (linear 0.10); do not judge it by a render. Contrast in the albedo is held down, broad light and dark
patches most of all; the fine relief of the photo goes into the normal, occlusion and roughness instead.
"""
import json
import os
import sys
import numpy as np
from PIL import Image

HOME = os.path.expanduser("~").replace("\\", "/")
WORK = os.environ.get("GZ_POPLAR_WORK", HOME + "/Documents/GZ_Poplar_work")
SRC = (HOME + "/Downloads/Poplar 6 - Populus nigra (6,6m - 8,6m)/"
       "Poplar 6 -  Populus nigra (6,6m - 8,6m)/textures/")
SIZE = 2048
STRIP = int(0.69 * SIZE)  # the limbs' part of the sheet starts here
LUMA = np.array((0.2126, 0.7152, 0.0722), np.float32)

# linear mean luminance and tint (linear, normalised to luminance 1) of each sheet
VARIANTS = {"A": dict(file="Bark", target=0.112, tint=(1.03, 1.00, 0.84)),        # grey, a touch of green
            "B": dict(file="Bark_VarB", target=0.098, tint=(1.09, 0.985, 0.76)),  # grey-brown, older
            "C": dict(file="Bark_VarC", target=0.122, tint=(1.01, 1.004, 0.80)),  # grey-green, younger and smoother
            "D": dict(file="Bark_VarD", target=0.105, tint=(1.04, 1.00, 0.84))}  # neutral grey, scarred
# sheet and emat Color (vanilla trunks use it too; only values up to 1 count) of every tree
TREES = {"GZ_Poplar_2m": ("C", (0.99, 1.00, 0.95)), "GZ_Poplar_3m": ("A", (1.00, 0.98, 0.93)),
         "GZ_Poplar_4m": ("C", (0.94, 0.94, 0.92)), "GZ_Poplar_5m": ("D", (0.97, 0.98, 0.93)),
         "GZ_Poplar_6m": ("C", (1.00, 0.98, 0.94)), "GZ_Poplar_6m_Bent": ("A", (0.93, 0.95, 0.90)),
         "GZ_Poplar_6m_Stem40": ("D", (1.00, 0.98, 0.95)), "GZ_Poplar_7m": ("B", (0.98, 1.00, 0.97)),
         "GZ_Poplar_7m_Bent": ("D", (0.94, 0.93, 0.90)), "GZ_Poplar_7m_Stem45": ("A", (0.98, 1.00, 0.96)),
         "GZ_Poplar_8m": ("A", (1.00, 0.99, 0.97)), "GZ_Poplar_8m_Bent": ("B", (0.95, 0.95, 0.95)),
         "GZ_Poplar_8m_Out40": ("D", (0.96, 0.98, 0.94)), "GZ_Poplar_8m_Stem50": ("C", (0.94, 0.95, 0.90)),
         "GZ_Poplar_9m": ("D", (1.00, 0.97, 0.92)), "GZ_Poplar_9m_Bent": ("C", (0.97, 0.96, 0.94)),
         "GZ_Poplar_9m_Stem35": ("B", (1.00, 1.00, 1.00)), "GZ_Poplar_12m": ("A", (0.94, 0.94, 0.93)),
         "GZ_Poplar_12m_Out50": ("B", (0.98, 0.96, 0.92)), "GZ_Poplar_12m_Stem55": ("D", (0.98, 1.00, 0.99)),
         "GZ_Poplar_14m_Out55": ("C", (0.95, 0.96, 0.94)), "GZ_Poplar_14m_Stem60": ("B", (0.96, 0.98, 0.94)),
         "GZ_Poplar_15m": ("D", (0.93, 0.95, 0.93)), "GZ_Poplar_16m_Stem65": ("A", (0.97, 0.95, 0.91)),
         "GZ_Poplar_18m_Stem70": ("C", (0.91, 0.92, 0.88)), "GZ_Poplar_Forked": ("B", (1.00, 0.97, 0.94)),
         "GZ_Poplar_Pollard": ("A", (0.96, 0.97, 0.90))}

CHROMA = 0.45             # how much of the photo's own colour differences stays
BROAD, FINE = 0.50, 0.75  # how much of the photo's contrast (log luminance) stays: patches / grain
BROAD_PX = 40             # what is wider than this counts as a patch
LIMIT = 0.75              # grain runs softly into this many e-folds off the mean: no white grains, no black holes
SOURCE_NORMAL, PHOTO_RELIEF = 1.8, 1.15  # gain on the scan's (flat) normal map, slope from the photo's grain
ROUGH = (0.80, 0.94)      # vanilla poplar bark: 0.97; glossier bark lights up white at a low sun


def to_linear(x):
    return np.where(x <= 0.04045, x / 12.92, ((x + 0.055) / 1.055) ** 2.4).astype(np.float32)


def to_srgb(x):
    return np.where(x <= 0.0031308, x * 12.92, 1.055 * np.maximum(x, 0) ** (1 / 2.4) - 0.055).astype(np.float32)


def u8(x):
    return (np.clip(x, 0, 1) * 255 + 0.5).astype(np.uint8)


def blur(image, sigma, wrap_rows=True):
    """Gaussian blur; runs around the trunk, and along it only where the picture repeats."""
    pad = 0 if wrap_rows else min(int(4 * sigma), image.shape[0] - 1)
    a = np.pad(image, ((pad, pad), (0, 0)), mode='reflect') if pad else image
    fy, fx = np.fft.fftfreq(a.shape[0])[:, None], np.fft.rfftfreq(a.shape[1])[None]
    out = np.fft.irfft2(np.fft.rfft2(a) * np.exp(-2 * (np.pi * sigma) ** 2 * (fx ** 2 + fy ** 2)), s=a.shape)
    return (out[pad:-pad] if pad else out).astype(np.float32)


def tone(linear, variant, colour=(1, 1, 1), reference=None):
    """Photo colours (linear) -> the variant's tone. reference: mean luminance that lands on the target."""
    v = VARIANTS[variant]
    tint = np.array(v["tint"], np.float32)
    tint /= tint @ LUMA
    grey = (linear @ LUMA)[..., None]
    own = 1 + (linear / np.maximum(grey, 1e-4) - 1) * CHROMA
    return grey / (reference or grey.mean()) * v["target"] * np.clip(own, 0.6, 1.5) * tint * np.array(colour, np.float32)


def finish(photo, normal, variant, wrap_rows):
    """(BCR, NMO) of one column, rows running up the tree; normal: slopes (x to the right, y up)."""
    photo = np.maximum(photo, 0.004)  # the resize overshoots below zero next to bright grains
    log = np.log(photo @ LUMA)
    broad = blur(log, BROAD_PX, wrap_rows)
    grain = log - broad
    level = (broad - broad.mean()) * BROAD + LIMIT * np.tanh(grain * FINE / LIMIT)
    wanted = np.exp(level)
    flat = photo / (photo @ LUMA)[..., None] * wanted[..., None]
    bcr = to_srgb(tone(flat, variant))
    # height: cracks and pits are dark, ridges light; two scales, without the single-pixel noise of the photo
    height = np.tanh(0.6 * blur(grain, 1.0, wrap_rows)) + np.tanh(0.9 * (blur(grain, 5, wrap_rows)))
    dx = (np.roll(height, -1, 1) - np.roll(height, 1, 1)) / 2
    dy = (np.roll(height, -1, 0) - np.roll(height, 1, 0)) / 2
    if not wrap_rows:
        dy[0], dy[-1] = dy[1], dy[-2]
    slope_x = normal[..., 0] * SOURCE_NORMAL - dx * PHOTO_RELIEF
    slope_y = normal[..., 1] * SOURCE_NORMAL - dy * PHOTO_RELIEF
    length = np.sqrt(slope_x ** 2 + slope_y ** 2 + 1)
    hollow = np.clip(-blur(grain, 2.5, wrap_rows), 0, 1.2)
    ao = np.clip(1 - 0.55 * hollow, 0.45, 1)
    rough = np.clip(0.87 + 0.05 * np.tanh(-1.2 * grain), *ROUGH)
    nmo = np.dstack([slope_x / length * 0.5 + 0.5, 0.5 - slope_y / length * 0.5, np.zeros_like(ao), ao])
    return np.dstack([bcr, rough]).astype(np.float32), nmo.astype(np.float32)


def load(diff, normal, size):
    """Photo (linear colour) and its normal map as slopes, rows top-down, as one 5-channel picture."""
    c = to_linear(np.asarray(Image.open(SRC + diff).convert("RGB").resize(size, Image.LANCZOS), np.float32) / 255)
    n = np.asarray(Image.open(SRC + normal).convert("RGB").resize(size, Image.LANCZOS), np.float32) / 255 * 2 - 1
    return np.dstack([c, n[..., :2] / np.maximum(n[..., 2:], 0.3)]).astype(np.float32)


def lookup(photo, uvs):
    """Bilinear samples of a photo (rows top-down) at UVs (v up)."""
    h, w = photo.shape[:2]
    x = np.clip(np.nan_to_num(uvs[..., 0]) * w - 0.5, 0, w - 1.001)
    y = np.clip((1.0 - np.nan_to_num(uvs[..., 1])) * h - 0.5, 0, h - 1.001)
    x0, y0 = x.astype(int), y.astype(int)
    fx, fy = (x - x0)[..., None], (y - y0)[..., None]
    top = photo[y0, x0] * (1 - fx) + photo[y0, x0 + 1] * fx
    low = photo[y0 + 1, x0] * (1 - fx) + photo[y0 + 1, x0 + 1] * fx
    return (top * (1 - fy) + low * fy).astype(np.float32)


def mirrored(a):
    a = a[:, ::-1].copy()
    a[..., 3] *= -1
    return a


def closed(a, rows, axis):
    """The first len - rows lines of a picture, made to repeat by fading its surplus end into its start."""
    a = np.moveaxis(a, axis, 0)
    n = len(a) - rows
    out = a[:n].copy()
    t = np.linspace(0, 1, rows, dtype=np.float32).reshape(-1, *[1] * (a.ndim - 1))
    out[:rows] = a[n:] * (1 - t) + a[:rows] * t
    return np.moveaxis(out, 0, axis)


def two_tiles(tile, turn, fade=60):
    """The tile twice, the upper one turned around the trunk: it repeats only half as often, and nowhere in rows."""
    a = np.vstack([tile, tile])
    b = np.roll(a, turn, 1)
    rows = np.arange(len(a))
    half = len(tile)
    t = np.clip(np.minimum(rows - half, len(a) - 1 - rows) / fade, 0, 1).astype(np.float32)[:, None, None]
    return a * (1 - t) + b * t


def mended(column, uv, photo_empty):
    """Fill what the projection got wrong: rays that met the empty part of the photo or flicker between two islands."""
    step = np.abs(uv - np.roll(uv, 1, 1)).max(2) > 0.02
    flicker = blur(step.astype(np.float32), 3, False) > 0.09
    empty = lookup(photo_empty[..., None], uv)[..., 0] > 0.02
    soft = np.clip(blur((flicker | empty | np.isnan(uv[..., 0])).astype(np.float32), 4, False) * 5, 0, 1)[..., None]
    beside = np.roll(column, 75, 1)
    print("mended %.2f %% of the foot column" % (100 * float((soft > 0.5).mean())))
    return column * (1 - soft) + beside * soft


def resize(a, width, rows):
    return np.dstack([np.asarray(Image.fromarray(a[..., i], "F").resize((width, rows), Image.LANCZOS))
                      for i in range(a.shape[2])])


def main(out_dir):
    Image.MAX_IMAGE_PIXELS = None
    layout = json.load(open(WORK + "/atlas/bark_layout.json"))
    uv = np.load(WORK + "/atlas/bark_map.npz")['foot']
    width, pad, rows, foot_m = layout['width'], layout['pad'], layout['sheet'], layout['foot_m']
    trunk = load("Poplar_V6_trunk_diff.jpg", "Poplar_V6_trunk_normal.jpg", (4096, 4096))
    empty = (trunk[..., :3].max(2) < 0.0015).astype(np.float32)
    empty = (blur(empty, 4) > 0.6).astype(np.float32)
    foot = mended(lookup(trunk, uv), uv, empty)  # rows run up the tree from here on
    del trunk
    bark1 = load("Poplar_V6_bark1 diff.jpg", "Poplar_V6_bark1 normal.jpg", (width, rows // 2))[::-1]
    limb1 = load("Poplar_V6_bark1 diff.jpg", "Poplar_V6_bark1 normal.jpg", (SIZE - STRIP, rows // 2))[::-1]
    limb1 = np.vstack([limb1, limb1])
    # the calm stretch of the trunk above its furrowed foot, turned away from the foot below it
    a, b = int(0.50 / foot_m * rows), int(1.27 / foot_m * rows)
    band = mirrored(resize(closed(foot[a:b], int(0.13 / foot_m * rows), 0), width, rows // 2))
    recipes = {"A": (foot, two_tiles(bark1, 210), limb1, foot_m - layout['fade_m']),
               "B": (mirrored(foot), two_tiles(np.roll(mirrored(bark1), (rows // 5, 170), (0, 1)), 330), mirrored(limb1), 1.8),
               "C": (np.roll(foot, 230, 1), two_tiles(np.roll(bark1, (rows // 7, 90), (0, 1)), 430), limb1, 0.75),
               "D": (foot, two_tiles(np.roll(band, width // 3, 1), 260), mirrored(limb1), 1.2)}
    z = (np.arange(rows) + 0.5) / rows * foot_m
    index = np.floor(((z - foot_m) / layout['stem_m']) % 1.0 * rows).astype(int) % rows
    os.makedirs(out_dir, exist_ok=True)
    for name, (low, stem, limb, fade_from) in recipes.items():
        stem_maps, limb_maps = finish(stem[..., :3], stem[..., 3:], name, True), finish(limb[..., :3], limb[..., 3:], name, True)
        low_maps = finish(low[..., :3], low[..., 3:], name, False)
        # the foot's top becomes the stem column exactly as it continues there (stem v = 0 at z = foot_m)
        t = np.clip((z - fade_from) / (foot_m - 0.03 - fade_from), 0, 1)[:, None, None]
        t = t * t * (3 - 2 * t)
        for kind in (0, 1):
            sheet = np.empty((SIZE, SIZE, 4), np.float32)
            sheet[:, STRIP:] = limb_maps[kind]
            sheet[:, :STRIP] = limb_maps[kind][:, :1]  # what no column covers must not bleed into the mips
            for column, first in ((low_maps[kind] * (1 - t) + stem_maps[kind][index] * t, layout['foot_px']),
                                  (stem_maps[kind], layout['stem_px'])):
                sheet[:, first - pad:first + width + pad] = np.pad(column, ((0, 0), (pad, pad), (0, 0)), mode='wrap')
            path = "%s/GZ_Poplar_%s_%s.tif" % (out_dir, VARIANTS[name]["file"], ("BCR", "NMO")[kind])
            Image.fromarray(u8(sheet[::-1]), "RGBA").save(path, compression="tiff_lzw")
        print("written", VARIANTS[name]["file"])


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else WORK + "/stage")

"""Poplar 6: pack the baked cells into the Enfusion crown textures (system Python with numpy + Pillow).

    python p6_textures.py

GZ_Poplar_Crown_BCR.tif  RGB albedo, A roughness
GZ_Poplar_Crown_A.png    opacity (one-channel textures are PNG sources)
GZ_Poplar_Crown_NTC.tif  R normal x, G normal y (DirectX), B thickness (wood 1), A ambient occlusion
Written to the stage folder outside the repo; preview.png shows the result.
"""
import json
import os
import numpy as np
from PIL import Image

WORK = "C:/Users/nomisum/Documents/GZ_Poplar_work"
ATLAS, STAGE = WORK + "/atlas", WORK + "/stage"
SIZE = 2048
TREES = ('GZ_Poplar_6m', 'GZ_Poplar_7m', 'GZ_Poplar_8m', 'GZ_Poplar_9m', 'GZ_Poplar_12m', 'GZ_Poplar_15m',
         'GZ_Poplar_6m_Bent', 'GZ_Poplar_7m_Bent', 'GZ_Poplar_8m_Bent', 'GZ_Poplar_9m_Bent',
         'GZ_Poplar_9m_Stem35', 'GZ_Poplar_6m_Stem40', 'GZ_Poplar_7m_Stem45', 'GZ_Poplar_8m_Stem50',
         'GZ_Poplar_2m', 'GZ_Poplar_3m', 'GZ_Poplar_4m', 'GZ_Poplar_5m',
         'GZ_Poplar_12m_Stem55', 'GZ_Poplar_14m_Stem60', 'GZ_Poplar_16m_Stem65', 'GZ_Poplar_18m_Stem70',
         'GZ_Poplar_Forked', 'GZ_Poplar_Pollard')  # the atlas is full now
# the impostor atlas holds 48 views (two per tree) at half the baked size
FAR_W, FAR_H, FAR_COLS = 256, 341, 8
# sRGB factors on the source leaves, which look too fresh in game. They bring the leaf albedo to that of the vanilla
# poplar crown (mean about 58 69 36 in its source sheet), with the same material values as vanilla
LEAF_TONE = (0.65, 0.63, 0.74)
LEAF_AO = (0.30, 0.55)  # NTC alpha = base + share * baked occlusion; mean near vanilla's 0.72
BARK_GREY, BARK_GAIN, BARK_LIFT = 0.55, 1.1, 0.21  # towards grey, then lifted (vanilla poplar bark: mean 87 sRGB)
os.makedirs(STAGE, exist_ok=True)
info = json.load(open(ATLAS + "/cells.json"))
cw, ch = info['cell_w'], info['cell_h']


def whiten(c):
    grey = (c @ np.array((0.2126, 0.7152, 0.0722), np.float32))[..., None]
    return np.clip((c + (grey - c) * BARK_GREY) * BARK_GAIN + BARK_LIFT, 0, 1).astype(np.float32)


def load(cell, kind, size):
    path = "%s/cell%02d_%s.png" % (cell['folder'], cell['index'], kind)
    image = Image.open(path).convert("RGBA")
    if image.size != size:
        image = image.resize(size, Image.LANCZOS)
    return np.asarray(image, np.float32) / 255.0


def dilate(img, have, steps=48):
    """Push the values of covered pixels into the empty ones (no halos in the mips); the rest gets the mean."""
    img, have = img.copy(), have.copy()
    mean = img[have].mean(0)
    for _ in range(steps):
        if have.all():
            break
        acc, n = np.zeros_like(img), np.zeros(have.shape, np.float32)
        for dy, dx in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            h = np.roll(have, (dy, dx), (0, 1))
            acc += np.roll(img, (dy, dx), (0, 1)) * h[..., None]
            n += h
        fill = ~have & (n > 0)
        img[fill] = acc[fill] / n[fill][:, None]
        have |= fill
    img[~have] = mean
    return img


def u8(x):
    return (np.clip(x, 0, 1) * 255 + 0.5).astype(np.uint8)


def atlas(prefix, cells, cw, ch, rows):
    """Pack cells (each with 'folder', 'index', 'col', 'row') into one BCR / NTC / opacity set."""
    bcr = np.zeros((SIZE, SIZE, 4), np.float32)
    bcr[...] = (0.12, 0.16, 0.06, 0.7)
    ntc = np.zeros((SIZE, SIZE, 4), np.float32)
    ntc[...] = (0.5, 0.5, 0.0, 1.0)
    alpha = np.zeros((SIZE, SIZE), np.float32)
    for cell in cells:
        albedo, normal, data = (load(cell, k, (cw, ch)) for k in ('albedo', 'normal', 'data'))
        a = albedo[..., 3]
        have = a > 0.5
        n = normal[..., :3] * 2 - 1
        n[n[..., 2] < 0] *= -1  # back faces of leaves: turn the normal towards the viewer
        n /= np.maximum(np.linalg.norm(n, axis=2, keepdims=True), 1e-4)
        thick, rough, ao = data[..., 0], data[..., 1], data[..., 2]
        colour = (albedo[..., :3] * np.array(LEAF_TONE, np.float32)).astype(np.float32)  # twigs belong to the foliage
        if cell['role'] == 'impostor':  # only the bare trunk below the crown is bark; whitened twigs would speckle it
            lines = np.arange(ch)[:, None]
            metres = cell['y1'] - (lines - cell['py0']) / (cell['py1'] - cell['py0']) * (cell['y1'] - cell['y0'])
            bare = (thick > 0.5) & (metres < cell.get('crown_base', 0.3 * cell['y1']))
            colour = np.where(bare[..., None], whiten(albedo[..., :3]), colour).astype(np.float32)
        colour = dilate(colour, have)
        packed = np.dstack([n[..., 0] * 0.5 + 0.5, 0.5 - n[..., 1] * 0.5, thick, LEAF_AO[0] + LEAF_AO[1] * ao])
        packed = dilate(packed, have)
        rough = dilate(rough[..., None], have)[..., 0]
        y, x = cell['row'] * ch, cell['col'] * cw
        bcr[y:y + ch, x:x + cw] = np.dstack([colour, rough])
        ntc[y:y + ch, x:x + cw] = packed
        alpha[y:y + ch, x:x + cw] = a
    used = rows * ch
    bcr[used:], ntc[used:] = bcr[used - 1], ntc[used - 1]
    Image.fromarray(u8(bcr), "RGBA").save("%s/GZ_Poplar_%s_BCR.tif" % (STAGE, prefix), compression="tiff_lzw")
    Image.fromarray(u8(ntc), "RGBA").save("%s/GZ_Poplar_%s_NTC.tif" % (STAGE, prefix), compression="tiff_lzw")
    Image.fromarray(u8(alpha), "L").convert("RGB").save("%s/GZ_Poplar_%s_A.png" % (STAGE, prefix))
    sky = np.array((0.55, 0.65, 0.78), np.float32)
    preview = bcr[..., :3] * alpha[..., None] + sky * (1 - alpha[..., None])
    Image.fromarray(u8(preview), "RGB").save("%s/preview_%s.png" % (ATLAS, prefix))
    print(prefix, "atlas: %d cells, coverage %.0f%%" % (len(cells), 100 * (alpha > 0.5).mean()))
    return alpha


sprite_cells = [dict(c, folder=ATLAS) for c in info['cells'] if c['role'] == 'spray']
alpha_crown = atlas("Crown", sprite_cells, cw, ch, info['rows'])
far_cells = []
for t, name in enumerate(TREES):
    folder = "%s/impostor/%s" % (ATLAS, name)
    if not os.path.exists(folder + "/cells.json"):
        continue
    for view, cell in enumerate(json.load(open(folder + "/cells.json"))['cells']):
        slot = 2 * t + view  # fixed place per tree, so adding a tree does not move the others
        sx, sy = FAR_W / cw, FAR_H / ch
        far_cells.append(dict(cell, folder=folder, tree=name, col=slot % FAR_COLS, row=slot // FAR_COLS,
                              cell_w=FAR_W, cell_h=FAR_H, px0=cell['px0'] * sx, px1=cell['px1'] * sx,
                              py0=cell['py0'] * sy, py1=cell['py1'] * sy,
                              pixels_per_metre=cell['pixels_per_metre'] * sy))
alpha_far = atlas("Impostor", far_cells, FAR_W, FAR_H, (max(c['row'] for c in far_cells) + 1))

# ---------------------------------------------------------------- bark: source photos + the source material's curves
SRC = ("C:/Users/nomisum/Downloads/Poplar 6 - Populus nigra (6,6m - 8,6m)/"
       "Poplar 6 -  Populus nigra (6,6m - 8,6m)/textures/")
Image.MAX_IMAGE_PIXELS = None
curves = json.load(open(ATLAS + "/bark_curves.json"))


def to_linear(x):
    return np.where(x <= 0.04045, x / 12.92, ((x + 0.055) / 1.055) ** 2.4)


def to_srgb(x):
    return np.where(x <= 0.0031308, x * 12.92, 1.055 * np.maximum(x, 0) ** (1 / 2.4) - 0.055)


# One bark sheet for the whole tree: the trunk's own unwrap uses u 0..0.67, the tiling branch bark goes into
# the free strip u 0.69..1 (two tiles stacked, so it still repeats in v).
SIZE_B, STRIP = 2048, int(0.69 * 2048)


def bark(key, diff, normal, size):
    lin = to_linear(np.asarray(Image.open(SRC + diff).convert("RGB").resize(size, Image.LANCZOS), np.float32) / 255.0)
    lut = np.array(curves[key]['colour'], np.float32)
    grid = np.linspace(0, 1, len(lut))
    colour = to_srgb(np.dstack([np.interp(lin[..., i], grid, lut[:, i]) for i in range(3)]))
    grey = lin @ np.array((0.2126, 0.7152, 0.0722), np.float32)
    rough = np.clip(np.interp(grey, grid, np.array(curves[key]['rough'], np.float32)) + 0.25, 0.6, 0.9)
    n = np.asarray(Image.open(SRC + normal).convert("RGB").resize(size, Image.LANCZOS), np.float32) / 255.0
    nmo = np.dstack([n[..., 0], 1 - n[..., 1], np.zeros(n.shape[:2]), np.ones(n.shape[:2])])  # DirectX green
    return np.dstack([whiten(colour), rough]).astype(np.float32), nmo.astype(np.float32)


sheet = bark('trunk', "Poplar_V6_trunk_diff.jpg", "Poplar_V6_trunk_normal.jpg", (SIZE_B, SIZE_B))
strip = bark('branch', "Poplar_V6_bark1 diff.jpg", "Poplar_V6_bark1 normal.jpg", (SIZE_B - STRIP, SIZE_B // 2))
for target, part, tag in zip(sheet, strip, ("BCR", "NMO")):
    tall = np.vstack([part, part])
    target[:, STRIP:] = tall
    pad = int(0.67 * SIZE_B)
    target[:, pad:STRIP] = tall[:, :1]
    Image.fromarray(u8(target), "RGBA").save("%s/GZ_Poplar_Bark_%s.tif" % (STAGE, tag), compression="tiff_lzw")
for old in ("Trunk_BCR", "Trunk_NMO", "Branch_BCR", "Branch_NMO"):
    path = "%s/GZ_Poplar_%s.tif" % (STAGE, old)
    if os.path.exists(path):
        os.remove(path)

# ---------------------------------------------------------------- card outlines: a tight hexagon around each sprite


def outline(mask, sides=6):
    """Smallest-area polygon with `sides` edges (over a few rotations) that encloses the mask, with 3 px margin."""
    ys, xs = np.nonzero(mask)
    pts = np.stack([xs, ys], 1).astype(float)
    best = None
    for turn in np.arange(0, 360 / sides, 3):
        ang = np.radians(turn + np.arange(sides) * 360 / sides)
        dirs = np.stack([np.cos(ang), np.sin(ang)], 1)
        h = (pts @ dirs.T).max(0) + 3.0
        poly = np.array([np.linalg.solve(dirs[[i, (i + 1) % sides]], h[[i, (i + 1) % sides]]) for i in range(sides)])
        x, y = poly[:, 0], poly[:, 1]
        area = 0.5 * abs(np.dot(x, np.roll(y, -1)) - np.dot(y, np.roll(x, -1)))
        if best is None or area < best[0]:
            best = (area, poly)
    return best


saved = []
for cell, alpha in ([(c, alpha_crown) for c in sprite_cells] + [(c, alpha_far) for c in far_cells]):
    w, h = cell.get('cell_w', cw), cell.get('cell_h', ch)
    y, x = cell['row'] * h, cell['col'] * w
    mask = alpha[y:y + h, x:x + w] > 0.3
    area, poly = outline(mask)
    cell['hex'] = poly.round(1).tolist()
    if cell['role'] == 'spray':  # where the leaf mass sits, as seen from the joint (sprite metres)
        ys, xs = np.nonzero(mask)
        fx = (xs.mean() - cell['px0']) / (cell['px1'] - cell['px0'])
        fy = (ys.mean() - cell['py0']) / (cell['py1'] - cell['py0'])
        pick = np.random.default_rng(cell['index']).choice(len(xs), 60, replace=False)
        cell['samples'] = [[float(cell['x0'] + (xs[i] - cell['px0']) / (cell['px1'] - cell['px0']) * (cell['x1'] - cell['x0'])),
                            float(cell['y1'] - (ys[i] - cell['py0']) / (cell['py1'] - cell['py0']) * (cell['y1'] - cell['y0']))]
                           for i in pick]
        cell['leaf_area'] = float((alpha[y:y + ch, x:x + cw] > 0.5).sum() / cell['pixels_per_metre'] ** 2)
        cell['centre'] = [float(cell['x0'] + fx * (cell['x1'] - cell['x0'])), float(cell['y1'] - fy * (cell['y1'] - cell['y0']))]
    saved.append(area / ((cell['px1'] - cell['px0']) * (cell['py1'] - cell['py0'])))
by_index = {c['index']: c for c in sprite_cells}
info['cells'] = [{k: v for k, v in by_index.get(c['index'], c).items() if k != 'folder'} for c in info['cells']]
json.dump(info, open(ATLAS + "/cells.json", "w"), indent=1)
json.dump({'cells': [{k: v for k, v in c.items() if k != 'folder'} for c in far_cells]},
          open(ATLAS + "/impostor.json", "w"), indent=1)
print("hexagon area vs rectangle: %.0f%% (mean)" % (100 * float(np.mean(saved))))

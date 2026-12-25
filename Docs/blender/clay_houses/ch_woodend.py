"""End grain of the poles: four weathered cut faces in one 2 x 2 sheet, from the ambientCG scans TreeEnd003, 004 and 005 (CC0).
  python ch_woodend.py <folder with TreeEnd00N/TreeEnd00N_2K-PNG_*.png>      -> <staging>/build/ClayCompound_WoodEnd_{BCR,NMO}.tif
Each scan is stretched to a full circle of 0.47 cells (no bark, no background), greyed towards the scanned timber of the sides."""
import os, sys
import numpy as np
from PIL import Image, ImageFilter
SRC = sys.argv[1]; OUT = os.path.join(os.path.expanduser('~'), 'Documents', 'Shashpul_clay_houses', 'build'); ADDON = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', '..')); C = 512
wood = np.asarray(Image.open(os.path.join(ADDON, 'Prefabs/Structures/DirtWall_01/_Layers/DirtWallLayer_Wood_BCR.tif')).convert('RGB').resize((64, 64)), float).mean((0, 1)) / 255


def load(n, k, m): return np.asarray(Image.open(os.path.join(SRC, n, '%s_2K-PNG_%s.png' % (n, k))).convert(m).resize((1024, 1024), Image.LANCZOS), np.float32) / 255


def pick(a, x, y):
    x, y = np.clip(x, 0, 1022.99), np.clip(y, 0, 1022.99); i, j = x.astype(int), y.astype(int); fx, fy = x - i, y - j
    if a.ndim == 3: fx, fy = fx[..., None], fy[..., None]
    return (a[j, i] * (1 - fx) + a[j, i + 1] * fx) * (1 - fy) + (a[j + 1, i] * (1 - fx) + a[j + 1, i + 1] * fx) * fy


B, N = np.zeros((2 * C, 2 * C, 4), np.float32), np.zeros((2 * C, 2 * C, 4), np.float32)
for q, (n, rim, mir) in enumerate((('TreeEnd005', 0.95, 0), ('TreeEnd004', 0.96, 0), ('TreeEnd003', 0.84, 0), ('TreeEnd005', 0.90, 1))):
    col, nrm, op = load(n, 'Color', 'RGB'), load(n, 'NormalDX', 'RGB'), load(n, 'Opacity', 'L'); rg = load(n, 'Roughness', 'L'); ys, xs = np.nonzero(op > .5); cx, cy = xs.mean(), ys.mean()
    th = np.linspace(-np.pi, np.pi, 361); R = np.array([max(r for r in range(60, 511, 2) if op[int(np.clip(cy + r * np.sin(t), 0, 1023)), int(np.clip(cx + r * np.cos(t), 0, 1023))] > .5) for t in th], float); R = np.minimum.reduce([np.roll(R[:-1], k) for k in range(-4, 5)]); R = np.convolve(np.r_[R[-6:], R, R[:6]], np.ones(13) / 13, 'valid'); R = np.r_[R, R[0]]
    y, x = np.mgrid[0:C, 0:C]; x = (x + .5) / C - .5; y = (y + .5) / C - .5; x = -x if mir else x; ro = np.minimum(np.hypot(x, y) / 0.47, 1.0); t = np.arctan2(y, x); r = ro * np.interp(t, th, R) * rim; X, Y = cx + r * np.cos(t), cy + r * np.sin(t)
    c, m, ro_ = pick(col, X, Y), pick(nrm, X, Y), pick(rg, X, Y); lin = c.mean(2); soft = np.asarray(Image.fromarray((lin * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(9)), np.float32) / 255; cav = np.clip(1 + (lin - soft) * 5.0, 0.25, 1.0)
    g = lin / lin.mean(); c = c / c.mean((0, 1)); c = (0.42 * c + 0.58 * g[..., None]) * wood * np.array([0.90, 0.82, 0.73]); c *= (1 - 0.45 * np.clip((ro - 0.70) / 0.30, 0, 1) ** 2)[..., None] * cav[..., None] ** 0.8      # the rim is dirtier, as the sides
    j, i = divmod(q, 2); s = (slice(j * C, j * C + C), slice(i * C, i * C + C)); B[s][..., :3] = np.clip(c, 0, 1); B[s][..., 3] = np.clip(0.80 + 0.15 * ro_, 0, 1)
    nx, ny = (m[..., 0] - .5) * 1.5, (m[..., 1] - .5) * 1.5; N[s][..., 0] = .5 + (-nx if mir else nx); N[s][..., 1] = .5 + ny; N[s][..., 3] = cav
for a, k in ((B, 'BCR'), (N, 'NMO')): Image.fromarray(np.round(np.clip(a, 0, 1) * 255).astype(np.uint8), 'RGBA').save(os.path.join(OUT, 'ClayCompound_WoodEnd_%s.tif' % k), compression='tiff_lzw')

"""Texture layers and blend masks of the matting over the beams and of the poles (user 2026-12-25: one scan each showed its repeat from below).
  python ch_ceiling.py <folder with the scans> layers | Reed | Rush | Stems | SmoothWood | mat | wood      -> <staging>/build/ClayLayer_*_{BCR,NMO}.tif, ClayCompound_{Mat,Wood}_{MASK,NMO}.tif
Scans (all CC0): ambientCG Wicker013 (split reed tied with thread), Poly Haven tatami_mat_borderless (plaited rush), thatch_roof_angled (loose stems), fine_grained_wood.
The masks repeat every 8 m (mats) and 4 m (poles) and lie on UV set 1, where every room and every pole starts at another place: no mesh needs a second UV set.
MASK: mats R plaited rush, G loose stems where a mat has worn through or slipped, B clay and soot;  poles R smooth weathered wood, G bark that stayed on, B smoke and hands."""
import os, sys
import numpy as np
from PIL import Image
SRC = sys.argv[1]; DO = sys.argv[2:]; OUT = os.path.join(os.path.expanduser('~'), 'Documents', 'Shashpul_clay_houses', 'build'); N = 4096 if set(DO) == {'mat'} or set(DO) == {'wood'} else 2048      # relief 4K, masks half of it
ss = lambda a, b, x: (lambda t: t * t * (3 - 2 * t))(np.clip((x - a) / (b - a), 0, 1))
half = lambda a: (a[::2, ::2] + a[1::2, ::2] + a[::2, 1::2] + a[1::2, 1::2]) / 4
save = lambda a, n: Image.fromarray(np.round(np.clip(a, 0, 1) * 255).astype(np.uint8), 'RGBA' if a.shape[2] == 4 else 'RGB').save(os.path.join(OUT, n + '.tif'), compression='tiff_lzw')


def load(p, m='RGB'):
    i = Image.open(os.path.join(SRC, p)); a = np.asarray(i, np.float32); a = a / (65535 if a.max() > 255 else 255); a = a if a.ndim == 3 else a[..., None]; a = a[..., :3] if m == 'RGB' else a[..., :1]
    return a if a.shape[0] == N and a.shape[1] == N else np.stack([np.asarray(Image.fromarray(a[..., k]).resize((N, N), Image.LANCZOS)) for k in range(a.shape[2])], -1)


def noise(seed, fy, fx, w=0.5):
    """tileable noise, mean 0, spread 1; fy, fx = blotches over the height and the width of the sheet"""
    r = np.fft.rfft2(np.random.RandomState(seed).normal(size=(N, N))); y = np.abs(np.fft.fftfreq(N) * N)[:, None] / fy; x = np.arange(N // 2 + 1)[None] / fx; f = np.hypot(y, x); a = np.fft.irfft2(r * np.exp(-(np.log(np.maximum(f, 1e-3)) / w) ** 2), (N, N)); return ((a - a.mean()) / a.std()).astype(np.float32)


def relief(h, px, ao):
    """height in metres -> NMO (DirectX normal)"""
    dx, dy = (np.roll(h, -1, 1) - np.roll(h, 1, 1)) / (2 * px), (np.roll(h, -1, 0) - np.roll(h, 1, 0)) / (2 * px); k = 1 / np.sqrt(1 + dx * dx + dy * dy); return np.stack([0.5 - 0.5 * dx * k, 0.5 - 0.5 * dy * k, 0 * h, ao], -1)


def stroke(h, ao, where, cx, cy, L, w, dep, sl, dark):
    """a thin groove (or ridge) along x with pointed ends, bent a little"""
    n, k = int(L / px), int((w * 4 + abs(sl) * L + 0.004) / px) + 2; j, i = np.arange(-n, n + 1), np.arange(-k, k + 1); d = j * px; t = np.clip(1 - np.abs(d) / L, 0, 1) ** 0.5; c = np.exp(-((i[:, None] * px - sl * d - 0.003 * np.sin(d * 17 + cx * 9)) / (w * (0.3 + t))) ** 2) * t
    I = np.ix_((i + int(cy / px)) % N, (j + int(cx / px)) % N); c = c * where[I]; h[I] += dep * c; ao[I] = np.minimum(ao[I], 1 - dark * c)


if set(DO) & {'layers', 'Reed', 'Rush', 'Stems', 'SmoothWood'}:
    P = lambda n: tuple('%s_%s.png' % (n, k) for k in ('diff', 'nor_dx', 'rough', 'ao'))
    for n, f, flat in (('Reed', tuple('Wicker013/Wicker013_2K-PNG_%s.png' % k for k in ('Color', 'NormalDX', 'Roughness')) + (None,), 0.5), ('Rush', P('tatami_mat_borderless'), 0.6), ('Stems', P('thatch_roof_angled'), 0.4), ('SmoothWood', P('fine_grained_wood'), 0.3)):
        if not {'layers', n} & set(DO): continue
        c, m, r = load(f[0]), load(f[1]), load(f[2], 'L'); lum = c.mean(2); F = np.fft.rfft2(lum); q = np.hypot(np.fft.fftfreq(N)[:, None] * N, np.arange(N // 2 + 1)[None]); low = np.fft.irfft2(F * np.exp(-(q / 5) ** 2), (N, N)); c = c * (1 - flat + flat * lum.mean() / np.maximum(low, 0.02))[..., None]; c = c * (1.55 if n == 'SmoothWood' else 1.0)      # broad light and dark patches are what the eye finds again: evened out, the mask brings its own
        fine = np.fft.irfft2(F * np.exp(-(q / 90) ** 2), (N, N)); a = load(f[3], 'L')[..., 0] if f[3] else np.clip(1 + (lum - fine) * 3.0, 0.35, 1)
        save(np.concatenate([c, np.clip(r, 0.35, 1)], 2), 'ClayLayer_%s_BCR' % n); save(np.stack([m[..., 0], m[..., 1], 0 * a, a], -1), 'ClayLayer_%s_NMO' % n); print(n, 'mean', c.mean((0, 1)).round(3), 'detail', round(float((lum - fine).std()), 3))
if 'mat' in DO:
    # mats: sheets of about 2 x 1.15 m, no two alike, laid with a lap; 8 m = 4 x 7
    px = 8.0 / N; y, x = np.mgrid[0:N, 0:N] * px; rs = np.random.RandomState(77); wx, wy = x + 0.045 * noise(1, 9, 9) + 0.010 * noise(2, 90, 90), y + 0.045 * noise(3, 9, 9) + 0.010 * noise(4, 90, 90); H = 8.0 / 7
    row = np.floor(wy / H).astype(int); fy = wy / H - row; row %= 7; off = rs.uniform(0, 2, 7)[row]; col = np.floor((wx + off) / 2).astype(int); fx = (wx + off) / 2 - col; col %= 4
    kind = np.array([[0, 1, 0, 1], [1, 0, 0, 1], [0, 0, 1, 0], [1, 1, 0, 0], [0, 1, 0, 1], [0, 0, 1, 1], [1, 0, 1, 0]])[row, col].astype(np.float32); tone = rs.uniform(0, 1, (7, 4))[row, col]; edge = np.minimum(np.minimum(fx, 1 - fx) * 2, np.minimum(fy, 1 - fy) * H)
    fray = noise(5, 70, 70); big = noise(6, 5, 5); R = kind; worn = noise(7, 12, 12) + 0.35 * noise(8, 45, 45) + 0.2 * fray + 1.1 * np.exp(-(edge / 0.10) ** 2)
    R = np.where(noise(9, 7, 7) + 0.25 * fray > 1.75, 1 - R, R)                                          # patched with a piece of the other kind
    k = np.exp(-(np.hypot(np.fft.fftfreq(N)[:, None] * N, np.arange(N // 2 + 1)[None]) / 300) ** 2); R = np.clip(np.fft.irfft2(np.fft.rfft2(R) * k, (N, N)), 0, 1)      # a finger's width of both
    G = ss(2.35, 2.7, worn + 0.35 * big); B = 0.75 * ss(1.0, 2.1, noise(10, 13, 13) + 0.45 * noise(11, 60, 60) + 0.5 * np.exp(-(edge / 0.06) ** 2)) + 0.28 * ss(-0.4, 1.6, big) + 0.22 * tone; save(half(np.stack([R, G, B * 0.9], -1)), 'ClayCompound_Mat_MASK')
    lap = 0.004 * (tone - 0.5) + 0.003 * ss(0.0, 0.03, edge); h = 0.011 * noise(12, 9, 9) * 0.6 + 0.0022 * noise(14, 30, 30) + lap - 0.007 * G + 0.0014 * fray * G; ao = np.clip(1 - 0.45 * np.exp(-(edge / 0.018) ** 2) - 0.25 * G, 0.3, 1).astype(np.float32); reed = 1 - R
    for u in np.arange(0.13, 8, 0.445): c = np.exp(-(((x - u - 0.012 * np.sin(y * 5 + u * 3) + 4) % 8 - 4) / 0.0032) ** 2); h -= 0.0016 * c * reed; ao *= 1 - 0.25 * c * reed      # the threads that hold the reeds pull them in
    for _ in range(1500):                                      # single reeds snapped, slipped out or standing off, along x
        cx, cy, L, up = rs.uniform(0, 8), rs.uniform(0, 8), rs.uniform(0.03, 0.32), rs.choice([-1, -1, 1]); stroke(h, ao, reed, cx, cy, L, 0.0028, 0.0030 * up, rs.uniform(-.02, .02), 0.6 if up < 0 else 0.15)
    save(relief(h, px, ao), 'ClayCompound_Mat_NMO')
if 'wood' in DO:
    # poles: the grain runs along v; 4 m
    px = 4.0 / N; y, x = np.mgrid[0:N, 0:N] * px; g1, g2, f1 = noise(21, 6, 34), noise(22, 9, 60), noise(23, 60, 420); R = ss(-0.35, 0.55, g1 + 0.35 * g2 + 0.25 * f1); G = ss(1.25, 1.5, noise(24, 7, 30) + 0.5 * noise(25, 40, 90) + 0.12 * f1); B = 0.55 * ss(-0.3, 1.8, noise(26, 5, 14) + 0.3 * g2) + 0.25 * ss(0.8, 1.8, noise(27, 26, 40))
    h = 0.0009 * noise(28, 26, 60) + 0.00035 * f1 + 0.0018 * G; ao = np.ones((N, N), np.float32); rs = np.random.RandomState(5)
    h += 0.0011 * np.abs(noise(30, 34, 46, 0.35)); H_, A_, one = h.T, ao.T, np.ones((N, N), np.float32)      # facets of the axe
    for _ in range(700): L = rs.uniform(0.05, 0.75); stroke(H_, A_, one, rs.uniform(0, 4), rs.uniform(0, 4), L, rs.uniform(0.0007, 0.0024) * (0.6 + L), -0.0034, rs.uniform(-.03, .03), 0.75)      # drying checks, no two of a length
    for _ in range(170):                                       # knots of the lopped branches
        cx, cy, r = rs.uniform(0, 4), rs.uniform(0, 4), rs.uniform(0.007, 0.020); w = int(6 * r / px); i, j = np.arange(-w, w + 1) + int(cy / px), np.arange(-w, w + 1) + int(cx / px); d = np.hypot(np.arange(-w, w + 1)[None] * px, np.arange(-w, w + 1)[:, None] * px * 0.7) / r; I = np.ix_(i % N, j % N); h[I] += 0.0022 * np.exp(-(d - 1.1) ** 2 * 4) - 0.0020 * np.exp(-d ** 2 * 3) + 0.0005 * np.sin(d * 9) * np.exp(-d ** 2 / 4); ao[I] = np.minimum(ao[I], 1 - 0.4 * np.exp(-d ** 2 * 2)); B[I] = np.maximum(B[I], 0.8 * np.exp(-d ** 2 * 1.2))
    save(half(np.stack([R, G, B], -1)), 'ClayCompound_Wood_MASK'); save(relief(h, px, ao), 'ClayCompound_Wood_NMO'); print('shares: wood R %.2f G %.2f B %.2f' % (R.mean(), G.mean(), B.mean()))

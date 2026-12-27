"""Ground of GrassTakistan_Light: 4 x 4 m of dry steppe at 1024 px/m from two CC0 scans, withered grass with patches of trodden soil between. NHO as the game has it: normal, height in blue, occlusion in alpha.
  python gz_ground_steppe.py      about 40 s; wants withered_grass and rocky_trail_02 of Poly Haven (2K png) as <staging>/scans/<name>/{Diffuse,nor_dx,Rough,AO,Displacement}.png"""
import os, numpy as np
from PIL import Image
W = os.path.join(os.path.expanduser('~'), 'Documents', 'Shashpul_ground'); S = W + '/scans/'; O = W + '/steppe/Terrains/Common/Surfaces/Data/'; os.makedirs(O, exist_ok=True); R = 4096; H = 2048
SOIL = 0.24; WANT_GRASS, WANT_SOIL = (0.372, 0.236, 0.138), (0.292, 0.180, 0.112)          # share of soil; linear colours: straw a little lighter and yellower than the dust around it


def ld(n, k):
    im = Image.open(S + n + '/' + k + '.png'); a = np.asarray(im, np.float32); a = a / (65535 if im.mode.startswith('I') else 255); return a[..., :3] if a.ndim == 3 and k in ('Diffuse', 'nor_dx') else a[..., 0] if a.ndim == 3 else a


def blur(a, r):          # wraps round, so the tile stays seamless
    n = a.shape[0]; K = np.exp(-2 * np.pi ** 2 * r * r * (np.fft.fftfreq(n)[:, None] ** 2 + np.fft.rfftfreq(n)[None] ** 2)); g = lambda x: np.fft.irfft2(np.fft.rfft2(x) * K, x.shape).astype(np.float32); return np.dstack([g(a[..., i]) for i in range(a.shape[2])]) if a.ndim == 3 else g(a)


lin = lambda a: np.where(a <= .04045, a / 12.92, ((a + .055) / 1.055) ** 2.4); srgb = lambda a: np.where(a <= .0031308, a * 12.92, 1.055 * np.clip(a, 0, None) ** (1 / 2.4) - .055); q = lambda a: np.clip(a * 255 + .5, 0, 255).astype(np.uint8)


def scan(n, want, keep):          # colour (linear, mean = want, broad light and dark patches mostly evened out), normal x y (up), height, roughness, occlusion
    c = lin(ld(n, 'Diffuse')); lo = blur(c, 170); c = c * (keep + (1 - keep) * c.reshape(-1, 3).mean(0) / lo); g = c.mean(2, keepdims=True); c = c * .55 + .45 * g * c.reshape(-1, 3).mean(0) / g.mean(); c *= np.asarray(want, np.float32) / c.reshape(-1, 3).mean(0);          # stray bluish and green bits calmed
    N = ld(n, 'nor_dx'); h = ld(n, 'Displacement'); h = h - blur(h, 200); return np.dstack([c, N[..., 0] * 2 - 1, 1 - N[..., 1] * 2, np.clip(h / (3 * h.std()), -1, 1), ld(n, 'Rough'), ld(n, 'AO')]).astype(np.float32)


def turn(A): B = np.rot90(A, 1); return np.dstack([B[..., :3], -B[..., 4], B[..., 3], B[..., 5:]])


def noise(cells, seed, oct=4):
    r = np.random.default_rng(seed); n = R // 4; o = 0; f = np.hypot(np.fft.fftfreq(n)[:, None] * n, np.fft.rfftfreq(n)[None] * n)
    for k in range(oct): g = np.fft.irfft2(np.fft.rfft2(r.standard_normal((n, n))) * np.exp(-(f / (cells * 2 ** k)) ** 2), (n, n)); o = o + g / g.std() * .5 ** k
    a = np.pad((o / o.std()).astype(np.float32), 8, mode='wrap'); return np.asarray(Image.fromarray(a).resize((R + 64, R + 64), Image.BICUBIC))[32:-32, 32:-32]


sig = lambda x: 1 / (1 + np.exp(-x)); tile = lambda A, s: np.roll(np.tile(A, (2, 2, 1)), s, (0, 1)); mix = lambda A, B, w: A * (1 - w[..., None]) + B * w[..., None]
G, D = scan('withered_grass', WANT_GRASS, .2), scan('rocky_trail_02', WANT_SOIL, .15)
A = mix(tile(G, (0, 0)), tile(turn(G), (613, 1290)), sig(noise(3, 5) * 5)); D = mix(tile(D, (377, 911)), tile(turn(D), (1500, 200)), sig(noise(3, 8) * 5))          # each scan twice in different directions: no repeat shows inside the tile
n = noise(9, 21, 4); t = np.quantile(n, 1 - SOIL); w = sig((n - t) * 5 - A[..., 5] * 2.2); w = np.clip(w, 0, 1); X = mix(A, D, w); lift = noise(3, 41, 3)          # blades reach over the edge of the soil
h = X[..., 5] * .5 + (1 - w) * .55 + lift * .12; H_ = np.clip(.46 + .22 * h, 0, 1); X[..., :3] *= (1 + .04 * np.clip(noise(5, 71, 3), -1.6, 1.6))[..., None]
e = blur((1 - w) * .010 + lift * .004, 3); sl = lambda ax: (np.roll(e, -2, ax) - np.roll(e, 2, ax)) * 1024 / 4; nx, ny = X[..., 3] * 1.35 - sl(1), X[..., 4] * 1.35 + sl(0); l = np.sqrt(nx * nx + ny * ny + 1); nx, ny = nx / l, ny / l
Image.fromarray(q(np.dstack([srgb(np.clip(X[..., :3] / .8, 0, 1)), np.clip(.92 + .1 * (X[..., 6] - X[..., 6].mean()), 0, 1)]))).save(O + 'GZ_DrySteppe_BCR.tif', compression='tiff_adobe_deflate')
Image.fromarray(q(np.dstack([nx * .5 + .5, .5 - .5 * ny, H_, np.clip(X[..., 7], 0, 1)]))).save(O + 'GZ_DrySteppe_NHO.tif', compression='tiff_adobe_deflate')
print('soil %.0f%%' % (w.mean() * 100), 'mean linear (before x 0.8)', (X[..., :3].reshape(-1, 3).mean(0) / .8).round(3), 'height', H_.min().round(2), H_.max().round(2)); c = srgb(np.clip(X[..., :3], 0, 1))
P = q(c); os.makedirs(W + '/pics', exist_ok=True); lit = np.clip(.75 + .45 * (nx * .6 + ny * .5), .3, 1.4)[..., None]; I = Image.fromarray(q(c * lit)); F = Image.new('RGB', (2032, 1012)); T2 = I.resize((500, 500), Image.LANCZOS)
for a in (0, 1):
    for b in (0, 1): F.paste(T2, (a * 500, b * 500))
F.paste(I.crop((1200, 1200, 2212, 2212)), (1020, 0)); F.save(W + '/pics/steppe.jpg', quality=92)

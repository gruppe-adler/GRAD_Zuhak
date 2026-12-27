"""GZ_HillDirt_01, the dry stony hill soil that takes the place of Dirt_02: 4 x 4 m at 1024 px/m from two CC0 scans (crumbly eroded soil, stony soil), and a middle map of 57 x 57 m pieced together from two aerial scans at true size, so the hills keep shape in the distance.
NHO as the game has it: normal (DirectX), height in blue, occlusion in alpha.
  python gz_ground_hilldirt.py detail | middle | view      about 30 s each; scans of Poly Haven as <staging>/scans/<name>/{Diffuse,Rough,AO}.jpg, {nor_dx,Displacement}.png: rocks_ground_08, rocks_ground_09 (4K), aerial_ground_rock, dirt_aerial_03 (2K)"""
import os, sys, numpy as np, cv2
W = os.path.join(os.path.expanduser('~'), 'Documents', 'Shashpul_ground'); S = W + '/scans/'; O = W + '/hilldirt/Terrains/Common/Surfaces/Data/GZ_HillDirt_'; os.makedirs(os.path.dirname(O), exist_ok=True); cv2.setNumThreads(6)
WANT = np.float32((0.228, 0.141, 0.087)); PIC = 'hilldirt'; MID = None; SCALE = 0.62          # linear colour of the soil on the ground; the file holds it divided by SCALE (Color in the material)
lin = lambda a: np.where(a <= .04045, a / 12.92, ((a + .055) / 1.055) ** 2.4).astype(np.float32); srgb = lambda a: np.where(a <= .0031308, a * 12.92, 1.055 * np.clip(a, 0, None) ** (1 / 2.4) - .055).astype(np.float32); q = lambda a: np.clip(a * 255 + .5, 0, 255).astype(np.uint8)


def ld(n, k, size):
    a = cv2.imread(S + n + '/' + k + ('.png' if k in ('nor_dx', 'Displacement') else '.jpg'), cv2.IMREAD_UNCHANGED); a = a.astype(np.float32) / (65535 if a.dtype == np.uint16 else 255)
    a = a[..., 2::-1] if a.ndim == 3 and k in ('Diffuse', 'nor_dx') else a[..., 0] if a.ndim == 3 else a; return a if a.shape[0] == size else cv2.resize(a, (size, size), interpolation=cv2.INTER_AREA if a.shape[0] > size else cv2.INTER_CUBIC)


def blur(a, r):          # wraps round, so the tile stays seamless; worked out small, it is smooth anyway
    n = a.shape[0]; f = max(1, int(r // 4)); m = n // f; b = cv2.resize(a, (m, m), interpolation=cv2.INTER_AREA); p = int(3 * r / f) + 2; b = cv2.GaussianBlur(cv2.copyMakeBorder(b, p, p, p, p, cv2.BORDER_WRAP), (0, 0), r / f)
    if f == 1: return b[p:-p, p:-p]
    e = 4; return cv2.resize(b[p - e:-(p - e), p - e:-(p - e)], None, fx=f, fy=f, interpolation=cv2.INTER_CUBIC)[e * f:e * f + n, e * f:e * f + n]


def noise(R, cells, seed, oct=4):
    r = np.random.default_rng(seed); n = 1024; o = 0; f = np.hypot(np.fft.fftfreq(n)[:, None] * n, np.fft.rfftfreq(n)[None] * n)
    for k in range(oct): g = np.fft.irfft2(np.fft.rfft2(r.standard_normal((n, n))) * np.exp(-(f / (cells * 2 ** k)) ** 2), (n, n)); o = o + g / g.std() * .5 ** k
    z = R // n; a = cv2.copyMakeBorder((o / o.std()).astype(np.float32), 8, 8, 8, 8, cv2.BORDER_WRAP); return cv2.resize(a, None, fx=z, fy=z, interpolation=cv2.INTER_CUBIC)[8 * z:-8 * z, 8 * z:-8 * z]


def scan(n, R, broad, r0, own=.6):          # linear colour with mean 1 (broad patches mostly evened out, own = how much of the scan's own hues stay), normal x y (up), height, roughness, occlusion
    c = lin(ld(n, 'Diffuse', R)); m = c.mean((0, 1), dtype=np.float64).astype(np.float32); c = c * (broad + (1 - broad) * m / blur(c, r0)); g = c.mean(2, keepdims=True); m = c.mean((0, 1), dtype=np.float64).astype(np.float32); c = (own * c / m + (1 - own) * g / g.mean()); c /= c.mean((0, 1), dtype=np.float64).astype(np.float32)
    N = ld(n, 'nor_dx', R); h = ld(n, 'Displacement', R); h = h - blur(h, r0); return np.dstack([c, N[..., 0] * 2 - 1, 1 - N[..., 1] * 2, np.clip(h / (3 * h.std()), -1, 1), ld(n, 'Rough', R), ld(n, 'AO', R)]).astype(np.float32)


def dusty(X, r1, even, dust):          # dry ground: single pale or dark stones calmed (they show the repeat), hollows filled with dust the colour of the soil
    c = X[..., :3]; g = c.mean(2); c *= ((g.mean() / np.clip(blur(g, r1), .15, None)) ** even)[..., None]; g = np.clip(c.mean(2), 0, None); c *= (np.clip(g, .02, None) ** -.25)[..., None]          # softer contrast
    d = np.clip(.45 - X[..., 5] * 1.1 + .9 * (1 - X[..., 7]), 0, 1) * dust; X[..., :3] = c * (1 - d[..., None]) + 1.06 * d[..., None]; X[..., 7] = .4 + .6 * X[..., 7]; return X


def turn(A, s): B = np.rot90(A, 1); B = np.dstack([B[..., :3], -B[..., 4], B[..., 3], B[..., 5:]]); return np.roll(B, s, (0, 1))


def mix(A, B, n, hard):          # the higher ground of either wins at the seam, so stones are not cut through
    w = 1 / (1 + np.exp(-(n * hard + (B[..., 5] - A[..., 5]) * 2.5))); A *= (1 - w)[..., None]; B = B * w[..., None]; A += B; return A, w


def save(X, R, name, scale, want, bump, base, rough):
    for i in (3, 4): X[..., i] -= blur(X[..., i], 90)          # no broad slopes in the relief: they repeat with the tile and show as dents from afar
    X[..., 7] = np.clip(X[..., 7] - .7 * (blur(X[..., 7], 90) - X[..., 7].mean()), 0, 1); X[..., 7] = np.clip(X[..., 7] + .95 - X[..., 7].mean(dtype=np.float64).astype(np.float32), 0, 1)          # occlusion around .95: the aerial scans have about .15, which halved the light on the ground
    c = X[..., :3] / X[..., :3].mean((0, 1), dtype=np.float64).astype(np.float32) * want; nx, ny = X[..., 3] * bump, X[..., 4] * bump; l = np.sqrt(nx * nx + ny * ny + 1); nx, ny = nx / l, ny / l; h = np.clip(base + X[..., 5] * .3, 0, 1)
    f = c / scale; f = np.where(f > .8, .8 + .2 * np.tanh((f - .8) / .2), f); w = lambda k, a: cv2.imwrite(O + name + k + '.tif', q(a)[..., [2, 1, 0, 3]], [cv2.IMWRITE_TIFF_COMPRESSION, 8])
    w('BCR', np.dstack([srgb(f), np.clip(rough + .5 * (X[..., 6] - X[..., 6].mean()), 0, 1)])); w('NHO', np.dstack([nx * .5 + .5, .5 - .5 * ny, h, X[..., 7]])); print(name, 'mean linear in the file', f.mean((0, 1), dtype=np.float64).astype(np.float32).round(3), 'height', h.min().round(2), h.max().round(2), 'mean slope', np.hypot(nx, ny).mean().round(3))


def even(A):          # the two scans equally light and equally warm, or the tile shows as a grid of dots from afar
    g = A[..., :3].mean(2); A[..., :3] *= ((g.mean() / blur(g, 110)) ** .92)[..., None]; A[..., :3] *= ((A[..., :3].mean((0, 1), dtype=np.float64).astype(np.float32) / g.mean()) / (blur(A[..., :3], 160) / blur(g, 160)[..., None])) ** .8


def detail():
    R = 4096; A = dusty(scan('rocks_ground_08', R, .1, 330, .3), 36, .75, .8); A, _ = mix(A, turn(A, (1370, 611)), noise(R, 3, 5), 3)
    B = dusty(scan('rocks_ground_09', R, .1, 330, .4), 36, .8, .7); B, _ = mix(B, turn(B, (700, 2300)), noise(R, 3, 9), 3); A, w = mix(A, B, noise(R, 5, 21) - .1, 2.2); print('stony share %.0f%%' % (w.mean() * 100)); even(A)
    save(A, R, '', SCALE, WANT, 1.1, .5, .93)


def scatter(seed, names, R=2048, cells=9):          # middle map of 57 m: about 80 pieces of the scans, each from another spot and turned, so no feature comes back within the tile
    r = np.random.default_rng(seed); S_ = []
    for n, size in names:
        A = scan(n, size, .05, 64, .25); g = A[..., :3].mean(2); A[..., :3] *= ((g.mean() / np.clip(blur(g, 14), .1, None)) ** .8)[..., None]; A[..., :3] = 1 + (A[..., :3] - 1) * .8; S_.append(A)          # pale and dark blotches out: they are what the eye finds again
    X = np.tile(S_[0], (R // S_[0].shape[0] + 1,) * 2 + (1,))[:R, :R].copy(); c = R / cells; h = int(c * .95); y, x = np.mgrid[-h:h, -h:h].astype(np.float32); d = np.hypot(x, y) / h; N = noise(R, 40, seed)
    for k in r.permutation(cells * cells):
        cy, cx = (np.array(divmod(int(k), cells)) + .5 + r.uniform(-.3, .3, 2)) * c; A = S_[int(r.integers(len(S_)))]; n = A.shape[0]; oy, ox = r.integers(0, n, 2); P = A[np.ix_((np.arange(2 * h) + oy) % n, (np.arange(2 * h) + ox) % n)].copy()
        for _ in range(int(r.integers(4))): P = turn(P, (0, 0))
        q_ = np.ix_((np.arange(-h, h) + int(cy)) % R, (np.arange(-h, h) + int(cx)) % R); w = (1 / (1 + np.exp(-((.72 - d) * 14 + N[q_] * .8 + (P[..., 5] - X[q_][..., 5]) * 1.2))) * (d < 1))[..., None]; X[q_] = X[q_] * (1 - w) + P * w
    return X.astype(np.float32)


def middle(seed=51):
    save(scatter(seed, (('aerial_ground_rock', 720), ('dirt_aerial_03', 896))), 2048, 'Middle_', .4, WANT, 1.3, .5, .93)


def view():
    r = lambda k, o=None: cv2.imread((o or O) + k + '.tif', cv2.IMREAD_UNCHANGED)[..., [2, 1, 0, 3]].astype(np.float32) / 255; c, n = r('BCR'), r('NHO'); C = lin(c[..., :3]) * SCALE; nx, ny = n[..., 0] * 2 - 1, 1 - n[..., 1] * 2; nz = np.sqrt(np.clip(1 - nx ** 2 - ny ** 2, .05, 1))
    lit = lambda nx, ny, nz: (.35 + 1.15 * np.clip(nx * .62 + ny * .35 + nz * .7, 0, None))[..., None]; I = q(srgb(np.clip(C * lit(nx, ny, nz) * n[..., 3:], 0, 1))); near = I[1200:2224, 1200:2224]
    M, N = r('Middle_BCR', MID), r('Middle_NHO', MID); m = lin(M[..., :3]) * .4; k = 1024; d = cv2.resize(C * lit(nx, ny, nz), (k // 10 + 1,) * 2, interpolation=cv2.INTER_AREA); d = np.tile(d, (11, 11, 1))[:k, :k]; mx, my = [cv2.resize(a, (k, k), interpolation=cv2.INTER_AREA) for a in (N[..., 0] * 2 - 1, 1 - N[..., 1] * 2)]; far = d + cv2.resize(m, (k, k), interpolation=cv2.INTER_AREA) - WANT; far *= lit(mx, my, np.sqrt(np.clip(1 - mx ** 2 - my ** 2, .05, 1))) / 1.15
    t = np.tile(cv2.resize(I, (512, 512), interpolation=cv2.INTER_AREA), (2, 2, 1)); cv2.imwrite(W + '/pics/%s.jpg' % PIC, np.hstack([near, t, q(srgb(np.clip(far, 0, 1)))])[..., ::-1], [cv2.IMWRITE_JPEG_QUALITY, 92])


if __name__ == '__main__': {'detail': detail, 'middle': middle, 'view': view}[sys.argv[1]]()

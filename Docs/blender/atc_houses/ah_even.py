"""Wall layers without a repeat one can see, 4 x 4 m at 1024 px/m: many small pieces of our photo scans, each from another spot and turned, higher ground winning at the seams.
  python ah_even.py [clay] [cracks] [plaster]      -> staging folder; look at the result tiled (ah_even.py view)
  HouseLayer_ClayEven      hand-laid clay plaster (colour + relief). Takes the place of ClayPlaster, whose ridges came back every 1.6 m, and of the sand relief, which had a hard band every 1.6 m
  HouseLayer_ClayCracked   the same clay with drying cracks that come and go (relief only): cracks are relief, not dark lines, and never cover a whole wall
  HouseLayer_PlasterWorn   worn plaster, the dark clouds of the first version taken out; same mean colour
  HouseLayer_PlasterPale   the same picture paler and less yellow, for light walls (colour only; relief of PlasterWorn)"""
import os, re, sys, numpy as np, cv2
from ah_write import EN, ADDON, gid
from PIL import Image
Image.MAX_IMAGE_PIXELS = None; cv2.setNumThreads(4); P_ = 'Prefabs/Structures/'; LAY = P_ + 'AfghanHouses/_Layers/'; O = os.path.join(EN, LAY); os.makedirs(O, exist_ok=True); R, PX = 4096, 1024
lin = lambda a: np.where(a <= .04045, a / 12.92, ((a + .055) / 1.055) ** 2.4).astype(np.float32); srgb = lambda a: np.where(a <= .0031308, a * 12.92, 1.055 * np.clip(a, 0, None) ** (1 / 2.4) - .055).astype(np.float32); q = lambda a: np.clip(a * 255 + .5, 0, 255).astype(np.uint8)


def blur(a, r):          # wraps round
    p = int(3 * r) + 2; return cv2.GaussianBlur(cv2.copyMakeBorder(a, p, p, p, p, cv2.BORDER_WRAP), (0, 0), r)[p:-p, p:-p]


def wide(a, r):          # the same for large radii, worked out small
    n = a.shape[0]; m = 256; return cv2.resize(cv2.copyMakeBorder(blur(cv2.resize(a, (m, m), interpolation=cv2.INTER_AREA), r * m / n), 4, 4, 4, 4, cv2.BORDER_WRAP), None, fx=n / m, fy=n / m, interpolation=cv2.INTER_CUBIC)[(o := int(round(4 * n / m))):o + n, o:o + n]


def noise(R, cells, seed, oct=4):
    r = np.random.default_rng(seed); n = 1024; o = 0; f = np.hypot(np.fft.fftfreq(n)[:, None] * n, np.fft.rfftfreq(n)[None] * n)
    for k in range(oct): g = np.fft.irfft2(np.fft.rfft2(r.standard_normal((n, n))) * np.exp(-(f / (cells * 2 ** k)) ** 2), (n, n)); o = o + g / g.std() * .5 ** k
    z = R // n; return cv2.resize(cv2.copyMakeBorder((o / o.std()).astype(np.float32), 8, 8, 8, 8, cv2.BORDER_WRAP), None, fx=z, fy=z, interpolation=cv2.INTER_CUBIC)[8 * z:-8 * z, 8 * z:-8 * z]


def scan(p, metres, even=30, flat=60, own=.5, tone=1.0):
    """one of our layers at true size: colour with mean 1 and without broad patches, normal x y (up) without broad slopes, height from the slopes' shade, roughness, occlusion.
    Read with PIL: cv2.imread multiplies colour and normal of these files by their alpha channel"""
    n = int(round(metres * PX)); a, b = (np.ascontiguousarray(np.asarray(Image.open(os.path.join(ADDON, p + k)))[..., [2, 1, 0, 3]]) for k in ('_BCR.tif', '_NMO.tif')); f = lambda x: cv2.resize(x.astype(np.float32) / (65535 if x.dtype == np.uint16 else 255), (n, n), interpolation=cv2.INTER_AREA if x.shape[0] > n else cv2.INTER_CUBIC); a, b = f(a), f(b)
    c = lin(np.clip(a[..., 2::-1], 0, 1)); g = c.mean(2); m = c.mean((0, 1), dtype=np.float64).astype(np.float32); hue = c / np.maximum(g, 1e-3)[..., None]; hue = hue.mean((0, 1), dtype=np.float64) * (1 - own) + hue * own; g = g / np.clip(wide(g, even), .02, None); c = (1 + (g - g.mean()) * tone)[..., None] * hue; c /= c.mean((0, 1), dtype=np.float64)
    nx, ny = b[..., 2] * 2 - 1, 1 - b[..., 1] * 2; nx, ny = nx - wide(nx, flat), ny - wide(ny, flat); ao = b[..., 3]; ao = np.clip(ao - wide(ao, flat) + 1 - (1 - ao.mean()) * .5, 0, 1); rough = a[..., 3] if a.shape[2] > 3 else np.full_like(nx, .92)
    return np.dstack([c, nx, ny, np.clip((g - 1) / (3 * g.std()), -1, 1), rough, ao]).astype(np.float32)


def turn(A): B = np.rot90(A, 1); return np.dstack([B[..., :3], -B[..., 4], B[..., 3], B[..., 5:]])


def scatter(scans, cells, seed, R=R, turns=4, rounds=1):
    r = np.random.default_rng(seed); X = np.tile(scans[0], (R // scans[0].shape[0] + 1, R // scans[0].shape[1] + 1, 1))[:R, :R].copy(); c = R / cells; h = int(c * .95); y, x = np.mgrid[-h:h, -h:h].astype(np.float32); d = np.hypot(x, y) / h; N = noise(R, 40, seed)
    for k in np.concatenate([r.permutation(cells * cells) for _ in range(rounds)]):          # a second round covers what is left of the first tile and its seams
        cy, cx = (np.array(divmod(int(k), cells)) + .5 + r.uniform(-.3, .3, 2)) * c; A = scans[int(r.integers(len(scans)))]; n, m = A.shape[:2]; oy, ox = r.integers(0, n if n == m else n - 2 * h + 1), r.integers(0, m); P = A[np.ix_((np.arange(2 * h) + oy) % n, (np.arange(2 * h) + ox) % m)]
        if r.random() < .5: P = P[:, ::-1].copy(); P[..., 3] *= -1
        for _ in range(int(r.integers(turns))): P = turn(P)
        s = np.ix_((np.arange(-h, h) + int(cy)) % R, (np.arange(-h, h) + int(cx)) % R); X_ = X[s]; w = (1 / (1 + np.exp(-((.70 - d) * 12 + N[s] * .9 + (P[..., 5] - X_[..., 5]) * .8))) * (d < 1))[..., None]; X[s] = X_ * (1 - w) + P * w
    return X


def grain(X, seed, amount=.035):          # what is left of large tone: soft, two sizes, no shape one could recognise
    X[..., :3] *= (1 + amount * .4 * np.clip(noise(R, 5, seed, 2), -2, 2) + amount * .4 * np.clip(noise(R, 26, seed + 1, 3), -2, 2))[..., None]; return X


def save(name, X, want, bump=1.0, what='BCR NMO', rough=(.8, 1)):
    nx, ny = X[..., 3] * bump, X[..., 4] * bump; l = np.sqrt(nx * nx + ny * ny + 1); w = lambda k, a: cv2.imwrite(os.path.join(O, name + '_%s.tif' % k), q(a)[..., [2, 1, 0, 3]], [cv2.IMWRITE_TIFF_COMPRESSION, 8])
    if 'BCR' in what: c = X[..., :3]; c = np.clip(c / c.mean((0, 1), dtype=np.float64) * np.float32(want), 0, 1); w('BCR', np.dstack([srgb(c), np.clip(X[..., 6], *rough)]))
    if 'NMO' in what: w('NMO', np.dstack([nx / l * .5 + .5, .5 - .5 * ny / l, np.zeros_like(nx), np.clip(X[..., 7], 0, 1)]))
    print(name, 'mean', c.mean((0, 1), dtype=np.float64).round(3) if 'BCR' in what else '-', 'slope %.3f occlusion %.2f' % (np.hypot(nx, ny).mean(), X[..., 7].mean()))
    for k in what.split():
        p = LAY + '%s_%s.edds' % (name, k); o = os.path.join(ADDON, p + '.meta'); o_ = o if os.path.exists(o) else None; t = open(o_ or os.path.join(ADDON, LAY, 'HouseLayer_ClayPlaster_%s.edds.meta' % k), encoding='utf-8').read(); open(os.path.join(EN, p + '.meta'), 'w', encoding='utf-8', newline='\n').write(t if o_ else re.sub(r'Name "[^"]+"', 'Name "{%s}%s"' % (gid(p), p), t, count=1))


def plain(own, tone): a = scan(LAY + 'HouseLayer_ClayPlaster', 1.6, 22, 46, own, tone); return a[int(.215 * len(a)):]          # its upper fifth shows a lattice of canes: turned pieces of it look like drawn rectangles


def clay(seed=3):
    a = plain(.5, .9); s = scan('Prefabs/Rocks/Cliffs/_Layers/CliffLayer_Sand', 1.1, 12, 14, .2, .8)          # of the sand only the fine grain
    X = scatter([a], 7, seed, rounds=2); S = scatter([s], 9, seed + 1); X[..., 3:5] = X[..., 3:5] * 1.0 + S[..., 3:5] * 1.45; X[..., :3] *= 1 + (S[..., :3] - 1) * .6; X[..., 7] = np.minimum(X[..., 7], 1) * (.6 + .4 * S[..., 7]); return X


if __name__ == '__main__':
    a = sys.argv[1:] or ['clay', 'cracks', 'plaster']
    if 'clay' in a: save('HouseLayer_ClayEven', grain(clay(), 31), (.450, .345, .245), 1.0)
    if 'cracks' in a:
        X = clay(); c = scan(P_ + 'DirtWall_01/_Layers/DirtWallLayer_Plates', 1.5, 20, 40); d = scan(P_ + 'DirtWall_01/_Layers/DirtWallLayer_Plates', 1.05, 20, 40); C = scatter([c, d], 8, 17)
        w = (1 / (1 + np.exp(-(noise(R, 5, 41, 3) - .25) * 3)))[..., None]; X[..., 3:5] = X[..., 3:5] * (1 - .35 * w) + C[..., 3:5] * w * 1.0; X[..., 7:] = X[..., 7:] * (1 - w) + X[..., 7:] * C[..., 7:] * w; save('HouseLayer_ClayCracked', X, None, 1.0, 'NMO')
    if 'plaster' in a:
        k = plain(.5, .7); g = scan(P_ + 'Mosque_01/_Layers/MosqueV5Layer_Concrete', 2.0, 22, 46, .1, .45); g[..., 3:5] *= .5; X = scatter([k, g], 7, 23, rounds=2); save('HouseLayer_PlasterWorn', grain(X, 37, .03), (.399, .311, .214), .9); save('HouseLayer_PlasterPale', X, (.52, .44, .35), .9, 'BCR')

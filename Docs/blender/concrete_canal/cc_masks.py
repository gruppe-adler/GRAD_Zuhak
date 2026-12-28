"""Mask (R = wet and stained, G = broken or worn to the aggregate, B = silt and dust) and relief (NMO) of the canal strip. The pattern of the borders comes from our own concrete and sand scans, the
places from the shape (cc_profile.py). python cc_masks.py -> ~/Documents/Shashpul_concrete_canal/build/*.tif"""
import os, sys
import numpy as np
from PIL import Image; Image.MAX_IMAGE_PIXELS = None
HERE = os.path.dirname(os.path.abspath(__file__)); sys.dont_write_bytecode = True; sys.path.insert(0, HERE)
from cc_profile import *
ADDON = os.path.abspath(os.path.join(HERE, '..', '..', '..')); OUT = os.path.join(os.path.expanduser('~'), 'Documents', 'Shashpul_concrete_canal', 'build'); os.makedirs(OUT, exist_ok=True); W, H = 4096, 1024
u = (np.arange(W) + 0.5) / W * LEN; v = (np.arange(H) + 0.5) / H * VH; X, Z = at(v).T; Z2, R = Z[:, None], np.random.RandomState(5); px, py = LEN / W, VH / H; ss = lambda a, b, x: (lambda t: t * t * (3 - 2 * t))(np.clip((x - a) / (b - a), 0, 1))
P = {'conc': 'Prefabs/Structures/Mosque_01/_Layers/MosqueV5Layer_Concrete_BCR', 'worn': 'Prefabs/Structures/AfghanHouses/_Layers/HouseLayer_ConcreteWorn_BCR', 'sand': 'Prefabs/Rocks/Cliffs/_Layers/CliffLayer_SandCream_BCR', 'brok': 'Prefabs/Structures/AfghanHouses/_Layers/HouseLayer_ConcreteWorn_NMO'}


def blur(a, su, sv):
    fu = np.fft.fftfreq(a.shape[1]); a2 = np.concatenate([a, a[::-1]]); F = np.fft.fft2(a2); f0 = np.fft.fftfreq(a2.shape[0])[:, None]
    return np.real(np.fft.ifft2(F * np.exp(-2 * np.pi ** 2 * ((fu[None] * su) ** 2 + (f0 * sv) ** 2))))[:a.shape[0]]


def scan(k, n, ou, ov, ch=None, soft=0):
    """a scan laid over the strip, n tiles along its length, stretched to an even spread 0..1"""
    im = Image.open(os.path.join(ADDON, P[k] + '.tif')); s = int(round(W / n)); a = np.asarray((im.convert('RGB').convert('L') if ch is None else im.getchannel(ch)).resize((s, s), Image.LANCZOS), np.float32); iv = ((v / (LEN / n) + ov) % 1 * s).astype(int); iu = ((u / (LEN / n) + ou) % 1 * s).astype(int); a = a[iv][:, iu]
    if soft: a = blur(a, soft, soft)
    return np.interp(a, np.percentile(a, np.linspace(0, 100, 101)), np.linspace(0, 1, 101))


big = lambda s: (lambda a: (a - a.mean()) / a.std())(blur(np.random.RandomState(s).randn(H, W), 110, 60)); g1, g2, g3 = big(1), big(2), big(3); mid = (lambda a: (a - a.mean()) / a.std())(blur(np.random.RandomState(4).randn(H, W), 26, 18))
sc, sw, sd, sb = scan('conc', 3, .3, .1), scan('worn', 2, .1, .6), scan('sand', 5, .5, .2), scan('conc', 5, .7, .4, soft=2)
vv = v[:, None]; inside, top, outer = vv < VI, (vv >= VI) & (vv <= VO), vv > VO
du = np.abs((u + POUR / 2) % POUR - POUR / 2)[None]               # distance to the next pour joint
chip = np.zeros((H, W))                                        # broken edges, same places as in the mesh
for k, e, sg in ((0, VI, 1), (1, VO, -1)):
    a, b = edge(k, u); lo, hi = (e - a, e + b) if k == 0 else (e - b, e + a); lim = 0.021; dep = np.maximum(a, b); on = np.clip((dep - lim) / 0.006, 0, 1); chip = np.maximum(chip, on * np.clip(np.minimum(vv - lo + 0.004, hi + 0.004 - vv) / 0.004, 0, 1))
    chip = np.maximum(chip, 0.75 * (sb > 0.62) * np.clip(1 - np.abs(vv - e) / 0.016, 0, 1))       # worn round
worn = ss(0.62, 0.95, 0.30 * sc + 0.30 * sw + 0.4 * ss(-0.4, 2.0, g1 + 0.6 * mid)) * np.where(top, 1.0, 0.42)
G = np.clip(np.maximum(chip, worn), 0, 1)
line = 0.055 + 0.018 * g2 + 0.010 * mid; run = blur((R.rand(H, W) > 0.992) * (np.abs(vv - VI) < 0.05) * 1.0, 3, 1); run = blur(np.repeat(run.max(0, keepdims=True), H, 0), 3, 0); run = run / run.max()
wet = ss(0.03, -0.02, Z2 - line + 0.030 * (sw - 0.5)) * (0.62 + 0.38 * ss(0.03, -0.06, Z2)); old = 0.38 * np.exp(-((Z2 - line - 0.012) / 0.010) ** 2) * (0.4 + sc); Rr = np.where(inside, np.maximum(wet, old), 0)
streak = run * (0.35 + 0.65 * sc) * ss(-0.12, 0.10, Z2) * np.where(vv > VO, ss(0, 0.012, vv - VO), np.where(inside, 1, 0)) * 0.55; Rr = np.maximum(Rr, streak) + 0.35 * ss(1.0, 2.2, g3) * outer * sw
crack = np.zeros((H, W))                                       # settling cracks, from edge to edge
for x0 in (0.83, 2.9, 5.35, 7.2):
    x = x0; 
    for j in range(int(0.30 / py), H):
        x += R.normal(0, 0.0032) + 0.0006 * np.sin(j * 0.03 + x0); i = int((x % LEN) / px); crack[j, i] = 1
        if R.rand() < 0.35: crack[j, (i + 1) % W] = 1
crack = np.clip(blur(crack, 0.8, 0.8) * 2.2, 0, 1) * (0.5 + 0.5 * sc); Rr = np.maximum(Rr, 0.55 * crack); joint = np.exp(-(du / 0.004) ** 2) * np.ones((H, 1))
bed = inside * ss(-0.18, -0.29, Z2 + 0.05 * (sd - 0.5)); silt = 0.12 + 0.63 * ss(0.15, 1.5, g2 + 0.7 * mid + 0.8 * (sd - 0.5)); Rr = np.maximum(Rr, bed * (0.80 + 0.20 * sw))      # the bed is stained dark like the walls under water, silt only lies in patches: clear water shows it
B = np.maximum.reduce([ss(0.055, -0.045, Z2 + 0.085 * (sd - 0.5) - 0.02 * g3) * outer * (1 - 0.7 * ss(-0.12, -0.34, Z2 + 0.10 * (sd - 0.5) + 0.03 * g1)), 0.6 * ss(0.66, 0.98, 0.45 * sd + 0.15 * sc + 0.45 * ss(-1, 1.6, g2)) * top, bed * silt, 0.8 * np.exp(-(du / 0.016) ** 2) * ss(0.35, 0.7, sd) * (Z2 < 0.10)])
mid0 = ss(0.02, 0.07, vv); Rr = Rr * mid0 + 0.9 * (1 - mid0); G = G * mid0 * (1 - 0.5 * wet * inside); B = B * mid0 + 0.40 * (1 - mid0)      # the two halves meet in the middle of the floor: the same thin silt on both
mask = np.stack([np.clip(q, 0, 1) for q in (Rr, G, B)], -1); Image.fromarray((mask * 255 + 0.5).astype(np.uint8)).save(os.path.join(OUT, 'GZ_ConcreteCanal_MASK.tif'), compression='tiff_lzw')
# relief [m]
h = np.zeros((H, W)) + 0.0009 * g1 + 0.0007 * mid
for z0 in (-0.13, 0.015, -0.22): h += np.where(inside | outer, 1, 0) * (0.0012 * np.exp(-((Z2 - z0 - 0.0015 * g2) / 0.0022) ** 2) * ss(0.15, 0.6, sw))      # fins between the boards of the formwork
bd = np.floor((np.where(inside, Z2, Z2 + 0.03) + 0.13) / 0.145); h += np.where(inside | outer, 0.0011, 0) * np.sin(bd * 2.4)
pits = blur((R.rand(H, W) > 0.99965) * 1.0, 1.6, 1.9); pits = np.clip(pits / np.percentile(pits[pits > 1e-3], 97), 0, 1) * (Z2 > -0.2); rough = scan('conc', 7, .2, .5); fine = scan('conc', 4, .6, .7)
h += -0.0022 * pits - 0.0028 * crack - 0.0045 * joint + chip * (0.0046 * (rough - 0.6)) + 0.0014 * worn * (fine - 0.7) - 0.0010 * wet * inside * (sw - 0.5) + 0.0006 * (blur(sc, 1, 1) - 0.5)
gu = (np.roll(h, -1, 1) - np.roll(h, 1, 1)) / (2 * px); gv = np.gradient(h, py, axis=0); gu, gv = np.clip(gu, -0.9, 0.9), np.clip(gv, -0.9, 0.9); n = np.stack([-gu, -gv, np.ones_like(h)], -1); n /= np.linalg.norm(n, axis=-1, keepdims=True)
ao = np.clip(1 - 0.75 * crack - 0.55 * joint - 0.4 * pits - 60 * np.clip(blur(h, 6, 6) - h, 0, 0.006), 0.2, 1); half = np.interp(v, V, [0.9, 0.86, 0.80, 1, 1, 0.97, 0.80, 0.85])[:, None]; ao = ao * half
# picture row 0 = v 0 = top of the picture; UV v runs up, so the mesh uses 1 - v (cc_build.py) and up in the texture is -v on the strip
nmo = np.stack([0.5 + 0.5 * n[..., 0], 1 - (0.5 + 0.5 * -n[..., 1]), np.zeros_like(h), ao], -1); Image.fromarray((np.clip(nmo, 0, 1) * 255 + 0.5).astype(np.uint8)).save(os.path.join(OUT, 'GZ_ConcreteCanal_NMO.tif'), compression='tiff_lzw')
Image.fromarray((mask[:, :2048] * 255).astype(np.uint8)).save(os.path.join(OUT, 'look_mask.png')); Image.fromarray((np.clip(nmo[:, :2048, :3], 0, 1) * 255).astype(np.uint8)).save(os.path.join(OUT, 'look_nmo.png')); print('mean R G B', mask.mean((0, 1)).round(2), 'V', V.round(3))

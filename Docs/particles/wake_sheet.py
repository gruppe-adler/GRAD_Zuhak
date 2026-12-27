"""Foam wake behind a stone as a looping 8x8 sprite sheet (needs numpy + PIL).
  python wake_sheet.py <folder with Foam_01_MASK.png and foam_ca.png> <out folder>
One card per stone instead of many foam puffs: foam that is carried by a current reads as one connected sheet, puffs read as dots (user, 2026-12-27).
Method: a 2D water simulation (current, stone, bed friction, eddies). Foam is born in bursts at the edge of the stone, is carried off and dissolves.
The amount of foam decides where the foam lace of the game closes up and where it tears open. The lace itself only drifts with a smooth current:
moved with the eddies it smears into strokes (versions 1 and 2, "too many strokes, not organic", user).
Loop: two stretches of the simulation are faded into each other, taken where they resemble each other most.
Units: 1 = width of the stone at the water line. The card covers x -1.2..1.2 across and z -0.7..4.1 downstream; stone in the middle of x, at z 0.
Row 0 of every cell is the DOWNSTREAM end. No hole for the stone: foam is also born under it and streams out at its back, real stones are uneven
and cut the card along their own outline (user, 2026-12-27).
The simulation is kept in <out folder>/wake_sim.npy and used again; delete it after a change in simulate()."""
import os, sys
import numpy as np
from PIL import Image

N, CW, CH = 64, 512, 1024            # frames, pixels of a cell across and along: the card is twice as long as wide, so both ways are equally sharp
X0, X1, Z0, Z1 = -1.2, 1.2, -0.7, 4.1
RUN = 1.6                            # stone widths the free current moves in one loop
SPREAD = 0.15                        # how fast the two bands of foam drift apart behind the stone (share of the current). A 3D run (SPlisHSPlasH,
                                     # 2026-12-27) shows two ridges of water that open into a V with clear water between; a flat simulation has none
CLEAR = 0.45                         # how much faster foam dissolves in the middle; much more leaves two bare legs
H = 1 / 48                           # cell of the simulation; its water reaches x -2.4..2.4, z -1.5..5.25, further than the card


def ss(a, b, v):
    t = np.clip((v - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def load(path, size):
    im = Image.open(path)
    im = im.getchannel('A') if im.mode == 'RGBA' else im.convert('L')
    a = np.asarray(im.resize((size, size), Image.LANCZOS), np.float32)
    r = np.empty(a.size, np.float32)
    r[np.argsort(a.ravel(), kind='stable')] = np.linspace(0, 1, a.size)      # every grey value equally often: the mask then sets the covered share
    return r.reshape(a.shape)


def tap(t, u, v):
    n = t.shape[0]
    u, v = (u % 1) * n, (v % 1) * n
    i, j = np.floor(u).astype(int), np.floor(v).astype(int)
    fu, fv = (u - i).astype(np.float32), (v - j).astype(np.float32)
    i, j = i % n, j % n
    k, l = (i + 1) % n, (j + 1) % n
    return (t[j, i] * (1 - fu) + t[j, k] * fu) * (1 - fv) + (t[l, i] * (1 - fu) + t[l, k] * fu) * fv


def noise(rng, shape, size):
    """soft random field, mean 0, deviation 1, tiling; size = width of a patch in cells"""
    ky, kx = np.meshgrid(np.fft.fftfreq(shape[0]), np.fft.fftfreq(shape[1]), indexing='ij')
    v = np.fft.ifft2(np.fft.fft2(rng.standard_normal(shape)) * np.exp(-(ky * ky + kx * kx) * (size * 2.2) ** 2)).real
    return ((v - v.mean()) / v.std()).astype(np.float32)


def at(q, j, i):
    """bilinear, wraps"""
    h, w = q.shape
    j0, i0 = np.floor(j).astype(np.int32), np.floor(i).astype(np.int32)
    fj, fi = j - j0, i - i0
    j0, i0 = j0 % h, i0 % w
    j1, i1 = (j0 + 1) % h, (i0 + 1) % w
    return (q[j0, i0] * (1 - fi) + q[j0, i1] * fi) * (1 - fj) + (q[j1, i0] * (1 - fi) + q[j1, i1] * fi) * fj


def carry(q, u, v, dt, J, I):
    """MacCormack: keeps edges that the plain step would blur"""
    jb, ib = J - v * dt / H, I - u * dt / H
    f = at(q, jb, ib)
    r = f + 0.5 * (q - at(f, J + v * dt / H, I + u * dt / H))
    j0, i0 = np.floor(jb).astype(np.int32), np.floor(ib).astype(np.int32)
    h, w = q.shape
    c = [q[(j0 + a) % h, (i0 + b) % w] for a in (0, 1) for b in (0, 1)]
    return np.clip(r, np.minimum.reduce(c), np.maximum.reduce(c))


def simulate(steps, warm, seed=7):
    """amount of foam on the card for every step"""
    rng = np.random.default_rng(seed)
    nx, nz = int(4.8 / H), int(6.75 / H)
    J, I = np.meshgrid(np.arange(nz, dtype=np.float32), np.arange(nx, dtype=np.float32), indexing='ij')
    x, z = (I + 0.5) * H - 2.4, (J + 0.5) * H - 1.5
    ang = np.arctan2(x, -z)                                               # 0 = upstream face
    r = np.hypot(x, z)
    body = 1 - ss(0.45, 0.49, r)
    gate = np.maximum(1 - ss(-1.45, -1.1, z), ss(4.6, 5.1, z))            # the water is set back to the plain current outside
    kz, kx = np.meshgrid(np.fft.fftfreq(nz), np.fft.rfftfreq(nx), indexing='ij')
    kz, kx = 2 * np.pi * kz, 2 * np.pi * kx
    k2 = kz * kz + kx * kx
    k2[0, 0] = 1
    smooth = np.exp(-k2 * 0.02)                                           # stands for the finest eddies
    u, v, foam = 0.02 * noise(rng, x.shape, 12), np.ones_like(x), np.zeros_like(x)
    dt, keep = RUN / N, []
    PUSH = 0.25                                                           # foam floats on top, where the water is faster than in the middle of its depth
    ring = np.exp(-(np.maximum(r - 0.5, 0) / 0.05) ** 2) * (r > 0.42)
    where = 0.40 + 0.95 * ss(0.8, 1.5, np.abs(ang)) - 1.15 * ss(1.9, 2.6, np.abs(ang))      # most at the flanks, where the water plunges
    under = 1 - ss(0.36, 0.52, r)
    drift = 0.55 * (1 - ss(0.40, 0.55, r)) + PUSH * ss(0.5, 0.75, r)      # what lies under the stone is carried through
    apart = SPREAD * np.clip(x / 0.5, -1.7, 1.7) * ss(0.25, 1.1, z)       # grows outwards, so the bands also fan out
    clear = CLEAR * np.exp(-(x / (0.12 + 0.10 * np.maximum(z, 0))) ** 2) * ss(0.7, 1.5, z)          # the middle clears first
    burst, nxt = [noise(rng, x.shape, 7) for _ in range(2)], 0
    for n in range(warm + steps):
        u, v, foam = carry(u, u, v, dt, J, I), carry(v, u, v, dt, J, I), carry(foam, u + apart, v + drift, dt, J, I)
        if n % 5 == 0:                                                    # rough bed: small random kicks, strongest close to the stone
            psi = noise(rng, x.shape, 6) * H * 1.0
            kick = 0.05 + 0.32 * np.exp(-((r - 0.75) / 0.55) ** 2)
            u, v = u + kick * (np.roll(psi, -1, 0) - np.roll(psi, 1, 0)) / (2 * H), v - kick * (np.roll(psi, -1, 1) - np.roll(psi, 1, 1)) / (2 * H)
        u, v = u * (1 - 0.35 * dt), v + (1 - v) * 0.35 * dt                # bed friction and slope
        for _ in range(2):
            u, v = u * (1 - body) * (1 - gate), (v * (1 - body)) * (1 - gate) + gate
            U, V = np.fft.rfft2(u) * smooth, np.fft.rfft2(v) * smooth
            d = (kx * U + kz * V) / k2
            d[0, 0] = 0
            u, v = np.fft.irfft2(U - kx * d, x.shape).astype(np.float32), np.fft.irfft2(V - kz * d, x.shape).astype(np.float32)
        if n % 14 == 0:
            burst = [burst[1], noise(rng, x.shape, 7)]
        q = (n % 14) / 14
        b = np.clip(0.75 + 0.75 * (burst[0] * (1 - q) + burst[1] * q), 0, 2)
        foam = np.minimum(foam + (ring * where * 5.0 + under * ss(-0.45, 0.0, z) * 0.9) * b * dt, 1.1)
        foam = np.maximum(foam * (1 - (0.28 + clear) * dt) - 0.03 * dt, 0)
        if n >= warm:
            keep.append(foam[int((Z0 + 1.5) / H):int(round((Z1 + 1.5) / H)), int((X0 + 2.4) / H):int(round((X1 + 2.4) / H))][::-1].copy())
    print('speed in the shelter %.2f, beside the stone %.2f' % (v[(abs(x) < 0.25) & (abs(z - 1) < 0.3)].mean(), v[(abs(abs(x) - 0.75) < 0.1) & (abs(z) < 0.2)].mean()))
    return np.array(keep)


def grow(a):
    return np.asarray(Image.fromarray(a.astype(np.float32)).resize((CW, CH), Image.BICUBIC), np.float32)


def frames(src, out):
    fine, big = load(os.path.join(src, 'Foam_01_MASK.png'), 1024), load(os.path.join(src, 'foam_ca.png'), 256)
    sim = os.path.join(out, 'wake_sim.npy')
    k = np.load(sim) if os.path.exists(sim) else simulate(420, 420)       # about 45 s
    np.save(sim, k)
    thin = k[:, ::4, ::4].reshape(len(k), -1)
    cost = [np.abs(thin[o:o + N] - thin[o + N:o + 2 * N]).mean() for o in range(len(k) - 2 * N)]
    o = int(np.argmin(cost))
    print('loop starts at step %d, difference %.3f (mean %.3f)' % (o, cost[o], np.mean(cost)))
    x, z = np.meshgrid(X0 + (np.arange(CW) + 0.5) / CW * (X1 - X0), Z1 - (np.arange(CH) + 0.5) / CH * (Z1 - Z0))
    x, z = x.astype(np.float32), z.astype(np.float32)
    edge = ss(X0, X0 + 0.25, x) * ss(-X1, -X1 + 0.25, -x) * ss(Z0, Z0 + 0.1, z) * ss(-Z1, -Z1 + 1.0, -z)
    speed = 0.9 - 0.35 * np.exp(-(x / 0.7) ** 2) * ss(-0.6, 0.6, z)
    for f in range(N):
        t = f / N
        m = grow(k[o + N + f] * (1 - t) + k[o + f] * t) / np.sqrt((1 - t) ** 2 + t * t) ** 0.6
        w, lace = [1 - abs(2 * p - 1) for p in (t, (t + 0.5) % 1)], 0
        for p, s, wi in ((t, 0.0, w[0]), ((t + 0.5) % 1, 0.37, w[1])):
            bx, bz = x - 0.05 * x * p, z - speed * RUN * (p - 0.5)
            lace = lace + wi * (0.42 * tap(fine, bx / 2.4 + s, bz / 2.4 + 1.7 * s) + 0.58 * tap(big, bx / 1.5 + 2 * s, bz / 1.5 + s) - 0.5)
        lace = np.clip(0.5 + lace / np.hypot(*w) * 1.25, 0, 1)
        m = (1 - np.exp(-1.5 * np.maximum(m, 0))) * edge
        body = ss(1 - m - 0.02, 1 - m + 0.30, lace)                       # thick foam still keeps some holes, thin foam reaches far
        al = body * (0.22 + 0.78 * ss(0.12, 0.72, m)) * ss(0.02, 0.2, m)  # bright only where there is much foam, a veil of bubbles further down
        al = al + (1 - al) * 0.30 * ss(0.15, 0.9, m)                      # milky water between the lace
        yield np.clip(0.62 + 0.38 * lace * ss(0.1, 0.7, m) + 0.12 * body, 0, 1), np.clip(al, 0, 1)


def main(src, out):
    os.makedirs(out, exist_ok=True)
    sheet, keep = np.zeros((8 * CH, 8 * CW, 4), np.uint8), []
    for f, (c, a) in enumerate(frames(src, out)):
        cell = np.dstack([c, c, c, a])
        sheet[f // 8 * CH:f // 8 * CH + CH, f % 8 * CW:f % 8 * CW + CW] = (cell * 255 + 0.5).astype(np.uint8)
        keep.append(a)
    d = [float(np.abs(keep[(i + 1) % N] - keep[i]).mean()) for i in range(N)]
    print('change between frames: mean %.4f, last to first %.4f' % (np.mean(d), d[-1]), '| alpha at the cell borders at most', max(max(k[0].max(), k[-1].max(), k[:, 0].max(), k[:, -1].max()) for k in keep))
    Image.fromarray(sheet, 'RGBA').save(os.path.join(out, 'T_GZ_Water_Wake_8x8_BCA.png'), compress_level=3)
    yy, xx = np.mgrid[0:800, 0:400]
    rock = np.hypot((xx - 200) / 400 * 2.4, 4.1 - yy / 800 * 4.8) < 0.5
    pics = []
    for f in range(0, N, 2):
        a = np.asarray(Image.fromarray((keep[f] * 255).astype(np.uint8)).resize((400, 800), Image.BILINEAR), np.float32)[..., None] / 255
        im = np.array([92, 84, 72.]) * (1 - a * 0.8) + 225 * a * 0.8
        im[rock] = (60, 54, 50)
        pics.append(Image.fromarray(im.astype(np.uint8)))
    pics[0].save(os.path.join(out, 'wake.gif'), save_all=True, append_images=pics[1:], duration=83, loop=0)
    s = Image.new('RGB', (1600, 800))
    for i in range(4):
        s.paste(pics[i * 8], (400 * i, 0))
    s.save(os.path.join(out, 'wake_preview.png'))


if __name__ == '__main__':
    main(sys.argv[1], sys.argv[2])

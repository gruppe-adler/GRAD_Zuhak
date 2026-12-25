"""Clay houses with cellars -> FBX (LOD0..3, colliders, probe volumes, portals, wall tree, tunnel socket) + baked maps per clay slot.
One continuous clay surface per house, cut out of a voxel volume (after rooms_rework/rq_build.py, whose noise, simplifier and clay
marks are reused); wood and matting are separate parts. No loose stones, no furniture in the mesh.
  blender --factory-startup -b --python-exit-code 1 --python ch_build.py
Env: CH_HOUSE 01..06, CH_OUT (staging, never the addon), CH_BAKE 1, CH_VOX 0.045, CH_TRIS (clay LOD0)"""
import bpy, bmesh, json, math, os, sys, time
import numpy as np
from mathutils import Vector, Matrix
from mathutils.bvhtree import BVHTree
import openvdb as vdb
T0 = time.time()
HERE = os.path.dirname(os.path.abspath(__file__)); RR = os.path.join(HERE, '..', 'rooms_rework')
sys.dont_write_bytecode = True
sys.path[:0] = [HERE, RR]
from rq_noise import *
import rq_qem
from ch_layout import *
exec(compile(open(os.path.join(RR, 'rq_clay.py'), encoding='utf-8').read(), 'rq_clay', 'exec'))
exec(compile(open(os.path.join(HERE, 'ch_surface.py'), encoding='utf-8').read(), 'ch_surface', 'exec'))
E = os.environ.get
ID = E('CH_HOUSE', '01'); H = HOUSES[ID]; NAME = PREFIX + ID; CELL = H.get('cell'); SEED = H['seed']
ROOT = E('CH_OUT', os.path.join(os.path.expanduser('~'), 'Documents', STAGE))
OUT = os.path.join(ROOT, 'build', NAME); os.makedirs(OUT, exist_ok=True)
assert 'addons' not in os.path.abspath(OUT).lower(), 'never stage inside the addon'
VOX = float(E('CH_VOX', '0.045')); CLIP = 0.28; CUT = 0.30
REP = dict(house=NAME, title=H['title'])
rng = np.random.RandomState(SEED)


def log(*a): print('[ch%s %6.1fs]' % (ID, time.time() - T0), *a, flush=True)


# ---------------------------------------------------------------------------------------------- 1 volume
ROOMS, OPEN, STAIRS = H['rooms'], H['openings'], H['stairs']
UPV = lambda d: (-d[1], d[0])
sx, sy, su = H['socket']; SP = np.array([sx, sy, FLOOR_C + 1.0]); SU = np.array([*su, 0.0]); SL = np.array([-su[1], su[0], 0.0])
xs = [v for b in H['bodies'] for v in b[:2]] + [v for r in ROOMS.values() for v in r[:2]] + [sx] * ('closed' not in H) + list(H.get('landing', ())[:2]) + [st['start'][0] + (st['dir'][0] == 0) * k for st in STAIRS for k in (-.5, .5)]
ys = [v for b in H['bodies'] for v in b[2:4]] + [v for r in ROOMS.values() for v in r[2:4]] + [sy] * ('closed' not in H) + list(H.get('landing', ())[2:4]) + [st['start'][1] + (st['dir'][1] == 0) * k for st in STAIRS for k in (-.5, .5)]
top = max([b[4] + b[5] for b in H['bodies']] + [p[4] + p[5] for p in H.get('parapets', [])] + [r[5] + 1.6 for r in ROOMS.values() if r[6] == 'dome'] + [o[3] + o[4] for o in H.get('rounds', [])]) + 0.45
lo = np.array([min(xs) - 0.9, min(ys) - 0.9, FLOOR_C - H.get('deep', 0.45)]); hi = np.array([max(xs) + 0.9, max(ys) + 0.9, top])
ilo = np.floor(lo / VOX).astype(int); sh = np.ceil(hi / VOX).astype(int) - ilo
ax = [((np.arange(sh[k]) + ilo[k]) * VOX).astype(np.float32) for k in range(3)]
log('grid', sh.tolist(), '%.1f M' % (sh.prod() / 1e6))


def door_near(P, r0, r1):
    """1 at door frames and the tunnel joint (nothing may move there), 0 beyond"""
    w = np.zeros(len(P), np.float32)
    for x, y, d, ww, hh, z, k in OPEN:
        if k == 'door':
            w = np.maximum(w, 1 - ss(r0, r1, np.maximum(np.hypot(P[:, 0] - x, P[:, 1] - y) - 0.55, np.abs(P[:, 2] - z - hh / 2) - hh / 2)))
    return np.maximum(w, 1 - ss(0.9, 1.7, np.maximum(np.abs((P - SP) @ SU), np.abs((P - SP) @ SL) * 0.8)) * 1.0)


def up3(c, n):
    """trilinear blow-up of a coarse array"""
    for a in range(3):
        t = np.arange(n[a]) / ST; i = np.minimum(t.astype(int), c.shape[a] - 2); f = (t - i).astype(np.float32)
        s = [None, None, None]; s[a] = slice(None)
        c = np.take(c, i, a) * (1 - f[tuple(s)]) + np.take(c, i + 1, a) * f[tuple(s)]
    return c


ST = 5
cs = [int(math.ceil(n / ST)) + 2 for n in sh]
CP = np.stack(np.meshgrid(*[((np.arange(cs[k]) * ST + ilo[k]) * VOX).astype(np.float32) for k in range(3)], indexing='ij'), -1).reshape(-1, 3)
fix = 1 - door_near(CP, 0.15, 1.3)
Q = CP * np.array([1, 1, 0.55], np.float32)
hs = 1.35
# crooked walls: every wall bows and leans its own way, corners are not square, floors and roofs sag
wx = (0.13 * gn(Q, 0.33, SEED + 1) + 0.085 * gn(Q, 0.85, SEED + 2)) * fix * hs
wy = (0.13 * gn(Q, 0.33, SEED + 3) + 0.085 * gn(Q, 0.85, SEED + 4)) * fix * hs
wz = (0.05 * gn(Q, 0.45, SEED + 5) + 0.03 * gn(Q, 1.3, SEED + 6)) * fix
rz = max(b[4] for b in H['bodies'])
if CELL:                                                       # the borders of a cell stay where the grid wants them, the path over the roof stays level
    b_ = ss(0.0, 0.9, np.minimum(np.minimum(CP[:, 0], CELL[0] - CP[:, 0]), CELL[1] - CP[:, 1])); wx, wy = wx * b_, wy * b_; wz = wz * (1 - 0.7 * ss(2.8, 3.2, CP[:, 2]) * ss(GAP - 0.6, GAP, CP[:, 1])) * (0.3 + 0.7 * b_)
W_ = [up3(a.reshape(cs), sh) for a in (wx, wy, wz)]
X = ax[0][:, None, None] + W_[0]; Y = ax[1][None, :, None] + W_[1]; Z_ = ax[2][None, None, :] + W_[2]
Xr, Yr, Zr = np.broadcast_arrays(ax[0][:, None, None], ax[1][None, :, None], ax[2][None, None, :])
g = np.full(tuple(sh), -CLIP, np.float32)                      # + in the clay, - in the air


def win_(b, m=0.45):
    a0 = [max(0, int((b[2 * k] - m) / VOX) - ilo[k]) for k in range(3)]; a1 = [min(sh[k], int((b[2 * k + 1] + m) / VOX) - ilo[k] + 1) for k in range(3)]
    return tuple(slice(p, q) for p, q in zip(a0, a1))


def boxsd(b, s, raw=False, taper=0.0, rd=0.0):
    x, y, z = (Xr[s], Yr[s], Zr[s]) if raw else (X[s], Y[s], Z_[s])
    t = taper * np.maximum(z, 0)
    dx = np.abs(x - (b[0] + b[1]) / 2) - (b[1] - b[0]) / 2 + t; dy = np.abs(y - (b[2] + b[3]) / 2) - (b[3] - b[2]) / 2 + t; dz = np.abs(z - (b[4] + b[5]) / 2) - (b[5] - b[4]) / 2
    xy = np.maximum(dx, dy) if not rd else np.hypot(np.maximum(dx + rd, 0), np.maximum(dy + rd, 0)) + np.minimum(np.maximum(dx + rd, dy + rd), 0) - rd    # round plan corners
    return np.maximum(xy, dz)


def add(b, sd=None, k=0.05, **kw):
    s = win_(b); v = -(boxsd(b, s, **kw) if sd is None else sd(s)); a = g[s]
    h_ = np.maximum(k - np.abs(a - v), 0) / k
    g[s] = np.clip(np.maximum(a, v) + h_ * h_ * k / 4, -CLIP, CLIP)


def cut(b, sd=None, k=0.02, **kw):
    s = win_(b); v = boxsd(b, s, **kw) if sd is None else sd(s); a = g[s]
    h_ = np.maximum(k - np.abs(a - v), 0) / k
    g[s] = np.clip(np.minimum(a, v) - h_ * h_ * k / 4, -CLIP, CLIP)


def decay():
    """broken, knocked off and washed out: the lists of th_decay.py"""
    n3 = lambda s, f, k: gn(np.stack([Xr[s], Yr[s], Zr[s]], -1).reshape(-1, 3).astype(np.float32), f, SEED + k).reshape(Xr[s].shape)
    for x, y, z, rx, ry, rz_ in H.get('gouges', []):
        cut((x - rx, x + rx, y - ry, y + ry, z - rz_, z + rz_), sd=lambda s: (np.sqrt(((X[s] - x) / rx) ** 2 + ((Y[s] - y) / ry) ** 2 + ((Z_[s] - z) / rz_) ** 2) - 1) * min(rx, ry, rz_) + 0.03 * n3(s, 3.5, 61), k=0.015)
    for x, y, a_, w, z, dep in H.get('breaks', []):              # brick by brick: courses of 10 cm, half bricks of 14 cm
        def f(s):
            u, v = (Xr[s] - x, Yr[s] - y) if a_ == 0 else (Yr[s] - y, Xr[s] - x); o_ = 0.5 * np.mod(np.floor(Zr[s] / 0.1), 2); i = np.floor(u / 0.14 + o_); j = np.mod(np.sin(i * 12.9898 + SEED) * 43758.5453, 1.0); t = np.clip(1 - np.abs((i + 0.5 - o_) * 0.14 / w) ** 1.6, 0, 1); lv = z + 0.5 + 0.1 - (dep + 0.12) * t + 0.10 * (j - 0.5); lv = np.where(t > 0, np.ceil(lv / 0.1) * 0.1, 99)
            return np.maximum(np.maximum(lv - Zr[s], np.abs(v) - 0.42), np.abs(u) - w)
        cut((x - (w if a_ == 0 else 0.42), x + (w if a_ == 0 else 0.42), y - (0.42 if a_ == 0 else w), y + (0.42 if a_ == 0 else w), z, z + 0.9), sd=f, k=0.004)
    for x, z1, z0 in H.get('gullies', []):
        def f(s): r_ = 0.055 + 0.05 * (z1 - Zr[s]) / (z1 - z0); return np.maximum(np.hypot(X[s] - x - 0.05 * np.sin(2.1 * Zr[s] + x) - 0.018 * np.sin(7.3 * Zr[s]), Y[s] + r_ - 0.05) - r_, np.maximum(z0 - Zr[s], Zr[s] - z1))
        cut((x - 0.2, x + 0.2, -0.2, 0.1, z0, z1), sd=f, k=0.03)
    for x0, x1, z, h_ in H.get('coves', []):
        def f(s): p = 1 - ((Zr[s] - z - h_ * 0.42) / (h_ / 2)) ** 2; e = ss(0.0, 0.3, np.minimum(Xr[s] - x0, x1 - Xr[s])); return np.where(p * e > 0, Y[s] - 0.10 * p * e * (0.75 + 0.6 * n3(s, 2.0, 63)), 0.3)
        cut((x0, x1, -0.15, 0.15, z, z + h_), sd=f, k=0.02)


def dome_sd(r, grow, H_, z0):
    a, b_ = (r[1] - r[0]) / 2 + grow, (r[3] - r[2]) / 2 + grow; cx, cy = (r[0] + r[1]) / 2, (r[2] + r[3]) / 2

    def f(s):
        t = np.clip((Z_[s] - z0) / (H_ + grow), 0, 1.2); p = 2 + 7 * np.clip(1 - 1.8 * t, 0, 1) ** 1.5
        q = ((np.abs(X[s] - cx) / a) ** p + (np.abs(Y[s] - cy) / b_) ** p + 1e-9) ** (1 / p)
        return np.maximum((np.sqrt(q * q + np.minimum(t, 1.2) ** 2) - 1) * min(a, b_, H_ + grow) * 0.85, z0 - Z_[s])
    return f


TAPER = 0.03
for bi, (x0, x1, y0, y1, zr, par) in enumerate(H['bodies']):
    RD = H.get('rd', (0.16, 0.30, 0.22, 0.36, 0.18, 0.26)[(bi + SEED) % 6])
    add((x0, x1, y0, y1, H.get('base', -1.0), zr), taper=H.get('taper', TAPER), rd=RD)
    if par:                                                   # parapet: worn down here, still standing there
        f = lambda s: np.maximum(np.maximum(np.maximum(boxsd((x0, x1, y0, y1, zr - 0.3, zr + par), s, taper=TAPER, rd=RD),
                                            -boxsd((x0 + 0.27, x1 - 0.27, y0 + 0.27, y1 - 0.27, zr - 1, zr + 3), s, taper=TAPER)), -9), PARN[s[0], s[1]][:, :, None] + Zr[s] - zr - par)
        g2 = np.stack(np.meshgrid(ax[0], ax[1], indexing='ij') + [np.zeros((sh[0], sh[1]), np.float32)], -1).reshape(-1, 3).astype(np.float32)
        PARN = (0.10 + 0.22 * gn(g2, 0.55, SEED + 21) + 0.12 * gn(g2, 1.7, SEED + 22) + 0.3 * ss(0.32, 0.5, gn(g2, 0.7, SEED + 23))).reshape(sh[0], sh[1])
        add((x0, x1, y0, y1, zr - 0.3, zr + par), sd=f, k=0.09)
for x0, x1, y0, y1, zr, par in H.get('parapets', []):          # single runs of parapet, worn like the others
    g2 = np.stack(np.meshgrid(ax[0], ax[1], indexing='ij') + [np.zeros((sh[0], sh[1]), np.float32)], -1).reshape(-1, 3).astype(np.float32)
    PARN = (0.02 + 0.13 * gn(g2, 0.55, SEED + 21) + 0.09 * gn(g2, 1.7, SEED + 22) + 0.16 * ss(0.32, 0.5, gn(g2, 0.7, SEED + 23))).reshape(sh[0], sh[1])
    add((x0, x1, y0, y1, zr - 0.3, zr + par + 0.12), sd=lambda s: np.maximum(boxsd((x0, x1, y0, y1, zr - 0.3, zr + par + 0.12), s, rd=0.05), PARN[s[0], s[1]][:, :, None] + Zr[s] - zr - par), k=0.09)
for cx_, cy_, r_, zr, par in H.get('rounds', []):              # a round corner; on the roof its wall goes on as a breastwork, open towards the house
    add((cx_ - r_, cx_ + r_, cy_ - r_, cy_ + r_, H.get('base', -1.0), zr), sd=lambda s: np.maximum(np.hypot(X[s] - cx_, Y[s] - cy_) - r_, Z_[s] - zr), k=0.09)
    add((cx_ - r_, cx_ + r_, cy_ - r_, cy_ + r_, zr - 0.3, zr + par), sd=lambda s: np.maximum(np.maximum(np.abs(np.hypot(X[s] - cx_, Y[s] - cy_) - r_ + 0.17) - 0.17, np.minimum(X[s] - cx_, Y[s] - cy_) - 0.1), np.maximum(zr - 0.3 - Zr[s], Zr[s] - zr - par + 0.09 * np.sin(2.1 * X[s] + 1.3 * Y[s]) + 0.4 * W_[2][s])), k=0.09)
for w in H.get('walls', []):
    add((*w[:4], -1.0, w[4]), taper=0.02, k=0.08)
for w in H.get('kerb', []):
    add((*w[:4], -1.0, w[4]), k=0.08)
DOME_H = 1.32
for n, r in ROOMS.items():
    if r[6] == 'dome':
        add((r[0] - 0.4, r[1] + 0.4, r[2] - 0.4, r[3] + 0.4, 1.5, r[5] + 2.0), sd=dome_sd(r, 0.27, DOME_H, r[5] - 0.15), k=0.16)
if 'landing' in H: (lx0, lx1, ly0, ly1, lz) = H['landing']; add((lx0, lx1, ly0, ly1, -1.0, lz), taper=0.01, k=0.04)
for x0, x1, y0, y1, z0 in H['gaps']: cut((x0, x1, y0, y1, z0, z0 + 2.6), k=0.10)
for x0, x1, y0, y1, z1 in H['steps']: add((x0, x1, y0, y1, z1 - 0.7, z1), k=0.05)
if 'ruin' in H:                                                # the fallen part: walls broken down in steps, lowest at the far corner
    g2 = np.stack(np.meshgrid(ax[0], ax[1], indexing='ij') + [np.zeros((sh[0], sh[1]), np.float32)], -1).reshape(-1, 3).astype(np.float32)
    brk = (2.95 - 2.0 * ss(0.4, 5.2, g2[:, 0] - 0.22 * g2[:, 1]) + 0.55 * gn(g2, 0.8, SEED + 31) + 0.30 * gn(g2, 2.1, SEED + 32) + 5 * (1 - ss(0.05, 0.5, g2[:, 0]))).reshape(sh[0], sh[1])
    g = np.minimum(g, np.clip((brk[:, :, None] - Zr) * 0.6, -CLIP, CLIP))
if GROUND is not None: g = np.maximum(g, np.clip(GROUND - Zr, -CLIP, CLIP))          # the ground outside: closed far below the terrain, cut off later
VOIDS = []
for n, (x0, x1, y0, y1, z0, z1, kind) in ROOMS.items():
    if kind == 'dome':
        cut((x0, x1, y0, y1, z0, z1)); cut((x0, x1, y0, y1, z1 - 0.2, z1 + DOME_H), sd=dome_sd((x0, x1, y0, y1), 0.0, DOME_H, z1 - 0.15))
    elif kind == 'cellar':                                     # dug: ceiling a low vault, so earth carries it
        def f(s, b=(x0, x1, y0, y1, z0, z1)):
            u = np.minimum(np.abs(X[s] - (b[0] + b[1]) / 2) / ((b[1] - b[0]) / 2), 1.2); v = np.minimum(np.abs(Y[s] - (b[2] + b[3]) / 2) / ((b[3] - b[2]) / 2), 1.2)
            return np.maximum(boxsd(b, s), (Z_[s] - b[5] + 0.42 * np.maximum(u ** 4, v ** 4)) * 0.8)
        cut((x0, x1, y0, y1, z0, z1), sd=f, k=0.12)
    elif kind == 'porch':
        op = H['open'][n]; cut((x0, x1, y0 - 0.6 * (-1 in op), y1 + 0.6 * (1 in op), z0, z1)); continue
    else:
        cut((x0, x1, y0, y1, z0, z1))
    VOIDS.append((x0, x1, y0, y1, z0, z1 + (DOME_H if kind == 'dome' else 0), kind))
CELLS = []                                                     # stair voids: (box, tread z)
for b in H.get('adds', []): add(b, k=0.05)
for b in H.get('digs', []): cut(b, k=0.05)
decay()
if 'skylight' in H:                                            # a square hole in the roof with a kerb round it
    kx, ky, kh = H['skylight']; add((kx - kh - 0.24, kx + kh + 0.24, ky - kh - 0.24, ky + kh + 0.24, rz - 0.2, rz + 0.15), k=0.06); cut((kx - kh, kx + kh, ky - kh, ky + kh, rz - 0.8, rz + 0.6), k=0.03)
for st in STAIRS:
    if 'spiral' in st:
        cx, cy = st['spiral']; s = win_((cx - 1.4, cx + 1.4, cy - 1.4, cy + 1.4, FLOOR_C, 2.6))
        R_ = np.hypot(Xr[s] - cx, Yr[s] - cy); A_ = np.mod((st['a0'] - np.degrees(np.arctan2(Yr[s] - cy, Xr[s] - cx))) , 360.0)
        n = st['n']; tot = -st['da'] * n
        i = np.minimum(np.floor(A_ / -st['da']) + 1, n); tz = np.where(A_ < tot + st['tail'], st['z'] - i * st['rise'], 9.0)
        rad = np.maximum(R_ - st['r1'] - W_[0][s] * 0.6, st['r0'] + 0.35 * W_[1][s] - R_)
        frac = np.mod(A_, -st['da']) / -st['da'] * np.radians(-st['da']) * R_
        v = np.maximum(np.maximum(rad, tz - Zr[s]), Zr[s] - tz - 2.12)
        g[s] = np.clip(np.minimum(g[s], np.where(A_ < tot + st['tail'], v, 9)), -CLIP, CLIP)
        VOIDS.append((cx - 1.3, cx + 1.3, cy - 1.3, cy + 1.3, FLOOR_C, 0.05, 'stair')); CELLS.append(((cx - 1.3, cx + 1.3, cy - 1.3, cy + 1.3), FLOOR_C, 0.2))
        continue
    d = st['dir']; q = UPV(d); up = st.get('up'); hd = st.get('head', 2.12); rough = st.get('rough'); out_ = st.get('out')
    if up:                                                    # solid flight first
        for i in range(st['n']):
            a = [st['start'][k] + d[k] * i * st['run'] for k in (0, 1)]; b = [st['start'][k] + d[k] * (st['n'] * st['run'] + 0.02) for k in (0, 1)]
            z = st['z'] + (i + 1) * st['rise']
            bx = [min(a[0], b[0]) - abs(q[0]) * st['w'] / 2, max(a[0], b[0]) + abs(q[0]) * st['w'] / 2, min(a[1], b[1]) - abs(q[1]) * st['w'] / 2, max(a[1], b[1]) + abs(q[1]) * st['w'] / 2]
            add((*bx, z - st['rise'] - 0.05 if i else (-1.0 if out_ else z - 0.4), z), raw=True, k=0.001)
    if st.get('solid'):                                       # the flight stands in a room: solid mud down to the floor, its wall side runs into the wall
        for i in range(st['n'] - 1):
            a = [st['start'][k] + d[k] * i * st['run'] for k in (0, 1)]; b = [a[k] + d[k] * (st['run'] + 0.02) for k in (0, 1)]; lo_, hi_ = [st['w'] / 2 + (0.3 if st['side'] == v else 0) for v in (-1, 1)]
            c_ = [(p[0] + q[0] * e, p[1] + q[1] * e) for p in (a, b) for e in (-lo_, hi_)]
            add((min(v[0] for v in c_), max(v[0] for v in c_), min(v[1] for v in c_), max(v[1] for v in c_), FLOOR_C - 0.4, st['z'] - (i + 1) * st['rise']), raw=True, k=0.001)
    for i in range(st['n'] + (1 if st.get('landing') else 0)):
        land = i == st['n']
        a = [st['start'][k] + d[k] * i * st['run'] for k in (0, 1)]; b = [a[k] + d[k] * (st.get('landing', 0) if land else st['run']) for k in (0, 1)]
        if i == 0 and st.get('landing'):
            a = [a[k] - d[k] * st['landing'] for k in (0, 1)]
        j = i - 1 if land else i
        z = st['z'] + (j + 1) * st['rise'] * (1 if up else -1)
        if not up and not land and i == st['n'] - 1: z = max(z, FLOOR_C)
        ww = st['w'] / 2 * (1 + (0.16 * math.sin(i * 0.9) + 0.1 * math.sin(i * 0.37 + 2) if rough else 0))
        bx = [min(a[0], b[0]) - abs(q[0]) * ww, max(a[0], b[0]) + abs(q[0]) * ww, min(a[1], b[1]) - abs(q[1]) * ww, max(a[1], b[1]) + abs(q[1]) * ww]
        tb = (*bx, z, z + hd)
        s = win_(tb)
        sd_ = np.maximum(np.maximum(np.maximum(np.abs(Xr[s] + 0.5 * W_[0][s] * abs(q[0]) - (tb[0] + tb[1]) / 2) - (tb[1] - tb[0]) / 2, np.abs(Yr[s] + 0.5 * W_[1][s] * abs(q[1]) - (tb[2] + tb[3]) / 2) - (tb[3] - tb[2]) / 2), z - Zr[s]), Zr[s] - z - hd)
        g[s] = np.minimum(g[s], np.clip(sd_, -CLIP, CLIP)); CELLS.append((bx, z, z + hd))
        if not out_: VOIDS.append((*bx, z, z + min(hd, 2.3), 'upstair' if up else 'stair'))
for x0, x1, y0, y1, hh in H.get('bench', []):
    fz = [r[4] for r in ROOMS.values() if r[0] - 0.1 <= x0 and r[1] + 0.1 >= x1 and r[2] - 0.1 <= y0 and r[3] + 0.1 >= y1 and r[4] > -1][0]
    add((x0 - 0.2, x1 + 0.2, y0 - 0.0, y1 + 0.0, fz - 0.2, fz - 0.2 + hh), k=0.05) if min(abs(x0 - r[0]) for r in ROOMS.values()) < 0.02 or True else None
for x, y, d, w, h, z, kind in OPEN:                            # doorways exact, windows and passages crooked
    q = UPV(d); L = 0.62 if kind != 'win' else 0.55
    b = (x - abs(d[0]) * L - abs(q[0]) * w / 2, x + abs(d[0]) * L + abs(q[0]) * w / 2, y - abs(d[1]) * L - abs(q[1]) * w / 2, y + abs(d[1]) * L + abs(q[1]) * w / 2, z, z + h)
    if kind in ('pass', 'gate'):                               # head arched
        def f(s, b=b):
            u = np.abs((X[s] - x) * q[0] + (Y[s] - y) * q[1]) / (w / 2)
            return np.maximum(boxsd(b, s), (Z_[s] - b[5] + 0.30 * np.minimum(u, 1.2) ** 2.6) * 0.8)
        cut(b, sd=f)
    elif kind == 'win':                                        # splayed: wider towards the room
        def f(s, b=b):
            t = (X[s] - x) * d[0] + (Y[s] - y) * d[1]; u = np.abs((X[s] - x) * q[0] + (Y[s] - y) * q[1])
            return np.maximum(np.maximum(u - w / 2 - 0.30 * np.maximum(-t, 0), np.abs(t) - L), np.maximum(z - 0.12 * np.maximum(-t, 0) - Z_[s], Z_[s] - z - h))
        cut((b[0] - 0.2, b[1] + 0.2, b[2] - 0.2, b[3] + 0.2, b[4] - 0.1, b[5]), sd=f)
    else:
        cut(b, raw=True)
        if z > -1 and z < 1 and not CELL:                      # worn mud threshold outside
            o = (x + d[0] * 0.55, y + d[1] * 0.55)
            add((o[0] - abs(d[0]) * 0.32 - abs(q[0]) * 0.75, o[0] + abs(d[0]) * 0.32 + abs(q[0]) * 0.75, o[1] - abs(d[1]) * 0.32 - abs(q[1]) * 0.75, o[1] + abs(d[1]) * 0.32 + abs(q[1]) * 0.75, -0.6, z - 0.09), k=0.05)
for ni, (x, y, d, z, w, h, dep) in enumerate(H['niches']):     # hand-cut: floor level, sides lean, head low arch, every one another
    q = UPV(d); ln, ar, sk = rng.uniform(-0.05, 0.08), rng.uniform(0.10, 0.34), rng.uniform(-0.05, 0.05)
    b = (x - abs(d[0]) * 0.3 - abs(q[0]) * w / 2, x + abs(d[0]) * dep + abs(q[0]) * w / 2, y - abs(d[1]) * 0.3 - abs(q[1]) * w / 2, y + abs(d[1]) * dep + abs(q[1]) * w / 2, z, z + h)
    if d[0] < 0: b = (x - dep, x + 0.3, *b[2:])
    if d[1] < 0: b = (*b[:2], y - dep, y + 0.3, *b[4:])

    def f(s):
        t = (Xr[s] - x) * d[0] + (Yr[s] - y) * d[1]; u = (X[s] - x) * q[0] + (Y[s] - y) * q[1]; zz = (Zr[s] - z) / h
        u = u - sk * zz; hw = w / 2 - ln * zz - 0.05 * np.sin(zz * 5 + ni)
        a = np.abs(u) / (w / 2)
        return np.maximum(np.maximum(np.maximum(np.abs(u) - hw, t - dep * (1 - 0.18 * np.maximum(zz, 0) ** 2)), -0.4 - t), np.maximum(z - Zr[s], (Zr[s] - z - h * (1 - ar * np.minimum(a, 1.2) ** 2.4)) * 0.8))
    cut(b, sd=f, k=0.03)


def tl(P):
    d = P - SP
    return d @ SU, d @ SL, P[:, 2] - FLOOR_C


tb = [SP - SU * 1.6 - np.abs(SL) * 0.8, SP + SU * 0.6 + np.abs(SL) * 0.8]
tb = (min(tb[0][0], tb[1][0]), max(tb[0][0], tb[1][0]), min(tb[0][1], tb[1][1]), max(tb[0][1], tb[1][1]), FLOOR_C, FLOOR_C + 2.2)


def tube(s):                                                   # the tunnel's ring, 1.6 x 2.2 with round corners
    l = np.abs((Xr[s] - sx) * SL[0] + (Yr[s] - sy) * SL[1]); z = np.abs(Zr[s] - FLOOR_C - 1.1); t = (Xr[s] - sx) * SU[0] + (Yr[s] - sy) * SU[1]
    a, b = l - 0.5, z - 0.8
    return np.maximum(np.hypot(np.maximum(a, 0), np.maximum(b, 0)) + np.minimum(np.maximum(a, b), 0) - 0.3, np.maximum(t - 0.4, -1.7 - t))


if not H.get('closed'): cut(tb, sd=tube)


def blur(a, sig):
    s = sig / VOX; r = int(math.ceil(2.6 * s)); k = np.exp(-0.5 * (np.arange(-r, r + 1) / s) ** 2); k = (k / k.sum()).astype(np.float32)
    for axis in range(3):
        p = np.pad(a, [(r, r) if i == axis else (0, 0) for i in range(3)], mode='edge'); o = np.zeros_like(a)
        for i, w in enumerate(k):
            sl = [slice(None)] * 3; sl[axis] = slice(i, i + a.shape[axis]); o += w * p[tuple(sl)]
        a = o
    return a


bw = up3((ss(-0.3, 0.35, gn(CP, 0.8, SEED + 41)) * fix).reshape(cs), sh)
stp = np.zeros((sh[0], sh[1], sh[2]), bool)
for bx, z0, z1 in CELLS:                                       # treads keep their edges
    stp[win_((*bx, z0 - 0.2, z0 + 0.5), 0.05)] = True
bw = np.where(stp, 0, bw); gs = blur(g, 0.034); gb = blur(g, 0.075); g = gs + (gb - gs) * bw; del gs, gb, bw, stp
log('volume')
gg = vdb.FloatGrid(); gg.background = CLIP; gg.copyFromArray(-g, ijk=tuple(int(x) for x in ilo)); gg.transform = vdb.createLinearTransform(VOX)
pts, quads = gg.convertToQuads(isovalue=0.0); pts = np.asarray(pts, float); quads = np.asarray(quads, np.int64)
F = np.concatenate([quads[:, [0, 1, 2]], quads[:, [0, 2, 3]]])
cr = np.cross(pts[F[:, 1]] - pts[F[:, 0]], pts[F[:, 2]] - pts[F[:, 0]])
if (pts[F].mean(1) * cr).sum() < 0: F = F[:, ::-1]; cr = -cr
c = pts[F].mean(1); nz = cr[:, 2] / np.maximum(np.linalg.norm(cr, axis=1), 1e-12)
mg = ((c < (ilo + 3) * VOX) | (c > (ilo + sh - 4) * VOX)).any(1)
inv = np.zeros(len(F), bool)
for v in VOIDS + [(sx - 1, sx + 1, sy - 1, sy + 1, FLOOR_C, -1, 'c')]:
    inv |= (c[:, 0] > v[0] - 0.25) & (c[:, 0] < v[1] + 0.25) & (c[:, 1] > v[2] - 0.25) & (c[:, 1] < v[3] + 0.25)
F = F[~(mg | ((np.abs(c[:, 2] - (9e9 if GROUND is None else GROUND)) < 0.05) & (nz > 0.6) & ~inv))]


def edges_of(F): return np.unique(np.sort(np.concatenate([F[:, [0, 1]], F[:, [1, 2]], F[:, [2, 0]]]), axis=1), axis=0)


def compact(P, F):
    u = np.unique(F); r = -np.ones(len(P), int); r[u] = np.arange(len(u)); return P[u], r[F]


def biggest(P, F):
    ed = edges_of(F); lab = np.arange(len(P))
    while True:                                                # label spreading with pointer jumping
        m = np.minimum(lab[ed[:, 0]], lab[ed[:, 1]]); n = lab.copy(); np.minimum.at(n, lab[ed[:, 0]], m); np.minimum.at(n, lab[ed[:, 1]], m); n = n[n]
        if (n == lab).all(): break
        lab = n
    fl = lab[F[:, 0]]; u, k = np.unique(fl, return_counts=True); best = u[k.argmax()]
    return F[fl == best], sorted(k.tolist())[::-1][1:6]


def clip(P, F, tcut):
    """cuts the surface square at the joint and drops what lies beyond"""
    t, l, z = tl(P); d = t - tcut; near = (np.abs(l) < 1.25) & (z > -0.4) & (z < 2.7) & (t < 0.8) & (t > -1)
    d = np.where(near, d, -1.0); d = np.where(np.abs(d) < 1e-4, -1e-4, d); newP, cache, out = list(P), {}, []

    def mid(a, b):
        k = (min(a, b), max(a, b))
        if k not in cache:
            w = d[a] / (d[a] - d[b]); cache[k] = len(newP); newP.append(P[a] + (P[b] - P[a]) * w)
        return cache[k]
    side = d[F] > 0; m = side.sum(1); keep = F[m == 0]
    for f in F[(m > 0) & (m < 3)]:
        s_ = [d[v] > 0 for v in f]
        if sum(s_) == 2:
            i = s_.index(False); a, b, e = f[i], f[(i + 1) % 3], f[(i + 2) % 3]; out.append((a, mid(a, b), mid(a, e)))
        else:
            i = s_.index(True); a, b, e = f[i], f[(i + 1) % 3], f[(i + 2) % 3]; p, q_ = mid(a, b), mid(a, e); out += [(p, b, e), (p, e, q_)]
    return np.array(newP), np.concatenate([keep, np.array(out, np.int64).reshape(-1, 3)])


P, F = clip(pts, F, -CUT - 0.045); F, dropped = biggest(P, F); P, F = compact(P, F)
REP['loose_pieces_dropped'] = dropped
log('surface', len(F), 'dropped pieces', dropped)
ED = edges_of(F)


def smooth_attr(a, F, it, ed, lam=0.6):
    deg = np.bincount(ed.ravel(), minlength=len(a)).astype(float)[(...,) + (None,) * (a.ndim - 1)]
    for _ in range(it):
        s = np.zeros_like(a)
        for k in range(a.shape[1]) if a.ndim > 1 else [None]:
            v = a if k is None else a[:, k]; r = np.bincount(ed[:, 0], v[ed[:, 1]], len(a)) + np.bincount(ed[:, 1], v[ed[:, 0]], len(a))
            if k is None: s = r
            else: s[:, k] = r
        a = a + lam * (s / np.maximum(deg, 1) - a)
    return a


def vnormals(P, F, it=0, ed=None):
    fn = np.cross(P[F[:, 1]] - P[F[:, 0]], P[F[:, 2]] - P[F[:, 0]])
    n = np.stack([sum(np.bincount(F[:, k], fn[:, j], len(P)) for k in range(3)) for j in range(3)], 1); n /= np.maximum(np.linalg.norm(n, axis=1), 1e-12)[:, None]
    if it: n = smooth_attr(n, F, it, ed); n /= np.maximum(np.linalg.norm(n, axis=1), 1e-12)[:, None]
    return n


# ---------------------------------------------------------------------------------------------- 2 broad shape
def zones(P, N):
    """0 outside, 1 rooms, 2 cellar and stairs down: asked a hand's breadth out in the air"""
    Q = P + N * 0.09; z = np.zeros(len(P), int); best = np.full(len(P), 0.16); far, fk = np.full(len(P), 0.5), np.zeros(len(P), int)
    for v in VOIDS:
        d = np.max([v[0] - Q[:, 0], Q[:, 0] - v[1], v[2] - Q[:, 1], Q[:, 1] - v[3], (v[4] - 0.1 - Q[:, 2]), Q[:, 2] - v[5]], 0)
        k = {'cellar': 2, 'stable': 2, 'stair': 2, 'open': 0, 'porch': 0}.get(v[6], 1)
        if v[6] == 'stair': d = np.where(Q[:, 2] > -0.02, 9, d)
        if v[6] == 'dome':                                     # the dome's own shell, seen from the roof, is outside
            c_ = np.array([(v[0] + v[1]) / 2, (v[2] + v[3]) / 2, v[5] - DOME_H - 0.3]); d = np.where((Q[:, 2] > v[5] - DOME_H + 0.12) & (((P - c_) * N).sum(1) > 0), 9, d)
        m = d < best - (0.0 if k == 2 else 0.0); z[m] = k; best[m] = d[m]; m = d < far; fk[m] = k; far[m] = d[m]
    if ZO: deep = np.max([np.min([Q[:, 0] - b[0], b[1] - Q[:, 0], Q[:, 1] - b[2], b[3] - Q[:, 1], b[4] - Q[:, 2]], 0) for b in H['bodies']], 0) > 0.15; m = (best == 0.16) & deep; z[m] = fk[m]      # a wall worn away deeper than that is still indoors
    for x, y, d, w, h, zz, kind in OPEN:                       # through a wall: the outer half belongs outside
        t = (Q[:, 0] - x) * d[0] + (Q[:, 1] - y) * d[1]; u = np.abs((Q[:, 0] - x) * -d[1] + (Q[:, 1] - y) * d[0])
        m = (np.abs(t) < 0.5) & (u < w / 2 + 0.22) & (Q[:, 2] > zz - 0.15) & (Q[:, 2] < zz + h + 0.1) & (best > 0.0)
        r_ = 2 if zz < -1 else 1
        if kind == 'pass': z[m] = r_
        else: z[m & (t <= 0.0)] = r_; z[m & (t > 0.0)] = 0
    for x, y, d, zz, w, h, dep in H['niches']:
        t = (Q[:, 0] - x) * d[0] + (Q[:, 1] - y) * d[1]; u = np.abs((Q[:, 0] - x) * -d[1] + (Q[:, 1] - y) * d[0])
        z[(t > -0.1) & (t < dep + 0.1) & (u < w / 2 + 0.1) & (np.abs(Q[:, 2] - zz - h / 2) < h / 2 + 0.1)] = 2 if zz < -1 else 1
    t, l, h_ = tl(Q); z[(t > -2) & (np.abs(l) < 1.3) & (h_ < 2.7)] = 2
    if 'skylight' in H: kx, ky, kh = H['skylight']; m = (np.maximum(np.abs(Q[:, 0] - kx), np.abs(Q[:, 1] - ky)) < kh + 0.1) & (Q[:, 2] > 2.8); z[m] = np.where(Q[m, 2] < R - 0.16, 1, 0)
    if 'ruin' in H: z[(Q[:, 0] > 0.32) & (Q[:, 2] > 0.02) & (Q[:, 0] < 6)] = 0
    if 'spiral' in STAIRS[0]: z[(Q[:, 2] < 0.05) & (Q[:, 2] > FLOOR_C - 1) & (np.hypot(Q[:, 0] - STAIRS[0]['spiral'][0], Q[:, 1] - STAIRS[0]['spiral'][1]) < 1.6)] = 2
    return z


NS = vnormals(P, F, 25, ED); ZN = zones(P, NS); P32 = P.astype(np.float32)
CS = dict(BASE); CS.update(STYLES[['TT_Room_Cache', 'TT_Room_Barracks'][(int(ID.split('_')[0], 36) - 1) % 2]]); CS['seed'] = SEED + 500; CS['bellies'] = 10; CS['belly'] = 0.09
IS = dict(BASE, seed=SEED + 300, tool='mixed', mark_deg=20, marks=0.10, bed=0.0, spall=0.12, crack=0.75, gouge=0.05, smear=1.25, drip=0.15)
free = 1 - door_near(P32, 0.12, 0.8); stm = np.zeros(len(P))
for bx, z0, z1 in CELLS:
    stm = np.maximum(stm, ((P[:, 0] > bx[0] - .06) & (P[:, 0] < bx[1] + .06) & (P[:, 1] > bx[2] - .06) & (P[:, 1] < bx[3] + .06) & (np.abs(P[:, 2] - z0) < 0.26)).astype(float))
hc = broad_shape(P32 - np.array([0, 0, FLOOR_C], np.float32), NS, CS) * 0.75; hc *= np.where(NS[:, 2] > 0.6, 0.15, 1)
ho = shape_outside(P32 + np.array([0, 0, ZO], np.float32), NS, SEED, H); hi_ = shape_inside(P32, NS, SEED)
if CELL:                                                       # walls that touch a neighbour only ever swell into him, the roof path stays walkable
    ds = np.minimum(np.abs(P[:, 0]), np.abs(CELL[0] - P[:, 0])); sw = 0.010 + 0.5 * np.abs(ho); ho = np.where((ds < 0.16) & (np.abs(NS[:, 0]) > 0.6) | (np.abs(P[:, 1] - CELL[1]) < 0.16) & (NS[:, 1] > 0.6), sw, ho); ho = np.where((NS[:, 2] > 0.7) & (P[:, 1] > GAP - 0.3) & (P[:, 2] > R - 0.3), 0.35 * ho, ho)
hh = np.choose(ZN, [ho, hi_, hc]); hh = smooth_attr(hh, F, 6, ED) * free * (1 - 0.85 * smooth_attr(stm, F, 3, ED))
P2 = P + NS * hh[:, None]
RC = np.load(os.path.join(ROOT, 'kit.npz')); KL = RC['co']; ring = RC['ring']; rl = KL[ring]
t, l, z = tl(P2); sel = np.flatnonzero((t > -1.0) & (np.abs(l) < 1.3) & (z > -0.3) & (z < 2.6) & (t < 0.1))
A = rl[:, 1:3]; B = np.roll(A, -1, 0); ab = B - A; q = np.stack([l[sel], z[sel]], 1)
tt = np.clip(((q[:, None] - A) * ab).sum(2) / np.maximum((ab ** 2).sum(1), 1e-9), 0, 1); cc = A + ab * tt[..., None]; d2 = ((q[:, None] - cc) ** 2).sum(2); j = d2.argmin(1); cc = cc[np.arange(len(sel)), j]
w = ss(-0.85, -0.45, t[sel]); w[np.sqrt(d2.min(1)) > 0.3] = 0; dl = (cc - q) * w[:, None]
P2[sel] += SL * dl[:, :1] + np.array([0, 0, 1.0]) * dl[:, 1:]
f0 = np.cross(P[F[:, 1]] - P[F[:, 0]], P[F[:, 2]] - P[F[:, 0]]); f1 = np.cross(P2[F[:, 1]] - P2[F[:, 0]], P2[F[:, 2]] - P2[F[:, 0]])
REP['folded_faces'] = int(((f0 * f1).sum(1) < 0).sum())
bd = np.zeros(len(P), bool); e3 = np.sort(np.concatenate([F[:, [0, 1]], F[:, [1, 2]], F[:, [2, 0]]]), axis=1); ue, k_ = np.unique(e3, axis=0, return_counts=True); bd[ue[k_ == 1].ravel()] = True
for lam in (0.5, -0.52): P2 = np.where(bd[:, None], P2, smooth_attr(P2, F, 1, ED, lam))
P = P2; D_N = vnormals(P, F, 1, ED); ZN = zones(P, vnormals(P, F, 12, ED))
AREA = np.linalg.norm(np.cross(P[F[:, 1]] - P[F[:, 0]], P[F[:, 2]] - P[F[:, 0]]), axis=1) / 2
REP['area_m2'] = [round(float(AREA[ZN[F[:, 0]] == k].sum()), 1) for k in range(3)]
D_BVH = BVHTree.FromPolygons(P.tolist(), F.tolist()); log('shape', REP['folded_faces'], 'folded; area out/in/cellar', REP['area_m2'])


# ---------------------------------------------------------------------------------------------- 3 mid mesh, charts, atlas
def cut_level(P, F, s):
    """Cuts the mesh along s = 0.5 so that a material border runs as a smooth line, not from triangle to triangle: P, F, side of each face, face it came from"""
    s = s - 0.5; P = P.copy(); e = np.unique(np.sort(np.concatenate([F[:, [0, 1]], F[:, [1, 2]], F[:, [2, 0]]]), axis=1), axis=0); x = e[(s[e[:, 0]] > 0) != (s[e[:, 1]] > 0)]; f = s[x[:, 0]] / (s[x[:, 0]] - s[x[:, 1]])
    a = np.concatenate([x[:, 0], x[:, 1]]); b = np.concatenate([x[:, 1], x[:, 0]]); w = np.concatenate([f, 1 - f]); o = np.argsort(w); a, b, w = a[o], b[o], w[o]; _, i = np.unique(a, return_index=True); i = i[w[i] < 0.25]; P0 = P.copy()      # a corner close to the line moves onto it: no slivers
    P[a[i]] = P0[a[i]] + (P0[b[i]] - P0[a[i]]) * w[i, None]; s = s.copy(); s[a[i]] = 0; V, mid, out, side, src = P.tolist(), {}, [], [], []

    def m(p, q):
        k = (min(p, q), max(p, q))
        if k not in mid: g = s[k[0]] / (s[k[0]] - s[k[1]]); mid[k] = len(V); V.append((P[k[0]] + (P[k[1]] - P[k[0]]) * g).tolist())
        return mid[k]
    sg = np.sign(s).astype(int); S3 = sg[F]; plain = ~((S3 > 0).any(1) & (S3 < 0).any(1))
    for n, f_ in enumerate(F.tolist()):
        if plain[n]: out.append(f_); side.append(S3[n].sum() > 0); src.append(n); continue
        z = [k for k in range(3) if sg[f_[k]] == 0]
        if z: k = z[0]; A, B, C = f_[k], f_[(k + 1) % 3], f_[(k + 2) % 3]; q = m(B, C); new = [(A, B, q, B), (A, q, C, C)]
        else:
            k = next(k for k in range(3) if sg[f_[k]] != sg[f_[(k + 1) % 3]] and sg[f_[k]] != sg[f_[(k + 2) % 3]]); A, B, C = f_[k], f_[(k + 1) % 3], f_[(k + 2) % 3]; q, r = m(A, B), m(C, A); new = [(A, q, r, A), (q, B, C, B), (q, C, r, C)]
        for u, v, w_, h in new: out.append([u, v, w_]); side.append(sg[h] > 0); src.append(n)
    return np.array(V), np.array(out), np.array(side), np.array(src)


def jagged(P, F, z):
    """mean turn (degrees) from edge to edge along the borders of the zones z"""
    E3 = np.sort(np.concatenate([F[:, [0, 1]], F[:, [1, 2]], F[:, [2, 0]]]), axis=1); f = np.tile(np.arange(len(F)), 3); o = np.lexsort((E3[:, 1], E3[:, 0])); e, f = E3[o], f[o]; s = (e[1:] == e[:-1]).all(1); b = e[:-1][s][z[f[:-1][s]] != z[f[1:][s]]]; nx = {}
    for p, q in b.tolist(): nx.setdefault(p, []).append(q); nx.setdefault(q, []).append(p)
    r = [math.degrees((Vector(P[v]) - Vector(P[q[0]])).angle(Vector(P[q[1]]) - Vector(P[v]), 0)) for v, q in nx.items() if len(q) == 2]; return round(float(np.mean(r)), 1), len(b)


def blender_decimate(P, F, target, fixed):
    me = bpy.data.meshes.new('d'); me.from_pydata(P.tolist(), [], F.tolist()); o = bpy.data.objects.new('d', me); bpy.context.scene.collection.objects.link(o)
    m = o.modifiers.new('d', 'DECIMATE'); m.ratio = min(1, target / len(F)); m.use_collapse_triangulate = True
    vg = o.vertex_groups.new(name='w'); vg.add(np.flatnonzero(~fixed).tolist(), 1.0, 'REPLACE'); m.vertex_group = 'w'; m.vertex_group_factor = 1.0
    r = bpy.data.meshes.new_from_object(o.evaluated_get(bpy.context.evaluated_depsgraph_get()))
    P2 = np.array([v.co[:] for v in r.vertices]); F2 = np.array([list(p.vertices) for p in r.polygons]); bpy.data.objects.remove(o); return P2, F2


t, l, z = tl(P); jrim = bd & (np.abs(l) < 1.3) & (np.abs(t + CUT + 0.045) < 0.01)
M, MF = blender_decimate(P, F, int(E('CH_MID', '190000')), jrim)
M, MF = compact(M, MF); log('mid', len(MF))
med = edges_of(MF); fzv = zones(M, vnormals(M, MF, 3, med)); old_ = jagged(M, MF, np.median(fzv[MF], 1).astype(int)); s2, s0 = [smooth_attr((fzv == k).astype(float), MF, 5, med) for k in (2, 0)]
nM_ = len(M); M, MF, c2, src = cut_level(M, MF, s2); med = edges_of(MF); s0 = smooth_attr((zones(M, vnormals(M, MF, 3, med)) == 0).astype(float), MF, 5, med); M, MF, c0, src = cut_level(M, MF, s0); fz = np.where(c2[src], 2, np.where(c0, 0, 1)); log('zone borders: mean turn, edges', old_, '->', jagged(M, MF, fz), 'faces', len(MF))
HEAD = np.array([[math.cos(a), math.sin(a), 0] for a in np.arange(8) * math.pi / 4] + [[0, 0, 1], [0, 0, -1]])
med = edges_of(MF); fn = np.cross(M[MF[:, 1]] - M[MF[:, 0]], M[MF[:, 2]] - M[MF[:, 0]]); fn /= np.maximum(np.linalg.norm(fn, axis=1), 1e-12)[:, None]
sc = vnormals(M, MF, 2, med)[MF].mean(1); sc = (sc / np.linalg.norm(sc, axis=1)[:, None]) @ HEAD.T
lab = sc.argmax(1); ok = (fn @ HEAD.T) > 0.58; lab = np.where(ok[np.arange(len(MF)), lab], lab, np.where(ok, sc, -9).argmax(1))
# face neighbours
E3 = np.sort(np.concatenate([MF[:, [0, 1]], MF[:, [1, 2]], MF[:, [2, 0]]]), axis=1); fid = np.tile(np.arange(len(MF)), 3); od = np.lexsort((E3[:, 1], E3[:, 0])); e_, f_ = E3[od], fid[od]
sm_ = (e_[1:] == e_[:-1]).all(1); PA = np.stack([f_[:-1][sm_], f_[1:][sm_]], 1); PE = e_[:-1][sm_]
nb = [[] for _ in MF]
for a, b in PA.tolist(): nb[a].append(b); nb[b].append(a)
key = fz * 10 + lab
for _ in range(10):
    ch_ = 0; new = key.copy()
    for i in range(len(MF)):
        v = [key[j] for j in nb[i]]
        if len(v) == 3 and key[i] not in v[:3] or (len(v) == 3 and v.count(key[i]) == 1):
            for x in v:
                if x != key[i] and x // 10 == key[i] // 10 and v.count(x) >= 2 and ok[i, x % 10]: new[i] = x; ch_ += 1; break
    key = new
    if not ch_: break


def groups():
    ch = np.full(len(MF), -1); gr = []
    for i in range(len(MF)):
        if ch[i] >= 0: continue
        st = [i]; ch[i] = len(gr); gl = []
        while st:
            x = st.pop(); gl.append(x)
            for j in nb[x]:
                if ch[j] < 0 and key[j] == key[i]: ch[j] = ch[i]; st.append(j)
        gr.append(gl)
    return ch, gr


for _ in range(7):
    CH, gr = groups(); done = True
    for gl in sorted(gr, key=len):
        if len(gl) >= 60: break
        vt = {}
        for i in gl:
            for j in nb[i]:
                if key[j] != key[gl[0]]: vt[key[j]] = vt.get(key[j], 0) + 1
        own = [x for x in vt if x // 10 == key[gl[0]] // 10]     # a small chart joins its own zone; only an island goes over to the other one
        for x in sorted(own or vt, key=vt.get, reverse=True):
            if (fn[gl] @ HEAD[x % 10]).min() > (0.33 if len(gl) > 12 else 0.08): key[gl] = x; done = False; break
    if done: break
CH, gr = groups(); log('zone borders in the charts', jagged(M, MF, key // 10), 'without area', int((np.linalg.norm(np.cross(M[MF[:, 1]] - M[MF[:, 0]], M[MF[:, 2]] - M[MF[:, 0]]), axis=1) < 1e-9).sum())); NCH = len(gr); CK = np.array([key[g_[0]] for g_ in gr]); sizes = np.array([len(g_) for g_ in gr])


def axes(l):
    if l == 8: return np.array([1.0, 0, 0]), np.array([0, 1.0, 0])
    if l == 9: return np.array([-1.0, 0, 0]), np.array([0, 1.0, 0])
    return np.cross([0, 0, 1.0], HEAD[l]), np.array([0, 0, 1.0])


CAX = [axes(k % 10) for k in CK]; OFFU = np.random.RandomState(SEED).rand(NCH, 2) * 3
bord = {}
for (a, b), (va, vb) in zip(PA.tolist(), PE.tolist()):
    if CH[a] != CH[b] and CK[CH[a]] // 10 == CK[CH[b]] // 10: bord.setdefault((min(CH[a], CH[b]), max(CH[a], CH[b])), []).extend([va, vb])
adj = {}
for (a, b), v in bord.items(): adj.setdefault(a, []).append((len(v), b, v)); adj.setdefault(b, []).append((len(v), a, v))
plc = set()
import heapq
for c0 in np.argsort(-sizes):
    if c0 in plc: continue
    plc.add(c0); hq = [(-n, int(c0), b, id(v), v) for n, b, v in adj.get(c0, [])]; heapq.heapify(hq)
    while hq:
        _, a, b, _, v = heapq.heappop(hq)
        if b in plc: continue
        p = M[v]; OFFU[b] = (np.stack([p @ CAX[a][0], p @ CAX[a][1]], 1) + OFFU[a] - np.stack([p @ CAX[b][0], p @ CAX[b][1]], 1)).mean(0); plc.add(b)
        for n, e, v2 in adj.get(b, []):
            if e not in plc: heapq.heappush(hq, (-n, b, e, id(v2), v2))
uvp = lambda c, P: np.stack([P @ CAX[c][0], P @ CAX[c][1]], -1)
AT = np.zeros((NCH, 3)); REP['atlas'] = {}
for zi, zn in enumerate(('Outside', 'Inside', 'Cellar')):
    fi = np.flatnonzero(CK[CH] // 10 == zi); me = bpy.data.meshes.new('pk'); Pk, Fk = compact(M, MF[fi]); me.from_pydata(Pk.tolist(), [], Fk.tolist())
    o = bpy.data.objects.new('pk', me); bpy.context.scene.collection.objects.link(o); u = me.uv_layers.new(name='A'); buf = np.zeros((len(fi), 3, 2)); cz = CH[fi]
    for c in np.unique(cz): i = np.flatnonzero(cz == c); buf[i] = uvp(c, M[MF[fi[i]]]) * 0.03
    u.data.foreach_set('uv', buf.astype(np.float32).ravel())
    for x in bpy.context.scene.objects: x.select_set(x is o)
    bpy.context.view_layer.objects.active = o; bpy.ops.object.mode_set(mode='EDIT'); bpy.ops.mesh.select_all(action='SELECT'); bpy.ops.uv.select_all(action='SELECT')
    bpy.ops.uv.pack_islands(rotate=False, scale=True, margin_method='SCALED', margin=0.004, shape_method='AABB' if sizes.size > 900 else 'CONCAVE'); bpy.ops.object.mode_set(mode='OBJECT')
    q = np.empty(len(fi) * 6, np.float32); me.uv_layers['A'].data.foreach_get('uv', q); q = q.reshape(-1, 3, 2).astype(float) * 0.985; bpy.data.objects.remove(o)
    for c in np.unique(cz):
        i = np.flatnonzero(cz == c); a = uvp(c, M[MF[fi[i]]]).reshape(-1, 2); b = q[i].reshape(-1, 2); k = np.ptp(b, 0).sum() / np.ptp(a, 0).sum(); AT[c] = (k, *(b.mean(0) - a.mean(0) * k))
        assert np.abs(a * k + AT[c, 1:] - b).max() < 2e-3
    REP['atlas'][zn] = dict(charts=len(np.unique(cz)), px_per_m_at_2k=round(float(np.median(AT[np.unique(cz), 0])) * 2048))
log('atlas', REP['atlas'])

# ---------------------------------------------------------------------------------------------- 4 joint, LODs
if H.get('closed'): KL = KL[:0]; ring = ring[:0]                 # no way into the tunnels: no ring, the wall behind the stable is whole
KW = SP * [1, 1, 0] + np.array([0, 0, FLOOR_C]) + KL[:, :1] * SU + KL[:, 1:2] * SL + KL[:, 2:] * np.array([0, 0, 1.0])
nM = len(M); V = np.concatenate([M, KW]); FL_, KEY, MAT = [tuple(f) for f in MF.tolist()], [(int(c),) * 3 for c in CH], [int(CK[c] // 10) for c in CH]; nI = len(FL_)
nx = {}; de = set()
for f in MF.tolist():
    for k in range(3): de.add((f[k], f[(k + 1) % 3]))
for a, b in de:
    if (b, a) not in de: nx[a] = b
loops, used = [], set()
for a in list(nx):
    lp = []
    while a not in used and a in nx: used.add(a); lp.append(a); a = nx[a]
    if lp: loops.append(lp)
t, l, z = tl(M); cand = [[]] if H.get('closed') else [x for x in loops if np.abs(t[x] + CUT + 0.045).max() < 0.02 and np.abs(l[x]).max() < 1.4]; assert len(cand) == 1, [len(x) for x in cand]
AL, BL = [int(i) + nM for i in ring], cand[0]
ang = lambda ids: np.arctan2(tl(V[ids])[2] - 1.1, tl(V[ids])[1])
if AL and np.diff(np.unwrap(ang(AL))).mean() < 0: AL = AL[::-1]
if AL and np.diff(np.unwrap(ang(BL))).mean() < 0: BL = BL[::-1]
j0 = int(((V[BL] - V[AL[0]]) ** 2).sum(1).argmin()) if AL else 0; BL = BL[j0:] + BL[:j0]; i = j = 0; na, nb_ = len(AL), len(BL); vf1 = {}
for fi_, f in enumerate(MF.tolist()):
    for v in f: vf1.setdefault(v, []).append(fi_)
while i < na or j < nb_:
    da = ((V[AL[(i + 1) % na]] - V[BL[j % nb_]]) ** 2).sum() if i < na else 1e9; db = ((V[AL[i % na]] - V[BL[(j + 1) % nb_]]) ** 2).sum() if j < nb_ else 1e9
    if da <= db: tr = [AL[i % na], BL[j % nb_], AL[(i + 1) % na]]; mv = BL[j % nb_]; i += 1
    else: tr = [AL[i % na], BL[j % nb_], BL[(j + 1) % nb_]]; mv = BL[j % nb_]; j += 1
    p = V[tr]; nn = np.cross(p[1] - p[0], p[2] - p[0]); c0 = p.mean(0); axp = SP + SU * ((c0 - SP) @ SU); axp[2] = FLOOR_C + 1.1
    if nn @ (axp - c0) < 0: tr = [tr[0], tr[2], tr[1]]; nn = -nn
    c = max({CH[x] for x in vf1[mv]}, key=lambda c_: HEAD[CK[c_] % 10] @ nn); FL_.append(tuple(tr)); KEY.append((int(c),) * 3); MAT.append(2)
nS = len(FL_); KUV = {}; KN = RC['n'][..., :1] * SU + RC['n'][..., 1:2] * SL + RC['n'][..., 2:] * np.array([0, 0, 1.0]); GI = [k for k, n in enumerate(RC['names']) if 'Ground' in n]
KIT_F = RC['F'][:0] if H.get('closed') else RC['F']
for i, f in enumerate(KIT_F):
    ks = []
    for k in range(3):
        kk = (1000 + int(RC['mat'][i]), *np.round(RC['uv'][i, k], 5), *np.round(KN[i, k], 2)); KUV[kk] = (RC['uv'][i, k], KN[i, k]); ks.append(kk)
    FL_.append(tuple(int(x) + nM for x in f)); KEY.append(tuple(ks)); MAT.append(3 if RC['mat'][i] in GI else 2)
lock = np.zeros(len(V), bool); lock[nM:] = True; rim = np.zeros(len(V), bool)
kt = KL[:, 0]; cntk = {}
for f in KIT_F.tolist():
    for k in range(3): e = tuple(sorted((f[k], f[(k + 1) % 3]))); cntk[e] = cntk.get(e, 0) + 1
for e, n in cntk.items():
    if n == 1: rim[[nM + e[0], nM + e[1]]] = True
kr = rl[:, 1:3]
if len(KL): dk = np.array([np.hypot(*(kr - p[1:]).T).min() for p in KL]); rim[nM:] |= (np.abs(kt) < 0.02) & (dk < 0.12)
TR = int(E('CH_TRIS', '84000')); wt = np.ones(len(FL_)); wt[nS:] = 0.15
CI = np.array(MAT[:nS]); wt[:nS][CI == 0] = 0.8
hl = [(len(x), M[x].mean(0).round(2).tolist()) for x in loops if x is not cand[0] and M[x][:, 2].max() > -0.25]; REP['holes'] = hl
log('joined', len(FL_), 'loops', len(loops), 'open borders above the ground cut', hl[:12])
log('lowest borders', [(len(x), M[x].mean(0).round(1).tolist()) for x in sorted(loops, key=len)[-4:]])
m = rq_qem.Mesh(V, FL_, KEY, lock, wt); m.run(TR, log); ids, F0, K0 = m.out(); LODS = [(F0, K0, [MAT[i] for i in ids], [i >= nS for i in ids])]
for li, (fr, fl_, ql) in enumerate(((0.45, .25, .10), (0.18, .2, .08), (0.06, .1, .04)), 1):
    Fp, Kp, Mp, Jp = LODS[-1]; us = np.unique(np.array(Fp)); r = -np.ones(len(V), int); r[us] = np.arange(len(us))
    m = rq_qem.Mesh(V[us], r[np.array(Fp)], Kp, rim[us] & (li < 3), np.array([0.1 if x else 1.0 for x in Jp])); m.run(int(TR * fr), log, flip=fl_, qual=ql); ids, Fn, Kn = m.out()
    LODS.append(([tuple(int(us[v]) for v in f) for f in Fn], Kn, [Mp[i] for i in ids], [Jp[i] for i in ids]))
VN = np.zeros((len(V), 3)); us = np.unique(np.array(LODS[0][0]))
for v in us[us < nM]:
    loc, _, fi, _ = D_BVH.find_nearest(Vector(V[v])); a, b, c = F[fi]; v0, v1, v2 = P[b] - P[a], P[c] - P[a], np.array(loc) - P[a]
    d00, d01, d11, d20, d21 = v0 @ v0, v0 @ v1, v1 @ v1, v2 @ v0, v2 @ v1; dn = d00 * d11 - d01 * d01; wb, wc = ((d11 * d20 - d01 * d21) / dn, (d00 * d21 - d01 * d20) / dn) if dn > 1e-15 else (0, 0)
    VN[v] = D_N[a] * (1 - wb - wc) + D_N[b] * wb + D_N[c] * wc
for i in ring:
    ns = [KN[f, k] for f in np.flatnonzero((RC['F'] == i).any(1)) for k in range(3) if RC['F'][f, k] == i and abs(KN[f, k] @ SU) < 0.7]; VN[nM + i] = np.mean(ns, 0) if ns else (0, 0, 1)
VN /= np.maximum(np.linalg.norm(VN, axis=1), 1e-9)[:, None]
exec(compile(open(os.path.join(HERE, 'ch_parts.py'), encoding='utf-8').read(), 'ch_parts', 'exec'))

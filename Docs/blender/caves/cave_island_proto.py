"""Phase 0c, second prototype: ceiling ISLANDS. One welded surface = a shallow ceiling pad that carries several pendants (stalactites).
Pad and pendants are one smooth-union volume (a distance-field blend), so the roots, the webbing between neighbours and the pad rim are
geometry, not separate bosses. Geometry only (no UV, mask or material yet - texture comes after the geometry is accepted).

  blender --factory-startup -b --python-exit-code 1 --python cave_island_proto.py -- <out folder>

Pipeline: numpy distance field on a 3 cm grid -> naive surface nets (no scikit-image here) -> Taubin relax -> cut the buried part ->
Blender Decimate for LOD0/1/2 -> clay render against the bare test slab (same height function as cave_formation_proto.py).

How the island leaves the ceiling: the pad's underside is a dish (a few cm deep, tangent at its outline) and beyond the outline the surface
continues UPWARDS at a shallow angle (about 15 degrees and flatter), so it dives into the rock tangentially instead of ending in a lip.
Precondition for that to hold: the ceiling under the island is within a few cm of a plane. The shell generator has to flatten a ceiling slot.
"""
import json, math, os, sys, time
import numpy as np
import bpy
from mathutils import Vector, noise as mnoise

args = sys.argv[sys.argv.index('--') + 1:]
out = args[0]
os.makedirs(out, exist_ok=True)
H = float(os.environ.get('ISL_H', '0.03'))
CUT = -0.15                     # keep only the surface below plane + 0.15 m: the rest is buried
T0 = time.time()


def log(*a):
    print('[%5.1fs]' % (time.time() - T0), *a, flush=True)


# ------------------------------------------------------------------------------------------------ numpy helpers
class VN:
    """vectorised value noise on a wrapped lattice, range about -1..1"""

    def __init__(self, seed, n=64):
        self.n = n
        self.t = np.random.default_rng(seed).random((n, n, n)).astype(np.float32)

    def __call__(self, x, y, z):
        n = self.n
        x, y, z = np.broadcast_arrays(np.asarray(x, np.float32), np.asarray(y, np.float32), np.asarray(z, np.float32))
        xi, yi, zi = np.floor(x), np.floor(y), np.floor(z)
        fx, fy, fz = x - xi, y - yi, z - zi
        fx, fy, fz = fx * fx * (3 - 2 * fx), fy * fy * (3 - 2 * fy), fz * fz * (3 - 2 * fz)
        i0, j0, k0 = xi.astype(np.int32) % n, yi.astype(np.int32) % n, zi.astype(np.int32) % n
        i1, j1, k1 = (i0 + 1) % n, (j0 + 1) % n, (k0 + 1) % n
        t = self.t
        c00 = t[i0, j0, k0] * (1 - fx) + t[i1, j0, k0] * fx
        c10 = t[i0, j1, k0] * (1 - fx) + t[i1, j1, k0] * fx
        c01 = t[i0, j0, k1] * (1 - fx) + t[i1, j0, k1] * fx
        c11 = t[i0, j1, k1] * (1 - fx) + t[i1, j1, k1] * fx
        c0 = c00 * (1 - fy) + c10 * fy
        c1 = c01 * (1 - fy) + c11 * fy
        return (c0 * (1 - fz) + c1 * fz) * 2 - 1


def fbm(vn, x, y, z, octaves=3):
    s, a, f, tot = 0.0, 1.0, 1.0, 0.0
    for _ in range(octaves):
        s = s + a * vn(x * f, y * f, z * f)
        tot += a
        a *= 0.5
        f *= 2.0
    return s / tot


def sstep(a, b, x):
    t = np.clip((x - a) / (b - a), 0.0, 1.0)
    return t * t * (3 - 2 * t)


def smax(a, b, k):
    h = np.maximum(k - np.abs(a - b), 0.0) / k
    return np.maximum(a, b) + h * h * k * 0.25


def smin(a, b, k):
    return -smax(-a, -b, k)


# ------------------------------------------------------------------------------------------------ surface nets
CORNERS = np.array([(0, 0, 0), (1, 0, 0), (0, 1, 0), (1, 1, 0), (0, 0, 1), (1, 0, 1), (0, 1, 1), (1, 1, 1)])
EDGES = [(0, 1), (2, 3), (4, 5), (6, 7), (0, 2), (1, 3), (4, 6), (5, 7), (0, 4), (1, 5), (2, 6), (3, 7)]


def surface_nets(F, h, origin):
    """F > 0 inside. Returns vertices (m,3) and triangles (n,3), outward facing."""
    nx, ny, nz = F.shape
    inside = F > 0
    allin = np.ones((nx - 1, ny - 1, nz - 1), bool)
    anyin = np.zeros_like(allin)
    for a, b, c in CORNERS:
        sub = inside[a:nx - 1 + a, b:ny - 1 + b, c:nz - 1 + c]
        allin &= sub
        anyin |= sub
    mixed = anyin & ~allin
    idx = np.argwhere(mixed)
    vid = -np.ones(mixed.shape, np.int64)
    vid[mixed] = np.arange(len(idx))
    cv = np.stack([F[idx[:, 0] + a, idx[:, 1] + b, idx[:, 2] + c] for a, b, c in CORNERS], 1)
    cp = idx[:, None, :] + CORNERS[None]
    acc = np.zeros((len(idx), 3))
    cnt = np.zeros(len(idx))
    for p, q in EDGES:
        fp, fq = cv[:, p], cv[:, q]
        cross = (fp > 0) != (fq > 0)
        t = fp / np.where(cross, fp - fq, 1.0)
        pos = cp[:, p] + t[:, None] * (cp[:, q] - cp[:, p])
        acc += np.where(cross[:, None], pos, 0.0)
        cnt += cross
    verts = acc / np.maximum(cnt, 1)[:, None] * h + origin
    quads = []
    dirs = []
    for axis in range(3):
        lo = [slice(None)] * 3
        hi = [slice(None)] * 3
        lo[axis] = slice(0, -1)
        hi[axis] = slice(1, None)
        ch = inside[tuple(lo)] != inside[tuple(hi)]
        e = np.argwhere(ch)                     # edge starts (i,j,k) with the edge along `axis`
        o1, o2 = [a for a in range(3) if a != axis]
        keep = (e[:, o1] >= 1) & (e[:, o2] >= 1) & (e[:, o1] <= inside.shape[o1] - 2) & (e[:, o2] <= inside.shape[o2] - 2)
        e = e[keep]
        outward = np.where(inside[tuple(e.T)], 1.0, -1.0)     # inside at the low end: the surface normal points to +axis
        cells = []
        for d1, d2 in ((-1, -1), (0, -1), (0, 0), (-1, 0)):
            c = e.copy()
            c[:, o1] += d1
            c[:, o2] += d2
            cells.append(vid[tuple(c.T)])
        q = np.stack(cells, 1)
        ok = (q >= 0).all(1)
        q, outward = q[ok], outward[ok]
        n = np.cross(verts[q[:, 2]] - verts[q[:, 0]], verts[q[:, 3]] - verts[q[:, 1]])
        flip = n[:, axis] * outward < 0
        q[flip] = q[flip][:, ::-1]
        quads.append(q)
    q = np.concatenate(quads)
    # split along the shorter diagonal
    d02 = np.linalg.norm(verts[q[:, 0]] - verts[q[:, 2]], axis=1)
    d13 = np.linalg.norm(verts[q[:, 1]] - verts[q[:, 3]], axis=1)
    a = d02 <= d13
    t1 = np.where(a[:, None], q[:, [0, 1, 2]], q[:, [0, 1, 3]])
    t2 = np.where(a[:, None], q[:, [0, 2, 3]], q[:, [1, 2, 3]])
    return verts, np.concatenate([t1, t2])


def taubin(v, tris, iters=3, lam=0.5, mu=-0.53):
    e = np.concatenate([tris[:, [0, 1]], tris[:, [1, 2]], tris[:, [2, 0]]])
    e = np.concatenate([e, e[:, ::-1]])
    deg = np.bincount(e[:, 0], minlength=len(v)).astype(np.float64)
    for _ in range(iters):
        for f in (lam, mu):
            s = np.zeros_like(v)
            np.add.at(s, e[:, 0], v[e[:, 1]])
            avg = s / np.maximum(deg, 1)[:, None]
            v = v + f * (avg - v) * (deg > 0)[:, None]
    return v


# ------------------------------------------------------------------------------------------------ the island field
def island_field(spec, seed):
    gx, gy = spec['gx'], spec['gy']
    P = spec['pend']
    ax, ay = spec['at']
    vn = VN(seed)
    margin = max(p['Rp'] for p in P) + 0.95
    x0, x1 = min(p['x'] for p in P) - margin, max(p['x'] for p in P) + margin
    y0, y1 = min(p['y'] for p in P) - margin, max(p['y'] for p in P) + margin
    Lmax = max(p['L'] for p in P)
    zc = [float(slab_height(x + ax, y + ay)) for x in (x0, x1) for y in (y0, y1)]
    z0, z1 = min(zc) - Lmax - 0.3, max(zc) + 0.5
    nx, ny, nz = int((x1 - x0) / H) + 2, int((y1 - y0) / H) + 2, int((z1 - z0) / H) + 2
    X = (x0 + np.arange(nx) * H).astype(np.float32)[:, None, None]
    Y = (y0 + np.arange(ny) * H).astype(np.float32)[None, :, None]
    Z = (z0 + np.arange(nz) * H).astype(np.float32)[None, None, :]
    log('grid', nx, ny, nz, '=', nx * ny * nz, 'cells')
    d = slab_height(X + ax, Y + ay) - Z                                 # depth below the real ceiling (shape nx,ny,nz)
    # pad outline: smooth union of discs around the pendants, made irregular
    sd2 = None
    for p in P:
        s = np.hypot(X - p['x'], Y - p['y']) - p['Rp']
        sd2 = s if sd2 is None else smin(sd2, s, 0.5)
    sd2 = sd2 + 0.11 * fbm(vn, X * 1.5, Y * 1.5, 3.3 + 0 * X, 2) + 0.04 * vn(X * 4.0, Y * 4.0, 7.7 + 0 * X)
    q = -sd2
    W, H0 = float(os.environ.get('ISL_W', '0.5')), spec.get('dish', float(os.environ.get('ISL_DISH', '0.10')))      # outline width of the dish and its depth
    S, c = spec.get('skirt', 0.28), 0.2
    dish = H0 * sstep(0.0, W, q) * (1 + 0.25 * fbm(vn, X * 2.2, Y * 2.2, 9.1 + 0 * X, 2))
    skirt = -S * (np.sqrt(np.minimum(q, 0.0) ** 2 + c * c) - c)
    d_b = np.where(q > 0, dish, skirt)                          # depth of the pad underside below the plane (negative: above it)
    F = np.minimum(d_b - d, d + 0.6)
    K = spec.get('blend', 0.2)
    for i, p in enumerate(P):
        t = np.clip(d / p['L'], 0.0, 1.5)
        u = np.maximum(1.0 - t, 0.0)
        rho = p['r0'] * u ** p['taper'] + p['r_tip'] * u + p['flare'] * np.exp(-np.maximum(d, 0) / p['fh'])
        rho = rho * np.sqrt(np.clip((1.0 - t) / 0.04, 0.0, 1.0))      # rounded tip
        lx, ly = p.get('lean', (0.0, 0.0))
        tt = np.clip(t, 0.0, 1.0) ** 1.5
        cx, cy = p['x'] + lx * tt, p['y'] + ly * tt
        dx, dy = X - cx, Y - cy
        dxy = np.hypot(dx, dy) + 1e-6
        ca, sa = dx / dxy, dy / dxy
        ph = 3.1 * i
        m = 1.0 + 0.15 * fbm(vn, ca * 1.3 + ph, sa * 1.3, d * 1.6, 3)
        m = m + 0.07 * np.sin(6 * np.arctan2(dy, dx) + 3 * fbm(vn, ca + ph, sa, d * 0.7, 2) + ph) * (1 - 0.6 * t)
        m = m + 0.045 * fbm(vn, ca * 2 + ph, sa * 2, d * 7.0, 2)         # ridges, ~15 cm
        fi = np.minimum(rho * m - dxy, d + 0.6)
        if os.environ.get('ISL_TIPCUT', '1') == '1':
            fi = np.minimum(fi, (p['L'] - d) * 3.0)          # nothing below the tip: the noise term left a hair-thin positive column (r < 6 mm) from the tip down to the bottom of the grid
        F = smax(F, fi, K)
    F = F + 0.006 * vn(X * 5.0, Y * 5.0, Z * 5.0)
    return F.astype(np.float32), (x0, y0, z0), (gx, gy)


def island_mesh(spec, seed):
    F, org, (gx, gy) = island_field(spec, seed)
    v, t = surface_nets(F, H, np.array(org))
    log('surface nets', len(v), 'verts', len(t), 'tris')
    v = taubin(v, t)
    dd = slab_height(v[:, 0] + spec['at'][0], v[:, 1] + spec['at'][1]) - v[:, 2]
    keep = (dd[t] > CUT).all(1)
    t = t[keep]
    used = np.unique(t)
    remap = -np.ones(len(v), np.int64)
    remap[used] = np.arange(len(used))
    return v[used], remap[t]


# ------------------------------------------------------------------------------------------------ blender side
def to_object(name, v, t, mat=None):
    me = bpy.data.meshes.new(name)
    me.from_pydata([tuple(p) for p in v], [], [tuple(int(i) for i in tri) for tri in t])
    me.update()
    for p in me.polygons:
        p.use_smooth = True
    if mat:
        me.materials.append(mat)
    ob = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(ob)
    return ob


def decimated(ob, ratio, name):
    me = ob.data.copy()
    me.name = name
    o2 = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(o2)
    bpy.context.view_layer.objects.active = o2
    md = o2.modifiers.new('dec', 'DECIMATE')
    md.ratio = ratio
    bpy.ops.object.modifier_apply(modifier='dec')
    for p in o2.data.polygons:
        p.use_smooth = True
    return o2


def fbm_s(x, y, z, seed, octaves=3):
    s, a, f = 0.0, 1.0, 1.0
    for o in range(octaves):
        s += a * mnoise.noise(Vector((x * f + seed * 7.13 + o * 3.1, y * f + seed * 3.77, z * f + seed * 1.31)))
        a *= 0.5
        f *= 2.0
    return s / 1.75


def smooth_s(a, b, x):
    t = min(max((x - a) / (b - a), 0.0), 1.0)
    return t * t * (3 - 2 * t)


SLAB_VN = VN(9)


def slab_height(x, y):
    """ceiling height; vectorised, one function for the slab mesh, the island field and the cut"""
    x = np.asarray(x, np.float64)
    y = np.asarray(y, np.float64)
    z = 0.0 * (x + y)
    t = np.clip(x / 3.6, 0.0, 1.0)
    return 0.04 * fbm(SLAB_VN, x * 0.8, y * 0.8, z, 3) + 1.10 * t * t * (3 - 2 * t)


def fit_plane(x, y, R):
    ang = np.linspace(0, 2 * math.pi, 24, endpoint=False)
    P = np.array([(R * math.cos(t), R * math.sin(t), slab_height(x + R * math.cos(t), y + R * math.sin(t))) for t in ang])
    A_ = np.c_[P[:, 0], P[:, 1], np.ones(len(P))]
    gx, gy, z0 = np.linalg.lstsq(A_, P[:, 2], rcond=None)[0]
    return float(gx), float(gy), float(z0)


def slab_object(mat):
    NR, NS, R0 = 56, 140, 4.6
    pts, tris = [], []
    for i in range(NR + 1):
        for j in range(NS):
            t = 2 * math.pi * j / NS
            rr = R0 * (1.0 + 0.18 * fbm_s(math.cos(t) * 1.2, math.sin(t) * 1.2, 0.5, 3.3, 3)) * i / NR
            x, y = rr * math.cos(t), rr * math.sin(t)
            pts.append((x, y, float(slab_height(x, y))))
    nb = len(pts)
    pts += [(x, y, z + 0.7) for x, y, z in pts]
    for i in range(NR):
        for j in range(NS):
            a, b, c_, d = i * NS + j, i * NS + (j + 1) % NS, (i + 1) * NS + (j + 1) % NS, (i + 1) * NS + j
            tris += [(a, b, c_), (a, c_, d), (nb + a, nb + c_, nb + b), (nb + a, nb + d, nb + c_)]      # (a,b,c) winds clockwise seen from above: the underside must face down
    for j in range(NS):
        a, b = NR * NS + j, NR * NS + (j + 1) % NS
        tris += [(a, b, nb + b), (a, nb + b, nb + a)]
    return to_object('slab', np.array(pts), np.array(tris), mat)


# two islands: one on the flat part of the slab, one on the ~22 degree part
ISLANDS = {
    'I1': dict(at=(-1.9, 0.0), pend=[
        dict(x=-0.40, y=0.05, L=1.50, r0=0.11, Rp=0.50, flare=0.07, fh=0.18, taper=1.00, r_tip=0.020, lean=(0.03, 0.0)),
        dict(x=0.28, y=-0.30, L=2.10, r0=0.17, Rp=0.62, flare=0.09, fh=0.22, taper=0.95, r_tip=0.026, lean=(-0.02, 0.04)),
        dict(x=0.10, y=0.52, L=0.80, r0=0.085, Rp=0.42, flare=0.06, fh=0.14, taper=1.10, r_tip=0.016),
        dict(x=0.78, y=0.22, L=0.45, r0=0.06, Rp=0.34, flare=0.05, fh=0.12, taper=1.15, r_tip=0.014),
    ]),
    'I2': dict(at=(1.7, 0.2), pend=[
        dict(x=-0.30, y=0.00, L=1.70, r0=0.14, Rp=0.55, flare=0.08, fh=0.20, taper=1.00, r_tip=0.022),
        dict(x=0.38, y=-0.22, L=1.00, r0=0.10, Rp=0.45, flare=0.07, fh=0.16, taper=1.05, r_tip=0.018),
        dict(x=0.02, y=0.56, L=0.55, r0=0.07, Rp=0.36, flare=0.05, fh=0.12, taper=1.15, r_tip=0.014),
    ]),
    # I3: for the roof slots of the shell that tilt about 10 degrees (S1, S2, S7); the test ceiling slopes 10.5 degrees at x = 0.42
    'I3': dict(at=(0.42, 0.0), pend=[
        dict(x=-0.25, y=-0.05, L=1.35, r0=0.12, Rp=0.52, flare=0.075, fh=0.19, taper=1.00, r_tip=0.021, lean=(0.02, 0.03)),
        dict(x=0.35, y=0.25, L=0.95, r0=0.095, Rp=0.46, flare=0.07, fh=0.16, taper=1.05, r_tip=0.018),
        dict(x=0.02, y=-0.50, L=0.60, r0=0.07, Rp=0.37, flare=0.055, fh=0.12, taper=1.12, r_tip=0.015),
    ]),
}

if os.environ.get('ISL_MODE', 'render') == 'render':
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    clay_i = bpy.data.materials.new('clay_island')
    clay_i.use_nodes = True
    b = next(n for n in clay_i.node_tree.nodes if n.type == 'BSDF_PRINCIPLED')
    b.inputs['Base Color'].default_value = (0.80, 0.66, 0.46, 1)
    b.inputs['Roughness'].default_value = 0.75
    clay_s = bpy.data.materials.new('clay_slab')
    clay_s.use_nodes = True
    b = next(n for n in clay_s.node_tree.nodes if n.type == 'BSDF_PRINCIPLED')
    b.inputs['Base Color'].default_value = (0.48, 0.5, 0.53, 1)
    b.inputs['Roughness'].default_value = 0.85
    slab_object(clay_s)
    report = {}
    for si, (key, spec) in enumerate(ISLANDS.items()):
        x, y = spec['at']
        spec['gx'], spec['gy'], _ = fit_plane(x, y, 0.9)
        z0 = float(slab_height(x, y))
        spec['tilt'] = math.degrees(math.atan(math.hypot(spec['gx'], spec['gy'])))
        v, t = island_mesh(spec, 100 + si)
        ob = to_object(key + '_full', v, t, clay_i)
        lod0 = decimated(ob, 0.55, key + '_LOD0')
        lod1 = decimated(ob, 0.20, key + '_LOD1')
        lod2 = decimated(ob, 0.06, key + '_LOD2')
        bpy.data.objects.remove(ob, do_unlink=True)
        for o in (lod0, lod1, lod2):
            o.data.materials.clear()
            o.data.materials.append(clay_i)
        for o in (lod0, lod1, lod2):
            o.location = (x, y, 0.0)
        lod1.hide_render = lod2.hide_render = True
        bb = np.array([v.min(0), v.max(0)]).round(3).tolist()
        report[key] = dict(tris=[len(o.data.polygons) for o in (lod0, lod1, lod2)], tilt=round(spec['tilt'], 1), at=[x, y, round(z0, 3)], bbox=bb)
        spec['z0'] = z0
        log(key, report[key])
    json.dump(report, open(os.path.join(out, 'islands.json'), 'w'), indent=1)

    bpy.ops.object.light_add(type='POINT', location=(-0.2, -1.5, -1.2))
    bpy.context.object.data.energy = 1100
    bpy.context.object.data.shadow_soft_size = 0.1
    bpy.ops.object.light_add(type='POINT', location=(1.0, 2.2, -0.2))
    bpy.context.object.data.energy = 220
    scene.world = bpy.data.worlds.new('w')
    scene.world.use_nodes = True
    scene.world.node_tree.nodes['Background'].inputs[0].default_value = (0.02, 0.02, 0.025, 1)
    scene.render.engine = 'CYCLES'
    scene.cycles.samples = 40
    scene.cycles.device = 'CPU'
    scene.render.resolution_x, scene.render.resolution_y = 1100, 700

    def shot(name, loc, target, lens=28):
        cam = bpy.data.objects.new('cam', bpy.data.cameras.new('cam'))
        scene.collection.objects.link(cam)
        cam.data.lens = lens
        cam.data.clip_start = 0.05
        cam.location = loc
        cam.rotation_euler = (Vector(target) - Vector(loc)).to_track_quat('-Z', 'Y').to_euler()
        scene.camera = cam
        scene.render.filepath = os.path.join(out, name + '.png')
        bpy.ops.render.render(write_still=True)
        bpy.data.objects.remove(cam, do_unlink=True)
        log('shot', name)

    for key, spec in ISLANDS.items():
        x, y, z0 = spec['at'][0], spec['at'][1], spec['z0']
        c = Vector((x, y, z0))
        shot(key + '_overview', c + Vector((0.0, -3.3, -1.1)), c + Vector((0.0, 0.0, -0.75)), 26)
        shot(key + '_side', c + Vector((3.4, 0.0, -1.0)), c + Vector((0.0, 0.0, -0.7)), 26)
        p0 = spec['pend'][1] if key == 'I1' else spec['pend'][0]
        r = c + Vector((p0['x'], p0['y'], float(slab_height(x + p0['x'], y + p0['y'])) - z0))
        shot(key + '_root', r + Vector((0.0, -0.55, -0.45)), r + Vector((0.0, 0.0, -0.12)), 30)      # first-person close-up, ~45 cm from the root
        shot(key + '_rim', c + Vector((0.0, -1.55, -0.9)), c + Vector((0.0, -0.75, 0.0)), 30)           # the pad rim where it leaves the ceiling
    log('DONE')

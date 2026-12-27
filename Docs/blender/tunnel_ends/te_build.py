r"""Tunnel ends that show why the digging stopped (user 2026-12-22, all four chosen 2026-12-26). Replaces the flat wall of End / C_End / P_End, which stay.

  HardRock  the diggers hit a tilted band of hard dark rock: the earth walls run out into broken rock faces with a few useless chisel marks
  Collapse  the roof came down: a hollow above, a slope of fallen earth up to a dark gap
  Latrine   the last stretch widened into a small chamber with a pit (basin and plank cover are the separate prefabs Room_LatrinePit / Room_PitCover)
  DigFace   work left lying: a stepped face, the upper bench dug further than the lower, long pick marks, loose spoil at its foot

  blender --factory-startup -b --python-exit-code 1 -P te_build.py -- <out folder outside the addon> <kind> <S|C|P> [noprev]

Socket "1" at the origin, the end runs +y (Blender). The first 6 cm are exactly the kit's joint ring. The surface is one sheet: rings along the tunnel and a cap of shrinking
rings at the back, moved by pos(). Tiling earth / rock layers plus a baked 2K relief (NMO) and 1K mask on UV set 2. No loose stones or tools in the mesh: the places for them
go to the json, te_install.py puts prefabs there."""
import bpy, bmesh, json, math, os, random, sys, time
import numpy as np
from mathutils import Vector as V, noise as mn
from mathutils.bvhtree import BVHTree
T0 = time.time()
HERE = os.path.dirname(os.path.abspath(__file__))
ADDON = os.path.abspath(os.path.join(HERE, '..', '..', '..'))
OUT, KIND, CLS, *REST = sys.argv[sys.argv.index('--') + 1:]
assert not os.path.abspath(OUT).lower().startswith(ADDON.lower()), 'never stage inside the addon'
kit = {'__name__': 'cl', 'CL_NORUN': True}
exec(compile(open(os.path.join(HERE, '..', 'tunnelkit_build_clear.py'), encoding='utf-8').read(), 'cl', 'exec'), kit)
C = kit['CLASSES'][CLS]
HW, H, RAD = C['hw'], C['H'], C['r']
PRE = {'S': '', 'C': 'C_', 'P': 'P_'}[CLS]
NAME = 'TT_%sPlug_%s' % (PRE, KIND)          # Plug, not End: the generator takes a name with End as the plain cap of its size
OUT = os.path.join(OUT, NAME)
os.makedirs(OUT, exist_ok=True)
NMO_RES, MASK_RES, HP_EDGE, CAGE, RAY = 2048, 1024, 0.017, 0.07, 0.16
SEED = V((len(KIND) * 7.3 + ord(CLS) * 0.37, ord(KIND[0]) * 0.91, ord(KIND[1]) * 0.53 + ord(CLS)))
rng = random.Random(NAME)
K = H / 2.2                                   # size against the standing tunnel
LEFT = -1.0 if rng.random() < 0.5 else 1.0    # which side the shape leans to
DEPTH = {'HardRock': (2.3, 2.1, 1.9), 'Collapse': (2.9, 2.4, 1.9), 'Latrine': (2.9, 2.7, 0), 'DigFace': (1.8, 1.7, 1.6)}[KIND]['SCP'.index(CLS)]
assert DEPTH, 'no %s for this size' % KIND


def log(*a): print('[%s %5.1fs]' % (NAME, time.time() - T0), *a, flush=True)
def cl(t): return min(max(t, 0.0), 1.0)
def ss(a, b, x): t = cl((x - a) / (b - a)); return t * t * (3 - 2 * t)


def fbm(p, f, o=3):
    s, a, t = 0.0, 1.0, 0.0
    for i in range(o):
        s += a * mn.noise(p * (f * 2.03 ** i) + SEED + V((i * 3.1, i * 1.7, i * 5.3)))
        t += a
        a *= 0.5
    return s / t


def facets(p, f):
    """broken rock: flat tilted cells. Height -1..1 of the cell plane at p, and how near p is to a crack between two cells (0..1)"""
    b = p.z * 0.94 + p.x * 0.34 * LEFT                  # across the bedding
    q = V((p.x * 0.75, p.y * 0.9, b * 1.55)) * f + SEED
    d, c = mn.voronoi(q, distance_metric='DISTANCE', exponent=2.0)
    a = c[0]
    r = lambda k: (math.sin(a.x * 127.1 + a.y * 311.7 + a.z * 74.7 + k * 19.19) * 43758.5453) % 1.0
    tilt = V((r(1) - 0.5, r(2) - 0.5, r(3) - 0.5)) * 1.7
    return max(-1.0, min(1.0, (r(0) - 0.5) * 1.3 + (q - a).dot(tilt))), 1.0 - ss(0.0, 0.10, d[1] - d[0])


# ---------------------------------------------------------------------------------------------------------------- the shapes
def rockness(p):
    """HardRock: how much a point lies in the band; the band is a tilted layer that cuts across the tunnel"""
    if KIND != 'HardRock':
        return 0.0
    front = DEPTH - 0.85 * K ** 0.3 + LEFT * 0.34 * p.x / HW * 0.8 - 0.30 * (p.z / H - 0.5) + 0.10 * mn.noise(p * 1.7 + SEED) + 0.05 * mn.noise(p * 6 + SEED) + 0.06 * facets(p, 5.2)[0]
    return ss(-0.02, 0.03, p.y - front)


def heap(x, y):
    """Collapse: height of the fallen earth"""
    t = cl((y - 0.55 * K ** 0.5) / (DEPTH - 0.55 * K ** 0.5))
    side = 0.16 * LEFT * x / HW
    return max(0.0, (H * 1.13) * (0.72 * t + 0.28 * t * t) * (1 + side) + 0.10 * K * t * mn.noise(V((x * 1.6, y * 1.6, 0)) + SEED) * 2) * ss(0.0, 0.12, t)


def roof(x, y):
    """Collapse: extra height where the roof fell out"""
    t = ss(0.35, 0.95, y / DEPTH)
    return 0.42 * K ** 0.5 * t * (1 - 0.45 * (x / HW) ** 2) + 0.12 * t * mn.noise(V((x * 1.3, y * 1.3, 4)) + SEED)


def back(x, z):
    """how far the back wall lies behind DEPTH"""
    p = V((x, 0, z))
    if KIND == 'DigFace':
        edge = 0.50 * H + 0.26 * K * mn.noise(V((x * 1.5, 0, 3)) + SEED) + 0.17 * K * LEFT * x / HW
        up = ss(edge - 0.05, edge + 0.11, z)
        low = ss(0.20 * H, 0.27 * H, z + 0.10 * H * LEFT * x / HW + 0.2 * K * mn.noise(V((x * 1.9, 4, 1)) + SEED))      # a second, smaller step
        return K ** 0.5 * (0.50 * up * (1 - 0.45 * cl(LEFT * x / HW)) + 0.20 * low) + 0.16 * LEFT * x / HW + 0.14 * K * mn.noise(p * 1.6 + SEED)
    if KIND == 'HardRock':
        return 0.20 * facets(V((x, 2.0, z)), 1.7)[0] - 0.12 * LEFT * x / HW + 0.16 * mn.noise(p * 0.9 + SEED)
    if KIND == 'Latrine':
        return 0.10 * mn.noise(p * 1.1 + SEED) - 0.12 * (x / 1.1) ** 2
    return 0.10 * mn.noise(p * 1.5 + SEED)


DOME = {'HardRock': 0.10, 'Collapse': 0.10, 'Latrine': 0.30, 'DigFace': 0.10}[KIND] * K ** 0.5
TAPER = {'HardRock': 0.0, 'Collapse': 0.0, 'Latrine': 0.20, 'DigFace': 0.10}[KIND]
PIT = (0.0, DEPTH - 1.12, 0.0)          # centre of the latrine pit


def pos(x, y, z, cap=0.0):
    """a point of the kit's tunnel (x, y, z on the joint ring's outline) -> the end's surface; cap 0 = tunnel wall, 1 = centre of the back wall"""
    w = ss(0.06, 0.40, y)                   # nothing moves at the joint
    t = cl(y / DEPTH)
    nx, nz, ny = x, z, y
    flo = 1 - ss(0.02, 0.12, z)
    if KIND == 'Latrine':
        g = ss(0.35, 1.15, y) * (1 - 0.18 * ss(DEPTH - 0.5, DEPTH, y))
        nx = x * (1 + (1.22 / HW - 1) * g * (1 + 0.20 * LEFT * x / HW))
        nz = z * (1 + 0.10 * g * (1 - (x / HW) ** 2 * 0.4))
    elif KIND == 'HardRock':
        nx = x * (1 + 0.10 * math.sin(math.pi * min(t * 1.3, 1)))
        nz = z * (1 + 0.05 * math.sin(math.pi * min(t * 1.3, 1)))
    elif KIND == 'DigFace':
        nx = x * (1 + 0.12 * ss(0.3, 0.8, t))
        nz = z * (1 + 0.06 * ss(0.3, 0.8, t))
    elif KIND == 'Collapse':
        nx = x * (1 + 0.16 * ss(0.25, 0.8, t))
        h, top = heap(nx, y) * w, H + roof(nx, y) * w
        # the whole section is squeezed between the heap and the broken roof; a dark gap stays at the very back
        h = min(h, top - 0.16 * K ** 0.5)
        nz = h + z * (top - h) / H
    q = TAPER * ss(DEPTH - 0.55 * K ** 0.5, DEPTH, y) ** 2         # the corner to the back wall is worked round, not square
    nx, nz = nx * (1 - q), nz + (H * 0.45 - nz) * q * ss(0.25 * H, 0.8 * H, nz)
    k = ss(0.45, 1.0, t)
    ny = y + back(nx, nz) * k
    if KIND == 'DigFace':                      # loose earth at the foot of the face
        s = ss(DEPTH - 0.85 * K ** 0.4, DEPTH - 0.05, y) * (0.30 * K ** 0.7) * (0.75 + 0.6 * mn.noise(V((nx * 1.9, 1, 7)) + SEED) + 0.3 * LEFT * nx / HW)
        nz = max(nz, s * (1 - 0.5 * ss(0, 1, abs(nx) / HW)))
    p = V((nx, ny, nz))
    # hand-dug unevenness, less on the floor
    c = V((0, p.y, H * 0.5))
    out = p - c
    out = out.normalized() if cap == 0 else (out.normalized() * (1 - cap) + V((0, 1, 0)) * cap)
    amp = (0.11 * K ** 0.5) * (1 - 0.7 * flo)
    p += out * (amp * w * (fbm(p, 1.1) + 0.4 * fbm(p, 2.6, 2) + 0.35))         # mostly outwards: the clear size stays
    r = rockness(p) * w
    if r > 0:
        f = facets(p, 2.1)[0]
        p += out * r * (0.17 * K ** 0.4 * f - 0.09)
    if KIND == 'Latrine' and p.z < 0.25 and cap == 0:
        dx, dy = (p.x - PIT[0]) / 0.66, (p.y - PIT[1]) / 0.58
        d = max(abs(dx), abs(dy))
        p.z -= 0.62 * (1 - ss(0.86, 1.04, d))
    if z < 0.02 and KIND != 'Latrine' and y < 0.5:
        p.z = max(-0.012, p.z)
    return p


# ---------------------------------------------------------------------------------------------------------------- mesh
def resample(prof, seg):
    out = []
    for i in range(len(prof)):
        a, b = V((*prof[i], 0)), V((*prof[(i + 1) % len(prof)], 0))
        n = max(1, math.ceil((b - a).length / seg))
        out += [a.lerp(b, k / n) for k in range(n)]
    return [(p.x, p.y) for p in out]


# the socket exactly as in the kit's own end piece
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.fbx(filepath=os.path.join(ADDON, 'Assets', 'Tunnels', 'TT', 'TT_%sEnd.fbx' % PRE))
SOCK = next(o for o in bpy.data.objects if o.type == 'EMPTY' and o.name.split('.')[0] == '1').matrix_world.copy()
bpy.ops.wm.read_factory_settings(use_empty=True)
SEG = 0.095 if CLS == 'S' else 0.075
RING = resample(kit['ring_profile'](CLS), SEG)
M = len(RING)
ring_s = [0.0]
for i in range(M):
    a, b = RING[i], RING[(i + 1) % M]
    ring_s.append(ring_s[-1] + math.hypot(b[0] - a[0], b[1] - a[1]))
n = math.ceil((DEPTH - 0.13) / SEG)
YS = [0.0, 0.055, 0.13] + [0.13 + (DEPTH - 0.13) * i / n for i in range(1, n + 1)]
CAPN = max(5, math.ceil(H / 2 / SEG * 0.8))
def sheet(bm, ring, ys, capn):
    """rings along the tunnel, then shrinking rings on the back wall"""
    rows = [[bm.verts.new(V((x, 0, z)) if y == 0 else pos(x, y, z)) for x, z in ring] for y in ys]
    for k in range(1, capn):
        f = 1 - k / capn
        rows.append([bm.verts.new(pos(x * f, DEPTH + DOME * (1 - f ** 3), cz + (z - cz) * f, cap=ss(0, 1, k / capn * 1.5))) for x, z in ring])
    return rows, bm.verts.new(pos(0, DEPTH + DOME, cz, cap=1.0))


cz = H * 0.5
bm = bmesh.new()
uv1, uv2 = bm.loops.layers.uv.new('UVMap'), bm.loops.layers.uv.new('Atlas')
rows, centre = sheet(bm, RING, YS, CAPN)
# arc length along the tunnel, mean over the ring, for UVs without stretch
arc = [0.0]
for a, b in zip(rows, rows[1:]):
    arc.append(arc[-1] + sum((p.co - q.co).length for p, q in zip(a, b)) / M)
nt = len(YS) - 1
per = ring_s[-1]
S_AT = 0.97 / max(per, arc[nt] + H * 1.25 + (0.8 if KIND == 'DigFace' else 0.1), 2 * HW * 1.3)          # atlas: one scale for tube and cap


def uv_tube(i, r): return ring_s[i], arc[r]


def uv_cap(v): return v.co.x, v.co.z + (v.co.y - DEPTH if KIND == 'DigFace' else 0)          # steps: along the face and along the ledge


def face(vs, uvs1, uvs2):
    f = bm.faces.new(vs)
    f.smooth = True
    for lo, a, b in zip(f.loops, uvs1, uvs2):
        lo[uv1].uv, lo[uv2].uv = a, b


cap_x0, cap_y0 = 0.012 + S_AT * HW * 1.6, 0.012 + S_AT * (arc[nt] + 0.08)
zlo = min(uv_cap(v)[1] for r_ in rows[nt:] for v in r_)
for r in range(len(rows) - 1):
    for i in range(M):
        j = (i + 1) % M
        vs = (rows[r][i], rows[r][j], rows[r + 1][j], rows[r + 1][i])
        if r < nt:
            q = [uv_tube(i, r), uv_tube(i + 1, r), uv_tube(i + 1, r + 1), uv_tube(i, r + 1)]
            face(vs, [(a / 32, b / 32) for a, b in q], [(0.012 + a * S_AT, 0.012 + b * S_AT) for a, b in q])
        else:
            q = [uv_cap(v) for v in vs]
            face(vs, [(a / 32 + 0.37, b / 32 + 0.11) for a, b in q], [(cap_x0 + a * S_AT, cap_y0 + (b - zlo) * S_AT) for a, b in q])
for i in range(M):
    vs = (rows[-1][i], rows[-1][(i + 1) % M], centre)
    q = [uv_cap(v) for v in vs]
    face(vs, [(a / 32 + 0.37, b / 32 + 0.11) for a, b in q], [(cap_x0 + a * S_AT, cap_y0 + (b - zlo) * S_AT) for a, b in q])
atlas_max = max(max(l[uv2].uv) for f in bm.faces for l in f.loops)
assert atlas_max < 1.0, 'atlas runs out of the sheet: %.3f' % atlas_max
inner_n = len(bm.faces)
bm.normal_update()
mid = V((0, 0.4, H * 0.5))
if sum(f.normal.dot(mid - f.calc_center_median()) > 0 for f in list(bm.faces)[:M * 3]) < M * 1.5:
    bmesh.ops.reverse_faces(bm, faces=bm.faces[:])
# the light-tight outer body: at the joint the kit's box, then wide enough for the shape
co = [v.co for v in bm.verts]
bx = [min(p.x for p in co) - 0.4, max(p.x for p in co) + 0.4, min(p.z for p in co) - 0.4, max(p.z for p in co) + 0.4, max(p.y for p in co) + 0.4]
fx = [-HW - 0.6, HW + 0.6, -0.6, H + 0.5]


def to_box(q, b):
    dx, dz = q[0], q[1] - H * 0.48
    ts = [(b[1] if dx > 0 else b[0]) / dx if abs(dx) > 1e-6 else 9e9, ((b[3] if dz > 0 else b[2]) - H * 0.48) / dz if abs(dz) > 1e-6 else 9e9]
    return dx * min(ts), H * 0.48 + dz * min(ts)


def ground(vs):
    f = bm.faces.new(vs)
    f.material_index, f.smooth = 1, False
    a = max(range(3), key=lambda k: abs(f.normal[k])) if f.normal.length else 0
    f.normal_update()
    a = max(range(3), key=lambda k: abs(f.normal[k]))
    for lo in f.loops:
        c = lo.vert.co
        lo[uv1].uv = ((c.y, c.z), (c.x, c.z), (c.x, c.y))[a][0] / 4, ((c.y, c.z), (c.x, c.z), (c.x, c.y))[a][1] / 4
        lo[uv2].uv = (0.997, 0.997)


o0 = [bm.verts.new(V((to_box(q, fx)[0], 0, to_box(q, fx)[1]))) for q in RING]
wide = [min(bx[0], fx[0]), max(bx[1], fx[1]), min(bx[2], fx[2]), max(bx[3], fx[3])]
o1 = [bm.verts.new(V((to_box(q, wide)[0], 0.25, to_box(q, wide)[1]))) for q in RING]
o2 = [bm.verts.new(V((to_box(q, wide)[0], bx[4], to_box(q, wide)[1]))) for q in RING]
oc = bm.verts.new(V((0, bx[4], H * 0.48)))
for i in range(M):
    j = (i + 1) % M
    ground((rows[0][i], o0[i], o0[j], rows[0][j]))
    ground((o0[i], o1[i], o1[j], o0[j]))
    ground((o1[i], o2[i], o2[j], o1[j]))
    ground((o2[i], oc, o2[j]))
bmesh.ops.triangulate(bm, faces=bm.faces[:], quad_method='SHORT_EDGE')
bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])          # one closed body: outside out, inside towards the air
open_edges = sum(len(e.link_faces) != 2 for e in bm.edges)
if KIND == 'HardRock':          # the broken faces look every way: each takes the tiling texture from its own side, else it smears
    for f in bm.faces:
        if f.material_index == 0 and rockness(f.calc_center_median()) > 0.5:
            n_ = f.normal
            k = max(range(3), key=lambda q: abs(n_[q]) * (1.25 if q == 1 else 1))
            for lo in f.loops:
                c = lo.vert.co
                u = ((c.y, c.z), (c.x, c.z), (c.x, c.y))[k]
                lo[uv1].uv = (u[0] / 32 + 0.13 * k, u[1] / 32 + 0.29 * k)
me = bpy.data.meshes.new(NAME + '_LOD0')
bm.to_mesh(me)
bm.free()
for m in ('TT_Earth', 'TT_Ground'):
    me.materials.append(bpy.data.materials.new(m))
lod0 = bpy.data.objects.new(NAME + '_LOD0', me)
bpy.context.scene.collection.objects.link(lod0)
log('LOD0 %d tris, open edges %d, atlas %.0f px/m' % (len(me.polygons), open_edges, S_AT * NMO_RES))


# ---------------------------------------------------------------------------------------------------------------- high poly
def fine(p, nn):
    """height of the fine relief along the normal, and the mask (R fresh earth or rock, G grit, B soot / damp)"""
    w = ss(0.03, 0.22, p.y)
    fl, ce = ss(0.55, 0.85, nn.z), ss(0.55, 0.85, -nn.z)
    wa = cl(1 - fl - ce)
    r = rockness(p)
    h = 0.003 * mn.noise(p * 32 + SEED) + 0.0015 * mn.noise(p * 78 + SEED)
    d, pts = mn.voronoi(p * 8.0 + SEED, distance_metric='DISTANCE', exponent=2.0)
    a = pts[0]
    r0 = (math.sin(a.x * 127.1 + a.y * 311.7 + a.z * 74.7) * 43758.5453) % 1.0
    k = max(0.0, 1 - (d[0] / 0.42) ** 2) if r0 < 0.5 else 0.0
    h -= (wa + 0.7 * ce) * 0.007 * k * (0.5 + 0.8 * r0)
    blob = mn.noise(p * 2.0 + SEED * 1.9) + 0.35 * mn.noise(p * 5 + SEED * 0.3)
    spall = ss(0.34, 0.56, blob) * (wa + 0.6 * ce)
    h -= spall * 0.013
    q = p + V((0.25, 0.25, 0.25)) * mn.noise(p * 1.3 + SEED * 4)
    crack = ss(0.970, 0.993, 1 - abs(mn.noise(V((q.x * 1.5, q.y * 1.5, q.z * 0.55)) + SEED * 0.9)))
    h -= 0.010 * crack * (1 - fl)
    fresh = cl(0.8 * spall + 0.4 * crack + 0.25 * ss(0.3, 0.7, mn.noise(p * 1.2 + SEED * 3)) * wa)
    grit = cl(fl * 0.75 + 0.3 * (1 - ss(0.0, 0.4 * K, p.z)) * wa)
    dark = 0.0
    if KIND == 'HardRock':
        f1, c1 = facets(p, 5.2)
        f2, c2 = facets(p, 13.0)
        hr = 0.030 * f1 + 0.009 * f2 - 0.008 * c1 - 0.003 * c2 + 0.002 * mn.noise(p * 60 + SEED)
        # short useless chisel marks in the reach of a man
        u = V((p.x * 0.9 + p.z * 0.45, 0, p.z * 0.9 - p.x * 0.45))
        g = mn.noise(V((u.x * 3, 5, u.z * 3)) + SEED)
        cut = max(0.0, 1 - abs(((u.x * 9.0 + 0.5 * mn.noise(u * 2)) % 1.0) - 0.5) / 0.09) * ss(0.12, 0.3, g) * ss(DEPTH - 0.5, DEPTH - 0.1, p.y)
        hr -= 0.008 * cut
        h = h * (1 - r) + hr * r
        fresh, grit = r * (1 - 0.0 * c1), grit * (1 - 0.6 * r)
        dark = cl(0.35 * c1 * r + 0.25 * ss(0.2, 0.6, mn.noise(p * 1.4 + SEED * 2)) * r)
    elif KIND == 'Collapse':
        hp = heap(p.x, p.y)
        on = ss(0.10, 0.30, nn.z) * ss(0.45 * K ** 0.5, 0.8 * K ** 0.5, p.y)
        d2, pt2 = mn.voronoi(p * 11 + SEED, distance_metric='DISTANCE', exponent=2.0)
        d3, pt3 = mn.voronoi(p * 27 + SEED, distance_metric='DISTANCE', exponent=2.0)
        clod = 0.016 * max(0.0, 1 - (d2[0] / 0.55) ** 2) + 0.007 * max(0.0, 1 - (d3[0] / 0.55) ** 2)      # crumbs of earth, not stones
        h = h * (1 - 0.6 * on) + clod * on
        torn = ce * ss(0.35 * DEPTH, 0.6 * DEPTH, p.y)
        f1, c1 = facets(p, 4.0)
        h += torn * (0.026 * f1 - 0.010 * c1)
        fresh = cl(max(fresh, 0.75 * torn, 0.55 * on * ss(-0.2, 0.4, mn.noise(p * 2.2 + SEED))))
        grit = cl(max(grit * (1 - on), 0.65 * on * ss(-0.1, 0.5, mn.noise(p * 3.1 + SEED * 2))))
    elif KIND == 'DigFace':
        face_ = ss(DEPTH - 0.55, DEPTH - 0.1, p.y) * wa
        # long slanted pick strokes, each row a little different
        row = math.floor(p.z / (0.17 * K ** 0.4) + 0.4 * mn.noise(V((p.x * 1.2, 0, p.z * 0.6)) + SEED))
        s = 0.55 + 0.3 * math.sin(row * 2.7)
        u = p.x * 1.0 + p.z * s
        g = (u * (7.5 + 1.5 * math.sin(row * 1.3)) + row * 0.37 + 0.35 * mn.noise(p * 3 + SEED)) % 1.0
        h -= face_ * 0.018 * max(0.0, 1 - abs(g - 0.5) / 0.33) ** 1.4 * (0.6 + 0.6 * mn.noise(p * 2.4 + SEED))
        loose = fl * ss(DEPTH - 1.0 * K ** 0.4, DEPTH - 0.3, p.y)
        d2, pt2 = mn.voronoi(p * 13 + SEED, distance_metric='DISTANCE', exponent=2.0)
        h += loose * 0.013 * max(0.0, 1 - (d2[0] / 0.55) ** 2)
        fresh = cl(max(fresh, 0.55 * face_, 0.6 * loose))
        grit = cl(grit * (1 - 0.6 * loose))
    elif KIND == 'Latrine':
        dp = math.hypot(p.x - PIT[0], p.y - PIT[1])
        dark = cl(0.45 * (1 - ss(0.55, 1.25, dp)) * fl + 0.30 * wa * (1 - ss(0.0, 0.7, p.z)) * ss(0.9, 1.6, p.y))
        lime = ss(0.25, 0.5, mn.noise(p * 2.4 + SEED * 5)) * (1 - ss(0.7, 1.4, dp)) * fl
        fresh = cl(max(fresh, 0.5 * lime))
    return h * 1.15 * w, (fresh, grit, dark)


hb = bmesh.new()
fr = resample([RING[i] for i in range(M)], SEG / 3.6)
fy = [0.0]
for a, b in zip(YS, YS[1:]):
    m = 1 if b < 0.06 else max(1, math.ceil((b - a) / (SEG / 3.6)))
    fy += [a + (b - a) * (k + 1) / m for k in range(m)]
hr_, hc = sheet(hb, fr, fy, CAPN * 4)
for a, b in zip(hr_, hr_[1:]):
    for i in range(len(fr)):
        hb.faces.new((a[i], a[(i + 1) % len(fr)], b[(i + 1) % len(fr)], b[i]))
for i in range(len(fr)):
    hb.faces.new((hr_[-1][i], hr_[-1][(i + 1) % len(fr)], hc))
bmesh.ops.triangulate(hb, faces=hb.faces[:], quad_method='SHORT_EDGE')
hb.normal_update()
if sum(f.normal.dot(mid - f.calc_center_median()) > 0 for f in list(hb.faces)[:3000]) < 1500:
    bmesh.ops.reverse_faces(hb, faces=hb.faces[:])
for rnd in range(12):
    long = [e for e in hb.edges if e.calc_length() > HP_EDGE]
    if not long:
        break
    bmesh.ops.subdivide_edges(hb, edges=long, cuts=1, use_grid_fill=False, smooth=0.0)
    bmesh.ops.triangulate(hb, faces=[f for f in hb.faces if len(f.verts) > 3])
hb.normal_update()
col = hb.verts.layers.float_color.new('RWMask')
mv = []
for v in hb.verts:
    h, m = fine(v.co, v.normal)
    mv.append((v, v.normal * h))
    v[col] = (*m, 1.0)
for v, d in mv:
    v.co += d
for f in hb.faces:
    f.smooth = True
hm = bpy.data.meshes.new('HP')
hb.to_mesh(hm)
hb.free()
hp = bpy.data.objects.new('HP', hm)
bpy.context.scene.collection.objects.link(hp)
log('high poly %d tris' % len(hm.polygons))

# ---------------------------------------------------------------------------------------------------------------- bake
sc = bpy.context.scene
sc.render.engine, sc.cycles.device = 'CYCLES', 'CPU'
sc.render.threads_mode, sc.render.threads = 'FIXED', 4


def emit(attr=None):
    m = bpy.data.materials.new('_e')
    m.use_nodes = True
    nt_ = m.node_tree
    out = next(x for x in nt_.nodes if x.type == 'OUTPUT_MATERIAL')
    em = nt_.nodes.new('ShaderNodeEmission')
    if attr:
        a = nt_.nodes.new('ShaderNodeAttribute')
        a.attribute_name = attr
        nt_.links.new(a.outputs['Color'], em.inputs['Color'])
    else:
        a = nt_.nodes.new('ShaderNodeAmbientOcclusion')
        a.samples, a.only_local = 16, True
        a.inputs['Distance'].default_value = 0.25
        nt_.links.new(a.outputs['AO'], em.inputs['Color'])
    nt_.links.new(em.outputs[0], out.inputs['Surface'])
    return m


def bake(kind, res, fill, mat=None, **kw):
    bk = lod0.copy()
    bk.data = me.copy()
    sc.collection.objects.link(bk)
    b = bmesh.new()
    b.from_mesh(bk.data)
    bmesh.ops.delete(b, geom=[f for f in b.faces if f.material_index], context='FACES')
    b.to_mesh(bk.data)
    b.free()
    m = bpy.data.materials.new('_b')
    m.use_nodes = True
    tx = m.node_tree.nodes.new('ShaderNodeTexImage')
    im = bpy.data.images.new('_i', res, res, alpha=True, float_buffer=True)
    im.colorspace_settings.name = 'Non-Color'
    im.pixels.foreach_set(np.tile(np.array(fill, np.float32), res * res))
    tx.image = im
    m.node_tree.nodes.active = tx
    for i in range(len(bk.data.materials)):
        bk.data.materials[i] = m
    bk.data.uv_layers.active = bk.data.uv_layers['Atlas']
    bk.data.uv_layers['Atlas'].active_render = True
    if mat:
        hm.materials.clear()
        hm.materials.append(mat)
    for o in bpy.context.view_layer.objects:
        o.select_set(o in (hp, bk))
    bpy.context.view_layer.objects.active = bk
    bpy.ops.object.bake(type=kind, use_selected_to_active=True, use_clear=False, margin=12, margin_type='EXTEND', cage_extrusion=CAGE, max_ray_distance=RAY, **kw)
    a = np.empty(res * res * 4, np.float32)
    im.pixels.foreach_get(a)
    bpy.data.images.remove(im)
    bpy.data.objects.remove(bk)
    return a.reshape(res, res, 4)


def tif(a, path, alpha):
    h, w = a.shape[:2]
    x = np.ones((h, w, 4), np.float32)
    x[..., :a.shape[2]] = np.round(np.clip(a, 0, 1) * 255) / 255
    im = bpy.data.images.new('_s', w, h, alpha=alpha, float_buffer=False)
    im.colorspace_settings.name = 'Non-Color'
    if alpha:
        im.alpha_mode = 'CHANNEL_PACKED'
    im.pixels.foreach_set(x.ravel())
    s = sc.render.image_settings
    sc.view_settings.view_transform = 'Standard'
    s.file_format, s.color_mode, s.color_depth, s.tiff_codec = 'TIFF', 'RGBA' if alpha else 'RGB', '8', 'LZW'
    im.save_render(path, scene=sc)
    bpy.data.images.remove(im)


sc.cycles.samples = 2
nr = bake('NORMAL', NMO_RES, (0.5, 0.5, 1, 1), normal_space='TANGENT', normal_r='POS_X', normal_g='NEG_Y', normal_b='POS_Z')
nx, ny = nr[..., 0] * 2 - 1, nr[..., 1] * 2 - 1
k = np.minimum(1, 0.85 / np.maximum(np.hypot(nx, ny), 1e-6))
nmo = np.zeros((NMO_RES, NMO_RES, 4), np.float32)
nmo[..., 0], nmo[..., 1] = 0.5 + 0.5 * nx * k, 0.5 + 0.5 * ny * k
sc.cycles.samples = 12
ao = bake('EMIT', NMO_RES // 2, (1, 1, 1, 1), emit()).repeat(2, 0).repeat(2, 1)          # soft anyway: half size
ao = (ao + np.roll(ao, 1, 0) + np.roll(ao, 1, 1) + np.roll(ao, (1, 1), (0, 1))) / 4
nmo[..., 3] = 0.3 + 0.7 * np.clip(ao[..., 0], 0, 1) ** 1.8
sc.cycles.samples = 1
ms = bake('EMIT', MASK_RES, (0, 0, 0, 1), emit('RWMask'))
P_NMO, P_MASK = os.path.join(OUT, NAME + '_NMO.tif'), os.path.join(OUT, NAME + '_MASK.tif')
tif(nmo, P_NMO, True)
tif(ms[..., :3] * np.array([0.95 if KIND == 'HardRock' else 0.65, 0.6, 1.0], np.float32), P_MASK, False)
bpy.data.objects.remove(hp)
steep = float((np.hypot(nx, ny) > 0.8).mean())
log('baked, steep normals %.2f %%, mean AO %.2f' % (100 * steep, float(ao[..., 0].mean())))


# ---------------------------------------------------------------------------------------------------------------- LODs, collider, checks
def lod(name, ratio):
    ob = lod0.copy()
    ob.data = me.copy()
    ob.name = ob.data.name = name
    sc.collection.objects.link(ob)
    b = bmesh.new()
    b.from_mesh(ob.data)
    prot = {v.index for v in b.verts if v.co.y < 0.06}
    for e in b.edges:
        if len(e.link_faces) != 2 or e.link_faces[0].material_index != e.link_faces[1].material_index:
            prot |= {v.index for v in e.verts}
    b.free()
    g = ob.vertex_groups.new(name='prot')
    g.add(list(range(len(ob.data.vertices))), 1.0, 'REPLACE')
    g.add(sorted(prot), 0.0, 'REPLACE')
    d = ob.modifiers.new('d', 'DECIMATE')
    d.ratio, d.use_collapse_triangulate, d.vertex_group, d.vertex_group_factor = ratio, True, 'prot', 1.0
    x = bpy.data.meshes.new_from_object(ob.evaluated_get(bpy.context.evaluated_depsgraph_get()))
    ob.modifiers.clear()
    ob.vertex_groups.clear()
    ob.data = x
    x.name = name
    return ob


lod1, lod2, utm = lod(NAME + '_LOD1', 0.45), lod(NAME + '_LOD2', 0.18), lod('UTM_' + NAME, 0.45)
sock = bpy.data.objects.new('1', None)
sock.matrix_world = SOCK
sc.collection.objects.link(sock)


def tree(ob): return BVHTree.FromPolygons([v.co for v in ob.data.vertices], [tuple(p.vertices) for p in ob.data.polygons])


TR = tree(lod0)
R = random.Random(9)
chk = {}
for ob in (lod0, lod1, lod2, utm):
    t = tree(ob)
    holes = bad = tot = 0
    free = min(t.ray_cast(V((x * HW, 0.15, zz * H)), V((0, 1, 0)), 20)[3] or 0 for x in (-0.4, 0, 0.4) for zz in (0.2, 0.5, 0.8)) if KIND != 'Collapse' else 0.62 * DEPTH
    for y in (0.15, 0.4 * DEPTH, min(0.62 * DEPTH, 0.15 + 0.85 * free)):          # eyes in the open, never inside the rock face
        f = t.ray_cast(V((0, y, H * (0.95 if KIND == 'Collapse' else 0.5))), V((0, 0, -1)))[0].z
        u = t.ray_cast(V((0, y, max(f, 0) + 0.05)), V((0, 0, 1)))[0].z
        for x in (-0.4 * HW, 0, 0.4 * HW):
            for zz in (0.2, 0.5, 0.8):
                e = V((x, y, f + (u - f) * zz))
                for _ in range(70):
                    d = V((R.gauss(0, 1), R.gauss(0, 1), R.gauss(0, 1))).normalized()
                    tot += 1
                    h = t.ray_cast(e, d, 20)
                    if h[0] is None:
                        q = e + d * (-e.y / d.y) if d.y < -1e-4 else None
                        if q is None or abs(q.x) > HW + 0.01 or not -0.02 < q.z < H + 0.01:
                            holes += 1
                    elif h[1].dot(d) > 0:
                        bad += 1
    chk[ob.name] = dict(tris=len(ob.data.polygons), rays=tot, holes=holes, backfaces=bad)
log('CHECK', json.dumps(chk))
# clear size over the first stretch
low = min(TR.ray_cast(V((x, y, 0.3 * H)), V((0, 0, 1)))[3] + TR.ray_cast(V((x, y, 0.3 * H)), V((0, 0, -1)))[3] for y in np.arange(0.1, 0.5, 0.1) for x in (-0.3, 0, 0.3))
log('clear height at the start %.2f (kit %.2f)' % (low, H))


# ---------------------------------------------------------------------------------------------------------------- places for prefabs (never in the mesh)
def drop(x, y, z0=None):
    h = TR.ray_cast(V((x, y, z0 if z0 is not None else H * 0.9)), V((0, 0, -1)))
    return (h[0], h[1]) if h[0] is not None and h[1].z > 0.35 else (None, None)


props = []
DEB = [('Rock_Debris_DesertStone_Sandstone', 0.08), ('Rock_Debris_WeatheredStoneChunk_Sandstone', 0.08), ('Rock_Debris_DesertSlab_Sandstone', 0.07), ('Rock_Debris_WeatheredSandstoneBoulder_Sandstone', 0.07)]


def stone(x, y, r_, z0=None):
    p, nn = drop(x, y, z0)
    if p is None or any((V(q['pos']) - p).length < 0.75 * (r_ + q.get('r', 0)) for q in props):
        return False
    nme, base = rng.choice(DEB)
    s = r_ / base
    props.append(dict(prefab='Prefabs/Rocks/Debris/%s.et' % nme, pos=[round(c, 3) for c in p - nn * 0.25 * r_], yaw=round(rng.uniform(0, 360), 1), pitch=round(rng.uniform(-14, 14), 1),
                      roll=round(rng.uniform(-14, 14), 1), scale=round(s, 2), r=r_))
    return True


def scatter(num, box, rr, top=None):
    c = 0
    for _ in range(num * 12):
        if c >= num:
            break
        x, y = rng.uniform(*box[0]), rng.uniform(*box[1])
        z0 = None
        if top:
            u = TR.ray_cast(V((x, y, H * 0.62)), V((0, 0, 1)))
            z0 = u[0].z - 0.03 if u[0] else None
        c += stone(x, y, rr[0] + (rr[1] - rr[0]) * rng.random() ** 2.2, z0)
    return c


W = HW * 0.8
if KIND == 'HardRock':
    scatter(9 if CLS != 'P' else 5, ((-W, W), (DEPTH - 0.9, DEPTH - 0.15)), (0.04, 0.15 * K ** 0.5))
elif KIND == 'Collapse':
    scatter(26 if CLS != 'P' else 12, ((-W, W), (0.45 * K ** 0.5, DEPTH * 0.85)), (0.035, 0.24 * K ** 0.6), True)
elif KIND == 'DigFace':
    if CLS != 'P':
        p, _ = drop(-LEFT * HW * 0.5, DEPTH * 0.42)
        props.append(dict(prefab='Prefabs/Props/Bamiyan/Fields/Bamiyan_Field_WovenBaskets.et', pos=[round(c, 3) for c in p], yaw=round(rng.uniform(0, 360), 1), pitch=0, roll=0, scale=0.62, r=0.36))
    scatter(10 if CLS != 'P' else 6, ((-W, W), (DEPTH - 0.95, DEPTH - 0.1)), (0.035, 0.12 * K ** 0.5))
elif KIND == 'Latrine':
    for m in ('Room_LatrinePit', 'Room_PitCover'):
        props.append(dict(prefab='Prefabs/Tunnels/Rooms/Props/%s.et' % m, pos=[PIT[0], round(PIT[1], 3), 0.0], yaw=0.0 if m == 'Room_LatrinePit' else 6.0, pitch=0, roll=0, scale=1.0, r=0.9))
log('places for %d prefabs' % len(props))

for o in bpy.context.view_layer.objects:
    o.select_set(o in (lod0, lod1, lod2, utm, sock))
bpy.context.view_layer.objects.active = lod0
bpy.ops.export_scene.fbx(filepath=os.path.join(OUT, NAME + '.fbx'), use_selection=True, object_types={'MESH', 'EMPTY'}, use_mesh_modifiers=True, mesh_smooth_type='EDGE', add_leaf_bones=False,
                         bake_anim=False, path_mode='STRIP')
json.dump(dict(name=NAME, kind=KIND, cls=CLS, depth=DEPTH, outer=[wide[0], wide[1], wide[2], wide[3], bx[4]], check=chk, open_edges=open_edges, px_per_m=round(S_AT * NMO_RES), props=props),
          open(os.path.join(OUT, NAME + '.json'), 'w'), indent=1)
log('exported')

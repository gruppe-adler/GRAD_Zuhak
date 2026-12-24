"""Rooms quality pass (2026-12-23): one continuous clay surface per TT room instead of the patched kit meshes, then real LODs.

Why: the rooms of rw_room.py are still the kit's separate solids (room shell + doorway tubes pushed through its wall), moved and
curvature-decimated. The creases are in that MESH: the open seam where a tube dives into the wall, long slivers along the 45 deg
wall feet and round niches, faces left folded at the jamb feet, kit UVs stretched up to streaks. No normal map can hide them.
So here:
  1 volume    the room's air is flooded in a voxel level set of the dense reworked model (RQ_FORM); everything that is not
              reachable air (overlaps, lips, slivers, gaps under 6 cm) disappears; edges are rounded by a blur whose radius wanders
  2 shape     broad, room-specific lumps, sags and hollows (no two rooms, corners or walls alike); the joint, the lamp
              brackets and the floor's middle stay put
  3 charts    planar charts by wall heading; UV set 1 (tiling, 1/32 per m) and UV set 2 (Atlas) are the SAME projection up to
              scale and offset, so both have one tangent frame whichever set the engine takes it from
  4 LOD0..n   seam-true edge collapse (rq_qem.py): every LOD is a subset of LOD0's vertices with exact UVs and LOD0's normals
  5 bake      adze marks, broken facets, bedding, cracks, smears (rq_clay.py) from a 1 cm high poly: <room>_NMO, <room>_MASK
The kit's joint parts (flange, collar, the last 0.30 m of each doorway tube) are taken over from the installed model unchanged.
  blender --factory-startup -b --python-exit-code 1 --python rq_build.py
Env: RQ_ROOM, RQ_OUT (staging root, never the addon), RQ_FORM (dense model for the form), RQ_KIT (installed fbx: joints),
     RQ_VOX 0.04, RQ_TRIS (LOD0 triangles, default: the room's own in rq_clay.py), RQ_LODS 0.5,0.25,0.125,
     RQ_NMO 2048, RQ_MASK 1024, RQ_SUBDIV 2, RQ_SHAPE 1.0, RQ_FINE 1.0, RQ_BAKE 1, RQ_MID (high-poly source density),
     RQ_NICHES 1 (cut the wall niches of rq_niches.py afresh, with a level floor)"""
import bpy, bmesh, json, math, os, sys, time, re
import numpy as np
from mathutils import Vector, noise as mn, kdtree
from mathutils.bvhtree import BVHTree

T0 = time.time()
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.dont_write_bytecode = True
from rq_noise import *
import rq_qem
ADDON = os.path.abspath(os.path.join(HERE, '..', '..', '..'))
E = os.environ.get
ROOM = E('RQ_ROOM', 'TT_Room_Cells')
DOCS = os.path.join(os.path.expanduser('~'), 'Documents')
OUT = os.path.join(E('RQ_OUT', os.path.join(DOCS, 'Shashpul_rooms_quality', 'build')), ROOM)
assert not os.path.abspath(OUT).lower().startswith(ADDON.lower()), 'never stage inside the addon'
_f = 'room' if ROOM == 'TT_Room' else ROOM[8:].lower()
FORM = E('RQ_FORM', os.path.join(DOCS, 'Shashpul_rooms_new', 'kitchen_v4_2026-12-23', ROOM + '.fbx') if _f == 'kitchen'
         else os.path.join(DOCS, 'Shashpul_rooms_rework', _f, ROOM + '.fbx'))
KIT = E('RQ_KIT', os.path.join(ADDON, 'Assets', 'Tunnels', 'TT', ROOM + '.fbx'))
VOX = float(E('RQ_VOX', '0.04'))
NMO_RES, MASK_RES = int(E('RQ_NMO', '2048')), int(E('RQ_MASK', '1024'))
SUBDIV = int(E('RQ_SUBDIV', '2'))
SHAPE, FINE = float(E('RQ_SHAPE', '1.0')), float(E('RQ_FINE', '1.0'))
LOD_FR = [float(x) for x in E('RQ_LODS', '0.5,0.25,0.125').split(',')]
CUT = 0.30                         # the kit's own tube from here to the joint plane
Z = Vector((0, 0, 1))
os.makedirs(OUT, exist_ok=True)
REP = dict(room=ROOM, form=FORM, kit=KIT, env={k: v for k, v in os.environ.items() if k.startswith('RQ_')})


def log(*a):
    print('[rq %6.1fs]' % (time.time() - T0), *a, flush=True)


def clamp01(t):
    return 0.0 if t < 0 else 1.0 if t > 1 else t


def smoothstep(a, b, x):
    if a == b:
        return 1.0 if x >= b else 0.0
    t = clamp01((x - a) / (b - a))
    return t * t * (3 - 2 * t)


for fn in ('rw_recipes.py', 'rq_clay.py', 'rq_niches.py'):
    exec(compile(open(os.path.join(HERE, fn), encoding='utf-8').read(), fn, 'exec'))
R = recipe(ROOM)
S = clay_style(ROOM)
SEED = S['seed']
NICHES = niches_of(ROOM) if E('RQ_NICHES', '1') == '1' else []


def load(path):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.fbx(filepath=path)
    return {o.name: o for o in bpy.data.objects}


def arrays(o):
    me = o.data
    me.calc_loop_triangles()
    co = np.empty(len(me.vertices) * 3); me.vertices.foreach_get('co', co)
    co = co.reshape(-1, 3)
    M = np.array(o.matrix_world)
    co = co @ M[:3, :3].T + M[:3, 3]
    F = np.array([list(p.vertices) for p in me.polygons], np.int64)
    mat = np.array([p.material_index for p in me.polygons])
    return co, F, mat


# ------------------------------------------------------------------------------------------------ kit: sockets, joint parts
ob = load(KIT)
KITLODS = {n: len(o.data.polygons) for n, o in ob.items() if o.type == 'MESH'}
REP['before'] = KITLODS
SOCK, EMP = [], []
for n, o in ob.items():
    if o.type == 'EMPTY':
        EMP.append((n, np.array(o.matrix_world).tolist()))
        if n.split('.')[0].isdigit():
            u = o.matrix_world.to_3x3() @ Z; u.z = 0; u.normalize()
            SOCK.append((np.array(o.matrix_world.translation), np.array(u)))
log('before', KITLODS, 'sockets', len(SOCK))


def door_tl(P):
    """for every socket: t (along the outward axis, 0 = joint plane), lateral, height above the floor"""
    r = []
    for sp, u in SOCK:
        d = P - sp
        r.append((d[:, 0] * u[0] + d[:, 1] * u[1], -d[:, 0] * u[1] + d[:, 1] * u[0], P[:, 2]))
    return r


k0 = ob[ROOM + '_LOD0']
MATN = [m.name.split('.')[0] for m in k0.data.materials]
M_E, M_G = MATN.index('TT_Earth'), MATN.index('TT_Ground')
bm = bmesh.new(); bm.from_mesh(k0.data)
assert (np.abs(np.array(k0.matrix_world) - np.eye(4)) < 1e-5).all()
bm.faces.ensure_lookup_table()
seen, isl = set(), []
for f in bm.faces:
    if f in seen:
        continue
    st, g = [f], []
    seen.add(f)
    while st:
        x = st.pop(); g.append(x)
        for e in x.edges:
            for h in e.link_faces:
                if h not in seen:
                    seen.add(h); st.append(h)
    isl.append(g)
kill, tubes = [], []
kinds = {}
for g in isl:
    P = np.array([v.co[:] for f in g for v in f.verts])
    kind = 'room'
    for di, (t, l, z) in enumerate(door_tl(P)):
        if np.abs(l).max() > 2.2:
            continue
        if t.min() > -0.28 and t.max() < 0.5:
            kind = 'joint%d' % di
        elif t.min() > -2.6 and -0.08 < t.max() < 0.08:
            kind = 'tube%d' % di
            tubes.append((di, g))
    kinds.setdefault(kind, []).append(len(g))
    if kind == 'room':
        kill += g
REP['kit_islands'] = kinds
log('kit islands', kinds)
assert len(tubes) == len(SOCK) and all(kinds.get('joint%d' % i) and len(kinds['joint%d' % i]) == 2 for i in range(len(SOCK))), kinds
RINGS = []                       # per door: the tube's inner ring at t = -CUT (3D points, in order)
for di, g in tubes:
    sp, u = SOCK[di]
    pl = Vector(sp - u * CUT)
    geom = list({v for f in g for v in f.verts}) + list({e for f in g for e in f.edges}) + g
    r = bmesh.ops.bisect_plane(bm, geom=geom, dist=0.002, plane_co=pl, plane_no=Vector(u), clear_inner=True, clear_outer=False)
    cut = [e for e in r['geom_cut'] if isinstance(e, bmesh.types.BMEdge) and e.is_valid and len(e.link_faces) == 1]
    nb = {}
    for e in cut:
        for v in e.verts:
            nb.setdefault(v, []).append(e.other_vert(v))
    loops, used = [], set()
    for v0 in nb:
        if v0 in used:
            continue
        lp, v, pr = [v0], v0, None
        used.add(v0)
        while True:
            nx = [w for w in nb[v] if w is not pr and (w not in used)]
            if not nx:
                break
            pr, v = v, nx[0]
            used.add(v); lp.append(v)
        loops.append(lp)
    per = [sum((lp[i].co - lp[i - 1].co).length for i in range(len(lp))) for lp in loops]
    lp = loops[int(np.argmin(per))]
    log('door %d: cut loops %s' % (di, [(len(a), round(b, 2)) for a, b in zip(loops, per)]))
    assert len(loops) == 2, 'expected an inner and an outer ring'
    RINGS.append(lp)
# the tubes' vertices exactly on the cut are kept; the room shell goes
kill = [f for f in kill if f.is_valid]
bmesh.ops.delete(bm, geom=kill, context='FACES')
bmesh.ops.triangulate(bm, faces=[f for f in bm.faces if len(f.verts) > 3])
bmesh.ops.delete(bm, geom=[v for v in bm.verts if not v.link_faces], context='VERTS')
bm.verts.index_update()
RINGS = [[v.index for v in lp] for lp in RINGS]
kuv = bm.loops.layers.uv[0]
K_CO = np.array([v.co[:] for v in bm.verts])
K_F = np.array([[l.vert.index for l in f.loops] for f in bm.faces])
K_UV = np.array([[l[kuv].uv[:] for l in f.loops] for f in bm.faces])
K_MAT = np.array([f.material_index for f in bm.faces])
K_SM = np.array([f.smooth for f in bm.faces])
bm.free()
fn_ = np.cross(K_CO[K_F[:, 1]] - K_CO[K_F[:, 0]], K_CO[K_F[:, 2]] - K_CO[K_F[:, 0]])
# corner normals of the kit parts: smooth below 60 deg, as before
_c = fn_ / np.maximum(np.linalg.norm(fn_, axis=1), 1e-12)[:, None]
_vf = {}
for i, f in enumerate(K_F):
    for v in f:
        _vf.setdefault(int(v), []).append(i)
K_N = np.zeros((len(K_F), 3, 3))
for i, f in enumerate(K_F):
    for k, v in enumerate(f):
        fs = _vf[int(v)]
        s_ = sum(fn_[j] for j in fs if _c[j] @ _c[i] > 0.5) if K_MAT[i] == M_E else fn_[i]
        K_N[i, k] = s_ / max(np.linalg.norm(s_), 1e-12)
REP['kit_joint_tris'] = int(len(K_F))
log('kit joint parts kept: %d triangles' % len(K_F))

# what must stay put on the walls: the lamp brackets and lamps
ANCH = []
arms = os.path.join(ADDON, 'Assets', 'Tunnels', 'TT', 'Support', 'Rooms', 'TT_Arms_' + ROOM[3:] + '.fbx')
if os.path.exists(arms):
    for n, o in load(arms).items():
        if o.type == 'MESH' and not re.search(r'_LOD[1-9]|^U[A-Z]{2}_', n):
            ANCH.append(arrays(o)[0])
ANCH = np.concatenate(ANCH) if ANCH else np.zeros((0, 3))
et = open(os.path.join(ADDON, 'Prefabs', 'Tunnels', 'Rooms', ROOM[3:] + '.et'), encoding='utf-8').read()
LAMPS = [[float(x) for x in m.split()] for m in re.findall(r'Pow_Lamp\.et" \{\s*ID "[0-9A-F]+"\s*coords ([-\d. ]+)', et)]
LAMPS = np.array([[a, c, b] for a, b, c in LAMPS]).reshape(-1, 3)
log('bracket vertices %d, lamps %s' % (len(ANCH), LAMPS.round(2).tolist()))
ak = kdtree.KDTree(len(ANCH) + len(LAMPS))
for i, p in enumerate(list(ANCH) + list(LAMPS)):
    ak.insert(p, i)
ak.balance()


def keep(P):
    """0 where nothing may move (doorway end, bracket), 1 free"""
    w = np.ones(len(P))
    for t, l, z in door_tl(P):
        w = np.minimum(w, np.maximum(ss(0.42, 1.0, -t), ss(1.25, 2.1, np.abs(l))))   # skew rooms: walls beside a doorway may lie past its plane
    if len(ANCH) + len(LAMPS):
        d = np.array([ak.find(p)[2] for p in P])
        w *= ss(0.15, 1.6, d)                                # wide: a bulge beside the lamp throws a black shadow
    return w


# ------------------------------------------------------------------------------------------------ 1 the air as a volume
import openvdb as vdb
co, F, mt = arrays(load(FORM)[ROOM + '_LOD0'])
OLD_BVH = BVHTree.FromPolygons([Vector(c) for c in co], F.tolist())
HWV = 7
CLIP = VOX * (HWV - 0.5)
grid = vdb.FloatGrid.createLevelSetFromPolygons(co, triangles=F.astype(np.uint32), transform=vdb.createLinearTransform(VOX), halfWidth=HWV)
lo = np.floor(co.min(0) / VOX).astype(int) - 3
hi = np.ceil(co.max(0) / VOX).astype(int) + 4
phi = np.zeros(hi - lo, np.float32)
grid.copyToArray(phi, ijk=tuple(int(x) for x in lo))
ax = [(np.arange(lo[k], hi[k]) * VOX).astype(np.float32) for k in range(3)]
X, Y = np.meshgrid(ax[0], ax[1], indexing='ij')
blocked = np.zeros(phi.shape, bool)
for sp, u in SOCK:
    t = (X - sp[0]) * u[0] + (Y - sp[1]) * u[1]
    l = -(X - sp[0]) * u[1] + (Y - sp[1]) * u[0]
    blocked |= ((t > -0.06) & (np.abs(l) < 1.3) & (t < 1.5))[:, :, None]
free = (phi > 0.03) & ~blocked
# seeds: points at 1.1 m in front of each doorway, inside
fl = np.zeros(phi.shape, bool)
for sp, u in SOCK:
    p = np.array([sp[0], sp[1], 1.1]) - np.array([u[0], u[1], 0]) * 0.7
    i = tuple(np.round(p / VOX).astype(int) - lo)
    assert free[i], 'seed in the earth %s' % p
    fl[i] = True
fr = np.argwhere(fl)
sh = np.array(phi.shape)
while len(fr):
    nx = []
    for d in ((1, 0, 0), (-1, 0, 0), (0, 1, 0), (0, -1, 0), (0, 0, 1), (0, 0, -1)):
        q = fr + d
        q = q[((q >= 0) & (q < sh)).all(1)]
        ok = free[tuple(q.T)] & ~fl[tuple(q.T)]
        q = q[ok]
        fl[tuple(q.T)] = True
        nx.append(q)
    fr = np.concatenate(nx)
b_ = fl[0].any() or fl[-1].any() or fl[:, 0].any() or fl[:, -1].any() or fl[:, :, 0].any() or fl[:, :, -1].any()
log('grid %s, air %.1f m3%s' % (phi.shape, fl.sum() * VOX ** 3, ' LEAK to the outside' if b_ else ''))
assert not b_, 'the air leaks out'
REP['air_m3'] = round(float(fl.sum() * VOX ** 3), 1)


def dil(m, n):
    for _ in range(n):
        o = m.copy()
        o[1:] |= m[:-1]; o[:-1] |= m[1:]; o[:, 1:] |= m[:, :-1]; o[:, :-1] |= m[:, 1:]; o[:, :, 1:] |= m[:, :, :-1]; o[:, :, :-1] |= m[:, :, 1:]
        m = o
    return m


def blur(a, sig):
    s = sig / VOX
    r = int(math.ceil(3 * s))
    k = np.exp(-0.5 * (np.arange(-r, r + 1) / s) ** 2); k = (k / k.sum()).astype(np.float32)
    for axis in range(3):
        p = np.pad(a, [(r, r) if i == axis else (0, 0) for i in range(3)], mode='edge')
        o = np.zeros_like(a)
        for i, w in enumerate(k):
            sl = [slice(None)] * 3
            sl[axis] = slice(i, i + a.shape[axis])
            o += w * p[tuple(sl)]
        a = o
    return a


reach = dil(fl, 2)
g = np.where(reach & (~blocked | (phi < 0)), np.clip(phi, -CLIP, CLIP), -CLIP)
# in front of the joint plane the air runs on straight, so the surface reaches the cut without a cap
for sp, u in SOCK:
    t = (X - sp[0]) * u[0] + (Y - sp[1]) * u[1]
    l = -(X - sp[0]) * u[1] + (Y - sp[1]) * u[0]
    m = (t > -0.10) & (np.abs(l) < 1.3) & (t < 0.5)
    src = np.stack([X[m] - (t[m] + 0.14) * u[0], Y[m] - (t[m] + 0.14) * u[1]], 1)
    ii = np.clip(np.round(src / VOX).astype(int) - lo[:2], 0, sh[:2] - 1)
    g[m] = g[ii[:, 0], ii[:, 1]]
g_s, g_b = blur(g, S['round_min']), blur(g, S['round_max'])
# where the edges are round and where tight: a wandering noise, less on the protected features (niches, slits, hearth)
st = 4
cx, cy, cz = [a[::st] for a in ax]
cshape = (len(cx), len(cy), len(cz))
CP = np.stack(np.meshgrid(cx, cy, cz, indexing='ij'), -1).reshape(-1, 3)
near = (np.abs(g[::st, ::st, ::st]) < CLIP * 0.999).reshape(-1)
bw = np.zeros(len(CP), np.float32)
prt = np.array([R['protect'](Vector(p)) for p in CP[near]], np.float32)
bw[near] = ss(-0.35, 0.35, gn(CP[near].astype(np.float32), 0.9, SEED + 41)) * ss(0.35, 1.0, prt)
bw = np.kron(bw.reshape(cshape), np.ones((st, st, st), np.float32))[:sh[0], :sh[1], :sh[2]]
bw = blur(bw, 0.1)
g0 = g
g = g_s + (g_b - g_s) * bw
if len(ANCH) + len(LAMPS):                                    # round the lamp bracket the old wall stays, edge and all
    an = np.array(list(ANCH) + list(LAMPS))
    a0 = np.maximum(np.floor((an.min(0) - 0.6) / VOX).astype(int) - lo, 0)
    if len(LAMPS) == 1 or True:
        for c_ in ([an] if np.ptp(an, 0).max() < 1.5 else [an[np.linalg.norm(an - l_, axis=1) < 1.2] for l_ in LAMPS]):
            a0 = np.maximum(np.floor((c_.min(0) - 0.5) / VOX).astype(int) - lo, 0)
            a1 = np.minimum(np.ceil((c_.max(0) + 0.5) / VOX).astype(int) - lo, sh)
            I_ = np.stack(np.meshgrid(*[np.arange(p, q) for p, q in zip(a0, a1)], indexing='ij'), -1)
            Pw = (I_ + lo) * VOX
            dd = np.min([np.linalg.norm(Pw - p, axis=-1) for p in c_[::max(1, len(c_) // 40)]], 0)
            w_ = 1 - ss(0.15, 0.45, dd)
            sl_ = tuple(slice(p, q) for p, q in zip(a0, a1))
            g[sl_] += (g0[sl_] - g[sl_]) * w_
# the wall niches: the rounded-down old one is filled up and cut afresh into the wall's real face, with a level floor
for nc in NICHES:
    al = np.array([nc['n'][1], -nc['n'][0], 0])
    ds_ = []
    for x_, z_ in [(sx * (nc['w'] / 2 + e_), nc['h'] * f_) for sx in (-1, 1) for e_ in (0.09, 0.14) for f_ in (0.15, 0.4, 0.65, 0.9)] + [(x_, nc['h'] + e_) for x_ in (-0.08, 0, 0.08) for e_ in (0.09, 0.14)]:
        hit = OLD_BVH.ray_cast(Vector(nc['p'] + al * x_ + nc['n'] * nc['start'] + np.array([0, 0, nc['z0'] + z_])), Vector(nc['n']), 1.6)
        if hit[0] is not None:
            ds_.append(hit[3] + nc['start'])
    nc['face'] = float(np.median(ds_))
    c_ = nc['p'] + nc['n'] * (nc['face'] + nc['dep'] / 2) + np.array([0, 0, nc['z0'] + nc['h'] / 2])
    R_ = max(nc['w'], nc['h'], nc['dep']) / 2 + 0.5
    a0 = np.maximum(np.floor((c_ - R_) / VOX).astype(int) - lo, 0); a1 = np.minimum(np.ceil((c_ + R_) / VOX).astype(int) - lo, sh)
    Pw = (np.stack(np.meshgrid(*[np.arange(p, q) for p, q in zip(a0, a1)], indexing='ij'), -1) + lo) * VOX
    sl_ = tuple(slice(p, q) for p, q in zip(a0, a1))
    x_, z_, d_ = niche_local(nc, Pw)
    fill = (1 - ss(0.04, 0.13, np.maximum(np.abs(x_) - nc['w'] / 2, np.maximum(-z_, z_ - nc['h'])))) * ss(-0.10, -0.02, d_)
    old_ = g[sl_]
    a_ = old_ + (np.minimum(old_, -d_) - old_) * fill
    b_n = np.clip(niche_sdf(nc, Pw), -CLIP, CLIP)
    k_ = 0.05 + 0.05 * ss(0.03, 0.12, z_) * ss(-0.5, 0.5, gn(Pw.astype(np.float32).reshape(-1, 3), 3.0, nc['seed'] + 5).reshape(x_.shape))
    hh = np.maximum(k_ - np.abs(a_ - b_n), 0) / k_            # the mouth's edge rounded, here more, there less
    g[sl_] = np.clip(np.maximum(a_, b_n) + hh * hh * k_ / 4, -CLIP, CLIP)
    log('niche at %s: wall face at %.2f, %.2f wide, %.2f deep' % ((nc['p'] + nc['n'] * nc['face']).round(2).tolist()[:2], nc['face'], nc['w'], nc['dep']))
gg = vdb.FloatGrid()
gg.background = CLIP
gg.copyFromArray(-g, ijk=tuple(int(x) for x in lo))           # negative inside the air: a level set of the air
gg.transform = vdb.createLinearTransform(VOX)
gg.gridClass = vdb.GridClass.LEVEL_SET
pts, quads = gg.convertToQuads(isovalue=0.0)
pts = np.asarray(pts, np.float64)
quads = np.asarray(quads, np.int64)
D_F = np.concatenate([quads[:, [0, 1, 2]], quads[:, [0, 2, 3]]])
fn = np.cross(pts[D_F[:, 1]] - pts[D_F[:, 0]], pts[D_F[:, 2]] - pts[D_F[:, 0]])
cen = pts[D_F].mean(1)
vol = (cen * fn).sum() / 6
if vol > 0:                                                   # normals must look into the air
    D_F = D_F[:, ::-1]
log('surface %d faces, volume %.1f' % (len(D_F), abs(vol)))


def cut_doors(P, F, tcut):
    """drops what lies beyond tcut at each doorway (bisected) and returns the border loops"""
    me = bpy.data.meshes.new('t'); me.from_pydata(P.tolist(), [], F.tolist())
    b = bmesh.new(); b.from_mesh(me)
    loops = []
    for sp, u in SOCK:
        geo = []
        for f in b.faces:
            c = f.calc_center_median()
            t = (c.x - sp[0]) * u[0] + (c.y - sp[1]) * u[1]
            l = -(c.x - sp[0]) * u[1] + (c.y - sp[1]) * u[0]
            if tcut - 0.2 < t < 0.8 and abs(l) < 1.27:
                geo.append(f)
        vs = {v for f in geo for v in f.verts}; es = {e for f in geo for e in f.edges}
        bmesh.ops.bisect_plane(b, geom=geo + list(vs) + list(es), dist=1e-5, plane_co=Vector(sp + u * tcut), plane_no=Vector(u), clear_outer=True)
    # only the piece that belongs to the room (largest)
    b.verts.index_update()
    b.faces.ensure_lookup_table()
    sn, best = set(), []
    for f in b.faces:
        if f in sn:
            continue
        st_, g_ = [f], []
        sn.add(f)
        while st_:
            x = st_.pop(); g_.append(x)
            for e in x.edges:
                for h in e.link_faces:
                    if h not in sn:
                        sn.add(h); st_.append(h)
        if len(g_) > len(best):
            best = g_
    keep_ = set(best)
    drop = [f for f in b.faces if f not in keep_]
    bmesh.ops.delete(b, geom=drop, context='FACES')
    bmesh.ops.triangulate(b, faces=[f for f in b.faces if len(f.verts) > 3])
    bmesh.ops.remove_doubles(b, verts=[v for v in b.verts if any(len(e.link_faces) == 1 for e in v.link_edges)], dist=0.006)
    bmesh.ops.delete(b, geom=[v for v in b.verts if not v.link_faces], context='VERTS')
    b.verts.index_update()
    P2 = np.array([v.co[:] for v in b.verts]); F2 = np.array([[v.index for v in f.verts] for f in b.faces])
    b.free(); bpy.data.meshes.remove(me)
    return P2, F2, len(drop)


D_CO, D_F, dropped = cut_doors(pts, D_F, -CUT - 0.045)
log('cut at the doorways: %d faces (%d in loose pieces dropped)' % (len(D_F), dropped))


def vnormals(P, F, it=0, ed=None):
    n = np.zeros_like(P)
    fn = np.cross(P[F[:, 1]] - P[F[:, 0]], P[F[:, 2]] - P[F[:, 0]])
    for k in range(3):
        np.add.at(n, F[:, k], fn)
    n /= np.maximum(np.linalg.norm(n, axis=1), 1e-12)[:, None]
    if it:
        n = smooth_attr(n, F, it, ed)
        n /= np.maximum(np.linalg.norm(n, axis=1), 1e-12)[:, None]
    return n


def edges_of(F):
    return np.unique(np.sort(np.concatenate([F[:, [0, 1]], F[:, [1, 2]], F[:, [2, 0]]]), axis=1), axis=0)


def smooth_attr(a, F, it, ed=None, lam=0.6):
    ed = edges_of(F) if ed is None else ed
    deg = np.bincount(ed.ravel(), minlength=len(a)).astype(float)
    for _ in range(it):
        s = np.zeros_like(a)
        np.add.at(s, ed[:, 0], a[ed[:, 1]]); np.add.at(s, ed[:, 1], a[ed[:, 0]])
        m = s / np.maximum(deg, 1)[(...,) + (None,) * (a.ndim - 1)]
        a = a + lam * (m - a)
    return a


# ------------------------------------------------------------------------------------------------ 2 the broad shape
ED = edges_of(D_F)
cnt = {}
for a, b in np.sort(np.concatenate([D_F[:, [0, 1]], D_F[:, [1, 2]], D_F[:, [2, 0]]]), axis=1):
    cnt[(a, b)] = cnt.get((a, b), 0) + 1
rim = np.zeros(len(D_CO), bool)
for (a, b), c in cnt.items():
    if c == 1:
        rim[[a, b]] = True
KW = keep(D_CO)
PR = np.array([R['protect'](Vector(p)) for p in D_CO])
NS = vnormals(D_CO, D_F, 30, ED)
P32 = D_CO.astype(np.float32)
h = broad_shape(P32, NS, S) * SHAPE                           # rq_clay.py: metres, + = into the air
flo = ss(0.55, 0.85, NS[:, 2]) * (D_CO[:, 2] < 0.45)
ceil_ = ss(0.25, 0.7, -NS[:, 2])
h = np.where(h > 0, h * (1 - 0.45 * ceil_) * (1 - ceil_ * (1 - ss(2.25, 2.7, D_CO[:, 2]))), h)   # ceilings sag less than they rise, low ones not at all
near_d = np.max([ss(2.1, 1.4, -t) * ss(1.9, 1.2, np.abs(l)) for t, l, z in door_tl(D_CO)], 0)
lampd = np.min([np.linalg.norm(D_CO - p, axis=1) for p in LAMPS], 0) if len(LAMPS) else np.full(len(D_CO), 9.0)
h = np.where(h > 0, h * (1 - near_d) * ss(0.9, 3.0, lampd), h)           # nothing bulges into a doorway or into the lamp's grazing light
h = np.maximum(h, -(0.02 + 0.25 * ss(1.0, 4.2 + 3.0 * ceil_, lampd)))                    # a hollow beside a wall lamp is a black hole: they deepen with the distance
h *= 0.3 + 0.7 * PR
h = h * (1 - flo) + flo * np.clip(h * 0.22, -0.03, 0.025)
# thin partitions: how much earth lies behind each spot; two hollows back to back may not meet
_tb = BVHTree.FromPolygons([Vector(c) for c in D_CO], D_F.tolist())
thick = np.full(len(D_CO), 9.0)
for i in range(len(D_CO)):
    n_ = Vector(NS[i]); hit = _tb.ray_cast(Vector(D_CO[i]) - n_ * 0.03, -n_, 1.0)
    if hit[0] is not None:
        thick[i] = hit[3] + 0.03
lim = np.clip((thick - 0.17) / 2.4, 0, 1)
for _ in range(3):                                            # the thinnest spot nearby counts, then faded out
    m_ = lim.copy(); np.minimum.at(m_, ED[:, 0], lim[ED[:, 1]]); np.minimum.at(m_, ED[:, 1], lim[ED[:, 0]]); lim = m_
lim = np.minimum(lim, smooth_attr(lim, D_F, 8, ED))
h = np.maximum(h, -lim)
REP['thin_wall_vertices'] = int((thick < 0.5).sum())
DISP = NS * (h * KW)[:, None]
NZ = np.zeros(len(D_CO), bool)                                # the niches' own surface
if NICHES:                                                    # a niche moves with its wall as one piece, so its floor stays level
    nd = np.stack([niche_box_dist(nc, D_CO) for nc in NICHES], 1)
    nw = 1 - ss(0.10, 0.45, nd)
    for t, l, z in door_tl(D_CO):
        nw *= 1 - (ss(-0.42, -0.30, t) * (np.abs(l) < 1.3))[:, None]
    cs_ = []
    for k, nc in enumerate(NICHES):
        x_, z_, d_ = niche_local(nc, D_CO)
        ringm = (nd[:, k] > 0.05) & (nd[:, k] < 0.25) & (np.abs(d_) < 0.12)
        nc['shift'] = float(np.clip(np.median((h * KW)[ringm]), -0.12, 0.04)) if ringm.any() else 0.0
        cs_.append(-nc['n'] * nc['shift'])
    k_ = nw.argmax(1); w_ = nw.max(1)[:, None]
    DISP = DISP * (1 - w_) + np.array(cs_)[k_] * w_
    NZ = nd.min(1) < 0.05
D2 = D_CO + DISP
# the doorway's last stretch onto the kit tube's exact profile
RC = [K_CO[r] for r in RINGS]
for di, (sp, u) in enumerate(SOCK):
    t, l, z = door_tl(D2)[di]
    lat = np.array([-u[1], u[0], 0])
    rl = (RC[di] - sp) @ lat; rz = RC[di][:, 2]
    A = np.stack([rl, rz], 1); B = np.roll(A, -1, 0)
    sel = np.flatnonzero((t > -1.0) & (np.abs(l) < 1.3) & (z > -0.3) & (z < 2.6))
    q = np.stack([l[sel], z[sel]], 1)
    ab = B - A
    tt = np.clip(((q[:, None] - A) * ab).sum(2) / np.maximum((ab ** 2).sum(1), 1e-9), 0, 1)
    c = A + ab * tt[..., None]
    d2 = ((q[:, None] - c) ** 2).sum(2)
    j = d2.argmin(1)
    c = c[np.arange(len(sel)), j]
    w = ss(-0.85, -0.45, t[sel])
    w[np.sqrt(d2.min(1)) > 0.3] = 0
    dl = (c - q) * w[:, None]
    D2[sel] += lat * dl[:, 0:1] + np.array([0, 0, 1.0]) * dl[:, 1:2]
    REP.setdefault('door_profile_pull_mm', []).append(round(float(np.sqrt(d2.min(1))[t[sel] > -0.45].max() * 1000), 1))
# even out (rims fixed)
for lam in (0.5, -0.52) * 2:
    s_ = smooth_attr(D2, D_F, 1, ED, lam)
    D2 = np.where(rim[:, None], D2, s_)
f0 = np.cross(D_CO[D_F[:, 1]] - D_CO[D_F[:, 0]], D_CO[D_F[:, 2]] - D_CO[D_F[:, 0]])
f1 = np.cross(D2[D_F[:, 1]] - D2[D_F[:, 0]], D2[D_F[:, 2]] - D2[D_F[:, 0]])
cs = (f0 * f1).sum(1) / np.maximum(np.linalg.norm(f0, axis=1) * np.linalg.norm(f1, axis=1), 1e-15)
REP['shape'] = dict(move_mean_mm=round(float(np.abs(h * KW).mean() * 1000), 1), out_max_mm=round(float(-(h * KW).min() * 1000)),
                    in_max_mm=round(float((h * KW).max() * 1000)), folded_faces=int((cs < 0).sum()), folded_at=np.round(D2[D_F[cs < 0]].mean(1)[::12], 2).tolist(), door_profile_pull_mm=REP.pop('door_profile_pull_mm'))
log('shape', REP['shape'])
D_CO = D2
D_N = vnormals(D_CO, D_F, 1, ED)
D_BVH = BVHTree.FromPolygons([Vector(c) for c in D_CO], D_F.tolist())
AREA = np.linalg.norm(np.cross(D_CO[D_F[:, 1]] - D_CO[D_F[:, 0]], D_CO[D_F[:, 2]] - D_CO[D_F[:, 0]]), axis=1).sum() / 2
REP['inner_area_m2'] = round(float(AREA), 1)

if NICHES:                                                    # how much earth is left behind and beside each niche
    REP['niches'] = []
    for nc in NICHES:
        c_ = nc['p'] + nc['n'] * (nc['face'] - nc['shift']) + np.array([0, 0, nc['z0'] + nc['h'] * 0.45])
        al = np.array([nc['n'][1], -nc['n'][0], 0])
        th = []
        for v_, r_ in ((nc['n'], nc['dep']), (al, nc['w'] / 2), (-al, nc['w'] / 2)):
            o_ = c_ + (nc['n'] * nc['dep'] * 0.6 if v_ is not nc['n'] else 0) + v_ * (r_ + 0.05)
            hit = D_BVH.ray_cast(Vector(o_), Vector(v_), 2.0)
            th.append(None if hit[0] is None else round(hit[3] + 0.05, 2))
        REP['niches'].append(dict(at=c_.round(2).tolist(), width=round(nc['w'], 2), height=round(nc['h'], 2), depth=round(nc['dep'], 2), shift=round(nc['shift'], 3), earth_back_sides=th))
        log('niche', REP['niches'][-1])

# ------------------------------------------------------------------------------------------------ 3 mid mesh, charts, UVs


def blender_decimate(P, F, target, fixed=None):
    me = bpy.data.meshes.new('d'); me.from_pydata(P.tolist(), [], F.tolist())
    o = bpy.data.objects.new('d', me); bpy.context.scene.collection.objects.link(o)
    m = o.modifiers.new('d', 'DECIMATE'); m.ratio = min(1, target / len(F)); m.use_collapse_triangulate = True
    if fixed is not None:
        vg = o.vertex_groups.new(name='w'); vg.add(np.flatnonzero(~fixed).tolist(), 1.0, 'REPLACE'); vg.add(np.flatnonzero(fixed).tolist(), 0.0, 'REPLACE')
        m.vertex_group = 'w'; m.vertex_group_factor = 1.0
    me2 = bpy.data.meshes.new_from_object(o.evaluated_get(bpy.context.evaluated_depsgraph_get()))
    P2 = np.array([v.co[:] for v in me2.vertices]); F2 = np.array([list(p.vertices) for p in me2.polygons])
    bpy.data.objects.remove(o)
    return P2, F2


M_CO, M_F = blender_decimate(D_CO, D_F, int(E('RQ_MID', '32000')), rim | NZ)
M_NZ = np.zeros(len(M_F), bool)
if NICHES:                                                    # small faces of their own charts, or the floor is a smear of the wall's
    M_NZ = np.stack([niche_box_dist(dict(nc, face=nc['face'] - nc['shift']), M_CO[M_F].mean(1)) for nc in NICHES], 1).min(1) < 0.05
log('mid mesh %d faces' % len(M_F))
HEAD = np.array([[math.cos(a), math.sin(a), 0] for a in np.arange(8) * math.pi / 4 + S['heading']] + [[0, 0, 1], [0, 0, -1]])


def charts(P, F):
    ed = edges_of(F)
    fn = np.cross(P[F[:, 1]] - P[F[:, 0]], P[F[:, 2]] - P[F[:, 0]])
    fn /= np.maximum(np.linalg.norm(fn, axis=1), 1e-12)[:, None]
    n = np.where(M_NZ[:, None], vnormals(P, F, 1, ed)[F].mean(1), vnormals(P, F, 5, ed)[F].mean(1))
    n /= np.linalg.norm(n, axis=1)[:, None]
    sc = n @ HEAD.T
    sc[:, 8:] *= 1.02
    lab = sc.argmax(1)
    e2f = {}
    for i, f in enumerate(F):
        for k in range(3):
            a, b = f[k], f[(k + 1) % 3]
            e2f.setdefault((min(a, b), max(a, b)), []).append(i)
    nb = [[] for _ in F]
    for fs in e2f.values():
        if len(fs) == 2:
            nb[fs[0]].append(fs[1]); nb[fs[1]].append(fs[0])
    ok = (fn @ HEAD.T) > 0.42
    own = np.where(ok, sc, -9).argmax(1)
    lab = np.where(ok[np.arange(len(F)), lab], lab, own)
    for _ in range(12):                                         # calm borders
        new = lab.copy()
        for i in range(len(F)):
            v = [lab[j] for j in nb[i]]
            if len(v) == 3:
                for x in set(v):
                    if v.count(x) >= 2 and x != lab[i] and ok[i, x]:
                        new[i] = x
        if (new == lab).all():
            break
        lab = new
    for rnd in range(8):
        ch = np.full(len(F), -1)
        groups = []
        for i in range(len(F)):
            if ch[i] >= 0:
                continue
            st_ = [i]; ch[i] = len(groups); g_ = []
            while st_:
                x = st_.pop(); g_.append(x)
                for j in nb[x]:
                    if ch[j] < 0 and lab[j] == lab[i]:
                        ch[j] = ch[i]; st_.append(j)
            groups.append(g_)
        done = True
        for g_ in sorted(groups, key=len):
            if len(g_) >= S['chart_min']:
                break
            if len(g_) >= 14 and M_NZ[g_].mean() > 0.5:
                continue
            votes = {}
            for i in g_:
                for j in nb[i]:
                    if lab[j] != lab[g_[0]]:
                        votes[lab[j]] = votes.get(lab[j], 0) + 1
            for x in sorted(votes, key=votes.get, reverse=True):
                if (fn[g_] @ HEAD[x]).min() > (0.35 if len(g_) > 12 else 0.10):
                    lab[g_] = x
                    done = False
                    break
        if done:
            break
    return lab, ch, len(groups), e2f, fn


LAB, CH, NCH, E2F, M_FN = charts(M_CO, M_F)
sizes = np.bincount(CH)
log('charts %d (smallest %s)' % (NCH, sorted(sizes)[:8]))


def axes(lab):
    """u, v directions of a chart: n x ... with u x v along the normal (not mirrored), v up on walls"""
    d = HEAD[lab]
    if lab == 8:
        return np.array([1.0, 0, 0]), np.array([0, 1.0, 0])
    if lab == 9:
        return np.array([-1.0, 0, 0]), np.array([0, 1.0, 0])
    v = np.array([0, 0, 1.0])
    return np.cross(v, d), v


CLAB = np.array([LAB[np.flatnonzero(CH == c)[0]] for c in range(NCH)])
CAX = [axes(l) for l in CLAB]
OFFU = np.zeros((NCH, 2))
# neighbouring wall charts: u runs on over the corner (no jump of the tiling there on average)
bord = {}
for (a, b), fs in E2F.items():
    if len(fs) == 2 and CH[fs[0]] != CH[fs[1]]:
        c0, c1 = sorted((CH[fs[0]], CH[fs[1]]))
        bord.setdefault((c0, c1), []).extend([a, b])
order = sorted(bord, key=lambda k: -len(bord[k]))
placed = set()
for c in np.argsort(-sizes):
    if c in placed:
        continue
    placed.add(c)
    OFFU[c] = (hash_u := np.random.RandomState(SEED * 7 + int(c)).rand(2)) * 3.0
    grow = True
    while grow:
        grow = False
        for k in order:
            a, b = k
            if (a in placed) == (b in placed):
                continue
            if b in placed:
                a, b = b, a
            pts_ = M_CO[bord[k]]
            ua = np.stack([pts_ @ CAX[a][0], pts_ @ CAX[a][1]], 1) + OFFU[a]
            ub = np.stack([pts_ @ CAX[b][0], pts_ @ CAX[b][1]], 1)
            OFFU[b] = (ua - ub).mean(0)
            placed.add(b)
            grow = True
            break


def uv_plane(c, P):
    return np.stack([P @ CAX[c][0], P @ CAX[c][1]], -1)


def uv1_of(c, P):
    return (uv_plane(c, P) + OFFU[c]) / 32.0


# pack (no rotation: the tangent frames of both sets stay the same)
me = bpy.data.meshes.new('pack'); me.from_pydata(M_CO.tolist(), [], M_F.tolist())
o = bpy.data.objects.new('pack', me); bpy.context.scene.collection.objects.link(o)
uvl = me.uv_layers.new(name='Atlas')
buf = np.zeros((len(M_F), 3, 2))
for c in range(NCH):
    i = np.flatnonzero(CH == c)
    buf[i] = uv_plane(c, M_CO[M_F[i]]) * 0.04
uvl.data.foreach_set('uv', buf.astype(np.float32).ravel())
for x_ in bpy.context.scene.objects:
    x_.select_set(x_ is o)                                   # anything else selected would be packed along
bpy.context.view_layer.objects.active = o
bpy.ops.object.mode_set(mode='EDIT'); bpy.ops.mesh.select_all(action='SELECT'); bpy.ops.uv.select_all(action='SELECT')
bpy.ops.uv.pack_islands(rotate=False, scale=True, margin_method='SCALED', margin=0.005, shape_method='CONCAVE')
bpy.ops.object.mode_set(mode='OBJECT')
log('packed')
q = np.empty(len(M_F) * 6, np.float32); me.uv_layers['Atlas'].data.foreach_get('uv', q); q = q.reshape(-1, 3, 2).astype(float) * 0.985
bpy.data.objects.remove(o)
AT = np.zeros((NCH, 3))                                       # scale, offset u, offset v
for c in range(NCH):
    i = np.flatnonzero(CH == c)
    a = uv_plane(c, M_CO[M_F[i]]).reshape(-1, 2); b = q[i].reshape(-1, 2)
    k = np.ptp(b, 0).sum() / np.ptp(a, 0).sum()
    AT[c] = (k, *(b.mean(0) - a.mean(0) * k))
    assert np.abs(a * k + AT[c, 1:] - b).max() < 1e-3
PXM = AT[:, 0] * NMO_RES
uva = ((q[:, 1, 0] - q[:, 0, 0]) * (q[:, 2, 1] - q[:, 0, 1]) - (q[:, 2, 0] - q[:, 0, 0]) * (q[:, 1, 1] - q[:, 0, 1])) / 2
REP['atlas'] = dict(charts=int(NCH), coverage_pct=round(100 * float(np.abs(uva).sum()), 1), px_per_m=round(float(np.median(PXM))), mirrored=int((uva < 0).sum()))
log('atlas', REP['atlas'])


# ------------------------------------------------------------------------------------------------ join with the kit's joints
def zipper(ringK, loopM, sp, u):
    """triangles between the kit ring (kit vertex ids) and the surface's border loop, by angle round the opening"""
    lat = np.array([-u[1], u[0], 0])

    def ang(p):
        return np.arctan2(p[:, 2] - 1.1, (p - sp) @ lat)
    A, B = ringK, loopM
    pa, pb = K_CO[A], M_CO[B]
    a, b = ang(pa), ang(pb)
    if np.mod(np.diff(np.unwrap(a)), 2 * np.pi).mean() > np.pi:
        A, pa, a = A[::-1], pa[::-1], a[::-1]
    if np.mod(np.diff(np.unwrap(b)), 2 * np.pi).mean() > np.pi:
        B, pb, b = B[::-1], pb[::-1], b[::-1]
    j0 = int(np.argmin(((pb - pa[0]) ** 2).sum(1)))
    B = B[j0:] + B[:j0]; pb = np.roll(pb, -j0, 0)
    T, i, j = [], 0, 0
    na, nb_ = len(A), len(B)
    while i < na or j < nb_:
        da = ((pa[(i + 1) % na] - pb[j % nb_]) ** 2).sum() if i < na else 1e9
        db = ((pa[i % na] - pb[(j + 1) % nb_]) ** 2).sum() if j < nb_ else 1e9
        if da <= db:
            T.append((('k', A[i % na]), ('m', B[j % nb_]), ('k', A[(i + 1) % na]))); i += 1
        else:
            T.append((('k', A[i % na]), ('m', B[j % nb_]), ('m', B[(j + 1) % nb_]))); j += 1
    return T


def border_loops(P, F):
    nx = {}
    seen_ = set()
    for f in F:
        for k in range(3):
            seen_.add((f[k], f[(k + 1) % 3]))
    for a, b in seen_:
        if (b, a) not in seen_:
            nx[a] = b
    L, used = [], set()
    for a in list(nx):
        if a in used:
            continue
        lp = []
        while a not in used and a in nx:
            used.add(a); lp.append(int(a)); a = nx[a]
        L.append(lp)
    return L


LO = border_loops(M_CO, M_F)
log('border loops', [len(l) for l in LO])
nM = len(M_CO)
VCO = np.concatenate([M_CO, K_CO])
FL, KEY, FMAT, KN = [], [], [], {}
for f, c in zip(M_F, CH):
    FL.append(tuple(int(x) for x in f)); KEY.append((int(c),) * 3); FMAT.append(M_E)
nInner = len(FL)
strip = 0
for di, (sp, u) in enumerate(SOCK):
    best = [l for l in LO if np.abs(((M_CO[l] - sp) @ u) + CUT + 0.045).max() < 0.02 and np.abs((M_CO[l] - sp) @ np.array([-u[1], u[0], 0])).max() < 1.6]
    assert len(best) == 1, 'door %d: %d border loops' % (di, len(best))
    for tri in zipper(RINGS[di], best[0], sp, u):
        ids = [nM + i if w == 'k' else i for w, i in tri]
        # wind it like its surface neighbour: normals towards the opening's axis
        p = VCO[ids]
        nn = np.cross(p[1] - p[0], p[2] - p[0])
        c0 = p.mean(0); axp = sp + u * ((c0 - sp) @ u); axp[2] = 1.1
        if nn @ (axp - c0) < 0:
            ids = [ids[0], ids[2], ids[1]]
        nn = np.cross(VCO[ids[1]] - VCO[ids[0]], VCO[ids[2]] - VCO[ids[0]])
        nn /= max(np.linalg.norm(nn), 1e-12)
        # chart: the one of the surface vertex's faces that faces the same way
        mv = [i for (w, i) in tri if w == 'm']
        cs_ = [CH[i] for v in mv[:1] for i in np.flatnonzero((M_F == v).any(1))]
        c = max(cs_, key=lambda c_: HEAD[CLAB[c_]] @ nn)
        FL.append(tuple(ids)); KEY.append((int(c),) * 3); FMAT.append(M_E); strip += 1
KUV = {}
for i, f in enumerate(K_F):
    ks = []
    for k in range(3):
        key = (1000 + int(K_MAT[i]), round(float(K_UV[i, k, 0]), 5), round(float(K_UV[i, k, 1]), 5), *(round(float(x), 2) for x in (K_N[i, k] if True else ())))
        KUV[key] = (K_UV[i, k], K_N[i, k])
        ks.append(key)
    FL.append(tuple(int(x) + nM for x in f)); KEY.append(tuple(ks)); FMAT.append(int(K_MAT[i]))
FL = np.array(FL); FMAT = np.array(FMAT)
log('joined: %d surface + %d strip + %d joint faces' % (nInner, strip, len(K_F)))

# ------------------------------------------------------------------------------------------------ outer skin (light tight, never seen)
occ = (g > 0)
dc = 4
sc_ = [s // dc * dc for s in occ.shape]
oc = occ[:sc_[0], :sc_[1], :sc_[2]].reshape(sc_[0] // dc, dc, sc_[1] // dc, dc, sc_[2] // dc, dc).any((1, 3, 5))
oc = np.pad(oc, 6)
hv = VOX * dc
hull = blur(dil(dil(oc, 2), 1).astype(np.float32), VOX * 1.0)
hx = [(np.arange(n) - 6 + 0.5) * hv + lo[k] * VOX - VOX / 2 for k, n in enumerate(oc.shape)]
HX, HY = np.meshgrid(hx[0], hx[1], indexing='ij')
for sp, u in SOCK:
    t = (HX - sp[0]) * u[0] + (HY - sp[1]) * u[1]
    l = -(HX - sp[0]) * u[1] + (HY - sp[1]) * u[0]
    hull[(t > -0.13) & (t < 1.5) & (np.abs(l) < 1.75)] = 0
hg = vdb.FloatGrid(); hg.background = 0.5
hg.copyFromArray((0.5 - hull).astype(np.float32))
hp_, hq = hg.convertToQuads(isovalue=0.0)
hp_ = np.asarray(hp_, float) * hv + np.array([hx[0][0], hx[1][0], hx[2][0]])
hf = np.asarray(hq, np.int64); hf = np.concatenate([hf[:, [0, 1, 2]], hf[:, [0, 2, 3]]])
if (hp_[hf].mean(1) * np.cross(hp_[hf[:, 1]] - hp_[hf[:, 0]], hp_[hf[:, 2]] - hp_[hf[:, 0]])).sum() < 0:
    hf = hf[:, ::-1]                                          # outwards
H_CO, H_F = blender_decimate(hp_, hf, 420)
cen = H_CO[H_F].mean(1)
bad = np.zeros(len(H_F), bool)
for di, (t, l, z) in enumerate(door_tl(cen)):
    bad |= (t > -0.32) & (np.abs(l) < 1.45) & (z > -0.75) & (z < 2.95)
H_F = H_F[~bad]
hb = BVHTree.FromPolygons([Vector(c) for c in H_CO], H_F.tolist())
hd = np.array([hb.find_nearest(Vector(p))[3] for p in D_CO[::25]])
tn = np.array([min([9] + [abs(x[0][i]) if abs(x[1][i]) < 2 else 9 for x in door_tl(D_CO[::25])]) for i in range(len(hd))])
REP['outer_skin'] = dict(tris=int(len(H_F)), min_gap_to_inside_mm=round(float(hd[tn > 0.6].min() * 1000)))
log('outer skin', REP['outer_skin'])

# ------------------------------------------------------------------------------------------------ 4 LODs
VC = [VCO]
lock = np.zeros(len(VCO), bool)
lock[nM:] = True                                             # LOD0: the kit's joint parts untouched
T0_ = int(E('RQ_TRIS', str(S['tris'])))
inner_target = T0_ - len(K_F) - len(H_F)
assert inner_target > 5000, inner_target
fw = np.ones(len(FL)); fw[nInner + strip:] = 0.15
m = rq_qem.Mesh(VCO, FL, KEY, lock, fw)
m.run(inner_target + len(K_F), log)
ids0, F0, K0 = m.out()
LODS = [(F0, K0, [int(FMAT[i]) for i in ids0], [i >= nInner + strip for i in ids0])]
# below LOD0 the joint parts may give way too, but not their rims: open edges, the edges of the flat joint faces
tl = door_tl(VCO)
rimv = np.zeros(len(VCO), bool)
kme = bpy.data.meshes.new('kit'); kme.from_pydata(K_CO.tolist(), [], K_F.tolist())
bm = bmesh.new(); bm.from_mesh(kme); bm.verts.ensure_lookup_table(); bm.normal_update()
for e in bm.edges:
    if len(e.link_faces) != 2:
        for v in e.verts:
            rimv[nM + v.index] = True
        continue
    # the ring of the opening at the joint plane
    if e.calc_face_angle(0) > math.radians(35):
        p = (e.verts[0].co + e.verts[1].co) / 2
        for sp, u in SOCK:
            if abs((np.array(p) - sp) @ u) < 0.06 and abs((np.array(p) - sp) @ np.array([-u[1], u[0], 0])) < 1.0 and -0.05 < p.z < 2.3:
                for v in e.verts:
                    rimv[nM + v.index] = True
bm.free()
ringv = np.zeros(len(VCO), bool)                             # the opening itself: exact in every LOD
for di, (sp, u) in enumerate(SOCK):
    t_, l_, z_ = tl[di]
    A = np.stack([(RC[di] - sp) @ np.array([-u[1], u[0], 0]), RC[di][:, 2]], 1); B = np.roll(A, -1, 0); ab = B - A
    c_ = np.flatnonzero((np.abs(t_) < 0.02) & (np.abs(l_) < 1.0) & (np.arange(len(VCO)) >= nM))
    q_ = np.stack([l_[c_], z_[c_]], 1)
    k_ = np.clip(((q_[:, None] - A) * ab).sum(2) / np.maximum((ab ** 2).sum(1), 1e-9), 0, 1)
    ds = np.sqrt((((A + ab * k_[..., None]) - q_[:, None]) ** 2).sum(2).min(1))
    ringv[c_[ds < 0.045]] = True                              # with the first edge loop outside the profile
    rimv[c_[ds < 0.05]] = True
REP['ring_vertices'] = [int(ringv.sum()), int(rimv.sum())]
log('locked: opening %d vertices in every LOD, joint rims %d down to LOD2' % tuple(REP['ring_vertices']))
prev = LODS[0]
vis_n = {}
for li, fr in enumerate(LOD_FR, 1):
    Fp, Kp, Mp, Jp = prev
    used = np.unique(np.array(Fp))
    remap = -np.ones(len(VCO), int); remap[used] = np.arange(len(used))
    lk = rimv[used] & (li < 3)
    lk = lk | ringv[used]
    fw = np.array([0.12 if j else 1.0 for j in Jp])
    m = rq_qem.Mesh(VCO[used], remap[np.array(Fp)], Kp, lk, fw)
    n = m.run(int((T0_ - len(H_F)) * fr), log, flip=0.25 if li < 3 else 0.1, qual=0.10 if li < 3 else 0.05)
    ids, Fn, Kn = m.out()
    prev = ([tuple(int(used[v]) for v in f) for f in Fn], Kn, [Mp[i] for i in ids], [Jp[i] for i in ids])
    LODS.append(prev)

# normals of the surface's vertices: the dense surface's own (every LOD the same, the bake is relative to them)
VN = np.zeros((len(VCO), 3))
dkd = None
used = np.unique(np.concatenate([np.array(L[0]).ravel() for L in LODS]))
for v in used:
    if v < nM:
        loc, nr, fi, _ = D_BVH.find_nearest(Vector(VCO[v]))
        a, b, c = D_F[fi]
        A, B, C_ = D_CO[a], D_CO[b], D_CO[c]
        v0, v1, v2 = B - A, C_ - A, np.array(loc) - A
        d00, d01, d11, d20, d21 = v0 @ v0, v0 @ v1, v1 @ v1, v2 @ v0, v2 @ v1
        den = d00 * d11 - d01 * d01
        wb, wc = ((d11 * d20 - d01 * d21) / den, (d00 * d21 - d01 * d20) / den) if den > 1e-15 else (0, 0)
        VN[v] = D_N[a] * (1 - wb - wc) + D_N[b] * wb + D_N[c] * wc
for di, r in enumerate(RINGS):                               # strip side of the kit ring: normals square to the profile
    sp, u = SOCK[di]
    for i in r:
        ns = [K_N[f, k] for f in _vf.get(i, []) for k in range(3) if K_F[f, k] == i and abs(K_N[f, k] @ u) < 0.7]
        VN[nM + i] = np.mean(ns, 0) if ns else (0, 0, 1)
VN /= np.maximum(np.linalg.norm(VN, axis=1), 1e-9)[:, None]
CORNER = 0.996


def make_object(name, L, hull=True):
    Fk, Kk, Mk, Jk = L
    F_ = [tuple(f) for f in Fk]
    P = VCO
    n0 = len(F_)
    if hull:
        P = np.concatenate([VCO, H_CO])
        F_ += [tuple(int(x) + len(VCO) for x in f) for f in H_F]
    used = np.unique(np.array(F_)); rm = -np.ones(len(P), int); rm[used] = np.arange(len(used))
    me = bpy.data.meshes.new(name)
    me.from_pydata(P[used].tolist(), [], rm[np.array(F_)].tolist())
    for mn_ in MATN:
        mt_ = bpy.data.materials.get(mn_) or bpy.data.materials.new(mn_)
        me.materials.append(mt_)
    u1 = np.zeros((len(F_), 3, 2)); u2 = np.full((len(F_), 3, 2), CORNER); nr = np.zeros((len(F_), 3, 3)); mi = np.full(len(F_), M_E)
    for i, (f, k) in enumerate(zip(Fk, Kk)):
        mi[i] = Mk[i]
        if len(k[0]) == 1 if isinstance(k[0], tuple) else True:
            c = k[0]
            p = uv_plane(c, VCO[list(f)])
            u1[i] = (p + OFFU[c]) / 32.0
            u2[i] = p * AT[c, 0] + AT[c, 1:]
            nr[i] = VN[list(f)]
        else:
            for j in range(3):
                u1[i, j], nr[i, j] = KUV[k[j]]
    if hull:
        for i, f in enumerate(H_F):
            p = H_CO[f]; nn = np.cross(p[1] - p[0], p[2] - p[0]); nn /= max(np.linalg.norm(nn), 1e-12)
            nr[n0 + i] = nn
            a = int(np.abs(nn).argmax()); u1[n0 + i] = np.delete(p, a, 1) / 32.0
    me.polygons.foreach_set('material_index', mi)
    for nm, a in (('Float2', u1), ('Atlas', u2)):
        l_ = me.uv_layers.new(name=nm); l_.data.foreach_set('uv', a.astype(np.float32).ravel())
    me.uv_layers[0].active_render = True
    me.uv_layers.active = me.uv_layers[0]
    me.polygons.foreach_set('use_smooth', np.ones(len(F_), bool))
    me.update()
    me.normals_split_custom_set(nr.reshape(-1, 3).tolist())
    o = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(o)
    return o


bpy.ops.wm.read_factory_settings(use_empty=True)
objs = [make_object('%s_LOD%d' % (ROOM, i), L, hull=i < 3) for i, L in enumerate(LODS)]
utm = objs[0].copy(); utm.data = objs[0].data.copy(); utm.name = 'UTM_' + ROOM; utm.data.name = utm.name
bpy.context.scene.collection.objects.link(utm)


def stat(o):
    r = {}
    for p in o.data.polygons:
        n = MATN[p.material_index]; r[n] = r.get(n, 0) + 1
    return dict(tris=len(o.data.polygons), **r)


REP['after'] = {o.name: stat(o) for o in objs + [utm]}
log('after', json.dumps(REP['after']))
devs = {}
for o in objs[1:]:
    tr = BVHTree.FromPolygons([v.co.copy() for v in o.data.vertices], [tuple(p.vertices) for p in o.data.polygons])
    d = np.array([tr.find_nearest(Vector(p))[3] for p in D_CO[::9]]) * 1000
    devs[o.name] = [round(float(x), 1) for x in (d.mean(), np.percentile(d, 99), d.max())]
REP['lod_deviation_mm_mean_p99_max'] = devs
tr = BVHTree.FromPolygons([v.co.copy() for v in objs[0].data.vertices], [tuple(p.vertices) for p in objs[0].data.polygons])
d = np.array([tr.find_nearest(Vector(p))[3] for p in D_CO[::9]]) * 1000
REP['lod0_vs_dense_mm_mean_p99_max'] = [round(float(x), 1) for x in (d.mean(), np.percentile(d, 99), d.max())]
if len(ANCH):
    da = np.array([OLD_BVH.find_nearest(Vector(p))[3] for p in ANCH]); db = np.array([tr.find_nearest(Vector(p))[3] for p in ANCH])
    REP['brackets_wall_distance_change_mm'] = dict(mean=round(float(np.abs(da - db).mean() * 1000), 1), max=round(float(np.abs(da - db).max() * 1000), 1))
    log('brackets', REP['brackets_wall_distance_change_mm'])
log('deviation', devs, REP['lod0_vs_dense_mm_mean_p99_max'])

emp = []
for n, mw in EMP:
    e = bpy.data.objects.new(n, None); bpy.context.scene.collection.objects.link(e)
    from mathutils import Matrix
    e.matrix_world = Matrix(mw); emp.append(e)
for o in bpy.context.scene.objects:
    o.select_set(True)
bpy.context.view_layer.objects.active = objs[0]
path = os.path.join(OUT, ROOM + '.fbx')
bpy.ops.export_scene.fbx(filepath=path, use_selection=True, object_types={'MESH', 'EMPTY'}, use_mesh_modifiers=True,
                         mesh_smooth_type='EDGE', add_leaf_bones=False, bake_anim=False, path_mode='AUTO')
log('exported', path)

# ------------------------------------------------------------------------------------------------ 5 high poly and bake
if E('RQ_BAKE', '1') == '1':
    def subdivide(P, F, A):
        """midpoint subdivision with attributes; the midpoints follow the vertex normals a little (no facets)"""
        e = np.sort(np.concatenate([F[:, [0, 1]], F[:, [1, 2]], F[:, [2, 0]]]), axis=1)
        ue, inv = np.unique(e, axis=0, return_inverse=True)
        inv = inv.reshape(3, -1)
        n = A['n']
        a, b = P[ue[:, 0]], P[ue[:, 1]]
        na, nb_ = n[ue[:, 0]], n[ue[:, 1]]
        mid = (a + b) / 2 + 0.125 * (((b - a) * na).sum(1)[:, None] * na - ((b - a) * nb_).sum(1)[:, None] * nb_) * -1
        P2 = np.concatenate([P, mid])
        A2 = {k: np.concatenate([v, (v[ue[:, 0]] + v[ue[:, 1]]) / 2]) for k, v in A.items()}
        A2['n'] /= np.maximum(np.linalg.norm(A2['n'], axis=1), 1e-9)[:, None]
        m0, m1, m2 = inv + len(P)
        F2 = np.concatenate([np.stack([F[:, 0], m0, m2], 1), np.stack([m0, F[:, 1], m1], 1), np.stack([m2, m1, F[:, 2]], 1), np.stack([m0, m1, m2], 1)])
        return P2, F2, A2

    vv = [Vector(p) for p in D_CO]
    nn_ = [Vector(n) for n in D_N]
    A = dict(n=D_N.copy(), keep=ss(0.36, 0.75, np.min([-t + 2 * ss(1.2, 1.9, np.abs(l)) for t, l, z in door_tl(D_CO)], 0)),
             plaster=np.array([R['plaster'](p) for p in vv]), slump=np.array([R['slump'](p) for p in vv]),
             worn=np.array([R['worn'](p) for p in vv]), soot=np.array([R['soot'](p, n) for p, n in zip(vv, nn_)]), protect=PR)
    # doorway edges are rubbed smooth by shoulders and hands: 0..1
    A['rub'] = np.max([ss(1.9, 1.2, -t) * ss(1.7, 1.1, np.abs(l)) for t, l, z in door_tl(D_CO)], 0)
    # curvature (concave > 0): dirt gathers in the hollows, edges are worn
    lap = smooth_attr(D_CO, D_F, 6, ED) - D_CO
    A['curv'] = smooth_attr((lap * D_N).sum(1), D_F, 2, ED)
    P, F_ = D_CO, D_F
    for _ in range(SUBDIV):
        P, F_, A = subdivide(P, F_, A)
    log('high poly %d faces, carving' % len(F_))
    hh, mask = clay_detail(P.astype(np.float32), A['n'].astype(np.float32), {k: v.astype(np.float32) for k, v in A.items()}, S)
    hh = hh * A['keep'] * FINE
    REP['detail'] = dict(rms_mm=round(float(hh.std() * 1000), 1), deepest_mm=round(float(hh.min() * 1000), 1), highest_mm=round(float(hh.max() * 1000), 1))
    log('detail', REP['detail'])
    P = P + A['n'] * hh[:, None]
    mask *= A['keep'][:, None]
    hm = bpy.data.meshes.new('HP')
    hm.vertices.add(len(P)); hm.vertices.foreach_set('co', P.astype(np.float32).ravel())
    hm.loops.add(len(F_) * 3); hm.loops.foreach_set('vertex_index', F_.astype(np.int32).ravel())
    hm.polygons.add(len(F_)); hm.polygons.foreach_set('loop_start', np.arange(0, len(F_) * 3, 3, dtype=np.int32))
    hm.update(calc_edges=True)
    hm.polygons.foreach_set('use_smooth', np.ones(len(F_), bool))
    ca = hm.color_attributes.new('RQ', 'FLOAT_COLOR', 'POINT')
    ca.data.foreach_set('color', np.concatenate([mask, np.ones((len(mask), 1))], 1).astype(np.float32).ravel())
    hp = bpy.data.objects.new('HP', hm); bpy.context.scene.collection.objects.link(hp)
    sc = bpy.context.scene
    sc.render.engine = 'CYCLES'
    pr = bpy.context.preferences.addons['cycles'].preferences
    try:
        pr.compute_device_type = 'HIP'; pr.get_devices()
        for d_ in pr.devices:
            d_.use = d_.type == 'HIP'
        sc.cycles.device = 'GPU'
    except Exception as ex:
        log('CPU bake', ex)

    def nodes(kind):
        m = bpy.data.materials.new('b_' + kind); m.use_nodes = True; nt = m.node_tree
        out = next(n for n in nt.nodes if n.type == 'OUTPUT_MATERIAL')
        em = nt.nodes.new('ShaderNodeEmission')
        if kind == 'ao':
            x = nt.nodes.new('ShaderNodeAmbientOcclusion'); x.samples = 16; x.only_local = True; x.inputs['Distance'].default_value = 0.16
            nt.links.new(x.outputs['AO'], em.inputs['Color'])
        else:
            x = nt.nodes.new('ShaderNodeAttribute'); x.attribute_name = 'RQ'; nt.links.new(x.outputs['Color'], em.inputs['Color'])
        nt.links.new(em.outputs[0], out.inputs['Surface'])
        return m
    # bake target: LOD0's own surface faces only
    tg = objs[0].copy(); tg.data = objs[0].data.copy(); sc.collection.objects.link(tg)
    b_ = bmesh.new(); b_.from_mesh(tg.data); b_.faces.ensure_lookup_table()

    def bake(kind, res, fill, hmat, **kw):
        m = bpy.data.materials.new('t'); m.use_nodes = True
        tx = m.node_tree.nodes.new('ShaderNodeTexImage')
        im = bpy.data.images.new('t', res, res, alpha=True, float_buffer=True); im.colorspace_settings.name = 'Non-Color'
        im.pixels.foreach_set(np.tile(np.array(fill, np.float32), res * res))
        tx.image = im; m.node_tree.nodes.active = tx
        for i in range(len(tg.data.materials)):
            tg.data.materials[i] = m
        tg.data.uv_layers.active = tg.data.uv_layers['Atlas']; tg.data.uv_layers['Atlas'].active_render = True
        hp.data.materials.clear()
        if hmat:
            hp.data.materials.append(hmat)
        for o in sc.objects:
            o.select_set(o in (hp, tg)); o.hide_render = o not in (hp, tg)
        bpy.context.view_layer.objects.active = tg
        bpy.ops.object.bake(type=kind, use_selected_to_active=True, use_clear=False, margin=int(res / 128), margin_type='EXTEND',
                            cage_extrusion=0.09, max_ray_distance=0.2, **kw)
        a = np.empty(res * res * 4, np.float32); im.pixels.foreach_get(a); bpy.data.images.remove(im)
        return a.reshape(res, res, 4)
    # the joint parts and the outer skin (all on the corner texel) must not write into the map
    dead = [f for f in b_.faces if all((l[b_.loops.layers.uv['Atlas']].uv - Vector((CORNER, CORNER))).length < 1e-4 for l in f.loops)]
    b_.free()
    nd = len(dead)
    sc.cycles.samples = 16
    nm = bake('NORMAL', NMO_RES, (0.5, 0.5, 1, 1), None, normal_space='TANGENT', normal_r='POS_X', normal_g='NEG_Y', normal_b='POS_Z')
    x, y = nm[..., 0] * 2 - 1, nm[..., 1] * 2 - 1
    rad = np.hypot(x, y); k = np.minimum(1, 0.88 / np.maximum(rad, 1e-6))
    nmo = np.zeros((NMO_RES, NMO_RES, 4), np.float32)
    nmo[..., 0], nmo[..., 1] = 0.5 + 0.5 * x * k, 0.5 + 0.5 * y * k
    sc.cycles.samples = 24
    ao = bake('EMIT', NMO_RES, (1, 1, 1, 1), nodes('ao'))
    nmo[..., 3] = 0.25 + 0.75 * np.clip(ao[..., 0], 0, 1) ** 1.4
    sc.cycles.samples = 4
    ms = bake('EMIT', MASK_RES, (0, 0, 0, 1), nodes('mask'))
    c_ = int(NMO_RES * (1 - 0.0085)); nmo[c_:, c_:] = (0.5, 0.5, 0, 1)
    c_ = int(MASK_RES * (1 - 0.0085)); ms[c_:, c_:, :3] = 0
    us = nm[..., 2] < 0.99999
    REP['bake'] = dict(nmo=NMO_RES, mask=MASK_RES, tilt_mean_deg=round(float(np.degrees(np.arcsin(np.clip(rad[us], 0, 1))).mean()), 1),
                       tilt_p95_deg=round(float(np.degrees(np.arcsin(np.clip(np.percentile(rad[us], 95), 0, 1)))), 1),
                       ao_mean=round(float(nmo[..., 3][us].mean()), 3), mask_mean=[round(float(ms[..., i].mean()), 3) for i in range(3)], faces_on_corner=nd)
    log('bake', REP['bake'])

    def save(arr, path, alpha):
        h_, w_ = arr.shape[:2]
        q_ = np.ones((h_, w_, 4), np.float32); q_[..., :arr.shape[2]] = np.round(np.clip(arr, 0, 1) * 255) / 255
        im = bpy.data.images.new('s', w_, h_, alpha=alpha); im.colorspace_settings.name = 'Non-Color'
        if alpha:
            im.alpha_mode = 'CHANNEL_PACKED'
        im.pixels.foreach_set(q_.ravel())
        sc.view_settings.view_transform = 'Standard'
        s = sc.render.image_settings; s.file_format = 'TIFF'; s.color_mode = 'RGBA' if alpha else 'RGB'; s.color_depth = '8'; s.tiff_codec = 'LZW'
        im.save_render(path, scene=sc)
    save(nmo, os.path.join(OUT, ROOM + '_NMO.tif'), True)
    save(ms[..., :3], os.path.join(OUT, ROOM + '_MASK.tif'), False)
REP['seconds'] = round(time.time() - T0)
json.dump(REP, open(os.path.join(OUT, ROOM + '_report.json'), 'w'), indent=1)
log('DONE')

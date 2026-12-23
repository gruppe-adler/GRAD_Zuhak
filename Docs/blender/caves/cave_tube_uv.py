"""cave_tube_uv.py - seam-free UV1 (tiling layers) for a tube-shaped cave piece: mouthpieces and links (2026-12-21).
  blender --factory-startup -b --python-exit-code 1 --python cave_tube_uv.py -- <baked fbx> <full resolution fbx> <out fbx> <out json>
Why: the box projection used before flips at every change of wall direction; on the coarse reduced meshes that shows as long hard seams.
Here the whole visible surface (passage, lip, outer collar) is unwrapped conformally onto a cylinder:
  u is harmonic: 0 at the tunnel ring, 1 at the far flat end of the rock block (hidden), no flux elsewhere
  v is its conjugate (the angle round the passage); it goes up by exactly one period per turn
Both are divided by that period, so a square of texture stays square and one turn is exactly 1.0. Flares and the lip only make the texture larger.
The emat of the piece then uses WHOLE tiling numbers (json "tiles", one per layer), so the wrap repeats exactly and there is no seam.
Only the layer 'UVMap' changes; the atlas UVs (normal map, mask) stay."""
import heapq, json, math, sys
import bmesh
import bpy
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree

ARGS = sys.argv[sys.argv.index('--') + 1:]
SRC, HIGH, OUT, OUTJ = ARGS[:4]
LINK = len(ARGS) > 4 and ARGS[4] == 'link'      # two open ends into caves instead of a kit ring and a flat block end
TILE_M = dict(TT_1=5.87, TT_2=5.03, TT_3=2.51, TT_4=7.04)       # metres per repeat of the shells' four layers: chalk, flowstone, dripstone, sediment


def load(path):
    bpy.ops.import_scene.fbx(filepath=path)
    bpy.context.view_layer.update()


# ------------------------------------------------------------------------------------------------ the full resolution mesh
bpy.ops.wm.read_factory_settings(use_empty=True)
load(HIGH)
ho = next(o for o in bpy.data.objects if o.type == 'MESH')
M = ho.matrix_world
HV = np.array([M @ v.co for v in ho.data.vertices])
assert all(len(p.vertices) == 3 for p in ho.data.polygons)
HT = np.array([p.vertices[:] for p in ho.data.polygons])
NV, NF = len(HV), len(HT)
htree = BVHTree.FromPolygons([Vector(v) for v in HV], HT.tolist())
ymax = HV[:, 1].max()

if LINK:
    # a link is a thick tube with a lip at both ends: the unwrap starts and ends on a band of its hidden outer skin, halfway along
    mine = list(bpy.data.objects)
    load(SRC)
    socks = []
    for o in [o for o in bpy.data.objects if o not in mine]:
        if o.type == 'EMPTY' and o.name.startswith('socket_'):
            socks.append((np.array(o.matrix_world.translation) - (0, 0, 1), np.array((o.matrix_world.to_3x3() @ Vector((0, 1, 0))).normalized())))
    for o in [o for o in bpy.data.objects if o not in mine]:
        bpy.data.objects.remove(o)
    assert len(socks) == 2, 'a link has two sockets, found %d' % len(socks)
    fc = HV[HT].mean(axis=1)
    mid = 0.5 * (socks[0][0] + socks[1][0]) + (0, 0, 1.2)
    ax = socks[0][1] - socks[1][1]                                # from A towards B
    ax /= np.linalg.norm(ax)
    side = np.cross(ax, (0, 0, 1))
    side /= np.linalg.norm(side)
    up = np.cross(side, ax)
    angs = np.linspace(0, 2 * math.pi, 64, endpoint=False)
    c = mid.copy()
    for _ in range(3):                                           # middle of the passage cross-section halfway along
        hits = [htree.ray_cast(Vector(c), Vector(math.sin(q) * side - math.cos(q) * up), 25.0)[0] for q in angs]
        P = np.array([((np.array(h) - c) @ side, (np.array(h) - c) @ up) for h in hits if h is not None])
        off_ = 0.5 * (P.min(axis=0) + P.max(axis=0))
        c = c + off_[0] * side + off_[1] * up
    s_along = (fc - mid) @ ax
    slab = np.where(np.abs(s_along) < 0.3)[0]
    band = np.zeros(len(HT), bool)
    for f in slab:                                               # outer skin = farther from the middle than the passage wall in that direction
        o_ = c + float((fc[f] - c) @ ax) * ax
        d_ = fc[f] - o_
        r_ = np.linalg.norm(d_)
        hit = htree.ray_cast(Vector(o_), Vector(d_ / r_), 40.0)
        band[f] = hit[0] is not None and r_ > hit[3] + 0.5
    assert band.sum() > 50, 'no outer skin halfway along (%d faces)' % band.sum()
    outer = band
    kept = np.zeros(NV, bool)
    kept[HT[~band]] = True
    edge_v = np.zeros(NV, bool)
    edge_v[HT[band]] = True
    edge_v &= kept
    end_a = edge_v & ((HV - mid) @ ax < 0)
    end_b = edge_v & ((HV - mid) @ ax >= 0)
    on_outer = np.zeros(NV, bool)
    on_outer[HT[outer]] = True
    ring_c, ring_r = c, float(np.hypot(P[:, 0] - off_[0], P[:, 1] - off_[1]).max())
    HT = HT[~band]
    NF = len(HT)
    htree = BVHTree.FromPolygons([Vector(v) for v in HV], HT.tolist())
    used = np.zeros(NV, bool)
    used[HT] = True
    assert end_a.sum() > 10 and end_b.sum() > 10, 'the outer band has no two rims (%d / %d)' % (end_a.sum(), end_b.sum())
    print('TUBE link: band of %d outer faces left out, rims %d / %d' % (band.sum(), end_a.sum(), end_b.sum()))
else:
    # the two ends of the unwrap. Ring centre = middle of the passage cross-section just inside the tunnel end
    mine = list(bpy.data.objects)                                # start inside the ring: half a metre over the ring floor (socket B)
    load(SRC)
    sb = next(o for o in bpy.data.objects if o not in mine and o.name.startswith('socket_B')).matrix_world.translation
    c = np.array([sb.x, sb.z - 1.0 + 0.5])
    for o in [o for o in bpy.data.objects if o not in mine]:
        bpy.data.objects.remove(o)
    for _ in range(3):
        hits = [htree.ray_cast(Vector((c[0], ymax - 0.45, c[1])), Vector((math.sin(a), 0, -math.cos(a))), 25.0) for a in np.linspace(0, 2 * math.pi, 64, endpoint=False)]
        P = np.array([(h[0].x, h[0].z) for h in hits if h[0] is not None])
        c = 0.5 * (P.min(axis=0) + P.max(axis=0))
    r_hole = float(np.hypot(P[:, 0] - c[0], P[:, 1] - c[1]).max())
    rr = np.hypot(HV[:, 0] - c[0], HV[:, 2] - c[1])
    on_end = HV[:, 1] > ymax - 0.3                                   # the opening's edge sits about 0.1 m behind the flat end of the rock block
    end_a = on_end & (rr <= r_hole + 0.1)                            # the passage wall at the ring
    end_b = on_end & (rr > r_hole + 0.35)                            # the rest of the block's end, buried
    assert end_a.sum() > 20 and end_b.sum() > 20, 'ring or block end not found (%d / %d)' % (end_a.sum(), end_b.sum())
    print('TUBE ring centre %.2f %.2f radius %.2f, %d ring / %d end vertices' % (c[0], c[1], r_hole, end_a.sum(), end_b.sum()))
    # the flat end of the block itself is left out of the unwrap: it is a second, very short way from the ring to the far end
    HT = HT[~on_end[HT].all(axis=1)]
    NF = len(HT)
    htree = BVHTree.FromPolygons([Vector(v) for v in HV], HT.tolist())
    used = np.zeros(NV, bool)
    used[HT] = True
    end_a &= used
    end_b &= used
    assert end_a.sum() > 20 and end_b.sum() > 20, 'the unwrap has no ring or no far end (%d / %d)' % (end_a.sum(), end_b.sum())
E_ = len(np.unique(np.sort(np.concatenate([HT[:, [0, 1]], HT[:, [1, 2]], HT[:, [2, 0]]]), axis=1), axis=0))
print('TUBE euler number %d (0 = a simple thick tube)' % (len(np.unique(HT)) - E_ + NF))

# cotangent Laplacian
p0, p1, p2 = HV[HT[:, 0]], HV[HT[:, 1]], HV[HT[:, 2]]
nrm = np.cross(p1 - p0, p2 - p0)
dbl = np.maximum(np.linalg.norm(nrm, axis=1), 1e-12)             # twice the area
n_ = nrm / dbl[:, None]
I, J, W = [], [], []
WF = []                                                          # per corner k: weight of the opposite edge
for k in range(3):
    a, b, o = HT[:, (k + 1) % 3], HT[:, (k + 2) % 3], HT[:, k]
    e1, e2 = HV[a] - HV[o], HV[b] - HV[o]
    cot = np.clip((e1 * e2).sum(axis=1) / dbl, -1000.0, 1000.0)          # exact weights: altering them makes the angle unsolvable on sliver triangles
    I += [a, b]
    J += [b, a]
    W += [0.5 * cot, 0.5 * cot]
    WF.append(0.5 * cot)
I, J, W = np.concatenate(I), np.concatenate(J), np.concatenate(W)
diag = np.bincount(I, weights=W, minlength=NV)


def lap(x):
    return diag * x - np.bincount(I, weights=W * x[J], minlength=NV)


def bicgstab(rhs, fixed, x, tol, iters):
    """same system, for the meshes whose slivers (negative weights) make conjugate gradient blow up"""
    free = ~fixed
    A = lambda p: np.where(free, lap(p), 0.0)
    r = np.where(free, rhs - lap(x), 0.0)
    r_hat, p, v = r.copy(), np.zeros(NV), np.zeros(NV)
    rho = al = om = 1.0
    r0 = math.sqrt(r @ r) or 1.0
    inv = 1.0 / np.maximum(diag, 1e-12)
    for it in range(iters):
        rho_new = r_hat @ r
        if abs(rho_new) < 1e-30 or abs(om) < 1e-30:              # breakdown: start again from here
            r_hat, p, v = r.copy(), np.zeros(NV), np.zeros(NV)
            rho = al = om = 1.0
            rho_new = r_hat @ r
        p = r + (rho_new / rho) * (al / om) * (p - om * v)
        rho = rho_new
        y = inv * p
        v = A(y)
        al = rho / (r_hat @ v)
        h = r - al * v
        z = inv * h
        t = A(z)
        om = (t @ h) / max(t @ t, 1e-30)
        x += al * y + om * z
        r = h - om * t
        if math.sqrt(r @ r) < tol * r0:
            break
    print('TUBE solved in %d steps (bicgstab), residual %.1e' % (it, math.sqrt(r @ r) / r0))
    assert np.isfinite(x).all(), 'the solver did not converge'
    return x


def solve(rhs, fixed, x, tol=1e-7, iters=20000):
    """Jacobi preconditioned conjugate gradient for L x = rhs on the free vertices"""
    start = x.copy()
    free = ~fixed
    r = np.where(free, rhs - lap(x), 0.0)
    z = r / np.maximum(diag, 1e-12)
    d = z.copy()
    rz = r @ z
    r0 = math.sqrt(r @ r) or 1.0
    for it in range(iters):
        q = np.where(free, lap(d), 0.0)
        al = rz / max(d @ q, 1e-30)
        x += al * d
        r -= al * q
        if math.sqrt(r @ r) < tol * r0:
            break
        z = r / np.maximum(diag, 1e-12)
        rz_new = r @ z
        d = z + (rz_new / rz) * d
        rz = rz_new
    if not np.isfinite(x).all():
        return bicgstab(rhs, fixed, start, tol, iters)
    print('TUBE solved in %d steps' % it)
    return x


u = solve(np.zeros(NV), end_a | end_b | ~used, np.where(end_b, 1.0, np.where(end_a, 0.0, 0.5)))
period = float(u @ lap(u))                                       # flux of grad u = what v gains in one turn

# gradients of the three hat functions per face
grad_phi = np.stack([np.cross(n_, HV[HT[:, (k + 2) % 3]] - HV[HT[:, (k + 1) % 3]]) / dbl[:, None] for k in range(3)], axis=1)     # (NF, 3, 3)
grad_u = (grad_phi * u[HT][:, :, None]).sum(axis=1)
target = np.cross(n_, grad_u)                                    # grad v = grad u turned by 90 degrees

# cut line from the ring to the block end: v jumps by one period across it
adj = [[] for _ in range(NV)]
for a, b in zip(I, J):
    adj[a].append(int(b))
prev = np.full(NV, -1)
dist = np.full(NV, np.inf)
heap = [(0.0, int(i)) for i in np.where(end_a)[0]]
for _, i in heap:
    dist[i] = 0.0
heapq.heapify(heap)
goal = -1
while heap:
    d, i = heapq.heappop(heap)
    if d > dist[i]:
        continue
    if end_b[i]:
        goal = i
        break
    for j in adj[i]:
        nd = d + float(np.linalg.norm(HV[i] - HV[j]))
        if nd < dist[j]:
            dist[j], prev[j] = nd, i
            heapq.heappush(heap, (nd, j))
path = [goal]
while prev[path[-1]] >= 0:
    path.append(int(prev[path[-1]]))
path = path[::-1]
on_cut = np.zeros(NV, bool)
on_cut[path] = True
cut_edges = {(min(a, b), max(a, b)) for a, b in zip(path, path[1:])}
faces_of_vert = [[] for _ in range(NV)]
face_of_edge = {}
directed = {}
for f, t in enumerate(HT):
    for k in range(3):
        a, b = int(t[k]), int(t[(k + 1) % 3])
        faces_of_vert[a].append(f)
        face_of_edge.setdefault((min(a, b), max(a, b)), []).append(f)
        directed[(a, b)] = f
touch = set(f for v in path for f in faces_of_vert[v])           # faces at the cut; flood those on its left side
left = set(directed[(a, b)] for a, b in zip(path, path[1:]) if (a, b) in directed)
right = set(directed[(b, a)] for a, b in zip(path, path[1:]) if (b, a) in directed)
stack = list(left)
while stack:
    f = stack.pop()
    t = [int(v) for v in HT[f]]
    for k in range(3):
        key = (min(t[k], t[(k + 1) % 3]), max(t[k], t[(k + 1) % 3]))
        if key in cut_edges or not (on_cut[key[0]] or on_cut[key[1]]):
            continue
        for g in face_of_edge[key]:
            if g != f and g in touch and g not in left and g not in right:
                left.add(g)
                stack.append(g)
is_left = np.zeros(NF, bool)
is_left[list(left)] = True
jump = (is_left[:, None] & on_cut[HT]).astype(float)              # (NF, 3): corners that carry one period more

best = None
area = dbl / 2
for sign in (1.0, -1.0):
    off = sign * period * jump
    rhs = np.zeros(NV)                                           # least squares over the edges with the same weights as L: v_b - v_a = wanted - jump
    for k in range(3):
        ia, ib = HT[:, (k + 1) % 3], HT[:, (k + 2) % 3]
        w_ = WF[k]
        d_ = (target * (HV[ib] - HV[ia])).sum(axis=1) - (off[:, (k + 2) % 3] - off[:, (k + 1) % 3])
        rhs += np.bincount(ib, weights=w_ * d_, minlength=NV) - np.bincount(ia, weights=w_ * d_, minlength=NV)
    pin = ~used
    pin[path[0]] = True
    v = solve(rhs, pin, np.zeros(NV), tol=1e-6)
    corner = v[HT] + off
    gv = (grad_phi * corner[:, :, None]).sum(axis=1)
    free_f = np.ones(NF, bool)
    miss = np.linalg.norm(gv - target, axis=1) > 0.5 * np.linalg.norm(target, axis=1)
    err = float(area[free_f & miss].sum() / area[free_f].sum())      # share of the surface where the angle is far off (small handles stay local)
    print('TUBE sign %+d: far off on %.1f %% of the surface' % (sign, 100 * err))
    if best is None or err < best[0]:
        best = (err, corner, gv)
err, corner_v, gv = best
assert err < 0.2, 'the angle does not fit on %.0f %% of the surface' % (100 * err)
HUV_u = u[HT] / period
HUV_v = corner_v / period
turn_m = 1.0 / np.maximum(np.linalg.norm(gv, axis=1) / period, 1e-9)      # metres of surface per turn
cen_f = HV[HT].mean(axis=1)
if LINK:
    # a link is narrow in the middle and wide in the two rooms: size the texture on the whole passage, weighted by area (geometric mean)
    fn_all = np.cross(HV[HT[:, 1]] - HV[HT[:, 0]], HV[HT[:, 2]] - HV[HT[:, 0]])
    fn_all /= np.maximum(np.linalg.norm(fn_all, axis=1, keepdims=True), 1e-12)
    sel = np.array([htree.ray_cast(Vector(p_ + n2 * 0.01), Vector(n2), 40.0)[0] is not None for p_, n2 in zip(cen_f, fn_all)])
    C_REF = float(np.exp((area[sel] * np.log(turn_m[sel])).sum() / area[sel].sum()))
else:
    sel = (cen_f[:, 1] > ymax - 8.0) & (np.hypot(cen_f[:, 0] - c[0], cen_f[:, 2] - c[1]) < r_hole + 1.2)
    C_REF = float(np.median(turn_m[sel]))
tiles = {k: max(1, min((math.floor(C_REF / v_), math.ceil(C_REF / v_)), key=lambda n: abs(math.log(max(n, 1) * v_ / C_REF)))) for k, v_ in TILE_M.items()}
print('TUBE one turn = %.1f m of surface (typical in the passage), tiles per turn %s' % (C_REF, list(tiles.values())))


def uv_of(p):
    """(u, v) of one point"""
    hit = htree.find_nearest(p)
    f = hit[2]
    a, b, c_ = HV[HT[f]]
    q = np.array(hit[0])
    n = np.cross(b - a, c_ - a)
    den = float(n @ n) or 1.0
    w1 = float(np.cross(q - a, c_ - a) @ n) / den
    w2 = float(np.cross(b - a, q - a) @ n) / den
    w = np.array([1 - w1 - w2, w1, w2])
    return float(w @ HUV_u[f]), float(w @ HUV_v[f]) % 1.0


# ------------------------------------------------------------------------------------------------ the engine model
for o in list(bpy.data.objects):
    bpy.data.objects.remove(o)
load(SRC)
report = dict(turn_m=round(C_REF, 2), tiles=tiles, angle_error=round(err, 4))
for o in bpy.data.objects:
    if o.type != 'MESH' or o.name.startswith('UTM_'):
        continue
    me = o.data
    bm = bmesh.new()                                             # a triangle hanging by a corner (left by the reduction) goes
    bm.from_mesh(me)
    loose = [f for f in bm.faces if all(e.is_boundary for e in f.edges)]
    if loose:
        bmesh.ops.delete(bm, geom=loose, context='FACES')
        bm.to_mesh(me)
        print('TUBE %s: %d loose triangle(s) removed' % (o.name, len(loose)))
    bm.free()
    assert [l.name for l in me.uv_layers][0] == 'UVMap'
    Mw = o.matrix_world
    VU = [uv_of(Mw @ v.co) for v in me.vertices]
    lay = me.uv_layers['UVMap'].data
    for p in me.polygons:
        vals = [VU[me.loops[li].vertex_index] for li in p.loop_indices]
        vs = [v_ for _, v_ in vals]
        wraps = max(vs) - min(vs) > 0.5
        for li, (u_, v_) in zip(p.loop_indices, vals):
            lay[li].uv = (u_, v_ + 1.0 if wraps and v_ < 0.5 else v_)
    me.update()
    # how much a square of texture is stretched on the surface
    ar_, an_, inner = [], [], []
    tree = BVHTree.FromPolygons([v.co.copy() for v in me.vertices], [tuple(p.vertices) for p in me.polygons])
    for p in me.polygons:
        li = list(p.loop_indices)
        a, b, cc = [Mw @ me.vertices[me.loops[i].vertex_index].co for i in li]
        ua, ub, uc = [np.array(lay[i].uv) for i in li]
        e1, e2 = b - a, cc - a
        x1 = e1.length
        if x1 < 1e-6 or p.area < 1e-8:
            continue
        t1 = e1 / x1
        x2 = e2.dot(t1)
        y2 = (e2 - t1 * x2).length
        if y2 < 1e-6:
            continue
        Jm = np.column_stack([(ub - ua) / x1, ((uc - ua) - (ub - ua) / x1 * x2) / y2])
        sv = np.linalg.svd(Jm, compute_uv=False)
        ar_.append(p.area)
        an_.append(sv[0] / max(sv[1], 1e-9))
        inner.append(tree.ray_cast(p.center + p.normal * 0.002, p.normal, 40)[0] is not None)      # faces the passage, not buried
    ar_, an_, inner = np.array(ar_), np.array(an_), np.array(inner)
    st = {}
    for nm, s_ in (('passage', inner), ('outer', ~inner)):
        ar, an = ar_[s_], an_[s_]
        order = np.argsort(an)
        cum = np.cumsum(ar[order]) / ar.sum()
        q_ = lambda x: float(an[order][min(np.searchsorted(cum, x), len(an) - 1)])
        st[nm] = dict(stretch_median=round(q_(0.5), 2), stretch_p90=round(q_(0.9), 2), area_share_over_2=round(float(ar[an > 2].sum() / ar.sum()), 3))
    report[o.name] = st
    print('TUBE', o.name, st)
for o in bpy.context.view_layer.objects:
    o.select_set(True)
bpy.ops.export_scene.fbx(filepath=OUT, use_selection=True, object_types={'MESH', 'EMPTY'}, use_mesh_modifiers=True,
                         mesh_smooth_type='EDGE', add_leaf_bones=False, bake_anim=False, path_mode='AUTO')
json.dump(report, open(OUTJ, 'w'), indent=1)

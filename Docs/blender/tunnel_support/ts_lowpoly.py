"""Frames and collapse states with their detail baked into a normal map (2026-12-23, replaces their export in ts_build.py).
  blender --factory-startup -b --python-exit-code 1 --python ts_lowpoly.py -- <out folder OUTSIDE the addon> Frame_A [Collapse_Prone ...]
Every timber has its own strip of the atlas and keeps its place there at every level of detail, so the map is made by comparing
the full model and the low one texel by texel in the atlas. No rays: nothing can be missed or hit the wrong piece.
The full model is built at twice the former detail (HIGH_RES) and gets fine drying checks along the grain.
Out: <model>.fbx (LOD0..3, colliders), <model>_nmo.npy (R nx, G 1 - ny, B metal 0, A cavity), <model>.json"""
import json, math, os, sys, time
import bpy, bmesh
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
exec(open(os.path.join(HERE, 'ts_scene.py'), encoding='utf-8').read().split('TINT = {')[0])      # lib
args = sys.argv[sys.argv.index('--') + 1:]
OUT = os.path.abspath(args[0])
assert not OUT.lower().startswith(ADDON.lower()), 'stage outside the addon'
os.makedirs(OUT, exist_ok=True)
PX, HIGH_RES = 2048, float(os.environ.get('TS_HIGH', '2.0'))
LEVELS = [
    dict(log=10, board=6, log_step=0.09, board_step=0.06, bark=16, bark_step=0.05, dense=2, tooth=0.016, splits=True, arris=True, slivers=True,
         rope=13, iron=0.7, bend=3, nails=True, earth=0.59, stone=2, res=1.0),
    dict(log=8, board=4, log_step=0.25, board_step=0.22, bark=12, bark_step=0.09, dense=2, tooth=0.035, splits=False, arris=False, slivers=False,
         rope=8, iron=0.45, bend=2, nails=False, earth=0.45, stone=1, res=0.65),
    dict(log=6, board=4, log_step=0.6, board_step=0.6, bark=0, bark_step=1.0, dense=1, splits=False, arris=False, slivers=False,
         rope=0, iron=0.3, bend=1, nails=False, earth=0.3, stone=1, res=0.4),
    dict(log=4, board=4, log_step=9.0, board_step=9.0, bark=0, bark_step=9.0, dense=1, splits=False, arris=False, slivers=False,
         rope=0, iron=0.3, bend=1, nails=False, earth=0.15, stone=1, res=0.18),
]


def make(name, res):
    kind, which = name.split('_')
    return lib.frame_model(which, res) if kind == 'Frame' else lib.collapse_model(which, res)


def raster(uv, attrs, grow=0.7):
    """Texels under the triangles (n x 3 x 2, 0..1): attrs (n x 3 x k) interpolated. Later triangles win"""
    k = attrs.shape[2]
    out, hit = np.zeros((PX, PX, k), np.float32), np.zeros((PX, PX), bool)
    q = uv * PX
    e1, e2 = q[:, 1] - q[:, 0], q[:, 2] - q[:, 0]
    det = e1[:, 0] * e2[:, 1] - e1[:, 1] * e2[:, 0]
    lo = np.floor(q.min(1) - 1).astype(np.int64)
    span = (np.ceil(q.max(1) + 1).astype(np.int64) - lo + 1)
    good = np.abs(det) > 1e-9
    cw, ch = [np.power(2, np.ceil(np.log2(span[:, a]))).astype(np.int64) for a in (0, 1)]      # same-sized boxes together
    for w, h in sorted({(a, b) for a, b in zip(cw[good].tolist(), ch[good].tolist())}, reverse=True):
        every = np.nonzero(good & (cw == w) & (ch == h))[0]
        gx, gy = [g.ravel() for g in np.meshgrid(np.arange(w), np.arange(h))]
        lot = max(1, 4000000 // (w * h))
        for at in range(0, len(every), lot):
            n = every[at:at + lot]
            ix, iy = lo[n, 0][:, None] + gx, lo[n, 1][:, None] + gy
            x, y = ix + 0.5 - q[n, 0, 0][:, None], iy + 0.5 - q[n, 0, 1][:, None]
            d = det[n][:, None]
            w1 = (x * e2[n, 1][:, None] - y * e2[n, 0][:, None]) / d
            w2 = (e1[n, 0][:, None] * y - e1[n, 1][:, None] * x) / d
            slack = np.minimum(0.5, grow / np.maximum(1e-6, np.sqrt(np.abs(d))))
            ok = (w1 >= -slack) & (w2 >= -slack) & (w1 + w2 <= 1 + slack) & (ix >= 0) & (iy >= 0) & (ix < PX) & (iy < PX)
            r, c = np.nonzero(ok)
            a, b, t = w1[r, c][:, None], w2[r, c][:, None], n[r]
            out[iy[r, c], ix[r, c]] = attrs[t, 0] * (1 - a - b) + attrs[t, 1] * a + attrs[t, 2] * b
            hit[iy[r, c], ix[r, c]] = True
    return out, hit


def unit(v):
    return v / np.maximum(np.linalg.norm(v, axis=-1, keepdims=True), 1e-9)


def blur(img, ok, r):
    """Box mean over the covered texels"""
    def box(a):
        for ax in (0, 1):
            c = np.cumsum(np.concatenate([np.zeros_like(np.take(a, [0], ax)), a], ax), ax, dtype=np.float64)
            n = a.shape[ax]
            hi, lo = np.minimum(np.arange(n) + r + 1, n), np.maximum(np.arange(n) - r, 0)
            a = np.take(c, hi, ax) - np.take(c, lo, ax)
        return a
    return box(img * ok) / np.maximum(box(ok.astype(np.float64)), 1e-6)


def high_maps(m):
    """Position and smooth normal of the full model's side faces over the atlas"""
    v = np.array([tuple(p) for p in m.v])
    tri, uv = [], []
    for f in m.sides:
        ids, u = m.f[f], m.uv[f]
        for k in range(1, len(ids) - 1):
            tri.append((ids[0], ids[k], ids[k + 1]))
            uv.append((u[0], u[k], u[k + 1]))
    tri, uv = np.array(tri), np.array(uv)
    fn = np.cross(v[tri[:, 1]] - v[tri[:, 0]], v[tri[:, 2]] - v[tri[:, 0]])
    vn = np.zeros_like(v)
    for c in range(3):
        np.add.at(vn, tri[:, c], fn)
    vn = unit(vn)
    # every strip goes once round its timber: repeat a little of each end past the other, or the seam gets no map
    turn = np.array([m.strips[m.st[f]]['turn'] / m.atlas for f in m.sides for _ in range(len(m.f[f]) - 2)])
    left = np.array([(m.atlas_at[m.st[f]] + lib.PAD) / m.atlas for f in m.sides for _ in range(len(m.f[f]) - 2)])
    mid = uv[..., 0].mean(1) - left
    first, last = np.full(len(m.strips), 9.0), np.full(len(m.strips), -9.0)
    sid = np.array([m.st[f] for f in m.sides for _ in range(len(m.f[f]) - 2)])
    np.minimum.at(first, sid, mid)
    np.maximum.at(last, sid, mid)
    lead, tail = mid < first[sid] + 0.05 * turn, mid > last[sid] - 0.05 * turn
    att = np.concatenate([v[tri], vn[tri]], 2)
    hop = lambda pick, d: uv[pick] + np.stack([(d * turn[pick])[:, None].repeat(3, 1), np.zeros((pick.sum(), 3))], -1)
    out, hit = raster(np.concatenate([hop(lead, 1), hop(tail, -1)]), np.concatenate([att[lead], att[tail]]))
    core, on = raster(uv, att)                          # the strip itself goes over its repeats
    out[on] = core[on]
    return out, hit | on


def low_maps(ob, sides):
    """Position, normal, tangent and sign of the exported LOD0 as the engine will see them"""
    me = ob.data
    me.calc_tangents()
    n = len(me.loops)
    get = lambda src, key, k: (lambda a: (src.foreach_get(key, a), a.reshape(-1, k))[1])(np.zeros(n * k, np.float32))
    nor, tan, sgn = get(me.loops, 'normal', 3), get(me.loops, 'tangent', 3), get(me.loops, 'bitangent_sign', 1)
    uv = get(me.uv_layers[0].data, 'uv', 2)
    vi = np.zeros(n, np.int32)
    me.loops.foreach_get('vertex_index', vi)
    co = np.array([tuple(p.co) for p in me.vertices], np.float32)
    keep = np.array([p.loop_start for p in me.polygons if me.attributes['side'].data[p.index].value])
    corner = keep[:, None] + np.arange(3)
    return raster(uv[corner].astype(np.float64), np.concatenate([co[vi[corner]], nor[corner], tan[corner], sgn[corner]], 2))


def checks(m):
    """Fine drying checks along the grain (height in metres over the atlas; v runs along the grain)"""
    at = (np.arange(PX) + 0.5) / PX * m.atlas

    def vn(su, sv, seed):
        """Smooth value noise 0..1 on the atlas grid, su and sv cells per metre: rows and columns are interpolated in turn"""
        def axis(f):
            i = np.floor(at * f).astype(np.int64)
            w = at * f - i
            return i, w * w * (3 - 2 * w)
        (iu, wu), (iv, wv) = axis(su), axis(sv)
        grid = np.random.default_rng(seed).random((iv[-1] + 2, iu[-1] + 2))
        rows = grid[:, iu] * (1 - wu) + grid[:, iu + 1] * wu
        return rows[iv] * (1 - wv[:, None]) + rows[iv + 1] * wv[:, None]

    line = 1.0 - np.clip(np.abs(vn(75.0, 3.2, 11) + 0.25 * vn(210.0, 9.0, 12) - 0.62) / 0.085, 0, 1)
    where = np.clip((vn(9.0, 2.2, 13) - 0.42) * 4.0, 0, 1)
    fibre = vn(260.0, 5.0, 14) - 0.5
    return -0.0011 * line ** 1.5 * where + 0.00022 * fibre, line * where


def bake(high, low_ob):
    hi, ha = high_maps(high)
    lo, la = low_maps(low_ob, None)
    both = ha & la
    n, t, s = unit(lo[..., 3:6]), lo[..., 6:9], np.sign(lo[..., 9:10])
    t = unit(t - n * (t * n).sum(-1, keepdims=True))
    b = np.cross(n, t) * s
    hn = unit(hi[..., 3:6])
    ts = np.stack([(hn * t).sum(-1), (hn * b).sum(-1), (hn * n).sum(-1)], -1)
    REPORT['covered'] = round(float(both.sum() / max(1, la.sum())), 4)
    REPORT['facing_away'] = round(float((ts[..., 2] < 0.05)[both].mean()), 5)
    ts[..., 2] = np.maximum(ts[..., 2], 0.15)
    ts = unit(ts)
    height, line = checks(high)
    texel = high.atlas / PX
    gy, gx = np.gradient(height, texel)
    slope = ts[..., :2] / ts[..., 2:3]
    slope = np.clip(slope - np.stack([gx, gy], -1) * 0.8, -2.2, 2.2)
    ts = unit(np.concatenate([slope, np.ones_like(slope[..., :1])], -1))
    depth = ((hi[..., :3] - lo[..., :3]) * n).sum(-1)
    # cavity: how far a texel lies under its surroundings (splits 5 - 30 mm deep, checks 1 mm)
    ao = np.ones((PX, PX))
    for r in (6, 18):
        ao *= np.clip(1.0 + np.minimum(0.0, depth - blur(depth, both, r) + 0.0006) * 70.0, 0.22, 1.0)
    ao = np.clip(ao * (1.0 - 0.35 * line), 0.12, 1.0)
    out = np.stack([ts[..., 0] * 0.5 + 0.5, 0.5 - ts[..., 1] * 0.5, np.zeros_like(ao), ao], -1)
    out[~both] = (0.5, 0.5, 0.0, 1.0)
    done = both.copy()
    for turn in range(6):                                 # padding; along the grain one texel only: beyond a strip's end lies the break
        for ax, st in (((0, 1), (0, -1)) if turn == 0 else ()) + ((1, 1), (1, -1)):
            take = ~done & np.roll(done, st, ax) & ~la
            out[take] = np.roll(out, st, ax)[take]
            if ax == 0:
                out[take] = (0.5, 0.5, 0.0, 1.0)
            done |= take
    ang = np.degrees(np.arccos(np.clip(ts[..., 2][both], -1, 1)))
    REPORT.update(tilt_mean=round(float(ang.mean()), 2), tilt_95=round(float(np.percentile(ang, 95)), 1), ao_mean=round(float(ao[both].mean()), 3),
                  depth_mm_95=round(float(np.percentile(np.abs(depth[both]), 95) * 1000), 1), px_per_m=round(PX / high.atlas))
    return out


for key in args[1:]:
    t0 = time.time()
    name = 'TT_Sup_' + key
    REPORT = {'model': name}
    for o in list(bpy.data.objects):
        bpy.data.objects.remove(o)
    coll = bpy.context.scene.collection
    lib.LP = None
    high = make(key, HIGH_RES)
    layout = lib.pack(high)
    lib.apply_layout(high, layout)
    high.atlas_at = [layout['at'][s['id']][0] for s in high.strips]
    full = make(key, 1.0)                               # the former LOD0: its colliders are kept, and its installed layer mask still fits
    lib.apply_layout(full, lib.pack(full))
    old = json.load(open(os.path.join(HERE, 'staging', 'manifest.json')))[name]
    assert abs(full.atlas - layout['size']) < 1e-6 and abs(old['atlas'] - full.atlas) < 1e-6, 'the installed layer mask no longer fits'
    objs, tris, slots = [], [], []
    for i, lp in enumerate(LEVELS):
        lib.LP = lp
        m = make(key, lp['res'])
        lib.prepare(m, None, layout)
        ob = lib.to_object(m, '%s_LOD%d' % (name, i), coll)
        side = ob.data.attributes.new('side', 'BOOLEAN', 'FACE')
        on = set(m.sides)
        side.data.foreach_set('value', [f in on for f in range(len(m.f))])
        bpy.context.view_layer.objects.active = ob
        ob.select_set(True)
        tri = ob.modifiers.new('t', 'TRIANGULATE')
        tri.quad_method, tri.ngon_method, tri.keep_custom_normals = 'BEAUTY', 'BEAUTY', True
        bpy.ops.object.modifier_apply(modifier='t')
        ob.select_set(False)
        for j, mat in enumerate(ob.data.materials):
            k = sum(p.material_index == j for p in ob.data.polygons)
            assert 0 < k < 65000, (name, i, mat.name, k)
            if i == 0:
                slots.append([mat.name, k])
        objs.append(ob)
        tris.append(len(ob.data.polygons))
    lib.LP = None
    np.save(os.path.join(OUT, name + '_nmo.npy'), (np.clip(bake(high, objs[0]), 0, 1) * 255 + 0.5).astype(np.uint8))
    for ob in objs:
        ob.data.attributes.remove(ob.data.attributes['side'])
    cols = lib.collider_objects(full, name, coll)
    bpy.ops.object.select_all(action='SELECT')
    bpy.context.view_layer.objects.active = objs[0]
    bpy.ops.export_scene.fbx(filepath=os.path.join(OUT, name + '.fbx'), use_selection=True, object_types={'MESH', 'EMPTY'},
                             use_mesh_modifiers=True, mesh_smooth_type='EDGE', add_leaf_bones=False, bake_anim=False, path_mode='AUTO')
    REPORT.update(before=full.tris(), high=high.tris(), lods=tris, slots=slots, colliders=[[o.name, k] for o, k in cols], atlas=layout['size'],
                  mask=key, materials=[s for s, _ in slots], seconds=round(time.time() - t0))
    json.dump(REPORT, open(os.path.join(OUT, name + '.json'), 'w'), indent=1)
    print('DONE', json.dumps({k: v for k, v in REPORT.items() if k not in ('colliders', 'materials')}), flush=True)

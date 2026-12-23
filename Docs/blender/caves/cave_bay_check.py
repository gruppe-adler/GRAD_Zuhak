"""How much of the shell's outlet BAY stays visible from the room when a plug (or the A end of a link piece) sits in it?

For every outlet of a shell (SHELL_BAY=1 shells from cave_shell_gen.py with SHELL_EMPTIES=1) and every plug fbx / link piece in the spec, rays are cast from
viewpoints inside the room (3-9 m in front of the outlet, several lateral offsets and heights) at the shell's bay-wall vertices (vertices inside the funnel bay
region, the same law as W2_engine.bay_sd). A vertex counts as visible when the ray reaches it before it hits the plug / link or any other shell face.
Result per piece and outlet: bay-wall vertices visible with nothing placed, with the piece placed, and the percentage still visible (0 = the bay is fully
hidden). Also the rim ring (funnel mouth, within 0.5 m of the room rim) separately: that is where a visible gap would read as a window.

Usage:
  blender --factory-startup -b --python-exit-code 1 --python Docs/blender/caves/cave_bay_check.py -- <spec.json> <out.json>
spec: {"shell_dir": ..., "plugs": [fbx...], "link": {"fbx":..., "json":...} (optional), "outlets": [1,2] (optional, 1-based)}
"""
import json, math, os, sys
import numpy as np
import bpy
from mathutils import Vector, Matrix
from mathutils.bvhtree import BVHTree

argv = sys.argv[sys.argv.index('--') + 1:]
SPEC = json.load(open(argv[0]))
OUTJ = argv[1]
BAY_R = float(os.environ.get('SHELL_BAY_R', '3.8'))
BAY_RV = float(os.environ.get('SHELL_BAY_RV', '2.7'))
BAY_D = float(os.environ.get('SHELL_BAY_D', '2.4'))
bpy.ops.wm.read_factory_settings(use_empty=True)


def load(path, name):
    before = set(bpy.data.objects)
    bpy.ops.import_scene.fbx(filepath=path)
    new = [o for o in bpy.data.objects if o not in before]
    c = [o for o in new if o.type == 'MESH' and 'LOD0' in o.name] or [o for o in new if o.type == 'MESH']
    ob = max(c, key=lambda o: len(o.data.polygons))
    for o in new:
        if o is not ob:
            bpy.data.objects.remove(o)
    ob.parent = None
    ob.matrix_world = Matrix.Identity(4)
    ob.name = name
    return ob


def bvh(ob, M=None):
    me = ob.data
    M = M if M is not None else ob.matrix_world
    vs = [M @ v.co for v in me.vertices]
    return BVHTree.FromPolygons(vs, [tuple(p.vertices) for p in me.polygons])


sd = SPEC['shell_dir']
jf = next(os.path.join(sd, f) for f in os.listdir(sd) if f.endswith('_shellgen.json'))
ff = next(os.path.join(sd, f) for f in os.listdir(sd) if f.endswith('_shellgen.fbx'))
info = json.load(open(jf))
shell = load(ff, 'shell')
Tsh = bvh(shell)
co = np.empty(len(shell.data.vertices) * 3, np.float32)
shell.data.vertices.foreach_get('co', co)
co = co.reshape(-1, 3)

socks = []
for op, em in zip(info['openings'], info['socket_empties']):
    loc = Vector(em['loc'])
    az = math.radians(op['azimuth_deg'])
    socks.append(dict(xy=Vector((op['xy'][0], op['xy'][1], 0.0)), floor=Vector((loc.x, loc.y, loc.z - 1.0)), out=Vector((math.cos(az), math.sin(az), 0.0)), hs=min(1.0, max(0.72, (op.get('local_head_m', 3.6) - 0.15) / 3.6))))

pieces = []
for p in SPEC.get('plugs', []):
    pieces.append(('plug:' + os.path.basename(p).replace('TT_Cave_OutletPlug', '').replace('.fbx', '').strip('_') or 'classic', load(p, 'plug%d' % len(pieces)), None))
if SPEC.get('link'):
    lj = json.load(open(SPEC['link']['json']))
    sa = next(s for s in lj['sockets'] if s.get('name', s.get('id')) == 'A')
    pieces.append(('link', load(SPEC['link']['fbx'], 'link'), sa))


def bay_region(f, out, hs, xy):
    """shell vertices on the bay wall: plug frame (x lateral, y outward from the socket plane, z up from the floor)"""
    lat = Vector((-out.y, out.x, 0.0))
    d = co - np.array(f)
    y = d @ np.array(out)
    x = d @ np.array(lat)
    z = d[:, 2]
    y_rim = float((xy - Vector((f.x, f.y, 0.0))).dot(out))      # the room rim point (opening xy) along the axis, in the plug frame (negative)
    t = y - y_rim
    q = np.clip((BAY_D - t) / (BAY_D + 1.0), 0.0, 1.0)
    s_ = np.power(q * q * (3.0 - 2.0 * q), 1.35)
    a = 2.10 + (BAY_R - 2.10) * s_
    b = (1.95 * hs + 0.05) + (BAY_RV - (1.95 * hs + 0.05)) * s_
    zc = (1.95 * hs + 0.05) - 0.1 + 0.55 * s_
    r = np.sqrt((x / a) ** 2 + ((z - zc) / b) ** 2)
    sel = (t > 0.3) & (t < BAY_D + 0.1) & (r > 0.6) & (r < 1.1) & (z > 0.2)     # behind the room rim only: the room wall itself is not part of the bay
    rim = sel & (t < 1.0)                                                       # the first 0.7 m of the bay behind the rim
    return sel, rim


_ctr = Vector((float(co[:, 0].mean()), float(co[:, 1].mean()), 1.5))
_nf = Tsh.find_nearest(_ctr)
_AIR_SIGN = 1.0 if (_ctr - _nf[0]).dot(_nf[1]) > 0 else -1.0       # shell normals face into the air? (checked at the room centre)


def in_air(p):
    h = Tsh.find_nearest(p)
    return h[0] is not None and _AIR_SIGN * (p - h[0]).dot(h[1]) > 0 and h[3] > 0.6


def viewpoints(f, out, ytip):
    """eye points in the room, at least 1 m beyond the tip of the piece (plug frame y < ytip - 1), 1.7 m and 2.7 m above the floor, lateral -3 / 0 / 3 m; only points in the air"""
    lat = Vector((-out.y, out.x, 0.0))
    pts = []
    for dy in (1.0, 2.5, 4.5, 7.0):
        for lo in (-3.0, 0.0, 3.0):
            for h in (1.7, 2.7):
                p = f + out * (ytip - dy) + lat * lo + Vector((0, 0, h))
                if in_air(p):
                    pts.append(p)
    return pts


def visible(targets, vps, trees):
    vis = np.zeros(len(targets), bool)
    for i, p in enumerate(targets):
        P = Vector(p)
        for v in vps:
            d = (P - v)
            L = d.length
            dn = d / L
            ok = True
            for T in trees:
                h = T.ray_cast(v, dn, L + 0.01)
                if h[0] is not None and h[3] < L - 0.12:
                    ok = False
                    break
            if ok:
                vis[i] = True
                break
    return vis


res = []
outs = SPEC.get('outlets') or list(range(1, len(socks) + 1))
for oi in outs:
    s = socks[oi - 1]
    sel, rim = bay_region(s['floor'], s['out'], s['hs'], s['xy'])
    idx = np.where(sel)[0]
    if len(idx) > 1500:
        idx = idx[np.random.default_rng(1).choice(len(idx), 1500, replace=False)]
    tg = co[idx]
    isrim = rim[idx]
    ishi = (tg[:, 2] - s['floor'].z) > 0.8          # bay wall above 0.8 m over the floor (the floor part of the bay counts as wall by design)
    row = dict(outlet=oi, bay_vertices=int(sel.sum()), sampled=int(len(idx)), pieces={})
    for name, ob, sk in pieces:
        if sk is None:
            ang = math.atan2(s['out'].y, s['out'].x) - math.pi / 2.0
            M = Matrix.Translation(s['floor']) @ Matrix.Rotation(ang, 4, 'Z')
        else:
            pos = Vector(sk['pos'])
            into = Vector(sk['into'])
            into.z = 0
            into.normalize()
            Rp = Matrix.Rotation(math.atan2(s['out'].y, s['out'].x) - math.atan2(into.y, into.x), 4, 'Z')
            M = Matrix.Translation(s['floor'] - Rp.to_3x3() @ pos) @ Rp
        Tp = bvh(ob, M)
        ytip = min(((s['out'].x * (M @ v.co).x + s['out'].y * (M @ v.co).y) - (s['out'].x * s['floor'].x + s['out'].y * s['floor'].y)) for v in ob.data.vertices)
        vps = viewpoints(s['floor'], s['out'], ytip)
        base = visible(tg, vps, [Tsh])
        row['n_viewpoints_' + name] = len(vps)
        row['visible_empty_' + name] = int(base.sum())
        v2 = visible(tg[base], vps, [Tsh, Tp])
        n0 = int(base.sum())
        nr0 = int((base & isrim).sum())
        rimmask = isrim[base]
        _lat = Vector((-s['out'].y, s['out'].x, 0.0))
        _vp = tg[base][v2]                                                       # still-visible bay points: lateral x, height above floor z, depth behind the rim t (plug frame), for diagnosis
        row['still_visible_pts_' + name] = [[round(float((Vector(q) - s['floor']).dot(_lat)), 2), round(float(q[2] - s['floor'].z), 2), round(float((Vector(q) - s['floor']).dot(s['out']) - (s['xy'] - Vector((s['floor'].x, s['floor'].y, 0.0))).dot(s['out'])), 2)] for q in _vp[:400]]
        row['pieces'][name] = dict(visible=int(v2.sum()), pct_still_visible=round(100.0 * v2.sum() / max(n0, 1), 1),
                                   rim_visible=int((v2 & rimmask).sum()), rim_pct_still_visible=round(100.0 * (v2 & rimmask).sum() / max(nr0, 1), 1),
                                   above08_visible=int((v2 & ishi[base]).sum()), above08_pct_still_visible=round(100.0 * (v2 & ishi[base]).sum() / max(int((base & ishi).sum()), 1), 1))
    res.append(row)
    print(json.dumps(row), flush=True)
json.dump(res, open(OUTJ, 'w'), indent=1)
print('BAY CHECK DONE', flush=True)

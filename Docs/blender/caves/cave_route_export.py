"""Export walkable route centrelines (with ceiling samples) of a cave piece, in piece-local coordinates.

Why: the later in-editor cave electricity tool places hooks, wires and lamps from route data, not from positions baked into the pieces.
This script is the only new per-piece data. Offline Blender, nothing installed into the addon.

Usage (shell from cave_shell_gen.py, SHELL_EMPTIES=1):
  blender --factory-startup -b --python-exit-code 1 --python Docs/blender/caves/cave_route_export.py -- <shell_dir> [out_dir]
Usage (link piece from cave_mouth.py MOUTH_MODE=link):
  blender --factory-startup -b --python-exit-code 1 --python Docs/blender/caves/cave_route_export.py -- --link <link.json> [out_dir]
Output: <name>_routes.json and <name>_routes.png (plan view overlay: red = S, green = C, blue = P, orange squares = sockets, yellow = room centre target)

SCHEMA (<name>_routes.json), everything in the piece-local frame of the FBX (metres, z up):
{
  "piece": name, "kind": "shell" | "link", "frame": "piece-local",
  "sample_spacing_m": 1.0,
  "stances": {"S": {half_width, height, mid}, "C": ..., "P": ...},     # same numbers as cave_mouth.STANCE
  "sockets": [{"id": "1", "pos": [x, y, z], "into": [dx, dy, 0]}],       # pos = floor point on the outlet; into = direction from the ROOM into the piece (same meaning as the link JSON)
  "centre": {"S": [x, y, z], "C": ..., "P": ...},                        # shells only, the walkable cell with most wall clearance near the middle
  "routes": [{"from": id, "to": id | "C", "stance": "S"|"C"|"P", "length_m": float,
              "samples": [{"p": [x, y, z],          # floor point on the centreline
                           "floor_n": [nx, ny, nz],  # normal of the floor face under p
                           "ceil_z": z or null,      # absolute z of the ceiling straight above p (null = no ceiling hit)
                           "ceil_h": float or null,  # ceil_z - p.z
                           "ceil_n": [nx, ny, nz],   # normal of the ceiling face there (points into the cave, mostly down)
                           "ceil_min": z, "ceil_max": z,   # absolute z range of the ceiling over a 1 m wide strip across the route
                           "keepout": 0.0,           # radius in m of a formation to avoid here (0 = none; bare shells have none)
                           "along": float}]}],       # arc length from the start of the route
  "failures": [{"from", "to", "stance", "reason"}]
  (link only) "socket_along": {"A": s, "B": s}   # arc length of the sample nearest to each socket; link routes start/end at the floor tips inside the
}                                                    # bulges (outside the socket planes), not at the planes.
Walkability: floor face normal z >= 0.707, headroom >= stance height, wall clearance (12 rays at the stance mid-height) >= half width - 0.02,
neighbour step <= 0.35 m and slope <= 30 deg; the path is a cost-weighted Dijkstra that prefers cells with more wall clearance, smoothed and resampled every 1 m.
"""
import heapq, json, math, os, sys, time
import numpy as np
import bpy
from mathutils import Vector
from mathutils.bvhtree import BVHTree

STANCE = {'S': (0.80, 2.20, 1.00), 'C': (0.70, 1.64, 0.80), 'P': (0.60, 0.965, 0.475)}    # half width, height, mid-body height (cave_mouth.STANCE)
CELL = float(os.environ.get('ROUTE_CELL', '0.4'))
# multi-level shells: a ledge riser must not count as a wall. ROUTE_HALF_WIDTH / ROUTE_MID override half width and the height of the clearance rays of all stances
STANCE = {k: (float(os.environ.get('ROUTE_HALF_WIDTH', v[0])), v[1], float(os.environ.get('ROUTE_MID', v[2]))) for k, v in STANCE.items()}
# multi-level shells (2026-12-21): their ledges are climbed by steps a wire route may follow; ROUTE_STEP=0.8 ROUTE_SLOPE=65 for those
STEP_MAX, SLOPE_MAX = float(os.environ.get('ROUTE_STEP', '0.35')), math.tan(math.radians(float(os.environ.get('ROUTE_SLOPE', '30'))))
SPACING = 1.0
T0 = time.time()


def log(*a):
    print('[%6.1fs]' % (time.time() - T0), *a, flush=True)


argv = sys.argv[sys.argv.index('--') + 1:]
LINK_MODE = '--link' in argv
args = [a for a in argv if a != '--link']
bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene


def load_lod0(path):
    before = set(bpy.data.objects)
    bpy.ops.import_scene.fbx(filepath=path)
    new = [o for o in bpy.data.objects if o not in before]
    cands = [o for o in new if o.type == 'MESH' and 'LOD0' in o.name] or [o for o in new if o.type == 'MESH']
    ob = max(cands, key=lambda o: len(o.data.polygons))
    for o in new:
        if o is not ob:
            bpy.data.objects.remove(o)
    ob.parent = None
    from mathutils import Matrix
    ob.matrix_world = Matrix.Identity(4)
    return ob


def make_tree(ob):
    dg = bpy.context.evaluated_depsgraph_get()
    return BVHTree.FromObject(ob, dg)


DOWN, UP = Vector((0, 0, -1)), Vector((0, 0, 1))
ANGS = [i * math.pi / 6 for i in range(12)]
DIRS = [Vector((math.cos(a), math.sin(a), 0)) for a in ANGS]


class World:
    def __init__(self, ob):
        self.ob = ob
        self.tree = make_tree(ob)
        vs = np.empty(len(ob.data.vertices) * 3, np.float32)
        ob.data.vertices.foreach_get('co', vs)
        vs = vs.reshape(-1, 3)
        self.lo, self.hi = vs.min(0), vs.max(0)
        self.ztop = float(self.hi[2]) + 1.0
        self.flip = 1.0

    def rc(self, pos, d, dist=1.0e4):
        r = self.tree.ray_cast(pos, d, dist)
        if r[0] is None:
            return r
        return (r[0], r[1] * self.flip, r[2], r[3])

    def detect_flip(self, probe):
        """probe = a point known to be in the air just above a walkable floor; some shells have inverted face normals (Bubble does): then flip every normal"""
        r = self.tree.ray_cast(Vector(probe), DOWN)
        if r[0] is not None and r[1].z < -0.3:
            self.flip = -1.0
        return self.flip

    def floors(self, x, y, zfrom=None, zmin=None):
        """candidate floor tops under (x, y): every near-horizontal hit (|normal z| >= 0.707), normal turned to face up. Face normals are NOT trusted
        (the Bubble shell has an inverted room body and a rock-shell sleeve); fake candidates (roof tops, undersides) are removed later by headroom
        (roof tops have no ceiling above) and by reachability from the sockets (undersides inside rock never connect to a real floor)."""
        out = []
        pos = Vector((x, y, self.ztop if zfrom is None else zfrom))
        for _ in range(24):
            h = self.tree.ray_cast(pos, DOWN)
            if h[0] is None:
                break
            if zmin is not None and h[0].z < zmin:
                break
            n = h[1]
            if abs(n.z) > 0.707:
                out.append((h[0], Vector((n.x, n.y, abs(n.z))) if n.z < 0 else n))
            pos = h[0] + Vector((0, 0, -0.004))
        return out

    def head(self, p):
        up = self.rc(p + Vector((0, 0, 0.03)), UP)
        if up[0] is None:
            return 99.0, None, None
        n = up[1]
        if n.z > 0:
            n = Vector((-n.x, -n.y, -n.z))
        return up[3] + 0.03, up[0], n

    def wall_clear(self, p, mid, rng=6.0):
        o = p + Vector((0, 0, mid))
        wc = 99.0
        for d in DIRS:
            r = self.rc(o, d, rng)
            if r[0] is not None:
                wc = min(wc, r[3])
        return min(wc, rng)


def build_nodes(W):
    xs = np.arange(W.lo[0] - 1.0, W.hi[0] + 1.0, CELL)
    ys = np.arange(W.lo[1] - 1.0, W.hi[1] + 1.0, CELL)
    nodes = {}
    n = 0
    for i, x in enumerate(xs):
        for j, y in enumerate(ys):
            for p, nrm in W.floors(float(x), float(y)):
                head, _, _ = W.head(p)
                if head < STANCE['P'][1] or head > 30.0:
                    continue
                wc = tuple(W.wall_clear(p, STANCE[s][2]) for s in 'SCP')
                if wc[2] < min(STANCE['P'][0] - 0.02, NEAR_WC if NEAR_SOCKETS else 9.0):
                    continue
                nodes.setdefault((i, j), []).append((float(p.z), head, wc[0], wc[1], wc[2], float(nrm.z), float(x), float(y)))
                n += 1
    log('floor nodes', n, 'grid', len(xs), 'x', len(ys))
    return nodes


NEAR_SOCKETS = []        # (x, y) of the sockets: the bay funnel has a ragged rim, so wall clearance is relaxed to 0.05 m within 4.5 m of a socket
NEAR_R, NEAR_WC = 4.5, 0.05


def valid(nd, s):
    hw, H, _ = STANCE[s]
    k = 'SCP'.index(s)
    need = hw - 0.02
    if NEAR_SOCKETS and min(need, NEAR_WC) < need:
        for sx, sy in NEAR_SOCKETS:
            if math.hypot(nd[6] - sx, nd[7] - sy) <= NEAR_R:
                need = NEAR_WC
                break
    return nd[1] >= H and nd[2 + k] >= need


def dijkstra(nodes, src, s):
    k = 'SCP'.index(s)
    dist = {src: 0.0}
    prev = {src: None}
    pq = [(0.0, src)]
    while pq:
        d, cur = heapq.heappop(pq)
        if d > dist.get(cur, 1e18):
            continue
        ci, cj, ck = cur
        cz = nodes[(ci, cj)][ck][0]
        for di in (-1, 0, 1):
            for dj in (-1, 0, 1):
                if di == 0 and dj == 0:
                    continue
                nb = (ci + di, cj + dj)
                lst = nodes.get(nb)
                if not lst:
                    continue
                hd = math.hypot(di, dj) * CELL
                for k2, nd in enumerate(lst):
                    if not valid(nd, s):
                        continue
                    dz = abs(nd[0] - cz)
                    if dz > STEP_MAX or dz / hd > SLOPE_MAX:
                        continue
                    wcl = nd[2 + k]
                    cost = hd * (1.0 + 1.5 * max(0.0, 1.5 - wcl))
                    key = (nb[0], nb[1], k2)
                    nd_ = d + cost
                    if nd_ < dist.get(key, 1e18):
                        dist[key] = nd_
                        prev[key] = cur
                        heapq.heappush(pq, (nd_, key))
    return dist, prev


def trace(prev, goal):
    out = []
    cur = goal
    while cur is not None:
        out.append(cur)
        cur = prev[cur]
    out.reverse()
    return out


def nearest_node(nodes, pos, s, rad=2.5, zt=0.9):
    best, bd = None, 1e9
    for (i, j), lst in nodes.items():
        for k, nd in enumerate(lst):
            d = math.hypot(nd[6] - pos[0], nd[7] - pos[1])
            if d < bd and d <= rad and abs(nd[0] - pos[2]) <= zt and valid(nd, s):
                best, bd = (i, j, k), d
    return best


def resample(poly, step):
    poly = np.asarray(poly, float)
    if len(poly) < 2:
        return poly
    seg = np.hypot(np.diff(poly[:, 0]), np.diff(poly[:, 1]))
    s = np.concatenate([[0.0], np.cumsum(seg)])
    if s[-1] < 1e-6:
        return poly[:1]
    t = np.arange(0.0, s[-1], step)
    t = np.concatenate([t, [s[-1]]])
    return np.stack([np.interp(t, s, poly[:, c]) for c in range(3)], 1)


def smooth_xy(pts, win):
    n = len(pts)
    if n < 5:
        return pts.copy()
    w = np.hanning(win + 2)[1:-1]
    w /= w.sum()
    pad = win // 2
    out = pts.copy()
    for c in (0, 1):
        a = np.concatenate([np.full(pad, pts[0, c]), pts[:, c], np.full(pad, pts[-1, c])])
        out[:, c] = np.convolve(a, w, mode='valid')[:n]
    out[0], out[-1] = pts[0], pts[-1]
    return out


def sample_info(W, p, tang, s, lat=0.5):
    """floor normal, ceiling hit and strip range for one centreline point p (x, y, floor z)"""
    P = Vector(p)
    fl = W.floors(P.x, P.y, zfrom=P.z + 0.7, zmin=P.z - 1.2)
    nrm = fl[0][1] if fl else Vector((0, 0, 1))
    if fl:
        P = fl[0][0]
    head, hit, hn = W.head(P)
    ceil_z = float(hit.z) if hit is not None else None
    perp = Vector((-tang[1], tang[0], 0.0))
    if perp.length > 1e-6:
        perp.normalize()
    zs = [ceil_z] if ceil_z is not None else []
    for t in (-lat, -lat / 2, lat / 2, lat):
        q = P + perp * t
        f2 = W.floors(q.x, q.y, zfrom=P.z + 0.7, zmin=P.z - 1.2)
        if not f2:
            continue
        _, h2, _ = W.head(f2[0][0])
        if h2 is not None:
            zs.append(float(h2.z))
    return dict(p=[round(float(P.x), 2), round(float(P.y), 2), round(float(P.z), 2)],
                floor_n=[round(float(c), 3) for c in nrm],
                ceil_z=None if ceil_z is None else round(ceil_z, 2),
                ceil_h=None if ceil_z is None else round(ceil_z - float(P.z), 2),
                ceil_n=[round(float(c), 3) for c in hn] if hn is not None else None,
                ceil_min=round(min(zs), 2) if zs else None, ceil_max=round(max(zs), 2) if zs else None,
                keepout=0.0)


def finish_route(W, raw, s, smooth=True):
    """raw: array (n, 3) of floor points -> resampled 1 m samples with ceiling info"""
    hw = STANCE[s][0]
    fine = resample(raw, 0.25)
    if smooth and len(fine) > 8:
        sm = smooth_xy(fine, 9)
        for i in range(1, len(sm) - 1):
            fl = W.floors(float(sm[i, 0]), float(sm[i, 1]), zfrom=float(fine[i, 2]) + 0.6, zmin=float(fine[i, 2]) - 1.0)
            if not fl:
                sm[i] = fine[i]
                continue
            p = fl[0][0]
            if W.wall_clear(p, STANCE[s][2]) < hw - 0.1:
                sm[i] = fine[i]
            else:
                sm[i, 2] = p.z
        fine = sm
    pts = resample(fine, SPACING)
    out, along = [], 0.0
    for i, p in enumerate(pts):
        a, b = pts[max(i - 1, 0)], pts[min(i + 1, len(pts) - 1)]
        tang = (b[0] - a[0], b[1] - a[1])
        if i > 0:
            along += math.hypot(p[0] - pts[i - 1][0], p[1] - pts[i - 1][1])
        d = sample_info(W, p, tang, s)
        d['along'] = round(along, 2)
        out.append(d)
    return out, along


def render_plan(ob, routes, sockets, centre, out_png, title):
    sc.render.engine = 'BLENDER_WORKBENCH'
    sh = sc.display.shading
    sh.light, sh.color_type = 'STUDIO', 'MATERIAL'
    sh.show_xray, sh.xray_alpha = True, 0.30
    sh.show_backface_culling = False
    sc.view_settings.view_transform = 'Standard'
    w = bpy.data.worlds.new('w')
    w.color = (0.97, 0.97, 0.98)
    sc.world = w
    m0 = bpy.data.materials.new('shell')
    m0.diffuse_color = (0.6, 0.6, 0.62, 1)
    ob.data.materials.clear()
    ob.data.materials.append(m0)
    if ob.name not in sc.collection.objects:
        sc.collection.objects.link(ob)
    cols = {'S': (0.85, 0.15, 0.15), 'C': (0.1, 0.65, 0.2), 'P': (0.15, 0.3, 0.9)}
    wd = {'S': 0.28, 'C': 0.18, 'P': 0.10}
    zlift = float(ob.dimensions.z) + 3.0
    mats = {}
    for s in 'SCP':
        m = bpy.data.materials.new('r' + s)
        m.diffuse_color = (*cols[s], 1)
        m.use_backface_culling = False
        mats[s] = m
    mo = bpy.data.materials.new('sock')
    mo.diffuse_color = (1.0, 0.55, 0.05, 1)
    mo.use_backface_culling = False
    my = bpy.data.materials.new('cen')
    my.diffuse_color = (0.95, 0.85, 0.1, 1)
    my.use_backface_culling = False

    def ribbon(poly, wdt, mat, name):
        vs, fs = [], []
        for a, b in zip(poly[:-1], poly[1:]):
            d = Vector((b[0] - a[0], b[1] - a[1], 0.0))
            if d.length < 1e-6:
                continue
            nrm = Vector((-d.y, d.x, 0.0)).normalized() * (wdt / 2)
            k = len(vs)
            vs += [(a[0] + nrm.x, a[1] + nrm.y, zlift), (b[0] + nrm.x, b[1] + nrm.y, zlift), (b[0] - nrm.x, b[1] - nrm.y, zlift), (a[0] - nrm.x, a[1] - nrm.y, zlift)]
            fs.append((k, k + 3, k + 2, k + 1))
        if not vs:
            return
        me = bpy.data.meshes.new(name)
        me.from_pydata(vs, [], fs)
        me.materials.append(mat)
        sc.collection.objects.link(bpy.data.objects.new(name, me))

    for s in 'PCS':
        for r in routes:
            if r['stance'] == s:
                ribbon([sm['p'] for sm in r['samples']], wd[s], mats[s], 'r_%s_%s_%s' % (r['from'], r['to'], s))
    for sk in sockets:
        x, y = sk['pos'][0], sk['pos'][1]
        ribbon([(x - 0.5, y, 0), (x + 0.5, y, 0)], 1.0, mo, 'sock' + sk['id'])
        cu = bpy.data.curves.new('t' + sk['id'], 'FONT')
        cu.body = sk['id']
        cu.size = 1.6
        cu.align_x = 'CENTER'
        cu.materials.append(mo)
        t = bpy.data.objects.new('t' + sk['id'], cu)
        t.location = (x, y + 1.2, zlift + 0.3)
        sc.collection.objects.link(t)
    c = centre.get('S') or centre.get('C') or centre.get('P') if centre else None
    if c:
        ribbon([(c[0] - 0.6, c[1], 0), (c[0] + 0.6, c[1], 0)], 1.2, my, 'centre')
    lo, hi = np.array(ob.bound_box[0]), np.array(ob.bound_box[6])
    cxy = (lo + hi) / 2
    span = max(hi[0] - lo[0], hi[1] - lo[1]) * 1.15
    cd = bpy.data.cameras.new('cam')
    cd.type, cd.ortho_scale, cd.clip_end = 'ORTHO', span, 1000
    co = bpy.data.objects.new('cam', cd)
    sc.collection.objects.link(co)
    co.location = (cxy[0], cxy[1], zlift + 100)
    co.rotation_euler = (0, 0, 0)
    sc.camera = co
    sc.render.resolution_x, sc.render.resolution_y = 1600, 1400
    sc.render.image_settings.file_format = 'PNG'
    sc.render.filepath = out_png
    bpy.ops.render.render(write_still=True)
    log('plan render', out_png, title)


# ================================================================================================================ main
if LINK_MODE:
    jpath = args[0]
    out_dir = args[1] if len(args) > 1 else os.path.dirname(jpath)
    os.makedirs(out_dir, exist_ok=True)
    info = json.load(open(jpath))
    fbx = jpath[:-5] + '.fbx'
    name = info.get('name') or os.path.basename(jpath)[:-5]
    ob = load_lod0(fbx)
    W = World(ob)
    r0 = (info.get('routes', {}).get('C') or {}).get('route_xyz')
    if r0:
        W.detect_flip((r0[0][0], r0[0][1], r0[0][2] + 0.6))
    socks = [dict(id=s.get('id', s.get('name')), pos=[round(float(c), 2) for c in s['pos']], into=[round(float(c), 3) for c in s['into']]) for s in info['sockets']]
    routes, failures = [], []
    rinfo = info.get('routes', {})
    s_along = {}
    for s in 'SCP':
        r = rinfo.get(s)
        if not r or not r.get('path_exists') or not r.get('route_xyz'):
            failures.append(dict(**{'from': 'A', 'to': 'B'}, stance=s, reason='no route in the link JSON'))
            continue
        raw = np.array(r['route_xyz'], float)
        samples, length = finish_route(W, raw, s, smooth=False)
        routes.append({'from': 'A', 'to': 'B', 'stance': s, 'length_m': round(length, 2), 'samples': samples})
        if s == 'C':
            for sk in socks:
                d = [math.hypot(sm['p'][0] - sk['pos'][0], sm['p'][1] - sk['pos'][1]) for sm in samples]
                s_along[sk['id']] = samples[int(np.argmin(d))]['along']
    rep = dict(piece=name, kind='link', frame='piece-local', sample_spacing_m=SPACING, stances={k: dict(half_width=v[0], height=v[1], mid=v[2]) for k, v in STANCE.items()},
               sockets=socks, routes=routes, failures=failures, socket_along=s_along)
    json.dump(rep, open(os.path.join(out_dir, name + '_routes.json'), 'w'), indent=1)
    for r in routes:
        log('route', r['from'], '->', r['to'], r['stance'], 'length', r['length_m'], 'samples', len(r['samples']), 'no ceiling', sum(1 for sm in r['samples'] if sm['ceil_z'] is None))
    render_plan(ob, routes, socks, None, os.path.join(out_dir, name + '_routes.png'), name)
    log('DONE link', name)
else:
    shell_dir = args[0]
    out_dir = args[1] if len(args) > 1 else shell_dir
    os.makedirs(out_dir, exist_ok=True)
    jf = next(os.path.join(shell_dir, f) for f in sorted(os.listdir(shell_dir)) if f.endswith('_shellgen.json'))
    ff = next(os.path.join(shell_dir, f) for f in sorted(os.listdir(shell_dir)) if f.endswith('_shellgen.fbx'))
    info = json.load(open(jf))
    name = os.path.basename(jf)[:-len('_shellgen.json')]
    ob = load_lod0(ff)
    W = World(ob)
    W.detect_flip(info['socket_empties'][0]['loc'])
    log('shell', name, 'normals flipped' if W.flip < 0 else 'normals ok', 'tris', len(ob.data.polygons), 'bbox', [round(float(v), 1) for v in W.lo], [round(float(v), 1) for v in W.hi])
    socks = []
    for i, (op, em) in enumerate(zip(info['openings'], info['socket_empties'])):
        loc = em['loc']
        # recipe rooms (Crack, FaultSlot, Breakdown, Hole, Breakthrough) write no azimuth_deg; the socket empty's rot_z_deg is the heading OUT of the room minus 90 (Blender z-empty rot vs azimuth 0 = +x, 90 = +y)
        az = math.radians(op.get('azimuth_deg', (em.get('rot_z_deg', -90.0) + 90.0) % 360.0))
        socks.append(dict(id=str(i + 1), pos=[round(loc[0], 2), round(loc[1], 2), round(loc[2] - 1.0, 2)], into=[round(math.cos(az), 3), round(math.sin(az), 3), 0.0]))
    NEAR_SOCKETS.extend((sk['pos'][0], sk['pos'][1]) for sk in socks)
    nodes = build_nodes(W)
    routes, failures, centre = [], [], {}
    for s in 'SCP':
        # source nodes
        snode = {}
        for sk in socks:
            nd = nearest_node(nodes, sk['pos'], s)
            if nd is None:
                for other in socks:
                    failures.append({'from': sk['id'], 'to': other['id'], 'stance': s, 'reason': 'no walkable start cell near socket %s for stance %s' % (sk['id'], s)}) if other['id'] != sk['id'] else None
            else:
                snode[sk['id']] = nd
        dprev = {}
        for sid, nd in snode.items():
            dprev[sid] = dijkstra(nodes, nd, s)
            q = nodes[(nd[0], nd[1])][nd[2]]
            log('  socket', sid, 'stance', s, 'start node', [round(q[6], 2), round(q[7], 2), round(q[0], 2)], 'reaches', len(dprev[sid][0]), 'cells')
        # centre: reachable from the first socket, large wall clearance, near the centroid of the reachable cells
        if snode:
            d0 = dprev[next(iter(snode))][0]
            reach = list(d0.keys())
            ks = 'SCP'.index(s)
            cx = np.mean([nodes[(i, j)][k][6] for i, j, k in reach])
            cy = np.mean([nodes[(i, j)][k][7] for i, j, k in reach])
            best = max(reach, key=lambda n_: min(nodes[(n_[0], n_[1])][n_[2]][2 + ks], 6.0) * 3.0 - math.hypot(nodes[(n_[0], n_[1])][n_[2]][6] - cx, nodes[(n_[0], n_[1])][n_[2]][7] - cy) * 0.2)
            bn = nodes[(best[0], best[1])][best[2]]
            centre[s] = [round(bn[6], 2), round(bn[7], 2), round(bn[0], 2)]
        targets = [(sk['id'], snode.get(sk['id'])) for sk in socks]
        pairs = [(a, b) for ai, a in enumerate(socks) for b in socks[ai + 1:]]
        todo = [(a['id'], b['id']) for a, b in pairs] + [(sk['id'], 'C') for sk in socks]
        for fr, to in todo:
            if fr not in snode:
                continue
            if to == 'C':
                gnode = None
                if s in centre:
                    # node nearest the centre point
                    c = centre[s]
                    best_d, gnode = 1e9, None
                    for key in dprev[fr][0].keys():
                        nd = nodes[(key[0], key[1])][key[2]]
                        dd = math.hypot(nd[6] - c[0], nd[7] - c[1]) + abs(nd[0] - c[2])
                        if dd < best_d:
                            best_d, gnode = dd, key
            else:
                if to not in snode:
                    continue
                gnode = snode[to]
            dist, prev = dprev[fr]
            if gnode is None or gnode not in dist:
                failures.append({'from': fr, 'to': to, 'stance': s, 'reason': 'unreachable'})
                continue
            path = trace(prev, gnode)
            raw = [[nodes[(i, j)][k][6], nodes[(i, j)][k][7], nodes[(i, j)][k][0]] for i, j, k in path]
            sk_f = next(x for x in socks if x['id'] == fr)
            if math.hypot(raw[0][0] - sk_f['pos'][0], raw[0][1] - sk_f['pos'][1]) > 0.2:
                raw.insert(0, list(sk_f['pos']))
            if to != 'C':
                sk_t = next(x for x in socks if x['id'] == to)
                if math.hypot(raw[-1][0] - sk_t['pos'][0], raw[-1][1] - sk_t['pos'][1]) > 0.2:
                    raw.append(list(sk_t['pos']))
            samples, length = finish_route(W, np.array(raw), s)
            routes.append({'from': fr, 'to': to, 'stance': s, 'length_m': round(length, 2), 'samples': samples})
        log('stance', s, 'routes so far', len(routes), 'failures', len(failures))
    rep = dict(piece=name, kind='shell', frame='piece-local', sample_spacing_m=SPACING, stances={k: dict(half_width=v[0], height=v[1], mid=v[2]) for k, v in STANCE.items()},
               sockets=socks, centre=centre, routes=routes, failures=failures)
    json.dump(rep, open(os.path.join(out_dir, name + '_routes.json'), 'w'), indent=1)
    render_plan(ob, routes, socks, centre, os.path.join(out_dir, name + '_routes.png'), name)
    log('DONE shell', name, 'routes', len(routes), 'failures', len(failures))

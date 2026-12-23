"""Grid layout, LINK mode (offline, untextured): cave rooms joined by two-ended link pieces (cave_mouth.py MOUTH_MODE=link) instead of surface mouths.

  blender --factory-startup -b --python-exit-code 1 --python Docs/blender/caves/cave_grid_layout.py -- <spec.json> <out_dir>      (dispatches here when the spec has "links" or "auto_links")
  blender --factory-startup -b --python-exit-code 1 --python Docs/blender/caves/cave_grid_layout_links.py -- <spec.json> <out_dir>

Rules used (user decisions 2026-12-20): a link bulges into both rooms and carries its own distinct opening; rooms only turn in 90 degree steps (production
rule), so the link's B heading and the room's outlet heading differ by a residual yaw, which must be <= 25 degrees (earlier test: ok to ~25, 38 pinches); a link
reserves its REAL rotated rectangle (box width x length from the link JSON), a room its tile rectangle (4 m tiles, local bbox snapped); overlaps are polygon
overlaps (sampled every 0.5 m, the part of a link inside its own two rooms does not count). Rooms are placed by the links: socket A (or B) sits on an outlet of an
already placed room, the next room is moved so that its outlet floor point meets the other socket; its height is the socket floor height, so vertical offsets
come from the outlet heights. The footprints therefore do NOT sit on the 4 m grid (the grid is only drawn): grid aligned outlets need the generator change.

Ring3 additions (2026-12-20): bend is read from each piece JSON (bend_deg), never from the folder name; every link piece has a class (walk-through WT =
pieces 1 Fissure, 2 Teardrop, 6 Keyhole, 7 Porch, 9 Skylight; crouch/prone CP = 3, 4, 5, 8, 10; spec "walk_through_pieces" overrides) and the solver enforces the
CHAIN RULE: no room has two CP links (optional "every_room_walkthrough": every room also touches >=1 WT link) (so any two consecutive links on any path contain a walk-through link; a CP link is always flanked by WT links);
"unique_pieces": true makes every piece usable once (10 links = all 10 pieces); rooms may repeat a shell (own id, shared mesh); "snap_weight_deg_per_m" adds a soft
cost for a room rectangle that is off the 4 m grid (anchored on the root rectangle) and the report lists the per-room grid error; "time_limit_s" limits the search.

spec.json:
  {"link": {"fbx": ..., "json": ...},              default link piece for auto mode (optional, added to variants)
   "variants": [{"piece": "04_Terraces", "fbx": ..., "json": ...}, ...],   auto mode picks a piece per link: distinct pieces preferred ("reuse_penalty_deg" 8), straight preferred ("bent_penalty_deg" 5)
   "plugs_dir": "<folder with TT_Cave_OutletPlug_<variant>.fbx>",
   "rooms": [{"id": "lake", "shell_dir": "<folder with *_shellgen.fbx/json>"}, ...],     first room is the root (rot 0)
   "links": [{"fbx":..., "json":..., "roomA": "lake", "outA": 1, "roomB": "bubble", "outB": 2}],   optional explicit list (outlets 1 based); else auto
   "max_residual": 25, "room_tris": 110000, "seed": 1, "node_limit": 60000}
Nothing is installed into the addon; everything goes to out_dir."""
import json, math, os, random, re, sys, time
import numpy as np
import bpy
from mathutils import Vector, Matrix

argv = sys.argv[sys.argv.index('--') + 1:]
SPEC = json.load(open(argv[0]))
OUT = argv[1]
os.makedirs(OUT, exist_ok=True)
TILE = 4.0
MAXRES = float(SPEC.get('max_residual', 25.0))
SEED = int(SPEC.get('seed', 1))
NODE_LIMIT = int(SPEC.get('node_limit', 60000))
OVERLAP_M2 = 2.0
MIN_OUTLET_GAP = float(SPEC.get('min_outlet_gap_m', 8.0))     # two used outlets of one room closer than this: the 7.6 m wide bays and the lobes would merge
T0 = time.time()
bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene


def log(*a):
    print('[%6.1fs]' % (time.time() - T0), *a, flush=True)


def wrap(a):
    return (a + 180.0) % 360.0 - 180.0


def rot2(x, y, deg):
    c, s = math.cos(math.radians(deg)), math.sin(math.radians(deg))
    return x * c - y * s, x * s + y * c


# ------------------------------------------------------------------ scene helpers
def coll(name):
    c = bpy.data.collections.new(name)
    sc.collection.children.link(c)
    return c


C_ROOMS, C_LINKS, C_RECTS, C_GRID, C_LABELS, C_PLUGS = (coll(n) for n in ('Rooms', 'Links', 'LinkRects', 'Grid', 'Labels', 'Plugs'))


def mk_mat(name, col, cull=False):
    m = bpy.data.materials.new(name)
    m.diffuse_color = (*col, 1.0)
    m.use_backface_culling = cull
    return m


def put(ob, c):
    c.objects.link(ob)
    return ob


def strip(x0, y0, x1, y1, z, w, mat, name, c):
    d = Vector((x1 - x0, y1 - y0, 0.0))
    if d.length < 1e-6:
        return None
    n = Vector((-d.y, d.x, 0.0)).normalized() * (w / 2)
    p = [Vector((x0, y0, z)) + n, Vector((x1, y1, z)) + n, Vector((x1, y1, z)) - n, Vector((x0, y0, z)) - n]
    me = bpy.data.meshes.new(name)
    me.from_pydata([tuple(v) for v in p], [], [(0, 3, 2, 1)])
    me.materials.append(mat)
    return put(bpy.data.objects.new(name, me), c)


def poly(pts, z, w, mat, name, c):
    for i in range(len(pts)):
        a, b = pts[i], pts[(i + 1) % len(pts)]
        strip(a[0], a[1], b[0], b[1], z, w, mat, name, c)


def label(text, loc, size, mat, c, name='label'):
    cu = bpy.data.curves.new(name, 'FONT')
    cu.body = text
    cu.size = size
    cu.align_x = 'CENTER'
    cu.materials.append(mat)
    ob = bpy.data.objects.new(name, cu)
    ob.location = loc
    return put(ob, c)


def import_lod0(path, mat, name, tris=None):
    before = set(bpy.data.objects)
    bpy.ops.import_scene.fbx(filepath=path)
    new = [o for o in bpy.data.objects if o not in before]
    cands = [o for o in new if o.type == 'MESH' and 'LOD0' in o.name] or [o for o in new if o.type == 'MESH']
    ob = max(cands, key=lambda o: len(o.data.polygons))
    for o in new:
        if o is not ob:
            bpy.data.objects.remove(o)
    ob.parent = None
    ob.matrix_world = Matrix.Identity(4)
    ob.name = name
    me = ob.data
    me.polygons.foreach_set('material_index', [0] * len(me.polygons))
    me.materials.clear()
    me.materials.append(mat)
    n0 = len(me.polygons)
    if tris and n0 > tris:
        d = ob.modifiers.new('dec', 'DECIMATE')
        d.decimate_type, d.ratio = 'COLLAPSE', tris / float(n0)
        bpy.ops.object.select_all(action='DESELECT')
        ob.select_set(True)
        bpy.context.view_layer.objects.active = ob
        bpy.ops.object.modifier_apply(modifier=d.name)
    for c in list(ob.users_collection):
        c.objects.unlink(ob)
    return ob, n0


# ------------------------------------------------------------------ data
ROOM_COLS = [(0.80, 0.78, 0.74), (0.74, 0.80, 0.78), (0.78, 0.74, 0.80), (0.80, 0.76, 0.70), (0.72, 0.78, 0.82), (0.82, 0.74, 0.74), (0.76, 0.80, 0.72)]
M_LINK = mk_mat('link', (0.86, 0.52, 0.30))
M_LINK_WT = mk_mat('link_walk', (0.35, 0.72, 0.38))     # walk-through links green, crouch/prone links orange
m_grid, m_rect, m_ring = mk_mat('grid', (0.35, 0.35, 0.35)), mk_mat('footprint', (0.85, 0.1, 0.1)), mk_mat('ring', (0.15, 0.35, 0.95))
m_lrect, m_txt = mk_mat('linkrect', (0.95, 0.55, 0.05)), mk_mat('text', (0.05, 0.05, 0.05))

rooms = []
SHELL_CACHE, SHELL_N0 = {}, {}
for k, r in enumerate(SPEC['rooms']):
    sd = r['shell_dir']
    fbx = next(os.path.join(sd, f) for f in os.listdir(sd) if f.endswith('_shellgen.fbx'))
    info = json.load(open(next(os.path.join(sd, f) for f in os.listdir(sd) if f.endswith('_shellgen.json'))))
    if sd in SHELL_CACHE:
        ob = bpy.data.objects.new('room_' + r['id'], SHELL_CACHE[sd].data)
        n0 = SHELL_N0[sd]
    else:
        ob, n0 = import_lod0(fbx, mk_mat('room_' + r['id'], ROOM_COLS[k % len(ROOM_COLS)]), 'room_' + r['id'], SPEC.get('room_tris', 110000))
        SHELL_CACHE[sd], SHELL_N0[sd] = ob, n0
    bb = [Vector(c) for c in ob.bound_box]
    fx0, fy0 = math.floor(min(v.x for v in bb) / TILE) * TILE, math.floor(min(v.y for v in bb) / TILE) * TILE
    fx1, fy1 = math.ceil(max(v.x for v in bb) / TILE) * TILE, math.ceil(max(v.y for v in bb) / TILE) * TILE
    fp = info.get('footprint')
    if fp:  # generator footprint (tile grid) replaces the bound-box guess
        fx0, fy0, fx1, fy1 = float(fp['x0']), float(fp['y0']), float(fp['x1']), float(fp['y1'])
    outs = []
    for op, emp in zip(info['openings'], info['socket_empties']):
        loc = Vector(emp['loc'])
        outs.append(dict(idx=op['outlet_index'], fx=loc.x, fy=loc.y, fz=loc.z - 1.0, ang=float(op['azimuth_deg'])))
    rooms.append(dict(id=r['id'], ob=ob, n0=n0, local=(fx0, fy0, fx1, fy1), outs=outs, shell_dir=sd, col=k % len(ROOM_COLS)))
    log('room %s: %d outlets, local footprint %d x %d tiles, %d tris' % (r['id'], len(outs), round((fx1 - fx0) / TILE), round((fy1 - fy0) / TILE), len(ob.data.polygons)))
RIDX = {r['id']: i for i, r in enumerate(rooms)}

LINK_CACHE = {}
WT_PIECES = set(SPEC.get('walk_through_pieces', [1, 2, 6, 7, 9]))


def piece_no(name):
    m = re.search(r'Link_(\d+)', name or '')
    return int(m.group(1)) if m else -1


def link_data(fbx, js, piece=None):
    key = (fbx, js)
    if key not in LINK_CACHE:
        j = json.load(open(js))
        sk = {s.get('id', s.get('name')): s for s in j['sockets']}
        bx = j['box']
        s = {}
        for n in ('A', 'B'):
            p, i = sk[n]['pos'], sk[n]['into']
            s[n] = dict(p=(float(p[0]), float(p[1]), float(p[2])), beta=math.degrees(math.atan2(i[1], i[0])))
        xc, w = float(bx['x_center']), float(bx['width_m'])
        y0, y1 = float(bx['y_range'][0]), float(bx['y_range'][1])
        xs = np.arange(xc - w / 2 + 0.25, xc + w / 2, 0.5)
        ys = np.arange(y0 + 0.25, y1, 0.5)
        gx, gy = np.meshgrid(xs, ys)
        LINK_CACHE[key] = dict(fbx=fbx, js=js, s=s, xc=xc, w=w, y0=y0, y1=y1, pts=np.stack([gx.ravel(), gy.ravel()], 1), bulge=float(j.get('bulge_m', 4.0)), name=j.get('name', 'link'), piece=piece or j.get('name', 'link'), bend=float(j['bend_deg']), no=piece_no(j.get('name', os.path.basename(js))), wt=piece_no(j.get('name', os.path.basename(js))) in WT_PIECES)
    return LINK_CACHE[key]


# ------------------------------------------------------------------ geometry of a candidate placement
def room_world(room, k, t):
    """world floor/out of every outlet of `room` rotated k*90 and moved by t=(x,y,z)"""
    res = []
    for o in room['outs']:
        x, y = rot2(o['fx'], o['fy'], 90 * k)
        res.append(dict(idx=o['idx'], x=x + t[0], y=y + t[1], z=o['fz'] + t[2], ang=(o['ang'] + 90 * k) % 360.0))
    return res


def room_rect(room, k, t):
    x0, y0, x1, y1 = room['local']
    cs = [rot2(x, y, 90 * k) for x, y in ((x0, y0), (x1, y0), (x1, y1), (x0, y1))]
    return (min(c[0] for c in cs) + t[0], min(c[1] for c in cs) + t[1], max(c[0] for c in cs) + t[0], max(c[1] for c in cs) + t[1])


def in_rect(pts, r, pad=0.0):
    return (pts[:, 0] > r[0] + pad) & (pts[:, 0] < r[2] - pad) & (pts[:, 1] > r[1] + pad) & (pts[:, 1] < r[3] - pad)


def link_world(ld, sock_first, floor_w, out_ang):
    """link frame (theta degrees, translation) that puts socket `sock_first` on the world floor point with the room's outward heading"""
    s1 = ld['s'][sock_first]
    th = out_ang - s1['beta']
    px, py = rot2(s1['p'][0], s1['p'][1], th)
    return th, (floor_w[0] - px, floor_w[1] - py, floor_w[2] - s1['p'][2])


def link_pts_world(ld, th, tr):
    px, py = ld['pts'][:, 0], ld['pts'][:, 1]
    c, s = math.cos(math.radians(th)), math.sin(math.radians(th))
    return np.stack([px * c - py * s + tr[0], px * s + py * c + tr[1]], 1)


def link_corners(ld, th, tr):
    out = []
    for x, y in ((ld['xc'] - ld['w'] / 2, ld['y0']), (ld['xc'] + ld['w'] / 2, ld['y0']), (ld['xc'] + ld['w'] / 2, ld['y1']), (ld['xc'] - ld['w'] / 2, ld['y1'])):
        a, b = rot2(x, y, th)
        out.append((a + tr[0], b + tr[1]))
    return out


def in_link_rect(pts, ld, th, tr):
    c, s = math.cos(math.radians(-th)), math.sin(math.radians(-th))
    qx, qy = pts[:, 0] - tr[0], pts[:, 1] - tr[1]
    lx, ly = qx * c - qy * s, qx * s + qy * c
    return (lx > ld['xc'] - ld['w'] / 2) & (lx < ld['xc'] + ld['w'] / 2) & (ly > ld['y0']) & (ly < ld['y1'])


class Layout:
    def __init__(self):
        self.rooms = {}      # idx -> dict(k, t, rect, outs)
        self.links = []      # dict(X, i, Y, j, orient, ld, th, tr, res, pts, outside)
        self.used = set()    # (room idx, outlet list index)
        self.cp = {}         # room idx -> number of crouch/prone links on it (chain rule: at most 1)

    def copy(self):
        n = Layout()
        n.rooms = dict(self.rooms)
        n.links = list(self.links)
        n.used = set(self.used)
        n.cp = dict(self.cp)
        return n


def eval_option(L, X, i, Y, j, orient, k, ld):
    """returns (residual, overlap_area, newroom dict, newlink dict) or None"""
    ow = L.rooms[X]['outs'][i]
    first, second = ('A', 'B') if orient == 0 else ('B', 'A')
    th, tr = link_world(ld, first, (ow['x'], ow['y'], ow['z']), ow['ang'])
    s2 = ld['s'][second]
    px, py = rot2(s2['p'][0], s2['p'][1], th)
    f2 = (px + tr[0], py + tr[1], s2['p'][2] + tr[2])
    oy = rooms[Y]['outs'][j]
    fx, fy = rot2(oy['fx'], oy['fy'], 90 * k)
    t = (f2[0] - fx, f2[1] - fy, f2[2] - oy['fz'])
    res = wrap((oy['ang'] + 90 * k) - (s2['beta'] + th))
    return res, th, tr, t, f2


def overlap_check(L, X, Y, k, t, ld, th, tr):
    area = 0.0
    why = []
    yrect = room_rect(rooms[Y], k, t)
    xrect = L.rooms[X]['rect']
    pts = link_pts_world(ld, th, tr)
    outside = ~(in_rect(pts, xrect) | in_rect(pts, yrect))
    cand = pts[outside]
    # new link vs placed rooms (other than X)
    for idx, pr in L.rooms.items():
        if idx == X:
            continue
        a = in_rect(cand, pr['rect']).sum() * 0.25
        if a > OVERLAP_M2:
            area += a
            why.append(('link', 'room', rooms[idx]['id'], round(a, 1)))
    # new link vs placed links
    for lk in L.links:
        m = in_link_rect(cand, lk['ld'], lk['th'], lk['tr'])
        if m.any():
            pp = cand[m]
            own = in_rect(pp, L.rooms[lk['X']]['rect']) | in_rect(pp, L.rooms[lk['Y']]['rect'])
            a = (~own).sum() * 0.25
            if a > OVERLAP_M2:
                area += a
                why.append(('link', 'link', '%s-%s' % (rooms[lk['X']]['id'], rooms[lk['Y']]['id']), round(a, 1)))
    # new room vs placed rooms
    for idx, pr in L.rooms.items():
        ox = min(yrect[2], pr['rect'][2]) - max(yrect[0], pr['rect'][0])
        oy_ = min(yrect[3], pr['rect'][3]) - max(yrect[1], pr['rect'][1])
        if ox > 0.5 and oy_ > 0.5:
            area += ox * oy_
            why.append(('room', 'room', rooms[idx]['id'], round(ox * oy_, 1)))
    # new room vs placed links
    for lk in L.links:
        pp = lk['pts_out']
        a = in_rect(pp, yrect).sum() * 0.25
        if a > OVERLAP_M2:
            area += a
            why.append(('room', 'link', '%s-%s' % (rooms[lk['X']]['id'], rooms[lk['Y']]['id']), round(a, 1)))
    return area, why, pts, outside


def add_link(L, X, i, Y, j, orient, k, ld, th, tr, t, res, pts, outside):
    L.rooms[Y] = dict(k=k, t=t, rect=room_rect(rooms[Y], k, t), outs=room_world(rooms[Y], k, t))
    L.links.append(dict(X=X, i=i, Y=Y, j=j, orient=orient, ld=ld, th=th, tr=tr, res=res, pts_out=pts[outside]))
    L.used.add((X, i))
    L.used.add((Y, j))
    if not ld['wt']:
        L.cp[X] = L.cp.get(X, 0) + 1
        L.cp[Y] = L.cp.get(Y, 0) + 1


# ------------------------------------------------------------------ pair table: which outlet pairs break the rule
def pair_table(lds):
    tab = {}
    n = len(rooms)
    # room X unrotated at origin, fixed; the other room rotated by every k, both link orientations
    for a in range(n):
        for b in range(n):
            if a == b:
                continue
            L = Layout()
            L.rooms[a] = dict(k=0, t=(0, 0, 0), rect=room_rect(rooms[a], 0, (0, 0, 0)), outs=room_world(rooms[a], 0, (0, 0, 0)))
            best, ok = {}, 0
            for i in range(len(rooms[a]['outs'])):
                for j in range(len(rooms[b]['outs'])):
                    cand = []
                    for ld in lds:
                        for orient in (0, 1):
                            for k in range(4):
                                r = eval_option(L, a, i, b, j, orient, k, ld)
                                cand.append(abs(r[0]))
                    m = min(cand)
                    best['%d-%d' % (rooms[a]['outs'][i]['idx'], rooms[b]['outs'][j]['idx'])] = round(m, 1)
                    ok += m <= MAXRES
            tab['%s>%s' % (rooms[a]['id'], rooms[b]['id'])] = dict(pairs=len(best), within_rule=ok, best_residual_deg=best)
    return tab


# ------------------------------------------------------------------ solver
def snap_err(Y, k, t):
    """distance (m) of room Y's rectangle corner from the 4 m grid anchored on the root rectangle"""
    rc = room_rect(rooms[Y], k, t)
    dx = (rc[0] - GRID_A[0] + TILE / 2) % TILE - TILE / 2
    dy = (rc[1] - GRID_A[1] + TILE / 2) % TILE - TILE / 2
    return math.hypot(dx, dy)


def solve(variants, explicit):
    rng = random.Random(SEED)
    root = 0
    L0 = Layout()
    L0.rooms[root] = dict(k=0, t=(0.0, 0.0, 0.0), rect=room_rect(rooms[root], 0, (0.0, 0.0, 0.0)), outs=room_world(rooms[root], 0, (0.0, 0.0, 0.0)))
    nodes = [0]
    best = [None]

    def options(L, thr):
        opts = []
        unplaced = [y for y in range(len(rooms)) if y not in L.rooms]
        for X in list(L.rooms):
            for i, ow in enumerate(L.rooms[X]['outs']):
                if (X, i) in L.used:
                    continue
                if any((X, u) in L.used and math.hypot(ow['x'] - L.rooms[X]['outs'][u]['x'], ow['y'] - L.rooms[X]['outs'][u]['y']) < MIN_OUTLET_GAP for u in range(len(L.rooms[X]['outs']))):
                    continue
                for Y in unplaced:
                    for j in range(len(rooms[Y]['outs'])):
                        for ld in variants:
                            used_n = sum(1 for lk in L.links if lk['ld']['no'] == ld['no'])
                            if UNIQUE and used_n:
                                continue
                            if CHAIN_RULE and not ld['wt'] and L.cp.get(X, 0) >= 1:
                                continue
                            pen = (BENT_PEN if abs(ld['bend']) > 0.5 else 0.0) + USED_PEN * used_n
                            for orient in (0, 1):
                                for k in range(4):
                                    r = eval_option(L, X, i, Y, j, orient, k, ld)
                                    if abs(r[0]) <= thr:
                                        sn = snap_err(Y, k, r[3]) if SNAP_W else 0.0
                                        opts.append((abs(r[0]) + pen + SNAP_W * sn + rng.random() * 0.01, X, i, Y, j, orient, k, r, ld))
        opts.sort(key=lambda o: o[0])
        return opts

    def dfs(L, thr):
        nodes[0] += 1
        if nodes[0] > NODE_LIMIT or time.time() - T0 > TIME_LIMIT:
            return None
        if len(L.rooms) == len(rooms):
            if STRICT_WT:
                has = set()
                for lk in L.links:
                    if lk['ld']['wt']:
                        has.add(lk['X'])
                        has.add(lk['Y'])
                if len(has) < len(rooms):
                    return None
            return L
        for o in options(L, thr):
            _, X, i, Y, j, orient, k, r, ld = o
            res, th, tr, t, f2 = r
            area, why, pts, outside = overlap_check(L, X, Y, k, t, ld, th, tr)
            if area > OVERLAP_M2:
                continue
            L2 = L.copy()
            add_link(L2, X, i, Y, j, orient, k, ld, th, tr, t, res, pts, outside)
            out = dfs(L2, thr)
            if out:
                return out
        return None

    for thr in (10.0, 15.0, 20.0, MAXRES):
        nodes[0] = 0
        log('solver: residual limit %.0f deg' % thr)
        out = dfs(L0, thr)
        if out:
            log('solver: solution at %.0f deg, %d nodes' % (thr, nodes[0]))
            return out
    return None


def solve_explicit(links):
    L = Layout()
    root = RIDX[links[0]['roomA']]
    L.rooms[root] = dict(k=0, t=(0.0, 0.0, 0.0), rect=room_rect(rooms[root], 0, (0.0, 0.0, 0.0)), outs=room_world(rooms[root], 0, (0.0, 0.0, 0.0)))
    pend = list(links)
    problems = []
    while pend:
        prog = False
        for lk in list(pend):
            a, b = RIDX[lk['roomA']], RIDX[lk['roomB']]
            if a in L.rooms and b not in L.rooms:
                X, Y, oX, oY = a, b, lk['outA'], lk['outB']
            elif b in L.rooms and a not in L.rooms:
                X, Y, oX, oY = b, a, lk['outB'], lk['outA']
            else:
                if a in L.rooms and b in L.rooms:
                    problems.append('link %s-%s closes a loop (not supported)' % (lk['roomA'], lk['roomB']))
                    pend.remove(lk)
                continue
            ld = link_data(lk['fbx'], lk['json'])
            i = next(n for n, o in enumerate(rooms[X]['outs']) if o['idx'] == oX)
            j = next(n for n, o in enumerate(rooms[Y]['outs']) if o['idx'] == oY)
            bestv = None
            for orient in (0, 1):
                for k in range(4):
                    r = eval_option(L, X, i, Y, j, orient, k, ld)
                    if bestv is None or abs(r[0]) < abs(bestv[0][0]):
                        bestv = (r, orient, k)
            r, orient, k = bestv
            res, th, tr, t, f2 = r
            area, why, pts, outside = overlap_check(L, X, Y, k, t, ld, th, tr)
            add_link(L, X, i, Y, j, orient, k, ld, th, tr, t, res, pts, outside)
            pend.remove(lk)
            prog = True
        if not prog:
            break
    if pend:
        problems.append('unplaced links: %s' % pend)
    return L, problems


# ------------------------------------------------------------------ run
BENT_PEN = float(SPEC.get('bent_penalty_deg', 5.0))
UNIQUE = bool(SPEC.get('unique_pieces', False))
CHAIN_RULE = bool(SPEC.get('chain_rule', True))
STRICT_WT = bool(SPEC.get('every_room_walkthrough', False))   # stricter: every room has at least one walk-through link (needs rooms <= 2 x walk-through links)
SNAP_W = float(SPEC.get('snap_weight_deg_per_m', 0.0))
TIME_LIMIT = float(SPEC.get('time_limit_s', 1500.0))
_r0 = room_rect(rooms[0], 0, (0.0, 0.0, 0.0))
GRID_A = (_r0[0], _r0[1])
USED_PEN = float(SPEC.get('reuse_penalty_deg', 8.0))
variants = [link_data(v['fbx'], v['json'], v.get('piece')) for v in SPEC.get('variants', [])]
if SPEC.get('link'):
    variants.append(link_data(SPEC['link']['fbx'], SPEC['link']['json'], SPEC['link'].get('piece')))
default_ld = variants[0] if variants else None
explicit = SPEC.get('links')
table = pair_table(variants) if (variants and not SPEC.get('skip_pair_table')) else {}
table_straight = pair_table([v for v in variants if abs(v['bend']) < 0.5]) if (not SPEC.get('skip_pair_table')) and any(abs(v['bend']) < 0.5 for v in variants) else {}
for key, v in table_straight.items():
    log('straight-only pairs %-22s %2d of %2d outlet pairs within %.0f deg' % (key, v['within_rule'], v['pairs'], MAXRES))
for key, v in table.items():
    log('pairs %-22s %2d of %2d outlet pairs within %.0f deg' % (key, v['within_rule'], v['pairs'], MAXRES))
problems = []
if explicit:
    LAY, problems = solve_explicit(explicit)
else:
    LAY = solve(variants, None)
if LAY is None:
    json.dump(dict(error='no layout found within the residual limit and overlap rule', pair_table=table), open(os.path.join(OUT, 'layout_links_report.json'), 'w'), indent=1)
    log('NO SOLUTION')
    sys.exit(0)

# ---- build the scene
plug_srcs = []
pdir = SPEC.get('plugs_dir')
m_plug = mk_mat('plug', (0.45, 0.62, 0.42))
if pdir:
    for f in sorted(os.listdir(pdir)):
        if f.startswith('TT_Cave_OutletPlug_') and f.endswith('.fbx'):
            o, _ = import_lod0(os.path.join(pdir, f), m_plug, 'plugsrc_' + f[19:-4])
            plug_srcs.append(o)
log('plug variants: %s' % [p.name for p in plug_srcs])

link_srcs = {}
for lk in LAY.links:
    key = lk['ld']['fbx']
    if key not in link_srcs:
        link_srcs[key], _ = import_lod0(key, M_LINK_WT if lk['ld']['wt'] else M_LINK, 'linksrc_%d' % len(link_srcs))

for idx, pr in LAY.rooms.items():
    r = rooms[idx]
    r['ob'].matrix_world = Matrix.Translation(Vector(pr['t'])) @ Matrix.Rotation(math.radians(90 * pr['k']), 4, 'Z')
    put(r['ob'], C_ROOMS)

link_objs = []
for n, lk in enumerate(LAY.links):
    o = bpy.data.objects.new('link_%d_%s_%s' % (n + 1, rooms[lk['X']]['id'], rooms[lk['Y']]['id']), link_srcs[lk['ld']['fbx']].data)
    o.matrix_world = Matrix.Translation(Vector(lk['tr'])) @ Matrix.Rotation(math.radians(lk['th']), 4, 'Z')
    put(o, C_LINKS)
    link_objs.append(o)

nplug = 0
plugs_report = []
for idx, pr in LAY.rooms.items():
    for i, ow in enumerate(pr['outs']):
        if (idx, i) in LAY.used or not plug_srcs:
            continue
        src = plug_srcs[nplug % len(plug_srcs)]
        nplug += 1
        p = bpy.data.objects.new('plug_%s_o%d_%s' % (rooms[idx]['id'], ow['idx'], src.name[8:]), src.data)
        p.matrix_world = Matrix.Translation(Vector((ow['x'], ow['y'], ow['z']))) @ Matrix.Rotation(math.radians(ow['ang']) - math.pi / 2.0, 4, 'Z')
        put(p, C_PLUGS)
        plugs_report.append(dict(room=rooms[idx]['id'], outlet=ow['idx'], variant=src.name[8:]))

# ---- tile rectangles, link rectangles, grid, labels
g_top = max(pr['t'][2] for pr in LAY.rooms.values()) + 16.0
allx, ally = [], []
for idx, pr in LAY.rooms.items():
    x0, y0, x1, y1 = pr['rect']
    allx += [x0, x1]
    ally += [y0, y1]
for lk in LAY.links:
    for c in link_corners(lk['ld'], lk['th'], lk['tr']):
        allx.append(c[0])
        ally.append(c[1])
GX0, GX1 = math.floor(min(allx) / TILE) * TILE - 2 * TILE, math.ceil(max(allx) / TILE) * TILE + 2 * TILE
GY0, GY1 = math.floor(min(ally) / TILE) * TILE - 2 * TILE, math.ceil(max(ally) / TILE) * TILE + 2 * TILE
zg = g_top - 1.0
for i in range(int((GX1 - GX0) / TILE) + 1):
    strip(GX0 + i * TILE, GY0, GX0 + i * TILE, GY1, zg, 0.08, m_grid, 'gx', C_GRID)
for j in range(int((GY1 - GY0) / TILE) + 1):
    strip(GX0, GY0 + j * TILE, GX1, GY0 + j * TILE, zg, 0.08, m_grid, 'gy', C_GRID)
for idx, pr in LAY.rooms.items():
    x0, y0, x1, y1 = pr['rect']
    poly([(x0, y0), (x1, y0), (x1, y1), (x0, y1)], zg + 0.1, 0.3, m_rect, 'fp_' + rooms[idx]['id'], C_GRID)
    poly([(x0 + TILE, y0 + TILE), (x1 - TILE, y0 + TILE), (x1 - TILE, y1 - TILE), (x0 + TILE, y1 - TILE)], zg + 0.1, 0.2, m_ring, 'ring_' + rooms[idx]['id'], C_GRID)
    label('%s  %dx%d tiles  rot %d  dz %+.1f' % (rooms[idx]['id'], round((x1 - x0) / TILE), round((y1 - y0) / TILE), 90 * pr['k'], pr['t'][2]),
          Vector(((x0 + x1) / 2, (y0 + y1) / 2, g_top)), 2.4, m_txt, C_LABELS, 'room_label')
for n, lk in enumerate(LAY.links):
    cs = link_corners(lk['ld'], lk['th'], lk['tr'])
    poly(cs, zg + 0.2, 0.3, m_lrect, 'linkrect_%d' % (n + 1), C_RECTS)
    mid = Vector((sum(c[0] for c in cs) / 4, sum(c[1] for c in cs) / 4, g_top))
    label('link %d  %s %s %+.0f  res %+.1f' % (n + 1, '%02d' % lk['ld']['no'], 'WT' if lk['ld']['wt'] else 'CP', lk['ld']['bend'], lk['res']), mid, 1.8, m_txt, C_LABELS, 'link_label')

# ---- report
def side_of(ang):
    a = ang % 360.0
    return 'E' if a < 45 or a >= 315 else 'N' if a < 135 else 'W' if a < 225 else 'S'


sides = {'N': 0, 'E': 0, 'S': 0, 'W': 0}
lrep = []
zs = []
for n, lk in enumerate(LAY.links):
    first, second = ('A', 'B') if lk['orient'] == 0 else ('B', 'A')
    ow = LAY.rooms[lk['X']]['outs'][lk['i']]
    s2 = lk['ld']['s'][second]
    px, py = rot2(s2['p'][0], s2['p'][1], lk['th'])
    z2 = s2['p'][2] + lk['tr'][2]
    oy = LAY.rooms[lk['Y']]['outs'][lk['j']]
    sides[side_of(ow['ang'])] += 1
    sides[side_of(oy['ang'])] += 1
    zs += [ow['z'], oy['z']]
    dzr = LAY.rooms[lk['Y']]['t'][2] - LAY.rooms[lk['X']]['t'][2]
    lrep.append(dict(n=n + 1, roomX=rooms[lk['X']]['id'], outX=ow['idx'], roomY=rooms[lk['Y']]['id'], outY=oy['idx'], link_socket_on_X=first, orientation=lk['orient'],
                     room_Y_rot_deg=90 * LAY.rooms[lk['Y']]['k'], residual_yaw_deg=round(lk['res'], 1), rule_ok=abs(lk['res']) <= MAXRES, piece=lk['ld']['piece'], link_bend_deg=lk['ld']['bend'], link_fbx=lk['ld']['fbx'], floor_z_X=round(ow['z'], 2), floor_z_Y=round(oy['z'], 2),
                     piece_no=lk['ld']['no'], walk_through=lk['ld']['wt'], room_dz_between=round(dzr, 2), dz_flag=abs(dzr) > 3.0, heading_X_deg=round(ow['ang'], 1), heading_Y_deg=round(oy['ang'], 1), rect=[(round(c[0], 1), round(c[1], 1)) for c in link_corners(lk['ld'], lk['th'], lk['tr'])]))
# final overlap audit of the placed layout (all pairs)
audit = []
items = list(LAY.links)
for a in range(len(items)):
    for b in range(a + 1, len(items)):
        pa = items[a]['pts_out']
        m = in_link_rect(pa, items[b]['ld'], items[b]['th'], items[b]['tr'])
        if m.any():
            pp = pa[m]
            own = in_rect(pp, LAY.rooms[items[b]['X']]['rect']) | in_rect(pp, LAY.rooms[items[b]['Y']]['rect'])
            ar = (~own).sum() * 0.25
            if ar > OVERLAP_M2:
                audit.append(('link %d' % (a + 1), 'link %d' % (b + 1), round(ar, 1)))
    for idx, pr in LAY.rooms.items():
        if idx in (items[a]['X'], items[a]['Y']):
            continue
        ar = in_rect(items[a]['pts_out'], pr['rect']).sum() * 0.25
        if ar > OVERLAP_M2:
            audit.append(('link %d' % (a + 1), 'room ' + rooms[idx]['id'], round(ar, 1)))
ids = list(LAY.rooms)
for a in range(len(ids)):
    for b in range(a + 1, len(ids)):
        ra, rb = LAY.rooms[ids[a]]['rect'], LAY.rooms[ids[b]]['rect']
        ox, oy_ = min(ra[2], rb[2]) - max(ra[0], rb[0]), min(ra[3], rb[3]) - max(ra[1], rb[1])
        if ox > 0.5 and oy_ > 0.5:
            audit.append(('room ' + rooms[ids[a]]['id'], 'room ' + rooms[ids[b]]['id'], round(ox * oy_, 1)))
gaps = []
for (r_, o_) in sorted(LAY.used):
    for (r2, o2) in sorted(LAY.used):
        if r_ == r2 and o_ < o2:
            a_, b_ = LAY.rooms[r_]['outs'][o_], LAY.rooms[r2]['outs'][o2]
            gaps.append(dict(room=rooms[r_]['id'], outlets=[a_['idx'], b_['idx']], gap_m=round(math.hypot(a_['x'] - b_['x'], a_['y'] - b_['y']), 1)))
# chain rule audit + grid error
cpc = {}
wtc = {}
for lk in LAY.links:
    for rr in (lk['X'], lk['Y']):
        (wtc if lk['ld']['wt'] else cpc)[rr] = (wtc if lk['ld']['wt'] else cpc).get(rr, 0) + 1
chain = dict(rule='no room has two crouch/prone links (so every path of >=2 links contains a walk-through link)',
             rooms_with_two_cp=[rooms[i]['id'] for i, c in cpc.items() if c >= 2], rule_ok=not any(c >= 2 for c in cpc.values()),
             rooms_without_walkthrough_link=[rooms[i]['id'] for i in LAY.rooms if not wtc.get(i)],
             walk_through_links=[l['n'] for l in lrep if l['walk_through']], crouch_prone_links=[l['n'] for l in lrep if not l['walk_through']],
             pieces_used=sorted(l['piece_no'] for l in lrep), all_pieces_used=sorted(l['piece_no'] for l in lrep) == list(range(1, 11)))
# walk-through connected groups: rooms joined by walk-through links (standing region)
par = {i: i for i in LAY.rooms}
def fnd(a):
    while par[a] != a:
        par[a] = par[par[a]]
        a = par[a]
    return a
for lk in LAY.links:
    if lk['ld']['wt']:
        par[fnd(lk['X'])] = fnd(lk['Y'])
grp = {}
for i in LAY.rooms:
    grp.setdefault(fnd(i), []).append(rooms[i]['id'])
chain['standing_groups'] = list(grp.values())
snaps = {}
for i, pr in LAY.rooms.items():
    snaps[rooms[i]['id']] = round(snap_err(i, pr['k'], pr['t']), 2)
rep = dict(chain_check=chain, grid_error_m=snaps, rooms=[dict(id=rooms[i]['id'], rot_deg=90 * pr['k'], dz=round(pr['t'][2], 2), origin=[round(pr['t'][0], 2), round(pr['t'][1], 2)],
                       tiles=[round((pr['rect'][2] - pr['rect'][0]) / TILE), round((pr['rect'][3] - pr['rect'][1]) / TILE)], outlets=len(pr['outs']),
                       used=sorted(rooms[i]['outs'][o]['idx'] for (r_, o) in LAY.used if r_ == i)) for i, pr in LAY.rooms.items()],
           links=lrep, plugs=plugs_report, overlaps_audit=audit, used_outlet_gaps_same_room=gaps, link_ends_per_world_side=sides, floor_z_range=[round(min(zs), 2), round(max(zs), 2)] if zs else None,
           room_dz_range=[round(min(pr['t'][2] for pr in LAY.rooms.values()), 2), round(max(pr['t'][2] for pr in LAY.rooms.values()), 2)],
           rule_breaks=[l['n'] for l in lrep if not l['rule_ok']], problems=problems, pair_table=table, pair_table_straight_only=table_straight,
           note='room footprints are not grid aligned: they sit where the link sockets put them')
json.dump(rep, open(os.path.join(OUT, 'layout_links_report.json'), 'w'), indent=1)
log('links:', [(l['roomX'], l['outX'], l['roomY'], l['outY'], l['residual_yaw_deg']) for l in lrep])
log('overlaps:', audit, 'sides:', sides, 'floor z range:', rep['floor_z_range'])

# ---- renders
sc.render.engine = 'BLENDER_WORKBENCH'
sh = sc.display.shading
sh.light, sh.color_type = 'STUDIO', 'MATERIAL'
sh.show_cavity, sh.cavity_type = True, 'BOTH'
sh.show_backface_culling = False
sc.view_settings.view_transform = 'Standard'
sc.render.image_settings.file_format = 'PNG'
sc.render.resolution_x, sc.render.resolution_y = 2000, 1500
w = bpy.data.worlds.new('w')
w.color = (0.96, 0.96, 0.98)
sc.world = w
cd = bpy.data.cameras.new('cam')
co = bpy.data.objects.new('cam', cd)
sc.collection.objects.link(co)
sc.camera = co
cx_, cy_ = (GX0 + GX1) / 2, (GY0 + GY1) / 2
span = max(GX1 - GX0, GY1 - GY0)


def shot(fname, loc, tgt, lens=24.0, ortho=None, xray=False, clip=0.05):
    sh.show_xray = xray
    sh.xray_alpha = 0.35
    cd.type = 'ORTHO' if ortho else 'PERSP'
    if ortho:
        cd.ortho_scale = ortho
    else:
        cd.lens = lens
    cd.clip_start, cd.clip_end = clip, 3000
    co.location = Vector(loc)
    d = Vector(tgt) - Vector(loc)
    co.rotation_euler = d.to_track_quat('-Z', 'Y').to_euler() if abs(d.normalized().z) < 0.999 else (0, 0, 0)
    sc.render.filepath = os.path.join(OUT, fname)
    bpy.ops.render.render(write_still=True)


def keep_cam(name, loc, tgt, ortho=None, lens=24.0):
    c2 = bpy.data.cameras.new(name)
    c2.type = 'ORTHO' if ortho else 'PERSP'
    if ortho:
        c2.ortho_scale = ortho
    else:
        c2.lens = lens
    c2.clip_end = 3000
    o2 = bpy.data.objects.new(name, c2)
    sc.collection.objects.link(o2)
    o2.location = Vector(loc)
    d = Vector(tgt) - Vector(loc)
    o2.rotation_euler = d.to_track_quat('-Z', 'Y').to_euler() if abs(d.normalized().z) < 0.999 else (0, 0, 0)


shot('layout_links_plan_xray.png', (cx_, cy_, g_top + 200), (cx_, cy_, 0), ortho=span * 1.02, xray=True)
shot('layout_links_plan_solid.png', (cx_, cy_, g_top + 200), (cx_, cy_, 0), ortho=span * 1.02, xray=False)
shot('layout_links_aerial.png', (cx_ - span * 0.5, GY0 - span * 0.6, span * 0.65), (cx_, cy_, 0), lens=26.0)
keep_cam('Cam_Top', (cx_, cy_, g_top + 200), (cx_, cy_, 0), ortho=span * 1.02)
keep_cam('Cam_Aerial', (cx_ - span * 0.5, GY0 - span * 0.6, span * 0.65), (cx_, cy_, 0), lens=26.0)
lab = bpy.data.collections.get('Labels')
lab.hide_render = True
C_RECTS.hide_render = True
bpy.context.view_layer.update()
dg = bpy.context.evaluated_depsgraph_get()


def seam_views(tag, ow, link_name):
    """Eye height view and a view 0.45 m in front of the nearest rock of the link, from a camera spot in the room that sees the link first (not another link,
    a plug or the room wall): candidates at several distances, sideways offsets and heights; the first one whose line of sight to the opening ends on this
    link, more than 2.5 m away, wins."""
    ang = math.radians(ow['ang'])
    out = Vector((math.cos(ang), math.sin(ang), 0.0))
    side = Vector((-out.y, out.x, 0.0))
    fl = Vector((ow['x'], ow['y'], ow['z']))
    tgt = fl + out * 1.5 + Vector((0, 0, 1.2))
    best = None
    for dist in (14.0, 11.0, 8.5, 6.5, 5.0):
        for lat in (0.0, 2.5, -2.5, 5.0, -5.0):
            for hgt in (1.6, 3.0, 4.5):
                cam = fl - out * dist + side * lat + Vector((0, 0, hgt))
                d = tgt - cam
                dl = d.length
                hit, loc_, nrm, idx_, hob, _ = sc.ray_cast(dg, cam, d.normalized(), distance=dl + 12.0)
                if not hit or hob is None:
                    continue
                hd = (loc_ - cam).length
                # camera must not sit in rock: also look backwards and sideways for a very near surface
                near = False
                for v in (-d.normalized(), side, -side, Vector((0, 0, 1))):
                    h2, l2, _, _, _, _ = sc.ray_cast(dg, cam, v, distance=0.9)
                    near = near or h2
                if near:
                    continue
                score = (hob.name == link_name and hd > 2.5, hd)
                if best is None or score > best[0]:
                    best = (score, cam, loc_, hob.name, hd)
                if score[0]:
                    break
            if best and best[0][0]:
                break
        if best and best[0][0]:
            break
    if best is None:
        cam = fl - out * 6.0 + Vector((0, 0, 3.0))
        shot('link_%s_eye.png' % tag, cam, tgt, lens=24.0)
        return dict(ok=False, note='no free camera spot found')
    _, cam, loc_, hname, hd = best
    shot('link_%s_eye.png' % tag, cam, tgt, lens=24.0)
    # close view: aim at the lobe zone in front of the opening (3.5 m room-side of the socket), 0.45 m in front of the first rock the line meets
    aim = fl - out * 3.5 + Vector((0, 0, 1.3))
    dv = (aim - cam).normalized()
    h3, l3, _, _, o3, _ = sc.ray_cast(dg, cam, dv, distance=(aim - cam).length + 10.0)
    if h3 and o3 is not None:
        loc_ = l3
        hname = o3.name
    else:
        dv = (loc_ - cam).normalized()
    cam2 = loc_ - dv * 0.45
    shot('link_%s_close.png' % tag, cam2, loc_ + dv * 1.5, lens=22.0, clip=0.03)
    return dict(ok=bool(best[0][0]), first_hit=hname, eye_cam_to_surface_m=round(hd, 1), cam_from_socket_m=round((cam - fl).length, 1),
                lobe_tip_in_front_of_socket_m=round((loc_ - fl).dot(out), 2))


views = []
for n, lk in enumerate(LAY.links):
    ow = LAY.rooms[lk['X']]['outs'][lk['i']]
    oy = LAY.rooms[lk['Y']]['outs'][lk['j']]
    views.append(dict(link=n + 1, X=seam_views('%d_%s' % (n + 1, rooms[lk['X']]['id']), ow, link_objs[n].name), Y=seam_views('%d_%s' % (n + 1, rooms[lk['Y']]['id']), oy, link_objs[n].name)))
rep['seam_views'] = views
json.dump(rep, open(os.path.join(OUT, 'layout_links_report.json'), 'w'), indent=1)
lab.hide_render = False
C_RECTS.hide_render = False
sh.show_xray = False
bpy.ops.wm.save_as_mainfile(filepath=os.path.join(OUT, 'cave_grid_layout_links.blend'), compress=True)
log('LAYOUT LINKS DONE')

"""cave_wire_port.py - offline port of the cave wire generator (Scripts/WorkbenchGame/GZ_CaveWire.c) run on the engine-test-1 layout, to check the hook / route maths before the script is run in Workbench.

  blender --factory-startup -b --python-exit-code 1 --python Docs/blender/caves/cave_wire_port.py -- [placements.json] [out_dir]
  defaults: Documents/Shashpul_cave_grid/engine_test1/placements.json, out_dir = Documents/Shashpul_cave_grid/engine_test1/wire_port

Same data and same steps as the script, in Python: reads $profile GZ_CaveRoutes.txt (the file the script reads), joins links to room outlets (socket within 3.5 m), trims the room route
where it runs beside the link route (1.2 m, at most 8 m), puts the link end in front, resamples every 1.75 m, probes the ceiling with a ray up from floor + 0.3 m at lateral offsets 0, +-0.6, +-1.2 m
(headroom window stance height .. 7 m, steep walls refused, hit moved 0.12 m along the normal turned down), halves spans that pass through rock (3 passes), splits at missing hooks, bridges gaps <= 5 m.
2026-12-20 clipping fork (on by default, env off switches): every span is checked with seg_clear (the SAGGED curve sampled every 0.15 m, BVH.find_nearest distance >= WIRE_CLEAR_M 0.06 against the rock, dip WIRE_TEST_DIP_M 0.12 at mid-span)
instead of a straight centre ray, so near-misses and concavities clip no more; WIRE_CLEARCHECK=0 restores the old test. Where no ceiling hook exists, WIRE_WALLHOOKS=1
hangs the cable from the WALL (horizontal rays from floor + 0.6 m, face must look back at the route, hook height floor + 0.4 .. 2.5 m). Subdivision passes WIRE_SUB_PASSES (6).
Rays go against the reduced engine LOD0 models of the rooms and links (the script traces the pieces' colliders: the same shapes, coarser) - plugs are not traced, as in the script.
Also checks the Enfusion transform chain (local = (x, z, y), angleY = -yaw) against the Blender placement, reports spacing, missing hooks, remaining blocked spans and whether the whole wire network is ONE connected piece
across rooms and links, and renders a plan view.
"""
import json, math, os, sys, time
import numpy as np
import bpy
from mathutils import Vector, Matrix
from mathutils.bvhtree import BVHTree

DOCS = os.path.join(os.path.expanduser('~'), 'Documents')
ET1 = os.path.join(DOCS, 'Shashpul_cave_grid', 'engine_test1')
argv = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
PLACEMENTS = argv[0] if len(argv) > 0 else os.path.join(ET1, 'placements.json')
OUT = argv[1] if len(argv) > 1 else os.path.join(ET1, 'wire_port')
ROUTES = os.path.join(DOCS, 'My Games', 'ArmaReforgerWorkbench', 'profile', 'GZ_CaveRoutes.txt')
LOD = int(os.environ.get('WIRE_LOD', '0'))
SPACING, MAXGAP, OFFSET, REACH, MAXHEAD, JOIN_R = 1.75, 5.0, 0.12, 10.0, 7.0, 3.5
# 2026-12-20 clipping fork: a straight centre ray between two hooks misses the sagged cable and near-misses; the clearance test
# samples the sagged curve (parabola, dip DIP at mid-span) and demands MARGIN of free space to the rock at every sample.
CLEAR = os.environ.get('WIRE_CLEARCHECK', '1') == '1'    # 0 = the old straight-ray test only
DIP = float(os.environ.get('WIRE_TEST_DIP_M', '0.12'))    # assumed cable sag at mid-span (the old report used the same 12 cm)
MARGIN = float(os.environ.get('WIRE_CLEAR_M', '0.06'))    # cable radius + skin the test keeps free
WALLHOOKS = os.environ.get('WIRE_WALLHOOKS', '1') == '1'  # wall hooks where the ceiling refuses (steep wall / overhang)
SUBPASS = int(os.environ.get('WIRE_SUB_PASSES', '6'))     # subdivision passes (was 4; the clearance test catches more)
os.makedirs(OUT, exist_ok=True)
T0 = time.time()
LOG = []


def log(*a):
    s = ' '.join(str(x) for x in a)
    LOG.append(s)
    print('[%5.1fs] %s' % (time.time() - T0, s), flush=True)


# ------------------------------------------------------------------------------------------------ route file (same parser as GZ_CaveRouteDb.Load)
class Piece:
    pass


def load_routes(path):
    pieces, cur, route = {}, None, None
    for line in open(path, encoding='utf-8'):
        line = line.strip()
        if not line or line.startswith('#'):
            continue
        f = line.split(';')
        if f[0] == 'PIECE':
            cur = Piece()
            cur.name, cur.room, cur.socks, cur.routes = f[1], f[2] == 'room', [], []
            pieces[cur.name] = cur
            route = None
        elif f[0] == 'SOCK' and cur:
            cur.socks.append((f[1], np.array([float(f[2]), float(f[3]), float(f[4])])))
        elif f[0] == 'ROUTE' and cur:
            route = dict(frm=f[1], to=f[2], stance=f[3], pts=[])
            cur.routes.append(route)
        elif f[0] == 'P' and route is not None:
            route['pts'].append(np.array([float(f[1]), float(f[2]), float(f[3])]))
    return pieces


def find_route(piece, a, b):
    for r in piece.routes:
        if (r['frm'], r['to']) == (a, b) or (r['frm'], r['to']) == (b, a):
            return r
    return None


# ------------------------------------------------------------------------------------------------ Enfusion transform chain check
def enf_world(local_b, c):
    """Blender local -> Enfusion local (x, z, y) -> Enfusion world with angleY = -yaw about the up axis, position (x, z, y); back to Blender axes for comparison"""
    x, y, z = local_b
    lx, ly, lz = x, z, y
    phi = math.radians(-c['yaw'])
    wx = lx * math.cos(phi) + lz * math.sin(phi)
    wz = -lx * math.sin(phi) + lz * math.cos(phi)
    return np.array([wx + c['x'], wz + c['y'], ly + c['z']])      # Enfusion world (x, y_up, z) -> Blender (x, z, y)


# ------------------------------------------------------------------------------------------------ scene
pl = json.load(open(PLACEMENTS))['children']
DB = load_routes(ROUTES)
bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene
stg = ET1
SRC = {}


def load_model(model):
    if model in SRC:
        return SRC[model]
    f = os.path.join(stg, 'shell' if model.startswith('TT_Cave_Shell') else os.path.join('pieces', model), model + '.fbx')
    before = set(bpy.data.objects)
    bpy.ops.import_scene.fbx(filepath=f)
    new = [o for o in bpy.data.objects if o not in before]
    ob = next(o for o in new if o.type == 'MESH' and o.name.endswith('_LOD%d' % LOD))
    for o in new:
        if o is not ob:
            bpy.data.objects.remove(o)
    ob.parent = None
    ob.matrix_world = Matrix.Identity(4)
    SRC[model] = ob
    return ob


class World:
    pass


pieces = []
verts_all, polys_all = [], []
for c in pl:
    if c['kind'] == 'plug':
        continue
    p = World()
    p.c = c
    p.name = c['model']
    p.def_ = DB.get(p.name)
    p.M = Matrix.Translation(Vector((c['x'], c['y'], c['z']))) @ Matrix.Rotation(math.radians(c['yaw']), 4, 'Z')
    src = load_model(p.name)
    base = len(verts_all)
    for v in src.data.vertices:
        verts_all.append(p.M @ v.co)
    for poly in src.data.polygons:
        polys_all.append(tuple(base + i for i in poly.vertices))
    p.socks = [(sid, p.M @ Vector(pos)) for sid, pos in p.def_.socks] if p.def_ else []
    pieces.append(p)
BVH = BVHTree.FromPolygons([tuple(v) for v in verts_all], polys_all, epsilon=1e-6)
log('pieces', [(p.c['name'], p.name, bool(p.def_)) for p in pieces], 'tris', len(polys_all))

# transform chain check
maxd = 0.0
for p in pieces:
    if not p.def_:
        continue
    for r in p.def_.routes:
        for pt in r['pts']:
            a = np.array(p.M @ Vector(pt))
            b = enf_world(pt, p.c)
            maxd = max(maxd, float(np.abs(a - b).max()))
log('Enfusion chain (local x,z,y, angleY=-yaw) against Blender placement: max coordinate difference %.6f m' % maxd)

UP = Vector((0, 0, 1))
LAST = {}
DEBUG = os.environ.get('WIRE_DEBUG') == '1'


def trace(a, b):
    d = b - a
    L = d.length
    r = BVH.ray_cast(a, d / L, L)
    if r[0] is None:
        return None
    return r[0], r[1]


def seg_clear(a, b):
    """True when the SAGGED cable from hook a to hook b keeps MARGIN of free space to the rock the whole way.
    Samples the parabola a..b dipped DIP at the middle (the engine material sags, the old test pretended it does not)
    and asks the BVH for the distance to the nearest surface at every sample: that also catches near-misses and
    concavities that a centre ray steps over, whatever their orientation."""
    if not CLEAR:
        return trace(a, b) is None
    d = b - a
    L = d.length
    k = max(2, int(L / 0.15))
    for i in range(k + 1):
        t = i / k
        p = a + d * t
        p = Vector((p.x, p.y, p.z - DIP * 4 * t * (1 - t)))
        near = BVH.find_nearest(p)
        if near[0] is not None and near[3] < MARGIN:
            return False
    return True


def probe_hook(floor, lat, min_head, dr=None):
    """the middle first; a ceiling that is too LOW there (rock hanging into the passage, or a piece's skin) is an obstruction, not a reason to hook somewhere else:
    only 'no ceiling' or 'too high' (open shaft) lets the offsets across the route be tried"""
    for k, off in enumerate((0, 0.6, -0.6, 1.2, -1.2)):
        a = floor + lat * off + Vector((0, 0, 0.3))
        hit = trace(a, a + Vector((0, 0, REACH)))
        if not hit:
            continue
        pos, n = hit
        head = pos.z - floor.z
        if head < min_head:
            if k == 0:
                LAST['off'], LAST['head'] = None, head
                return None
            continue
        if head > MAXHEAD:
            continue
        if abs(n.z) < 0.15:
            continue
        n = n.copy()
        if n.z > 0:
            n = -n
        LAST['off'], LAST['head'] = off, head
        return pos + n.normalized() * OFFSET
    # 2026-12-20 clipping fork: no ceiling hook anywhere across the route. Where the wall is steep or overhanging the
    # cable can hang from the WALL instead: horizontal rays from floor + 0.6 m in the four lateral directions, hook on
    # the first face that looks back at the route (the sagged span to the neighbours is checked by seg_clear as usual).
    if WALLHOOKS:
        dirs = [lat, -lat]
        if dr is not None:
            dirs += [dr, -dr]
        for ray_dir in dirs:
            src = floor + Vector((0, 0, 0.6)) + ray_dir * 0.1
            if ray_dir.length < 1e-6:
                continue
            hit = trace(src, src + ray_dir.normalized() * REACH)
            if not hit:
                continue
            pos, n = hit
            if -n.dot(ray_dir.normalized()) < 0.3:    # the face must look back at the route
                continue
            if not (floor.z + 0.4 <= pos.z <= floor.z + 2.5):
                continue
            LAST['off'], LAST['head'] = 'wall', pos.z - floor.z
            STATS['wall'] += 1
            return pos + n.normalized() * OFFSET
    LAST['off'], LAST['head'] = None, None
    return None


def head_for(st):
    return {'S': 0.8, 'C': 0.8}.get(st, 0.5)


STATS = dict(missed=0, extra=0, spans=0, runs=0, wall=0)


def build_runs(poly, stance):
    n = len(poly)
    if n < 2:
        return []
    arcs = [0.0]
    for i in range(1, n):
        arcs.append(arcs[-1] + (poly[i] - poly[i - 1]).length)
    total = arcs[-1]
    if total < 0.6:
        return []

    def at(s):
        if s <= 0:
            pos, d = poly[0], poly[1] - poly[0]
        elif s >= total:
            pos, d = poly[-1], poly[-1] - poly[-2]
        else:
            i = 0
            while i < n - 2 and arcs[i + 1] < s:
                i += 1
            seg = arcs[i + 1] - arcs[i]
            t = (s - arcs[i]) / seg if seg > 1e-4 else 0
            pos, d = poly[i] + (poly[i + 1] - poly[i]) * t, poly[i + 1] - poly[i]
        d = Vector((d.x, d.y, 0))
        d = d.normalized() if d.length > 1e-4 else Vector((0, 1, 0))
        return pos.copy(), d

    mh = head_for(stance)

    def make(s):
        pos, d = at(s)
        lat = Vector((-d.y, d.x, 0))
        hook = probe_hook(pos, lat, mh, d)
        if DEBUG:
            first = trace(pos + Vector((0, 0, 0.3)), pos + Vector((0, 0, 0.3 + REACH)))
            log('   node s=%.2f floor z=%.2f off=%s head=%s centre-ray head=%s' % (s, pos.z, LAST['off'], None if LAST['head'] is None else round(LAST['head'], 2), None if not first else round(first[0].z - pos.z, 2)))
        return dict(s=s, floor=pos, hook=hook)

    steps = 1
    while steps < 400 and total / steps > SPACING:
        steps += 1
    nodes = [make(total * k / steps) for k in range(steps + 1)]
    for _ in range(SUBPASS):
        added = 0
        for j in range(len(nodes) - 2, -1, -1):
            a, b = nodes[j], nodes[j + 1]
            if a['hook'] is None or b['hook'] is None or b['s'] - a['s'] < 0.5:
                continue
            if seg_clear(a['hook'], b['hook']):
                continue
            nodes.insert(j + 1, make((a['s'] + b['s']) * 0.5))
            added += 1
            STATS['extra'] += 1
        if not added:
            break
    runs, cur, last = [], [], -1
    for m, nd in enumerate(nodes):
        if nd['hook'] is None:
            STATS['missed'] += 1
            continue
        if not cur:
            cur, last = [nd['hook']], m
            continue
        if last == m - 1:
            cur.append(nd['hook'])
        elif (cur[-1] - nd['hook']).length <= MAXGAP and seg_clear(cur[-1], nd['hook']):
            cur.append(nd['hook'])
        else:
            if len(cur) >= 2:
                runs.append(cur)
            cur = [nd['hook']]
        last = m
    if len(cur) >= 2:
        runs.append(cur)
    return runs


def route_world(p, r, reverse=False):
    pts = [p.M @ Vector(x) for x in r['pts']]
    return pts[::-1] if reverse else pts


def dist_xy_poly(pt, poly):
    best = 1e9
    for a, b in zip(poly[:-1], poly[1:]):
        ab = Vector((b.x - a.x, b.y - a.y))
        l2 = ab.dot(ab)
        t = 0 if l2 < 1e-6 else max(0, min(1, ((pt.x - a.x) * ab.x + (pt.y - a.y) * ab.y) / l2))
        best = min(best, math.hypot(pt.x - (a.x + ab.x * t), pt.y - (a.y + ab.y * t)))
    return best


def trim(poly, link, from_end):
    if len(link) < 2:
        return
    cut = 0.0
    while len(poly) > 2 and cut < 8.0:
        idx, nxt = (len(poly) - 1, len(poly) - 2) if from_end else (0, 1)
        if dist_xy_poly(poly[idx], link) > 1.2:
            break
        cut += (poly[idx] - poly[nxt]).length
        poly.pop(idx)


def joined_link(room, o):
    ow = room.socks[o][1]
    for other in pieces:
        if other.def_ is None or other.def_.room:
            continue
        for sid, s in other.socks:
            if math.hypot(s.x - ow.x, s.y - ow.y) <= JOIN_R and abs(s.z - ow.z) <= 2.0:
                return other
    return None


def link_poly(l):
    return route_world(l, l.def_.routes[0])


def link_end_near(poly, p):
    return poly[0] if (poly[0] - p).length <= (poly[-1] - p).length else poly[-1]


MAXATTACH = 6.0


def attach_end(runs, link_runs, at_start):
    """the room wire starts / ends AT the link wire's end hook: when the link end was not the first valid hook of the room run (the point above the link tip had no usable ceiling), the link's end hook is added to the room run"""
    if not runs or not link_runs:
        return
    run = runs[0] if at_start else runs[-1]
    mine = run[0] if at_start else run[-1]
    ends = [lr[0] for lr in link_runs] + [lr[-1] for lr in link_runs]
    best = min(ends, key=lambda e: (e - mine).length)
    d = (best - mine).length
    if d < 0.05:
        return
    if d <= MAXATTACH and trace(best, mine) is None:
        if at_start:
            run.insert(0, best)
        else:
            run.append(best)
        log('   attached the room wire to the link wire end (%.2f m span)' % d)
    else:
        log('   WARNING: room wire end %.2f m from the link wire end and not joined (%s)' % (d, 'rock between' if d <= MAXATTACH else 'too far'))


WIRES = {}      # piece name -> list of runs
LINKRUNS = {}   # link piece name -> its runs (built first)
for p in sorted(pieces, key=lambda q: 1 if (q.def_ and q.def_.room) else 0):
    d = p.def_
    if d is None:
        log('NO ROUTE DATA', p.name)
        continue
    runs = []
    if not d.room:
        r = d.routes[0]
        runs = build_runs(route_world(p, r), r['stance'])
        LINKRUNS[p.c['name']] = runs
        log(p.c['name'], p.name, 'route', r['stance'], 'len', len(r['pts']), 'pts ->', len(runs), 'runs', [len(x) for x in runs])
    else:
        joined = [(i, joined_link(p, i)) for i in range(len(d.socks))]
        joined = [(i, l) for i, l in joined if l]
        if not joined:
            log(p.c['name'], 'room: no link joined, no wire')
        elif len(joined) == 1:
            i, l = joined[0]
            sid = d.socks[i][0]
            r = find_route(d, sid, 'C')
            poly = route_world(p, r, r['frm'] != sid)
            lp = link_poly(l)
            trim(poly, lp, False)
            poly.insert(0, link_end_near(lp, p.socks[i][1]))
            runs = build_runs(poly, r['stance'])
            attach_end(runs, LINKRUNS.get(l.c['name'], []), True)
            log(p.c['name'], 'room stub outlet', sid, 'joined to', l.c['name'], '->', len(runs), 'runs', [len(x) for x in runs])
        else:
            for k in range(len(joined) - 1):
                (ia, la), (ib, lb) = joined[k], joined[k + 1]
                ida, idb = d.socks[ia][0], d.socks[ib][0]
                r = find_route(d, ida, idb)
                poly = route_world(p, r, r['frm'] != ida)
                lpa, lpb = link_poly(la), link_poly(lb)
                trim(poly, lpa, False)
                trim(poly, lpb, True)
                poly.insert(0, link_end_near(lpa, p.socks[ia][1]))
                poly.append(link_end_near(lpb, p.socks[ib][1]))
                rr = build_runs(poly, r['stance'])
                attach_end(rr, LINKRUNS.get(la.c['name'], []), True)
                attach_end(rr, LINKRUNS.get(lb.c['name'], []), False)
                runs += rr
                log(p.c['name'], 'room pair', ida, idb, 'joined to', la.c['name'], lb.c['name'], '->', len(rr), 'runs', [len(x) for x in rr])
    WIRES[p.c['name']] = runs

# ------------------------------------------------------------------------------------------------ checks
spans, blocked, lens = 0, [], []
for name, runs in WIRES.items():
    for ri, run in enumerate(runs):
        for a, b in zip(run[:-1], run[1:]):
            spans += 1
            lens.append((a - b).length)
            # the wire sags below the straight line: with WIRE_CLEARCHECK=1 the same clearance test that built the spans
            if not seg_clear(a, b):
                blocked.append((name, ri, [round(x, 2) for x in a], round((a - b).length, 2)))
lens = np.array(lens) if lens else np.array([0.0])
log('spans', spans, 'length min/median/max %.2f / %.2f / %.2f m' % (lens.min(), np.median(lens), lens.max()), 'missing hooks', STATS['missed'], 'extra hooks (rock between hooks)', STATS['extra'], 'wall hooks', STATS['wall'])
log('spans still blocked (sag %0.2f m, clearance %0.2f m): %d' % (DIP if CLEAR else 0.0, MARGIN if CLEAR else 0.0, len(blocked)), blocked[:8])

# run ends and the nearest end of a run of ANOTHER piece
ENDS = [(name, ri, which, run[0] if which == 0 else run[-1]) for name, runs in WIRES.items() for ri, run in enumerate(runs) for which in (0, 1)]
for name, ri, which, e in ENDS:
    best = min(((e - e2).length, n2, r2, w2) for n2, r2, w2, e2 in ENDS if n2 != name) if len(ENDS) > 1 else None
    log('run end %s run %d %s at (%.2f %.2f %.2f): nearest end of another piece %.2f m (%s run %d %s)' % (name, ri, 'first' if which == 0 else 'last', e.x, e.y, e.z, best[0], best[1], best[2], 'first' if best[3] == 0 else 'last'))

# connectivity: union-find over all hooks (consecutive in a run + hooks of different runs within 0.35 m)
hooks, owner = [], []
for name, runs in WIRES.items():
    for run in runs:
        for h in run:
            hooks.append(h)
            owner.append(name)
parent = list(range(len(hooks)))


def fnd(i):
    while parent[i] != i:
        parent[i] = parent[parent[i]]
        i = parent[i]
    return i


idx = 0
for name, runs in WIRES.items():
    for run in runs:
        for k in range(len(run) - 1):
            parent[fnd(idx + k)] = fnd(idx + k + 1)
        idx += len(run)
H = np.array([[h.x, h.y, h.z] for h in hooks]) if hooks else np.zeros((0, 3))
for i in range(len(hooks)):
    d = np.linalg.norm(H - H[i], axis=1)
    for j in np.nonzero(d < 0.35)[0]:
        parent[fnd(int(j))] = fnd(i)
comps = {}
for i in range(len(hooks)):
    comps.setdefault(fnd(i), set()).add(owner[i])
log('wire network: %d hooks, %d connected component(s): %s' % (len(hooks), len(comps), [sorted(v) for v in comps.values()]))

json.dump(dict(chain_check_m=maxd, spans=spans, span_len=[float(lens.min()), float(np.median(lens)), float(lens.max())], missed=STATS['missed'], extra=STATS['extra'],
               blocked=blocked, components=[sorted(v) for v in comps.values()], wires={k: [[[round(c, 3) for c in h] for h in run] for run in v] for k, v in WIRES.items()}),
          open(os.path.join(OUT, 'wire_port.json'), 'w'), indent=1)

# ------------------------------------------------------------------------------------------------ render: plan view, pieces see-through, wires red
import bmesh
mshell = bpy.data.materials.new('shell')
mshell.diffuse_color = (0.6, 0.6, 0.62, 1)
mred = bpy.data.materials.new('wire')
mred.diffuse_color = (0.9, 0.05, 0.05, 1)
mhook = bpy.data.materials.new('hook')
mhook.diffuse_color = (1.0, 0.7, 0.0, 1)
for p in pieces:
    o = bpy.data.objects.new(p.c['name'], SRC[p.name].data)
    o.matrix_world = p.M
    o.data.materials.clear()
    o.data.materials.append(mshell)
    sc.collection.objects.link(o)
for name, runs in WIRES.items():
    for ri, run in enumerate(runs):
        cu = bpy.data.curves.new('w%s%d' % (name, ri), 'CURVE')
        cu.dimensions = '3D'
        cu.bevel_depth = 0.07
        sp = cu.splines.new('POLY')
        sp.points.add(len(run) - 1)
        for pt, h in zip(sp.points, run):
            pt.co = (h.x, h.y, h.z, 1)
        cu.materials.append(mred)
        sc.collection.objects.link(bpy.data.objects.new('wire', cu))
        for h in run:
            me = bpy.data.meshes.new('hk')
            bm = bmesh.new()
            bmesh.ops.create_uvsphere(bm, u_segments=8, v_segments=6, radius=0.13)
            bm.to_mesh(me)
            bm.free()
            me.materials.append(mhook)
            ob = bpy.data.objects.new('hk', me)
            ob.location = h
            sc.collection.objects.link(ob)
sc.render.engine = 'BLENDER_WORKBENCH'
sh = sc.display.shading
sh.light, sh.color_type = 'STUDIO', 'MATERIAL'
sh.show_xray, sh.xray_alpha = True, 0.22
sh.show_backface_culling = False
sc.view_settings.view_transform = 'Standard'
w = bpy.data.worlds.new('w')
w.color = (0.97, 0.97, 0.98)
sc.world = w
xs = [v.x for v in verts_all]
ys = [v.y for v in verts_all]
cxy = ((min(xs) + max(xs)) / 2, (min(ys) + max(ys)) / 2)
span = max(max(xs) - min(xs), max(ys) - min(ys)) * 1.1
cd = bpy.data.cameras.new('cam')
cd.type, cd.ortho_scale, cd.clip_end = 'ORTHO', span, 1000
co = bpy.data.objects.new('cam', cd)
sc.collection.objects.link(co)
co.location = (cxy[0], cxy[1], 120)
sc.camera = co
sc.render.resolution_x, sc.render.resolution_y = 1600, 1400
sc.render.image_settings.file_format = 'PNG'
sc.render.filepath = os.path.join(OUT, 'wire_port_plan.png')
bpy.ops.render.render(write_still=True)
open(os.path.join(OUT, 'wire_port.log'), 'w').write('\n'.join(LOG))
log('DONE', sc.render.filepath)

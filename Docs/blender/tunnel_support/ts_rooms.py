"""Cables and a few lamps for every room and cave: a cable from each opening through the piece, close to its walls and
roof, clipped on, with lamps on small wall brackets.
  python ts_rooms.py                 Blender: routes and models into staging/rooms (+ rooms.json with checks)
  python ts_rooms.py install         models, lamp prefab and the child entities in the piece prefabs
  python ts_rooms.py build           the running Workbench builds the new models
TS_ONLY=a,b limits to pieces whose name contains one of these. The piece models are only read."""
import glob, hashlib, heapq, json, math, os, re, shutil, subprocess, sys

HERE = os.path.dirname(os.path.abspath(__file__))
ADDON = os.path.normpath(os.path.join(HERE, '..', '..', '..'))
STAGE = os.path.join(HERE, 'staging', 'rooms')
PLAN = os.path.join(STAGE, 'rooms.json')
ASSET_REL = 'Assets/Tunnels/TT/Support/Rooms'
PREFABS = os.path.join(ADDON, 'Prefabs', 'Tunnels', 'TT')
BLENDER = r"C:/Program Files/Blender Foundation/Blender 4.5/blender.exe"
LAMP_ET = 'Prefabs/Tunnels/TT/Support/TT_Pow_Lamp.et'
BOXES = ('TT_Room_Commander',)             # pieces that get the grid's power box
BOX_ET = '{D1B244AD4699DBAB}Prefabs/Tunnels/TT/Power/TT_PowerBox.et'
CLIPS = 2.0                                   # metres of cable between clips
BASE_LAMP = '{A55DF4C7A3F4DC1D}Prefabs/Tunnels/TT/Support/TT_Sup_Lamp.et'


def pieces():
    """(name, piece model path) of every room and cave prefab (water planes are not rooms)"""
    out = []
    for pattern in ('TT_Room*.et', 'TT_Cave_*.et'):
        for path in sorted(glob.glob(os.path.join(PREFABS, pattern))):
            name = os.path.basename(path)[:-3]
            if 'WaterPlane' in name:
                continue
            m = re.search(r'Object "\{[0-9A-F]{16}\}([^"]+)\.xob"', open(path, encoding='utf-8').read())
            if m and os.path.exists(os.path.join(ADDON, m.group(1) + '.fbx')):
                out.append((name, os.path.join(ADDON, m.group(1) + '.fbx')))
    only = [x for x in os.environ.get('TS_ONLY', '').split(',') if x]
    return [p for p in out if not only or any(x in p[0] for x in only)]


# ---------------------------------------------------------------------------------------------------------------------
# Blender

def blender_main():
    import bpy, bmesh, importlib.util
    from mathutils import Vector
    from mathutils.bvhtree import BVHTree

    spec = importlib.util.spec_from_file_location('ts_lib', os.path.join(HERE, 'ts_lib.py'))
    lib = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(lib)
    UP, DOWN = Vector((0, 0, 1)), Vector((0, 0, -1))
    SIDES = [Vector((math.cos(math.tau * i / 12), math.sin(math.tau * i / 12), 0)) for i in range(12)]
    os.makedirs(STAGE, exist_ok=True)

    def export(name, m):
        for o in list(bpy.data.objects):
            bpy.data.objects.remove(o)
        for me in list(bpy.data.meshes):
            bpy.data.meshes.remove(me)
        coll = bpy.context.scene.collection
        ob = lib.to_object(m, name + '_LOD0', coll)
        bm = bmesh.new()
        bm.from_mesh(ob.data)
        bmesh.ops.triangulate(bm, faces=bm.faces[:], quad_method='BEAUTY', ngon_method='BEAUTY')
        bm.to_mesh(ob.data)
        bm.free()
        cols = lib.collider_objects(m, name, coll)
        bpy.ops.object.select_all(action='SELECT')
        bpy.context.view_layer.objects.active = ob
        bpy.ops.export_scene.fbx(filepath=os.path.join(STAGE, name + '.fbx'), use_selection=True, object_types={'MESH', 'EMPTY'},
                                 use_mesh_modifiers=True, mesh_smooth_type='EDGE', add_leaf_bones=False, bake_anim=False, path_mode='AUTO')
        return {'materials': [s.name for s in ob.data.materials], 'colliders': [[o.name, k] for o, k in cols], 'tris': len(ob.data.polygons)}

    class Space:
        """The piece as the cable sees it"""

        def __init__(self, path):
            bpy.ops.wm.read_factory_settings(use_empty=True)
            bpy.ops.import_scene.fbx(filepath=path)
            bpy.context.view_layer.update()
            objs = list(bpy.context.scene.objects)
            vis = next(o for o in objs if o.type == 'MESH' and o.name.endswith('LOD0'))
            W = vis.matrix_world
            self.verts = [W @ v.co for v in vis.data.vertices]
            self.tree = BVHTree.FromPolygons(self.verts, [list(p.vertices) for p in vis.data.polygons])
            self.sockets = [(o.name, o.matrix_world.translation.copy()) for o in objs if o.type == 'EMPTY' and o.name.split('.')[0].isdigit()]
            self.lo = Vector([min(v[k] for v in self.verts) for k in range(3)])
            self.hi = Vector([max(v[k] for v in self.verts) for k in range(3)])

        def ray(self, o, d, dist=40.0):
            return self.tree.ray_cast(o, d, dist)

        def near(self, p):
            hit = self.tree.find_nearest(p, 3.0)
            return hit if hit[0] is not None else (None, None, None, 3.0)

        def outward(self, s):
            """The way out of the piece at a socket: the axis with the least of the model beyond it"""
            best = None
            for d in (Vector((1, 0, 0)), Vector((-1, 0, 0)), Vector((0, 1, 0)), Vector((0, -1, 0))):
                side = d.cross(UP)
                n = 0
                for v in self.verts[::7]:
                    r = v - s
                    if r.dot(d) > 0.6 and abs(r.dot(side)) < 1.5 and -1.8 < r.z < 2.0:
                        n += 1
                clear = self.ray(s - d * 0.4, d, 3.0)[0] is None
                key = (not clear, n)
                if best is None or key < best[0]:
                    best = (key, d)
            return best[1]

        def start(self, s):
            """Where the cable comes in at a socket: on the right wall seen walking in, at the tunnel cable's height or just
            under a low roof. Returns (point on the joint plane, point inside, clear point the route search starts from)"""
            d = -self.outward(s)
            right = d.cross(UP)
            floor = self.ray(s + d * 0.15, DOWN, 3.0)[0]
            fz = floor.z if floor is not None else s.z - 1.0
            height = lib.CABLE_Z
            for t in (0.05, 0.15, 0.3):
                q = s + d * t
                roof = self.ray(Vector((q.x, q.y, fz + 0.4)), UP, 6.0)[0]
                if roof is not None:
                    height = min(height, max(0.5, roof.z - fz - 0.1))
            off = lib.CABLE_X
            for t in (0.05, 0.15, 0.3, 0.4):
                at = s + d * t
                hit = self.ray(Vector((at.x, at.y, fz + height)), right, 2.5)[0]
                if hit is not None:
                    off = min(off, (hit - Vector((at.x, at.y, fz + height))).length - 0.045)
            base = Vector((s.x, s.y, fz + height)) + right * max(off, 0.0)
            p, q = base, base + d * 0.4
            tries = [(t + u + v, t, u, v) for t in (0.0, 0.2, 0.4, 0.7, 1.0) for u in (0.0, 0.15, 0.3, 0.5, 0.7)
                     for v in (0.0, 0.15, 0.35, 0.6)]
            for least in (0.12, 0.08):
                for _, t, u, v in sorted(tries):
                    a = q + d * t - right * u - UP * v
                    if self.near(a)[3] >= least and clear(self, q, a) and self.ray(a, DOWN)[0] is not None and self.ray(a, UP)[0] is not None:
                        return p, q, a
            return p, q, q

    def route(space, start, goals, step):
        """A* through the air of the piece from start to any of goals (points). Walls and a good height are cheap.
        Without goals: the way to the point farthest along from start (30 m at most), for dead ends"""
        cells = {}
        origin = start.copy()

        def pos(c):
            return origin + Vector((c[0] * step, c[1] * step, c[2] * step))

        def info(c):
            """None if the cable cannot be there, else the cost factor"""
            if c not in cells:
                p = pos(c)
                cost = None
                if all(space.lo[k] - 0.1 <= p[k] <= space.hi[k] + 0.1 for k in range(3)):
                    dist = space.near(p)[3]
                    if dist >= 0.07:
                        down, up = space.ray(p, DOWN), space.ray(p, UP)
                        if down[0] is not None and up[0] is not None:
                            height, room = down[3], down[3] + up[3]
                            want = min(1.95, max(0.25, room - 0.15))
                            cost = 1.0 + 5.0 * max(0.0, dist - 0.25) + 1.2 * abs(height - want)
                cells[c] = cost
            return cells[c]

        def h(c):
            if not goals:
                return 0.0
            p = pos(c)
            return 1.7 * min((p - g).length for g in goals)        # greedy: big pieces stay searchable

        first = (0, 0, 0)
        best, came, todo, seen = {first: 0.0}, {}, [(h(first), first)], 0
        reach, deepest = {first: 0.0}, first
        moves = [(x, y, z) for x in (-1, 0, 1) for y in (-1, 0, 1) for z in (-1, 0, 1) if x or y or z]
        while todo and seen < 400000:
            _, c = heapq.heappop(todo)
            seen += 1
            p = pos(c)
            near_goal = next((g for g in goals if (p - g).length < step * 1.8 and clear(space, p, g)), None)
            if near_goal is not None:
                path = [near_goal, p]
                while c in came:
                    c = came[c]
                    path.append(pos(c))
                return path[::-1]
            for m in moves:
                n = (c[0] + m[0], c[1] + m[1], c[2] + m[2])
                factor = info(n)
                if factor is None:
                    continue
                q = pos(n)
                length = (q - p).length
                g = best[c] + length * factor
                if g >= best.get(n, 1e18):
                    continue
                if space.ray(p, (q - p) / length, length)[0] is not None:
                    continue
                best[n], came[n] = g, c
                reach[n] = reach[c] + length
                if not goals and reach[n] > 30.0:
                    continue
                if reach[n] > reach[deepest]:
                    deepest = n
                heapq.heappush(todo, (g + h(n), n))
        if goals or deepest == first:
            return None
        path, c = [pos(deepest)], deepest
        while c in came:
            c = came[c]
            path.append(pos(c))
        return path[::-1]

    def clear(space, a, b):
        d = b - a
        return d.length < 1e-4 or space.ray(a, d.normalized(), d.length)[0] is None

    def divide(path, every):
        """path with long segments split. Corners stay, so a clear path stays clear"""
        out = [path[0]]
        for a, b in zip(path, path[1:]):
            n = max(1, math.ceil((b - a).length / every))
            out += [a.lerp(b, i / n) for i in range(1, n + 1)]
        return out

    def thin(space, pts, head, tail):
        """points the run does not need (nearly straight, closer than 0.34 m), taken out where the shortcut is clear"""
        def off(p, a, b):
            d = b - a
            return (p - a - d * ((p - a).dot(d) / max(d.length_squared, 1e-9))).length

        out, dropped, i = pts[:head], [], head
        while i < len(pts) - tail:
            a, b = out[-1], pts[i + 1]
            if (b - a).length < 0.34 and clear(space, a, b) and all(off(p, a, b) < 0.012 for p in dropped + [pts[i]]):
                dropped.append(pts[i])
                i += 1
                continue
            out.append(pts[i])
            dropped = []
            i += 1
        return out + pts[len(pts) - tail:]

    def to_wall(space, p):
        """p moved against the nearest wall or roof, 4.5 cm off it. Open air stays open air"""
        hit, normal, _, dist = space.near(p)
        if hit is None or dist > 0.9 or dist < 1e-4:
            return p
        n = (p - hit) / dist
        if n.z > 0.7:                                  # that is the floor: look for a wall instead
            walls = [space.ray(p, d, 1.2) for d in SIDES]
            walls = [(w[3], w[0], d) for w, d in zip(walls, SIDES) if w[0] is not None]
            if not walls:
                return p
            dist, hit, d = min(walls, key=lambda w: w[0])
            n = -d
        q = hit + n * 0.045
        return q if clear(space, p, q) else p

    def hug(space, path, head, tail):
        """The A* steps turned into a cable run: against the walls, smoothed, never through them. The first head and the
        last tail points of path stay where they are. A point only moves if both its segments stay clear"""
        first, last = path[:head], path[len(path) - tail:] if tail else []
        mid = divide(path[head - 1:len(path) - tail + (1 if tail else 0)], 0.18)
        pts = first[:-1] + mid + last[1:]

        def move(i, q):
            if clear(space, pts[i - 1], q) and (i + 1 >= len(pts) or clear(space, q, pts[i + 1])):
                pts[i] = q

        stop = len(pts) - max(tail, 1)
        for _ in range(4):
            for i in range(head, stop):
                move(i, to_wall(space, pts[i]))
            for _ in range(3):
                for i in range(head, stop):
                    q = pts[i] * 0.5 + (pts[i - 1] + pts[i + 1]) * 0.25
                    hit, _, _, dist = space.near(q)
                    if dist < 0.025 and hit is not None and dist > 1e-4:
                        q = hit + (q - hit) / dist * 0.03
                    move(i, q)
        return divide(thin(space, pts, head, max(tail, 1)), 0.34)

    def lamp_spot(space, run, i):
        """A lamp on a bracket beside point i of a run: (hook, wall point) or None"""
        p = run[i]
        walls = [space.ray(p, d, 0.6) for d in SIDES]
        walls = [(w[3], w[0], d) for w, d in zip(walls, SIDES) if w[0] is not None]
        if not walls:
            return None
        _, wall, d = min(walls, key=lambda w: w[0])
        down = space.ray(p, DOWN, 6.0)
        if down[0] is None:
            return None
        floor = down[0].z
        n = -d
        base = wall + n * 0.24
        up = space.ray(Vector((base.x, base.y, floor + 0.4)), UP, 6.0)
        roof = up[0].z if up[0] is not None else floor + 6.0
        hook_z = min(floor + 2.12, roof - 0.03)
        if hook_z - floor < 1.85:
            return None
        hook = Vector((base.x, base.y, hook_z))
        if space.near(hook - UP * 0.13)[3] < 0.09:
            return None
        at_wall = space.ray(hook, d, 0.7)
        if at_wall[0] is None:
            return None
        return hook, at_wall[0], n

    def on_wall(space, a, b, n, lift=0.015, steps=7):
        """points from a to b laid onto the wall whose face looks along n"""
        out = [a]
        for i in range(1, steps):
            q = a.lerp(b, i / steps)
            hit = space.ray(q + n * 0.3, -n, 0.8)[0]
            out.append(hit + n * lift if hit is not None else q)
        out.append(b)
        return out

    def box_spot(space, runs):
        """The best bit of wall of the room itself for the power box (0.75 x 1.42 m, 13 cm deep): flat, away from the
        openings, not far from the cable. (origin, normal, unevenness, nearest cable point, depths of the wall)"""
        mid = Vector((sum(s.x for _, s in space.sockets), sum(s.y for _, s in space.sockets), 0)) / len(space.sockets)
        floor = space.ray(Vector((mid.x, mid.y, 1.0)), DOWN, 4.0)[0]
        fz = floor.z if floor is not None else 0.0
        cable = [p for run in runs for p in run]
        best = None
        for k in range(180):
            a = math.tau * k / 180
            hit = space.ray(Vector((mid.x, mid.y, fz + 0.9)), Vector((math.cos(a), math.sin(a), 0)), 8.0)[0]
            if hit is None or any(Vector((hit.x - s.x, hit.y - s.y)).length < 2.0 for _, s in space.sockets):
                continue
            for turn in range(-30, 31, 6):
                na = a + math.pi + math.radians(turn)
                n = Vector((math.cos(na), math.sin(na), 0))
                side = n.cross(UP)
                start = Vector((hit.x, hit.y, fz + 0.25))
                depth = []
                for u in (-0.36, -0.18, 0.0, 0.18, 0.36):
                    for v in (-0.07, 0.28, 0.64, 0.99, 1.34):
                        h = space.ray(start + n * 0.6 + side * u + UP * v, -n, 1.0)
                        depth.append(0.6 - h[3] if h[0] is not None else None)
                if None in depth or space.ray(start + n * (max(depth) + 0.02) + UP * 0.7, n, 1.2)[0] is not None:
                    continue
                deep = sorted(depth)
                rough = deep[-1] - deep[0]
                tap = min(cable, key=lambda q: (q - start - UP * 1.4).length)
                score = rough + 0.015 * (tap - start - UP * 1.4).length
                if best is None or score < best[0]:
                    # the back sits so that nothing floats by much and little earth stands through the front
                    best = (score, start + n * (deep[len(deep) // 6]), n, rough, tap, deep)
        return best[1:] if best else None

    plan = json.load(open(PLAN)) if os.environ.get('TS_ONLY') and os.path.exists(PLAN) else {}
    for name, path in pieces():
        space = Space(path)
        ends = [space.start(s) for _, s in sorted(space.sockets)]
        if not ends:
            print('ROOM', name, 'NO SOCKETS', flush=True)
            continue
        runs, tree_pts, failed = [], [], []
        for k in range(1, len(ends)):
            p, q, a = ends[k]
            goals = tree_pts[::3] if tree_pts else [ends[0][2]]
            way = None
            for step in (0.25, 0.14):
                way = route(space, a, goals, step)
                if way:
                    break
            if not way:
                failed.append(k + 1)
                continue
            if tree_pts:
                run = hug(space, [p, q] + way, 1, 0)
            else:
                run = hug(space, [p, q] + way + [ends[0][1], ends[0][0]], 1, 1)
            runs.append(run)
            tree_pts += run
        if len(ends) == 1:                       # a dead end: on to its deepest point, ending on the wall there
            p, q, a = ends[0]
            way = route(space, a, [], 0.25)
            if not way or (way[-1] - a).length < 2.0:
                way = route(space, a, [], 0.14) or way
            if way:
                end = to_wall(space, way[-1])
                if clear(space, way[-1], end):
                    way.append(end)
                runs.append(hug(space, [p, q] + way, 1, 0))
        if failed:
            for k in failed:
                print('NOROUTE', name, k, [round(c, 2) for c in ends[k - 1][2]], 'near %.2f' % space.near(ends[k - 1][2])[3], flush=True)
        if not runs:
            print('ROOM', name, 'NO ROUTE', flush=True)
            continue

        total = sum((b - a).length for r in runs for a, b in zip(r, r[1:]))
        dug = name.startswith('TT_Room') and 'Drip' not in name
        want = (2 if total > 11 else 1) if dug else min(4, max(1, round(total / 14.0)))
        flat = [(ri, i) for ri, r in enumerate(runs) for i in range(len(r))]
        lamps = []
        for k in range(want):
            aim = int(len(flat) * (k + 0.5) / want)
            for shift in sorted(range(-60, 61), key=abs):
                j = aim + shift
                if not (0 <= j < len(flat)):
                    continue
                ri, i = flat[j]
                if i < 3 or i > len(runs[ri]) - 4:
                    continue
                spot = lamp_spot(space, runs[ri], i)
                if spot and all((spot[0] - l[0]).length > 3.0 for l in lamps):
                    lamps.append((spot[0], spot[1], spot[2], runs[ri][i]))
                    break

        m = lib.Mesh()
        crossing = floating = points = 0
        for pts in runs:
            along = [0.0]
            for a, b in zip(pts, pts[1:]):
                along.append(along[-1] + (b - a).length)
            tube_pts = [p.copy() for p in pts]
            for i in range(1, len(pts) - 1):          # a little sag between clips
                u = (along[i] % CLIPS) / CLIPS
                q = pts[i] - UP * (0.035 * 4 * u * (1 - u))
                if space.near(q)[3] > 0.02 and clear(space, pts[i], q):
                    tube_pts[i] = q
            lib.tube(m, tube_pts, 0.007, 6, lib.CABLE, caps=True)
            lib.tube(m, [p - UP * 0.014 for p in tube_pts], 0.0045, 4, lib.CABLE, caps=True)
            held = 0.0
            for i in range(len(pts)):                 # clips where a wall is at hand
                if along[i] < held:
                    continue
                held = (math.floor(along[i] / CLIPS) + 1) * CLIPS
                hit, _, _, dist = space.near(pts[i])
                if hit is not None and 1e-4 < dist < 0.16:
                    n = pts[i] - hit
                    n.z = 0
                    if n.length > 0.02:
                        lib.insulator(m, tube_pts[i], n.normalized(), dist + 0.04)
            for a, b in zip(pts, pts[1:]):
                points += 1
                crossing += not clear(space, a, b)
                floating += space.near(a)[3] > 0.35
        for hook, wall, n, tap in lamps:              # iron arm from the wall, and the feed from the cable to the hook
            lib.tube(m, [wall - n * 0.03 + UP * 0.012, hook + UP * 0.012], 0.008, 6, lib.IRON, caps=True)
            lib.tube(m, [wall - n * 0.02 - UP * 0.1, hook - n * 0.07 + UP * 0.006], 0.006, 6, lib.IRON, caps=True)
            feed = on_wall(space, tap, wall + n * 0.022 + UP * 0.02, n) + [hook + UP * 0.026, hook + UP * 0.002]
            lib.tube(m, feed, 0.0055, 6, lib.CABLE, caps=True)

        box = None
        if name in BOXES:
            spot = box_spot(space, runs)
            if spot:
                origin, n, rough, tap, deep = spot
                top = origin + UP * 1.34 + n * 0.07
                above = top + UP * 0.12 + n * 0.08
                way = route(space, above, [tap], 0.14) if (tap - top).length > 0.3 else None
                branch = hug(space, [top, above] + way, 2, 0) if way else [top, top + UP * 0.08, tap]
                lib.tube(m, [top - UP * 0.01] + branch, 0.007, 6, lib.CABLE, caps=True)
                yaw = math.degrees(math.atan2(n.x, n.y))
                box = [round(origin.x, 3), round(origin.z, 3), round(origin.y, 3), round(yaw, 1)]
                print('BOX', name, box, 'wall uneven %.2f m, back %.2f..%.2f m around the surface' % (
                    rough, deep[0] - deep[len(deep) // 6], deep[-1] - deep[len(deep) // 6]), flush=True)
            else:
                print('BOX', name, 'NO SPOT', flush=True)
        info = export('TT_Pow_' + name[3:], m)
        # engine space: x, up, z
        info.update({'box': box, 'lamps': [[round(h.x, 3), round(h.z, 3), round(h.y, 3)] for h, _, _, _ in lamps],
                     'length': round(total, 1), 'openings': len(space.sockets), 'failed': failed,
                     'crossing': crossing, 'floating': floating, 'points': points,
                     'runs': [[[round(c, 3) for c in p] for p in r] for r in runs]})
        plan[name] = info
        json.dump(plan, open(PLAN, 'w'))
        print('ROOM %-28s openings %d len %5.1f m lamps %d tris %5d | through rock %d, in open air %d%% %s' % (
            name, len(space.sockets), total, len(lamps), info['tris'], crossing, 100 * floating / max(points, 1),
            'NO ROUTE to opening %s' % failed if failed else ''), flush=True)

    # the lamp without the tunnel frame's feed wire (the room model brings its own)
    lib.drop_wire = lambda m, with_hull=False: None
    lamp = {}
    for stem, broken in (('TT_Pow_LampBody', False), ('TT_Pow_LampBody_Dst', True)):
        lamp[stem] = export(stem, lib.lamp_model(broken))
    json.dump(lamp, open(os.path.join(STAGE, 'lamp.json'), 'w'))
    print('ROOMS done', flush=True)


# ---------------------------------------------------------------------------------------------------------------------
# plain python

def guid(key):
    return hashlib.md5(('GZ_TT_POW_' + key).encode()).hexdigest()[:16].upper()


def install():
    sys.path.insert(0, HERE)
    import ts_install as ts
    plan = json.load(open(PLAN))
    lamp = json.load(open(os.path.join(STAGE, 'lamp.json')))
    folder = os.path.join(ADDON, *ASSET_REL.split('/'))
    os.makedirs(folder, exist_ok=True)

    def model(stem, info):
        rel = '%s/%s.xob' % (ASSET_REL, stem)
        text = ts.xob_meta(stem, dict(info, lods=[info['tris']]))
        text = text.replace('{%s}%s/%s.xob' % (ts.guid('%s/%s.xob' % (ts.ASSET_REL, stem)), ts.ASSET_REL, stem), '{%s}%s' % (guid(rel), rel))
        text = text.replace('LayerPreset "BuildingFireView"', 'LayerPreset "FireGeo"')
        meta = os.path.join(folder, stem + '.xob.meta')
        if not os.path.exists(meta):
            ts.write(meta, text)
        shutil.copy2(os.path.join(STAGE, stem + '.fbx'), os.path.join(folder, stem + '.fbx'))
        return re.search(r'Name "([^"]+)"', open(meta, encoding='utf-8').read()).group(1)

    body = model('TT_Pow_LampBody', lamp['TT_Pow_LampBody'])
    wreck = model('TT_Pow_LampBody_Dst', lamp['TT_Pow_LampBody_Dst'])
    ts.write(os.path.join(ADDON, *LAMP_ET.split('/')), '\n'.join([
        'GenericEntity : "%s" {' % BASE_LAMP, ' ID "%s"' % guid('lamp.id'), ' components {',
        '  MeshObject "{EF4A5A486AF59588}" {', '   Object "%s"' % body, '  }',
        '  SCR_DestructionMultiPhaseComponent "{5E0E9BF953CA58A4}" {', '   m_aDamagePhases {',
        '    SCR_DamagePhaseData "{FF550315C8F515B0}" {', '     m_PhaseModel "%s"' % wreck, '    }', '   }', '  }', ' }', '}', '']))
    ts.write(os.path.join(ADDON, *LAMP_ET.split('/')) + '.meta', ts.meta(LAMP_ET, 'EntityTemplateResourceClass'), keep=True)
    lamp_ref = re.search(r'Name "([^"]+)"', open(os.path.join(ADDON, *LAMP_ET.split('/')) + '.meta', encoding='utf-8').read()).group(1)

    for name, info in sorted(plan.items()):
        wire = model('TT_Pow_' + name[3:], info)
        path = os.path.join(PREFABS, name + '.et')
        raw = open(path, 'rb').read().decode('utf-8')
        nl = '\r\n' if '\r\n' in raw else '\n'
        text = raw.replace('\r\n', '\n').rstrip('\n')
        ids = [guid('%s.child%d' % (name, i)) for i in range(12)]
        # take out what an earlier run put in: whole child blocks (indent 2) that carry one of our IDs
        lines, out, i = text.split('\n'), [], 0
        while i < len(lines):
            if lines[i].startswith('  ') and not lines[i].startswith('   ') and lines[i].endswith('{'):
                end = lines.index('  }', i)
                if any('ID "%s"' % x in l for x in ids for l in lines[i:end]):
                    i = end + 1
                    continue
            out.append(lines[i])
            i += 1
        kids = ['  GenericEntity {', '   ID "%s"' % ids[0], '   components {', '    MeshObject "{%s}" {' % guid(name + '.wiremesh'),
                '     Object "%s"' % wire, '    }', '   }', '  }']
        for n, c in enumerate(info['lamps']):
            kids += ['  GenericEntity : "%s" {' % lamp_ref, '   ID "%s"' % ids[n + 1], '   coords %g %g %g' % tuple(c), '  }']
        if info.get('box'):
            b = info['box']
            kids += ['  GenericEntity : "%s" {' % BOX_ET, '   ID "%s"' % ids[11], '   coords %g %g %g' % tuple(b[:3]),
                     '   angleY %g' % b[3], '  }']
        assert out[-1] == '}', path
        if len(out) >= 2 and out[-2] == ' }' and ' {' in out:            # a block of children is there already
            out = out[:-2] + kids + out[-2:]
        else:
            out = out[:-1] + [' {'] + kids + [' }', '}']
        open(path, 'wb').write((nl.join(out) + (nl if raw.endswith('\n') else '')).encode('utf-8'))
    print('installed %d pieces, %d lamps' % (len(plan), sum(len(i['lamps']) for i in plan.values())))


def build():
    src = open(os.path.join(ADDON, 'Docs', 'blender', 'red_city_castle', 'rebuild_wb.py')).read()
    g = {}
    exec('import json, os, socket, struct, sys, time\n' + src[src.index('def pascal'):src.index('def files')], g)
    import time
    folder = os.path.join(ADDON, *ASSET_REL.split('/'))
    todo = sorted(f for f in os.listdir(folder) if f.endswith('.fbx'))
    bad = []
    for f in todo:
        source = os.path.join(folder, f)
        built = source[:-4] + '.xob'
        g['call']('EMCP_WB_Resources', action='rebuild', path=ASSET_REL + '/' + f)
        end = time.time() + 90
        while time.time() < end and not (os.path.exists(built) and os.path.getmtime(built) >= os.path.getmtime(source) - 1):
            time.sleep(1)
        if not (os.path.exists(built) and os.path.getmtime(built) >= os.path.getmtime(source) - 1):
            bad.append(f)
            break
    print('built %d of %d' % (len(todo) - len(bad), len(todo)), bad or '')


if 'bpy' in sys.modules:
    blender_main()
elif sys.argv[1:2] == ['install']:
    install()
elif sys.argv[1:2] == ['build']:
    build()
else:
    sys.exit(subprocess.run([BLENDER, '--factory-startup', '-b', '--python', os.path.abspath(__file__)]).returncode)

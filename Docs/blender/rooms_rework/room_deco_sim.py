"""Tries the room decorator (GZ_RoomDeco.c) on the real room models: same rules, same tests, other random numbers.
blender -b --factory-startup --python-exit-code 1 --python room_deco_sim.py -- <rooms dir> <out dir> <seeds> [room ...]
<rooms dir>/<room>/<room>.fbx; the collider equals LOD0, so the rays hit what they hit in the engine. Seed 1 gets pictures:
own props with their real mesh, base game props as boxes of their real size. Engine space: x, y up, z = Blender x, z, y."""
import bpy, sys, os, json, math, random, time
from mathutils import Vector, Matrix
from mathutils.bvhtree import BVHTree
HERE = os.path.dirname(os.path.abspath(__file__))
ADDON = os.path.abspath(HERE + '/../../..')
sys.path.insert(0, HERE)
import room_deco_data as D
A = json.load(open(HERE + '/room_deco_assets.json'))
ARGS = sys.argv[sys.argv.index('--') + 1:]
ROOMS, OUT, SEEDS = ARGS[0], ARGS[1], int(ARGS[2])
UP = Vector((0, 1, 0))
swap = lambda v: Vector((v[0], v[2], v[1]))


def flat(v):
    v = Vector((v[0], 0, v[2]))
    return v.normalized() if v.length > 1e-6 else Vector((0, 0, 1))


class Item:
    pass


class Room:
    def __init__(s, name, fbx):
        s.name = name
        bpy.ops.wm.read_factory_settings(use_empty=True)
        bpy.ops.import_scene.fbx(filepath=fbx)
        o = bpy.data.objects[name + '_LOD0']
        s.obj, m = o, o.matrix_world
        s.bvh = BVHTree.FromPolygons([m @ v.co for v in o.data.vertices], [p.vertices[:] for p in o.data.polygons])
        s.doors = [(e.matrix_world.translation.x, e.matrix_world.translation.y) for e in bpy.data.objects if e.type == 'EMPTY']
        s.paths = [list(map(tuple, p)) for p in A['paths'][name]] + [list(p) for p in D.MORE_PATHS.get(name, [])]
        for d in s.doors:
            s.paths.append([d, min((q for p in s.paths for q in p), key=lambda q: math.dist(q, d))])

    def ray(s, a, b):
        d = b - a
        h = s.bvh.ray_cast(swap(a), swap(d.normalized()), d.length)
        if h[0] is None:
            return None, None
        n = swap(h[1])
        return swap(h[0]), (-n if n.dot(d) > 0 else n)

    def path_dist(s, x, z):
        r = 99
        for p in s.paths:
            for (ax, az), (bx, bz) in zip(p, p[1:]):
                dx, dz = bx - ax, bz - az
                t = max(0, min(1, ((x - ax) * dx + (z - az) * dz) / max(dx * dx + dz * dz, 1e-9)))
                r = min(r, math.hypot(x - ax - t * dx, z - az - t * dz))
        return r

    def eye(s, h):
        """a point over the walking line, h above its floor, and what a level ray from there hits"""
        p = s.R.choice(s.paths[:-len(s.doors)])
        k = s.R.randrange(len(p) - 1)
        t = s.R.random()
        x, z = (p[k][i] + (p[k + 1][i] - p[k][i]) * t for i in (0, 1))
        f, n = s.ray(Vector((x, 1.2, z)), Vector((x, -1, z)))
        if f is None or n.y < .7:
            return None
        a = s.R.random() * 2 * math.pi
        e, d = f + UP * h, Vector((math.cos(a), 0, math.sin(a)))
        w, n = s.ray(e, e + d * 12)
        return None if w is None else (e, d, w, n, f.y)

    # ----------------------------------------------------------------------------------------------------------------
    def fit(s, key, pos, front, on_path=False, parent=None, tol=1.0, niche=False):
        """the asset at pos (its floor point is searched), front = its +Z side; None if it does not fit"""
        a, sc = A['assets'][key], A['assets'][key]['scale']
        lo, hi = Vector(a['lo']) * sc, Vector(a['hi']) * sc
        side = UP.cross(front)
        # corners of the footprint, pivot at pos
        e = 1.0 if hi.y - lo.y < .06 else .9
        pts = [pos + side * x + front * z for x in (lo.x * e, hi.x * e) for z in (lo.z * e, hi.z * e)]
        mid = pos + side * ((lo.x + hi.x) / 2) + front * ((lo.z + hi.z) / 2)
        height = hi.y - lo.y
        it = Item()
        it.key, it.mid, it.side0, it.front0, it.hw, it.hd = key, mid, side, front, (hi.x - lo.x) / 2, (hi.z - lo.z) / 2
        size = max(it.hw, it.hd)
        if niche:
            # a niche floor is small and rarely quite level: the thing stands upright on the inner part of its foot
            ys = []
            for q in [mid] + [mid + (q - mid) * .55 for q in pts]:
                g, n = s.ray(q + UP * .1, q - UP * .2)
                if g is None or n.y < .6:
                    return s.no('ground')
                ys.append(g.y)
            if max(ys) - min(ys) > .035:
                return s.no('uneven')
            it.up, it.pos = UP, Vector((pos.x, (max(ys) + min(ys)) / 2 - lo.y, pos.z))
        elif parent:
            it.up, it.pos = parent.up, pos - parent.up * lo.y
        else:
            ys = []
            more = [(pts[i] + pts[j]) / 2 for i, j in ((0, 1), (2, 3), (0, 2), (1, 3))] if size > .45 else []
            for q in pts + [mid] + more:
                g, n = s.ray(q + UP * .3, q - UP * .45)
                if g is None or n.y < .75:
                    return s.no('ground')
                ys.append(g.y)
            if height < .06 and size > .45:
                for i in range(1, 6):
                    for j in range(1, 6):
                        q = pts[0] + (pts[2] - pts[0]) * i / 6 + (pts[1] - pts[0]) * j / 6
                        g, n = s.ray(q + UP * .3, q - UP * .45)
                        want = ys[0] + (ys[2] - ys[0]) * i / 6 + (ys[1] - ys[0]) * j / 6
                        if g is None or abs(g.y - want) > .055:
                            return s.no('step')
            sx = (ys[2] + ys[3] - ys[0] - ys[1]) / 2 / max(.05, 2 * e * it.hw)
            sz = (ys[1] + ys[3] - ys[0] - ys[2]) / 2 / max(.05, 2 * e * it.hd)
            plane = sum(ys[:4]) / 4
            twist = max(abs(ys[0] + ys[3] - ys[1] - ys[2]) / 4, abs(ys[4] - plane))
            if more:
                k = (sx * e * it.hw, sz * e * it.hd)
                twist = max(twist, *(abs(y - plane - o) for y, o in zip(ys[5:], (-k[0], k[0], -k[1], k[1]))))
            if math.hypot(sx, sz) > .2 or twist > min(.055, .02 + .03 * size) * tol:
                return s.no('uneven')
            it.up = (UP - side * sx - front * sz).normalized()
            m = Vector((mid.x, plane, mid.z))
            rise = twist if height < .06 else -min(.02, .008 + twist * .5)
            it.pos = m - side * ((lo.x + hi.x) / 2) - front * ((lo.z + hi.z) / 2)
            it.pos.y -= sx * (lo.x + hi.x) / 2 + sz * (lo.z + hi.z) / 2
            it.pos += it.up * (rise - lo.y)
        it.front = (front - it.up * front.dot(it.up)).normalized()
        it.side = it.up.cross(it.front)
        base = it.pos.y + lo.y
        it.y0, it.y1, it.top, it.lo, it.hi, it.how = base, base + height, hi.y, lo, hi, 'on' if parent else 'ground'
        it.thin = height < .06
        # nothing of the room inside it: level rays from the middle to the rim, one up
        if not parent or height > .15:
            for h in {min(.1, height * .6) + .03, height * .92 + .02}:
                c = Vector((mid.x, base + h, mid.z))
                for q in pts + [mid + side * it.hw, mid - side * it.hw, mid + front * it.hd, mid - front * it.hd]:
                    if s.ray(c, Vector((q.x, base + h, q.z)))[0] is not None:
                        return s.no('wall')
            if s.ray(Vector((mid.x, base + .04, mid.z)), Vector((mid.x, base + height + .05, mid.z)))[0] is not None:
                return s.no('ceiling')
        # doors and walking lines stay free
        if not parent and not on_path and base < s.floor + .3:
            for q in pts + [mid, (pts[0] + pts[1]) / 2, (pts[2] + pts[3]) / 2, (pts[0] + pts[2]) / 2, (pts[1] + pts[3]) / 2]:
                if s.path_dist(q.x, q.z) < D.PATH_FREE:
                    return s.no('path')
                if any(math.hypot(q.x - d[0], q.z - d[1]) < D.DOOR_FREE for d in s.doors):
                    return s.no('door')
        for o in s.items:
            if o is parent or (o.thin and o.how == 'ground' and not it.thin):
                continue
            if not (it.thin and o.thin and it.how == o.how) and (it.y0 > o.y1 - .01 or o.y0 > it.y1 - .01):
                continue
            if s.overlap(it, o):
                return s.no('taken')
        return it

    def overlap(s, a, b):
        d = b.mid - a.mid
        for ax in (a.side0, a.front0, b.side0, b.front0):
            ra = a.hw * abs(ax.dot(a.side0)) + a.hd * abs(ax.dot(a.front0))
            rb = b.hw * abs(ax.dot(b.side0)) + b.hd * abs(ax.dot(b.front0))
            if abs(d.dot(ax)) > ra + rb + .02:
                return False
        return True

    def no(s, why):
        why = s.now + ' ' + why
        s.why[why] = s.why.get(why, 0) + 1
        return None

    def turn(s, v, deg):
        a = math.radians(s.R.uniform(-deg, deg))
        return Vector((v.x * math.cos(a) + v.z * math.sin(a), 0, v.z * math.cos(a) - v.x * math.sin(a)))

    def snap(s, key, hit, front, y, heights, most):
        """pivot point for an asset with its back at the wall round hit"""
        a = A['assets'][key]
        side, near, far = UP.cross(front), -9, 9
        for k in (-.95, 0, .95):
            for h in heights:
                w = (a['hi'][0] if k > 0 else -a['lo'][0]) * a['scale'] * k
                q = Vector((hit.x, y + h, hit.z)) + side * w
                g, n = s.ray(q + front * .5, q - front * .6)
                if g is None:
                    return None
                off = (g - q).dot(front)
                near, far = max(near, off), min(far, off)
        if near - far > most:
            return None
        s.spread = near - far
        return Vector((hit.x, y, hit.z)) + front * (near + .015 - a['lo'][2] * a['scale'])

    def attempt(s, how, key, zone, extra):
        a = A['assets'][key]
        sc = a['scale']
        half = max(a['hi'][0] - a['lo'][0], a['hi'][2] - a['lo'][2]) * sc / 2
        if how in ('ON', 'ROUND'):
            ps = [i for i in s.items if i.key in extra]
            if not ps:
                return None
            p = s.R.choice(ps)
            if how == 'ON':
                w, d = (a['hi'][0] - a['lo'][0]) * sc / 2, (a['hi'][2] - a['lo'][2]) * sc / 2
                mx, mz = (p.lo.x + p.hi.x) / 2, (p.lo.z + p.hi.z) / 2
                fx, fz = max(0, p.hw - w - .02), max(0, p.hd - d - .02)
                if min(p.hw - w, p.hd - d) < -.06:
                    return s.no('too big')
                x, z = s.R.uniform(-fx, fx), s.R.uniform(-fz, fz)
                front = p.front0
                if p.key == 'Bed' and key.startswith('Pillow'):
                    x, z = fx * (p.head if hasattr(p, 'head') else 1), s.R.uniform(-.3, .3) * fz
                    front = p.side0
                if p.key == 'Bed' and key.startswith('Bolster'):
                    z = -fz
                top = p.top - (.015 if p.key == 'Bed' else 0)
                # the middle of the child over (x, z) of the parent, turned a little
                f = s.turn(front, 12 if p.key == 'Bed' else 35)
                sd = UP.cross(f)
                pos = p.pos + p.side * (mx + x) + p.front * (mz + z) + p.up * top
                pos -= sd * ((a['lo'][0] + a['hi'][0]) / 2 * sc) + f * ((a['lo'][2] + a['hi'][2]) / 2 * sc)
                return s.fit(key, pos, f, parent=p)
            if p.key == 'Table':
                d = s.turn(p.front0, 20)
            else:
                d = s.turn(p.front0, 180)
            reach = p.hw * abs(d.dot(p.side0)) + p.hd * abs(d.dot(p.front0))
            q = p.mid + d * (reach + half + s.R.uniform(.05, .22))
            q.y = p.y0
            return s.fit(key, q, s.turn(-d, 15), tol=1.5)
        if how == 'NICHE':
            # the listed spot is only a hint: rays find the floor, sides and back as they are
            ns = [n for n in s.niches if n[8] > 0]
            if not ns:
                return None
            c = s.R.choice(ns)
            front = Vector((c[3], 0, c[4]))
            side = UP.cross(front)
            m = Vector(c[:3]) + UP * .1
            b, _ = s.ray(m, m - front * .6)
            a1, _ = s.ray(m, m + side * .9)
            a2, _ = s.ray(m, m - side * .9)
            if b is None or a1 is None or a2 is None:
                return s.no('no niche')
            w, d = (a['hi'][0] - a['lo'][0]) * sc / 2, (a['hi'][2] - a['lo'][2]) * sc / 2
            f = s.turn(front, 20)
            free = ((a1 - a2).length - .03) / 2 - w
            if free < 0 or d * 2 > (m - b).dot(front) + c[6] / 2 + .08:
                return s.no('too big')
            q = m + front * max(0, d + .01 - (m - b).dot(front)) + side * ((a1 + a2) / 2 - m).dot(side) + side * s.R.uniform(-free, free)
            q -= side * ((a['lo'][0] + a['hi'][0]) / 2 * sc) + front * ((a['lo'][2] + a['hi'][2]) / 2 * sc)
            q.y = c[1]
            s.floor = -9                # up in the wall: walking lines do not matter
            it = s.fit(key, q, f, niche=True)
            if it:
                c[8] -= 1
                it.how = 'ground'
                s.why['NICHE ok'] = s.why.get('NICHE ok', 0) + 1
            return it
        h = {'WALL': .3, 'FLOOR': .4, 'FLAT': .5, 'MID': .5, 'LEDGE': s.R.uniform(.35, 1.6), 'HANG': 1.5}[how]
        e = s.eye(h)
        if not e:
            return s.no('eye')
        eye, d, hit, n, s.floor = e
        front = flat(n)
        if zone and not (zone[0] <= hit.x <= zone[2] and zone[1] <= hit.z <= zone[3]) and how not in ('FLAT', 'MID'):
            return s.no('zone')
        dist = (hit - eye).length
        if how == 'WALL':
            if abs(n.y) > .6:
                return s.no('slope')
            front = s.turn(front, 4)
            pos = s.snap(key, hit, front, s.floor, (.15, .5, max(.9, a['hi'][1] * sc)), .35)
            return s.fit(key, pos, front) if pos else s.no('no wall')
        if how == 'HANG':
            if abs(n.y) > .35:
                return s.no('slope')
            pos = s.snap(key, hit, front, s.floor + 1.0, (.0, .5, 1.0), .14)
            if not pos:
                return s.no('no wall')
            it = Item()
            lo, hi = Vector(a['lo']) * sc, Vector(a['hi']) * sc
            it.key, it.pos, it.mid, it.side, it.front, it.up = key, pos, pos, UP.cross(front), front, UP
            it.side0, it.front0, it.hw, it.hd, it.lo, it.hi, it.top = it.side, front, hi.x, .05, lo, hi, hi.y
            it.y0, it.y1, it.how, it.thin = pos.y, pos.y + hi.y, 'hang', False
            if any(o.y1 > it.y0 and s.overlap(it, o) for o in s.items):
                return s.no('taken')
            return it if all(s.path_dist(*q) > .3 for q in [(pos.x, pos.z)]) else s.no('door')
        if how in ('FLAT', 'MID'):
            q = eye + d * dist * math.sqrt(s.R.random())
            if zone and not (zone[0] <= q.x <= zone[2] and zone[1] <= q.z <= zone[3]):
                return s.no('zone')
            q.y = s.floor
            return s.fit(key, q, s.turn(front, 10), on_path=how == 'FLAT', tol=1.2)
        if how == 'FLOOR':
            q = eye + d * (dist - half - s.R.uniform(.03, .7))
            if (q - eye).dot(d) < 0:
                return s.no('narrow')
            q.y = s.floor
            return s.fit(key, q, s.turn(front, 180))
        # LEDGE
        q = eye + d * (dist - s.R.uniform(.05, .8))
        g, gn = s.ray(q, q - UP * 1.5)
        if g is None or not .25 < g.y - s.floor < 1.5 or gn.y < .75:
            return s.no('no ledge')
        if a['hi'][2] - a['lo'][2] > 1.2 * (a['hi'][0] - a['lo'][0]):
            front = UP.cross(front)     # long along Z: turn it so that it lies along the wall
        elif half > .5:
            front = s.turn(front, 3)
            pos = s.snap(key, hit, front, g.y, (.1, .3), .3)
            return s.fit(key, pos, front, tol=1.6) if pos else s.no('no wall')
        return s.fit(key, g, s.turn(front, 25))

    def decorate(s, seed):
        s.R, s.items, s.why, s.log = random.Random(seed), [], {}, []
        s.niches = [list(n) + [2 if n[5] > .45 else 1] for n in A.get('niches', {}).get(s.name, [])]
        for how, keys, least, most, zone, extra in D.ROOMS[s.name]:
            keys, extra = keys.split(), extra.split()
            want, got = s.R.randint(least, most), 0
            s.now = how
            for _ in range(want):
                best = None
                for k in range(400):
                    it = s.attempt(how, s.R.choice(keys), zone, extra)
                    if it:
                        best = it
                        break
                if best:
                    best.head = s.R.choice((-1, 1))
                    s.items.append(best)
                    got += 1
            s.log.append((how, keys[0], least, want, got))
        return s.items


# --------------------------------------------------------------------------------------------------------------------
MESH = {}


def model(key):
    if key not in MESH:
        a = A['assets'][key]
        pre = a['prefab'].split('}')[1]
        me = None
        if os.path.exists(ADDON + '/' + pre):
            import re
            m = re.search(r'\}([^"]+)\.xob"', open(ADDON + '/' + pre, encoding='utf-8').read())
            f = m and ADDON + '/' + m.group(1) + '.fbx'
            if f and os.path.exists(f):
                was = set(bpy.data.objects)
                bpy.ops.import_scene.fbx(filepath=f)
                new = [o for o in bpy.data.objects if o not in was]
                src = [o for o in new if o.type == 'MESH' and not o.name.startswith(('U', 'BSP', 'COM'))]
                src = [o for o in src if 'LOD0' in o.name.upper()] or src[:1]
                if src:
                    vs, fs = [], []
                    for o in src:
                        b = len(vs)
                        vs += [o.matrix_world @ v.co for v in o.data.vertices]
                        fs += [[b + i for i in p.vertices] for p in o.data.polygons]
                    me = bpy.data.meshes.new(key)
                    me.from_pydata(vs, [], fs)
                for o in new:
                    bpy.data.objects.remove(o)
        if me is None:
            l, h = a['lo'], a['hi']
            v = [(x, z, y) for x in (l[0], h[0]) for z in (l[2], h[2]) for y in (l[1], h[1])]
            me = bpy.data.meshes.new(key)
            me.from_pydata(v, [], [(0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3)])
        MESH[key] = me
    return MESH[key]


COL = dict(Bed=(.75, .2, .2), Pillow=(.9, .5, .2), Bolster=(.9, .5, .2), Blanket=(.5, .25, .6), Shawl=(.5, .25, .6), Lamp=(1, .95, .2), Lantern=(1, .95, .2),
           Carpet=(.6, .1, .15), Crate=(.3, .5, .3), Box=(.3, .5, .3), Stack=(.2, .4, .25), Sack=(.8, .72, .5), Bucket=(.3, .5, .8), Jerry=(.2, .3, .7), Table=(.45, .3, .15),
           Stool=(.55, .38, .2), Bench=(.55, .38, .2), LowTable=(.45, .3, .15))


def picture(r, seed):
    sc = bpy.context.scene
    for it in r.items:
        o = bpy.data.objects.new(it.key, model(it.key))
        s = A['assets'][it.key]['scale']
        o.matrix_world = Matrix.Translation(swap(it.pos)) @ Matrix((swap(it.side), swap(it.front), swap(it.up))).transposed().to_4x4() @ Matrix.Scale(s, 4)
        o.color = next(((*c, 1) for k, c in COL.items() if it.key.startswith(k)), (.7, .7, .7, 1))
        sc.collection.objects.link(o)
    for o in bpy.data.objects:
        if o.type == 'MESH' and o.name.startswith(('TT_', 'UTM')):
            o.hide_render = o is not r.obj
    r.obj.color = (.62, .5, .38, 1)
    sc.render.engine = 'BLENDER_WORKBENCH'
    sh = sc.display.shading
    sh.color_type, sh.light, sh.show_cavity, sh.show_shadows, sh.show_backface_culling = 'OBJECT', 'STUDIO', True, False, True
    sc.render.resolution_x = sc.render.resolution_y = 700
    cd = bpy.data.cameras.new('c')
    cam = bpy.data.objects.new('c', cd)
    sc.collection.objects.link(cam)
    sc.camera = cam
    cd.type, cd.clip_start = 'ORTHO', 1
    vs = [r.ray(Vector((x, 1, z)), Vector((x + 9 * c, 1, z + 9 * d)))[0] for p in r.paths[:-len(r.doors)] for x, z in p for c, d in ((1, 0), (-1, 0), (0, 1), (0, -1), (.7, .7), (-.7, .7), (.7, -.7), (-.7, -.7))]
    xs = [v.x for v in vs if v] + [d[0] for d in r.doors]
    ys = [v.z for v in vs if v] + [d[1] for d in r.doors]
    cd.ortho_scale = max(max(xs) - min(xs), max(ys) - min(ys)) + .5
    cam.location = ((max(xs) + min(xs)) / 2, (max(ys) + min(ys)) / 2, 2.75)
    sc.render.filepath = f'{OUT}/{r.name}_{seed}.png'
    bpy.ops.render.render(write_still=True)


def check(r, stat):
    """independent of the placement: how far the feet are off the ground, and the way from door to door past the things"""
    for it in r.items:
        if it.how != 'ground':
            continue
        if it.pos.y > .9 and it.hw < .3:
            stat['in niches'] = stat.get('in niches', 0) + 1
            continue
        for x in (it.lo.x * .9, it.hi.x * .9):
            for z in (it.lo.z * .9, it.hi.z * .9):
                q = it.pos + it.side * x + it.front * z + it.up * it.lo.y
                g, _ = r.ray(q + UP * .3, q - UP * .6)
                off = q.y - g.y if g else 9
                k = 'flat' if it.thin else 'solid'
                stat[k + ' floats'] = max(stat.get(k + ' floats', (0, ''))[:2], (round(off, 3), it.key))
                stat[k + ' sunk'] = max(stat.get(k + ' sunk', (0, '')), (round(-off, 3), it.key))
    # grid walk for a 0.3 m radius player
    cell, free = .1, set()
    solid = [i for i in r.items if i.how == 'ground' and not i.thin]
    for ix in range(-65, 66):
        for iz in range(-65, 66):
            q = Vector((ix * cell, 0, iz * cell))
            if r.path_dist(q.x, q.z) > 1.2:
                continue
            if all(max(abs((q - i.mid).dot(i.side0)) - i.hw, abs((q - i.mid).dot(i.front0)) - i.hd) > .3 for i in solid):
                free.add((ix, iz))
    start = min(free, key=lambda c: math.dist((c[0] * cell, c[1] * cell), r.doors[0]))
    seen, todo = {start}, [start]
    while todo:
        x, z = todo.pop()
        for n in ((x + 1, z), (x - 1, z), (x, z + 1), (x, z - 1)):
            if n in free and n not in seen:
                seen.add(n)
                todo.append(n)
    for d in r.doors:
        if min(math.dist((c[0] * cell, c[1] * cell), d) for c in seen) > .3:
            stat['BLOCKED'] = stat.get('BLOCKED', 0) + 1


for name in [] if ARGS[3:] == ['NONE'] else ARGS[3:] or list(D.ROOMS):
    t = time.time()
    MESH.clear()
    r = Room(name, f'{ROOMS}/{name}/{name}.fbx')
    short = {}
    n, stat = [], {}
    for seed in range(SEEDS, 0, -1):
        n.append(len(r.decorate(seed)))
        check(r, stat)
        for how, k, least, want, got in r.log:
            if got < least:
                short[how + ' ' + k] = short.get(how + ' ' + k, 0) + 1
    secs = time.time() - t
    picture(r, 1)
    print('DECO', name, 'items', min(n), '-', max(n), 'missing (of %d seeds)' % SEEDS, short, '%.1fs' % secs, stat, {k: v for k, v in r.why.items() if k.startswith('NICHE')})

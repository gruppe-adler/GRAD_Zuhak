"""Brings the older cave models up to the standing tunnel ring and repairs the shading of their openings (2026-12-05).

Two faults, both in the opening parts only:
- the old 11-point ring (1.45 x 2.10) where everything newer has the 24-point ring (1.60 x 2.20): a step at the joint;
- every edge smooth, so the 90 degree edges of the opening's tube and sleeve were averaged: bright and black rings.

Works on the COMMITTED originals (git show <BASE>), so running it again gives the same result. Nothing but the openings
changes: the mouth is pushed radially from the old ring onto the new one, fading out into the wall behind; sockets, UV
layers, vertex colour, material names and object names stay. Hard edges (over 50 degrees) only in the tube and sleeve parts.

  python fix_openings.py            builds into staging_openings/ (needs Blender, see BLENDER)
  python fix_openings.py install    copies the FBX files over the models in Assets/Tunnels
"""
import os, sys, json, math, shutil, subprocess

HERE = os.path.dirname(os.path.abspath(__file__))
ADDON = os.path.normpath(os.path.join(HERE, '..', '..', '..'))
STAGE = os.path.join(HERE, 'staging_openings')
BLENDER = r"C:/Program Files/Blender Foundation/Blender 4.5/blender.exe"
BASE = '909e21f1'                       # the commit the originals are taken from

CAVE = ['TT_Room_Drip_A', 'TT_Room_Drip_B', 'TT_Room_Drip_D', 'TT_Cave_Chamber_Bubble', 'TT_Cave_Crawl_Rubble',
        'TT_Cave_Grotto_Crawl', 'TT_Cave_Grotto_Sump', 'TT_Cave_Hall_TwoLevel', 'TT_Cave_Room_Grotto',
        'TT_Cave_Room_Pillars', 'TT_Cave_Room_SwimThrough']
MODELS = {n: 'Assets/Tunnels/Cave/%s.fbx' % n for n in CAVE}
MODELS['TT_Adapter_Cave'] = 'Assets/Tunnels/TT/TT_Adapter_Cave.fbx'      # only its cave end has the old ring

# (across, up) from the floor
OLD = [(-0.7, 0.0), (0.7, 0.0), (0.74, 0.8), (0.7, 1.4), (0.56, 1.78), (0.32, 2.02), (0.0, 2.1),
       (-0.32, 2.02), (-0.56, 1.78), (-0.7, 1.4), (-0.74, 0.8)]
RIGHT = [(0.5, 0.0), (0.614805, 0.022836), (0.712132, 0.087868), (0.777164, 0.185195), (0.8, 0.3), (0.8, 1.345),
         (0.782963, 1.56629), (0.733013, 1.7725), (0.653553, 1.949576), (0.55, 2.085452), (0.42941, 2.170867), (0.3, 2.2)]
NEW = RIGHT + [(-x, z) for x, z in reversed(RIGHT)]
CENTRE = 1.05


def reach(poly, du, dz):
    """Distance from the ring's centre to the outline, along the unit direction (du, dz)"""
    best = None
    for i, (au, az) in enumerate(poly):
        bu, bz = poly[(i + 1) % len(poly)]
        eu, ez = bu - au, bz - az
        den = du * ez - dz * eu
        if abs(den) < 1e-12:
            continue
        wu, wz = au, az - CENTRE
        t = (wu * ez - wz * eu) / den
        v = (wu * dz - wz * du) / den
        if t > 0 and -1e-6 <= v <= 1 + 1e-6 and (best is None or t < best):
            best = t
    return best


def smooth(x):
    x = min(1.0, max(0.0, x))
    return x * x * (3 - 2 * x)


def shift(u, s, z, mouth):
    """How a point (u across, s depth into the piece, z up) moves: (du, dz). mouth: part of the opening itself, which takes
    the new ring exactly; anything else keeps its height near the floor so no step appears there"""
    depth = smooth((s + 0.6) / 0.25) * (1.0 - smooth((s - 1.4) / 1.2))
    if depth <= 0:
        return 0.0, 0.0
    ru, rz = u, z - CENTRE
    rho = math.hypot(ru, rz)
    if rho < 1e-4:
        return 0.0, 0.0
    ru, rz = ru / rho, rz / rho
    r_old, r_new = reach(OLD, ru, rz), reach(NEW, ru, rz)
    if r_old is None or r_new is None:
        return 0.0, 0.0
    delta = r_new - r_old
    if rho < r_old:
        delta *= rho / r_old
    else:
        delta *= 1.0 - smooth((rho - r_old - 1.4) / 0.6)
    du, dz = ru * delta * depth, rz * delta * depth
    if not mouth:
        dz *= smooth(z / 0.35)
    return du, dz


# ---------------------------------------------------------------------------------------------------------------------
# Blender

def parts_of(bm):
    seen = set()
    for v in bm.verts:
        if v in seen:
            continue
        stack, part = [v], [v]
        seen.add(v)
        while stack:
            for e in stack.pop().link_edges:
                for w in e.verts:
                    if w not in seen:
                        seen.add(w)
                        stack.append(w)
                        part.append(w)
        yield part


def sockets_of(bpy, tree, Vector):
    """[(floor point of the opening, unit vector out)] of every memory point whose opening has the OLD ring"""
    found = []
    for e in sorted((o for o in bpy.context.scene.objects if o.type == 'EMPTY' and o.name.isdigit()), key=lambda o: o.name):
        floor = e.matrix_world.translation - Vector((0, 0, 1.0))

        def width(d, depth):
            c = floor - d * depth + Vector((0, 0, 1.0))
            lat = d.cross(Vector((0, 0, 1))).normalized()
            r, l = tree.ray_cast(c, lat, 6.0), tree.ray_cast(c, -lat, 6.0)
            return None if r[0] is None or l[0] is None else (r[3] + l[3], (r[3] - l[3]) / 2)

        best = None
        for deg in range(0, 360, 15):
            d = Vector((math.cos(math.radians(deg)), math.sin(math.radians(deg)), 0.0))
            inner, sleeve = width(d, 0.12), width(d, -0.15)
            if inner and sleeve and inner[0] < 1.9 and 2.2 < sleeve[0] < 2.8:
                off = abs(inner[1]) + abs(sleeve[1])
                if best is None or off < best[0]:
                    best = (off, d, inner[0])
        if best and best[2] < 1.52:
            found.append((e.name, floor, best[1]))
    return found


TAPER = 0.30        # length of the tube's room end that widens
BURY = 0.025        # how far behind the rock the tube's end comes to lie


def tuck(bm, tag, M, Mi, tube, floor, d):
    """The tube reaches into the room's rock but stands a few cm inside it, so its end face shows as a thin ledge that
    catches the lamp: widen that end until it lies behind the rock. Returns the largest shift in metres"""
    from mathutils import Vector
    from mathutils.bvhtree import BVHTree
    lat = d.cross(Vector((0, 0, 1)))
    axis = floor + Vector((0, 0, CENTRE))
    bm.verts.index_update()
    verts = [M @ v.co for v in bm.verts]
    rock = BVHTree.FromPolygons(verts, [[v.index for v in f.verts] for f in bm.faces if not any(v[tag] for v in f.verts)])
    wall = BVHTree.FromPolygons(verts, [[v.index for v in f.verts] for f in bm.faces if tube.issuperset(f.verts)])
    s_end = max(-(M @ v.co - floor).dot(d) for v in tube)

    # all round the end: how far each direction has to move out
    steps = 72
    need = []
    for i in range(steps):
        a = 2 * math.pi * i / steps
        r = lat * math.cos(a) + Vector((0, 0, math.sin(a)))
        worst = None
        for back in (0.01, 0.04, 0.08):
            at = axis - d * (s_end - back)
            w, k = wall.ray_cast(at, r, 3.0), rock.ray_cast(at, r, 3.0)
            if w[0] is not None and k[0] is not None and abs(k[3] - w[3]) < 0.4:
                worst = max(k[3] - w[3], worst if worst is not None else -9.0)
        need.append(None if worst is None else min(max(worst + BURY, 0.0), 0.24))
    known = sorted(x for x in need if x is not None)
    if not known:
        return 0.0
    need = [known[len(known) // 2] if x is None else x for x in need]
    # no dents: each direction takes its neighbours' maximum, then the steps between them are evened out
    wide = [max(need[(i + k) % steps] for k in (-2, -1, 0, 1, 2)) for i in range(steps)]
    need = [sum(wide[(i + k) % steps] for k in (-2, -1, 0, 1, 2)) / 5 for i in range(steps)]

    most = 0.0
    for v in tube:
        p = M @ v.co - floor
        s, u, z = -p.dot(d), p.dot(lat), p.z - CENTRE
        weight = smooth((s - (s_end - TAPER)) / (TAPER - 0.08))
        rho = math.hypot(u, z)
        if weight <= 0 or rho < 1e-4:
            continue
        r = reach(NEW, u / rho, z / rho)
        if r is None or rho > r + 0.18:          # the tube's outer skin stays
            continue
        x = (math.atan2(z, u) / (2 * math.pi) * steps) % steps
        i = int(x)
        delta = (need[i % steps] * (1 - (x - i)) + need[(i + 1) % steps] * (x - i)) * weight
        v.co = Mi @ (M @ v.co + (lat * (u / rho) + Vector((0, 0, z / rho))) * delta)
        most = max(most, delta)
    return most


def process(bpy, bmesh, name, src, out):
    from mathutils import Vector
    from mathutils.bvhtree import BVHTree
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.fbx(filepath=src)
    bpy.context.view_layer.update()
    adapter = name == 'TT_Adapter_Cave'
    objs = list(bpy.context.scene.objects)
    meshes = [o for o in objs if o.type == 'MESH']
    lod0 = next(o for o in meshes if o.name.endswith('_LOD0'))
    tree = BVHTree.FromPolygons([lod0.matrix_world @ v.co for v in lod0.data.vertices], [list(p.vertices) for p in lod0.data.polygons])
    sockets = sockets_of(bpy, tree, Vector)
    assert sockets, (name, 'no opening with the old ring')

    for ob in meshes:
        me = ob.data
        collider = ob.name.startswith('UTM_')
        M = ob.matrix_world
        Mi = M.inverted()
        if 'custom_normal' in me.attributes:
            me.attributes.remove(me.attributes['custom_normal'])
        bm = bmesh.new()
        bm.from_mesh(me)
        bm.verts.layers.int.new('mouth')            # both made first: adding a layer later would drop every reference
        bm.verts.layers.int.new('tube')             # which opening's tube a point is part of, 0 = none
        tag, tube_tag = bm.verts.layers.int['mouth'], bm.verts.layers.int['tube']

        def local(v, floor, d):
            p = M @ v.co - floor
            return p.dot(d.cross(Vector((0, 0, 1)))), -p.dot(d), p.z

        # the opening's own parts (tube and sleeve), found before anything moves
        mouth_parts, picked, tubes = [], {}, []
        if not adapter:
            for part in parts_of(bm):
                for sname, floor, d in sockets:
                    loc = [local(v, floor, d) for v in part]
                    s_lo, s_hi = min(c[1] for c in loc), max(c[1] for c in loc)
                    u_lo, u_hi = min(c[0] for c in loc), max(c[0] for c in loc)
                    z_hi = max(c[2] for c in loc)
                    # both span the whole mouth, which tells them from formations that happen to stand in the same place
                    if s_lo < -0.3 or max(-u_lo, u_hi) > 1.8 or s_hi > 1.8 or u_hi - u_lo < 2.4 or z_hi < 2.5:
                        continue
                    tube = s_lo > -0.05 and sum(abs(c[1]) < 0.012 for c in loc) >= 8
                    sleeve = -0.27 < s_lo < -0.2 and 0.2 < s_hi < 0.3
                    if tube or sleeve:
                        mouth_parts.append(part)
                        if tube:
                            tubes.append((floor, d))
                            for v in part:
                                v[tube_tag] = len(tubes)
                        picked.setdefault(sname, []).append('%s %.2f..%.2f' % ('tube' if tube else 'sleeve', s_lo, s_hi))
                        break
            # the tube is an 11-sided prism: more points, so it can follow the rounder ring
            edges = list({e for part in mouth_parts for v in part for e in v.link_edges})
            for part in mouth_parts:
                for v in part:
                    v[tag] = 1
            # up close 2 cuts follow the ring to within a few mm; the distant levels and the collider need only 1
            bmesh.ops.subdivide_edges(bm, edges=edges, cuts=2 if ob.name.endswith('_LOD0') else 1, use_grid_fill=True)
        mouth = {v for v in bm.verts if v[tag]}        # new points between two tagged ones are tagged too
        if not adapter:
            faces = list({f for v in mouth for f in v.link_faces if len(f.verts) > 3})
            if faces:
                bmesh.ops.triangulate(bm, faces=faces)

        moved = 0
        for v in bm.verts:
            total = Vector((0, 0, 0))
            for sname, floor, d in sockets:
                u, s, z = local(v, floor, d)
                if abs(u) > 3.2 or z < -1.6 or z > 4.4:
                    continue
                du, dz = shift(u, s, z, adapter or v in mouth)
                total += d.cross(Vector((0, 0, 1))) * du + Vector((0, 0, dz))
            if total.length > 1e-6:
                v.co = Mi @ (M @ v.co + total)
                moved += 1

        if not adapter and tubes:      # the collider too, so feet stay on the floor that is seen
            shifts = [tuck(bm, tag, M, Mi, {v for v in bm.verts if v[tube_tag] == k + 1}, floor, d) for k, (floor, d) in enumerate(tubes)]
            print('TUCK', name, ob.name, 'largest shift cm per opening', [round(x * 100, 1) for x in shifts], flush=True)
        bm.normal_update()

        if not adapter:
            for f in bm.faces:
                f.smooth = True
            # a far detail level whose tube is no longer a part of its own: its whole mouth region instead
            window = set()
            if not collider and not ob.name.endswith('_LOD0'):
                for sname, floor, d in sockets:
                    if len(picked.get(sname, [])) < 2:
                        for v in bm.verts:
                            u, s, z = local(v, floor, d)
                            if -0.3 < s < 1.6 and abs(u) < 1.8 and -1.0 < z < 3.2:
                                window.add(v)
            for e in bm.edges:
                e.smooth = True
                near = e.verts[0] in mouth or (e.verts[0] in window and e.verts[1] in window)
                if not collider and near and len(e.link_faces) == 2 and e.calc_face_angle(0.0) > math.radians(50):
                    e.smooth = False
        bm.verts.layers.int.remove(bm.verts.layers.int['tube'])
        bm.verts.layers.int.remove(bm.verts.layers.int['mouth'])
        bm.to_mesh(me)
        bm.free()
        me.update()
        print('FIX', name, ob.name, 'openings', [s[0] for s in sockets], 'moved', moved, 'tris', len(me.polygons), flush=True)
        if not adapter:
            odd = {s[0]: picked.get(s[0], []) for s in sockets if sorted(p.split()[0] for p in picked.get(s[0], [])) != ['sleeve', 'tube']}
            print('FIXPARTS', name, ob.name, 'not one tube and one sleeve:', odd, flush=True)

    for o in bpy.context.view_layer.objects:
        o.select_set(o.type in ('MESH', 'EMPTY'))
    bpy.context.view_layer.objects.active = lod0
    bpy.ops.export_scene.fbx(filepath=out, use_selection=True, object_types={'MESH', 'EMPTY'}, use_mesh_modifiers=True,
                             mesh_smooth_type='EDGE', add_leaf_bones=False, bake_anim=False, path_mode='AUTO')


def blender_main():
    import bpy, bmesh
    only = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
    for name in MODELS:
        if only and name not in only:
            continue
        process(bpy, bmesh, name, os.path.join(STAGE, 'original', name + '.fbx'), os.path.join(STAGE, name + '.fbx'))
    print('FIX done', flush=True)


# ---------------------------------------------------------------------------------------------------------------------
# plain python

def originals():
    folder = os.path.join(STAGE, 'original')
    os.makedirs(folder, exist_ok=True)
    for name, rel in MODELS.items():
        path = os.path.join(folder, name + '.fbx')
        if not os.path.exists(path):
            # --filters: the real file, also if it is stored through git LFS
            data = subprocess.run(['git', '-C', ADDON, 'cat-file', '--filters', '%s:%s' % (BASE, rel)],
                                  check=True, capture_output=True).stdout
            assert data[:18] == b'Kaydara FBX Binary', (name, data[:60])
            open(path, 'wb').write(data)


def install():
    for name, rel in MODELS.items():
        shutil.copy2(os.path.join(STAGE, name + '.fbx'), os.path.join(ADDON, *rel.split('/')))
        print('installed', name)


if 'bpy' in sys.modules:
    blender_main()
elif sys.argv[1:2] == ['install']:
    install()
else:
    originals()
    sys.exit(subprocess.run([BLENDER, '--factory-startup', '-b', '--python', os.path.abspath(__file__), '--'] + sys.argv[1:]).returncode)

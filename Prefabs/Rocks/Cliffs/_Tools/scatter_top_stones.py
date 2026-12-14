"""Scatter the map's debris rocks on a cliff top as child entities of one cliff prefab.

blender -b --factory-startup -P scatter_top_stones.py -- <Asset> <count|auto> <prefab.et>=<suffix> ... [preview=<dir>]
e.g. -- Cliff_DesertFortress auto Cliff_Base_DesertFortress.et= Cliff_Base_DesertFortress_Sandstone.et=_Sandstone

auto = DENSITY stones per m2 of usable top, at most MAX_COUNT. All listed prefabs get the same
positions, each with the debris variant of its suffix. Prefabs must not inherit from each other,
or the children add up.
Paths are relative to Prefabs/Rocks/Cliffs. Re-running replaces the prefab's child block
(it assumes the block holds nothing but these stones, and refuses otherwise).
Nothing in the cliff model changes. Fixed seed: same input, same result.
"""
import bpy, sys, os, re, math, random, time
from mathutils import Vector
from mathutils.bvhtree import BVHTree

sys.path.append(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', '..', '..', 'Docs', 'blender', 'cliffs'))
from prefab_children_follow import follow

CLIFFS = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DEBRIS = os.path.join(os.path.dirname(CLIFFS), 'Debris')
CLIFFS = os.environ.get('CLIFF_STAGE_DIR') or CLIFFS   # optional staging folder (integrate_meshy_cliffs.py); prefabs are read/written there
# height in metres at scale 1 (Docs/Rocks_Debris.md); all are 0.15 m long
ROCKS = {'DesertMonolith_A': .08, 'DesertMonolith_B': .09, 'DesertMonolith_C': .06, 'DesertMonolith_D': .10,
         'DesertSlab': .03, 'DesertStone': .06, 'WeatheredSandstoneBoulder': .10, 'WeatheredStoneChunk': .09}
SCALE_MIN, SCALE_MAX = 0.8, 3.0     # range of the GZ_FG_RockClutter generators
MAX_SLOPE = 30.0                    # degrees
RIM_WIDTH = 2.5                     # metres from the edge of the top slot
RIM_SHARE = 0.55                    # share of clusters placed in that band
DENSITY, MAX_COUNT = 1.36, 500
SINK = 0.05                         # share of the height buried below the lowest ground under it

args = sys.argv[sys.argv.index('--') + 1:]
asset, count_arg = args[:2]
targets = [a.split('=', 1) for a in args[2:] if not a.startswith('preview=')]
preview = next((a.split('=', 1)[1] for a in args[2:] if a.startswith('preview=')), None)
rng = random.Random(asset)

bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.fbx(filepath=os.path.join(CLIFFS, asset, asset + '.fbx'))
cliff = next(o for o in bpy.data.objects if o.type == 'MESH' and o.name == asset + '_LOD0')
me, M = cliff.data, cliff.matrix_world
me.calc_loop_triangles()
verts = [M @ v.co for v in me.vertices]
tris = [tuple(t.vertices) for t in me.loop_triangles]
is_top = [me.materials[t.material_index].name.endswith('_terrain') for t in me.loop_triangles]
bvh = BVHTree.FromPolygons(verts, tris)
ztop = max(v.z for v in verts) + 5


def ground(x, y):
    """highest surface at x, y: (z, normal, face index) or None"""
    hit, normal, index, _ = bvh.ray_cast(Vector((x, y, ztop)), Vector((0, 0, -1)))
    return None if hit is None else (hit.z, normal, index)


# edge of the top slot = edges used by only one top triangle (welded by position)
key = lambda i: tuple(round(c, 3) for c in verts[i])
edges = {}
for t, top in zip(tris, is_top):
    if top:
        for a, b in ((t[0], t[1]), (t[1], t[2]), (t[2], t[0])):
            e = tuple(sorted((key(a), key(b))))
            edges[e] = edges.get(e, 0) + 1
rim = [Vector(((e[0][0] + e[1][0]) / 2, (e[0][1] + e[1][1]) / 2)) for e, n in edges.items() if n == 1]
cell = {}
for p in rim:
    cell.setdefault((int(p.x // RIM_WIDTH), int(p.y // RIM_WIDTH)), []).append(p)


def near_rim(x, y):
    cx, cy = int(x // RIM_WIDTH), int(y // RIM_WIDTH)
    return any((p - Vector((x, y))).length < RIM_WIDTH
               for i in (-1, 0, 1) for j in (-1, 0, 1) for p in cell.get((cx + i, cy + j), ()))


# area-weighted candidate pool on flat enough, uncovered top faces
flat = math.cos(math.radians(MAX_SLOPE))
pool, area = [], []
for i, (t, top) in enumerate(zip(tris, is_top)):
    if top:
        a, b, c = (verts[k] for k in t)
        n = (b - a).cross(c - a)
        if n.length > 1e-9 and n.normalized().z >= flat:
            pool.append((a, b, c))
            area.append(n.length / 2)
print('usable top area %.0f m2' % sum(area))
COUNT = min(MAX_COUNT, round(sum(area) * DENSITY)) if count_arg == 'auto' else int(count_arg)


def sample():
    a, b, c = rng.choices(pool, weights=area)[0]
    u, v = rng.random(), rng.random()
    if u + v > 1:
        u, v = 1 - u, 1 - v
    return a + (b - a) * u + (c - a) * v


placed = []


def try_place(x, y, scale):
    name = rng.choice(list(ROCKS))
    h, r = ROCKS[name] * scale, 0.075 * scale
    centre = ground(x, y)
    if centre is None or not is_top[centre[2]] or centre[1].z < flat:
        return False
    zs = [centre[0]]
    for k in range(8):
        g = ground(x + r * 0.85 * math.cos(k * math.pi / 4), y + r * 0.85 * math.sin(k * math.pi / 4))
        if g is None:
            return False
        zs.append(g[0])
    if max(zs) - min(zs) > h * 0.5 + 0.02:   # edge, step or crack under the stone
        return False
    if any(math.hypot(x - q['x'], y - q['y']) < (r + q['r']) * 0.8 for q in placed):
        return False
    base = min(zs) - max(h * SINK, r * 0.15)   # lowest point under it, so no corner hangs
    placed.append(dict(name=name, x=x, y=y, z=base, r=r, s=scale,
                       pitch=rng.uniform(-8, 8), yaw=rng.uniform(-180, 180), roll=rng.uniform(-8, 8)))
    return True


rim_target = int(COUNT * RIM_SHARE)
for target, want_rim in ((rim_target, True), (COUNT, False)):
    for _ in range(COUNT * 200):
        if len(placed) >= target:
            break
        p = sample()
        if near_rim(p.x, p.y) != want_rim:
            continue
        # one larger stone with a few small ones around it
        if try_place(p.x, p.y, SCALE_MIN + (SCALE_MAX - SCALE_MIN) * rng.random() ** 2):
            for _ in range(rng.randint(0, 2)):
                if len(placed) >= target:
                    break
                ang, d = rng.uniform(0, 2 * math.pi), rng.uniform(0.15, 1.2)
                try_place(p.x + d * math.cos(ang), p.y + d * math.sin(ang), rng.uniform(SCALE_MIN, 1.5))
print('placed', len(placed))


def prefab_ref(name, suffix):
    rel = 'Rock_Debris_%s%s.et' % (name, suffix)
    meta = open(os.path.join(DEBRIS, rel + '.meta'), encoding='utf-8').read()
    return re.search(r'Name "(\{[0-9A-F]+\}[^"]+)"', meta).group(1)


for prefab, suffix in targets:
    refs = {n: prefab_ref(n, suffix) for n in ROCKS}
    ids = random.Random(prefab)
    path = os.path.join(CLIFFS, prefab)
    text = open(path, 'rb').read().decode('utf-8')
    nl = '\r\n' if '\r\n' in text else '\n'
    body = text.replace('\r\n', '\n').rstrip()
    start = body.find('\n {\n')
    if start >= 0:
        heads = re.findall(r'^  (\S.*) \{$', body[start:], re.M)
        if not all('Prefabs/Rocks/Debris/' in h for h in heads):
            sys.exit(prefab + ' has other children, not touching it')
        body = body[:start]
    else:
        assert body.endswith('}')
        body = body[:-1].rstrip()
    out = [body, ' {']
    for q in placed:
        # Enfusion (x, y, z) = Blender (x, z, y), checked against the occluders in the .txo
        out += ['  GenericEntity : "%s" {' % refs[q['name']],
                '   ID "%016X"' % ids.getrandbits(64),
                '   coords %.3f %.3f %.3f' % (q['x'], q['z'], q['y']),
                '   angles %.1f %.1f %.1f' % (q['pitch'], q['yaw'], q['roll']),
                '   scale %.2f' % q['s'],
                '  }']
    out += [' }', '}']
    data = follow(nl.join('\n'.join(out).split('\n')))[0].encode('utf-8')   # the stones move with the cliff
    for attempt in range(30):       # git clients and Workbench lock files for a moment
        try:
            with open(path, 'wb') as f:
                f.write(data)
            break
        except OSError:
            if attempt == 29:
                raise
            time.sleep(2)
    print('wrote', prefab, len(placed))

if preview:
    # geometry check only: flat colours, real debris meshes where the prefab puts them
    def clay(name, rgb):
        m = bpy.data.materials.new(name)
        m.diffuse_color = (*rgb, 1)
        return m
    rock_mat, top_mat, stone_mat = clay('w', (.25, .25, .25)), clay('t', (.55, .45, .32)), clay('s', (.2, .13, .09))
    for o in list(bpy.data.objects):
        if o != cliff:
            bpy.data.objects.remove(o)
    for i, m in enumerate(me.materials):
        me.materials[i] = top_mat if m.name.endswith('_terrain') else rock_mat
    meshes = {}
    for name in ROCKS:
        before = set(bpy.data.objects)
        bpy.ops.import_scene.fbx(filepath=os.path.join(DEBRIS, 'Rock_Debris_' + name, 'Rock_Debris_%s.fbx' % name))
        new = set(bpy.data.objects) - before
        src = next(o for o in new if o.name.endswith('LOD0'))
        data = src.data.copy()
        data.transform(src.matrix_world)
        data.materials.clear()
        data.materials.append(stone_mat)
        meshes[name] = data
        for o in new:
            bpy.data.objects.remove(o)
    for q in placed:
        o = bpy.data.objects.new(q['name'], meshes[q['name']])
        bpy.context.collection.objects.link(o)
        o.location, o.scale = (q['x'], q['y'], q['z']), (q['s'],) * 3
        o.rotation_euler = (math.radians(q['pitch']), math.radians(q['roll']), math.radians(q['yaw']))
    scene = bpy.context.scene
    scene.render.engine = 'BLENDER_WORKBENCH'
    shading = scene.display.shading
    shading.light, shading.color_type, shading.show_shadows, shading.show_cavity = 'STUDIO', 'MATERIAL', True, True
    scene.render.resolution_x, scene.render.resolution_y = 1600, 1000
    cam = bpy.data.objects.new('cam', bpy.data.cameras.new('cam'))
    scene.collection.objects.link(cam)
    scene.camera = cam

    def shot(file, eye, look, lens):
        cam.location = eye
        cam.rotation_euler = (look - eye).to_track_quat('-Z', 'Y').to_euler()
        cam.data.lens = lens
        scene.render.filepath = os.path.join(preview, file)
        bpy.ops.render.render(write_still=True)
    mid = Vector((sum(q['x'] for q in placed), sum(q['y'] for q in placed), sum(q['z'] for q in placed))) / len(placed)
    shot('overview.png', mid + Vector((0, -38, 30)), mid, 40)
    big = sorted(placed, key=lambda q: -q['s'])[3]
    p = Vector((big['x'], big['y'], big['z'] + 0.1))
    shot('close.png', p + Vector((0.28, -0.38, 0.2)), p, 24)

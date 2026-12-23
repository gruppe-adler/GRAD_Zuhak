"""Karez_ShaftHead (2026-12-23, user: 'properly shape the shafthead, remodel it to better blend into rocky terrain, make the head larger
in general'): the spoil the diggers threw out round an air shaft. A crater with an uneven crest (about 3.4 m across, up to 1.1 m high,
one worn low side), spoil running out 4-5.5 m with a lobed outline. The mesh dives under the ground at its edge. It tilts
with the slope (GZ_KarezHead.c); the upright shaft end inside it is Karez_ShaftCollar (karez_build.py).

NO stones in the mesh (user rule 2026-12-23): the rocks on it are debris prefabs, children in Karez_ShaftHead.et. This script picks
their places on the surface and writes them to Karez_ShaftHead_stones.json; karez_install.py turns them into prefab children.

Slot TT_Earth (MatTerrainObject, the shaft's own earth): vertex colour R 0 = the terrain's own surface, 1 = our texture, so the
outer slope takes whatever ground it stands on. LOD0/1/2 + UTM collider.

  blender --factory-startup -b --python-exit-code 1 --python Docs/blender/karez/karez_head.py -- <out dir>
"""
import bpy, bmesh, json, math, os, random, sys
from mathutils import Vector, noise

OUT = sys.argv[sys.argv.index('--') + 1]
os.makedirs(OUT, exist_ok=True)
SEGS = 112
# (r, z): throat (dives into the collar's wall), crater floor, crest, outer slope, skirt under the ground
# 2026-12-23: the throat was 0.72 / -0.58; tilted with the slope (up to 25 deg) it came through the collar's wall into the shaft and
# shone there. 0.87 / -0.56 stays inside the wall on both sides (the collar's bore is at most 0.545 there)
PROF = [(0.87, -0.56), (0.87, -0.30), (0.87, -0.08), (0.90, 0.03), (1.00, 0.10), (1.14, 0.22), (1.30, 0.42), (1.46, 0.63), (1.62, 0.78), (1.80, 0.85),
        (2.00, 0.82), (2.22, 0.72), (2.46, 0.60), (2.72, 0.48), (3.00, 0.37), (3.30, 0.26), (3.62, 0.15), (3.95, 0.05), (4.25, -0.07),
        (4.55, -0.24), (4.80, -0.48), (4.95, -0.85)]
CREST = 9


def smooth(t):
    t = min(max(t, 0.0), 1.0)
    return t * t * (3 - 2 * t)


def nz(a, f, s):
    return noise.noise(Vector((math.cos(a) * f, math.sin(a) * f, s)))


def crest_h(a):
    gap = math.exp(-((math.atan2(math.sin(a - 0.7), math.cos(a - 0.7))) / 0.42) ** 2)          # where they climbed in and out
    return 1.0 + 0.42 * nz(a, 1.1, 3.0) + 0.22 * nz(a, 2.6, 8.0) - 0.5 * gap


def reach(a):
    return 1.0 + 0.24 * nz(a, 0.9, 1.0) + 0.13 * nz(a, 2.4, 5.0) + 0.05 * nz(a, 6.0, 9.0)


def relief(p, r):
    w = smooth((r - 0.95) / 0.5)
    return w * (0.10 * noise.noise(p * 1.1) + 0.055 * noise.noise(p * 2.7 + Vector((3, 1, 7))) + 0.035 * noise.noise(p * 6.5) + 0.02 * noise.noise(p * 14.0))


def surface(a, k):
    """k: position along PROF (float)"""
    i = min(int(k), len(PROF) - 2)
    f = k - i
    r = PROF[i][0] * (1 - f) + PROF[i + 1][0] * f
    z = PROF[i][1] * (1 - f) + PROF[i + 1][1] * f
    if z > 0.03:
        z = 0.03 + (z - 0.03) * crest_h(a)
    if k <= CREST:
        t = smooth((k - 3) / (CREST - 3))
        r += t * (0.16 * nz(a, 1.4, 12.0) + 0.05 * nz(a, 4.0, 2.0))
    else:
        base = PROF[CREST][0] + 0.16 * nz(a, 1.4, 12.0) + 0.05 * nz(a, 4.0, 2.0)
        r = base + (r - PROF[CREST][0]) * reach(a)
    p = Vector((r * math.cos(a), r * math.sin(a), z))
    p.z += relief(p, r)
    return p


def mound(segs, step):
    bm = bmesh.new()
    ks = []
    k = 0.0
    while k < len(PROF) - 1 - 1e-6:
        ks.append(k)
        k += step
    ks.append(float(len(PROF) - 1))
    rows = [[bm.verts.new(surface(2 * math.pi * s / segs, k)) for s in range(segs)] for k in ks]
    foot = [bm.verts.new(Vector((v.co.x * 0.80, v.co.y * 0.80, -1.0))) for v in rows[-1]]         # closed underneath: casts a shadow
    inner = [bm.verts.new(Vector((v.co.x * 1.35, v.co.y * 1.35, -1.0))) for v in rows[0]]
    rows = [inner] + rows + [foot]
    rows.append(inner)
    for i in range(len(rows) - 1):
        for s in range(segs):
            t = (s + 1) % segs
            f = bm.faces.new((rows[i][s], rows[i + 1][s], rows[i + 1][t], rows[i][t]))
            f.smooth = True
    bmesh.ops.triangulate(bm, faces=bm.faces[:], quad_method='BEAUTY')
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    return bm


def stones():
    """[dict(at, size (longest side, m), yaw, tilt)]: big ones rolled to the foot, middling ones on the slope and crest, in patches"""
    rnd = random.Random(77)
    out = []

    def add(n, lo, hi, k0, k1):
        tries = 0
        while n and tries < 4000:
            tries += 1
            a, k = rnd.uniform(0, 2 * math.pi), rnd.uniform(k0, k1)
            size = lo + (hi - lo) * rnd.random() ** 1.6
            p = surface(a, k)
            if noise.noise(p * 0.7 + Vector((0, 0, 4))) < 0.0:
                continue
            if any((p - Vector(q['at'])).length < (size + q['size']) * 0.42 for q in out):
                continue
            e = 0.05                                                      # lies with the slope it is on
            du, dk = surface(a + e, k) - surface(a - e, k), surface(a, k + e) - surface(a, k - e)
            nrm = dk.cross(du).normalized()
            nrm = nrm if nrm.z > 0 else -nrm
            out.append(dict(at=[round(v, 3) for v in p], size=round(size, 3), yaw=round(rnd.uniform(0, 360), 1), normal=[round(v, 3) for v in nrm]))
            n -= 1
    add(5, 0.75, 1.25, 12.5, 18.0)
    add(10, 0.35, 0.65, 8.5, 18.3)
    add(16, 0.16, 0.32, 7, 18.5)
    return out


def build(name, segs, step):
    bm = mound(segs, step)
    uv = bm.loops.layers.uv.new('UVMap')
    col = bm.loops.layers.color.new('Col')
    bm.normal_update()
    for f in bm.faces:
        f.smooth = True
        n = f.normal
        ax = 2 if abs(n.z) > 0.42 else (0 if abs(n.x) > abs(n.y) else 1)
        u, w = [(1, 2), (0, 2), (0, 1)][ax]
        for l in f.loops:
            c = l.vert.co
            l[uv].uv = (c[u] / 32.0, c[w] / 32.0)
            r = math.hypot(c.x, c.y)
            ed = 2.9 * reach(math.atan2(c.y, c.x)) + 0.75 * noise.noise(c * 1.4) + 0.35 * noise.noise(c * 4.0)
            g = 1.0 - smooth((r - ed + 0.9) / 1.7)
            l[col] = (g, g, g, 1.0)
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    me.materials.append(bpy.data.materials.get('TT_Earth') or bpy.data.materials.new('TT_Earth'))
    o = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(o)
    print('%s: %d triangles' % (name, len(me.polygons)), flush=True)
    return o


for o in list(bpy.data.objects):
    bpy.data.objects.remove(o)
N = 'Karez_ShaftHead'
objs = [build(N + '_LOD0', 144, 1 / 3), build(N + '_LOD1', 72, 0.5), build(N + '_LOD2', 36, 1.0), build('UTM_' + N, 48, 1.0)]
json.dump(stones(), open(os.path.join(OUT, N + '_stones.json'), 'w'), indent=0)
bpy.ops.object.select_all(action='DESELECT')
for o in objs:
    o.select_set(True)
bpy.context.view_layer.objects.active = objs[0]
path = os.path.join(OUT, N + '.fbx')
bpy.ops.export_scene.fbx(filepath=path, use_selection=True, object_types={'MESH'}, use_mesh_modifiers=True, mesh_smooth_type='EDGE',
                         add_leaf_bones=False, bake_anim=False, path_mode='AUTO')
lo = [min(v.co[i] for v in objs[0].data.vertices) for i in range(3)]
hi = [max(v.co[i] for v in objs[0].data.vertices) for i in range(3)]
print('size', [round(x, 2) for x in lo], [round(x, 2) for x in hi], '->', path, flush=True)

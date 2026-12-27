"""Small tan sandstone fragments as ground clutter: three patches with sizes as they lie in nature (many crumbs, few larger pieces), flat broken slabs instead of round pebbles, sunk into the ground.
Coloured by the cliffs' own sandstone layer, box projected in real size, so no texture of their own.
  blender --factory-startup -b --python-exit-code 1 -P gz_stones_tan.py -- <out folder>"""
import bpy, bmesh, math, os, random, sys
from mathutils import Matrix, Vector
OUT = sys.argv[sys.argv.index('--') + 1]; TILE = 0.75
# name: seed, radius of the patch, (count, smallest, largest longest side in metres) per size class
SETS = {'01': (11, 0.90, [(7, 0.020, 0.040), (6, 0.045, 0.085)]),
        '02': (23, 1.10, [(6, 0.025, 0.050), (5, 0.060, 0.110), (1, 0.14, 0.19)]),
        '03': (37, 1.00, [(4, 0.030, 0.060), (3, 0.070, 0.120), (1, 0.22, 0.30)]),
        # hill soil: loose single pieces and wide thin scatter, nothing that reads as a stamped group
        '04': (53, 1.70, [(9, 0.018, 0.040), (3, 0.050, 0.085)]),
        '05': (71, 0.45, [(2, 0.030, 0.050), (1, 0.16, 0.26)]),
        '06': (97, 1.90, [(4, 0.030, 0.060), (2, 0.080, 0.130)])}
ONLY = os.environ.get('SETS', '').split()
KINDS = ('tan', 'grey')          # the same stones; the material is set per model


def stone(rnd, size, detail):
    """a broken piece: hull of points on a flattened box, one or two corners knocked off"""
    a, b, c = size / 2, size / 2 * rnd.uniform(0.6, 0.95), size / 2 * rnd.uniform(0.32, 0.6); k, turn, pts = 7 + detail, rnd.uniform(0, math.tau), []
    for i in range(k):                                         # an uneven outline, its upper edge drawn in and tilted, never a box
        t = turn + math.tau * (i + rnd.uniform(-0.38, 0.38)) / k; r = rnd.uniform(0.72, 1.0); pts.append(Vector((math.cos(t) * a * r, math.sin(t) * b * r, c * rnd.uniform(-0.55, 0.15)))); s = r * rnd.uniform(0.45, 0.85)
        if i % 2 == 0 or detail: pts.append(Vector((math.cos(t + 0.3) * a * s, math.sin(t + 0.3) * b * s, c * (0.75 + 0.35 * math.cos(t - turn) + rnd.uniform(-0.15, 0.15)))))
    pts.append(Vector((0, 0, -c))); rnd.shuffle(pts); return pts


def build(name, spec):
    seed, R, classes = spec; rnd = random.Random(seed); S = []
    for n, lo, hi in reversed(classes):
        for _ in range(n):
            size = lo + (hi - lo) * rnd.random() ** 1.6; pts = stone(rnd, size, 5 if size > 0.06 else 2 if size > 0.028 else 0); rot = Matrix.Rotation(rnd.uniform(0, math.tau), 3, 'Z') @ Matrix.Rotation(rnd.gauss(0, 0.16), 3, 'X') @ Matrix.Rotation(rnd.gauss(0, 0.16), 3, 'Y'); pts = [rot @ p for p in pts]
            for _ in range(400):
                # crumbs gather near the larger pieces they broke from
                if S and rnd.random() < 0.45: o = S[rnd.randrange(min(len(S), 3))]; t = rnd.uniform(0, math.tau); d = o[1] * 0.6 + size * 0.6 + rnd.expovariate(1 / 0.07); x, y = o[0].x + math.cos(t) * d, o[0].y + math.sin(t) * d
                else: t, d = rnd.uniform(0, math.tau), R * math.sqrt(rnd.random()); x, y = math.cos(t) * d, math.sin(t) * d
                if math.hypot(x, y) < R and all((o[0].xy - Vector((x, y))).length > (o[1] + size) * 0.55 for o in S): break
            else: continue
            low = min(p.z for p in pts); high = max(p.z for p in pts); z = -low - (high - low) * rnd.uniform(0.25, 0.45); S.append((Vector((x, y, z)), size, pts, rnd.random()))
    S.sort(key=lambda s: -s[1]); obs = []; mat = bpy.data.materials.new('c_stones_sandstone_tan')
    for lod, (least, keep) in enumerate(((0, 99), (0.030, 8), (0.055, 8))):
        bm = bmesh.new(); uv = bm.loops.layers.uv.new('UVMap'); W = {}
        for loc, size, pts, r in S:
            if size < least: continue
            v = [bm.verts.new(p + loc) for p in (pts if lod == 0 else pts[:9])]; g = bmesh.ops.convex_hull(bm, input=v); bad = {q for q in g['geom_interior'] + g['geom_unused'] if isinstance(q, bmesh.types.BMVert)}
            if bad: bmesh.ops.delete(bm, geom=list(bad), context='VERTS')
            new = [f for f in bm.faces if f not in W]
            # no underside: it lies in the ground
            under = [f for f in new if f.normal.z < -0.55]; bmesh.ops.delete(bm, geom=under, context='FACES'); new = [f for f in new if f.is_valid]
            for f in new:
                W[f] = 1; ax = max(range(3), key=lambda i: abs(f.normal[i])); i, j = ((1, 2), (0, 2), (0, 1))[ax]
                for l in f.loops: p = l.vert.co - loc; l[uv].uv = (p[i] / TILE + r * 7.3 % 1, p[j] / TILE + r * 3.1 % 1)
        bmesh.ops.triangulate(bm, faces=bm.faces[:]); bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
        for f in bm.faces:
            f.smooth = True
        for e in bm.edges: e.smooth = not (len(e.link_faces) == 2 and e.calc_face_angle(0) > math.radians(48))
        me = bpy.data.meshes.new('%s_LOD%d' % (name, lod)); bm.to_mesh(me); bm.free(); me.materials.append(mat); o = bpy.data.objects.new(me.name, me); bpy.context.scene.collection.objects.link(o); obs.append(o)
        up = sum(1 for p in me.polygons if p.normal.z < -0.6); print('PATCH', me.name, 'stones', sum(s[1] >= least for s in S), 'tris', len(me.polygons), 'size', [round(x, 2) for x in o.dimensions], 'facing down', up)
    for o in bpy.data.objects: o.select_set(o in obs)
    bpy.context.view_layer.objects.active = obs[0]; os.makedirs(OUT, exist_ok=True)
    bpy.ops.export_scene.fbx(filepath=os.path.join(OUT, name + '.fbx'), use_selection=True, object_types={'MESH'}, apply_scale_options='FBX_SCALE_ALL', mesh_smooth_type='FACE', add_leaf_bones=False, bake_anim=False)


for kind in KINDS:
    for n, s in SETS.items():
        if ONLY and kind + n not in ONLY: continue
        bpy.ops.wm.read_factory_settings(use_empty=True); build('c_stones_sandstone_%s_%s' % (kind, n), s)

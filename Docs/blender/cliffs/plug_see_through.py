"""Closes small holes that let the sky show through a finished cliff, without a new bake: a lump of rock goes into the hole, a little behind its rim, in every LOD and in the
collider. It wears the cliff's own texture: its UVs continue those of a stretch of rock right beside the hole.
  blender -b --factory-startup --python-exit-code 1 -P plug_see_through.py -- <cliff fbx> <out fbx> <holes json>
holes json: [[x, y, z, view direction x, y, z, free width], ...] in metres in the cliff's frame, from check_see_through.py; a view straight down means a shaft in the rock base. Prints the vertex counts of all other objects before and after."""
import json, math, os, random, sys
import bmesh, bpy
import numpy as np
from mathutils import Matrix, Vector as V, noise
from mathutils.bvhtree import BVHTree

src, out, holes = sys.argv[sys.argv.index('--') + 1:]
holes = json.load(open(holes))
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.fbx(filepath=src)
objs = [o for o in bpy.data.objects if o.type == 'MESH']
L0 = next(o for o in objs if o.name.endswith('LOD0'))
R = random.Random(5)


def patch(o, X, p, f, need):
    """a stretch of rock near p whose UVs are one flat, even piece of at least `need` metres round its middle: (middle, u and v per metre along two axes)"""
    me = o.data
    uv = me.uv_layers[0].data
    N = X.to_3x3().inverted().transposed()
    cen = np.empty(len(me.polygons) * 3, np.float32)
    me.polygons.foreach_get('center', cen)
    cen = cen.reshape(-1, 3) @ np.array(X.to_3x3()).T + np.array(X.translation)
    d = np.linalg.norm(cen - np.array(p), axis=1)
    near = np.nonzero(d < 6.0)[0]
    best = None
    a = f.orthogonal().normalized()
    b = f.cross(a)
    for i in R.sample(list(near), min(1500, len(near))):
        q = me.polygons[int(i)]
        n = (N @ q.normal).normalized()
        if abs(n.dot(f)) < 0.35:
            continue
        P = [X @ me.vertices[v].co for v in q.vertices]
        T = [V(uv[l].uv) for l in q.loop_indices]
        m = np.array([[(P[1] - P[0]).dot(a), (P[1] - P[0]).dot(b)], [(P[2] - P[0]).dot(a), (P[2] - P[0]).dot(b)]])
        if abs(np.linalg.det(m)) < 1e-6:
            continue
        J = np.linalg.solve(m, np.array([T[1] - T[0], T[2] - T[0]]))          # uv = uv0 + (a, b) J
        c = np.array(cen[int(i)])
        c_uv = np.array(sum(T, V((0, 0))) / 3)
        s = np.linalg.svd(J)[1]
        if s[1] < 0.5 * s[0]:
            continue
        group = near[np.linalg.norm(cen[near] - c, axis=1) < need]
        err, cells = 0.0, set()
        for j in group:
            r = me.polygons[int(j)]
            t = np.mean([uv[l].uv for l in r.loop_indices], axis=0)
            w = V(cen[int(j)] - c)
            g = np.array([w.dot(a), w.dot(b)])
            err = max(err, float(np.linalg.norm(c_uv + g @ J - t) / s[0]))
            cells.add((int(g[0] // (need / 2)), int(g[1] // (need / 2))))
            if err > 0.45 * need:
                break
        score = err / need + 0.03 * d[int(i)] - 0.05 * min(len(cells), 12)
        if len(cells) >= 6 and err < 0.45 * need and (best is None or score < best[0]):
            best = (score, c_uv, J, a, b, float(d[int(i)]), err, int(i))
    return best


def lump(p, f, w, tree, level, foot=False):
    """a dented ball of rock in the hole, wide enough to reach into the rock all round, flat along the view so that it stays behind the rim"""
    a = f.orthogonal().normalized()
    b = f.cross(a)
    # reach: to the rock all round the hole, in the lump's plane
    rim = [min(tree.ray_cast(p, a * math.cos(t) + b * math.sin(t), 2.5)[3] or w, 1.6 if foot else 1.2) for t in np.arange(0, 2 * math.pi, math.pi / 8)]
    bm = bmesh.new()
    bmesh.ops.create_icosphere(bm, subdivisions=level, radius=1.0)
    deep = 0.16 if foot else min(max(0.3 * w, 0.07), 0.30)          # deeper looks like a ball stuck in the hole
    for v in bm.verts:
        c = v.co.copy()
        t = math.atan2(c.y, c.x) % (2 * math.pi) / (math.pi / 8)
        k = int(t)
        r = rim[k % 16] * (1 - t + k) + rim[(k + 1) % 16] * (t - k) + (0.10 if foot else 0.07)
        q = p + a * c.x * r + b * c.y * r + f * c.z * deep
        q += (q - p).normalized() * 0.18 * deep * noise.fractal(q * 5.0, 0.8, 2.0, 3) + f * 0.35 * deep * noise.noise(q * 2.3)
        if not foot:          # broken faces instead of a smooth pillow
            q += f * deep * (0.9 * noise.noise(q * 4.1 + V((7, 3, 1))) + 0.45 * noise.noise(q * 11.0))
        v.co = q
    return bm, max(rim) + 0.15


before = {o.name: len(o.data.vertices) for o in objs}
LODS = sorted((o for o in objs if '_LOD' in o.name and not o.name.startswith('U')), key=lambda o: o.name)
tree0 = BVHTree.FromPolygons([L0.matrix_world @ v.co for v in L0.data.vertices], [tuple(q.vertices) for q in L0.data.polygons])
done = 0
for x, y, z, fx, fy, fz, w in holes:
    p, f = V((x, y, z)), V((fx, fy, fz)).normalized()
    foot = f.z < -0.99          # a shaft down through the rock base: the lid goes just under its rim
    # to the narrowest place of the hole along the view
    best = None
    a, b = f.orthogonal().normalized(), f.cross(f.orthogonal().normalized())
    for s in np.arange(0.0, 1.5, 0.05) if foot else np.arange(-25.0, 25.0, 0.05):          # seen from the side the place is measured in a picture: its depth is a guess
        q = p + f * float(s)
        hit = [tree0.ray_cast(q, a * math.cos(t) + b * math.sin(t), 3.0)[3] for t in np.arange(0, 2 * math.pi, math.pi / 8)]
        if None in hit or max(hit) > (1.5 if foot else 1.2) or min(hit) < 0.01:
            continue
        if best is None or sum(hit) < best[0]:
            best = (sum(hit), q)
            if foot:
                break
    if best is None:
        print('PLUG no closed ring of rock on the line through', tuple(round(c, 1) for c in p), '(a gap between rocks with ground behind it, not a hole)')
        continue
    p = best[1]
    pa = None
    for o in LODS:
        X = o.matrix_world
        k = int(o.name[-1])
        bm, reach = lump(p, f, w, tree0, 3 if k == 0 else 2 if k < 3 else 1, foot)
        if pa is None:
            pa = patch(o, X, p, f, reach) or patch(o, X, p, f, reach * 0.6)
            if pa is None:
                print('PLUG no even stretch of texture near', tuple(round(c, 2) for c in p), 'left open')
                bm.free()
                break
        _, c_uv, J, a, b, dist, err, i0 = pa
        me = o.data
        i = min(i0, len(me.polygons) - 1) if o is L0 else 0
        base = bmesh.new()
        base.from_mesh(me)
        uvl = base.loops.layers.uv
        cl = [l for g in (base.loops.layers.float_color, base.loops.layers.color) for l in g.values()]
        vl = [l for g in (base.verts.layers.float_color, base.verts.layers.color) for l in g.values()]
        base.faces.ensure_lookup_table()
        # material and vertex colours: those of the nearest rock face
        t = BVHTree.FromBMesh(base)
        inv = X.inverted()
        host = base.faces[t.find_nearest(inv @ p)[2]]
        cols, vcols, mat = [host.loops[0][l].copy() for l in cl], [host.verts[0][l].copy() for l in vl], host.material_index
        vs = [base.verts.new(inv @ v.co) for v in bm.verts]
        for v in vs:
            for l, c in zip(vl, vcols):
                v[l] = c
        flip = X.determinant() < 0
        for g in bm.faces:
            order = [vs[v.index] for v in g.verts]
            n = base.faces.new(order[::-1] if flip else order)
            n.smooth, n.material_index = True, mat
            for l in n.loops:
                q = X @ l.vert.co - p
                l[uvl[0]].uv = V(c_uv + np.array([q.dot(a), q.dot(b)]) @ J)
                for u in list(uvl.values())[1:]:
                    l[u].uv = host.loops[0][u].uv
                for lc, c in zip(cl, cols):
                    l[lc] = c
        base.to_mesh(me)
        base.free()
        bm.free()
    else:
        for o in objs:          # bullets and boots: the collider is closed the same way
            if o.name.startswith('U') and o not in LODS:
                bm, _ = lump(p, f, w, tree0, 1, foot)
                base = bmesh.new()
                base.from_mesh(o.data)
                inv = o.matrix_world.inverted()
                vs = [base.verts.new(inv @ v.co) for v in bm.verts]
                for g in bm.faces:
                    base.faces.new([vs[v.index] for v in g.verts]).material_index = 0
                base.to_mesh(o.data)
                base.free()
                bm.free()
        done += 1
        print('PLUG closed ' + ('at the foot' if foot else 'through hole') + ' at (%.1f, %.1f, %.1f), %.2f m wide, texture from %.1f m away, stretch error %.2f m' % (*p, w, pa[5], pa[6]))
for o in objs:
    print('PLUG object', o.name, before[o.name], '->', len(o.data.vertices), 'materials', len(o.data.materials), 'uv', len(o.data.uv_layers), 'colours', [c.name for c in o.data.color_attributes])
print('PLUG %s: %d of %d closed' % (os.path.basename(src), done, len(holes)))
bpy.ops.export_scene.fbx(filepath=out, use_selection=False, object_types={'MESH', 'EMPTY'}, apply_unit_scale=True, apply_scale_options='FBX_SCALE_NONE', axis_forward='-Z', axis_up='Y',
                         use_mesh_modifiers=False, mesh_smooth_type='FACE', add_leaf_bones=False, bake_anim=False, path_mode='AUTO', use_custom_props=True, colors_type='LINEAR')

"""Compares two FBX files and prints what differs: objects, parents, memory points, mesh sizes, slots, UV and colour layers,
and face by face (matched by centre) slot, UVs, colour and corner normals.
    blender --factory-startup -b --python compare.py -- before.fbx after.fbx [before2 after2 ...]"""
import bpy, sys, os, math
from mathutils import Vector
from mathutils.kdtree import KDTree


def snapshot(path):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.fbx(filepath=path)
    bpy.context.view_layer.update()
    out = {}
    for o in bpy.context.scene.objects:
        M = o.matrix_world
        rec = {'type': o.type, 'parent': o.parent.name if o.parent else None, 'matrix': [round(M[i][j], 4) for i in range(4) for j in range(4)],
               'props': {k: str(o[k]) for k in o.keys()}}
        if o.type == 'MESH':
            me = o.data
            rec['mats'] = [m.name if m else None for m in me.materials]
            rec['uvs'] = [u.name for u in me.uv_layers]
            rec['cols'] = sorted((c.name, c.domain, c.data_type) for c in me.color_attributes)
            rec['verts'] = len(me.vertices)
            rec['faces'] = len(me.polygons)
            rec['slot_tris'] = {}
            R = M.to_3x3()
            faces = []
            nrm = me.corner_normals
            cols = {c.name: c for c in me.color_attributes}
            for p in me.polygons:
                pts = [M @ me.vertices[i].co for i in p.vertices]
                c = sum(pts, Vector()) / len(pts)
                mat = me.materials[p.material_index].name if me.materials else None
                rec['slot_tris'][mat] = rec['slot_tris'].get(mat, 0) + len(pts) - 2
                uv = {u.name: [tuple(u.data[l].uv) for l in p.loop_indices] for u in me.uv_layers}
                col = {n: [tuple(a.data[l if a.domain == 'CORNER' else me.loops[l].vertex_index].color) for l in p.loop_indices] for n, a in cols.items()}
                faces.append((c, mat, pts, uv, col, [(R @ nrm[l].vector).normalized() for l in p.loop_indices]))
            rec['f'] = faces
        out[o.name] = rec
    return out


def compare(a, b):
    A, B = snapshot(a), snapshot(b)
    print('CMP =====', os.path.basename(a), '->', os.path.basename(b))
    if sorted(A) != sorted(B):
        print('CMP   OBJECT NAMES differ: only before', sorted(set(A) - set(B)), 'only after', sorted(set(B) - set(A)))
    else:
        print('CMP   objects identical (%d): %s' % (len(A), ', '.join(sorted(A))))
    for name in sorted(set(A) & set(B)):
        x, y = A[name], B[name]
        for key in ('type', 'parent', 'props', 'uvs', 'cols', 'mats'):
            if x.get(key) != y.get(key):
                print('CMP   %s %s: %s -> %s' % (name, key, x.get(key), y.get(key)))
        md = max(abs(p - q) for p, q in zip(x['matrix'], y['matrix']))
        if md > 1e-3:
            print('CMP   %s MATRIX differs by %.4f' % (name, md))
        if x['type'] != 'MESH':
            continue
        kd = KDTree(len(y['f']))
        for i, f in enumerate(y['f']):
            kd.insert(f[0], i)
        kd.balance()
        lost, moved, mat, uvmax, colmax, nmax = 0, 0.0, {}, {}, {}, []
        for c, m, pts, uv, col, nr in x['f']:
            cands = kd.find_range(c, 0.0005)
            if not cands:
                lost += 1
                continue
            best = None
            for _, i, _ in cands:
                g = y['f'][i]
                order = [min(range(len(g[2])), key=lambda k: (g[2][k] - p).length) for p in pts]
                d = max((g[2][k] - p).length for k, p in zip(order, pts))
                nd = max(math.degrees(n.angle(g[5][k], 0.0)) for k, n in zip(order, nr))
                if best is None or (d, nd) < (best[0], best[1]):
                    best = (d, nd, g, order)
            d, nd, g, order = best
            moved = max(moved, d)
            nmax.append(nd)
            if g[1] != m:
                mat[(m, g[1])] = mat.get((m, g[1]), 0) + 1
            for n, vals in uv.items():
                if n in g[3]:
                    dd = max(max(abs(v[0] - g[3][n][k][0]), abs(v[1] - g[3][n][k][1])) for k, v in zip(order, vals))
                    cnt, mx = uvmax.get(n, (0, 0.0))
                    uvmax[n] = (cnt + (dd > 1e-4), max(mx, dd))
            for n, vals in col.items():
                if n in g[4]:
                    dd = max(max(abs(v[j] - g[4][n][k][j]) for j in range(4)) for k, v in zip(order, vals))
                    cnt, mx = colmax.get(n, (0, 0.0))
                    colmax[n] = (cnt + (dd > 0.01), max(mx, dd))
        nmax.sort()
        print('CMP   %s verts %d -> %d, faces %d -> %d; faces without a partner %d, partner corners within %.2f mm' %
              (name, x['verts'], y['verts'], x['faces'], y['faces'], lost, moved * 1000))
        print('CMP     slot tris %s -> %s' % (x['slot_tris'], y['slot_tris']))
        if mat:
            print('CMP     faces that changed slot', mat)
        print('CMP     UV faces changed / largest', {k: (v[0], round(v[1], 4)) for k, v in uvmax.items()},
              '| colour faces changed / largest', {k: (v[0], round(v[1], 3)) for k, v in colmax.items()})
        if nmax:
            print('CMP     corner normals: 99%% within %.1f deg, worst %.1f, faces over 5 deg %d' %
                  (nmax[int(len(nmax) * 0.99)], nmax[-1], sum(1 for v in nmax if v > 5)))


args = sys.argv[sys.argv.index('--') + 1:]
for i in range(0, len(args), 2):
    compare(args[i], args[i + 1])

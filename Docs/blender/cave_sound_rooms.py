"""blender --background --factory-startup --python-exit-code 1 --python mkroom.py -- <jobs.json> <outdir>
jobs: [{name, inner:[x0,y0,z0,x1,y1,z1] (Blender axes), wall, portals:[["x",sign,s0,s1,z0,z1],..], boxvol:bool}]  invisible sound room"""
import bpy, bmesh, json, sys, os, uuid
jobs, out = sys.argv[sys.argv.index('--') + 1:][:2]
def mat(n): return bpy.data.materials.get(n) or bpy.data.materials.new(n)
def mesh(n, V, F, m):
    me = bpy.data.meshes.new(n); me.from_pydata(V, [], F); me.materials.append(mat(m)); o = bpy.data.objects.new(n, me); bpy.context.scene.collection.objects.link(o); return o
def solid(n, boxes, holes, m):
    """union grid: cell is solid when inside a box of boxes and not in holes"""
    g = [sorted({b[i + 3 * k] for b in boxes + holes for k in (0, 1)}) for i in range(3)]
    inside = lambda c, L: any(all(b[i] - 1e-6 < c[i] < b[i + 3] + 1e-6 for i in range(3)) for b in L)
    N = [len(x) - 1 for x in g]; S = {}
    for i in range(N[0]):
        for j in range(N[1]):
            for k in range(N[2]):
                c = [(g[0][i] + g[0][i + 1]) / 2, (g[1][j] + g[1][j + 1]) / 2, (g[2][k] + g[2][k + 1]) / 2]
                if inside(c, boxes) and not inside(c, holes): S[i, j, k] = 1
    ix, V, F = {}, [], []
    def v(*k):
        if k not in ix: ix[k] = len(V); V.append([g[a][k[a]] for a in range(3)])
        return ix[k]
    for c in S:
        for a in range(3):
            for s in (0, 1):
                d = list(c); d[a] += 2 * s - 1
                if tuple(d) in S: continue
                u, w = (a + 1) % 3, (a + 2) % 3; q = []
                for du, dw in ((0, 0), (1, 0), (1, 1), (0, 1)): k = list(c); k[a] += s; k[u] += du; k[w] += dw; q.append(v(*k))
                F.append(q if s else q[::-1])
    o = mesh(n, V, F, m); bm = bmesh.new(); bm.from_mesh(o.data); bmesh.ops.triangulate(bm, faces=bm.faces); bad = sum(len(e.link_faces) != 2 for e in bm.edges); bm.to_mesh(o.data); bm.free(); return o, bad
for j in json.load(open(jobs)):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    x0, y0, z0, x1, y1, z1 = j['inner']; w = j.get('wall', 0.5); D = 'dummyvolume_D3975B51F51E6BD5'
    holes = [[x0, y0, z0, x1, y1, z1]]; P = []; an = []
    if j.get('annex'):   # [half x, half y, z]: thin channels in the rock below. The engine takes the bounding box of the space as the room size
        ax_, ay_, zb = j['annex']; cx, cy = (x0 + x1) / 2, (y0 + y1) / 2; r = .15
        ch = [[cx - r, cy - r, zb, cx + r, cy + r, z0 + .01], [cx - ax_, cy - r, zb, cx + ax_, cy + r, zb + .3], [cx - r, cy - ay_, zb, cx + r, cy + ay_, zb + .3]]
        holes += ch; an = [[c[0] - .1, c[1] - .1, c[2] - .1, c[3] + .1, c[4] + .1, min(c[5] + .1, z0)] for c in ch]
    for n, (ax, sg, s0, s1, a0, a1) in enumerate(j.get('portals', []), 1):
        if ax == 'x':
            p = x1 if sg > 0 else x0; holes.append([min(p, p + sg * w), s0, a0, max(p, p + sg * w), s1, a1]); c = [(p, s0, a0), (p, s1, a0), (p, s1, a1), (p, s0, a1)]; nrm = (sg, 0, 0)
        else:
            p = y1 if sg > 0 else y0; holes.append([s0, min(p, p + sg * w), a0, s1, max(p, p + sg * w), a1]); c = [(s0, p, a0), (s1, p, a0), (s1, p, a1), (s0, p, a1)]; nrm = (0, sg, 0)
        P.append((n, c, nrm))
    bsp, bad = solid('BSP_01', [[x0 - w, y0 - w, z0 - w, x1 + w, y1 + w, z1 + w]] + an, holes, D)
    for n, c, nrm in P:
        o = mesh('PRT_%02d' % n, c, [(0, 1, 2, 3)], 'PRT_ClayCompound_Door')
        if o.data.polygons[0].normal.dot(__import__('mathutils').Vector(nrm)) > 0: o.data.flip_normals()
    if j.get('boxvol'):
        V = [(x, y, z) for x in (x0, x1) for y in (y0, y1) for z in (z0, z1)]; F = [(0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3)]; mesh('BOXVOL_01', V, F, D)
    # two tiny triangles make the bounds of the model. The engine picks a room by these bounds (plus about 0.3 m) and answers 'outdoors' for
    # a picked point outside the space, so the space has to reach well beyond them on all sides
    t = 0.01; a0, b0, c0, a1, b1, c1 = j.get('mesh') or [x0 - w * .5, y0 - w * .5, z0 - w * .5, x1 + w * .5, y1 + w * .5, z1 + w * .5]
    mesh(j['name'], [(a0, b0, c0), (a0 + t, b0, c0), (a0, b0 + t, c0), (a1, b1, c1), (a1 - t, b1, c1), (a1, b1 - t, c1)], [(0, 1, 2), (3, 4, 5)], 'TT_Ground')
    os.makedirs(out, exist_ok=True); bpy.ops.object.select_all(action='SELECT')
    bpy.ops.export_scene.fbx(filepath=os.path.join(out, j['name'] + '.fbx'), use_selection=True, object_types={'MESH', 'EMPTY'}, mesh_smooth_type='EDGE', add_leaf_bones=False, bake_anim=False)
    print('ROOM', j['name'], 'open edges', bad)

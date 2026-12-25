"""The bricked-up tunnel mouth: a hurried wall of mudbricks across the cellar's opening. Origin on the floor, faces -Y (into the cellar), +Y = the tunnel.
  blender --factory-startup -b --python-exit-code 1 --python ch_plug.py [-- small]      small: for a vent, 0.8 x 0.7 m"""
import bpy, math, os, sys
import numpy as np
from mathutils import Vector, Euler, noise
rs = np.random.RandomState(77); SMALL = 'small' in sys.argv; HX, TOP, NAME = (0.40, 0.62, 'ClayCompound_VentPlug') if SMALL else (1.0, 2.32, 'ClayCompound_TunnelPlug'); MAT = bpy.data.materials.new('ClayCompound_Brick')
for o in list(bpy.data.objects): bpy.data.objects.remove(o)


def brick(c, s, e, V, F, U, lod):
    b = len(V); hx, hy, hz = [v / 2 for v in s]; R = Euler(e).to_matrix(); n = {0: 2, 1: 1, 2: 1}[lod]; off = rs.rand(2) * 5; ax = [(1, 2, 0), (2, 0, 1), (0, 1, 2)]; h = (hx, hy, hz)
    for a, u, w in ((0, 1, 2), (1, 2, 0), (2, 0, 1)):
        for sg in (-1, 1):
            if a == 1 and sg == 1 and lod: continue
            k = len(V); g = np.linspace(-1, 1, n + 1)
            for i in g:
                for j in g:
                    p = [0, 0, 0]; p[a], p[u], p[w] = sg, i, j; q = Vector([p[t] * h[t] for t in range(3)])
                    if lod == 0:                                 # worn round, lumpy
                        r = 0.016; core = Vector([max(-h[t] + r, min(h[t] - r, q[t])) for t in range(3)]); dl = q - core
                        if dl.length > 1e-6: q = core + dl.normalized() * r
                        q += noise.noise_vector(Vector(c) * 3.1 + q * 9) * 0.006
                    V.append(tuple(Vector(c) + R @ q))
            for i in range(n):
                for j in range(n):
                    q = [k + i * (n + 1) + j, k + (i + 1) * (n + 1) + j, k + (i + 1) * (n + 1) + j + 1, k + i * (n + 1) + j + 1]; q = q if sg > 0 else q[::-1]
                    for t in ((q[0], q[1], q[2]), (q[0], q[2], q[3])):
                        F.append(t); al = [x for x in (0, 2, 1) if x != a][:2]; U.append([((V[m][al[0]] - c[al[0]] + off[0]) / 1.0, (V[m][al[1]] - c[al[1]] + off[1]) / 1.0) for m in t])


def build(lod, seed=77):
    global rs
    rs = np.random.RandomState(seed); V, F, U = [], [], []; z = -0.03; row = 0
    while z < TOP:
        h = 0.098 + rs.uniform(-.008, .008); x = -HX - rs.uniform(0, .24)
        while x < HX:
            L = 0.275 + rs.uniform(-.04, .03); a = rs.rand(6)
            brick((x + L / 2, (a[0] - .5) * .035 + 0.02 * math.sin(z * 2.2), z + h / 2 + (a[1] - .5) * .01), (L - .012, .15, h - .011), ((a[2] - .5) * .07, (a[3] - .5) * .05, (a[4] - .5) * .08), V, F, U, lod); x += L + 0.004
        z += h; row += 1
    k = len(V); V += [(-HX - .05, 0.035, -.05), (HX + .05, 0.035, -.05), (HX + .05, 0.035, TOP + .08), (-HX - .05, 0.035, TOP + .08)]; b = len(V); V += [(x, y + 0.03, z) for x, y, z in V[k:k + 4]]     # mud behind the joints, both sides
    for t in ((0, 1, 2), (0, 2, 3)): F.append(tuple(k + i for i in t)); U.append([(V[k + i][0], V[k + i][2]) for i in t])
    for t in ((0, 2, 1), (0, 3, 2)): F.append(tuple(b + i for i in t)); U.append([(V[b + i][0], V[b + i][2]) for i in t])
    me = bpy.data.meshes.new('p'); me.from_pydata(V, [], F); me.materials.append(MAT); u = me.uv_layers.new(name='UVMap'); u.data.foreach_set('uv', np.array(U, np.float32).ravel())
    if lod == 0:
        import bmesh
        bm = bmesh.new(); bm.from_mesh(me); bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=0.0004); bm.to_mesh(me); bm.free()
    me.polygons.foreach_set('use_smooth', [lod == 0] * len(me.polygons)); o = bpy.data.objects.new(NAME + '_LOD%d' % lod, me); bpy.context.scene.collection.objects.link(o); print('PLUG LOD', lod, len(me.polygons)); return o


build(0); build(1)
me = bpy.data.meshes.new('UBX_' + NAME); x, y, z0, z1 = HX, 0.1, -.05, TOP + .03; me.from_pydata([(a * x, b * y, c) for a in (-1, 1) for b in (-1, 1) for c in (z0, z1)], [], [(0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3)]); me.materials.append(MAT); o = bpy.data.objects.new(me.name, me); bpy.context.scene.collection.objects.link(o)
m = o.modifiers.new('t', 'TRIANGULATE'); D = os.path.join(os.path.expanduser('~'), 'Documents', 'Shashpul_clay_houses', 'build'); os.makedirs(D, exist_ok=True); bpy.ops.object.select_all(action='SELECT')
bpy.ops.export_scene.fbx(filepath=os.path.join(D, NAME + '.fbx'), use_selection=True, object_types={'MESH'}, use_mesh_modifiers=True, mesh_smooth_type='FACE', add_leaf_bones=False, bake_anim=False)

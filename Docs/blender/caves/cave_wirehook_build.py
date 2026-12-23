"""Rusty wire hook TT_Cave_Wire_Hook: the small anchor GZ_CaveWire places at every hook point, so the cables visibly hang from something.
Design: rotationally symmetric around the origin (the cable point) so spawning with zero angles is always correct:
  - torus ring (major R 0.025 m, minor r 0.006 m) in the horizontal plane at the origin: the cable runs through it,
  - shaft (r 0.013 m) from z 0.01 to 0.14 m up to the ceiling (hook offset is 0.12 m, so the base sits at the rock),
  - base plate (r 0.045 m) at z 0.14-0.155 m, against the ceiling.
Blender +Z becomes Enfusion +Y (up), so the mesh grows towards the ceiling with zero angles. v1: ceiling hooks only.

  blender --factory-startup -b --python-exit-code 1 --python cave_wirehook_build.py -- <out folder>
Output: <out folder>/TT_Cave_Wire_Hook.fbx (single object TT_Cave_Wire_Hook_LOD0, material slot TT_Earth: the
xob.meta maps it to the shell emat, no new textures), wirehook_build.json.
Install with cave_wirehook_install.py (stages meta, prefab, fbx)."""
import json, math, os, sys
import numpy as np
import bpy, bmesh

OUT = sys.argv[sys.argv.index('--') + 1]

R_RING, r_RING = 0.025, 0.006     # torus the cable runs through
R_SHAFT = 0.013                   # shaft to the ceiling
Z_TOP = 0.14                      # shaft top (hook offset is 0.12 m + skin)
R_BASE, T_BASE = 0.045, 0.015     # base plate against the ceiling
UV_SCALE = 1.0 / 2.2 / 16.0       # the cave earth UV1 scale of the shells


def log(s):
    print('[wirehook] ' + s)


# fresh scene
bpy.ops.wm.read_factory_settings(use_empty=True)
me = bpy.data.meshes.new('TT_Cave_Wire_Hook_LOD0')
obj = bpy.data.objects.new('TT_Cave_Wire_Hook_LOD0', me)
bpy.context.scene.collection.objects.link(obj)
bm = bmesh.new()

# torus ring in the XY plane (axis = Z): full revolution, 24 x 10, shared vertex grid
g = [[bm.verts.new(((R_RING + r_RING * math.cos(2 * math.pi * j / 10)) * math.cos(2 * math.pi * i / 24),
                    (R_RING + r_RING * math.cos(2 * math.pi * j / 10)) * math.sin(2 * math.pi * i / 24),
                    r_RING * math.sin(2 * math.pi * j / 10)))
      for j in range(10)] for i in range(24)]
for i in range(24):
    i1 = (i + 1) % 24
    for j in range(10):
        j1 = (j + 1) % 10
        bm.faces.new((g[i][j], g[i1][j], g[i1][j1], g[i][j1]))

def cyl(r, z0, z1, n):
    ring0 = [bm.verts.new((r * math.cos(2 * math.pi * i / n), r * math.sin(2 * math.pi * i / n), z0)) for i in range(n)]
    ring1 = [bm.verts.new((r * math.cos(2 * math.pi * i / n), r * math.sin(2 * math.pi * i / n), z1)) for i in range(n)]
    for i in range(n):
        bm.faces.new((ring0[i], ring0[(i + 1) % n], ring1[(i + 1) % n], ring1[i]))
    c0 = bm.verts.new((0, 0, z0)); c1 = bm.verts.new((0, 0, z1))
    for i in range(n):
        bm.faces.new((c0, ring0[(i + 1) % n], ring0[i]))
        bm.faces.new((c1, ring1[i], ring1[(i + 1) % n]))

cyl(R_SHAFT, 0.01, Z_TOP, 12)                       # shaft up to the ceiling
cyl(R_BASE, Z_TOP, Z_TOP + T_BASE, 16)              # base plate

bm.normal_update()
bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
bmesh.ops.triangulate(bm, faces=list(bm.faces), quad_method='BEAUTY')   # triangles only (pipeline rule)
bm.to_mesh(me)
bm.free()

# UV1: box projection at the earth scale; UV2: constant (0.5, 0.5) = neutral mask sample
uv1 = me.uv_layers.new(name='UVMap'); uv2 = me.uv_layers.new(name='UVMap.001')
loop1 = np.zeros((len(me.loops) * 2)); loop2 = np.full((len(me.loops) * 2), 0.5)
for li, loop in enumerate(me.loops):
    c = me.vertices[loop.vertex_index].co
    ax = abs(c[2])
    if ax >= max(abs(c[0]), abs(c[1])):      # top faces dominate (shaft sides are steep but small)
        u, vv = c[0], c[1]
    elif abs(c[1]) >= abs(c[0]):
        u, vv = c[0], c[2]
    else:
        u, vv = c[1], c[2]
    loop1[li * 2] = u * UV_SCALE; loop1[li * 2 + 1] = vv * UV_SCALE
uv1.data.foreach_set('uv', loop1); uv2.data.foreach_set('uv', loop2)

mat = bpy.data.materials.new('TT_Earth')
me.materials.append(mat)

tris = len(me.polygons)
log('mesh %d tris' % tris)
R = dict(model='TT_Cave_Wire_Hook', tris=tris, slot_tris={'LOD0': {'TT_Earth': tris}}, slots_in_fbx=['TT_Earth'],
        symmetric=True, ceiling_only=True)

bpy.ops.object.select_all(action='DESELECT')
obj.select_set(True)
bpy.context.view_layer.objects.active = obj
bpy.ops.export_scene.fbx(filepath=os.path.join(OUT, 'TT_Cave_Wire_Hook.fbx'), use_selection=True,
                         object_types={'MESH'}, use_mesh_modifiers=True, mesh_smooth_type='EDGE',
                         add_leaf_bones=False, bake_anim=False, path_mode='AUTO')
json.dump(R, open(os.path.join(OUT, 'wirehook_build.json'), 'w'), indent=1)
log('fbx written')

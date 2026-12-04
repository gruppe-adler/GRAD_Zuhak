"""Poplar 6: the destruction pieces of one tree, cut from its finished LOD meshes: stump and felled top.

Run inside Blender right after p6_build.py (p6_all.py does). Both keep the tree's origin, so the top appears exactly
where it stood. They share one jagged break line; the break faces use the vanilla cut wood (Tree_cut_01).
Writes stage/<name>_stump.fbx, stage/<name>_top.fbx and stage/<name>_dst.json.
"""
import bmesh
import bpy
import json
import math
import numpy as np
import zlib
from mathutils import Vector

NAME = bpy.app.driver_namespace.get('p6_name', 'GZ_Poplar_8m')
WORK = "C:/Users/nomisum/Documents/GZ_Poplar_work"
info = json.load(open("%s/stage/%s.json" % (WORK, NAME)))
H = info['height']
ZC = min(max(0.09 * H, 0.18), 0.6)  # height of the break
scene = bpy.data.scenes['GZ_Poplar']
bpy.context.window.scene = scene
lods = [bpy.data.meshes["%s_LOD%d" % (NAME, i)] for i in range(8)]  # LOD0..6 and the impostor
cut_material = bpy.data.materials.get('GZ_Poplar_Cut') or bpy.data.materials.new('GZ_Poplar_Cut')
cut_material.use_nodes = True
cut_material.node_tree.nodes['Principled BSDF'].inputs['Base Color'].default_value = (0.35, 0.19, 0.09, 1)

for o in list(bpy.data.objects):
    if o.name.startswith((NAME + '_stump', NAME + '_top', 'UCX_TreePart_' + NAME)) or o.name.endswith(NAME + '_stump'):
        bpy.data.objects.remove(o)
for m in list(bpy.data.meshes):
    if m.name.startswith((NAME + '_stump', NAME + '_top', 'UCX_TreePart_' + NAME)) or m.name.endswith(NAME + '_stump'):
        bpy.data.meshes.remove(m)

def cut_loops(bm, height=ZC):
    """The outlines the cut left at the break height, as lists of edges."""
    left = {e for e in bm.edges if e.is_boundary and all(abs(v.co.z - height) < 1e-4 for v in e.verts)}
    loops = []
    while left:
        loop, todo = [], [left.pop()]
        while todo:
            e = todo.pop()
            loop.append(e)
            for v in e.verts:
                for other in v.link_edges:
                    if other in left:
                        left.remove(other)
                        todo.append(other)
        loops.append(loop)
    return loops


def shape_of(loop):
    p = np.array([v.co[:2] for e in loop for v in e.verts])
    centre = (p.max(0) + p.min(0)) / 2
    return centre, float(np.median(np.linalg.norm(p - centre, axis=1)))


def cut_bark(bm, upper, height=ZC):
    bm.faces.ensure_lookup_table()
    wood = [f for f in bm.faces if f.material_index == 0]
    geom = list({v for f in wood for v in f.verts}) + list({e for f in wood for e in f.edges}) + wood
    bmesh.ops.bisect_plane(bm, geom=geom, plane_co=(0, 0, height), plane_no=(0, 0, 1), clear_inner=upper,
                           clear_outer=not upper)


# the trunk at the break: the widest outline of the cut through the full detail mesh
probe = bmesh.new()
probe.from_mesh(lods[0])
cut_bark(probe, False)
found = [shape_of(loop) for loop in cut_loops(probe) if len(loop) >= 3]
probe.free()
CENTRE, R = max(found, key=lambda item: item[1])
bark_slot = [m.name for m in lods[0].materials].index('GZ_Poplar_Bark')
bark = np.array([lods[0].vertices[v].co[:] for p in lods[0].polygons if p.material_index == bark_slot for v in p.vertices])


def axis_at(z):
    p = bark[np.abs(bark[:, 2] - z) < 0.2][:, :2]
    return np.median(p, axis=0) if len(p) else CENTRE


pick = np.random.default_rng(zlib.crc32((NAME + 'break').encode()))
turns = np.sort(pick.uniform(-math.pi, math.pi, 11))
TEAR = min(R, 0.065)  # splinters grow with the trunk only up to a point: the pollard's would be half its stump
rises = pick.uniform(-0.2, 1.5, 11) * TEAR
rises[pick.choice(11, 2, replace=False)] = (2.8 * TEAR, 2.0 * TEAR)  # two long splinters


def jag(angle):
    return float(np.interp(angle, turns, rises, period=2 * math.pi))


def cap_uv(p):
    # a patch of splintered wood in the right half of Tree_cut_01 (2:1 sheet)
    return (0.77 + (p[0] - CENTRE[0]) / (2.2 * R) * 0.16, 0.50 + (p[1] - CENTRE[1]) / (2.2 * R) * 0.32)


def break_trunk(bm, upper):
    """Cut the bark at the break, tear the rim and close it. upper: keep what is above."""
    # The rim is only ever pulled outwards, so that no face folds over: the stump is cut at the break and its rim
    # raised, the top is cut above the highest splinter and its rim pulled down
    height = ZC + float(rises.max()) + 0.01 if upper else ZC
    cut_bark(bm, upper, height)

    def on_cut():  # the outline that is the trunk's: the one around its centre
        loops = [loop for loop in cut_loops(bm, height) if len(loop) >= 3]
        if not loops:
            raise RuntimeError('no trunk outline at the break of %s' % NAME)
        return min(loops, key=lambda loop: np.linalg.norm(shape_of(loop)[0] - CENTRE) - shape_of(loop)[1])

    rim = on_cut()
    cuts = max(0, math.ceil(24 / len(rim)) - 1)
    if cuts:
        bmesh.ops.subdivide_edges(bm, edges=rim, cuts=cuts)
        rim = on_cut()
    verts = list({v for e in rim for v in e.verts})
    middle = Vector((sum(v.co.x for v in verts) / len(verts), sum(v.co.y for v in verts) / len(verts), ZC))
    angle = {v: math.atan2(v.co.y - middle.y, v.co.x - middle.x) for v in verts}
    # in the order of the outline itself (a lumpy trunk is not in order of the angle), anticlockwise
    near = {}
    for e in rim:
        a, b = e.verts
        near.setdefault(a, []).append(b)
        near.setdefault(b, []).append(a)
    walk = [verts[0]]
    while len(walk) < len(verts):
        ahead = [v for v in near[walk[-1]] if v not in walk]
        if not ahead:
            raise RuntimeError('the outline at the break of %s is not one ring' % NAME)
        walk.append(ahead[0])
    turn = sum(a.co.x * b.co.y - b.co.x * a.co.y for a, b in zip(walk, walk[1:] + walk[:1]))
    verts = walk if turn > 0 else walk[::-1]
    # bark v per metre on the trunk, so that the splinters carry bark on instead of stretching it
    layer = bm.loops.layers.uv.active
    slopes = []
    for v in verts:
        for loop in v.link_loops:
            other = loop.link_loop_next
            dz = other.vert.co.z - v.co.z
            if abs(dz) > 0.02:
                slopes.append((other[layer].uv.y - loop[layer].uv.y) / dz)
    slope = float(np.median(slopes)) if slopes else 0.5
    for v in verts:
        rise = ZC + jag(angle[v]) - v.co.z
        v.co.z += rise
        for loop in v.link_loops:
            loop[layer].uv.y += rise * slope
    rng = np.random.default_rng(zlib.crc32((NAME + 'face').encode()))  # the same for both halves
    colour = bm.loops.layers.float_color.get('Col')
    inner = []
    for v in verts:
        p = middle.lerp(v.co, 0.55)
        p.z = ZC + 0.45 * jag(angle[v]) + float(rng.uniform(-0.1, 0.55)) * TEAR
        inner.append(bm.verts.new(p))
    heart = bm.verts.new((middle.x, middle.y, ZC + 0.4 * TEAR))
    n = len(verts)
    faces = []
    for k in range(n):
        j = (k + 1) % n
        faces.append((verts[k], verts[j], inner[j], inner[k]))
        faces.append((inner[k], inner[j], heart))
    for corners in faces:
        f = bm.faces.new(corners[::-1] if upper else corners)
        f.material_index = 2
        f.smooth = False
        for loop in f.loops:
            loop[layer].uv = cap_uv(loop.vert.co)
            if colour:
                loop[colour] = (1.0, 1.0, 1.0, 1.0)


def piece(source, name, upper, cap=True):
    bm = bmesh.new()
    bm.from_mesh(source)
    impostor = source.materials[0].name == 'GZ_Poplar_Impostor'
    if impostor:
        bmesh.ops.bisect_plane(bm, geom=bm.verts[:] + bm.edges[:] + bm.faces[:], plane_co=(0, 0, ZC),
                               plane_no=(0, 0, 1), clear_inner=True)
    else:
        leaves = [f for f in bm.faces if f.material_index == 1]
        gone = leaves if not upper else [f for f in leaves if f.calc_center_median().z < ZC]
        bmesh.ops.delete(bm, geom=gone, context='FACES')
        break_trunk(bm, upper)
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    if impostor:
        me.materials.append(source.materials[0])
    else:
        me.materials.append(bpy.data.materials['GZ_Poplar_Bark'])
        me.materials.append(bpy.data.materials['GZ_Poplar_Crown'])
        me.materials.append(cut_material)
        # drop the slot a piece does not use (the stump has no leaves)
        used = sorted({p.material_index for p in me.polygons})
        kept = [me.materials[i] for i in used]
        remap = np.array([used.index(p.material_index) for p in me.polygons], np.int32)
        me.materials.clear()
        for m in kept:
            me.materials.append(m)
        me.polygons.foreach_set('material_index', remap)
    me.update()
    ob = bpy.data.objects.new(name, me)
    scene.collection.objects.link(ob)
    return ob


stump = [piece(lods[i], "%s_stump_LOD%d" % (NAME, k), False) for k, i in enumerate((0, 1, 2))]
top = [piece(lods[i], "%s_top_LOD%d" % (NAME, i), True) for i in range(len(lods))]


def prism(name, usage, low, high):
    """Six-sided collider between two rings (centre x, y, z, radius)."""
    pts = [(x + math.cos(k * math.tau / 6) * r, y + math.sin(k * math.tau / 6) * r, z)
           for x, y, z, r in (low, high) for k in range(6)]
    bm = bmesh.new()
    for p in pts:
        bm.verts.new(tuple(map(float, p)))
    bmesh.ops.convex_hull(bm, input=bm.verts[:])
    bmesh.ops.triangulate(bm, faces=bm.faces[:])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    me.materials.append(bpy.data.materials.get('Wood') or bpy.data.materials.new('Wood'))
    ob = bpy.data.objects.new(name, me)
    ob['usage'] = usage
    scene.collection.objects.link(ob)
    ob.hide_render = True
    return ob


stump_cols = [prism('UCX_Trunk_%s_%s_stump' % (letter, NAME), usage, (*CENTRE, 0.0, R * 1.2), (*CENTRE, ZC + 0.2 * R, R))
              for letter, usage in (('C', 'Tree'), ('F', 'FireGeo'))]
high = ZC + 0.65 * (H - ZC)
upper_centre = axis_at(high)
top_cols = [prism('UCX_TreePart_%s_top' % NAME, 'TreePart', (*CENTRE, ZC + 0.1, R), (*upper_centre, high, 0.55 * R))]


def export(objects, path):
    bpy.ops.object.select_all(action='DESELECT')
    for o in objects:
        o.hide_set(False)
        o.select_set(True)
    bpy.context.view_layer.objects.active = objects[-1]
    bpy.ops.export_scene.fbx(filepath=path, use_selection=True, object_types={'MESH'}, use_mesh_modifiers=True,
                             mesh_smooth_type='EDGE', add_leaf_bones=False, bake_anim=False, path_mode='AUTO',
                             use_custom_props=True, colors_type='LINEAR')
    for o in objects:
        o.hide_set(True)
    bpy.ops.object.select_all(action='DESELECT')


export(stump_cols + stump, "%s/stage/%s_stump.fbx" % (WORK, NAME))
export(top_cols + top, "%s/stage/%s_top.fbx" % (WORK, NAME))


def tris(o):
    return sum(len(p.vertices) - 2 for p in o.data.polygons)


report = {'cut': ZC, 'radius': R, 'stump_colliders': [o.name for o in stump_cols],
          'top_colliders': [o.name for o in top_cols], 'stump_lods': [tris(o) for o in stump],
          'top_lods': [tris(o) for o in top], 'stump_materials': [m.name for m in stump[0].data.materials],
          'top_materials': [m.name for m in top[0].data.materials]}
json.dump(report, open("%s/stage/%s_dst.json" % (WORK, NAME), "w"), indent=1)
print(NAME, 'destruction', json.dumps({k: report[k] for k in ('cut', 'radius', 'stump_lods', 'top_lods')}))

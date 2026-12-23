"""cave_zone_reduce.py - reduces a full resolution cave mesh to a mesh density by zone (user-approved 2026-12-21):
  near the player (floor, anything up to 2.5 m above a floor, passages)  25 tris/m2   (CAVE_D_NEAR)
  out of reach (high walls, ceilings)                                     7.5 tris/m2   (CAVE_D_FAR)
  hidden outer skin, never seen, kept closed for the light                2.5 tris/m2   (CAVE_D_HIDDEN)
(20 / 6 / 2 in the first pilot; the user wanted "a tiny bit more detailed, like 1.25x" after seeing it in the engine.)
The relief lost here goes into the baked normal map (cave_shell_bake.py), so the full resolution mesh must be kept as the high poly.
Open boundary vertices (the kit ring of a mouthpiece) are never moved. Used by the mouth builders; needs a Blender object with identity transform."""
import os
import bmesh
import bpy
from mathutils import Vector
from mathutils.bvhtree import BVHTree

D_NEAR = float(os.environ.get('CAVE_D_NEAR', '25'))
D_FAR = float(os.environ.get('CAVE_D_FAR', '7.5'))
D_HIDDEN = float(os.environ.get('CAVE_D_HIDDEN', '2.5'))
NEAR_H = float(os.environ.get('CAVE_NEAR_H', '2.5'))
NEAR, FAR, HIDDEN = 0, 1, 2
DOWN = Vector((0, 0, -1))


def zones(me, visible_outer, floor_z=0.0):
    """per face: (zone, area). A face that sees rock along its normal faces the air; one that sees nothing is outer skin, hidden unless
    visible_outer(centre) says a neighbouring cave looks at it."""
    V = [v.co.copy() for v in me.vertices]
    T = [tuple(p.vertices) for p in me.polygons]
    bvh = BVHTree.FromPolygons(V, T)
    out = []
    for t in T:
        a, b, c = V[t[0]], V[t[1]], V[t[2]]
        n = (b - a).cross(c - a)
        area = n.length / 2
        if area <= 0:
            out.append((HIDDEN, 0.0))
            continue
        n.normalize()
        ctr = (a + b + c) / 3
        if bvh.ray_cast(ctr + n * 0.002, n, 40)[0] is not None:
            near = n.z > 0.5 or bvh.ray_cast(ctr + n * 0.1, DOWN, NEAR_H)[0] is not None
            out.append((NEAR if near else FAR, area))
        elif visible_outer(ctr):
            out.append((NEAR if ctr.z <= floor_z + NEAR_H else FAR, area))
        else:
            out.append((HIDDEN, area))
    return out


def stats(me, visible_outer):
    z = zones(me, visible_outer)
    res = {}
    for k, nm in ((NEAR, 'near'), (FAR, 'far'), (HIDDEN, 'hidden')):
        n = sum(1 for q, _ in z if q == k)
        area = sum(a for q, a in z if q == k)
        res[nm] = dict(tris=n, area_m2=round(area, 1), tris_per_m2=round(n / area, 1) if area > 0 else 0)
    res['total'] = len(me.polygons)
    return res


def _activate(ob):
    for o in bpy.context.view_layer.objects:
        o.select_set(o is ob)
    bpy.context.view_layer.objects.active = ob


def _collapse_region(ob, pick, ratio):
    """edit mode decimate of the vertices whose faces are all in `pick` (a set of face indices); open boundary vertices stay"""
    _activate(ob)
    bpy.ops.object.mode_set(mode='EDIT')
    bpy.context.tool_settings.mesh_select_mode = (True, False, False)
    bm = bmesh.from_edit_mesh(ob.data)
    bm.faces.ensure_lookup_table()
    for f in bm.faces:
        f.select = False
    for e in bm.edges:
        e.select = False
    n = 0
    for v in bm.verts:
        ok = bool(v.link_faces) and all(f.index in pick for f in v.link_faces) and not any(e.is_boundary for e in v.link_edges)
        v.select = ok
        n += ok
    bm.select_flush_mode()
    bmesh.update_edit_mesh(ob.data)
    if n > 3:
        bpy.ops.mesh.decimate(ratio=max(0.02, min(1.0, ratio)))
    bpy.ops.mesh.select_all(action='SELECT')
    bpy.ops.mesh.quads_convert_to_tris()
    bpy.ops.object.mode_set(mode='OBJECT')


def reduce_by_zone(src, name, visible_outer, log=print):
    """returns a new object `name`: src at the zone densities, materials taken from the nearest full resolution face"""
    hi = src.data
    hi_tree = BVHTree.FromPolygons([v.co.copy() for v in hi.vertices], [tuple(p.vertices) for p in hi.polygons])
    hi_mat = [p.material_index for p in hi.polygons]
    ob = src.copy()
    ob.data = src.data.copy()
    ob.name = name
    ob.data.name = name
    bpy.context.scene.collection.objects.link(ob)
    total_area = sum(p.area for p in hi.polygons)
    # 1) everything down to the near density
    mod = ob.modifiers.new('dec', 'DECIMATE')
    mod.decimate_type, mod.use_collapse_triangulate = 'COLLAPSE', True
    mod.ratio = min(1.0, total_area * D_NEAR / max(1, len(hi.polygons)))
    mod.delimit = {'MATERIAL'}
    _activate(ob)
    bpy.ops.object.modifier_apply(modifier=mod.name)
    log('zoned: uniform pass %d tris for %.0f m2' % (len(ob.data.polygons), total_area))
    # 2) far and hidden together down to the far density, then the hidden skin alone
    for sel, density in (((FAR, HIDDEN), D_FAR), ((HIDDEN,), D_HIDDEN)):
        for attempt in range(4):
            z = zones(ob.data, visible_outer)
            pick = {i for i, (q, _) in enumerate(z) if q in sel}
            area = sum(z[i][1] for i in pick)
            have = len(pick)
            want = sum(z[i][1] * (D_HIDDEN if z[i][0] == HIDDEN and density == D_HIDDEN else density) for i in pick)
            if have <= max(8, want * 1.15):
                break
            total = len(ob.data.polygons)
            _collapse_region(ob, pick, (total - (have - want)) / float(total))
            log('zoned: zone %s pass %d: %d -> %d tris (wanted %.0f in %.0f m2), mesh now %d' % (sel, attempt, have, int(want), want, area, len(ob.data.polygons)))
    me = ob.data
    for p in me.polygons:
        hit = hi_tree.find_nearest(p.center)
        if hit[2] is not None:
            p.material_index = hi_mat[hit[2]]
    me.update()
    return ob

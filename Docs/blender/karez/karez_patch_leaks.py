"""2026-12-23, light leaks and dry channel: changes INSTALLED karez FBX in place of a rebuild (no new bake, same UVs, slots, sockets, collider).
karez_build.py / karez_head.py make the same changes when a piece is built anew.
  * Karez_ShaftSeg_*, K_Shaft: the ring-shaped end faces of the shaft go from TT_Ground (terrain material, lit by the sky) to TT_Earth.
    Neighbouring bores differ by up to 15 cm, so those rims are seen from above and glowed as rings
  * Karez_ShaftCollar*: the top metre of the bore at most 0.545 m, so that a tilted Karez_ShaftHead stays inside the collar's wall;
    its lip up to 14 cm wider, so that no gap opens on the uphill side
  * water: MatRiver writes an opaque pixel (alpha 1) from its own copy of the scene, so the colour layer UNDER it never showed. The two
    layers change places: flow below, colour on top, widened to the channel's sides at its new height
blender --factory-startup -b --python-exit-code 1 --python karez_patch_leaks.py -- <folder with the FBX> <out folder> <folder with the _NMO.tif and _MASK.tif>"""
import bpy, math, os, sys
from mathutils import Vector
from mathutils.bvhtree import BVHTree
SRC, OUT, MAPS = sys.argv[sys.argv.index('--') + 1:][:3]
WATER = ('K_Straight_4', 'K_Curve_30_L', 'K_Curve_30_R', 'K_Shaft', 'K_Side_C_R', 'K_Side_C_L', 'Trans_K_C', 'K_Outlet')
SEGS = {'Karez_ShaftSeg_2': 2.0, 'Karez_ShaftSeg_4': 4.0}
COLLARS = ('Karez_ShaftCollar', 'Karez_ShaftCollar_25', 'Karez_ShaftCollar_17')
FLOW_DZ = 0.01


def smooth(t):
    t = max(0.0, min(1.0, t))
    return t * t * (3 - 2 * t)


def slot(me, name):
    return next(i for i, m in enumerate(me.materials) if m.name.split('.')[0] == name)


def neutral_square(name):
    """(u, v, size) of the biggest square of the piece's NMO and MASK maps that the bake left at its fill (flat normal, AO 1, no layer): the
    rims had one point as UV set 2, without a direction to put the normal map on"""
    import numpy as np
    ok = None
    for kind, fill in (('MASK', (0, 0, 0)), ('NMO', (128 / 255, 128 / 255, 0, 1))):
        im = bpy.data.images.load(os.path.join(MAPS, '%s_%s.tif' % (name, kind)))
        im.colorspace_settings.name = 'Non-Color'
        im.alpha_mode = 'CHANNEL_PACKED'
        w, h = im.size
        a = np.empty(w * h * 4, dtype=np.float32)
        im.pixels.foreach_get(a)
        f = (np.abs(a.reshape(h, w, 4)[..., :len(fill)] - np.array(fill)) < 0.006).all(2)
        c = f.reshape(256, h // 256, 256, w // 256).all((1, 3))              # cells of 1/256
        ok = c if ok is None else ok & c
    best = np.zeros((257, 257), dtype=int)
    for y in range(256):
        for x in range(256):
            if ok[y, x]:
                best[y + 1, x + 1] = 1 + min(best[y, x + 1], best[y + 1, x], best[y, x])
    y, x = np.unravel_index(best.argmax(), best.shape)
    n = int(best[y, x])
    assert n >= 4, (name, n)
    return (x - n + 1) / 256, (y - n + 1) / 256, (n - 2) / 256


def rims(o, axis_y, tops):
    me, M, N = o.data, o.matrix_world, o.matrix_world.to_3x3().normalized()
    g, e, n = slot(me, 'TT_Ground'), slot(me, 'TT_Earth'), 0
    u0, v0, size = neutral_square(o.name.split('_LOD0')[0])
    atlas = me.uv_layers['Atlas'].data
    for p in me.polygons:
        if p.material_index == g:
            c = M @ p.center
            if any(abs(c.z - t) < 0.12 for t in tops) and math.hypot(c.x, c.y - axis_y) < 1.12 and abs((N @ p.normal).z) > 0.5:
                p.material_index = e
                n += 1
                for li, vi in zip(p.loop_indices, p.vertices):
                    q = M @ me.vertices[vi].co
                    atlas[li].uv = (u0 + size * (q.x / 2.6 + 0.5), v0 + size * ((q.y - axis_y) / 2.6 + 0.5))
    print('PATCH %s: %d rim faces to earth, %d TT_Ground left' % (o.name, n, sum(p.material_index == g for p in me.polygons)))


def collar(o):
    M, inv, n = o.matrix_world, o.matrix_world.inverted(), 0
    for v in o.data.vertices:
        c = M @ v.co
        r = math.hypot(c.x, c.y)
        if r > 0.85 and c.z > -0.8:                          # the lip 14 cm wider: on a steep slope the heap's uphill side left a gap
            k = 1 + 0.6 * (r - 0.85) / r * smooth((c.z + 0.8) / 0.3)
            v.co = inv @ Vector((c.x * k, c.y * k, c.z))
            continue
        if r > 0.70 or c.z > -0.10:
            continue
        w = smooth((c.z + 1.45) / 0.3) * smooth((-0.10 - c.z) / 0.08)
        lim = 0.51 + 0.035 * (1 - math.exp(-(r - 0.51) / 0.035)) if r > 0.51 else r
        k = 1 + (lim / r - 1) * w
        if k < 0.9999:
            v.co = inv @ Vector((c.x * k, c.y * k, c.z))
            n += 1
    print('PATCH %s: %d bore vertices moved in' % (o.name, n))


def water(o, outlet):
    me, M = o.data, o.matrix_world
    inv = M.inverted()
    s, f = slot(me, 'TT_WaterSurface'), slot(me, 'TT_WaterFlow')
    co = [M @ v.co for v in me.vertices]
    tree = BVHTree.FromPolygons(co, [p.vertices for p in me.polygons if p.material_index not in (s, f)])
    vs = {v for p in me.polygons if p.material_index == s for v in p.vertices}
    vf = {v for p in me.polygons if p.material_index == f for v in p.vertices}
    assert not vs & vf
    share = (lambda y: smooth((y - 2.6) / 0.6)) if outlet else (lambda y: 1.0)       # the outlet's front, in daylight, stays as it was
    uv = me.uv_layers[0].data
    side = {}
    for p in me.polygons:
        if p.material_index == s:
            for li, vi in zip(p.loop_indices, p.vertices):
                side[vi] = (round(uv[li].uv.x), round(uv[li].uv.y, 4))
    rows = {}
    for vi, (u, v) in side.items():
        rows.setdefault(v, {})[u] = vi
    wide = []
    for v, r in rows.items():
        a, b = r[0], r[1]
        t = share(co[a].y)
        mid = (co[a] + co[b]) / 2 + Vector((0, 0, FLOW_DZ * t))
        for vi in (a, b):
            q = co[vi] + Vector((0, 0, FLOW_DZ * t))
            d = Vector((q.x - mid.x, q.y - mid.y, 0))
            L = d.length
            d.normalize()
            hit = tree.ray_cast(mid, d, L + 0.10)
            if t > 0.5 and hit[0] is not None and (hit[0] - mid).length > L * 0.9:
                q = mid + d * ((hit[0] - mid).length + 0.002)
                wide.append((hit[0] - mid).length - L)
            if outlet:                                    # its end: narrower and sinking under the bed over 1.6 m, no straight edge across
                k = max(0.0, min(1.0, (4.4 - co[a].y) / 1.6))
                q = Vector((mid.x + (q.x - mid.x) * (1 - 0.8 * smooth(k)), mid.y + (q.y - mid.y) * (1 - 0.8 * smooth(k)), q.z - 0.08 * k))
            me.vertices[vi].co = inv @ q
    for vi in vf:
        me.vertices[vi].co = inv @ (co[vi] - Vector((0, 0, FLOW_DZ * share(co[vi].y))))
    print('PATCH %s: water layers swapped, colour strip wider by %.1f..%.1f mm a side (%d of %d)' % (o.name, 1e3 * min(wide), 1e3 * max(wide), len(wide), len(vs)))
    if outlet:                                    # in front of the gallery only the flow layer, as it looked before
        import bmesh
        bm = bmesh.new()
        bm.from_mesh(me)
        bmesh.ops.delete(bm, geom=[q for q in bm.faces if q.material_index == s and max((M @ v.co).y for v in q.verts) < 2.55], context='FACES')
        bm.to_mesh(me)
        bm.free()


for n in WATER + tuple(SEGS) + COLLARS:
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.fbx(filepath=os.path.join(SRC, n + '.fbx'))
    bpy.context.view_layer.update()
    obs = list(bpy.data.objects)
    lod = next(o for o in obs if o.type == 'MESH' and 'LOD0' in o.name)
    if n in SEGS:
        rims(lod, 0.0, (0.0, SEGS[n]))
    if n == 'K_Shaft':
        rims(lod, 2.0, (2.5,))
    if n in COLLARS:
        for o in obs:
            if o.type == 'MESH':
                collar(o)
    if n in WATER:
        water(lod, n == 'K_Outlet')
    for o in obs:
        o.select_set(True)
    bpy.context.view_layer.objects.active = lod
    bpy.ops.export_scene.fbx(filepath=os.path.join(OUT, n + '.fbx'), use_selection=True, object_types={'MESH', 'EMPTY'}, use_mesh_modifiers=True,
                             mesh_smooth_type='EDGE', add_leaf_bones=False, bake_anim=False, path_mode='AUTO')

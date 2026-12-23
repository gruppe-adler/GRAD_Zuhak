"""cave_link_fp.py - first-person / floor close-up review renders of a link piece, lit along the passage so bands / grooves / ridges show (untextured Workbench render).

usage: blender --factory-startup -b --python-exit-code 1 --python Docs/blender/caves/cave_link_fp.py -- <piece.fbx> <piece.json> <out_prefix>
renders (1400 x 900): <out_prefix>_fp_stand_A / _fp_stand_mid / _fp_stand_B  (eye 1.7 m, or lower in a crawl piece, looking along the passage)
                      <out_prefix>_floor_A / _floor_mid / _floor_B / _ceil_mid  (30-50 cm floor close-ups at the three seams, grazing light; ceiling close-up at the joint)
The light travels along the passage (low), so a step or groove across the floor throws a shadow line. Needs the ray-cast helpers of cave_link_profile.py (copied here).
"""
import bpy, sys, json, math
import numpy as np
import mathutils
from mathutils.bvhtree import BVHTree


def centre(half, bend_deg, s):
    b = math.radians(bend_deg)
    if s <= half:
        return (0.0, s), (0.0, 1.0)
    t = s - half
    return (math.sin(b) * t, half + math.cos(b) * t), (math.sin(b), math.cos(b))


def gap(bvh, x, y):
    hits = []
    o = mathutils.Vector((x, y, 9.0))
    d = mathutils.Vector((0, 0, -1))
    for _ in range(12):
        loc, nrm, idx, dist = bvh.ray_cast(o, d)
        if loc is None:
            break
        hits.append((loc.z, nrm.dot(d) > 0))
        o = mathutils.Vector((x, y, loc.z - 1e-4))
    best = None
    for i in range(len(hits) - 1):
        if hits[i][1] and not hits[i + 1][1] and -1.0 <= hits[i + 1][0] <= 1.5 and hits[i][0] - hits[i + 1][0] >= 0.5:
            if best is None or hits[i][0] - hits[i + 1][0] > best[0] - best[1]:
                best = (hits[i][0], hits[i + 1][0])
    return best


def main():
    a = sys.argv[sys.argv.index('--') + 1:]
    fbx, js, prefix = a[0], a[1], a[2]
    J = json.load(open(js))
    half, bend = float(J.get('half_m', 4.4)), float(J.get('bend_deg', 0.0))
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.fbx(filepath=fbx)
    sc = bpy.context.scene
    lod0 = next(o for o in sc.objects if o.type == 'MESH' and o.name.endswith('_LOD0'))
    for o in list(sc.objects):
        if o.type == 'MESH' and o is not lod0:
            o.hide_render = True
        elif o.type != 'MESH' and o.type != 'CAMERA':
            o.hide_render = True
    bpy.context.view_layer.update()
    V = [lod0.matrix_world @ v.co for v in lod0.data.vertices]
    bvh = BVHTree.FromPolygons(V, [tuple(p.vertices) for p in lod0.data.polygons], epsilon=1e-6)
    sc.render.engine = 'BLENDER_WORKBENCH'
    sc.render.resolution_x, sc.render.resolution_y = 1400, 900
    sh = sc.display.shading
    sh.light = 'STUDIO'
    sh.color_type = 'SINGLE'
    sh.single_color = (1.0, 0.94, 0.85)
    sh.show_shadows = True
    sh.shadow_intensity = 0.55
    sh.show_cavity = False
    sc.world = bpy.data.worlds.new('w')
    sc.world.color = (0.18, 0.18, 0.2)
    cam_d = bpy.data.cameras.new('cam')
    cam = bpy.data.objects.new('cam', cam_d)
    sc.collection.objects.link(cam)
    sc.camera = cam

    def render(tag, pos, tgt, lens, light_dir):
        cam_d.lens = lens
        cam_d.clip_start = 0.05
        cam.location = pos
        cam.rotation_euler = (mathutils.Vector(tgt) - mathutils.Vector(pos)).to_track_quat('-Z', 'Y').to_euler()
        sc.display.light_direction = light_dir
        sc.render.filepath = '%s_%s.png' % (prefix, tag)
        bpy.ops.render.render(write_still=True)
        print('render', sc.render.filepath)

    def at(s, u=0.0):
        (px, py), (dx, dy) = centre(half, bend, s)
        nx, ny = dy, -dx
        return px + u * nx, py + u * ny, (dx, dy)

    def stance(s):
        x, y, _ = at(s)
        g = gap(bvh, x, y)
        if not g:
            return None
        h = g[0] - g[1]
        return g[1], g[0], min(1.7, max(0.45, h - 0.3))

    # eye views looking along the passage
    for tag, s_cam, s_tgt in (('fp_stand_A', -0.8, 3.0), ('fp_stand_mid', half - 3.0, half + 3.0), ('fp_stand_B', 2 * half + 0.8, 2 * half - 3.0)):
        x, y, d = at(s_cam)
        st = stance(s_cam)
        if st is None:
            continue
        fl, ce, eye = st
        xt, yt, _ = at(s_tgt)
        stt = stance(s_tgt)
        zt = (stt[0] + 1.0) if stt else fl + 1.0
        sgn = 1.0 if s_tgt > s_cam else -1.0
        ld = (sgn * d[0], sgn * d[1], -0.30)
        render(tag, (x, y, fl + eye), (xt, yt, zt), 20, ld)
    # floor close-ups, 30-50 cm above the floor, 0.9 m before the seam looking along the path, light along the path
    for tag, s_seam, sgn in (('floor_A', 0.0, 1.0), ('floor_mid', half, 1.0), ('floor_B', 2 * half, -1.0)):
        s_cam = s_seam - sgn * 1.0
        x, y, d = at(s_cam)
        st = stance(s_cam)
        xt, yt, _ = at(s_seam + sgn * 0.8)
        stt = stance(s_seam + sgn * 0.8)
        if st is None or stt is None:
            continue
        ld = (sgn * d[0], sgn * d[1], -0.18)
        render(tag, (x, y, st[0] + 0.40), (xt, yt, stt[0]), 28, ld)
    # ceiling close-up at the joint
    x, y, d = at(half - 1.0)
    st = stance(half - 1.0)
    xt, yt, _ = at(half + 0.8)
    stt = stance(half + 0.8)
    if st and stt:
        render('ceil_mid', (x, y, st[0] + 0.5), (xt, yt, stt[1] - 0.1), 30, (d[0], d[1], 0.2))


main()

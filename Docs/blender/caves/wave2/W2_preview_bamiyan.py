"""Fast orthographic Top + Side preview renderer for the 5 Bamiyan cave concepts."""
import os, sys, math
import bpy, bmesh
from mathutils import Vector

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import W2_assets as WA
import W2_engine as WE
import W2_helpers as WH

OUT_DIR = r"C:\Users\nomisum\.gemini\antigravity\brain\5153f0ac-6e9e-446a-9811-cf85f10b75c8"
KEYS = [
    ('travertine', (0.85, 0.72, 0.48, 1.0)),
    ('sanctuary',  (0.76, 0.50, 0.34, 1.0)),
    ('karez',      (0.68, 0.54, 0.40, 1.0)),
    ('faultslot',  (0.74, 0.48, 0.36, 1.0)),
    ('breakdown',  (0.66, 0.44, 0.32, 1.0)),
]


def clear_scene():
    bpy.ops.object.select_all(action='SELECT')
    bpy.ops.object.delete(use_global=False)
    for m in list(bpy.data.meshes):
        bpy.data.meshes.remove(m)
    for m in list(bpy.data.materials):
        bpy.data.materials.remove(m)


def make_mat(name, col, rough=0.75, alpha=1.0):
    m = bpy.data.materials.new(name)
    m.diffuse_color = col
    m.roughness = rough
    m.use_nodes = True
    bsdf = m.node_tree.nodes['Principled BSDF']
    bsdf.inputs['Base Color'].default_value = col
    bsdf.inputs['Roughness'].default_value = rough
    bsdf.inputs['Alpha'].default_value = alpha
    return m


def add_water_plane(name, x, y, z, sx, sy, mat):
    bpy.ops.mesh.primitive_plane_add(size=1.0, location=(x, y, z))
    o = bpy.context.active_object
    o.name = name
    o.scale = (sx, sy, 1.0)
    o.data.materials.append(mat)
    return o


def add_chockstone(name, loc, scale, rot, mat):
    bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=2, radius=1.0, location=loc)
    o = bpy.context.active_object
    o.name = name
    o.scale = scale
    o.rotation_euler = rot
    o.data.materials.append(mat)
    return o


def render_view(cam_obj, path, ortho_scale, loc, rot_deg):
    cam_obj.data.type = 'ORTHO'
    cam_obj.data.ortho_scale = ortho_scale
    cam_obj.location = loc
    cam_obj.rotation_euler = tuple(math.radians(a) for a in rot_deg)
    bpy.context.scene.render.filepath = path
    bpy.ops.render.render(write_still=True)


for key, col in KEYS:
    clear_scene()
    cv, prm = WA.build(key)
    lo, hi = cv.bounds()
    lo = (lo[0], lo[1], -3.0)
    hi = (hi[0], hi[1], prm['h'] + 1.0)
    S, origin = WH.eval_grid(cv.sdf, lo, hi, 0.22)
    verts, tris = WH.mt_surface(S, origin, 0.22, level=0.0)
    bm = WH.to_bmesh(verts, tris)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    me = bpy.data.meshes.new(cv.name)
    bm.to_mesh(me)
    bm.free()
    obj = bpy.data.objects.new(cv.name, me)
    bpy.context.scene.collection.objects.link(obj)

    mat_rock = make_mat('Rock_' + key, col, rough=0.82)
    obj.data.materials.append(mat_rock)

    # Wireframe + solid look via Freestyle/wire or clean lit shading + cutaway
    # Add water / chockstone accents for clarity in preview
    if key == 'travertine':
        wmat = make_mat('Water', (0.12, 0.65, 0.78, 0.72), rough=0.08, alpha=0.72)
        add_water_plane('Pool1', -0.4, -2.0, -0.45, 5.8, 3.6, wmat)
        add_water_plane('Pool2', -0.4, 1.8, -1.05, 5.8, 3.4, wmat)
        add_water_plane('Pool3', -0.4, 4.8, -1.65, 4.4, 2.4, wmat)
    elif key == 'karez':
        wmat = make_mat('Water', (0.10, 0.58, 0.72, 0.75), rough=0.08, alpha=0.75)
        add_water_plane('Stream', -0.35, 0.0, -0.25, 0.9, 19.0, wmat)
        add_water_plane('Cistern', 0.0, 0.0, -0.45, 3.2, 3.2, wmat)
    elif key == 'faultslot':
        cmat = make_mat('Chockstone', (0.48, 0.30, 0.22, 1.0), rough=0.90)
        add_chockstone('Chock1', (-0.8, -3.0, 3.2), (0.95, 0.85, 0.65), (0.3, 0.4, 0.2), cmat)
        add_chockstone('Chock2', (0.2, 0.0, 5.2), (0.90, 1.10, 0.75), (0.5, -0.2, 0.8), cmat)
        add_chockstone('Chock3', (0.9, 3.0, 4.0), (0.85, 0.80, 0.60), (-0.3, 0.5, 0.1), cmat)

    # Lighting + camera
    bpy.ops.object.light_add(type='SUN', location=(10, -10, 25))
    sun = bpy.context.active_object
    sun.data.energy = 3.5
    sun.rotation_euler = (math.radians(35), math.radians(15), math.radians(30))

    bpy.ops.object.light_add(type='AREA', location=(0, 0, 15))
    fill = bpy.context.active_object
    fill.data.energy = 400.0
    fill.data.size = 20.0

    bpy.ops.object.camera_add()
    cam = bpy.context.active_object
    bpy.context.scene.camera = cam

    sc = bpy.context.scene
    sc.render.engine = 'BLENDER_WORKBENCH'
    sc.display.shading.light = 'STUDIO'
    sc.display.shading.color_type = 'MATERIAL'
    sc.display.shading.show_xray = True
    sc.display.shading.xray_alpha = 0.55
    sc.render.resolution_x = 900
    sc.render.resolution_y = 650

    span_y = hi[1] - lo[1]
    span_x = hi[0] - lo[0]
    span_z = hi[2] - lo[2]
    ortho_top = max(span_x, span_y) * 1.15
    ortho_side = max(span_y, span_z) * 1.25

    top_path = os.path.join(OUT_DIR, f"bamiyan_preview_{key}_top.png")
    side_path = os.path.join(OUT_DIR, f"bamiyan_preview_{key}_side.png")
    render_view(cam, top_path, ortho_top, (0.0, 0.0, 30.0), (0.0, 0.0, 0.0))
    render_view(cam, side_path, ortho_side, (30.0, 0.0, (lo[2] + hi[2]) * 0.5), (90.0, 0.0, 90.0))
    print("RENDERED", key, top_path, side_path)

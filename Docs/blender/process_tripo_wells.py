"""Extract embedded 2K Tripo textures, clean/scale/LOD/collider both Tripo photogrammetry Afghan wells,
and render raw previews before Nano Banana PBR enhancement.

Run headless:
  blender --background --factory-startup --python-exit-code 1 --python Docs/blender/process_tripo_wells.py
"""
import os
import math
import time
import shutil
import bpy
import bmesh
from mathutils import Vector

ADDON = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
ASSETS_DIR = os.path.join(ADDON, "Assets", "Props", "Bamiyan")
SCRATCH = os.path.join(os.path.expanduser("~"), ".gemini", "antigravity", "brain", "6c785114-7254-4a19-9998-b8728c631b9e", "scratch")
RAW_DIR = os.path.join(SCRATCH, "tripo_wells_raw")
TEX_OUT = os.path.join(SCRATCH, "tripo_wells_tex")
os.makedirs(TEX_OUT, exist_ok=True)

WELLS = [
    ("Bamiyan_Well_Pulley_01", 2.28),
    ("Bamiyan_Well_Pulley_02", 2.48),
]


def purge_tiny_islands(bm, min_frac=0.008):
    bm.verts.ensure_lookup_table()
    visited = set()
    islands = []
    for v in bm.verts:
        if v.index in visited:
            continue
        comp = []
        stack = [v]
        visited.add(v.index)
        while stack:
            cur = stack.pop()
            comp.append(cur)
            for e in cur.link_edges:
                ov = e.other_vert(cur)
                if ov.index not in visited:
                    visited.add(ov.index)
                    stack.append(ov)
        islands.append(comp)
    total = len(bm.verts)
    to_del = [v for comp in islands if len(comp) < total * min_frac for v in comp]
    if to_del:
        bmesh.ops.delete(bm, geom=to_del, context='VERTS')


def make_ubx(name, x0, x1, y0, y1, z0, z1):
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    sx, sy, sz = x1 - x0, y1 - y0, z1 - z0
    cx, cy, cz = 0.5 * (x0 + x1), 0.5 * (y0 + y1), 0.5 * (z0 + z1)
    for v in bm.verts:
        v.co = Vector((v.co.x * sx + cx, v.co.y * sy + cy, v.co.z * sz + cz))
    bmesh.ops.triangulate(bm, faces=bm.faces[:])
    m = bpy.data.meshes.new(name)
    bm.to_mesh(m); bm.free()
    o = bpy.data.objects.new(name, m)
    bpy.context.scene.collection.objects.link(o)
    return o


for stem, tgt_h in WELLS:
    raw_fbx = os.path.join(RAW_DIR, f"{stem}_raw.fbx")
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.fbx(filepath=raw_fbx)

    # Extract embedded PBR images (albedo, normal, metallic, roughness)
    extracted = {}
    for img in bpy.data.images:
        if img.size[0] == 0:
            continue
        lname = img.name.lower()
        if "norm" in lname:
            slot = "normal"
        elif "rough" in lname:
            slot = "roughness"
        elif "metal" in lname:
            slot = "metallic"
        else:
            slot = "albedo"
        out_p = os.path.join(TEX_OUT, f"{stem}_{slot}.png")
        img.filepath_raw = out_p
        img.file_format = 'PNG'
        img.save()
        extracted[slot] = out_p
        print(f"EXTRACTED {stem} {slot:10s}: {img.size[0]}x{img.size[1]} -> {os.path.basename(out_p)}")

    # Join all meshes
    meshes = [o for o in bpy.context.scene.objects if o.type == 'MESH']
    if len(meshes) > 1:
        bpy.ops.object.select_all(action='DESELECT')
        for m in meshes: m.select_set(True)
        bpy.context.view_layer.objects.active = meshes[0]
        bpy.ops.object.join()
    obj = meshes[0]
    bpy.ops.object.select_all(action='DESELECT')
    obj.select_set(True); bpy.context.view_layer.objects.active = obj
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)

    bm = bmesh.new()
    bm.from_mesh(obj.data)
    purge_tiny_islands(bm, 0.005)
    while bm.loops.layers.color:
        bm.loops.layers.color.remove(bm.loops.layers.color[0])

    xs = [v.co.x for v in bm.verts]
    ys = [v.co.y for v in bm.verts]
    zs = [v.co.z for v in bm.verts]
    sc = tgt_h / max(max(zs) - min(zs), 0.01)
    cx, cy, zmin = 0.5 * (min(xs) + max(xs)), 0.5 * (min(ys) + max(ys)), min(zs)
    for v in bm.verts:
        v.co.x = (v.co.x - cx) * sc
        v.co.y = (v.co.y - cy) * sc
        v.co.z = (v.co.z - zmin) * sc

    bmesh.ops.triangulate(bm, faces=bm.faces[:])
    bm.to_mesh(obj.data); bm.free()
    obj.data.update()

    obj.name = f"{stem}_LOD0"
    mat = bpy.data.materials.new(stem)
    obj.data.materials.clear()
    obj.data.materials.append(mat)

    # Render raw preview before exporting LODs
    mat.use_nodes = True
    nt = mat.node_tree
    bsdf = nt.nodes["Principled BSDF"]
    if "albedo" in extracted:
        t = nt.nodes.new("ShaderNodeTexImage"); t.image = bpy.data.images.load(extracted["albedo"])
        nt.links.new(t.outputs['Color'], bsdf.inputs['Base Color'])
    bsdf.inputs['Roughness'].default_value = 0.85

    sun_data = bpy.data.lights.new("Sun", 'SUN'); sun_data.energy = 3.8
    sun = bpy.data.objects.new("Sun", sun_data); bpy.context.collection.objects.link(sun)
    sun.rotation_euler = (math.radians(48), math.radians(18), math.radians(-38))
    scene = bpy.context.scene
    scene.world = bpy.data.worlds.new("W"); scene.world.use_nodes = True
    scene.world.node_tree.nodes["Background"].inputs[0].default_value = (0.72, 0.78, 0.86, 1.0)
    scene.world.node_tree.nodes["Background"].inputs[1].default_value = 0.75
    cam_data = bpy.data.cameras.new("Cam"); cam_data.lens = 42
    cam = bpy.data.objects.new("Cam", cam_data); bpy.context.collection.objects.link(cam)
    cam.location = Vector((2.6, -2.6, 1.8))
    cam.rotation_euler = (Vector((0, 0, tgt_h * 0.45)) - cam.location).to_track_quat('-Z', 'Y').to_euler()
    scene.camera = cam
    scene.render.engine = 'BLENDER_EEVEE'
    scene.render.resolution_x = 1024; scene.render.resolution_y = 768
    scene.render.image_settings.file_format = 'PNG'
    scene.render.filepath = os.path.join(RAW_DIR, f"preview_{stem}.png")
    bpy.ops.render.render(write_still=True)

    # Remove light/cam before FBX export
    bpy.data.objects.remove(sun, do_unlink=True)
    bpy.data.objects.remove(cam, do_unlink=True)

    # Build LOD1 (45%) and LOD2 (20%) + simple UBX_ collider
    lods = [obj]
    for idx, ratio in ((1, 0.45), (2, 0.20)):
        dup = obj.copy()
        dup.data = obj.data.copy()
        dup.name = f"{stem}_LOD{idx}"
        bpy.context.scene.collection.objects.link(dup)
        mod = dup.modifiers.new("Decimate", 'DECIMATE')
        mod.ratio = ratio
        bpy.context.view_layer.objects.active = dup
        bpy.ops.object.modifier_apply(modifier=mod.name)
        lods.append(dup)

    xs = [v.co.x for v in obj.data.vertices]
    ys = [v.co.y for v in obj.data.vertices]
    zs = [v.co.z for v in obj.data.vertices]
    # Curb collider + frame collider
    make_ubx(f"UBX_{stem}_Curb", min(xs) * 0.65, max(xs) * 0.65, min(ys) * 0.65, max(ys) * 0.65, 0.0, 0.90)
    make_ubx(f"UBX_{stem}_Frame", min(xs) * 0.78, max(xs) * 0.78, min(ys) * 0.35, max(ys) * 0.35, 0.90, max(zs))

    tmp_fbx = os.path.join(SCRATCH, f"{stem}_tripo_clean.fbx")
    dst_fbx = os.path.join(ASSETS_DIR, f"{stem}.fbx")
    bpy.ops.export_scene.fbx(
        filepath=tmp_fbx,
        use_selection=False,
        apply_scale_options='FBX_SCALE_ALL',
        axis_forward='-Z',
        axis_up='Y',
        mesh_smooth_type='FACE',
        bake_anim=False,
    )
    for _ in range(5):
        try:
            shutil.copyfile(tmp_fbx, dst_fbx)
            break
        except OSError:
            time.sleep(0.4)
    print(f"EXPORTED {stem}: LOD0={len(obj.data.polygons)} LOD1={len(lods[1].data.polygons)} LOD2={len(lods[2].data.polygons)} H={max(zs):.2f}m")

print("TRIPO_WELLS_PROCESSED")

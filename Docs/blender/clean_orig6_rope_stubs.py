"""Clean ALL remaining Tripo horizontal/tilted rope stubs from the original 6 Bamiyan_Cloth_*.fbx assets:
- Measures cloth body width at z in [-0.15, -0.09] (safely below the tilted Tripo catenary rope!)
- Cleanly bisects off protruding left/right rope stubs in the top band (z > z_band_min) flush with the cloth
- Removes any floating horizontal rope bar crossing open necklines (Perahan_Cream, Dress_Kuchi)
- Preserves armature, skinning vertex groups, UVs, material slots, LOD0/1/2, and UBX_ collider.
"""
import os
import math
import time
import shutil
import bpy
import bmesh
from mathutils import Vector

ADDON = r"c:\Users\nomisum\Documents\my games\ArmaReforgerWorkbench\addons\Shashpul"
ASSETS_DIR = os.path.join(ADDON, "Assets", "Props", "Bamiyan")
TEX_DIR = os.path.join(ASSETS_DIR, "Textures")
SCRATCH = r"C:\Users\nomisum\.gemini\antigravity\brain\6c785114-7254-4a19-9998-b8728c631b9e\scratch"
OUT_DIR = os.path.join(SCRATCH, "orig6_clean_audit")
os.makedirs(OUT_DIR, exist_ok=True)

# (stem, z_band_min, left_inset, right_inset, clean_neck_bar)
# Note: in Blender coords, +Y is to the RIGHT in our front audit view (+X looking at -X -> +Y is right, -Y is left)
CONFIGS = [
    ("Bamiyan_Cloth_Perahan_Cream",  -0.095, 0.004, 0.004, True),
    ("Bamiyan_Cloth_Shawl_Brown",    -0.060, 0.002, 0.002, False),
    ("Bamiyan_Cloth_Dress_Kuchi",    -0.075, 0.004, 0.004, True),
    ("Bamiyan_Cloth_Rug_Red",        -0.085, 0.004, 0.004, False),
    ("Bamiyan_Cloth_Dupatta_Blue",   -0.070, 0.004, 0.004, False),
    ("Bamiyan_Cloth_Shawl_Striped",  -0.070, 0.004, 0.004, False),
]


def purge_small_islands(bm, min_frac=0.015):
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
    to_del = []
    for comp in islands:
        max_z = max(v.co.z for v in comp)
        if len(comp) < total * min_frac and max_z < 0.038:
            to_del.extend(comp)
    if to_del:
        bmesh.ops.delete(bm, geom=to_del, context='VERTS')


def clean_rope_stubs_on_mesh(obj, z_band_min, left_inset, right_inset, clean_neck_bar):
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    bm.verts.ensure_lookup_table()

    # Measure cloth body width SAFELY BELOW the tilted rope (z in [-0.18, -0.10])
    # Wait: for Perahan_Cream and Dress_Kuchi, sleeves flare outward below -0.10, so use [-0.11, -0.075] for shoulders!
    if clean_neck_bar:
        ref_ys = [v.co.y for v in bm.verts if -0.12 <= v.co.z <= -0.075 and abs(v.co.x) > 0.018]
        if not ref_ys:
            ref_ys = [v.co.y for v in bm.verts if -0.14 <= v.co.z <= -0.08]
    else:
        ref_ys = [v.co.y for v in bm.verts if -0.16 <= v.co.z <= -0.085]

    if not ref_ys:
        bm.free()
        return

    y_min = min(ref_ys) + left_inset
    y_max = max(ref_ys) - right_inset

    # 1. Cleanly bisect off left & right protruding rope stubs in the top band (z in [z_band_min, +0.028])
    for sgn, y_lim in ((-1.0, y_min), (1.0, y_max)):
        stub_verts = [
            v for v in bm.verts
            if z_band_min <= v.co.z <= 0.030 and (sgn * (v.co.y - y_lim) > -0.020)
        ]
        if stub_verts:
            vset = set(stub_verts)
            # Only include edges/faces strictly inside the top band so we never slice the sleeves below!
            edges = [e for e in bm.edges if (e.verts[0] in vset or e.verts[1] in vset) and min(e.verts[0].co.z, e.verts[1].co.z) >= z_band_min - 0.015]
            faces = [f for f in bm.faces if any(v in vset for v in f.verts) and min(v.co.z for v in f.verts) >= z_band_min - 0.015]
            geom = list(vset) + edges + faces
            bmesh.ops.bisect_plane(
                bm,
                geom=geom,
                plane_co=(0.0, y_lim, 0.0),
                plane_no=(0.0, sgn, 0.0),
                clear_outer=True,
            )

    # 2. For shirts/dresses with open necklines, delete thin horizontal rope bar spanning the collar gap
    if clean_neck_bar:
        # Measure pin Y positions (z > 0.045)
        pin_ys = [v.co.y for v in bm.verts if v.co.z > 0.045]
        if pin_ys:
            # Collar gap is in the central 45% between the two pins where rope sits at z in [-0.025, 0.018]
            y_mid = 0.5 * (min(pin_ys) + max(pin_ys))
            half_span = 0.28 * (max(pin_ys) - min(pin_ys))
            neck_rope = [
                v for v in bm.verts
                if -0.022 <= v.co.z <= 0.018
                and abs(v.co.y - y_mid) < half_span
                and abs(v.co.x) < 0.022
            ]
            if neck_rope:
                bmesh.ops.delete(bm, geom=neck_rope, context='VERTS')

    purge_small_islands(bm, min_frac=0.015)

    bm.to_mesh(obj.data)
    bm.free()
    obj.data.update()


def process_all_6():
    for (stem, z_band_min, li, ri, neck) in CONFIGS:
        fbx_path = os.path.join(ASSETS_DIR, f"{stem}.fbx")
        bpy.ops.wm.read_factory_settings(use_empty=True)
        bpy.ops.import_scene.fbx(filepath=fbx_path)

        for o in bpy.data.objects:
            if o.type == 'MESH' and not o.name.startswith("UBX_"):
                clean_rope_stubs_on_mesh(o, z_band_min, li, ri, neck)

        lod0 = [o for o in bpy.data.objects if o.type == 'MESH' and o.name.endswith("_LOD0")][0]
        top_ys = [v.co.y for v in lod0.data.vertices if v.co.z > -0.05]
        print(f"CLEANED {stem:32s} topY=[{min(top_ys):.3f}, {max(top_ys):.3f}]")

        tmp_fbx = os.path.join(SCRATCH, f"{stem}_clean2.fbx")
        bpy.ops.export_scene.fbx(
            filepath=tmp_fbx,
            use_selection=False,
            apply_scale_options='FBX_SCALE_ALL',
            axis_forward='-Z',
            axis_up='Y',
            add_leaf_bones=False,
            mesh_smooth_type='FACE',
            bake_anim=False,
        )
        for attempt in range(5):
            try:
                shutil.copyfile(tmp_fbx, fbx_path)
                break
            except OSError:
                time.sleep(0.4)


def render_audit():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.mesh.primitive_cylinder_add(radius=0.0045, depth=6.0, location=(0, 0, 0), rotation=(math.radians(90), 0, 0))
    rope = bpy.context.active_object
    rmat = bpy.data.materials.new("Rope"); rmat.use_nodes = True
    rmat.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (0.38, 0.28, 0.18, 1.0)
    rope.data.materials.append(rmat)

    front_img = bpy.data.images.load(os.path.join(TEX_DIR, "Bamiyan_EthnicClothes_BCR.tif"))
    fmat = bpy.data.materials.new("Front"); fmat.use_nodes = True
    ftex = fmat.node_tree.nodes.new("ShaderNodeTexImage"); ftex.image = front_img
    fmat.node_tree.links.new(ftex.outputs['Color'], fmat.node_tree.nodes["Principled BSDF"].inputs['Base Color'])
    fmat.node_tree.nodes["Principled BSDF"].inputs['Roughness'].default_value = 0.85

    for i, (stem, *_) in enumerate(CONFIGS):
        y_off = (i - 2.5) * 0.72
        bpy.ops.import_scene.fbx(filepath=os.path.join(ASSETS_DIR, f"{stem}.fbx"))
        lod0 = [o for o in bpy.data.objects if o.type == 'MESH' and o.name == f"{stem}_LOD0"][0]
        for o in list(bpy.data.objects):
            if o != lod0 and o != rope and (o.name.startswith(stem) or o.name.startswith("UBX_") or o.type == 'ARMATURE'):
                bpy.data.objects.remove(o, do_unlink=True)
        lod0.parent = None
        lod0.location = (0.0, y_off, 0.0)
        for mi in range(len(lod0.data.materials)):
            lod0.data.materials[mi] = fmat

    sun_data = bpy.data.lights.new("Sun", 'SUN'); sun_data.energy = 3.2
    sun = bpy.data.objects.new("Sun", sun_data); bpy.context.collection.objects.link(sun)
    sun.rotation_euler = (math.radians(52), math.radians(15), math.radians(-38))

    scene = bpy.context.scene
    scene.world = bpy.data.worlds.new("W"); scene.world.use_nodes = True
    scene.world.node_tree.nodes["Background"].inputs[0].default_value = (0.75, 0.78, 0.82, 1.0)
    scene.world.node_tree.nodes["Background"].inputs[1].default_value = 1.0

    cam_data = bpy.data.cameras.new("Cam")
    cam_data.type = 'ORTHO'
    cam_data.ortho_scale = 4.5
    cam = bpy.data.objects.new("Cam", cam_data); bpy.context.collection.objects.link(cam)
    cam.location = Vector((2.2, 0.0, -0.05))
    cam.rotation_euler = (Vector((0.0, 0.0, -0.05)) - cam.location).to_track_quat('-Z', 'Y').to_euler()
    scene.camera = cam

    scene.render.engine = 'BLENDER_EEVEE'
    scene.render.resolution_x = 2200; scene.render.resolution_y = 650
    scene.render.image_settings.file_format = 'PNG'
    scene.render.filepath = os.path.join(OUT_DIR, "orig6_clean_tops_v2.png")
    bpy.ops.render.render(write_still=True)
    print("ORIG6_CLEAN_V2_DONE")


if __name__ == "__main__":
    process_all_6()
    render_audit()

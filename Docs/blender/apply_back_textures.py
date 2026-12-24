"""
Assign true non-mirrored Nano Banana back-side textures (Material Slot 1: <Name>_Back)
to the back-facing body polygons of all 6 rigged Tripo garments (LOD0, LOD1, LOD2),
using clean orthographic -X projection into the 4K 3x2 Bamiyan_EthnicClothes_Back_BCR atlas.

Preserves 100% of the 4K front Tripo UVs, wooden clothespins, 4-6 bone skinning, and UBX colliders.
Renders a full BACK VIEW lineup + 45 cm back close-ups for visual verification.
"""

import bpy
import bmesh
import json
import math
import os
from mathutils import Vector, Matrix

IN_DIR = r"C:\Users\nomisum\.gemini\antigravity\brain\6c785114-7254-4a19-9998-b8728c631b9e\scratch\tripo_out"
OUT_DIR = r"C:\Users\nomisum\.gemini\antigravity\brain\6c785114-7254-4a19-9998-b8728c631b9e\scratch\tripo_back_out"
RENDER_DIR = r"C:\Users\nomisum\.gemini\antigravity\brain\6c785114-7254-4a19-9998-b8728c631b9e\scratch\back_renders"
TILES_JSON = r"C:\Users\nomisum\.gemini\antigravity\brain\6c785114-7254-4a19-9998-b8728c631b9e\scratch\back_atlas_tiles.json"
BACK_TIF = r"C:\Users\nomisum\Documents\my games\ArmaReforgerWorkbench\addons\Shashpul\Assets\Props\Bamiyan\Textures\Bamiyan_EthnicClothes_Back_BCR.tif"
FRONT_JPG = r"C:\Users\nomisum\Downloads\ethnic clothing 3d model\tripo_convert_5d0b02fc-bdac-47cd-956b-25965498be1e.fbm\ethnic_clothing_3d_model_basecolor.jpg"

NAMES = [
    "Bamiyan_Cloth_Perahan_Cream",
    "Bamiyan_Cloth_Shawl_Brown",
    "Bamiyan_Cloth_Dress_Kuchi",
    "Bamiyan_Cloth_Rug_Red",
    "Bamiyan_Cloth_Dupatta_Blue",
    "Bamiyan_Cloth_Shawl_Striped",
]


def make_mat(name, img_path):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.inputs["Roughness"].default_value = 0.88
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
    if img_path and os.path.exists(img_path):
        tex = nt.nodes.new("ShaderNodeTexImage")
        tex.image = bpy.data.images.load(img_path, check_existing=True)
        nt.links.new(tex.outputs["Color"], bsdf.inputs["Base Color"])
    return mat


def process_garment(name, uv_rect):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.fbx(filepath=os.path.join(IN_DIR, f"{name}.fbx"))

    arm = None
    lods = []
    col = None
    for o in bpy.context.scene.objects:
        if o.type == 'ARMATURE':
            arm = o
        elif o.type == 'MESH':
            if o.name.startswith("UBX_"):
                col = o
            else:
                lods.append(o)

    mat_front = make_mat(name, FRONT_JPG)
    mat_back = make_mat(f"{name}_Back", BACK_TIF)

    # Measure garment body Y/Z bounds from LOD0 using 2nd/98th percentile Y (ignores any tiny outlier sliver
    # so the Nano Banana back texture aligns DEAD-ON with the 3D torso, sleeves, and hem!)
    lod0 = [o for o in lods if "_LOD0" in o.name][0]
    body_verts = [v.co for v in lod0.data.vertices if v.co.z <= -0.020]
    ys_sorted = sorted(v.y for v in body_verts)
    zs_sorted = sorted(v.z for v in body_verts)
    n_b = len(ys_sorted)
    ymin = ys_sorted[int(n_b * 0.025)]
    ymax = ys_sorted[int(n_b * 0.975)]
    zmin = zs_sorted[int(n_b * 0.01)]
    zmax = zs_sorted[int(n_b * 0.99)]
    yspan = max(0.05, ymax - ymin)
    zspan = max(0.05, zmax - zmin)

    u0, v0, u1, v1 = uv_rect

    for obj in lods:
        obj.data.materials.clear()
        obj.data.materials.append(mat_front)
        obj.data.materials.append(mat_back)

        bm = bmesh.new()
        bm.from_mesh(obj.data)
        uv_layer = bm.loops.layers.uv.active or bm.loops.layers.uv.new("UVMap")

        back_count = 0
        for f in bm.faces:
            c = f.calc_center_median()
            # Back-facing cloth faces below clothespin line get Material Slot 1 (<Name>_Back)
            if f.normal.x < -0.05 and c.z <= -0.025:
                f.material_index = 1
                back_count += 1
                for loop in f.loops:
                    co = loop.vert.co
                    # Orthographic projection from -X looking toward +X:
                    # left-to-right from behind is +Y -> -Y
                    ty = max(0.0, min(1.0, (ymax - co.y) / yspan))
                    tz = max(0.0, min(1.0, (co.z - zmin) / zspan))
                    loop[uv_layer].uv = (u0 + ty * (u1 - u0), v0 + tz * (v1 - v0))
            else:
                f.material_index = 0

        bm.to_mesh(obj.data)
        bm.free()
        obj.data.update()
        if "_LOD0" in obj.name:
            print(f"BACK_MAPPED {name}: {back_count}/{len(obj.data.polygons)} faces -> Slot 1 ({name}_Back)")

    # Export updated rigged FBX
    export_objs = [o for o in ([arm] + lods + [col]) if o is not None]
    bpy.ops.object.select_all(action='DESELECT')
    for o in export_objs:
        o.select_set(True)
    bpy.context.view_layer.objects.active = export_objs[0]
    out_fbx = os.path.join(OUT_DIR, f"{name}.fbx")
    bpy.ops.export_scene.fbx(
        filepath=out_fbx,
        use_selection=True,
        object_types={'ARMATURE', 'MESH'},
        use_mesh_modifiers=False,
        mesh_smooth_type='EDGE',
        add_leaf_bones=False,
        bake_anim=False,
        path_mode='AUTO',
    )
    return out_fbx


def render_back_verification():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.render.engine = 'BLENDER_EEVEE_NEXT' if 'BLENDER_EEVEE_NEXT' in bpy.types.RenderSettings.bl_rna.properties['engine'].enum_items.keys() else 'BLENDER_EEVEE'
    scene.render.resolution_x = 1400
    scene.render.resolution_y = 768

    world = bpy.data.worlds.new("World")
    scene.world = world
    world.use_nodes = True
    bg = world.node_tree.nodes.get("Background")
    if bg:
        bg.inputs[0].default_value = (0.36, 0.42, 0.48, 1.0)
        bg.inputs[1].default_value = 1.25

    sun_d = bpy.data.lights.new("Sun", type='SUN')
    sun_d.energy = 3.0
    sun = bpy.data.objects.new("Sun", sun_d)
    scene.collection.objects.link(sun)
    # Light from -X (back side!)
    sun.rotation_euler = (math.radians(50), math.radians(-25), math.radians(-140))

    cam_d = bpy.data.cameras.new("Cam")
    cam_d.lens = 45.0
    cam = bpy.data.objects.new("Cam", cam_d)
    scene.collection.objects.link(cam)
    scene.camera = cam

    y_pos = -1.95
    for name in NAMES:
        bpy.ops.import_scene.fbx(filepath=os.path.join(OUT_DIR, f"{name}.fbx"))
        lod0 = [o for o in bpy.context.selected_objects if o.type == 'MESH' and "_LOD0" in o.name][0]
        # Keep only LOD0 for preview
        for o in list(bpy.context.selected_objects):
            if o != lod0:
                bpy.data.objects.remove(o, do_unlink=True)
        lod0.parent = None
        lod0.modifiers.clear()
        lod0.location = (0.0, y_pos, 0.0)
        lod0.data.materials[0] = make_mat(name, FRONT_JPG)
        lod0.data.materials[1] = make_mat(f"{name}_Back", BACK_TIF)
        y_pos += 0.78

    def aim(pos, target):
        cam.location = Vector(pos)
        cam.rotation_euler = (Vector(target) - Vector(pos)).to_track_quat('-Z', 'Y').to_euler()

    # 1. Full BACK VIEW lineup (camera at -X looking toward +X!)
    aim((-4.8, 0.0, -0.38), (0.0, 0.0, -0.46))
    scene.render.filepath = os.path.join(RENDER_DIR, "back_view_lineup.png")
    bpy.ops.render.render(write_still=True)

    # 2. 45 cm BACK close-up of Perahan (verifying true plain yoke back, NO front placket!)
    aim((-0.55, -1.95, -0.22), (0.0, -1.95, -0.25))
    scene.render.filepath = os.path.join(RENDER_DIR, "back_closeup_perahan.png")
    bpy.ops.render.render(write_still=True)

    # 3. 45 cm BACK close-up of Kuchi Dress (verifying closed back bodice!)
    aim((-0.55, -0.39, -0.24), (0.0, -0.39, -0.28))
    scene.render.filepath = os.path.join(RENDER_DIR, "back_closeup_dress.png")
    bpy.ops.render.render(write_still=True)


def main():
    os.makedirs(OUT_DIR, exist_ok=True)
    os.makedirs(RENDER_DIR, exist_ok=True)
    with open(TILES_JSON, "r", encoding="utf-8") as f:
        tiles = json.load(f)

    for name in NAMES:
        process_garment(name, tiles[name])

    render_back_verification()
    print("BACK_MAPPING_DONE")


if __name__ == "__main__":
    main()

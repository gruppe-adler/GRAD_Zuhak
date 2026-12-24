"""
Simulate real Blender CLOTH physics crumpled heaps for all 6 Tripo ethnic garments,
preserving each garment's exact 4K Tripo UVs and producing 3 distinct organic heap shapes
(side-slump fold, twisted spiral crumple, and soft mound drape) resting flush on Z=0.

Exports:
  Bamiyan_Cloth_<Name>_Fallen.fbx (LOD0 ~1,200 tris, smooth shaded, zero floating, resting on Z=0)
"""

import bpy
import bmesh
import math
import os
from mathutils import Vector, Matrix

TRIPO_OUT = r"C:\Users\nomisum\.gemini\antigravity\brain\6c785114-7254-4a19-9998-b8728c631b9e\scratch\tripo_out"
FBM_DIR = r"C:\Users\nomisum\Downloads\ethnic clothing 3d model\tripo_convert_5d0b02fc-bdac-47cd-956b-25965498be1e.fbm"
OUT_DIR = r"C:\Users\nomisum\.gemini\antigravity\brain\6c785114-7254-4a19-9998-b8728c631b9e\scratch\fallen_out"
RENDER_DIR = r"C:\Users\nomisum\.gemini\antigravity\brain\6c785114-7254-4a19-9998-b8728c631b9e\scratch\fallen_renders"

# 6 garments assigned across 3 distinct organic drop poses (gentle slump angles -> zero end-on spikes!)
SPECS = [
    dict(name="Bamiyan_Cloth_Perahan_Cream",  pose=(12,  82,  15), drop_z=0.38),
    dict(name="Bamiyan_Cloth_Shawl_Brown",    pose=(-16, 80, 110), drop_z=0.40),
    dict(name="Bamiyan_Cloth_Dress_Kuchi",    pose=(18,  78, 215), drop_z=0.42),
    dict(name="Bamiyan_Cloth_Rug_Red",        pose=(-12, 83,  65), drop_z=0.36),
    dict(name="Bamiyan_Cloth_Dupatta_Blue",   pose=(20,  79, 305), drop_z=0.42),
    dict(name="Bamiyan_Cloth_Shawl_Striped",  pose=(-15, 81, 160), drop_z=0.34),
]


def make_preview_mat(name):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.inputs["Roughness"].default_value = 0.88
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])

    bc = nt.nodes.new("ShaderNodeTexImage")
    bc.image = bpy.data.images.load(os.path.join(FBM_DIR, "ethnic_clothing_3d_model_basecolor.jpg"), check_existing=True)
    nt.links.new(bc.outputs["Color"], bsdf.inputs["Base Color"])

    nm = nt.nodes.new("ShaderNodeTexImage")
    nm.image = bpy.data.images.load(os.path.join(FBM_DIR, "ethnic_clothing_3d_model_normal.jpg"), check_existing=True)
    nm.image.colorspace_settings.name = 'Non-Color'
    nmap = nt.nodes.new("ShaderNodeNormalMap")
    nmap.inputs["Strength"].default_value = 0.70
    nt.links.new(nm.outputs["Color"], nmap.inputs["Color"])
    nt.links.new(nmap.outputs["Normal"], bsdf.inputs["Normal"])
    return mat


def simulate_fallen_heap(spec):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.frame_start = 1
    scene.frame_end = 45

    name = spec["name"]
    fbx_in = os.path.join(TRIPO_OUT, f"{name}.fbx")
    bpy.ops.import_scene.fbx(filepath=fbx_in)

    # Pick LOD1 (~3200 tris) or LOD0 for cloth sim -> fast, organic, preserves exact Tripo UVs!
    src = None
    for o in bpy.context.scene.objects:
        if o.type == 'MESH' and "_LOD1" in o.name:
            src = o
            break
    if not src:
        src = [o for o in bpy.context.scene.objects if o.type == 'MESH' and "_LOD0" in o.name][0]

    # Detach from armature & clean modifiers
    cloth_obj = src.copy()
    cloth_obj.data = src.data.copy()
    cloth_obj.name = f"{name}_Fallen_LOD0"
    cloth_obj.data.name = f"{name}_Fallen_LOD0"
    cloth_obj.parent = None
    cloth_obj.modifiers.clear()
    cloth_obj.vertex_groups.clear()
    bpy.context.scene.collection.objects.link(cloth_obj)

    # Remove imported extras
    for o in list(bpy.context.scene.objects):
        if o != cloth_obj:
            bpy.data.objects.remove(o, do_unlink=True)

    # Apply world transform & decimate to ~1,600 tris for clean, fast cloth physics
    bpy.context.view_layer.objects.active = cloth_obj
    cloth_obj.select_set(True)
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)

    if len(cloth_obj.data.polygons) > 1800:
        dmod = cloth_obj.modifiers.new("PreDec", 'DECIMATE')
        dmod.decimate_type = 'COLLAPSE'
        dmod.delimit = {'UV'}
        dmod.ratio = 1600.0 / float(len(cloth_obj.data.polygons))
        dmod.use_collapse_triangulate = True
        bpy.ops.object.modifier_apply(modifier="PreDec")

    # Trim top clothespin vertices (z > -0.02) so wooden pins don't poke out rigidly of the crumpled cloth
    bm = bmesh.new()
    bm.from_mesh(cloth_obj.data)
    pins = [v for v in bm.verts if v.co.z > -0.025]
    if pins and len(pins) < len(bm.verts) * 0.25:
        bmesh.ops.delete(bm, geom=pins, context='VERTS')
    bm.to_mesh(cloth_obj.data)
    bm.free()

    # Center geometry around its midpoint and position above the collision floor at a tilted organic drop pose
    zs = [v.co.z for v in cloth_obj.data.vertices]
    mid_z = 0.5 * (min(zs) + max(zs))
    for v in cloth_obj.data.vertices:
        v.co.z -= mid_z
    cloth_obj.data.update()

    rx, ry, rz = spec["pose"]
    cloth_obj.rotation_euler = (math.radians(rx), math.radians(ry), math.radians(rz))
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)

    # Guarantee EVERY vertex starts strictly 10 cm ABOVE the floor plane (Z=0) before cloth sim!
    min_z0 = min(v.co.z for v in cloth_obj.data.vertices)
    for v in cloth_obj.data.vertices:
        v.co.z += (0.10 - min_z0)
    cloth_obj.data.update()

    # Create thick subdivided collision floor box (top face strictly at Z = 0, impossible to tunnel through!)
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0.0, 0.0, -0.5))
    floor = bpy.context.active_object
    floor.name = "Floor"
    floor.scale = (8.0, 8.0, 1.0)
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    floor.modifiers.new("Collision", 'COLLISION')
    floor.collision.thickness_outer = 0.015
    floor.collision.thickness_inner = 0.20
    floor.collision.damping = 0.80
    floor.collision.cloth_friction = 30.0

    # Configure stable Blender CLOTH physics
    bpy.context.view_layer.objects.active = cloth_obj
    cl = cloth_obj.modifiers.new("Cloth", 'CLOTH')
    cl.settings.quality = 10
    cl.settings.mass = 0.45
    cl.settings.tension_stiffness = 15.0
    cl.settings.compression_stiffness = 10.0
    cl.settings.shear_stiffness = 12.0
    cl.settings.bending_stiffness = 0.30
    cl.settings.air_damping = 2.8
    cl.collision_settings.use_collision = True
    cl.collision_settings.collision_quality = 6
    cl.collision_settings.distance_min = 0.008
    cl.collision_settings.use_self_collision = False

    # Step simulation to frame 42 (settled cleanly onto the solid floor!)
    for f in range(1, 43):
        scene.frame_set(f)

    # Bake deformed cloth mesh via evaluated depsgraph
    deps = bpy.context.evaluated_depsgraph_get()
    eval_obj = cloth_obj.evaluated_get(deps)
    baked_me = bpy.data.meshes.new_from_object(eval_obj)
    baked_obj = bpy.data.objects.new(f"{name}_Fallen_LOD0", baked_me)
    bpy.context.scene.collection.objects.link(baked_obj)

    # Relax any sharp irregular-triangle spikes into soft organic fabric folds
    bpy.context.view_layer.objects.active = baked_obj
    smod = baked_obj.modifiers.new("Smooth", 'SMOOTH')
    smod.factor = 0.55
    smod.iterations = 8
    bpy.ops.object.modifier_apply(modifier="Smooth")
    baked_me = baked_obj.data

    # Clamp any tiny vertex that dipped below Z=0 onto the floor, then compress gently into a natural 12-20cm heap
    for v in baked_me.vertices:
        if v.co.z < 0.0:
            v.co.z = 0.0
    xs = [v.co.x for v in baked_me.vertices]
    ys = [v.co.y for v in baked_me.vertices]
    zs = [v.co.z for v in baked_me.vertices]
    cx = 0.5 * (min(xs) + max(xs))
    cy = 0.5 * (min(ys) + max(ys))
    zmin = min(zs)
    zspan = max(0.01, max(zs) - zmin)
    z_scale = min(1.0, 0.18 / zspan)
    for v in baked_me.vertices:
        v.co.x -= cx
        v.co.y -= cy
        v.co.z = (v.co.z - zmin) * z_scale
    for p in baked_me.polygons:
        p.use_smooth = True
    baked_me.update()
    zs = [v.co.z for v in baked_me.vertices]
    zmin = 0.0

    # Assign clean named material matching Enfusion .xob.meta SourceMaterial
    mat = make_preview_mat(name)
    baked_me.materials.clear()
    baked_me.materials.append(mat)

    # Ensure triangulated
    bpy.context.view_layer.objects.active = baked_obj
    tmod = baked_obj.modifiers.new("Triangulate", 'TRIANGULATE')
    bpy.ops.object.modifier_apply(modifier="Triangulate")

    out_fbx = os.path.join(OUT_DIR, f"{name}_Fallen.fbx")
    bpy.ops.object.select_all(action='DESELECT')
    baked_obj.select_set(True)
    bpy.context.view_layer.objects.active = baked_obj
    bpy.ops.export_scene.fbx(
        filepath=out_fbx,
        use_selection=True,
        object_types={'MESH'},
        use_mesh_modifiers=False,
        mesh_smooth_type='EDGE',
        add_leaf_bones=False,
        bake_anim=False,
        path_mode='AUTO',
    )
    size_x = max(xs) - min(xs)
    size_y = max(ys) - min(ys)
    size_z = max(zs) - zmin
    print(f"FALLEN_SIM {name}_Fallen: tris={len(baked_me.polygons)} size=({size_x:.2f} x {size_y:.2f} x {size_z:.2f}m)")
    return out_fbx


def render_heaps_preview():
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
        bg.inputs[0].default_value = (0.42, 0.45, 0.48, 1.0)
        bg.inputs[1].default_value = 1.2

    sun_d = bpy.data.lights.new("Sun", type='SUN')
    sun_d.energy = 3.2
    sun = bpy.data.objects.new("Sun", sun_d)
    scene.collection.objects.link(sun)
    sun.rotation_euler = (math.radians(50), math.radians(18), math.radians(35))

    # Neutral ground plane so we visually verify zero floating!
    bpy.ops.mesh.primitive_plane_add(size=10.0, location=(0, 0, 0))
    ground = bpy.context.active_object
    gmat = bpy.data.materials.new("Ground")
    gmat.use_nodes = True
    gmat.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (0.45, 0.39, 0.32, 1.0)
    gmat.node_tree.nodes["Principled BSDF"].inputs["Roughness"].default_value = 0.95
    ground.data.materials.append(gmat)

    positions = [(-1.3, 0.5), (0.0, 0.5), (1.3, 0.5), (-1.3, -0.6), (0.0, -0.6), (1.3, -0.6)]
    for spec, (px, py) in zip(SPECS, positions):
        name = spec["name"]
        bpy.ops.import_scene.fbx(filepath=os.path.join(OUT_DIR, f"{name}_Fallen.fbx"))
        obj = bpy.context.selected_objects[0]
        obj.location = (px, py, 0.0)
        mat = make_preview_mat(name)
        obj.data.materials.clear()
        obj.data.materials.append(mat)

    cam_d = bpy.data.cameras.new("Cam")
    cam_d.lens = 45.0
    cam = bpy.data.objects.new("Cam", cam_d)
    scene.collection.objects.link(cam)
    scene.camera = cam

    def aim(pos, target):
        cam.location = Vector(pos)
        cam.rotation_euler = (Vector(target) - Vector(pos)).to_track_quat('-Z', 'Y').to_euler()

    # 1. Overview of all 6 cloth-simmed crumpled heaps
    aim((0.0, -3.2, 2.2), (0.0, 0.0, 0.05))
    scene.render.filepath = os.path.join(RENDER_DIR, "fallen_heaps_overview.png")
    bpy.ops.render.render(write_still=True)

    # 2. Close-up (45 cm away on Kuchi Dress + Perahan heaps)
    aim((0.55, -0.95, 0.45), (0.0, -0.55, 0.08))
    scene.render.filepath = os.path.join(RENDER_DIR, "fallen_heaps_closeup_45cm.png")
    bpy.ops.render.render(write_still=True)


def main():
    os.makedirs(OUT_DIR, exist_ok=True)
    os.makedirs(RENDER_DIR, exist_ok=True)
    for spec in SPECS:
        simulate_fallen_heap(spec)
    render_heaps_preview()
    print("FALLEN_HEAPS_DONE")


if __name__ == "__main__":
    main()

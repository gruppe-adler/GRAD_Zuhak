"""Close-up checks (30-50 cm) for the arch strip ends and the breakable windows.

    blender --background --factory-startup FarewellGate_01.blend --python render_windows_check.py

Uses the scene set-up of render_verification.py, adds the three staged window FBXs (_scratch/export/Windows) next to the gate
on a dark backdrop in plain materials (intact glass | shattered glass | frame), and renders: arch strip end on both faces,
the window in the wall, and the three window models.
"""
import bpy, math, os
from mathutils import Vector

HERE = os.path.dirname(os.path.abspath(__file__))
src = open(os.path.join(HERE, "render_verification.py"), encoding="utf-8").read().split("# --- OVERVIEWS ---")[0]
exec(compile(src, "render_verification_header", "exec"))

# --- 1. arch strip ends (the strip must stop at the moulding, no grey corner past the pilaster) ---
render_shot("check_arch_end_welcome_R", (4.55, 2.20, 5.35), (5.10, 1.78, 5.60), lens_mm=24, sun_az_deg=148, res=(1400, 1000))
render_shot("check_arch_end_welcome_L", (-4.55, 2.20, 5.35), (-5.10, 1.78, 5.60), lens_mm=24, sun_az_deg=148, res=(1400, 1000))
render_shot("check_arch_end_farewell_R", (4.55, -2.20, 5.35), (5.10, -1.78, 5.60), lens_mm=24, sun_az_deg=-32, res=(1400, 1000))

# --- 2. the window in the wall (+Y face: opens into the stair shaft) at about 45 cm ---
render_shot("check_window_in_wall_45cm", (8.21, 2.15, 5.00), (8.21, 1.46, 5.00), lens_mm=24, sun_az_deg=148, res=(1000, 1400))

# --- 3. the three exported window models side by side, 40 cm in front of the camera ---
for o in list(bpy.data.objects):
    if o.name.startswith("Gate_"):
        o.hide_render = True
ground = bpy.data.objects.get("Ground")
if ground:
    ground.hide_render = True
mats = {}
for name, col, rough, alpha in (("frame", (0.80, 0.62, 0.12, 1), 0.55, 1.0), ("glass", (0.55, 0.72, 0.82, 1), 0.05, 0.45), ("dst", (0.55, 0.72, 0.82, 1), 0.05, 0.6)):
    m = bpy.data.materials.new("chk_" + name)
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = col
    b.inputs["Roughness"].default_value = rough
    b.inputs["Alpha"].default_value = alpha
    mats[name] = m
bg = bpy.data.objects.new("Backdrop", bpy.data.meshes.new("Backdrop"))
import bmesh
bm = bmesh.new()
vs = [bm.verts.new(p) for p in ((-30, 40.2, -5), (30, 40.2, -5), (30, 40.2, 15), (-30, 40.2, 15))]
bm.faces.new(vs)
bm.to_mesh(bg.data)
bm.free()
bm_mat = bpy.data.materials.new("chk_back")
bm_mat.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (0.05, 0.05, 0.06, 1)
bg.data.materials.append(bm_mat)
scene.collection.objects.link(bg)

for i, (base, mat) in enumerate((("Glass_FarewellGate_01", "glass"), ("Glass_FarewellGate_01_dst", "dst"), ("Win_FarewellGate_01", "frame"))):
    before = set(bpy.data.objects)
    bpy.ops.import_scene.fbx(filepath=os.path.join(HERE, "_scratch", "export", "Windows", base + ".fbx"))
    for o in set(bpy.data.objects) - before:
        if o.name.startswith("UTM_"):
            o.hide_render = True
            o.location.x += 20 + 1.2 * i
            o.location.y += 40
            continue
        if o.type == "MESH":
            o.data.materials.clear()
            o.data.materials.append(mats[mat])
        o.location.x += 20 + 1.2 * i
        o.location.y += 40
        o.location.z += 0.0
# also show the intact glass inside the frame: frame + glass overlap exactly (same pivot), so a fourth set of the glass at the frame position
render_shot("check_window_parts_glass", (20.0 + 0.0, 39.05, 0.82), (20.0, 40.0, 0.82), lens_mm=24, sun_az_deg=148, res=(1000, 1400))
render_shot("check_window_parts_dst", (21.2, 39.05, 0.82), (21.2, 40.0, 0.82), lens_mm=24, sun_az_deg=148, res=(1000, 1400))
render_shot("check_window_parts_frame", (22.4, 39.05, 0.82), (22.4, 40.0, 0.82), lens_mm=24, sun_az_deg=148, res=(1000, 1400))

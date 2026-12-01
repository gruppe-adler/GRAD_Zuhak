"""Render Cycles GPU photorealistic overviews + mandatory 30-50 cm first-person close-up inspections.

    blender --background --factory-startup FarewellGate_01.blend --python render_verification.py
"""
import bpy, bmesh, math, os
from mathutils import Vector

HERE = os.path.dirname(os.path.abspath(__file__))
PREVIEWS = os.path.join(HERE, "previews")
os.makedirs(PREVIEWS, exist_ok=True)

scene = bpy.context.scene
if "Gate_Collider" in bpy.data.objects:
    bpy.data.objects["Gate_Collider"].hide_render = True
scene.render.engine = "CYCLES"
try:
    prefs = bpy.context.preferences.addons["cycles"].preferences
    prefs.compute_device_type = "HIP"
    prefs.get_devices()
    gpu = False
    for dev in prefs.devices:
        dev.use = (dev.type == "HIP")
        if dev.use:
            gpu = True
    scene.cycles.device = "GPU" if gpu else "CPU"
except Exception:
    scene.cycles.device = "CPU"

scene.cycles.samples = 96
scene.cycles.use_denoising = False  # Keep raw pixel sharpness so we verify true 1:1 texel crispness!
scene.view_settings.view_transform = "AgX"
scene.view_settings.look = "AgX - Medium High Contrast"

# Add realistic Bamiyan asphalt road + dusty gravel shoulder ground plane at Z = 0.0 for natural bounce light!
bm_g = bmesh.new()
for x0, x1, col, rough in (
    (-45.0, 45.0, (0.28, 0.23, 0.17, 1.0), 0.92),  # Bamiyan valley dusty earth
    (-4.6,   4.6, (0.075, 0.075, 0.08, 1.0), 0.78), # Two-lane asphalt highway
):
    z_g = 0.002 if abs(x0) < 10 else 0.0
    vs = [bm_g.verts.new((x0, -60.0, z_g)), bm_g.verts.new((x1, -60.0, z_g)),
          bm_g.verts.new((x1,  60.0, z_g)), bm_g.verts.new((x0,  60.0, z_g))]
    f = bm_g.faces.new(vs)
    f.material_index = 0 if abs(x0) > 10 else 1

me_g = bpy.data.meshes.new("Ground")
bm_g.to_mesh(me_g)
bm_g.free()
for mname, col, rough in (("Earth", (0.28, 0.23, 0.17, 1.0), 0.92), ("Asphalt", (0.075, 0.075, 0.08, 1.0), 0.78)):
    mg = bpy.data.materials.new(mname)
    bsdf = mg.node_tree.nodes["Principled BSDF"]
    bsdf.inputs["Base Color"].default_value = col
    bsdf.inputs["Roughness"].default_value = rough
    me_g.materials.append(mg)
scene.collection.objects.link(bpy.data.objects.new("Ground", me_g))

# Nishita / Hosek physical sky + crisp high-altitude Bamiyan afternoon sun
world = bpy.data.worlds.new("BamiyanSky")
nt = world.node_tree
nt.nodes.clear()
w_out = nt.nodes.new("ShaderNodeOutputWorld")
bg = nt.nodes.new("ShaderNodeBackground")
sky = nt.nodes.new("ShaderNodeTexSky")
sky.sky_type = "MULTIPLE_SCATTERING" if hasattr(sky, "sky_type") else "NISHITA"
try:
    sky.sun_disc = False
    sky.sun_elevation = math.radians(42.0)
    sky.sun_rotation = math.radians(38.0)
    sky.altitude = 2500.0  # Bamiyan elevation 2,500m!
    sky.air_density = 1.0
    sky.dust_density = 1.2
except Exception:
    pass
bg.inputs["Strength"].default_value = 0.34
nt.links.new(sky.outputs["Color"], bg.inputs["Color"])
nt.links.new(bg.outputs["Background"], w_out.inputs["Surface"])
scene.world = world

sun_d = bpy.data.lights.new("MainSun", "SUN")
sun_d.energy = 2.85
sun_d.angle = math.radians(0.55)
sun_d.color = (1.0, 0.96, 0.90)
sun_o = bpy.data.objects.new("MainSun", sun_d)
scene.collection.objects.link(sun_o)

cam_d = bpy.data.cameras.new("VerifyCam")
cam_d.clip_start = 0.03
cam_o = bpy.data.objects.new("VerifyCam", cam_d)
scene.collection.objects.link(cam_o)
scene.camera = cam_o


def render_shot(name, pos, tgt, lens_mm, sun_az_deg, res=(1800, 1012)):
    scene.render.resolution_x, scene.render.resolution_y = res
    cam_d.lens = lens_mm
    cam_o.location = Vector(pos)
    cam_o.rotation_euler = (Vector(tgt) - Vector(pos)).to_track_quat("-Z", "Y").to_euler()
    sun_o.rotation_euler = (math.radians(46.0), 0.0, math.radians(sun_az_deg))
    out_p = os.path.join(PREVIEWS, f"{name}.png")
    scene.render.filepath = out_p
    bpy.ops.render.render(write_still=True)
    dist = (Vector(tgt) - Vector(pos)).length
    print(f"Rendered {name} (camera-to-surface dist ~ {dist:.2f}m)")


# --- OVERVIEWS ---
# 1. Welcome to Bamiyan City (+Y face showing Winged Adler niches & rain-drip weathering)
render_shot("final_overview_welcome", (0.0, 23.5, 3.8), (0.0, 1.70, 4.8), lens_mm=32, sun_az_deg=148)
# 2. Farewell / Good bye (-Y face showing rain streaks under sills/niches & road dust)
render_shot("final_overview_farewell", (0.0, -23.5, 3.8), (0.0, -1.70, 4.8), lens_mm=32, sun_az_deg=-32)
# 3. Elevated 3/4 architectural view (showing outermost-end arched entrance, stone stoop, stairwell balustrade & turret portals)
render_shot("final_overview_3q", (17.5, 16.5, 8.2), (1.0, 0.0, 4.4), lens_mm=32, sun_az_deg=138)

# --- FIRST-PERSON GAMEPLAY & CLOSE-UP VERIFICATION (35-45 cm close-ups per AGENTS.md!) ---
# 4. First-person soldier POV standing on rooftop Wing Walkway looking through turret archway across central bridge!
render_shot("final_rooftop_bridge_pov", (-8.1, 0.66, 9.02), (3.5, 0.52, 8.65), lens_mm=26, sun_az_deg=142, res=(1600, 1000))

# 5. Outermost-end arched doorway + 3-step stone stoop looking up sunlit interior Flight 1 stairs!
render_shot("final_closeup_entrance_stairs", (14.4, 1.55, 1.85), (10.5, 0.68, 1.72), lens_mm=28, sun_az_deg=120, res=(1600, 1066))

# 6. 46 cm close-up: 3D Sandstone Winged Facepalming Monk-Eagle Relief (+Y face, X=10.17, Y=+1.72) with grazing sun
render_shot("final_closeup_adler_42cm", (10.17, 2.18, 4.86), (10.17, 1.72, 4.86), lens_mm=20, sun_az_deg=118, res=(1600, 1066))

# 7. 40 cm close-up: Projecting window sill corner & vertical rain-drip streaks beneath sill (-Y face, X=8.56, Z=4.04)
render_shot("final_closeup_weathering_sill_40cm", (8.52, -2.10, 4.02), (8.56, -1.70, 4.04), lens_mm=24, sun_az_deg=-38, res=(1600, 1066))

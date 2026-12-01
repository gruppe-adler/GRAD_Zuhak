"""Render clay/material-ID views of gate_geo.blend to verify traced geometry before baking."""
import bpy, math, os
from mathutils import Vector

HERE = os.path.dirname(os.path.abspath(__file__))
PREVIEWS = os.path.join(HERE, "previews")
os.makedirs(PREVIEWS, exist_ok=True)

PALETTE = {
    "FG_BRICK":  (0.58, 0.34, 0.21, 1.0),
    "FG_TRIM":   (0.92, 0.90, 0.86, 1.0),
    "FG_PLINTH": (0.84, 0.84, 0.82, 1.0),
    "FG_WOOD":   (0.76, 0.56, 0.14, 1.0),
    "FG_GLASS":  (0.14, 0.22, 0.28, 1.0),
    "FG_DARK":   (0.03, 0.03, 0.03, 1.0),
    "FG_METAL":  (0.52, 0.54, 0.56, 1.0),
    "FG_PLAQUE": (0.86, 0.80, 0.68, 1.0),
}
for name, col in PALETTE.items():
    m = bpy.data.materials.get(name)
    if m and m.node_tree:
        bsdf = m.node_tree.nodes.get("Principled BSDF")
        if bsdf:
            bsdf.inputs["Base Color"].default_value = col
            bsdf.inputs["Roughness"].default_value = 0.25 if name == "FG_GLASS" else 0.78
            if name == "FG_METAL":
                bsdf.inputs["Metallic"].default_value = 0.85

scene = bpy.context.scene
scene.render.engine = "BLENDER_EEVEE"
scene.render.resolution_x = 1600
scene.render.resolution_y = 900

world = bpy.data.worlds.new("ClayWorld")
bg = world.node_tree.nodes.get("Background")
bg.inputs["Color"].default_value = (0.55, 0.65, 0.78, 1.0)
bg.inputs["Strength"].default_value = 0.9
scene.world = world

for rx, ry, rz, e in ((48, 0, 32, 3.2), (52, 0, 212, 2.8)):
    ld = bpy.data.lights.new("Sun", "SUN")
    ld.energy = e
    lo = bpy.data.objects.new("Sun", ld)
    lo.rotation_euler = [math.radians(a) for a in (rx, ry, rz)]
    scene.collection.objects.link(lo)

cam_d = bpy.data.cameras.new("Cam")
cam_d.lens = 35
cam_o = bpy.data.objects.new("Cam", cam_d)
scene.collection.objects.link(cam_o)
scene.camera = cam_o

def look(pos, tgt):
    cam_o.location = Vector(pos)
    cam_o.rotation_euler = (Vector(tgt) - Vector(pos)).to_track_quat("-Z", "Y").to_euler()

for tag, pos, tgt in (
    ("geo_farewell_negY", (0.0, -24.5, 4.9), (0.0, 0.0, 4.8)),
    ("geo_welcome_posY",  (0.0,  24.5, 4.9), (0.0, 0.0, 4.8)),
    ("geo_3q_welcome",    (14.5, 20.0, 8.2), (0.0, 0.0, 4.6)),
    ("geo_buddha_close",  (10.17, 4.8, 4.35), (10.17, 1.70, 4.25)),
):
    look(pos, tgt)
    scene.render.filepath = os.path.join(PREVIEWS, f"{tag}.png")
    bpy.ops.render.render(write_still=True)
    print("Rendered", tag)

"""EEVEE look-dev renders. render(views, object_name, prefix) -> previews/<prefix>_<view>.png"""
import bpy, math, os
from mathutils import Vector

HERE = os.path.dirname(os.path.abspath(__file__))

# name: (eye, target, lens)
VIEWS = {
    "front": ((-4, -108, 40), (0, 0, 8), 45),
    "base": ((-40, -42, 3.4), (-14, -16, 1.6), 35),
    "base_rear": ((38, 44, 3.6), (14, 17, 1.8), 35),
    "rear": ((6, 108, 40), (0, 0, 8), 45),
    "west": ((-92, -52, 34), (-12, 0, 8), 45),
    "eye_walls": ((1.5, -12.5, 10.3), (3.5, -3.0, 12.0), 24),
    "eye_caves": ((-20.5, -17.0, 4.6), (-19.0, -5.0, 4.4), 28),
    "eye_rock": ((-30.0, 19.0, 5.2), (-28.0, 6.0, 6.5), 26),
    "close": ((2.4, -5.0, 10.4), (3.6, -3.2, 10.8), 35),
}


def render(views=("front",), object_name="HI_Castle", prefix="tex", size=(1920, 1080), eye_override=None):
    scene = bpy.context.scene
    ns = {"__file__": os.path.join(HERE, "preview_material.py"), "__name__": "x"}
    exec(compile(open(ns["__file__"]).read(), ns["__file__"], "exec"), ns)
    obj = bpy.data.objects[object_name]
    ns["assign"](obj)
    ns["lights"]()
    cam = bpy.data.objects.get("CAM_view")
    if not cam:
        cam = bpy.data.objects.new("CAM_view", bpy.data.cameras.new("CAM_view"))
        scene.collection.objects.link(cam)
    scene.camera = cam
    try:
        scene.render.engine = "BLENDER_EEVEE_NEXT"
    except TypeError:
        scene.render.engine = "BLENDER_EEVEE"
    eevee = scene.eevee
    eevee.taa_render_samples = 24
    for attr, value in (("use_shadows", True), ("use_raytracing", True), ("use_gtao", True)):
        if hasattr(eevee, attr):
            setattr(eevee, attr, value)
    scene.view_settings.view_transform = "AgX"
    scene.render.resolution_x, scene.render.resolution_y = size
    sun = bpy.data.objects["LGT_sun"]
    hidden = {o: o.hide_render for o in scene.objects}
    for o in scene.objects:
        o.hide_render = not (o == obj or o.type in ("LIGHT", "CAMERA"))
        if o.type == "LIGHT" and o.name != "LGT_sun":
            o.hide_render = True
    paths = []
    for name in views:
        eye, target, lens = VIEWS[name] if isinstance(name, str) else name[1]
        label = name if isinstance(name, str) else name[0]
        cam.data.type = "PERSP"
        cam.data.lens = lens
        cam.data.clip_start = 0.03
        cam.data.clip_end = 1000
        cam.location = Vector(eye)
        cam.rotation_euler = (Vector(target) - Vector(eye)).to_track_quat("-Z", "Y").to_euler()
        # the sun stays on the camera side, as in the reference sheets
        sun.rotation_euler = (0.92, 0.0, -0.85 + (math.pi if eye[1] > target[1] else 0.0))
        scene.render.filepath = os.path.join(HERE, "previews", f"{prefix}_{label}.png")
        bpy.ops.render.render(write_still=True)
        paths.append(scene.render.filepath)
    for o, h in hidden.items():
        o.hide_render = h
    return paths

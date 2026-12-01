"""Preview renders. shot(name, eye, target, objects, lens) writes previews/<name>.png."""
import bpy, math, os
import numpy as np
from mathutils import Vector

HERE = os.path.dirname(os.path.abspath(__file__))


def _camera():
    cam = bpy.data.objects.get("CAM_view")
    if not cam:
        cam = bpy.data.objects.new("CAM_view", bpy.data.cameras.new("CAM_view"))
        bpy.context.scene.collection.objects.link(cam)
    return cam


def shot(name, eye, target, objects, lens=35, size=(1600, 900), color="VERTEX", cull=False):
    """Workbench render of only `objects`."""
    scene = bpy.context.scene
    cam = _camera()
    cam.data.type = "PERSP"
    cam.data.lens = lens
    cam.data.clip_start = 0.05
    cam.data.clip_end = 1000
    cam.location = Vector(eye)
    cam.rotation_euler = (Vector(target) - Vector(eye)).to_track_quat("-Z", "Y").to_euler()
    scene.camera = cam
    scene.render.engine = "BLENDER_WORKBENCH"
    sh = scene.display.shading
    sh.light = "STUDIO"
    sh.color_type = color
    sh.show_cavity = True
    sh.cavity_type = "BOTH"
    sh.show_shadows = True
    sh.shadow_intensity = 0.35
    sh.show_backface_culling = cull
    sh.show_xray = False
    scene.render.resolution_x, scene.render.resolution_y = size
    hidden = {o: o.hide_render for o in scene.objects}
    for o in scene.objects:
        o.hide_render = o.name not in objects
    scene.render.filepath = os.path.join(HERE, "previews", name + ".png")
    bpy.ops.render.render(write_still=True)
    for o, h in hidden.items():
        o.hide_render = h
    return scene.render.filepath


ZONE_COLOURS = {"mud": (0.42, 0.17, 0.09), "rock": (0.62, 0.40, 0.20), "ground": (0.45, 0.27, 0.20), "carved": (0.25, 0.14, 0.10)}


def preview_colour(obj):
    """Adds a viewport colour attribute derived from the zone masks."""
    me = obj.data
    n = len(me.vertices)
    z = np.empty(n * 4, np.float32)
    me.attributes["zone"].data.foreach_get("color", z)
    z = z.reshape(-1, 4)
    carved = z[:, 2:3]
    mud, rock = z[:, 0:1], z[:, 1:2]
    ground = np.clip(1 - mud - rock - carved, 0, 1)
    c = (mud * ZONE_COLOURS["mud"] + rock * ZONE_COLOURS["rock"] + ground * ZONE_COLOURS["ground"]
         + carved * ZONE_COLOURS["carved"])
    rgba = np.ones((n, 4), np.float32)
    rgba[:, :3] = c
    attr = me.color_attributes.get("preview") or me.color_attributes.new("preview", "FLOAT_COLOR", "POINT")
    attr.data.foreach_set("color", rgba.ravel())
    me.color_attributes.active_color = attr
    me.color_attributes.render_color_index = me.color_attributes.find("preview")

"""Photo-style Cycles renders used to judge CitadelTower_01 (preview scene only, not part of the asset).

    blender --factory-startup -b CitadelTower_01.blend --python judge_render.py -- <out_dir> <tag> [view ...]
"""
import bpy, math, os, sys
from mathutils import Vector, noise

ADDON = r"c:\Users\nomisum\Documents\my games\ArmaReforgerWorkbench\addons\Shashpul"
LAYERS = os.path.join(ADDON, "Prefabs", "Rocks", "Cliffs", "_Layers")
GROUND_Z = -2.25          # the rock is meant to be sunk into the terrain

# name: (eye, target, lens mm, sun azimuth deg, sun elevation deg)
VIEWS = {
    "photo_back": ((4.5, 17.0, -0.4), (0.0, 0.5, 1.6), 38, 40, 34),
    "photo_front": ((-9.0, -17.5, 2.6), (0.0, -1.2, 0.9), 40, 215, 38),
    "concept": ((0.0, -24.0, 19.0), (0.0, -1.1, 0.4), 55, 235, 45),
    "side": ((17.0, -5.0, 1.0), (0.0, -0.5, 1.3), 40, 300, 28),
    "cu_wall": ((-0.9, 5.55, 1.35), (0.35, 4.55, 1.5), 28, 55, 38),
    "cu_inner": ((0.6, 1.3, 1.65), (-0.8, 3.5, 1.5), 22, 200, 62),
    "cu_foot": ((3.9, 5.6, 0.75), (2.5, 4.3, -0.2), 26, 60, 40),
    "rock": ((-8.5, 9.5, 0.3), (-3.2, 3.6, -1.1), 35, 330, 36),
    "beams": ((7.6, 5.4, 2.1), (3.2, 1.3, 2.55), 42, 55, 30),
    # first person, about 40 cm from one beam: eye and target come from the mesh
    "cu_beam": (None, None, 35, 40, 32),
    "cu_beam_side": (None, None, 30, 40, 32),
}


def cycles_gpu(scene):
    prefs = bpy.context.preferences.addons['cycles'].preferences
    prefs.compute_device_type = 'HIP'
    prefs.get_devices()
    for d in prefs.devices:
        d.use = d.type == 'HIP'
    scene.render.engine = 'CYCLES'
    scene.cycles.device = 'GPU'


def ground():
    n, size = 260, 130.0
    verts, faces = [], []
    for j in range(n + 1):
        for i in range(n + 1):
            x, y = (i / n - 0.5) * size, (j / n - 0.5) * size
            h = noise.noise(Vector((x * 0.09, y * 0.09, 0))) * 0.55 + noise.noise(Vector((x * 0.5, y * 0.5, 3))) * 0.09
            verts.append((x, y, GROUND_Z + h))
    for j in range(n):
        for i in range(n):
            a = j * (n + 1) + i
            faces.append((a, a + 1, a + n + 2, a + n + 1))
    me = bpy.data.meshes.new("judge_ground")
    me.from_pydata(verts, [], faces)
    for p in me.polygons:
        p.use_smooth = True
    ob = bpy.data.objects.new("judge_ground", me)
    bpy.context.scene.collection.objects.link(ob)
    mat = bpy.data.materials.new("judge_sand")
    mat.use_nodes = True
    nt = mat.node_tree
    bsdf = next(x for x in nt.nodes if x.type == "BSDF_PRINCIPLED")
    tc = nt.nodes.new("ShaderNodeNewGeometry")
    mp = nt.nodes.new("ShaderNodeMapping")
    mp.inputs["Scale"].default_value = (0.42, 0.42, 0.42)
    nt.links.new(tc.outputs["Position"], mp.inputs[0])
    t = nt.nodes.new("ShaderNodeTexImage")
    t.image = bpy.data.images.load(os.path.join(LAYERS, "CliffLayer_Scree_BCR.tif"), check_existing=True)
    nt.links.new(mp.outputs[0], t.inputs[0])
    mix = nt.nodes.new("ShaderNodeMix"); mix.data_type = 'RGBA'; mix.blend_type = 'MULTIPLY'
    mix.inputs[0].default_value = 1.0
    mix.inputs[7].default_value = (1.35, 1.25, 1.15, 1)
    nt.links.new(t.outputs["Color"], mix.inputs[6])
    nt.links.new(mix.outputs[2], bsdf.inputs["Base Color"])
    bump = nt.nodes.new("ShaderNodeBump")
    bump.inputs["Distance"].default_value = 0.08
    nt.links.new(t.outputs["Color"], bump.inputs["Height"])
    nt.links.new(bump.outputs[0], bsdf.inputs["Normal"])
    bsdf.inputs["Roughness"].default_value = 0.95
    me.materials.append(mat)


def setup_world(scene, az, el):
    w = bpy.data.worlds.new("judge_sky")
    w.use_nodes = True
    nt = w.node_tree
    bg = next(x for x in nt.nodes if x.type == "BACKGROUND")
    sky = nt.nodes.new("ShaderNodeTexSky")
    sky.sky_type = 'NISHITA'
    sky.sun_elevation = math.radians(el)
    sky.sun_rotation = math.radians(az)
    sky.sun_size = math.radians(0.6)
    sky.air_density = 1.0
    sky.dust_density = 2.0
    nt.links.new(sky.outputs[0], bg.inputs[0])
    bg.inputs[1].default_value = 0.055
    scene.world = w
    return sky


def beam_view(scene, from_side, beam=3):
    """Camera about 40 cm from the cut face (or flank) of one beam, from the wood mesh itself."""
    me = scene.objects["CitadelTower_01_Wood"].data
    per_beam = len(me.vertices) // 9
    vs = [me.vertices[i].co for i in range(beam * per_beam, (beam + 1) * per_beam)]
    tip = vs[-1].copy()                               # centre of the cut
    root = sum(vs[:20], Vector()) / 20                # centre of the ring inside the wall
    axis = (tip - root).normalized()
    across = axis.cross(Vector((0, 0, 1))).normalized()
    if from_side:
        tgt = tip - axis * 0.16
        return tgt + across * 0.42 + Vector((0, 0, -0.12)) + axis * 0.12, tgt
    return tip + axis * 0.38 + across * 0.17 + Vector((0, 0, -0.07)), tip


def main():
    args = sys.argv[sys.argv.index("--") + 1:]
    out, tag, views = args[0], args[1], args[2:] or ["photo_back", "photo_front"]
    scene = bpy.context.scene
    target = bpy.data.scenes.get("CitadelTower_01")
    if target:
        scene = target
        bpy.context.window.scene = target
    for o in list(scene.objects):
        if o.type in ('LIGHT', 'CAMERA'):
            o.hide_render = True
    ground()
    if scene.objects.get("judge_ground") is None:
        scene.collection.objects.link(bpy.data.objects["judge_ground"])
    cycles_gpu(scene)
    scene.cycles.samples = 96
    scene.cycles.use_denoising = True
    scene.view_settings.view_transform = 'AgX'
    scene.view_settings.look = 'None'
    scene.view_settings.exposure = 0.0
    scene.render.resolution_x, scene.render.resolution_y = 1500, 1100
    cam = bpy.data.objects.new("judge_cam", bpy.data.cameras.new("judge_cam"))
    scene.collection.objects.link(cam)
    scene.camera = cam
    for v in views:
        eye, tgt, lens, az, el = VIEWS[v]
        if v.startswith("cu_beam"):
            eye, tgt = beam_view(scene, v.endswith("side"))
        cam.location = Vector(eye)
        cam.rotation_euler = (Vector(tgt) - Vector(eye)).to_track_quat('-Z', 'Y').to_euler()
        cam.data.lens = lens
        cam.data.clip_start = 0.02
        setup_world(scene, az, el)
        scene.render.filepath = os.path.join(out, "%s_%s.png" % (tag, v))
        bpy.ops.render.render(write_still=True)
        print("RENDERED", scene.render.filepath)


main()

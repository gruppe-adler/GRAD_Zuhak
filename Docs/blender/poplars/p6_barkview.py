"""Poplar 6: compare bark versions on the game meshes (headless Blender).

    blender --factory-startup -b -t 4 --python-exit-code 1 --python p6_barkview.py -- <out> <addon tree folder>
            <close,tree,far,lods> <label=folder> [<label=folder> ...]

A folder holds GZ_Poplar_Bark*_BCR/NMO.tif; sheets it lacks fall back to its GZ_Poplar_Bark. "label=folder!" shows the
main sheet white, as the engine does when its .edds is missing; "label=folder*" uses TREES (sheet and tint per tree) of
p6_barkset.py, otherwise the sheet is taken from emats.txt (tree sheet) in the folder, else the one sheet for all.
"""
import bpy
import math
import os
import sys
from mathutils import Vector

sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
try:
    import p6_barkset as barkset
except ImportError:  # Blender's Python has no Pillow: only the tables are needed
    import types
    sys.modules['PIL'] = types.ModuleType('PIL')
    sys.modules['PIL'].Image = None
    import p6_barkset as barkset
args = sys.argv[sys.argv.index('--') + 1:]
OUT, ADDON, SHOTS = args[0], args[1], args[2].split(',')
VERSIONS = [a.split('=', 1) for a in args[3:]]
os.makedirs(OUT, exist_ok=True)
bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
scene.render.engine = 'CYCLES'
scene.cycles.samples = 48
scene.cycles.use_denoising = False
scene.cycles.transparent_max_bounces = 48
scene.view_settings.view_transform = 'Standard'
world = scene.world = bpy.data.worlds.new('sky')
world.use_nodes = True
bg = next(n for n in world.node_tree.nodes if n.type == 'BACKGROUND')
bg.inputs['Color'].default_value, bg.inputs['Strength'].default_value = (0.5, 0.62, 0.8, 1), 0.8
sun = bpy.data.objects.new('sun', bpy.data.lights.new('sun', 'SUN'))
sun.data.energy, sun.data.angle = 3.5, 0.02
sun.rotation_euler = (math.radians(50), 0, math.radians(-35))
scene.collection.objects.link(sun)
cam = scene.camera = bpy.data.objects.new('cam', bpy.data.cameras.new('cam'))
cam.data.clip_start = 0.02
scene.collection.objects.link(cam)
images, materials, meshes = {}, {}, {}


def image(path, data=False):
    if path not in images:
        images[path] = bpy.data.images.load(path)
        images[path].alpha_mode = 'CHANNEL_PACKED'
        if data:
            images[path].colorspace_settings.name = 'Non-Color'
    return images[path]


def material(kind, folder='', sheet='', tint=(1, 1, 1), white=False):
    key = (kind, folder, sheet, tint, white)
    if key in materials:
        return materials[key]
    m = materials[key] = bpy.data.materials.new(kind)
    m.use_nodes = True
    nodes, link = m.node_tree.nodes, m.node_tree.links.new
    shader = next(n for n in nodes if n.type == 'BSDF_PRINCIPLED')
    shader.inputs['Specular IOR Level'].default_value = 0.25
    if kind == 'ground':
        shader.inputs['Base Color'].default_value, shader.inputs['Roughness'].default_value = (0.16, 0.12, 0.08, 1), 1
        return m
    if white:
        shader.inputs['Base Color'].default_value, shader.inputs['Roughness'].default_value = (1, 1, 1, 1), 1
        return m
    t = nodes.new('ShaderNodeTexImage')
    if kind == 'bark':
        t.image = image('%s/GZ_Poplar_%s_BCR.tif' % (folder, sheet))
        maps = nodes.new('ShaderNodeTexImage')
        maps.image = image('%s/GZ_Poplar_%s_NMO.tif' % (folder, sheet), True)
        split, join = nodes.new('ShaderNodeSeparateColor'), nodes.new('ShaderNodeCombineColor')
        flip, normal = nodes.new('ShaderNodeMath'), nodes.new('ShaderNodeNormalMap')
        flip.operation, flip.inputs[0].default_value = 'SUBTRACT', 1
        link(maps.outputs['Color'], split.inputs[0])
        link(split.outputs[0], join.inputs[0])
        link(split.outputs[1], flip.inputs[1])
        link(flip.outputs[0], join.inputs[1])
        join.inputs[2].default_value = 1
        link(join.outputs[0], normal.inputs['Color'])
        link(normal.outputs[0], shader.inputs['Normal'])
        times = nodes.new('ShaderNodeVectorMath')
        times.operation, times.inputs[1].default_value = 'MULTIPLY', tint
        link(t.outputs['Color'], times.inputs[0])
        link(times.outputs[0], shader.inputs['Base Color'])
        link(t.outputs['Alpha'], shader.inputs['Roughness'])
        return m
    part = 'Crown' if kind == 'crown' else 'Impostor'
    path = '%s/GZ_Poplar_%s_BCR.tif' % (folder, part)
    t.image = image(path if os.path.exists(path) else '%s/GZ_Poplar_%s_BCR.tif' % (ADDON, part))
    a = nodes.new('ShaderNodeTexImage')
    a.image = image('%s/GZ_Poplar_%s_A.dds' % (ADDON, part), True)
    link(t.outputs['Color'], shader.inputs['Base Color'])
    cut = nodes.new('ShaderNodeMath')
    cut.operation, cut.inputs[1].default_value = 'GREATER_THAN', 0.5
    link(a.outputs['Color'], cut.inputs[0])
    link(cut.outputs[0], shader.inputs['Alpha'])
    return m


def tree_meshes(name):
    if name not in meshes:
        before = set(bpy.data.objects)
        bpy.ops.import_scene.fbx(filepath='%s/%s.fbx' % (ADDON, name))
        found = {}
        for o in set(bpy.data.objects) - before:
            if o.type == 'MESH' and '_LOD' in o.name:
                data = o.data
                data.transform(o.matrix_world)
                found[int(o.name.split('_LOD')[1][0])] = data
            bpy.data.objects.remove(o)
        meshes[name] = found
    return meshes[name]


placed = []


def place(name, version, lod, where, turn=0.0):
    folder, white, own = version.rstrip('!*'), version.endswith('!'), version.endswith('*')
    sheet, tint = 'Bark', (1, 1, 1)
    if own:
        letter, tint = barkset.TREES[name]
        sheet = barkset.VARIANTS[letter]['file']
    elif os.path.exists(folder + '/emats.txt'):
        sheet = dict(l.split() for l in open(folder + '/emats.txt'))[name]
    o = bpy.data.objects.new(name, tree_meshes(name)[lod])
    o.location, o.rotation_euler = where, (0, 0, turn)
    scene.collection.objects.link(o)
    for slot in o.material_slots:
        kind = next(k for k in ('Bark', 'Crown', 'Impostor') if k in slot.name).lower()
        slot.link = 'OBJECT'
        slot.material = (material('bark', folder, sheet, tint, white and sheet == 'Bark') if kind == 'bark'
                         else material(kind, folder))
    placed.append(o)
    return o


def clear():
    while placed:
        bpy.data.objects.remove(placed.pop())


def shot(name, eye, target, lens, size):
    cam.data.lens, cam.location = lens, eye
    cam.rotation_euler = (Vector(target) - Vector(eye)).to_track_quat('-Z', 'Y').to_euler()
    scene.render.resolution_x, scene.render.resolution_y = size
    scene.render.filepath = '%s/%s.png' % (OUT, name)
    bpy.ops.render.render(write_still=True)


bpy.ops.mesh.primitive_plane_add(size=900)
bpy.context.object.data.materials.append(material('ground'))
for label, version in VERSIONS:
    if 'close' in SHOTS:  # 40 cm from the bark, chest height, and the foot from above; one tree of each sheet
        for i, name in enumerate(('GZ_Poplar_12m', 'GZ_Poplar_14m_Stem60', 'GZ_Poplar_8m_Stem50', 'GZ_Poplar_12m_Stem55')):
            o = place(name, version, 0, (0, 0, 0))
            hit, spot, _, _ = o.ray_cast(Vector((0, -3, 1.4)), Vector((0, 1, 0)))
            y = spot.y if hit else -0.1
            shot('close_%s_%d' % (label, i), (0.05, y - 0.4, 1.45), (0, y, 1.4), 30, (640, 800))
            shot('foot_%s_%d' % (label, i), (0.6, y - 1.5, 1.5), (0, y, 0.55), 30, (640, 800))
            clear()
    if 'tree' in SHOTS:
        for i, name in enumerate(('GZ_Poplar_8m_Stem50', 'GZ_Poplar_12m', 'GZ_Poplar_14m_Stem60', 'GZ_Poplar_9m',
                                  'GZ_Poplar_12m_Stem55')):
            place(name, version, 0, (i * 2.6 - 5.2, 0, 0), i * 1.3)
        shot('tree_' + label, (0, -20, 1.7), (0, 0, 5.6), 40, (1100, 1000))
        shot('trunks_' + label, (0, -9, 1.7), (0, 0, 2.2), 35, (1300, 700))
        clear()
    if 'lods' in SHOTS:  # every LOD of one tree side by side, the billboard last
        for lod in range(8):
            place('GZ_Poplar_12m_Stem55', version, lod, ((lod - 3.5) * 2.6, 0, 0))
        shot('lods_' + label, (0, -34, 5), (0, 0, 5.5), 50, (1500, 850))
        clear()
    if 'far' in SHOTS:  # a loose wood: meshes in front, billboards behind
        names = [n for n in barkset.TREES if not any(k in n for k in ('_2m', '_3m', '_4m', '_5m', 'Pollard'))]
        for k in range(110):
            row, column = divmod(k, 11)
            x = (column - 5 + 0.5 * (row % 2) + 0.35 * math.sin(k * 7.3)) * 5.5
            y = 45 + row * 9 + 3 * math.sin(k * 3.1)
            lod = 3 if row < 2 else 5 if row < 5 else 7
            place(names[(k * 7) % len(names)], version, lod, (x, y, 0), 0 if lod == 7 else k * 1.7)
        shot('far_' + label, (0, 0, 2.5), (0, 80, 5), 42, (1500, 620))
        clear()

"""cave_bake_compare.py - the acceptance renders for "lose geometry, keep the detail": the same cameras and lights on
the installed model, the new reduced model with its baked normal map, and the full resolution source.

  blender --factory-startup -b --python-exit-code 1 --python cave_bake_compare.py -- <installed fbx> <new fbx> <new NMO tif> <high fbx> <out folder>

Views: from the cave room into the piece, along the passage, and a close-up 45 cm from the wall with light skimming along it.
Writes <view>_<old|new|high>.png and sheet.png (rows = views, columns = installed, new, source)."""
import os, sys
import bpy
from mathutils import Vector
from mathutils.bvhtree import BVHTree

old_fbx, new_fbx, nmo_tif, high_fbx, OUT = sys.argv[sys.argv.index('--') + 1:]
os.makedirs(OUT, exist_ok=True)


def load(path):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.fbx(filepath=path)
    bpy.context.view_layer.update()
    meshes = [o for o in bpy.data.objects if o.type == 'MESH']
    lod0 = [o for o in meshes if o.name.split('.')[0].endswith('_LOD0')]
    ob = lod0[0] if lod0 else max(meshes, key=lambda o: len(o.data.polygons))
    for o in meshes:
        o.hide_render = o is not ob
    return ob


def material(ob, nmo):
    m = bpy.data.materials.new('clay')
    m.use_nodes = True
    nt = m.node_tree
    bsdf = next(n for n in nt.nodes if n.type == 'BSDF_PRINCIPLED')
    bsdf.inputs['Roughness'].default_value = 0.75
    bsdf.inputs['Base Color'].default_value = (0.36, 0.31, 0.25, 1)
    if nmo:
        img = bpy.data.images.load(nmo)
        img.colorspace_settings.name = 'Non-Color'
        img.alpha_mode = 'CHANNEL_PACKED'
        uvn = nt.nodes.new('ShaderNodeUVMap')
        uvn.uv_map = 'UVMask'
        tx = nt.nodes.new('ShaderNodeTexImage')
        tx.image = img
        nt.links.new(uvn.outputs['UV'], tx.inputs['Vector'])

        def math(op, a, b=None):
            n = nt.nodes.new('ShaderNodeMath')
            n.operation = op
            for i, v in enumerate((a, b)):
                if v is None:
                    continue
                if isinstance(v, (int, float)):
                    n.inputs[i].default_value = v
                else:
                    nt.links.new(v, n.inputs[i])
            return n.outputs[0]
        sep = nt.nodes.new('ShaderNodeSeparateColor')
        nt.links.new(tx.outputs['Color'], sep.inputs[0])
        x = math('SUBTRACT', math('MULTIPLY', sep.outputs[0], 2.0), 1.0)
        y = math('SUBTRACT', 1.0, math('MULTIPLY', sep.outputs[1], 2.0))      # baked DirectX style, Blender wants +Y
        z = math('SQRT', math('MAXIMUM', math('SUBTRACT', 1.0, math('ADD', math('MULTIPLY', x, x), math('MULTIPLY', y, y))), 0.0))
        comb = nt.nodes.new('ShaderNodeCombineColor')
        for i, v in enumerate((x, y, z)):
            nt.links.new(math('ADD', math('MULTIPLY', v, 0.5), 0.5), comb.inputs[i])
        nm = nt.nodes.new('ShaderNodeNormalMap')
        nm.uv_map = 'UVMask'
        nt.links.new(comb.outputs[0], nm.inputs['Color'])
        nt.links.new(nm.outputs['Normal'], bsdf.inputs['Normal'])
        mix = nt.nodes.new('ShaderNodeVectorMath')
        mix.operation = 'SCALE'
        mix.inputs[0].default_value = (0.36, 0.31, 0.25)
        nt.links.new(tx.outputs['Alpha'], mix.inputs['Scale'])
        nt.links.new(mix.outputs[0], bsdf.inputs['Base Color'])
    ob.data.materials.clear()
    ob.data.materials.append(m)
    for p in ob.data.polygons:
        p.material_index = 0


def source_material(ob):
    """the source as the bake sees it: the full mesh plus the micro relief graph of cave_shell_bake.py (taken from there, not copied)"""
    import math
    src = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'cave_shell_bake.py'), encoding='utf-8').read()
    ns = dict(bpy=bpy, math=math, MICRO=float(os.environ.get('CAVE_MICRO', '1.0')), WALL_BOOST=float(os.environ.get('CAVE_WALL_BOOST', '1.7')), Vector=Vector)
    end = src.index(' high poly\nbefore = set(')
    exec(src[src.index('def N(nt, kind'):src.rindex('\n', 0, end)], ns)
    m, _ = ns['hp_material']('rock')
    b = next(n for n in m.node_tree.nodes if n.type == 'BSDF_PRINCIPLED')
    b.inputs['Base Color'].default_value = (0.36, 0.31, 0.25, 1)
    b.inputs['Roughness'].default_value = 0.75
    ob.data.materials.clear()
    ob.data.materials.append(m)
    for p in ob.data.polygons:
        p.material_index = 0
        p.use_smooth = True


def views(ob):
    """the cameras, from the source mesh: (name, eye, target, lens, light position, light power)"""
    V = [ob.matrix_world @ v.co for v in ob.data.vertices]
    bvh = BVHTree.FromPolygons(V, [tuple(p.vertices) for p in ob.data.polygons])

    def floor(x, y, z=1.8):
        hit = bvh.ray_cast(Vector((x, y, z)), Vector((0, 0, -1)), 8)[0]
        return hit.z if hit else 0.0
    rz, pz = floor(-0.25, -3.2), floor(-0.2, 0.3)
    out = [('room', Vector((-0.25, -3.2, rz + 1.6)), Vector((0.0, 1.5, 1.0)), 17, Vector((0.6, -2.4, rz + 2.0)), 90),
           ('passage', Vector((-0.2, 0.3, pz + 1.55)), Vector((0.0, 4.5, 1.0)), 18, Vector((0.55, 1.4, 1.9)), 45),
           ('outer_bulb', Vector((6.5, -11.0, 4.0)), Vector((0.0, -2.0, 1.2)), 30, Vector((3.0, -10.0, 7.0)), 1400)]
    start = Vector((-0.2, 2.2, floor(-0.2, 2.2) + 1.3))
    wall = bvh.ray_cast(start, Vector((-1, 0.15, 0)).normalized(), 4)[0]
    if wall:
        d = (start - wall).normalized()
        eye = wall + d * 0.45 + Vector((0, -0.12, 0))
        out.append(('closeup', eye, wall + Vector((0, 0.15, 0)), 28, wall + d * 0.3 + Vector((0, -0.6, 0.3)), 9))
    return out


def shoot(tag, shots):
    sc = bpy.context.scene
    sc.render.engine = 'CYCLES'
    prefs = bpy.context.preferences.addons['cycles'].preferences
    for backend in ('HIP', 'OPTIX', 'CUDA', 'ONEAPI'):
        try:
            prefs.compute_device_type = backend
            prefs.get_devices()
            if [d for d in prefs.devices if d.type != 'CPU']:
                for d in prefs.devices:
                    d.use = d.type != 'CPU'
                sc.cycles.device = 'GPU'
                break
        except Exception:
            continue
    sc.cycles.samples = 64
    sc.cycles.use_denoising = True
    sc.render.resolution_x, sc.render.resolution_y = 800, 600
    w = bpy.data.worlds.new('w')
    w.use_nodes = True
    w.node_tree.nodes['Background'].inputs['Color'].default_value = (0, 0, 0, 1)
    sc.world = w
    cam = bpy.data.cameras.new('c')
    cam.clip_start = 0.03
    co = bpy.data.objects.new('c', cam)
    sc.collection.objects.link(co)
    sc.camera = co
    lamp = bpy.data.lights.new('l', 'POINT')
    lamp.shadow_soft_size = 0.03
    lo = bpy.data.objects.new('l', lamp)
    sc.collection.objects.link(lo)
    for name, eye, target, lens, lpos, power in shots:
        cam.lens = lens
        co.location = eye
        co.rotation_euler = (target - eye).to_track_quat('-Z', 'Y').to_euler()
        lo.location = lpos
        lamp.energy = power
        sc.render.filepath = os.path.join(OUT, '%s_%s.png' % (name, tag))
        bpy.ops.render.render(write_still=True)


shots = views(load(high_fbx))
for tag, path, nmo in (('old', old_fbx, None), ('new', new_fbx, nmo_tif), ('high', high_fbx, None)):
    ob = load(path)
    if tag == 'high':
        source_material(ob)
    else:
        material(ob, nmo)
        for p in ob.data.polygons:
            p.use_smooth = True
    shoot(tag, shots)
    print('COUNT', tag, len(ob.data.polygons))
names = [s[0] for s in shots]
sheet = bpy.data.images.new('sheet', 2400, 600 * len(names))
import numpy as np
px = np.zeros((600 * len(names), 2400, 4), dtype=np.float32)
for r, name in enumerate(names):
    for c, tag in enumerate(('old', 'new', 'high')):
        im = bpy.data.images.load(os.path.join(OUT, '%s_%s.png' % (name, tag)))
        a = np.empty(600 * 800 * 4, dtype=np.float32)
        im.pixels.foreach_get(a)
        y0 = (len(names) - 1 - r) * 600
        px[y0:y0 + 600, c * 800:(c + 1) * 800] = a.reshape(600, 800, 4)
px[:, 798:802, :3] = 1.0
px[:, 1598:1602, :3] = 1.0
sheet.pixels.foreach_set(px.ravel())
sheet.filepath_raw = os.path.join(OUT, 'sheet.png')
sheet.file_format = 'PNG'
sheet.save()
print('SHEET done', names)

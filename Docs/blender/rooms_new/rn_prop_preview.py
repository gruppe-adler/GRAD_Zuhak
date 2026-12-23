"""Quick look at one prop on its own (2026-12-22): LOD0 from the staged FBX, its real textures and tints (as rn_build.py's pictures),
daylight from the front-left, a grey back wall behind it. Writes <staging>/props/<name>/preview_*.png.
  blender --factory-startup -b --python-exit-code 1 --python rn_prop_preview.py      env RN_PROP (default Room_FrontScreen)
"""
import bpy, os, math
from mathutils import Vector

E = os.environ.get
ADDON = r"C:\Users\nomisum\Documents\my games\ArmaReforgerWorkbench\addons\Shashpul"
ROOT = E('RN_OUT', r"C:\Users\nomisum\Documents\Shashpul_rooms_new")
NAME = E('RN_PROP', 'Room_FrontScreen')
D = os.path.join(ROOT, 'props', NAME)
PLASTIC = os.path.join(ROOT, 'props', '_tex', 'RoomProp_Plastic_%s.tif')
TEX = {'Room_TarpBlue': PLASTIC.replace('Plastic_', 'PlasticBlue_') % 'BCR', 'Room_TarpGrey': PLASTIC.replace('Plastic_', 'PlasticGrey_') % 'BCR', 'Room_TarpClear': PLASTIC.replace('Plastic_', 'PlasticClear_') % 'BCR', 'Room_Log': 'Assets/Props/Bamiyan/Textures/Bamiyan_PoplarBark_BCR.tif',
       'Room_Plank': 'Assets/Tunnels/TT/Support/Textures/TT_Sup_Timber_BCR.tif', 'Room_StovePipeMetal': 'Assets/Props/Bamiyan/Textures/Bamiyan_RustCoarse_BCR.tif'}
NRM = {'Room_TarpBlue': PLASTIC % 'NMO', 'Room_TarpGrey': PLASTIC % 'NMO', 'Room_TarpClear': PLASTIC % 'NMO'}
TINT = {'Room_TarpBlue': (1.0, 1.0, 1.0), 'Room_TarpGrey': (1.0, 1.0, 1.0), 'Room_TarpClear': (1.0, 1.0, 1.0), 'Room_Log': (0.72, 0.62, 0.52), 'Room_Plank': (0.78, 0.66, 0.52),
        'Room_StovePipeMetal': (0.5, 0.46, 0.44)}

bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.fbx(filepath=os.path.join(D, NAME + '.fbx'))
lod0 = next(o for o in bpy.data.objects if o.type == 'MESH' and o.name.endswith('_LOD0'))
for o in list(bpy.data.objects):
    if o is not lod0:
        bpy.data.objects.remove(o)


def img(p):
    return bpy.data.images.load(p if os.path.isabs(p) else os.path.join(ADDON, p.replace('/', os.sep)), check_existing=True)


for i, ms in enumerate(lod0.data.materials):
    base = ms.name.split('.')[0]
    m = bpy.data.materials.new('pv_' + base)
    m.use_nodes = True
    nt = m.node_tree
    b = next(n for n in nt.nodes if n.type == 'BSDF_PRINCIPLED')
    tx = nt.nodes.new('ShaderNodeTexImage')
    tx.image = img(TEX[base])
    mix = nt.nodes.new('ShaderNodeMix')
    mix.data_type = 'RGBA'
    mix.blend_type = 'MULTIPLY'
    mix.inputs['Factor'].default_value = 1.0
    mix.inputs['B'].default_value = TINT[base] + (1.0,)
    nt.links.new(tx.outputs['Color'], mix.inputs['A'])
    nt.links.new(mix.outputs['Result'], b.inputs['Base Color'])
    b.inputs['Roughness'].default_value = 0.25 if 'Tarp' in base else 0.85
    if True:                                          # the engine reads roughness from BCR.A: show the same (all maps; alpha had darkened the colour)
        tx.image.alpha_mode = 'CHANNEL_PACKED'
        nt.links.new(tx.outputs['Alpha'], b.inputs['Roughness'])
    BAKED = os.path.join(D, NAME + '_NMO.tif')          # a prop with modelled detail: its own baked normal map on UVBake (UV set 2)
    baked = 'Tarp' not in base and os.path.exists(BAKED) and E('RN_NO_BAKED', '0') != '1'
    if baked:
        rm = nt.nodes.new('ShaderNodeMath'); rm.operation = 'MULTIPLY'; rm.use_clamp = True; rm.inputs[1].default_value = float(E('RN_ROUGH_SCALE', '1.35'))
        nt.links.new(tx.outputs['Alpha'], rm.inputs[0]); nt.links.new(rm.outputs['Value'], b.inputs['Roughness'])
    if base in NRM or baked:                          # NMO: R = X, G = 1 - Y (DirectX) -> flip G back for Blender
        tn = nt.nodes.new('ShaderNodeTexImage')
        tn.image = bpy.data.images.load(BAKED) if baked else img(NRM[base])
        if baked:
            uvb = nt.nodes.new('ShaderNodeUVMap'); uvb.uv_map = 'UVBake'; nt.links.new(uvb.outputs['UV'], tn.inputs['Vector'])
        tn.image.colorspace_settings.name = 'Non-Color'
        sep = nt.nodes.new('ShaderNodeSeparateColor')
        nt.links.new(tn.outputs['Color'], sep.inputs['Color'])
        inv = nt.nodes.new('ShaderNodeMath')
        inv.operation = 'SUBTRACT'
        inv.inputs[0].default_value = 1.0
        nt.links.new(sep.outputs['Green'], inv.inputs[1])
        com = nt.nodes.new('ShaderNodeCombineColor')
        nt.links.new(sep.outputs['Red'], com.inputs['Red'])
        nt.links.new(inv.outputs['Value'], com.inputs['Green'])
        com.inputs['Blue'].default_value = 1.0
        nm = nt.nodes.new('ShaderNodeNormalMap')
        if baked:
            nm.uv_map = 'UVBake'
            nm.inputs['Strength'].default_value = 1.3          # = DetailNormalPower in the emat
        nt.links.new(com.outputs['Color'], nm.inputs['Color'])
        nt.links.new(nm.outputs['Normal'], b.inputs['Normal'])
    lod0.data.materials[i] = m
# a rock-coloured wall with the mouth's size round it, a dark room behind it, a floor
bb = [Vector(c) for c in lod0.bound_box]
w = max(v.x for v in bb) - min(v.x for v in bb)
h = max(v.z for v in bb)
for nm_, loc, size, col in (('floor', (0, 0, -0.01), (8, 8, 0.02), (0.45, 0.36, 0.28)), ('back', (0, -2.5, 1.5), (8, 0.1, 3), (0.03, 0.03, 0.03))):
    bpy.ops.mesh.primitive_cube_add(location=loc)
    ob = bpy.context.active_object
    ob.scale = (size[0] / 2, size[1] / 2, size[2] / 2)
    mm = bpy.data.materials.new(nm_)
    mm.use_nodes = True
    next(n for n in mm.node_tree.nodes if n.type == 'BSDF_PRINCIPLED').inputs['Base Color'].default_value = col + (1,)
    ob.data.materials.append(mm)
sc = bpy.context.scene
sc.render.engine = 'CYCLES'
sc.cycles.samples = 48
sc.cycles.use_denoising = True
sc.render.resolution_x, sc.render.resolution_y = 1280, 900
sc.view_settings.view_transform = 'AgX'
wd = bpy.data.worlds.new('w')
wd.use_nodes = True
wd.node_tree.nodes['Background'].inputs['Color'].default_value = (0.55, 0.62, 0.72, 1)
wd.node_tree.nodes['Background'].inputs['Strength'].default_value = 0.9
sc.world = wd
sun = bpy.data.objects.new('sun', bpy.data.lights.new('sun', 'SUN'))
sun.data.energy = 4.0
sun.data.angle = math.radians(2)
sun.rotation_euler = (math.radians(55), 0, math.radians(-150))
sc.collection.objects.link(sun)


def shot(eye, tgt, name, lens=35):
    cam = bpy.data.objects.new('cam', bpy.data.cameras.new('cam'))
    cam.data.lens = lens
    cam.location = Vector(eye)
    cam.rotation_euler = (Vector(tgt) - Vector(eye)).to_track_quat('-Z', 'Y').to_euler()
    sc.collection.objects.link(cam)
    sc.camera = cam
    sc.render.filepath = os.path.join(D, name)
    bpy.ops.render.render(write_still=True)
    bpy.data.objects.remove(cam)
    print('picture', name, flush=True)


shot((0.6, 4.2, 1.5), (0, 0, 1.35), 'preview_front.png', 32)
if NAME == 'Room_BunkLog':          # close-ups 40 cm (AGENTS.md rule 5): lower deck with the broken board, the spliced post, the ladder rungs
    shot((0.15, -0.35, 0.82), (0.05, -0.05, 0.42), 'preview_closeup_deck.png', 30)
    shot((-0.85, 0.85, 1.0), (-0.45, 0.95, 0.9), 'preview_closeup_splice.png', 30)
    shot((0.2, 1.45, 0.95), (0.1, 1.0, 0.75), 'preview_closeup_ladder.png', 30)
shot((2.6, 2.6, 1.9), (0, 0, 1.3), 'preview_three_quarter.png', 32)
shot((0.95, 0.42, 1.68), (0.85, 0.0, 1.58), 'preview_closeup_window.png', 30)
shot((-0.2, 0.42, 2.45), (-0.2, 0.0, 2.4), 'preview_closeup_top.png', 30)
shot((0.3, -2.0, 1.4), (0, 0, 1.4), 'preview_inside.png', 32)

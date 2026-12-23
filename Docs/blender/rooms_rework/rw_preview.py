"""Cycles previews of a reworked room (rw_room.py output) and the installed one, same cameras.
The material is the emat as far as Blender shows it (rw_install.py LAYERS): four tiling layers on UV1 (real BCR / NMO, tiling
as in the emat, BCR.a = roughness), mixed in order by the baked MASK (R, G, B) on UV2, the baked AO multiplied in; normals
from the baked NMO on UV2 ('bake') or from the tiling layers on UV1 ('layers'): Cycles can not show both at once.
The old model gets TT_Earth (MatPBRBasic, earth tiling 24). Lights: the room's lamp where Pow_Lamp hangs, plus a fill lamp.
  blender --factory-startup -b --python-exit-code 1 --python rw_preview.py -- <stage dir> [old.fbx]
Env: RW_ROOM, RW_SHOTS (comma list), RW_SAMPLES (64), RW_RES (1280x800),
     RW_PLAIN 1: also the staged model without its bake (first layer only, prefix new_plain_), for a geometry check before baking
Shots: overview, inside2, inside3, the close-ups (30-50 cm off the wall) and per doorway the seam of room wall and doorway
(door_<side>_<part>: jambs, jamb foot, lintel; 40 cm, from inside the room)"""
import bpy, math, os, sys
from mathutils import Vector
from mathutils.bvhtree import BVHTree

HERE = os.path.dirname(os.path.abspath(__file__))
ADDON = os.path.abspath(os.path.join(HERE, '..', '..', '..'))
args = sys.argv[sys.argv.index('--') + 1:]
STAGE = args[0]
ROOM = os.environ.get('RW_ROOM', 'TT_Room_Kitchen')
OLD = args[1] if len(args) > 1 else os.path.join(ADDON, 'Assets', 'Tunnels', 'TT', ROOM + '.fbx')
SHOTS = [s for s in os.environ.get('RW_SHOTS', '').split(',') if s]
SAMPLES = int(os.environ.get('RW_SAMPLES', '64'))
RX, RY = [int(x) for x in os.environ.get('RW_RES', '1280x800').split('x')]
OUTP = os.path.join(STAGE, 'preview')
os.makedirs(OUTP, exist_ok=True)
exec(compile(open(os.path.join(HERE, 'rw_layers.py'), encoding='utf-8').read(), 'rw_layers.py', 'exec'))
L_ = LAYERS[ROOM] if ROOM in LAYERS else LAYERS['default']

# cameras per room: eye, target, fov; lamp = where the prefab's Pow_Lamp hangs (Enfusion x, z, y -> Blender x, y, z)
CAMS = {'TT_Room_Kitchen': dict(
    lamp=(-1.312, -2.238, 2.124),
    overview=((-1.0, -1.75, 1.65), (1.0, 1.6, 0.8), 88),
    inside2=((-1.7, 1.0, 1.55), (2.0, -1.7, 0.9), 78),
    inside3=((1.6, -0.9, 1.6), (-1.0, 1.9, 1.0), 80),
    close=[('close_wall_pick', (-2.3, 1.05, 1.35), 0.42), ('close_wall_scar', (2.35, -1.6, 1.7), 0.45),
           ('close_floor_corner', (1.2, -2.15, 0.12), 0.45), ('close_hearth', (-0.9, 1.25, 0.5), 0.45)],
    doors=[('door_S_jambR', (0.33, -1.62, 1.38), (-0.06, -2.02, 1.1), 62), ('door_S_jambL', (-2.12, -1.62, 1.33), (-1.74, -2.02, 1.05), 62),
           ('door_S_foot', (0.28, -1.6, 0.62), (-0.08, -2.0, 0.2), 62), ('door_S_lintel', (-0.62, -1.62, 1.95), (-0.9, -2.02, 2.34), 62),
           ('door_W_jambR', (-1.82, 0.55, 1.38), (-2.22, 0.14, 1.1), 62), ('door_W_jambL', (-1.82, -1.95, 1.33), (-2.22, -1.54, 1.05), 62),
           ('door_W_foot', (-1.8, 0.5, 0.62), (-2.2, 0.12, 0.2), 62), ('door_W_lintel', (-1.82, -0.42, 1.95), (-2.22, -0.7, 2.34), 62)]),
    'TT_Room_Guardpost': dict(
    lamp=(1.325, 0.228, 2.111),
    overview=((2.15, -2.05, 1.65), (-0.4, 1.1, 1.0), 88),
    inside2=((-1.2, -2.35, 1.55), (1.3, 0.5, 1.0), 80),
    inside3=((-1.5, 1.9, 1.55), (1.6, -1.5, 0.9), 80),
    close=[('close_baffle_nose', (1.15, 0.0, 1.25), 0.42), ('close_wall_scar', (2.55, -1.9, 1.65), 0.45),
           ('close_floor_path', (1.75, 0.2, 0.0), 0.45), ('close_wall_NE', (2.65, 1.3, 1.3), 0.45)],
    doors=[('door_S_jambR', (-0.05, -2.22, 1.38), (-0.36, -2.62, 1.1), 62), ('door_S_jambL', (-2.35, -2.22, 1.33), (-2.04, -2.62, 1.05), 62),
           ('door_S_foot', (-0.1, -2.2, 0.62), (-0.38, -2.6, 0.2), 62), ('door_S_lintel', (-0.95, -2.22, 1.95), (-1.2, -2.62, 2.34), 62),
           ('door_N_jambR', (-2.35, 2.22, 1.38), (-2.04, 2.62, 1.1), 62), ('door_N_jambL', (-0.05, 2.22, 1.33), (-0.36, 2.62, 1.05), 62),
           ('door_N_foot', (-2.3, 2.2, 0.62), (-2.02, 2.6, 0.2), 62), ('door_N_lintel', (-1.45, 2.22, 1.95), (-1.2, 2.62, 2.34), 62)]),
    'TT_Room': dict(
    lamp=(2.851, -0.674, 2.8),
    overview=((2.2, -2.2, 1.75), (-1.2, 1.2, 1.1), 88),
    inside2=((-2.1, 2.1, 1.65), (1.8, -1.6, 1.0), 82),
    close=[('close_wall_W', (-3.1, 0.5, 1.35), 0.42), ('close_slump_SW', (-2.7, -2.2, 1.4), 0.45),
           ('close_floor', (0.2, 0.0, 0.0), 0.45)]),
    'TT_Room_Aid': dict(
    lamp=(1.163, 2.713, 2.111),
    overview=((-1.8, -1.8, 1.6), (1.2, 1.4, 0.9), 88),
    inside2=((1.8, 1.5, 1.55), (-2.2, -0.8, 0.9), 82),
    close=[('close_wall_W', (-3.1, -1.1, 1.2), 0.42), ('close_bed_E', (2.6, 0.0, 0.55), 0.45),
           ('close_floor', (-0.2, -0.2, 0.0), 0.45)]),
    'TT_Room_Ambush': dict(
    lamp=(1.539, 0.369, 2.113),
    overview=((2.2, -2.0, 1.6), (-1.2, 0.8, 1.0), 88),
    inside2=((-1.4, 2.3, 1.55), (1.5, -1.2, 1.0), 82),
    close=[('close_baffle', (-1.1, -0.35, 1.1), 0.42), ('close_slump_SW', (-2.5, -1.9, 1.35), 0.45),
           ('close_floor', (1.8, 0.2, 0.0), 0.45)]),
    'TT_Room_Armory': dict(
    lamp=(2.397, -1.47, 2.303),
    overview=((1.9, -1.9, 1.65), (-1.3, 1.5, 1.0), 88),
    inside2=((-1.8, 1.8, 1.55), (2.0, -1.5, 0.9), 82),
    close=[('close_bench', (2.2, 0.4, 0.75), 0.42), ('close_bay_N', (0.0, 3.0, 1.2), 0.45),
           ('close_floor', (0.4, -0.2, 0.0), 0.45)]),
    'TT_Room_Barracks': dict(
    lamp=(-4.78, -1.506, 2.113),
    overview=((-3.6, -1.2, 1.6), (1.4, 0.4, 0.9), 88),
    inside2=((2.6, 2.2, 1.55), (-1.4, -0.8, 0.9), 82),
    close=[('close_rib', (0.5, 1.4, 1.25), 0.42), ('close_ledge_W', (-3.0, 0.5, 0.45), 0.45),
           ('close_floor', (-0.5, -0.6, 0.0), 0.45)]),
    'TT_Room_Cache': dict(
    lamp=(2.311, -0.389, 2.112),
    overview=((1.8, -1.7, 1.6), (-1.4, 1.2, 0.95), 88),
    inside2=((-1.8, 1.2, 1.55), (1.6, -1.2, 0.95), 82),
    close=[('close_slump_SE', (1.8, -1.9, 1.35), 0.42), ('close_pier', (-2.1, -0.8, 1.2), 0.45),
           ('close_floor', (0.0, 0.1, 0.0), 0.45)]),
    'TT_Room_Cells': dict(
    lamp=(2.138, -1.115, 2.301),
    overview=((3.1, -0.6, 1.6), (-2.2, 0.8, 1.0), 88),
    inside2=((-2.8, -0.7, 1.55), (2.4, 0.9, 1.0), 82),
    close=[('close_cell_W', (-3.0, 3.1, 1.3), 0.42), ('close_gallery_S', (0.5, -1.3, 1.3), 0.45),
           ('close_floor', (0.2, 0.0, 0.0), 0.45)]),
    'TT_Room_Commander': dict(
    lamp=(1.313, -2.722, 2.106),
    overview=((-1.4, -2.0, 1.6), (1.4, 1.5, 1.0), 88),
    inside2=((1.8, 1.8, 1.6), (-2.1, -1.2, 0.9), 82),
    close=[('close_slump_SW', (-2.3, -2.0, 1.4), 0.42), ('close_dais', (1.2, 1.4, 0.25), 0.45),
           ('close_floor', (0.1, -0.4, 0.0), 0.45)]),
    'TT_Room_Crossroads': dict(
    lamp=(2.668, -1.301, 2.109),
    overview=((2.4, -2.0, 1.65), (-0.8, 1.1, 1.0), 88),
    inside2=((-2.2, 1.6, 1.6), (1.6, -1.2, 1.0), 82),
    close=[('close_pillar_NW', (-0.55, 0.55, 1.3), 0.42), ('close_wall_E', (3.1, -0.4, 1.3), 0.45),
           ('close_floor', (1.8, 0.2, 0.0), 0.45)]),
    'TT_Room_Prayer': dict(
    lamp=(0.621, -2.021, 2.313),
    overview=((-2.2, -1.7, 1.65), (0.6, 1.7, 1.0), 88),
    inside2=((2.2, -1.6, 1.65), (-1.2, 1.5, 1.0), 82),
    close=[('close_mihrab', (0.0, 2.5, 1.2), 0.42), ('close_slump_SW', (-2.8, -1.8, 1.3), 0.45),
           ('close_floor', (0.0, -1.4, 0.0), 0.45)]),
    'TT_Room_Shura': dict(
    lamp=(-2.068, -3.029, 2.156),
    overview=((-2.4, -2.2, 1.7), (1.4, 1.6, 1.1), 88),
    inside2=((2.3, 2.0, 1.7), (-1.8, -1.8, 1.0), 82),
    close=[('close_pillar_E', (1.45, -0.5, 0.8), 0.42), ('close_wall_E', (3.1, -1.2, 1.4), 0.45),
           ('close_floor', (0.0, -0.8, 0.0), 0.45)]),
    'TT_Room_Sleeping': dict(
    lamp=(1.966, -1.347, 2.536),
    overview=((0.5, -2.8, 1.65), (-0.4, 2.4, 1.0), 88),
    inside2=((-0.4, 2.6, 1.65), (0.4, -2.4, 1.0), 82),
    close=[('close_slump_N', (0.4, 3.4, 1.55), 0.42), ('close_bunk_W', (-1.5, 0.0, 0.45), 0.45),
           ('close_floor', (0.0, 0.2, 0.0), 0.45)])}
C = CAMS[ROOM]

sc = bpy.context.scene


def reset():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    s = bpy.context.scene
    s.render.engine = 'CYCLES'
    s.cycles.device = 'CPU'
    s.cycles.samples = SAMPLES
    s.cycles.use_denoising = True
    s.render.resolution_x, s.render.resolution_y = RX, RY
    s.view_settings.view_transform = 'AgX'
    s.view_settings.exposure = 0.6
    w = bpy.data.worlds.new('w')
    s.world = w
    w.use_nodes = True
    w.node_tree.nodes['Background'].inputs[0].default_value = (0.004, 0.004, 0.005, 1)
    return s


def N(nt, t, **kw):
    n = nt.nodes.new(t)
    for k, v in kw.items():
        setattr(n, k, v)
    return n


def Lk(nt, a, b):
    nt.links.new(a, b)


def img(path, cs):
    p = path if os.path.isabs(path) else os.path.join(ADDON, path.replace('/', os.sep))
    im = bpy.data.images.load(p, check_existing=True)
    im.colorspace_settings.name = cs
    im.alpha_mode = 'CHANNEL_PACKED'
    return im


def nmap(nt, color_out, uvname):
    sep = N(nt, 'ShaderNodeSeparateColor')
    comb = N(nt, 'ShaderNodeCombineColor')
    inv = N(nt, 'ShaderNodeMath', operation='SUBTRACT')
    inv.inputs[0].default_value = 1.0
    nm_ = N(nt, 'ShaderNodeNormalMap', uv_map=uvname)
    Lk(nt, color_out, sep.inputs['Color'])
    Lk(nt, sep.outputs['Red'], comb.inputs['Red'])
    Lk(nt, sep.outputs['Green'], inv.inputs[1])
    Lk(nt, inv.outputs['Value'], comb.inputs['Green'])
    comb.inputs['Blue'].default_value = 1.0
    Lk(nt, comb.outputs['Color'], nm_.inputs['Color'])
    return nm_.outputs['Normal']


def layer_mat(name, uv1, nmode, layers, mask=None, nmo=None):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    bs = next(n for n in nt.nodes if n.type == 'BSDF_PRINCIPLED')
    bs.inputs['Specular IOR Level'].default_value = 0.3
    u1 = N(nt, 'ShaderNodeUVMap', uv_map=uv1)
    col = nxy = rough = None
    if mask:
        u2 = N(nt, 'ShaderNodeUVMap', uv_map='Atlas')
        tm = N(nt, 'ShaderNodeTexImage'); tm.image = mask
        tg = N(nt, 'ShaderNodeTexImage'); tg.image = nmo
        for t in (tm, tg):
            Lk(nt, u2.outputs['UV'], t.inputs['Vector'])
        ms = N(nt, 'ShaderNodeSeparateColor')
        Lk(nt, tm.outputs['Color'], ms.inputs['Color'])
    for i, L in enumerate(layers):
        if i > 0 and not mask:
            break
        mp = N(nt, 'ShaderNodeMapping')
        mp.inputs['Scale'].default_value = (L['tiling'], L['tiling'], 1.0)
        Lk(nt, u1.outputs['UV'], mp.inputs['Vector'])
        tb = N(nt, 'ShaderNodeTexImage'); tb.image = img(L['tif'][0], 'sRGB')
        tn = N(nt, 'ShaderNodeTexImage'); tn.image = img(L['tif'][1], 'Non-Color')
        Lk(nt, mp.outputs['Vector'], tb.inputs['Vector'])
        Lk(nt, mp.outputs['Vector'], tn.inputs['Vector'])
        tint = N(nt, 'ShaderNodeMix', data_type='RGBA', blend_type='MULTIPLY')
        tint.inputs['Factor'].default_value = 1.0
        Lk(nt, tb.outputs['Color'], tint.inputs['A'])
        tint.inputs['B'].default_value = tuple(L['color']) + (1.0,)
        rm = N(nt, 'ShaderNodeMath', operation='MULTIPLY', use_clamp=True)
        Lk(nt, tb.outputs['Alpha'], rm.inputs[0])
        rm.inputs[1].default_value = L['rough']
        lc, ln, lr = tint.outputs['Result'], tn.outputs['Color'], rm.outputs['Value']
        if col is None:
            col, nxy, rough = lc, ln, lr
            continue
        w = ms.outputs[['Red', 'Green', 'Blue'][i - 1]]
        mc = N(nt, 'ShaderNodeMix', data_type='RGBA'); Lk(nt, w, mc.inputs['Factor']); Lk(nt, col, mc.inputs['A']); Lk(nt, lc, mc.inputs['B'])
        mn_ = N(nt, 'ShaderNodeMix', data_type='RGBA'); Lk(nt, w, mn_.inputs['Factor']); Lk(nt, nxy, mn_.inputs['A']); Lk(nt, ln, mn_.inputs['B'])
        mr = N(nt, 'ShaderNodeMix', data_type='FLOAT'); Lk(nt, w, mr.inputs['Factor']); Lk(nt, rough, mr.inputs[2]); Lk(nt, lr, mr.inputs[3])
        col, nxy, rough = mc.outputs['Result'], mn_.outputs['Result'], mr.outputs['Result']
    if mask:
        sa = N(nt, 'ShaderNodeSeparateColor')
        Lk(nt, tg.outputs['Alpha'], sa.inputs['Color'])      # NMO.a = AO (alpha plugged as grey)
        ao = N(nt, 'ShaderNodeMix', data_type='RGBA', blend_type='MULTIPLY')
        ao.inputs['Factor'].default_value = AO_STRENGTH
        Lk(nt, col, ao.inputs['A'])
        Lk(nt, tg.outputs['Alpha'], ao.inputs['B'])
        col = ao.outputs['Result']
        if nmode == 'bake':
            Lk(nt, nmap(nt, tg.outputs['Color'], 'Atlas'), bs.inputs['Normal'])
        else:
            Lk(nt, nmap(nt, nxy, uv1), bs.inputs['Normal'])
    else:
        Lk(nt, nmap(nt, nxy, uv1), bs.inputs['Normal'])
    Lk(nt, col, bs.inputs['Base Color'])
    Lk(nt, rough, bs.inputs['Roughness'])
    return m


def load_room(path, new):
    bpy.ops.import_scene.fbx(filepath=path, use_custom_normals=False)
    lod = None
    for o in list(bpy.data.objects):
        if o.type == 'MESH' and o.name == ROOM + '_LOD0':
            lod = o
        elif o.type == 'MESH':
            o.hide_render = True
            o.hide_viewport = True
    me = lod.data
    uv1 = me.uv_layers[0].name
    if new:
        mask = img(os.path.join(STAGE, ROOM + '_MASK.tif'), 'Non-Color')
        nmo = img(os.path.join(STAGE, ROOM + '_NMO.tif'), 'Non-Color')
    for i, mt in enumerate(me.materials):
        nm = mt.name.split('.')[0]
        if nm == 'TT_Earth':
            me.materials[i] = layer_mat('prev_earth', uv1, NMODE, L_, mask, nmo) if new else layer_mat('prev_old', uv1, 'layers', [L_[0]])
        else:
            g = bpy.data.materials.new('prev_ground')
            g.use_nodes = True
            next(n for n in g.node_tree.nodes if n.type == 'BSDF_PRINCIPLED').inputs['Base Color'].default_value = (0.12, 0.09, 0.06, 1)
            me.materials[i] = g
    bm_tree = BVHTree.FromObject(lod, bpy.context.evaluated_depsgraph_get())
    return lod, bm_tree


def lamps(eye, side=None, fill=25.0, room=180.0):
    out = []
    lp = bpy.data.objects.new('roomlamp', bpy.data.lights.new('roomlamp', 'POINT'))
    lp.data.energy = room
    lp.data.color = (1.0, 0.82, 0.6)
    lp.data.shadow_soft_size = 0.05
    lp.location = Vector(C['lamp'])
    sc.collection.objects.link(lp)
    out.append(lp)
    if fill:
        f = bpy.data.objects.new('fill', bpy.data.lights.new('fill', 'POINT'))
        f.data.energy = fill
        f.data.shadow_soft_size = 0.1
        f.location = Vector(eye) + (Vector(side) if side else Vector((0, 0, 0.3)))
        sc.collection.objects.link(f)
        out.append(f)
    return out


def shot(name, eye, target, fov, side=None, fill=25.0, room=180.0):
    cam = bpy.data.objects.new('cam', bpy.data.cameras.new('cam'))
    sc.collection.objects.link(cam)
    cam.location = Vector(eye)
    cam.rotation_euler = (Vector(target) - Vector(eye)).normalized().to_track_quat('-Z', 'Y').to_euler()
    cam.data.angle = math.radians(fov)
    cam.data.clip_start = 0.03
    sc.camera = cam
    ls = lamps(eye, side, fill, room)
    sc.render.filepath = os.path.join(OUTP, name + '.png')
    bpy.ops.render.render(write_still=True)
    print('picture', sc.render.filepath, flush=True)
    bpy.data.objects.remove(cam)
    for l in ls:
        bpy.data.objects.remove(l)


def want(n):
    return not SHOTS or n in SHOTS


def closeups(tree, prefix):
    for name, anchor, dist in C['close']:
        if not want(prefix + name):
            continue
        loc, nrm, _, _ = tree.find_nearest(Vector(anchor))
        n = Vector(nrm).normalized()
        side = n.cross(Vector((0, 0, 1)))
        side = side.normalized() if side.length > 1e-3 else Vector((1, 0, 0))
        up = Vector((0, 0, 1)) if abs(n.z) < 0.7 else side.cross(n).normalized()
        eye = loc + n * dist + up * 0.12
        # grazing fill from the side, the room lamp off: the relief reads in the raking light
        shot(prefix + name, eye, loc, 55, side=side * 0.55 + up * 0.25 - n * 0.05, fill=6.0, room=60.0)


AO_STRENGTH = 0.7
PLAIN = os.environ.get('RW_PLAIN', '0') == '1'
for kind in ('old', 'new', 'plain'):
    if kind == 'plain':
        if not PLAIN:
            continue
    elif kind == 'new' and not os.path.exists(os.path.join(STAGE, ROOM + '_NMO.tif')):
        print('no bake in', STAGE, flush=True)
        continue
    for mode in (('layers',) if kind in ('old', 'plain') else ('bake', 'layers')):
        pre_ = '%s_%s_' % ('new' if kind == 'plain' else kind, 'plain' if kind == 'plain' else mode)
        if SHOTS and not any(s.startswith(pre_) for s in SHOTS):
            continue
        sc = reset()
        NMODE = mode
        lod, tree = load_room(OLD if kind == 'old' else os.path.join(STAGE, ROOM + '.fbx'), kind == 'new')
        pre = '%s_%s_' % ('new' if kind == 'plain' else kind, 'plain' if kind == 'plain' else mode)
        for nm in ('overview', 'inside2', 'inside3'):
            if nm in C and want(pre + nm):
                eye, tgt, fov = C[nm]
                shot(pre + nm, eye, tgt, fov)
        doors_ = list(C.get('doors', []))
        if not doors_:
            # auto-derive doorway close-ups (foot, jambR, lintel) from the FBX socket empties (works on angled/skew rooms too)
            for di, e in enumerate(sorted([o for o in bpy.data.objects if o.type == 'EMPTY' and o.name.split('.')[0].isdigit()], key=lambda o: int(o.name.split('.')[0]))):
                m = e.matrix_world
                out = m.to_3x3() @ Vector((0, 0, 1))
                out.z = 0
                out.normalize()
                lat = Vector((0, 0, 1)).cross(out)
                sp = m.translation
                # find room wall along -out from sp (works for L=1.2 and longer skew tubes)
                h_w = tree.ray_cast(sp - out * 2.4 + lat * 1.1 + Vector((0, 0, 1.0)), out, 2.4)
                wb = Vector((sp.x - out.x * 1.2, sp.y - out.y * 1.2, 0.0))
                if h_w[0] is not None:
                    d_w = (sp - h_w[0]).dot(out)
                    if 1.0 < d_w < 2.2:
                        wb = Vector((sp.x - out.x * d_w, sp.y - out.y * d_w, 0.0))
                doors_ += [
                    ('door_%d_foot' % di, wb - out * 0.42 + lat * 1.10 + Vector((0, 0, 0.62)), wb + lat * 0.82 + Vector((0, 0, 0.20)), 62),
                    ('door_%d_jambR' % di, wb - out * 0.42 + lat * 1.15 + Vector((0, 0, 1.38)), wb + lat * 0.84 + Vector((0, 0, 1.10)), 62),
                    ('door_%d_lintel' % di, wb - out * 0.42 + lat * 0.25 + Vector((0, 0, 1.95)), wb + Vector((0, 0, 2.34)), 62),
                ]
        for nm, eye, tgt, fov in doors_:
            if want(pre + nm):
                d_ = (Vector(tgt) - Vector(eye)).normalized()
                side_ = d_.cross(Vector((0, 0, 1))).normalized()
                shot(pre + nm, eye, tgt, fov, side=side_ * 0.5 + Vector((0, 0, 0.35)), fill=8.0, room=120.0)
        closeups(tree, pre)
print('previews done', flush=True)

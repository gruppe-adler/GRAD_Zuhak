"""Verify and render oversized non-90-deg cave outlets, removable organic plugs, and mouth auto-radius fit.
Usage:
  blender --factory-startup -b --python-exit-code 1 --python Docs/blender/caves/cave_outlet_verify.py -- <shell_dir> <plug_fbx> <mouths_dir> <out_dir>
"""
import json, math, os, sys
import bpy
from mathutils import Vector, Matrix

argv = sys.argv[sys.argv.index('--') + 1:]
SHELL_DIR, PLUG_FBX, MOUTHS_DIR, OUT_DIR = argv[:4]
os.makedirs(OUT_DIR, exist_ok=True)

bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene


def mk_mat(name, col, cull=True):
    m = bpy.data.materials.new(name)
    m.diffuse_color = (*col, 1.0)
    m.use_backface_culling = cull
    return m


m_shell = mk_mat('shell', (0.58, 0.56, 0.53))
m_plug = mk_mat('plug', (0.45, 0.62, 0.42))
m_fiss = mk_mat('fissure', (0.72, 0.56, 0.42))
m_blis = mk_mat('blister', (0.48, 0.58, 0.72))


def load_lod0(path, mat):
    before = set(bpy.data.objects)
    bpy.ops.import_scene.fbx(filepath=path)
    new = [o for o in bpy.data.objects if o not in before]
    ob = next(o for o in new if o.type == 'MESH' and (o.name.endswith('_LOD0') or 'LOD0' in o.name))
    for o in new:
        if o is not ob:
            bpy.data.objects.remove(o)
    ob.data.materials.clear()
    ob.data.materials.append(mat)
    return ob


shell_fbx = next(os.path.join(SHELL_DIR, f) for f in os.listdir(SHELL_DIR) if f.endswith('_shellgen.fbx'))
shell_json = next(os.path.join(SHELL_DIR, f) for f in os.listdir(SHELL_DIR) if f.endswith('_shellgen.json'))
info = json.load(open(shell_json))
openings = info['openings']

shell = load_lod0(shell_fbx, m_shell)
plug_src = load_lod0(PLUG_FBX, m_plug)
plug_src.hide_render = True
fiss_fbx = os.path.join(MOUTHS_DIR, 'TT_Cave_Mouth_01_Fissure_s20.fbx')
fiss_j = json.load(open(os.path.join(MOUTHS_DIR, 'TT_Cave_Mouth_01_Fissure_s20.json')))
blis_fbx = os.path.join(MOUTHS_DIR, 'TT_Cave_Mouth_05_Blister_s20.fbx')
blis_j = json.load(open(os.path.join(MOUTHS_DIR, 'TT_Cave_Mouth_05_Blister_s20.json')))

fiss_ob = load_lod0(fiss_fbx, m_fiss)
blis_ob = load_lod0(blis_fbx, m_blis)
fiss_ob.hide_render = True
blis_ob.hide_render = True

# Compute world socket transforms directly from shellgen empties + openings metadata
# In cave_shell_gen.py, empties are in exact order of openings
empties = info['socket_empties']
sockets = []
for idx, (op, emp) in enumerate(zip(openings, empties)):
    loc = Vector(emp['loc'])
    # Floor point of outlet socket (socket empty is at floor + 1.0 in W2)
    fl = Vector((loc.x, loc.y, loc.z - 1.0))
    az_rad = math.radians(op['azimuth_deg'])
    out_dir = Vector((math.cos(az_rad), math.sin(az_rad), 0.0)).normalized()
    sockets.append(dict(idx=idx, op=op, floor=fl, out=out_dir, az=op['azimuth_deg']))
    print('socket', idx + 1, 'floor', [round(c, 2) for c in fl], 'az', op['azimuth_deg'], 'off90', op['dist_from_cardinal_deg'])


def place_plug(s):
    p = plug_src.copy()
    p.data = plug_src.data
    p.hide_render = False
    sc.collection.objects.link(p)
    # Plug local +y faces outward, -y faces into cave; align local +y to s['out']
    ang = math.atan2(s['out'].y, s['out'].x) - math.pi / 2.0
    p.matrix_world = Matrix.Translation(s['floor']) @ Matrix.Rotation(ang, 4, 'Z')
    return p


def place_mouth(ob, j_meta, s):
    # Mouth frame: open end is at (0, L, FL) with +y pointing INTO the cave (-s['out'])
    L, FL = j_meta['L'], j_meta['FL']
    inward = -s['out']
    ang = math.atan2(inward.y, inward.x) - math.pi / 2.0
    R = Matrix.Rotation(ang, 4, 'Z')
    # Place mouth's (0, L - 0.15, FL) onto socket floor (slight overlap into outlet collar)
    local_end = Vector((0.0, L - 0.15, FL))
    ob.matrix_world = Matrix.Translation(s['floor'] - R @ local_end) @ R
    ob.hide_render = False
    return ob


# Scene lighting/render setup
sc.render.engine = 'BLENDER_WORKBENCH'
sh = sc.display.shading
sh.light, sh.color_type = 'STUDIO', 'MATERIAL'
sh.show_cavity, sh.cavity_type = True, 'BOTH'
sh.show_backface_culling = True
sc.view_settings.view_transform = 'Standard'
sc.render.image_settings.file_format = 'PNG'
sc.render.resolution_x, sc.render.resolution_y = 1400, 900
w = bpy.data.worlds.new('w')
w.color = (0.95, 0.95, 0.97)
sc.world = w
cd = bpy.data.cameras.new('c')
co = bpy.data.objects.new('c', cd)
sc.collection.objects.link(co)
sc.camera = co


def shot(fname, loc, tgt, lens=22.0, ortho=None, clip=0.05):
    cd.type = 'ORTHO' if ortho else 'PERSP'
    if ortho:
        cd.ortho_scale = ortho
    else:
        cd.lens = lens
    cd.clip_start, cd.clip_end = clip, 400
    co.location = Vector(loc)
    d = Vector(tgt) - Vector(loc)
    co.rotation_euler = d.to_track_quat('-Z', 'Y').to_euler() if abs(d.normalized().z) < 0.999 else (0, 0, 0)
    sc.render.filepath = os.path.join(OUT_DIR, fname)
    bpy.ops.render.render(write_still=True)


# Scenario A: all 5 outlets plugged
plugs = [place_plug(s) for s in sockets]
# Cut roof for plan view by using camera clip plane (z just below ceiling)
bb = [Vector(c) for c in shell.bound_box]
mn = Vector((min(v.x for v in bb), min(v.y for v in bb), min(v.z for v in bb)))
mx = Vector((max(v.x for v in bb), max(v.y for v in bb), max(v.z for v in bb)))
ctr = (mn + mx) * 0.5
span = max(mx.x - mn.x, mx.y - mn.y) * 1.15
z_cut = min(s['floor'].z for s in sockets) + 2.6
shot('verify_all_plugged_plan.png', (ctr.x, ctr.y, z_cut + 20.0), (ctr.x, ctr.y, z_cut), ortho=span, clip=19.8)

# Interior wide view looking at outlet 1 (plugged)
s0 = sockets[0]
shot('verify_all_plugged_inside.png', (ctr.x, ctr.y, s0['floor'].z + 1.8), s0['floor'] + Vector((0, 0, 1.5)), lens=20)

# Scenario B: unplug outlets 1 and 2, connect Fissure (largest) and Blister (smallest)
plugs[0].hide_render = True
plugs[1].hide_render = True
place_mouth(fiss_ob, fiss_j, sockets[0])
place_mouth(blis_ob, blis_j, sockets[1])

shot('verify_connected_plan.png', (ctr.x, ctr.y, z_cut + 20.0), (ctr.x, ctr.y, z_cut), ortho=span * 1.25, clip=19.8)

# Interior views looking straight into Fissure and Blister joints
for tag, s, eye_h in (('fissure', sockets[0], 1.6), ('blister', sockets[1], 1.1)):
    cam_pos = s['floor'] - s['out'] * 5.2 + Vector((0, 0, eye_h))
    tgt = s['floor'] + s['out'] * 1.5 + Vector((0, 0, eye_h * 0.85))
    shot('verify_%s_from_inside.png' % tag, cam_pos, tgt, lens=22)

# Close-up (55 cm) at Blister rim where oversized outlet shrinks to prone Blister
sb = sockets[1]
side_b = Vector((-sb['out'].y, sb['out'].x, 0.0))
rim_tgt = sb['floor'] + side_b * 1.1 + Vector((0, 0, 1.1))
rim_cam = rim_tgt - sb['out'] * 0.55 - side_b * 0.15 + Vector((0, 0, -0.15))
shot('verify_blister_closeup.png', rim_cam, rim_tgt, lens=24)

print('VERIFY RENDERS DONE')

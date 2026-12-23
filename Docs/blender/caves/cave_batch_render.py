"""Modular cave plan, batch review renders (geometry only, no textures): one dressed shell per call.
  blender --factory-startup -b --python-exit-code 1 --python cave_batch_render.py -- <spec.json> <out folder>
spec.json: {"id": "tri", "model": "TT_Cave_Shell_Jct_Tri", "fbx": <built shell fbx>, "info": <name>_shellgen.json (socket empties), "placements": placements.json or null}
Writes into <out folder> (outside the addon):
  <id>_plan.png      top view, roof cut away at RENDER_CUT m above the lowest socket floor (islands included)
  <id>_section.png   side view, the piece cut along the middle (x-z), looking +Y;  <id>_section_x.png the same cut across (y-z), looking +X
  <id>_in<N>.png     eye height (1.65 m) looking into the room from socket N
  <id>_close_wall.png / <id>_close_island.png   first-person close-ups at 45 cm (AGENTS.md rule 5)
Back faces are culled, so from outside you look through the rock into the room. Shell colour is flat grey: this judges SHAPE, light and fit, not textures.
Environment: RENDER_CUT 3.0, RENDER_RES 1300x760."""
import bpy, sys, json, math, os
from mathutils import Vector, Matrix
from mathutils.bvhtree import BVHTree

spec = json.load(open(sys.argv[sys.argv.index('--') + 1]))
OUT = sys.argv[sys.argv.index('--') + 2]
os.makedirs(OUT, exist_ok=True)
E = os.environ.get
CUT = float(E('RENDER_CUT', '3.0'))
RX, RY = [int(v) for v in E('RENDER_RES', '1300x760').split('x')]
HERE = os.path.dirname(os.path.abspath(__file__))
ISL_DIR = os.path.abspath(os.path.join(HERE, '..', '..', '..', 'Assets', 'Tunnels', 'Cave', 'Islands'))
ID = spec['id']
bpy.ops.wm.read_factory_settings(use_empty=True)


def mat(c):
    m = bpy.data.materials.new('m')
    m.diffuse_color = (*c, 1)
    m.use_backface_culling = True
    return m


mg, mt = mat((0.62, 0.60, 0.57)), mat((0.92, 0.70, 0.40))
mground = mat((0.82, 0.70, 0.46))      # upward faces: sand colour, so floor and wall read apart in a flat render
mroof = mat((0.40, 0.42, 0.50))        # downward faces: cool dark


def load(path, want, m):
    before = set(bpy.data.objects)
    bpy.ops.import_scene.fbx(filepath=path)
    new = [o for o in bpy.data.objects if o not in before]
    o = next(o for o in new if o.type == 'MESH' and o.name.endswith(want))
    for x in new:
        if x is not o:
            bpy.data.objects.remove(x)
    o.data.materials.clear()
    if m is mg:
        # colour by face direction, not by slot (the TT_Ground slot is not the floor): floors sand, roofs dark rock, walls grey
        o.data.materials.append(mg)
        o.data.materials.append(mground)
        o.data.materials.append(mroof)
        for p_ in o.data.polygons:
            p_.material_index = 1 if p_.normal.z > 0.55 else (2 if p_.normal.z < -0.55 else 0)
    else:
        o.data.materials.append(m)
    return o


shell = load(spec['fbx'], '_LOD0', mg)
print('SLOTS', [(s.material.name, tuple(round(c,2) for c in s.material.diffuse_color)) for s in shell.material_slots])
shell.data.calc_loop_triangles()
tree = BVHTree.FromPolygons([v.co.copy() for v in shell.data.vertices], [tuple(t.vertices) for t in shell.data.loop_triangles])
src = {}
pl = json.load(open(spec['placements'])) if spec.get('placements') else []
for k in sorted({p['island'] for p in pl}):
    src[k] = load(os.path.join(ISL_DIR, 'TT_Island_%s.fbx' % k), '_LOD0', mt)
for p in pl:
    o = src[p['island']].copy()
    o.data = src[p['island']].data
    bpy.context.scene.collection.objects.link(o)
    o.location = (p['at'][0], p['at'][1], p['at'][2] + p['lift'])
    o.rotation_euler = (0, 0, math.radians(p['yaw_blender']))
for k in src:
    src[k].hide_render = True

info = json.load(open(spec['info']))
socks = info.get('socket_empties', [])
# inward direction of each socket: of the 4 axis directions turned by the empty's yaw, the one whose ray at eye height hits something far away (not the open stub, not the sleeve)
sock = []
for s in socks:
    loc = Vector(s['loc'])
    loc.z -= 1.0                       # the empty sits 1.0 m above the socket floor (Enfusion y = Z + 1.0); loc is the floor point from here on
    best = None
    for q in range(4):
        a = math.radians(s['rot_z_deg']) + q * math.pi / 2
        d = Vector((-math.sin(a), math.cos(a), 0.0))
        h = tree.ray_cast(loc + Vector((0, 0, 1.0)), d, 80.0)
        dist = 80.0 if h[0] is None else (h[0] - (loc + Vector((0, 0, 1.0)))).length
        if dist < 79.0 and (best is None or dist > best[0]):      # the way out through the stub is free (80); sideways hits the sleeve; inward hits the far wall
            best = (dist, d)
    sock.append(dict(name=s['name'], loc=loc, inward=best[1], free=best[0]))
    print('socket', s['name'], tuple(round(c, 2) for c in loc), 'inward', tuple(round(c, 2) for c in best[1]), 'free %.1f' % best[0])

sc = bpy.context.scene
sc.render.engine = 'BLENDER_WORKBENCH'
sc.display.shading.light = 'STUDIO'
sc.view_settings.view_transform = 'Standard'     # AgX (default) washes the flat colours out to grey
sc.display.shading.color_type = 'MATERIAL'
sc.display.shading.show_cavity = True
sc.display.shading.cavity_type = 'BOTH'
sc.display.shading.cavity_ridge_factor = 1.0
sc.display.shading.cavity_valley_factor = 1.0
sc.display.shading.show_object_outline = False
sc.render.resolution_x, sc.render.resolution_y = RX, RY
sc.render.image_settings.file_format = 'PNG'
cd = bpy.data.cameras.new('c')
co = bpy.data.objects.new('c', cd)
sc.collection.objects.link(co)
sc.camera = co
bb = [shell.matrix_world @ Vector(c) for c in shell.bound_box]
mn = Vector((min(v.x for v in bb), min(v.y for v in bb), min(v.z for v in bb)))
mx = Vector((max(v.x for v in bb), max(v.y for v in bb), max(v.z for v in bb)))
ctr = (mn + mx) / 2
zfloor = min([s['loc'].z for s in sock] or [mn.z])


def shot(name, loc, tgt, lens=22.0, ortho=None, clip=0.03):
    cd.type = 'ORTHO' if ortho else 'PERSP'
    if ortho:
        cd.ortho_scale = ortho
    else:
        cd.lens = lens
    cd.clip_start, cd.clip_end = clip, 400
    co.location = loc
    co.rotation_euler = (Vector(tgt) - Vector(loc)).to_track_quat('-Z', 'Y').to_euler()
    sc.render.filepath = os.path.join(OUT, '%s_%s.png' % (ID, name))
    bpy.ops.render.render(write_still=True)


span = max(mx.x - mn.x, mx.y - mn.y) * 1.08
# plan: camera at the cut height, everything above is behind the camera plane and is clipped away
shot('plan', (ctr.x, ctr.y, zfloor + CUT), (ctr.x, ctr.y, zfloor), ortho=span, clip=0.01)
# section through the middle: camera on the -Y side at the middle, everything nearer than the clip is cut
shot('section', (ctr.x, ctr.y, ctr.z), (ctr.x, ctr.y + 10, ctr.z), ortho=max(mx.x - mn.x, mx.z - mn.z) * 1.1, clip=0.01)
shot('section_x', (ctr.x, ctr.y, ctr.z), (ctr.x + 10, ctr.y, ctr.z), ortho=max(mx.y - mn.y, mx.z - mn.z) * 1.1, clip=0.01)
# inside views from each socket, eye height 1.65 above the floor
for i, s in enumerate(sock, 1):
    eye = s['loc'] + Vector((0, 0, 1.65)) + s['inward'] * 0.6
    shot('in%d' % i, eye, eye + s['inward'] * 6 + Vector((0, 0, 0.1)), lens=20)
# first-person close-ups, 45 cm from the surface
if sock:
    s = sock[0]
    eye = s['loc'] + Vector((0, 0, 1.4)) + s['inward'] * 1.0
    a = math.radians(70)
    d0 = s['inward']
    d = Vector((d0.x * math.cos(a) - d0.y * math.sin(a), d0.x * math.sin(a) + d0.y * math.cos(a), -0.15)).normalized()
    h = tree.ray_cast(eye, d, 30.0)
    if h[0] is not None:
        cam = h[0] - d * 0.45
        shot('close_wall', cam, h[0], lens=24)
if pl:
    p = pl[len(pl) // 2]
    at = Vector(p['at']) + Vector((0, 0, p['lift']))
    shot('close_island', (at.x + 1.3, at.y - 0.4, at.z - 0.45), (at.x - 0.5, at.y, at.z), lens=24)
print('RENDER DONE', ID)

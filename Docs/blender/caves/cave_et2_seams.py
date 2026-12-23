"""Engine test 2 (copy of cave_et1_check.py, links_v3 json found by piece number), offline check of the STAGED (reduced, engine-ready) models: builds the test layout from the staged FBX LOD0s and renders the seams.
  blender --factory-startup -b --python-exit-code 1 --python cave_et1_check.py -- <staging folder> <out folder> [lod]
Reads <staging>/placements.json (cave_et1_placements.py) and the staged FBXs (shell\\TT_Cave_Shell_Bubble.fbx, pieces\\<model>\\<model>.fbx). lod = 0, 1 or 2 (default 0).
Renders (Workbench, one neutral colour for every model so a seam that shows is a real seam; *_tint = per-model tints):
  plan_tint.png / plan_neutral.png  top view with the roof cut (camera clip)       overview_tint.png  oblique view from above through the cut
  seam_<link>_<A|B>_eye.png         eye height 1.6 m, 5 m on the room side of the link socket, looking along the passage
  seam_<link>_<A|B>_wallL / wallR   30-50 cm wall close-ups at the socket plane, left and right
  seam_<link>_<A|B>_floor           45 cm above the floor at the socket plane, looking along the passage (floor continuity)
Prints, per seam, the nearest room-to-link surface distance at the socket plane so the report has numbers, not only pictures."""
import json, math, os, sys
import bpy
from mathutils import Vector, Matrix
from mathutils.bvhtree import BVHTree

stg, out = sys.argv[sys.argv.index('--') + 1:][:2]
LOD = int(sys.argv[sys.argv.index('--') + 3]) if len(sys.argv) > sys.argv.index('--') + 3 else 0
os.makedirs(out, exist_ok=True)
pl = json.load(open(os.path.join(stg, 'placements.json')))['children']
bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene
TINT = {'room': (0.62, 0.60, 0.56), 'link': (0.80, 0.50, 0.30), 'plug': (0.40, 0.62, 0.42)}


def mat(name, col):
    m = bpy.data.materials.new(name)
    m.diffuse_color = (*col, 1.0)
    m.use_backface_culling = True
    return m


NEUT = mat('neutral', (0.6, 0.58, 0.55))
TM = {k: mat('t_' + k, v) for k, v in TINT.items()}
SRC = {}


def load(model):
    if model in SRC:
        return SRC[model]
    f = os.path.join(stg, os.path.join('shell', model) if model.startswith('TT_Cave_Shell') else os.path.join('pieces', model), model + '.fbx')
    before = set(bpy.data.objects)
    bpy.ops.import_scene.fbx(filepath=f)
    new = [o for o in bpy.data.objects if o not in before]
    ob = next(o for o in new if o.type == 'MESH' and o.name.endswith('_LOD%d' % LOD))
    for o in new:
        if o is not ob:
            bpy.data.objects.remove(o)
    ob.parent = None
    ob.matrix_world = Matrix.Identity(4)
    for c in list(ob.users_collection):
        c.objects.unlink(ob)
    SRC[model] = ob
    return ob


objs = []
for c in pl:
    src = load(c['model'])
    o = bpy.data.objects.new(c['name'], src.data)
    o.matrix_world = Matrix.Translation(Vector((c['x'], c['y'], c['z']))) @ Matrix.Rotation(math.radians(c['yaw']), 4, 'Z')
    sc.collection.objects.link(o)
    o.data.materials.clear()
    o.data.materials.append(NEUT)
    o['kind'] = c['kind']
    objs.append(o)
bpy.context.view_layer.update()

sc.render.engine = 'BLENDER_WORKBENCH'
sc.render.resolution_x, sc.render.resolution_y = 1400, 900
sh = sc.display.shading
sh.light, sh.color_type = 'STUDIO', 'MATERIAL'
sh.show_cavity = False
sh.show_backface_culling = True
sc.view_settings.view_transform = 'Standard'
w = bpy.data.worlds.new('w')
w.color = (0.93, 0.93, 0.95)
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
    cd.clip_start, cd.clip_end = clip, 600
    co.location = Vector(loc)
    d = Vector(tgt) - Vector(loc)
    co.rotation_euler = d.to_track_quat('-Z', 'Y').to_euler() if abs(d.normalized().z) < 0.999 else (0, 0, 0)
    sc.render.filepath = os.path.join(out, fname)
    bpy.ops.render.render(write_still=True)


def tint(on):
    for o in objs:
        o.data.materials.clear()
        o.data.materials.append(TM[o['kind']] if on else NEUT)


# merged BVH of everything, in world space
V, P = [], []
for o in objs:
    mw = o.matrix_world
    base = len(V)
    V += [mw @ v.co for v in o.data.vertices]
    P += [tuple(base + i for i in p.vertices) for p in o.data.polygons]
tree = BVHTree.FromPolygons(V, P)
allv = [v for v in V]
mn = Vector((min(v.x for v in allv), min(v.y for v in allv), min(v.z for v in allv)))
mx = Vector((max(v.x for v in allv), max(v.y for v in allv), max(v.z for v in allv)))
ctr = (mn + mx) * 0.5
span = max(mx.x - mn.x, mx.y - mn.y) * 1.08
zc = min(c['z'] for c in pl) + 2.8
for tag, on in (('tint', True), ('neutral', False)):
    tint(on)
    shot('plan_%s.png' % tag, (ctr.x, ctr.y, zc + 30.0), (ctr.x, ctr.y, zc), ortho=span, clip=29.8)
tint(True)
shot('overview_tint.png', (ctr.x - span * 0.1, ctr.y - span * 0.55, zc + span * 0.45), (ctr.x, ctr.y, zc - 3.0), lens=24, clip=0.5)
tint(False)

# link sockets in world space
J = {}
for c in pl:
    if c['kind'] != 'link':
        continue
    j = json.load(open(os.path.join(stg, 'pieces', c['model'], 'piece_build.json')))
    n_ = int(c['model'].split('_')[3])        # TT_Cave_Link_<NN>_<Name>: the straight link json in links_v3 (socket positions are the same for every bend variant, the layout used straight ones)
    sj = json.load(open(os.path.join(os.path.dirname(stg), 'links_v3', '%d_straight' % n_, c['model'] + '.json')))
    J[c['name']] = (c, sj)
report = []
for name, (c, sj) in J.items():
    M = Matrix.Translation(Vector((c['x'], c['y'], c['z']))) @ Matrix.Rotation(math.radians(c['yaw']), 4, 'Z')
    for s in sj['sockets']:
        p = M @ Vector(s['pos'])
        into = (M.to_3x3() @ Vector(s['into'])).normalized()          # towards the other socket (into the link); the room is on the other side
        side = Vector((-into.y, into.x, 0.0))
        tag = '%s_%s' % (name, s['id'])
        eye = p - into * 5.0 + Vector((0, 0, 1.6))
        shot('seam_%s_eye.png' % tag, eye, p + into * 3.0 + Vector((0, 0, 1.4)), lens=20)
        # floor point under the socket plane
        fh = tree.ray_cast(p + Vector((0, 0, 2.0)), Vector((0, 0, -1)), 6.0)
        fz = fh[0].z if fh[0] is not None else p.z
        shot('seam_%s_floor.png' % tag, Vector((p.x, p.y, fz + 0.45)) - into * 1.2, Vector((p.x, p.y, fz)) + into * 1.0, lens=24)
        base = Vector((p.x, p.y, fz + 1.2))
        for sd, sn in ((side, 'wallL'), (-side, 'wallR')):
            hit = tree.ray_cast(base, sd, 14.0)
            if hit[0] is None:
                continue
            cam = hit[0] - sd * 0.45
            shot('seam_%s_%s.png' % (tag, sn), cam, hit[0], lens=24)
            report.append(dict(seam=tag, side=sn, wall_dist_m=round(hit[3], 2)))
        # ceiling height and floor height at the plane (for the report)
        ch = tree.ray_cast(Vector((p.x, p.y, fz + 0.3)), Vector((0, 0, 1)), 20.0)
        report.append(dict(seam=tag, floor_z=round(fz, 2), socket_z=round(p.z, 2), ceiling_above_floor_m=round(ch[0].z - fz, 2) if ch[0] is not None else None))
json.dump(report, open(os.path.join(out, 'seams.json'), 'w'), indent=1)
print('SEAMS', json.dumps(report))
print('CHECK DONE')

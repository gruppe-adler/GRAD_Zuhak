"""Place one two-ended link piece between two cave rooms, plug the other outlets with plug variants, render seam views.

The piece (cave_mouth.py MOUTH_MODE=link) has sockets A and B (piece-local pos on the socket plane at floor level, `into` = unit vector from the
room into the piece). Room A stays where it is; the piece is placed on room A's outlet, room B is rotated about z and moved so that its outlet
meets socket B. The rotation of room B is free in this test (production would use 90 degree steps), it is reported.

Usage:
  blender --factory-startup -b --python-exit-code 1 --python Docs/blender/caves/cave_link_test.py -- <spec.json> <out dir OUTSIDE the addon>
spec: link_fbx, link_json, roomA {shell_dir}, roomB {shell_dir}, plugs [fbx...] (optional, round robin), outA/outB (optional outlet indices, else auto)
"""
import json, math, os, sys
import bpy
from mathutils import Vector, Matrix

argv = sys.argv[sys.argv.index('--') + 1:]
SPEC = json.load(open(argv[0]))
OUT = argv[1]
os.makedirs(OUT, exist_ok=True)
bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene


def mk_mat(name, col):
    m = bpy.data.materials.new(name)
    m.diffuse_color = (*col, 1.0)
    m.use_backface_culling = False
    return m


M_ROOM_A, M_ROOM_B = mk_mat('roomA', (0.62, 0.60, 0.57)), mk_mat('roomB', (0.55, 0.58, 0.62))
M_LINK, M_PLUG = mk_mat('link', (0.80, 0.55, 0.38)), mk_mat('plug', (0.45, 0.62, 0.42))


def load_lod0(path, mat, name):
    before = set(bpy.data.objects)
    bpy.ops.import_scene.fbx(filepath=path)
    new = [o for o in bpy.data.objects if o not in before]
    cands = [o for o in new if o.type == 'MESH' and 'LOD0' in o.name] or [o for o in new if o.type == 'MESH']
    ob = max(cands, key=lambda o: len(o.data.polygons))
    for o in new:
        if o is not ob:
            bpy.data.objects.remove(o)
    ob.parent = None
    ob.matrix_world = Matrix.Identity(4)
    ob.data.materials.clear()
    ob.data.materials.append(mat)
    ob.name = name
    return ob


def shell_sockets(shell_dir):
    jf = next(os.path.join(shell_dir, f) for f in os.listdir(shell_dir) if f.endswith('_shellgen.json'))
    ff = next(os.path.join(shell_dir, f) for f in os.listdir(shell_dir) if f.endswith('_shellgen.fbx'))
    info = json.load(open(jf))
    socks = []
    for i, (op, em) in enumerate(zip(info['openings'], info['socket_empties'])):
        loc = Vector(em['loc'])
        az = math.radians(op['azimuth_deg'])
        socks.append(dict(idx=i, floor=Vector((loc.x, loc.y, loc.z - 1.0)), out=Vector((math.cos(az), math.sin(az), 0.0))))
    return ff, socks


link_j = json.load(open(SPEC['link_json']))
skA = next(s for s in link_j['sockets'] if s.get('name', s.get('id')) == 'A')
skB = next(s for s in link_j['sockets'] if s.get('name', s.get('id')) == 'B')


def sk_pos(s):
    return Vector(s['pos'])


def sk_into(s):
    if 'into' in s:
        v = Vector(s['into'])
    else:
        a = math.radians(s['yaw_deg'])
        v = Vector((-math.sin(a), math.cos(a), 0.0))
    v.z = 0.0
    return v.normalized()


fa, sa = shell_sockets(SPEC['roomA']['shell_dir'])
fb, sb = shell_sockets(SPEC['roomB']['shell_dir'])
roomA = load_lod0(fa, M_ROOM_A, 'RoomA')
roomB = load_lod0(fb, M_ROOM_B, 'RoomB')
link = load_lod0(SPEC['link_fbx'], M_LINK, 'Link')


def ang(v):
    return math.atan2(v.y, v.x)


def footprint(ob, mat):
    import numpy as np
    n = len(ob.data.vertices)
    a = np.empty(n * 3, np.float32)
    ob.data.vertices.foreach_get('co', a)
    a = a.reshape(-1, 3)[::7]
    m = np.array(mat)
    x = m[0, 0] * a[:, 0] + m[0, 1] * a[:, 1] + m[0, 2] * a[:, 2] + m[0, 3]
    y = m[1, 0] * a[:, 0] + m[1, 1] * a[:, 1] + m[1, 2] * a[:, 2] + m[1, 3]
    return float(x.min()), float(y.min()), float(x.max()), float(y.max())


def place(i, j):
    A, B = sa[i], sb[j]
    Rp = Matrix.Rotation(ang(A['out']) - ang(sk_into(skA)), 4, 'Z')
    P = Matrix.Translation(A['floor'] - Rp.to_3x3() @ sk_pos(skA)) @ Rp
    tgt_pos = P @ sk_pos(skB)
    tgt_dir = (P.to_3x3() @ sk_into(skB))
    # room B outward direction must equal the direction pointing from room B INTO the piece, i.e. the piece's into-vector of B points OUT of the piece
    # into(B) points from room B into the piece, so room B's out (pointing toward the piece) is the same direction reversed? out points from the room outward = away from the room,
    # i.e. into the piece. Both are 'room -> piece', so they must be equal.
    th = ang(tgt_dir) - ang(B['out'])
    Rb = Matrix.Rotation(th, 4, 'Z')
    Bm = Matrix.Translation(tgt_pos - Rb.to_3x3() @ B['floor']) @ Rb
    return P, Bm, math.degrees(th)


best = None
for i in ([SPEC['outA']] if 'outA' in SPEC else range(len(sa))):
    for j in ([SPEC['outB']] if 'outB' in SPEC else range(len(sb))):
        P, Bm, th = place(i, j)
        fa_ = footprint(roomA, Matrix.Identity(4))
        fb_ = footprint(roomB, Bm)
        # overlap of plan boxes shrunk by 2 m; link box excluded
        ox = min(fa_[2], fb_[2]) - max(fa_[0], fb_[0])
        oy = min(fa_[3], fb_[3]) - max(fa_[1], fb_[1])
        ov = max(0.0, ox) * max(0.0, oy) if ox > 0 and oy > 0 else 0.0
        score = ov * 10 + abs(((th + 180) % 360) - 180) * 0.01
        if best is None or score < best[0]:
            best = (score, i, j, P, Bm, th, ov)
_, ia, ib, P, Bm, th, ov = best
link.matrix_world = P
roomB.matrix_world = Bm
print('PLACED outlet A', ia + 1, 'outlet B', ib + 1, 'room B rotated', round(th, 1), 'deg; plan-box overlap m2', round(ov, 1), flush=True)

# plugs
plug_fbxs = SPEC.get('plugs') or []
plug_objs = []
for k, pth in enumerate(plug_fbxs):
    o = load_lod0(pth, M_PLUG, 'plugsrc%d' % k)
    o.hide_render = True
    o.hide_viewport = True
    plug_objs.append(o)
n = 0
if plug_objs:
    for room_ob, socks, M, used in ((roomA, sa, Matrix.Identity(4), ia), (roomB, sb, Bm, ib)):
        for s in socks:
            if s['idx'] == used:
                continue
            src = plug_objs[n % len(plug_objs)]
            n += 1
            p = bpy.data.objects.new('Plug_%s_%d' % (room_ob.name, s['idx'] + 1), src.data)
            sc.collection.objects.link(p)
            a = ang(s['out']) - math.pi / 2.0
            p.matrix_world = M @ Matrix.Translation(s['floor']) @ Matrix.Rotation(a, 4, 'Z')

# camera / render
sc.render.engine = 'BLENDER_WORKBENCH'
sh = sc.display.shading
sh.light, sh.color_type = 'STUDIO', 'MATERIAL'
sh.show_cavity, sh.cavity_type = True, 'BOTH'
sh.show_backface_culling = False
sc.view_settings.view_transform = 'Standard'
sc.render.image_settings.file_format = 'PNG'
sc.render.resolution_x, sc.render.resolution_y = 1600, 1000
w = bpy.data.worlds.new('w')
w.color = (0.96, 0.96, 0.98)
sc.world = w
cd = bpy.data.cameras.new('cam')
co = bpy.data.objects.new('cam', cd)
sc.collection.objects.link(co)
sc.camera = co


def shot(fname, loc, tgt, lens=24.0, ortho=None, xray=False, clip=0.05):
    sh.show_xray = xray
    sh.xray_alpha = 0.35
    cd.type = 'ORTHO' if ortho else 'PERSP'
    if ortho:
        cd.ortho_scale = ortho
    else:
        cd.lens = lens
    cd.clip_start, cd.clip_end = clip, 800
    co.location = Vector(loc)
    d = Vector(tgt) - Vector(loc)
    co.rotation_euler = d.to_track_quat('-Z', 'Y').to_euler() if abs(d.normalized().z) < 0.999 else (0, 0, 0)
    sc.render.filepath = os.path.join(OUT, fname)
    bpy.ops.render.render(write_still=True)


bul = float(link_j.get('bulge_m', 2.5))
fl_ = {'A': (sa[ia]['floor'], sa[ia]['out'], Matrix.Identity(4)), 'B': (sb[ib]['floor'], sb[ib]['out'], Bm)}
allp = [roomA, roomB, link]
xs, ys = [], []
for ob in allp:
    f = footprint(ob, ob.matrix_world)
    xs += [f[0], f[2]]
    ys += [f[1], f[3]]
cx, cy = (min(xs) + max(xs)) / 2, (min(ys) + max(ys)) / 2
span = max(max(xs) - min(xs), max(ys) - min(ys)) * 1.1
shot('link_plan_xray.png', (cx, cy, 200), (cx, cy, 0), ortho=span, xray=True)
shot('link_plan_solid.png', (cx, cy, 200), (cx, cy, 0), ortho=span, xray=False)
shot('link_aerial.png', (cx - span * 0.5, cy - span * 0.8, span * 0.7), (cx, cy, 0), lens=30.0)
for key, (F, out, M) in fl_.items():
    Fw = M @ F
    ow = (M.to_3x3() @ out).normalized()
    # view from inside the room toward the piece: eye 1.7 m above floor, 6 m back, then 30-50 cm from the bulge
    reach = 0.86 * bul          # the lobe tips reach about 0.86 x the bulge parameter from the socket plane (measured on the Porch link)
    for tag, back, lens in (('eye', reach + 4.0, 24.0), ('close', reach + 0.45, 22.0), ('side', 0.0, 24.0)):
        if tag == 'side':
            perp = Vector((-ow.y, ow.x, 0.0))
            loc = Fw - ow * (reach + 5.0) + perp * 6.0 + Vector((0, 0, 3.0))
            tgt = Fw + ow * 0.5 + Vector((0, 0, 1.0))
        else:
            loc = Fw - ow * back + Vector((0, 0, 1.7))
            tgt = Fw + ow * 0.5 + Vector((0, 0, 1.2))
        shot('link_end%s_%s.png' % (key, tag), loc, tgt, lens=lens)
    # cross-section style: top view close on the seam
    shot('link_end%s_top_xray.png' % key, (Fw.x, Fw.y, 60), (Fw.x, Fw.y, 0), ortho=22.0, xray=True)
rep = dict(outletA=ia + 1, outletB=ib + 1, roomB_rot_deg=round(th, 1), plan_box_overlap_m2=round(ov, 1), bulge_m=bul,
           floorB_minus_floorA=round((Bm @ sb[ib]['floor']).z - sa[ia]['floor'].z, 2))
json.dump(rep, open(os.path.join(OUT, 'link_test_report.json'), 'w'), indent=1)
print(json.dumps(rep), flush=True)
sh.show_xray = False
bpy.ops.wm.save_as_mainfile(filepath=os.path.join(OUT, 'link_test.blend'), compress=True)
print('LINK TEST DONE', flush=True)

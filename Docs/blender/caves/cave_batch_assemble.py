"""Modular cave plan, batch review: several bare shells joined at their sockets, one overview (geometry only, no textures).
  blender --factory-startup -b --python-exit-code 1 --python cave_batch_assemble.py -- <assembly.json> <out folder>
assembly.json: {"id": "b1", "pieces": [{"id": "tri", "fbx": <built shell fbx>, "info": <name>_shellgen.json, "placements": json or null}, ...],
                "joins": [["tri", "2", "cleft", "1"], ...]}   (piece A socket a -> piece B socket b; the first piece stays at the origin, a join list must be in build order)
A join puts the floor point of B's socket on the floor point of A's socket and turns B (yaw only: the kit rings are level) so that B's way in is A's way out.
Collision check (approximate, NOT a proof): sample points of each piece's air (1 m above every 0.5 m cell of floor with 1.8 m headroom) are tested against every other piece:
a point whose nearest surface has its normal pointing away from the point is inside that piece's rock. Points within JOIN_EXCL metres of a join are skipped (the sleeves meet there).
Writes <id>_assembly.json (placements of the pieces, collision counts) and renders <id>_asm_plan.png (roof cut) and <id>_asm_over.png (perspective from above, rock culled).
Environment: JOIN_EXCL 3.5, ASM_CUT 3.0, RENDER_RES 1500x900."""
import bpy, sys, json, math, os
import numpy as np
from mathutils import Vector, Matrix
from mathutils.bvhtree import BVHTree

spec = json.load(open(sys.argv[sys.argv.index('--') + 1]))
OUT = sys.argv[sys.argv.index('--') + 2]
os.makedirs(OUT, exist_ok=True)
E = os.environ.get
EXCL = float(E('JOIN_EXCL', '3.5'))
CUT = float(E('ASM_CUT', '3.0'))
RX, RY = [int(v) for v in E('RENDER_RES', '1500x900').split('x')]
HERE = os.path.dirname(os.path.abspath(__file__))
ISL_DIR = os.path.abspath(os.path.join(HERE, '..', '..', '..', 'Assets', 'Tunnels', 'Cave', 'Islands'))
bpy.ops.wm.read_factory_settings(use_empty=True)
PAL = [(0.62, 0.60, 0.57), (0.55, 0.62, 0.70), (0.70, 0.58, 0.58), (0.58, 0.68, 0.56), (0.72, 0.66, 0.46), (0.62, 0.55, 0.70)]


def mat(c):
    m = bpy.data.materials.new('m')
    m.diffuse_color = (*c, 1)
    m.use_backface_culling = True
    return m


def load(path, want, m):
    before = set(bpy.data.objects)
    bpy.ops.import_scene.fbx(filepath=path)
    new = [o for o in bpy.data.objects if o not in before]
    o = next(o for o in new if o.type == 'MESH' and o.name.endswith(want))
    for x in new:
        if x is not o:
            bpy.data.objects.remove(x)
    o.data.materials.clear()
    o.data.materials.append(m)
    return o


def sockets_of(info, tree):
    out = {}
    for s in info['socket_empties']:
        loc = Vector(s['loc'])
        loc.z -= 1.0
        best = None
        for q in range(4):
            a = math.radians(s['rot_z_deg']) + q * math.pi / 2
            d = Vector((-math.sin(a), math.cos(a), 0.0))
            h = tree.ray_cast(loc + Vector((0, 0, 1.0)), d, 80.0)
            dist = 80.0 if h[0] is None else (h[0] - (loc + Vector((0, 0, 1.0)))).length
            if dist < 79.0 and (best is None or dist > best[0]):
                best = (dist, d)
        out[s['name']] = (loc, best[1])
    return out


P = {}
for i, p in enumerate(spec['pieces']):
    o = load(p['fbx'], '_LOD0', mat(PAL[i % len(PAL)]))
    o.data.calc_loop_triangles()
    tree = BVHTree.FromPolygons([v.co.copy() for v in o.data.vertices], [tuple(t.vertices) for t in o.data.loop_triangles])
    isl = []
    if p.get('placements'):
        pl = json.load(open(p['placements']))
        src = {k: load(os.path.join(ISL_DIR, 'TT_Island_%s.fbx' % k), '_LOD0', mat((0.92, 0.70, 0.40))) for k in {q['island'] for q in pl}}
        for q in pl:
            c = src[q['island']].copy()
            c.data = src[q['island']].data
            bpy.context.scene.collection.objects.link(c)
            c.location = (q['at'][0], q['at'][1], q['at'][2] + q['lift'])
            c.rotation_euler = (0, 0, math.radians(q['yaw_blender']))
            isl.append(c)
        for k in src:
            src[k].hide_render = True
    P[p['id']] = dict(ob=o, tree=tree, isl=isl, socks=sockets_of(json.load(open(p['info'])), tree), M=Matrix.Identity(4))

# placement along the joins
joined_pts = {k: [] for k in P}
for a, sa, b, sb in spec['joins']:
    A, B = P[a], P[b]
    la, da = A['socks'][sa]
    la_w = A['M'] @ la
    out_a = (A['M'].to_3x3() @ (-da)).normalized()          # A's way out of the socket
    lb, db = B['socks'][sb]
    # turn B so that its way in (db) points along out_a: rotation about Z
    ang = math.atan2(out_a.y, out_a.x) - math.atan2(db.y, db.x)
    R = Matrix.Rotation(ang, 4, 'Z')
    T = Matrix.Translation(la_w - R @ lb)
    B['M'] = T @ R
    joined_pts[a].append(la_w)
    joined_pts[b].append(la_w)
    print('join', a, sa, '->', b, sb, 'yaw %.0f deg' % math.degrees(ang), 'B at', tuple(round(c, 2) for c in (B['M'] @ Vector((0, 0, 0)))))
for k, d in P.items():
    d['ob'].matrix_world = d['M']
    for c in d['isl']:
        c.matrix_world = d['M'] @ c.matrix_world

# air samples per piece (world), then the collision test against the other pieces
air = {}
for k, d in P.items():
    tr = d['tree']
    ob = d['ob']
    bb = [Vector(c) for c in ob.bound_box]
    x0, x1 = min(v.x for v in bb), max(v.x for v in bb)
    y0, y1 = min(v.y for v in bb), max(v.y for v in bb)
    z0, z1 = min(v.z for v in bb), max(v.z for v in bb)
    pts = []
    for x in np.arange(x0, x1, 0.5):
        for y in np.arange(y0, y1, 0.5):
            h = tr.ray_cast(Vector((x, y, z1 + 1.0)), Vector((0, 0, -1)), z1 - z0 + 2.0)
            # walk down through the piece: a floor is a hit whose normal points up, with 1.8 m clear above it
            z = z1 + 1.0
            for _ in range(6):
                h = tr.ray_cast(Vector((x, y, z)), Vector((0, 0, -1)), z - z0 + 2.0)
                if h[0] is None:
                    break
                if h[1].z > 0.5:
                    up = tr.ray_cast(h[0] + Vector((0, 0, 0.05)), Vector((0, 0, 1)), 1.8)
                    if up[0] is None:
                        pts.append(d['M'] @ (h[0] + Vector((0, 0, 1.0))))
                z = h[0].z - 0.02
    air[k] = pts
    print('air samples', k, len(pts))
coll = {}
for k, d in P.items():
    hits = {}
    for o_k, o_d in P.items():
        if o_k == k:
            continue
        inv = o_d['M'].inverted()
        n = 0
        for w in air[k]:
            if any((w - j).length < EXCL for j in joined_pts[k] + joined_pts[o_k]):
                continue
            p = inv @ w
            loc, nor, idx, dist = o_d['tree'].find_nearest(p)
            if loc is not None and (p - loc).dot(nor) < 0 and dist < 3.0:
                n += 1
        if n:
            hits[o_k] = n
    coll[k] = hits
print('collisions (air samples of A inside rock of B):', coll)
json.dump(dict(id=spec['id'], placements={k: [list(r) for r in d['M']] for k, d in P.items()}, collisions=coll,
               air_samples={k: len(v) for k, v in air.items()}), open(os.path.join(OUT, spec['id'] + '_assembly.json'), 'w'), indent=1)

sc = bpy.context.scene
sc.render.engine = 'BLENDER_WORKBENCH'
sc.display.shading.light = 'STUDIO'
sc.view_settings.view_transform = 'Standard'     # AgX (default) washes the flat colours out to grey
sc.display.shading.color_type = 'MATERIAL'
sc.render.resolution_x, sc.render.resolution_y = RX, RY
cd = bpy.data.cameras.new('c')
co = bpy.data.objects.new('c', cd)
sc.collection.objects.link(co)
sc.camera = co
allb = [d['ob'].matrix_world @ Vector(c) for d in P.values() for c in d['ob'].bound_box]
mn = Vector((min(v.x for v in allb), min(v.y for v in allb), min(v.z for v in allb)))
mx = Vector((max(v.x for v in allb), max(v.y for v in allb), max(v.z for v in allb)))
ctr = (mn + mx) / 2
zlow = min(d['M'] @ s[0] for d in P.values() for s in d['socks'].values() if True).z if False else min((d['M'] @ s[0]).z for d in P.values() for s in d['socks'].values())


def shot(name, loc, tgt, lens=28.0, ortho=None, clip=0.05):
    cd.type = 'ORTHO' if ortho else 'PERSP'
    if ortho:
        cd.ortho_scale = ortho
    else:
        cd.lens = lens
    cd.clip_start, cd.clip_end = clip, 600
    co.location = loc
    co.rotation_euler = (Vector(tgt) - Vector(loc)).to_track_quat('-Z', 'Y').to_euler()
    sc.render.filepath = os.path.join(OUT, '%s_%s.png' % (spec['id'], name))
    bpy.ops.render.render(write_still=True)


span = max(mx.x - mn.x, mx.y - mn.y) * 1.06
shot('asm_plan', (ctr.x, ctr.y, zlow + CUT), (ctr.x, ctr.y, zlow), ortho=span, clip=0.01)
shot('asm_over', (ctr.x - span * 0.35, ctr.y - span * 0.8, mx.z + span * 0.55), (ctr.x, ctr.y, zlow + 2.0), lens=30)
print('ASSEMBLY DONE')

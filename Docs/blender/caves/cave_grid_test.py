"""Grid test (offline): put a shell with outlets on the 4 m tile grid and measure the rules of Docs/CaveModular_Plan.md ("Grid rules").
  blender --factory-startup -b --python-exit-code 1 --python Docs/blender/caves/cave_grid_test.py -- <shell_dir> <plug_fbx> <mouths_dir> <out_dir> [mouth ids, comma list e.g. 01_Fissure,02_Teardrop]
  shell_dir: a folder with <name>_shellgen.fbx and .json from cave_shell_gen.py (SHELL_OUTLETS=auto SHELL_EMPTIES=1). Everything stays outside the addon.
What it does:
  1. footprint = XY bounding box of the shell snapped outwards to the tile grid, ring = outermost tile row
  2. per outlet: distance to the nearest footprint edge (must lie in the ring) and the angle between its azimuth and that edge's outward normal (rule: at most 25 degrees)
  2b. outlet headroom: an up-ray from the socket floor 1.2 m out along the outlet axis (rule: >= 2.0 m, a miss is a defect; Travertine outlet 4 shipped -1.00 m on 2026-12-20 because nothing checked this)
  3. rock margin: rays from the room centre at 1.2 m above the lowest floor, distance of the first wall hit to the footprint edge (rule: at least 1.5 m except near outlets)
  4. mouths: each given mouth is snapped to the edge normal of an outlet that obeys rule 2 (yaw error = the angle of rule 2), its rock above the terrain is measured against the
     mouth box (12 m wide x 8 m deep, open end on the inner box edge), and the boxes are checked against each other
  5. renders: plan with grid, ring, boxes; JSON report in out_dir"""
import json, math, os, sys
import numpy as np
import bpy, bmesh
from mathutils import Vector, Matrix
from mathutils.bvhtree import BVHTree

argv = sys.argv[sys.argv.index('--') + 1:]
SHELL_DIR, PLUG_FBX, MOUTHS_DIR, OUT_DIR = argv[:4]
MOUTH_IDS = argv[4].split(',') if len(argv) > 4 else ['01_Fissure', '03_TwinLobe', '04_Terraces', '05_Blister', '10_UnderCutCrawl']
TILE, TOL, MARGIN, BOX_W, BOX_D = 4.0, 25.0, 1.5, 12.0, 8.0
SLOPE = math.tan(math.radians(20.0))
os.makedirs(OUT_DIR, exist_ok=True)
bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene


def mk_mat(name, col):
    m = bpy.data.materials.new(name)
    m.diffuse_color = (*col, 1.0)
    m.use_backface_culling = True
    return m


def load_lod0(path, mat):
    before = set(bpy.data.objects)
    bpy.ops.import_scene.fbx(filepath=path)
    new = [o for o in bpy.data.objects if o not in before]
    ob = next(o for o in new if o.type == 'MESH' and 'LOD0' in o.name)
    for o in new:
        if o is not ob:
            bpy.data.objects.remove(o)
    ob.data.materials.clear()
    ob.data.materials.append(mat)
    return ob


def strip(x0, y0, x1, y1, z, w, mat, name):
    """a thin flat bar from (x0,y0) to (x1,y1) as a mesh (renders in every shading mode)"""
    d = Vector((x1 - x0, y1 - y0, 0.0))
    n = Vector((-d.y, d.x, 0.0)).normalized() * (w / 2)
    p = [Vector((x0, y0, z)) + n, Vector((x1, y1, z)) + n, Vector((x1, y1, z)) - n, Vector((x0, y0, z)) - n]
    me = bpy.data.meshes.new(name)
    me.from_pydata([tuple(v) for v in p], [], [(0, 3, 2, 1)])        # normal +Z (the global backface culling of the shading hides a bar that faces down)
    mat.use_backface_culling = False          # a flat bar seen from above must not be culled whatever its winding
    me.materials.append(mat)
    ob = bpy.data.objects.new(name, me)
    sc.collection.objects.link(ob)
    return ob


m_shell = mk_mat('shell', (0.58, 0.56, 0.53))
m_plug = mk_mat('plug', (0.45, 0.62, 0.42))
m_grid = mk_mat('grid', (0.15, 0.15, 0.15))
m_rect = mk_mat('rect', (0.9, 0.1, 0.1))
m_ring = mk_mat('ring', (0.1, 0.3, 0.9))
m_box = mk_mat('box', (0.95, 0.55, 0.05))
m_bad = mk_mat('bad', (0.95, 0.0, 0.5))
MOUTH_COLS = [(0.72, 0.56, 0.42), (0.48, 0.58, 0.72), (0.62, 0.45, 0.65), (0.45, 0.70, 0.60), (0.80, 0.70, 0.35), (0.7, 0.5, 0.5)]

shell_fbx = next(os.path.join(SHELL_DIR, f) for f in os.listdir(SHELL_DIR) if f.endswith('_shellgen.fbx'))
shell_json = next(os.path.join(SHELL_DIR, f) for f in os.listdir(SHELL_DIR) if f.endswith('_shellgen.json'))
info = json.load(open(shell_json))
shell = load_lod0(shell_fbx, m_shell)
plug_src = load_lod0(PLUG_FBX, m_plug)
plug_src.hide_render = True
dg = bpy.context.evaluated_depsgraph_get()
bb = [shell.matrix_world @ Vector(c) for c in shell.bound_box]
mn = Vector((min(v.x for v in bb), min(v.y for v in bb), min(v.z for v in bb)))
mx = Vector((max(v.x for v in bb), max(v.y for v in bb), max(v.z for v in bb)))

# ---- 1. footprint on the grid
# shells from SHELL_RING=1 carry their footprint (whole tiles round the CAVITY) in the JSON ('footprint'); older shells: the XY box of the shell mesh snapped outwards
FP = info.get('footprint')
if FP:
    X0, Y0, X1, Y1 = FP['x0'], FP['y0'], FP['x1'], FP['y1']
    src_fp = 'shell JSON (SHELL_RING)'
else:
    X0, Y0 = math.floor(mn.x / TILE) * TILE, math.floor(mn.y / TILE) * TILE
    X1, Y1 = math.ceil(mx.x / TILE) * TILE, math.ceil(mx.y / TILE) * TILE
    src_fp = 'mesh box snapped'
NX, NY = int(round((X1 - X0) / TILE)), int(round((Y1 - Y0) / TILE))
print('footprint %.1f..%.1f x %.1f..%.1f = %d x %d tiles (shell box %.1f x %.1f m, from %s)' % (X0, X1, Y0, Y1, NX, NY, mx.x - mn.x, mx.y - mn.y, src_fp))

# ---- 2. outlets
# d_rim = rim point (opening xy) to the nearest footprint edge (rule: 2..4 m, i.e. in the ring tile row); d_edge = socket floor point to that edge (negative = the socket plane
# lies beyond the footprint edge, which is where a connector box starts)
sockets = []
for op, emp in zip(info['openings'], info['socket_empties']):
    loc = Vector(emp['loc'])
    fl = Vector((loc.x, loc.y, loc.z - 1.0))
    az = math.radians(op['azimuth_deg'])
    out = Vector((math.cos(az), math.sin(az), 0.0))
    rim = Vector((op['xy'][0], op['xy'][1], 0.0))

    def edge_dists(pt):
        return {'+x': (X1 - pt.x, 0.0), '+y': (Y1 - pt.y, 90.0), '-x': (pt.x - X0, 180.0), '-y': (pt.y - Y0, 270.0)}
    edges = edge_dists(fl)
    en = min(edges, key=lambda k: edges[k][0])
    d_edge, nang = edges[en]
    d_rim = edge_dists(rim)[en][0]
    dev = abs((op['azimuth_deg'] - nang + 180.0) % 360.0 - 180.0)
    in_ring = (2.0 - 0.2 <= d_rim <= TILE + 0.01) if FP else (d_edge <= TILE + 0.01)
    # the funnel bay is 7.6 m wide: keep it clear of the footprint corners
    lat = min((rim.y - Y0), (Y1 - rim.y)) if en in ('+x', '-x') else min((rim.x - X0), (X1 - rim.x))
    sockets.append(dict(idx=op['outlet_index'], floor=fl, out=out, rim=rim, az=op['azimuth_deg'], edge=en, d_edge=round(d_edge, 2), d_rim=round(d_rim, 2), edge_normal=nang,
                        dev=round(dev, 1), lateral_to_corner=round(lat, 2), in_ring=in_ring, rule_ok=(in_ring and dev <= TOL and lat >= 3.8)))
    print('outlet %d az %.1f edge %s normal %.0f dev %.1f d_rim %.2f d_socket %.2f lateral %.1f in_ring %s -> %s' % (
        sockets[-1]['idx'], op['azimuth_deg'], en, nang, dev, d_rim, d_edge, lat, in_ring, 'OK' if sockets[-1]['rule_ok'] else 'BREAKS THE RULE'))

# ---- 3. rock margin by rays
depsg = bpy.context.evaluated_depsgraph_get()
bvh = BVHTree.FromObject(shell, depsg)

# ---- 2b. outlet headroom (GRID_HEAD_MIN, default 2.0 m; a missed up-ray counts as a defect)
HEAD_MIN = float(os.environ.get('GRID_HEAD_MIN', '2.0'))
for s in sockets:
    p_ = s['floor'] + s['out'] * 1.2
    hit_ = bvh.ray_cast(Vector((p_.x, p_.y, p_.z + 0.25)), Vector((0.0, 0.0, 1.0)), 30.0)
    s['headroom_m'] = round(hit_[3] - s['floor'].z, 2) if hit_[0] is not None else -1.0
    s['head_ok'] = (hit_[0] is not None) and s['headroom_m'] >= HEAD_MIN
    print('outlet %d headroom %.2f m (rule >= %.1f) -> %s' % (
        s['idx'], s['headroom_m'], HEAD_MIN, 'OK' if s['head_ok'] else 'HEADROOM DEFECT'))

fl_min = min(s['floor'].z for s in sockets)
ctr = Vector((sum(s['floor'].x for s in sockets) / len(sockets), sum(s['floor'].y for s in sockets) / len(sockets), fl_min + 1.2))
margins = []
wall_edge = []
for k in range(72):
    a = math.radians(k * 5.0)
    d = Vector((math.cos(a), math.sin(a), 0.0))
    h = bvh.ray_cast(ctr, d, 80.0)
    if h[0] is None:
        continue
    ts = []
    if d.x > 1e-6: ts.append((X1 - ctr.x) / d.x)
    if d.x < -1e-6: ts.append((X0 - ctr.x) / d.x)
    if d.y > 1e-6: ts.append((Y1 - ctr.y) / d.y)
    if d.y < -1e-6: ts.append((Y0 - ctr.y) / d.y)
    near_outlet = any(abs((k * 5.0 - s['az'] + 180.0) % 360.0 - 180.0) <= 20.0 for s in sockets)
    # a ray that runs into a funnel bay (7.6 m wide mouth, 1 m in front of the rim, ~3 m deep: BAY_R = 3.8 here) measures the bay, not the wall beside it
    hp = h[0]
    for s in sockets:
        dv = Vector((hp.x - s['rim'].x, hp.y - s['rim'].y, 0.0))
        t_ = dv.dot(s['out'])
        u_ = abs(-dv.x * s['out'].y + dv.y * s['out'].x)
        if -1.6 <= t_ <= 3.6 and u_ <= 3.8 * 1.25:
            near_outlet = True
    # all-round check: the wall point's own distance to the nearest footprint edge (bay mouths and flanks count; only the throat of a bay, which leads out of the room, does not)
    in_throat = False
    for s_ in sockets:
        dv = Vector((hp.x - s_['rim'].x, hp.y - s_['rim'].y, 0.0))
        if dv.dot(s_['out']) > 1.0 and abs(-dv.x * s_['out'].y + dv.y * s_['out'].x) < 2.8:
            in_throat = True
    pe = min(hp.x - X0, X1 - hp.x, hp.y - Y0, Y1 - hp.y)
    if not in_throat:
        wall_edge.append(pe)
    margins.append(dict(az=k * 5.0, wall=round(h[3], 2), rect=round(min(ts), 2), margin=round(min(ts) - h[3], 2), near_outlet=near_outlet))
away = [m for m in margins if not m['near_outlet']]
min_margin = min((m['margin'] for m in away), default=None)
print('wall point to footprint edge, all rays except bay throats: min %.2f m (rule >= %.1f), rays %d' % (min(wall_edge), MARGIN, len(wall_edge)))
print('rock margin away from outlets: min %.2f m (rule >= %.1f), rays %d' % (min_margin if min_margin is not None else -1, MARGIN, len(away)))

# ---- 4. mouths on the outlets that obey the rule
fits = []
boxes = []
FORCE = os.environ.get('GRID_FORCE', '0') == '1'      # GRID_FORCE=1: place the mouths on every outlet (snapped to the nearest edge normal) even where the rule is broken, to measure the boxes
ok_sockets = list(sockets) if FORCE else [s for s in sockets if s['rule_ok']]
placed = []
for s, mid in zip(ok_sockets, MOUTH_IDS):
    fbx = os.path.join(MOUTHS_DIR, 'TT_Cave_Mouth_%s_s20.fbx' % mid)
    js = json.load(open(fbx[:-4] + '.json'))
    col = MOUTH_COLS[len(placed) % len(MOUTH_COLS)]
    ob = load_lod0(fbx, mk_mat('m' + mid, col))
    L, FL = js['L'], js['FL']
    nang = math.radians(s['edge_normal'])
    inward = Vector((-math.cos(nang), -math.sin(nang), 0.0))          # the mouth's +y points into the room
    ang = math.atan2(inward.y, inward.x) - math.pi / 2.0
    R = Matrix.Rotation(ang, 4, 'Z')
    ob.matrix_world = Matrix.Translation(s['floor'] - R @ Vector((0.0, L - 0.15, FL))) @ R
    # rock above the terrain in the mouth frame
    vs = np.array([v.co[:] for v in ob.data.vertices])
    terr = np.where(vs[:, 1] > 0.4, SLOPE * (vs[:, 1] - 0.4), 0.0)
    sel = vs[:, 2] > terr + 0.2
    xw = (float(vs[sel, 0].min()), float(vs[sel, 0].max()))
    yw = (float(vs[sel, 1].min()), float(vs[sel, 1].max()))
    depth = (L + 0.15) - yw[0]
    width = xw[1] - xw[0]
    fits.append(dict(mouth=mid, outlet=s['idx'], yaw_error_deg=s['dev'], L=L, rock_width_m=round(width, 2), rock_depth_m=round(depth, 2),
                     fits_width=width <= BOX_W + 0.01, fits_depth=depth <= BOX_D + 0.4, x_range=[round(xw[0], 2), round(xw[1], 2)]))
    # the box: BOX_W wide, BOX_D deep, open end on the inner edge, axis aligned in the footprint frame
    out_n = -inward
    lat = Vector((-out_n.y, out_n.x, 0.0))
    c0 = s['floor'] + lat * (-BOX_W / 2)
    corners = [c0, c0 + lat * BOX_W, c0 + lat * BOX_W + out_n * BOX_D, c0 + out_n * BOX_D]
    boxes.append(dict(mouth=mid, outlet=s['idx'], corners=[(round(c.x, 2), round(c.y, 2)) for c in corners]))
    placed.append((ob, s, corners))
    print('mouth %s on outlet %d: yaw error %.1f deg, rock %.1f x %.1f m (box %.0f x %.0f)' % (mid, s['idx'], s['dev'], width, depth, BOX_W, BOX_D))


def aabb(corners):
    return (min(c.x for c in corners), min(c.y for c in corners), max(c.x for c in corners), max(c.y for c in corners))


overlaps = []
for i in range(len(placed)):
    for j in range(i + 1, len(placed)):
        a, b = aabb(placed[i][2]), aabb(placed[j][2])
        if a[0] < b[2] and b[0] < a[2] and a[1] < b[3] and b[1] < a[3]:
            overlaps.append((fits[i]['mouth'], fits[j]['mouth']))
print('box overlaps:', overlaps or 'none')

# ---- 5. renders
sc.render.engine = 'BLENDER_WORKBENCH'
sh = sc.display.shading
sh.light, sh.color_type = 'STUDIO', 'MATERIAL'
sh.show_cavity, sh.cavity_type = True, 'BOTH'
sh.show_backface_culling = True
sc.view_settings.view_transform = 'Standard'
sc.render.image_settings.file_format = 'PNG'
sc.render.resolution_x, sc.render.resolution_y = 1800, 1400
w = bpy.data.worlds.new('w')
w.color = (0.95, 0.95, 0.97)
sc.world = w
cd = bpy.data.cameras.new('c')
co = bpy.data.objects.new('c', cd)
sc.collection.objects.link(co)
sc.camera = co
z_cut = fl_min + 2.6
zl = z_cut + 0.05
for i in range(NX + 1):
    strip(X0 + i * TILE, Y0, X0 + i * TILE, Y1, zl, 0.07, m_grid, 'gx%d' % i)
for j in range(NY + 1):
    strip(X0, Y0 + j * TILE, X1, Y0 + j * TILE, zl, 0.07, m_grid, 'gy%d' % j)
for (xa, ya, xb, yb) in ((X0, Y0, X1, Y0), (X1, Y0, X1, Y1), (X1, Y1, X0, Y1), (X0, Y1, X0, Y0)):
    strip(xa, ya, xb, yb, zl + 0.02, 0.22, m_rect, 'rect')
for (xa, ya, xb, yb) in ((X0 + TILE, Y0 + TILE, X1 - TILE, Y0 + TILE), (X1 - TILE, Y0 + TILE, X1 - TILE, Y1 - TILE),
                         (X1 - TILE, Y1 - TILE, X0 + TILE, Y1 - TILE), (X0 + TILE, Y1 - TILE, X0 + TILE, Y0 + TILE)):
    strip(xa, ya, xb, yb, zl + 0.02, 0.16, m_ring, 'ring')
for b in boxes:
    cs = b['corners']
    for k in range(4):
        strip(cs[k][0], cs[k][1], cs[(k + 1) % 4][0], cs[(k + 1) % 4][1], zl + 0.03, 0.2, m_box, 'box')
for s in sockets:                        # plugs where no mouth sits; a pink marker on an outlet that breaks the rule
    if any(p[1] is s for p in placed):
        continue
    p = plug_src.copy()
    p.data = plug_src.data
    p.hide_render = False
    sc.collection.objects.link(p)
    a2 = math.atan2(s['out'].y, s['out'].x) - math.pi / 2.0
    p.matrix_world = Matrix.Translation(s['floor']) @ Matrix.Rotation(a2, 4, 'Z')
    if not (s['rule_ok'] and s['head_ok']):
        strip(s['floor'].x, s['floor'].y, s['floor'].x + s['out'].x * 6, s['floor'].y + s['out'].y * 6, zl + 0.04, 0.3, m_bad, 'bad%d' % s['idx'])


def shot(fname, loc, tgt, ortho=None, lens=22.0, clip=0.05):
    cd.type = 'ORTHO' if ortho else 'PERSP'
    if ortho:
        cd.ortho_scale = ortho
    else:
        cd.lens = lens
    cd.clip_start, cd.clip_end = clip, 600
    co.location = Vector(loc)
    d = Vector(tgt) - Vector(loc)
    co.rotation_euler = d.to_track_quat('-Z', 'Y').to_euler() if abs(d.normalized().z) < 0.999 else (0, 0, 0)
    sc.render.filepath = os.path.join(OUT_DIR, fname)
    bpy.ops.render.render(write_still=True)


cx_, cy_ = (X0 + X1) / 2, (Y0 + Y1) / 2
span = max(X1 - X0, Y1 - Y0) + 2 * (BOX_D + 2)
shot('grid_plan.png', (cx_, cy_, z_cut + 20.0), (cx_, cy_, z_cut), ortho=span, clip=19.8)
rep = dict(tile_m=TILE, footprint=dict(x=[X0, X1], y=[Y0, Y1], tiles=[NX, NY]), shell_box_m=[round(mx.x - mn.x, 1), round(mx.y - mn.y, 1)],
           outlets=[{k: (round(v, 2) if isinstance(v, float) else v) for k, v in s.items() if k not in ('floor', 'out', 'rim')} for s in sockets],
           rock_margin_min_m=min_margin, wall_edge_min_m=round(min(wall_edge), 2), wall_edge_rays=len(wall_edge), rock_margin_rays=margins, rock_margin_rule_m=MARGIN, mouths=fits, boxes=boxes, box_overlaps=overlaps,
           outlets_breaking_rule=[s['idx'] for s in sockets if not s['rule_ok']],
           headroom_rule_m=HEAD_MIN, headroom_defects=[s['idx'] for s in sockets if not s['head_ok']])
json.dump(rep, open(os.path.join(OUT_DIR, 'grid_test.json'), 'w'), indent=1)
if rep['headroom_defects']:
    print('GRID TEST DONE (HEADROOM DEFECTS: %s)' % rep['headroom_defects'])
    sys.exit(1)
print('GRID TEST DONE')

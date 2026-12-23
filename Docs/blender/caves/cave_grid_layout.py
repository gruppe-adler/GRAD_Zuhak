"""Grid layout (offline): several cave shells on the 4 m tile grid, every room rotated in 90 degree steps and set at its own height, the mouths on their outlets
(exact outlet angle, own local ground height), measured against the rules of Docs/CaveModular_Plan.md. Untextured; saves a .blend and renders.
  blender --factory-startup -b --python-exit-code 1 --python Docs/blender/caves/cave_grid_layout.py -- <spec.json> <out_dir>
spec.json:
  {"mouths_dir": "<folder with TT_Cave_Mouth_*_s20.fbx/json>", "gap_tiles": 9, "cols": 3, "room_tris": 110000,
   "rooms": [{"id": "lake", "shell_dir": "<folder with *_shellgen.fbx/json>", "rot": 0, "dz": 0.0}, ...],
   "mouths": ["01_Fissure", ...]}          (all of them are placed, outward facing outlets first, a room gets one before any gets a second)
Everything stays outside the addon (out_dir). Nothing here is the engine."""
import json, math, os, sys
import bpy
from mathutils import Vector, Matrix

argv = sys.argv[sys.argv.index('--') + 1:]
SPEC = json.load(open(argv[0]))
OUT = argv[1]
os.makedirs(OUT, exist_ok=True)
if SPEC.get('links') is not None or SPEC.get('auto_links'):
    # link mode (rooms joined by two-ended link pieces instead of surface mouths): see cave_grid_layout_links.py
    import runpy
    runpy.run_path(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'cave_grid_layout_links.py'), run_name='__main__')
    sys.exit(0)
TILE, BOX_W, BOX_D, TOL = 4.0, 12.0, 12.0, 25.0
bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene


def coll(name):
    c = bpy.data.collections.new(name)
    sc.collection.children.link(c)
    return c


C_ROOMS, C_MOUTHS, C_GRID, C_BOXES, C_LABELS, C_PLUGS = (coll(n) for n in ('Rooms', 'Mouths', 'Grid', 'MouthBoxes', 'Labels', 'Plugs'))


def mk_mat(name, col, cull=True):
    m = bpy.data.materials.new(name)
    m.diffuse_color = (*col, 1.0)
    m.use_backface_culling = cull
    return m


def link(ob, c):
    c.objects.link(ob)
    return ob


def strip(x0, y0, x1, y1, z, w, mat, name, c):
    d = Vector((x1 - x0, y1 - y0, 0.0))
    n = Vector((-d.y, d.x, 0.0)).normalized() * (w / 2)
    p = [Vector((x0, y0, z)) + n, Vector((x1, y1, z)) + n, Vector((x1, y1, z)) - n, Vector((x0, y0, z)) - n]
    me = bpy.data.meshes.new(name)
    me.from_pydata([tuple(v) for v in p], [], [(0, 3, 2, 1)])
    mat.use_backface_culling = False
    me.materials.append(mat)
    return link(bpy.data.objects.new(name, me), c)


def rect(x0, y0, x1, y1, z, w, mat, name, c):
    for a, b in (((x0, y0), (x1, y0)), ((x1, y0), (x1, y1)), ((x1, y1), (x0, y1)), ((x0, y1), (x0, y0))):
        strip(a[0], a[1], b[0], b[1], z, w, mat, name, c)


def label(text, loc, size, mat, c, name='label'):
    cu = bpy.data.curves.new(name, 'FONT')
    cu.body = text
    cu.size = size
    cu.align_x = 'CENTER'
    cu.materials.append(mat)
    ob = bpy.data.objects.new(name, cu)
    ob.location = loc
    return link(ob, c)


def import_lod0(path, mat, name, tris=None):
    before = set(bpy.data.objects)
    bpy.ops.import_scene.fbx(filepath=path)
    new = [o for o in bpy.data.objects if o not in before]
    ob = next(o for o in new if o.type == 'MESH' and 'LOD0' in o.name)
    for o in new:
        if o is not ob:
            bpy.data.objects.remove(o)
    ob.name = name
    me = ob.data
    me.polygons.foreach_set('material_index', [0] * len(me.polygons))
    me.materials.clear()
    me.materials.append(mat)
    n0 = len(me.polygons)
    if tris and n0 > tris:
        d = ob.modifiers.new('dec', 'DECIMATE')
        d.decimate_type, d.ratio = 'COLLAPSE', tris / float(n0)
        bpy.ops.object.select_all(action='DESELECT')
        ob.select_set(True)
        bpy.context.view_layer.objects.active = ob
        bpy.ops.object.modifier_apply(modifier=d.name)
    for c in list(ob.users_collection):
        c.objects.unlink(ob)
    return ob, n0


ROOM_COLS = [(0.80, 0.78, 0.74), (0.74, 0.80, 0.78), (0.78, 0.74, 0.80), (0.80, 0.76, 0.70), (0.72, 0.78, 0.82), (0.82, 0.74, 0.74), (0.76, 0.80, 0.72)]
MOUTH_COLS = [(0.85, 0.45, 0.30), (0.30, 0.55, 0.85), (0.70, 0.35, 0.80), (0.30, 0.75, 0.50), (0.90, 0.75, 0.20), (0.85, 0.40, 0.55), (0.45, 0.65, 0.30), (0.25, 0.70, 0.75), (0.65, 0.50, 0.30), (0.55, 0.55, 0.90)]
m_grid = mk_mat('grid', (0.35, 0.35, 0.35))
m_rect = mk_mat('footprint', (0.85, 0.1, 0.1))
m_ring = mk_mat('ring', (0.15, 0.35, 0.95))
m_box = mk_mat('box', (0.95, 0.55, 0.05))
m_aabb = mk_mat('tilebox', (0.85, 0.1, 0.75))
m_txt = mk_mat('text', (0.05, 0.05, 0.05))
m_plug = mk_mat('plug', (0.45, 0.62, 0.42))
plug_fbx = SPEC.get('plug_fbx')
plug_src = None
if plug_fbx:
    plug_src, _ = import_lod0(plug_fbx, m_plug, 'plug_src')

# ---- rooms: footprint on the grid, rotated about its centre, set at its own height
rooms = []
for k, r in enumerate(SPEC['rooms']):
    sd = r['shell_dir']
    fbx = next(os.path.join(sd, f) for f in os.listdir(sd) if f.endswith('_shellgen.fbx'))
    info = json.load(open(next(os.path.join(sd, f) for f in os.listdir(sd) if f.endswith('_shellgen.json'))))
    ob, n0 = import_lod0(fbx, mk_mat('room_' + r['id'], ROOM_COLS[k % len(ROOM_COLS)]), 'room_' + r['id'], SPEC.get('room_tris', 110000))
    bb = [Vector(c) for c in ob.bound_box]
    mn = Vector((min(v.x for v in bb), min(v.y for v in bb), min(v.z for v in bb)))
    mx = Vector((max(v.x for v in bb), max(v.y for v in bb), max(v.z for v in bb)))
    fx0, fy0 = math.floor(mn.x / TILE) * TILE, math.floor(mn.y / TILE) * TILE
    fx1, fy1 = math.ceil(mx.x / TILE) * TILE, math.ceil(mx.y / TILE) * TILE
    rooms.append(dict(id=r['id'], ob=ob, info=info, n0=n0, rot=int(r.get('rot', 0)), dz=float(r.get('dz', 0.0)), local=(fx0, fy0, fx1, fy1),
                      cen=((fx0 + fx1) / 2, (fy0 + fy1) / 2), wt=int(round((fx1 - fx0) / TILE)), ht=int(round((fy1 - fy0) / TILE)), col=k % len(ROOM_COLS)))
    print('room %s: %d tris (reduced from %d), footprint %d x %d tiles' % (r['id'], len(ob.data.polygons), n0, rooms[-1]['wt'], rooms[-1]['ht']), flush=True)

cols = int(SPEC.get('cols', 3))
gap = int(SPEC.get('gap_tiles', 9))
x_cur, y_cur, row_h, cnt = 0, 0, 0, 0
for r in rooms:
    w, h = (r['ht'], r['wt']) if r['rot'] in (90, 270) else (r['wt'], r['ht'])
    r['tw'], r['th'] = w, h
    if cnt and cnt % cols == 0:
        x_cur, y_cur, row_h = 0, y_cur + row_h + gap, 0
    r['tx'], r['ty'] = x_cur, y_cur
    x_cur += w + gap
    row_h = max(row_h, h)
    cnt += 1
for r in rooms:
    ang = math.radians(r['rot'])
    Rz = Matrix.Rotation(ang, 4, 'Z')
    tc = Vector(((r['tx'] + r['tw'] / 2) * TILE, (r['ty'] + r['th'] / 2) * TILE, r['dz']))
    M = Matrix.Translation(tc) @ Rz @ Matrix.Translation(Vector((-r['cen'][0], -r['cen'][1], 0.0)))
    r['M'], r['Rz'] = M, Rz
    r['ob'].matrix_world = M
    link(r['ob'], C_ROOMS)
    r['fp'] = (r['tx'] * TILE, r['ty'] * TILE, (r['tx'] + r['tw']) * TILE, (r['ty'] + r['th']) * TILE)
    sockets = []
    for op, emp in zip(r['info']['openings'], r['info']['socket_empties']):
        loc = Vector(emp['loc'])
        fl_l = Vector((loc.x, loc.y, loc.z - 1.0))
        az = math.radians(op['azimuth_deg'])
        out_l = Vector((math.cos(az), math.sin(az), 0.0))
        fl_w, out_w = M @ fl_l, Rz @ out_l
        x0, y0, x1, y1 = r['fp']
        edges = {'+x': (x1 - fl_w.x, 0.0), '+y': (y1 - fl_w.y, 90.0), '-x': (fl_w.x - x0, 180.0), '-y': (fl_w.y - y0, 270.0)}
        en = min(edges, key=lambda e: edges[e][0])
        d_edge, nang = edges[en]
        az_w = math.degrees(math.atan2(out_w.y, out_w.x)) % 360.0
        dev = abs((az_w - nang + 180.0) % 360.0 - 180.0)
        sockets.append(dict(idx=op['outlet_index'], floor=fl_w, out=out_w, az=az_w, edge=en, d_edge=d_edge, dev=dev, in_ring=d_edge <= TILE + 0.01, rule_ok=(d_edge <= TILE + 0.01 and dev <= TOL),
                            mouth=None))
    r['sockets'] = sockets

# ---- assign the mouths: outward facing outlets first, every room one before any gets a second
lay_c = Vector((sum((r['fp'][0] + r['fp'][2]) / 2 for r in rooms) / len(rooms), sum((r['fp'][1] + r['fp'][3]) / 2 for r in rooms) / len(rooms), 0.0))
for r in rooms:
    rc = Vector(((r['fp'][0] + r['fp'][2]) / 2, (r['fp'][1] + r['fp'][3]) / 2, 0.0))
    away = (rc - lay_c)
    away = away.normalized() if away.length > 1e-3 else Vector((1, 0, 0))
    r['order'] = sorted(r['sockets'], key=lambda s: -s['out'].dot(away))
mouth_ids = list(SPEC['mouths'])
placed_n = 0
pass_n = 0
while placed_n < len(mouth_ids) and pass_n < 6:
    for r in rooms:
        if placed_n >= len(mouth_ids):
            break
        free = [s for s in r['order'] if s['mouth'] is None]
        if len(free) > (0 if pass_n == 0 else 1):                 # a room keeps at least one plugged outlet after its first mouth
            free[0]['mouth'] = mouth_ids[placed_n]
            placed_n += 1
    pass_n += 1

# ---- mouths
mouths = []
g_top = max(r['dz'] for r in rooms) + 14.0
for r in rooms:
    for s in r['sockets']:
        if not s['mouth']:
            if plug_src is not None:
                p = plug_src.copy()
                p.data = plug_src.data
                a2 = math.atan2(s['out'].y, s['out'].x) - math.pi / 2.0
                p.matrix_world = Matrix.Translation(s['floor']) @ Matrix.Rotation(a2, 4, 'Z')
                link(p, C_PLUGS)
            continue
        mid = s['mouth']
        fbx = os.path.join(SPEC['mouths_dir'], 'TT_Cave_Mouth_%s_s20.fbx' % mid)
        js = json.load(open(fbx[:-4] + '.json'))
        ob, _ = import_lod0(fbx, mk_mat('mouth_' + mid, MOUTH_COLS[len(mouths) % len(MOUTH_COLS)]), 'mouth_' + mid)
        L, FL = js['L'], js['FL']
        inward = -s['out']
        ang = math.atan2(inward.y, inward.x) - math.pi / 2.0
        R = Matrix.Rotation(ang, 4, 'Z')
        ob.matrix_world = Matrix.Translation(s['floor'] - R @ Vector((0.0, L - 0.15, FL))) @ R
        link(ob, C_MOUTHS)
        ground_z = s['floor'].z - FL                                   # local terrain height of this mouth
        # the 12 x 12 box (rotated with the mouth) and the grid aligned tile box around it
        lat = Vector((-s['out'].y, s['out'].x, 0.0))
        c0 = Vector((s['floor'].x, s['floor'].y, ground_z)) - lat * (BOX_W / 2) - s['out'] * 0.15
        cs = [c0, c0 + lat * BOX_W, c0 + lat * BOX_W + s['out'] * BOX_D, c0 + s['out'] * BOX_D]
        for i in range(4):
            strip(cs[i].x, cs[i].y, cs[(i + 1) % 4].x, cs[(i + 1) % 4].y, ground_z + 0.05, 0.18, m_box, 'box_' + mid, C_BOXES)
        ax0, ay0 = min(c.x for c in cs), min(c.y for c in cs)
        ax1, ay1 = max(c.x for c in cs), max(c.y for c in cs)
        tx0, ty0, tx1, ty1 = math.floor(ax0 / TILE + 1e-6) * TILE, math.floor(ay0 / TILE + 1e-6) * TILE, math.ceil(ax1 / TILE - 1e-6) * TILE, math.ceil(ay1 / TILE - 1e-6) * TILE
        rect(tx0, ty0, tx1, ty1, ground_z + 0.1, 0.12, m_aabb, 'tilebox_' + mid, C_BOXES)
        side = {'+x': 'E', '-x': 'W', '+y': 'N', '-y': 'S'}[s['edge']]
        mouths.append(dict(mouth=mid, room=r['id'], outlet=s['idx'], side=side, edge=s['edge'], dev_deg=round(s['dev'], 1), d_edge_m=round(s['d_edge'], 2), in_ring=s['in_ring'], rule_ok=s['rule_ok'],
                           outlet_floor_z=round(s['floor'].z, 2), ground_z=round(ground_z, 2), FL=FL, tile_box=[int(round((tx1 - tx0) / TILE)), int(round((ty1 - ty0) / TILE))],
                           tile_rect=(tx0, ty0, tx1, ty1), mouth_ob=ob.name))
        label('%s\n%s o%d  dev %.0f  %dx%d tiles\nground z %+.1f' % (mid, r['id'], s['idx'], s['dev'], mouths[-1]['tile_box'][0], mouths[-1]['tile_box'][1], ground_z),
              Vector((s['floor'].x + s['out'].x * 6.0, s['floor'].y + s['out'].y * 6.0, g_top)), 1.6, m_txt, C_LABELS)

# ---- grid, footprints, rings, labels
xs = [r['fp'][0] for r in rooms] + [r['fp'][2] for r in rooms] + [m['tile_rect'][0] for m in mouths] + [m['tile_rect'][2] for m in mouths]
ys = [r['fp'][1] for r in rooms] + [r['fp'][3] for r in rooms] + [m['tile_rect'][1] for m in mouths] + [m['tile_rect'][3] for m in mouths]
GX0, GX1 = math.floor(min(xs) / TILE) * TILE - TILE * 2, math.ceil(max(xs) / TILE) * TILE + TILE * 2
GY0, GY1 = math.floor(min(ys) / TILE) * TILE - TILE * 2, math.ceil(max(ys) / TILE) * TILE + TILE * 2
zg = g_top - 1.0
for i in range(int((GX1 - GX0) / TILE) + 1):
    strip(GX0 + i * TILE, GY0, GX0 + i * TILE, GY1, zg, 0.08, m_grid, 'gx', C_GRID)
for j in range(int((GY1 - GY0) / TILE) + 1):
    strip(GX0, GY0 + j * TILE, GX1, GY0 + j * TILE, zg, 0.08, m_grid, 'gy', C_GRID)
for r in rooms:
    x0, y0, x1, y1 = r['fp']
    rect(x0, y0, x1, y1, zg + 0.1, 0.3, m_rect, 'fp_' + r['id'], C_GRID)
    rect(x0 + TILE, y0 + TILE, x1 - TILE, y1 - TILE, zg + 0.1, 0.2, m_ring, 'ring_' + r['id'], C_GRID)
    label('%s  %dx%d tiles  rot %d  dz %+.1f' % (r['id'], r['tw'], r['th'], r['rot'], r['dz']), Vector(((x0 + x1) / 2, (y0 + y1) / 2, g_top)), 2.6, m_txt, C_LABELS, 'room_label')

# ---- checks
overlaps = []
for i, a in enumerate(mouths):
    ra = a['tile_rect']
    for b in mouths[i + 1:]:
        rb = b['tile_rect']
        if ra[0] < rb[2] and rb[0] < ra[2] and ra[1] < rb[3] and rb[1] < ra[3]:
            overlaps.append(('mouth', a['mouth'], 'mouth', b['mouth']))
    for r in rooms:
        if r['id'] == a['room']:
            continue
        f = r['fp']
        if ra[0] < f[2] and f[0] < ra[2] and ra[1] < f[3] and f[1] < ra[3]:
            overlaps.append(('mouth', a['mouth'], 'room', r['id']))
sides = {}
for m in mouths:
    sides[m['side']] = sides.get(m['side'], 0) + 1
zs = [m['ground_z'] for m in mouths]
rep = dict(tile_m=TILE, rooms=[dict(id=r['id'], tiles=[r['tw'], r['th']], rot=r['rot'], dz=r['dz'], origin_tile=[r['tx'], r['ty']], outlets=len(r['sockets']),
                                    tris=len(r['ob'].data.polygons), tris_original=r['n0']) for r in rooms],
           mouths=[{k: v for k, v in m.items() if k not in ('tile_rect',)} for m in mouths], overlaps=overlaps, mouths_per_world_side=sides,
           mouths_rule_ok=sum(1 for m in mouths if m['rule_ok']), mouths_total=len(mouths), ground_z_range=[min(zs), max(zs)] if zs else None)
json.dump(rep, open(os.path.join(OUT, 'layout_report.json'), 'w'), indent=1)
print(json.dumps(rep, indent=1)[:3500], flush=True)

# ---- cameras, renders, blend
sc.render.engine = 'BLENDER_WORKBENCH'
sh = sc.display.shading
sh.light, sh.color_type = 'STUDIO', 'MATERIAL'
sh.show_cavity, sh.cavity_type = True, 'BOTH'
sh.show_backface_culling = True
sc.view_settings.view_transform = 'Standard'
sc.render.image_settings.file_format = 'PNG'
sc.render.resolution_x, sc.render.resolution_y = 2000, 1500
w = bpy.data.worlds.new('w')
w.color = (0.96, 0.96, 0.98)
sc.world = w
cd = bpy.data.cameras.new('cam')
co = bpy.data.objects.new('cam', cd)
sc.collection.objects.link(co)
sc.camera = co
cx_, cy_ = (GX0 + GX1) / 2, (GY0 + GY1) / 2
span = max(GX1 - GX0, GY1 - GY0)


def shot(fname, loc, tgt, ortho=None, lens=24.0, xray=False):
    sh.show_xray = xray
    sh.xray_alpha = 0.35
    cd.type = 'ORTHO' if ortho else 'PERSP'
    if ortho:
        cd.ortho_scale = ortho
    else:
        cd.lens = lens
    cd.clip_start, cd.clip_end = 0.5, 2000
    co.location = Vector(loc)
    d = Vector(tgt) - Vector(loc)
    co.rotation_euler = d.to_track_quat('-Z', 'Y').to_euler() if abs(d.normalized().z) < 0.999 else (0, 0, 0)
    sc.render.filepath = os.path.join(OUT, fname)
    bpy.ops.render.render(write_still=True)


def keep_cam(name, loc, tgt, ortho=None, lens=24.0):
    c2 = bpy.data.cameras.new(name)
    c2.type = 'ORTHO' if ortho else 'PERSP'
    if ortho:
        c2.ortho_scale = ortho
    else:
        c2.lens = lens
    c2.clip_end = 2000
    o2 = bpy.data.objects.new(name, c2)
    sc.collection.objects.link(o2)
    o2.location = Vector(loc)
    d = Vector(tgt) - Vector(loc)
    o2.rotation_euler = d.to_track_quat('-Z', 'Y').to_euler() if abs(d.normalized().z) < 0.999 else (0, 0, 0)


shot('layout_plan_xray.png', (cx_, cy_, g_top + 200), (cx_, cy_, 0), ortho=span * 1.02, xray=True)
shot('layout_plan_solid.png', (cx_, cy_, g_top + 200), (cx_, cy_, 0), ortho=span * 1.02, xray=False)
shot('layout_aerial.png', (cx_ - span * 0.55, GY0 - span * 0.75, span * 0.75), (cx_, cy_, 0), lens=26.0, xray=False)
shot('layout_side_xray.png', (cx_, GY0 - span * 1.2, 0), (cx_, cy_, 0), ortho=span * 1.02, xray=True)
keep_cam('Cam_Top', (cx_, cy_, g_top + 200), (cx_, cy_, 0), ortho=span * 1.02)
keep_cam('Cam_Aerial', (cx_ - span * 0.55, GY0 - span * 0.75, span * 0.75), (cx_, cy_, 0), lens=26.0)
keep_cam('Cam_Side', (cx_, GY0 - span * 1.2, 0), (cx_, cy_, 0), ortho=span * 1.02)
for r in rooms:
    rx, ry = (r['fp'][0] + r['fp'][2]) / 2, (r['fp'][1] + r['fp'][3]) / 2
    shot('room_%s_plan_xray.png' % r['id'], (rx, ry, g_top + 200), (rx, ry, 0), ortho=max(r['tw'], r['th']) * TILE + 40, xray=True)
sh.show_xray = False
# per-room solid 3/4 views (labels hidden), looking from the south-west and from the south-east
lab = bpy.data.collections.get('Labels')
if lab:
    lab.hide_render = True
for r in rooms:
    rx, ry = (r['fp'][0] + r['fp'][2]) / 2, (r['fp'][1] + r['fp'][3]) / 2
    ext = max(r['tw'], r['th']) * TILE + 36
    for tag, ang in (('sw', -2.36), ('se', -0.79)):
        shot('room_%s_solid_%s.png' % (r['id'], tag), (rx + math.cos(ang) * ext * 0.95, ry + math.sin(ang) * ext * 0.95, g_top * 0 + ext * 0.75), (rx, ry, 0), lens=30.0, xray=False)
if lab:
    lab.hide_render = False
bpy.ops.wm.save_as_mainfile(filepath=os.path.join(OUT, 'cave_grid_layout.blend'), compress=True)
print('LAYOUT DONE', flush=True)

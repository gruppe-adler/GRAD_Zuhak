"""Review renders of one cave mouth piece (geometry only, no textures). One FBX per call.
  blender --factory-startup -b --python-exit-code 1 --python cave_mouth_review.py -- <mouth fbx> <out folder OUTSIDE the addon> <full|plan>
The json report next to the fbx (same name, .json) gives class, L (joint y), FL (joint floor z) and the walked route.
full  writes <name>_<view>.png for: plan, side, cross, ext, front, eye1..3, close_wall, close_floor  (+ <name>_<view>.json = camera mapping for overlays)
plan  writes only <name>_plan.png (slope sheets)
Frame (cave_mouth.py): mouth at y 0 facing -y, hill = +y, joint at y = L, ring floor z = FL.
plan   : the rock and the terrain are cut away by a plane that follows the walked route floor (least squares fit z = a + b*y) + CUT (2.5 m), seen from straight above
side   : orthographic, camera AT the plane x = mean route x, looking -x (mouth left, hill right); clip_start 0.01 removes everything nearer
cross  : orthographic, camera AT y = 3.2 looking +y (towards the joint)
Back faces are culled, so cut rock shows the passage as seen from inside. Colour by face normal: up = sand, down = cool dark, else grey; terrain green.
Env: RENDER_CUT (2.5)"""
import bpy, bmesh, sys, json, math, os
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree

a = sys.argv[sys.argv.index('--') + 1:]
FBX, OUT, MODE = a[0], a[1], a[2]
os.makedirs(OUT, exist_ok=True)
J = json.load(open(os.path.splitext(FBX)[0] + '.json'))
NAME = os.path.splitext(os.path.basename(FBX))[0]
CUT = float(os.environ.get('RENDER_CUT', '2.5'))
L, FL, CLS, SLOPE = J['L'], J['FL'], J['cls'], J['slope_deg']
ROUTE = [tuple(p) for p in J['route_xy']]
Y0 = 0.4
EYE = {'S': 1.65, 'C': 1.2, 'P': 0.5}[CLS]
MID = {'S': 1.0, 'C': 0.8, 'P': 0.475}[CLS]
TG = math.tan(math.radians(SLOPE))

bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene


def mat(c):
    m = bpy.data.materials.new('m')
    m.diffuse_color = (*c, 1)
    m.use_backface_culling = True
    return m


m_wall, m_floor, m_roof = mat((0.62, 0.60, 0.57)), mat((0.82, 0.70, 0.46)), mat((0.40, 0.42, 0.50))
m_ter = mat((0.38, 0.48, 0.30))
m_top = mat((0.66, 0.52, 0.44))        # extra: up-facing skin ABOVE the terrain line (outer hull), so it reads apart from the sand passage floor
m_prox = mat((0.20, 0.20, 0.23))
m_base = mat((0.38, 0.48, 0.30))       # base plane under the whole scene (below everything), so gaps in the hill read as ground, not as sky
PLAN_DROP = float(os.environ.get('PLAN_DROP', '0.1'))

before = set(bpy.data.objects)
bpy.ops.import_scene.fbx(filepath=FBX)
new = [o for o in bpy.data.objects if o not in before]
rock = next(o for o in new if o.type == 'MESH' and o.name.endswith('_LOD0'))
for o in new:
    if o is not rock:
        bpy.data.objects.remove(o)
rock.data.transform(rock.matrix_world)
rock.matrix_world = rock.matrix_world.Identity(4)
me = rock.data
me.materials.clear()
for m in (m_wall, m_floor, m_roof, m_top):
    me.materials.append(m)
for p in me.polygons:
    c = p.center
    above = c.z > TG * max(c.y - Y0, 0.0) + 0.12
    p.material_index = (3 if above else 1) if p.normal.z > 0.55 else (2 if p.normal.z < -0.55 else 0)
me.calc_loop_triangles()
verts = [v.co.copy() for v in me.vertices]
tree = BVHTree.FromPolygons(verts, [tuple(t.vertices) for t in me.loop_triangles])
bbmin = Vector((min(v.x for v in verts), min(v.y for v in verts), min(v.z for v in verts)))
bbmax = Vector((max(v.x for v in verts), max(v.y for v in verts), max(v.z for v in verts)))
print('BBOX', [round(c, 1) for c in bbmin], [round(c, 1) for c in bbmax])

# ---- scene set-up
sc.render.engine = 'BLENDER_WORKBENCH'
sh = sc.display.shading
sh.light, sh.color_type = 'STUDIO', 'MATERIAL'
sc.view_settings.view_transform = 'Standard'
sh.show_cavity, sh.cavity_type = True, 'BOTH'
sh.cavity_ridge_factor = sh.cavity_valley_factor = 1.0
sh.show_object_outline = False
sh.show_backface_culling = True
sc.render.image_settings.file_format = 'PNG'
w = bpy.data.worlds.new('w')
w.color = (0.90, 0.90, 0.92)
sc.world = w
cd = bpy.data.cameras.new('c')
co = bpy.data.objects.new('c', cd)
sc.collection.objects.link(co)
sc.camera = co


def set_cull(on):
    for m_ in bpy.data.materials:
        m_.use_backface_culling = on
    sh.show_backface_culling = on


def shot(tag, loc, tgt, lens=24.0, ortho=None, clip=0.03, res=(1200, 700), meta=None, cull=True):
    set_cull(cull)
    sc.render.resolution_x, sc.render.resolution_y = res
    cd.type = 'ORTHO' if ortho else 'PERSP'
    if ortho:
        cd.ortho_scale = ortho
    else:
        cd.lens = lens
    cd.clip_start, cd.clip_end = clip, 600
    co.location = Vector(loc)
    d = Vector(tgt) - Vector(loc)
    co.rotation_euler = d.to_track_quat('-Z', 'Y').to_euler() if abs(d.normalized().z) < 0.999 else (0, 0, 0)
    sc.render.filepath = os.path.join(OUT, '%s_%s.png' % (NAME, tag))
    bpy.ops.render.render(write_still=True)
    if meta is not None:
        meta.update(res=list(res), ortho=ortho)
        json.dump(meta, open(os.path.join(OUT, '%s_%s.json' % (NAME, tag)), 'w'))


def mesh_obj(name, vs, fs, m):
    mm = bpy.data.meshes.new(name)
    mm.from_pydata(vs, [], fs)
    mm.update()
    mm.materials.append(m)
    o = bpy.data.objects.new(name, mm)
    sc.collection.objects.link(o)
    return o


def terrain(name, strip_x, drop=0.0, back=12.0):
    """front apron + side strips |x| > strip_x behind the lip (as cave_mouth.py renders), lowered by drop"""
    vs, fs = [], []
    yv = [(-20.0, 0.0), (Y0, 0.0), (L + back, TG * (L + back - Y0))]
    half = 30.0
    for yy, zz in yv:
        vs += [(-half, yy, zz - drop), (-strip_x, yy, zz - drop), (strip_x, yy, zz - drop), (half, yy, zz - drop)]
    fs += [(0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6)]                      # apron, 3 pieces
    fs += [(4, 5, 9, 8), (6, 7, 11, 10)]                                  # side strips behind the lip
    # the hill behind the rock footprint (rock reaches y 9)
    yb = 9.2
    zb = TG * (yb - Y0) - drop
    n0 = len(vs)
    vs += [(-strip_x, yb, zb), (strip_x, yb, zb)]
    zf = TG * (L + back - Y0) - drop
    vs += [(-strip_x, L + back, zf), (strip_x, L + back, zf)]
    fs += [(n0, n0 + 1, n0 + 3, n0 + 2)]
    o = mesh_obj(name, vs, fs, m_ter)
    return o


def base_plane():
    zb = bbmin.z - 0.4
    return mesh_obj('base', [(-80, -60, zb), (80, -60, zb), (80, L + 60, zb), (-80, L + 60, zb)], [(0, 1, 2, 3)], m_base)


def ribbon_obj(name, box):
    (x0, x1), (y0, y1), (z0, z1) = box
    vs = [(x, y, z) for x in (x0, x1) for y in (y0, y1) for z in (z0, z1)]
    fs = [(0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3)]
    o = mesh_obj(name, vs, fs, m_ter)
    bm = bmesh.new()
    bm.from_mesh(o.data)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(o.data)
    bm.free()
    return o


# ---- route helpers
pts = np.array(ROUTE, float)
seg = np.linalg.norm(np.diff(pts[:, :2], axis=0), axis=1)
cum = np.concatenate([[0.0], np.cumsum(seg)])
S = float(cum[-1])


def route_at(s):
    s = float(np.clip(s, 0, S))
    return np.array([np.interp(s, cum, pts[:, k]) for k in range(3)])


def route_z_at_y(y):
    o = np.argsort(pts[:, 1])
    return float(np.interp(y, pts[o, 1], pts[o, 2]))


def look_ahead(s, d=4.0):
    if s + d <= S:
        return route_at(s + d)
    p = route_at(S)
    dd = route_at(S) - route_at(S - 1.0)
    dd[2] = 0
    return p + dd / max(np.linalg.norm(dd), 1e-6) * (s + d - S)


def eye_from(s, hide=None):
    p = route_at(s)
    t = look_ahead(s)
    e = Vector((p[0], p[1], p[2] + EYE))
    tg = Vector((t[0], t[1], t[2] + EYE - 0.25))
    return e, tg


def proxy_tube():
    """display only: for no_ring mouths, a dark far backdrop plane behind the open end; otherwise the neighbouring kit piece (exact ring class profile)"""
    if J.get('no_ring'):
        vs = [(-10.0, L + 6.0, FL - 4.0), (10.0, L + 6.0, FL - 4.0), (10.0, L + 6.0, FL + 10.0), (-10.0, L + 6.0, FL + 10.0)]
        fs = [(0, 1, 2, 3)]
        o = mesh_obj('proxy', vs, fs, m_prox)
        return o
    hw, H, r = {'S': (0.8, 2.2, 0.3), 'C': (0.7, 1.64, 0.15), 'P': (0.6, 0.965, 0.10)}[CLS]
    prof = []
    for (cx_, cz_, a0_) in ((hw - r, r, -90), (hw - r, H - r, 0), (-hw + r, H - r, 90), (-hw + r, r, 180)):
        for k in range(7):
            a_ = math.radians(a0_ + 90.0 * k / 6)
            prof.append((cx_ + r * math.cos(a_), cz_ + r * math.sin(a_)))
    nP = len(prof)
    vs = [(x_, L + 0.02, FL + z_) for x_, z_ in prof] + [(x_, L + 8.0, FL + z_) for x_, z_ in prof]
    fs = [(i, (i + 1) % nP, nP + (i + 1) % nP, nP + i) for i in range(nP)]
    vs += [(sum(v[0] for v in vs[nP:]) / nP, L + 8.0, FL + H * 0.5)]
    fs += [tuple(range(nP, 2 * nP))[::-1]]
    o = mesh_obj('proxy', vs, fs, m_prox)
    bm = bmesh.new()
    bm.from_mesh(o.data)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(o.data)
    bm.free()
    o.data.polygons.foreach_set('use_smooth', [False] * len(o.data.polygons))
    # recalc gave outward normals; the walls are seen from inside, so flip
    bm = bmesh.new()
    bm.from_mesh(o.data)
    bmesh.ops.reverse_faces(bm, faces=bm.faces)
    bm.to_mesh(o.data)
    bm.free()
    return o


def plan_view():
    ys, zs = pts[:, 1], pts[:, 2]
    b, a0 = np.polyfit(ys, zs, 1)
    n = Vector((0, -b, 1)).normalized()
    p0 = Vector((0, 0, a0 + CUT))
    for o, nm in ((rock, 'rock'), (terrain('t_plan', 6.0, drop=PLAN_DROP, back=14.0), 'ter')):
        bm = bmesh.new()
        bm.from_mesh(o.data)
        g = bm.verts[:] + bm.edges[:] + bm.faces[:]
        bmesh.ops.bisect_plane(bm, geom=g, dist=1e-5, plane_co=p0, plane_no=n, clear_outer=True, clear_inner=False)
        bm.to_mesh(o.data)
        bm.free()
        zz = max(v.co.z - (-b * 0 + 0) for v in o.data.vertices) if o.data.vertices else 0
        print('PLANCUT', nm, 'faces', len(o.data.polygons), 'max z', round(zz, 2), 'plane z(y=0) %.2f slope %.3f' % (a0 + CUT, b))
    base_plane()
    ctr = (0.0, 2.6)
    shot('plan', (ctr[0], ctr[1], 40.0), (ctr[0], ctr[1], 0.0), ortho=18.5, clip=0.5, res=(1000, 1000), cull=True,
         meta=dict(center=list(ctr), scale=18.5, cut_a=float(a0 + CUT), cut_b=float(b), L=L, FL=FL, route=ROUTE, slope=SLOPE, cls=CLS))


if MODE == 'plan':
    plan_view()
    print('REVIEW DONE', NAME, MODE)
    sys.exit(0)

# ================================================================= full mode
cutx = float(np.mean([p[0] for p in ROUTE if p[1] > 0.0]))
zc = (bbmin.z + bbmax.z) / 2
prox = proxy_tube()
# side section along the passage (camera at x = cutx looking -x: mouth left, hill right)
ribs = []
yv = [(-20.0, 0.0), (Y0, 0.0), (L + 12, TG * (L + 12 - Y0))]
for (ya, za), (yb, zb) in zip(yv[:-1], yv[1:]):
    vs = [(cutx - 0.2, ya, za - 0.14), (cutx - 0.04, ya, za - 0.14), (cutx - 0.04, ya, za), (cutx - 0.2, ya, za),
          (cutx - 0.2, yb, zb - 0.14), (cutx - 0.04, yb, zb - 0.14), (cutx - 0.04, yb, zb), (cutx - 0.2, yb, zb)]
    fs = [(1, 5, 6, 2), (0, 3, 7, 4), (3, 2, 6, 7), (0, 4, 5, 1), (0, 1, 2, 3), (4, 7, 6, 5)]
    ribs.append(mesh_obj('rib', vs, fs, m_ter))
for r_ in ribs:
    r_.data.polygons.foreach_set('use_smooth', [False] * len(r_.data.polygons))
    bm = bmesh.new()
    bm.from_mesh(r_.data)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(r_.data)
    bm.free()
shot('side', (cutx, 2.8, zc), (cutx - 10.0, 2.8, zc), ortho=16.0, clip=0.01, res=(1400, 800), cull=False,
     meta=dict(center=[2.8, zc], scale=16.0, cutx=cutx, L=L, FL=FL, route=ROUTE, slope=SLOPE, cls=CLS, flip=False))
for r_ in ribs:
    bpy.data.objects.remove(r_)

# cross section a few metres in, camera at y = cy looking +y
cy = 3.2
fz = route_z_at_y(cy)
tzc = TG * max(cy - Y0, 0.0)
rb = ribbon_obj('rib2', ((-30, 30), (cy + 0.04, cy + 0.2), (tzc - 0.14, tzc)))
xc = float(np.interp(cy, pts[np.argsort(pts[:, 1]), 1], pts[np.argsort(pts[:, 1]), 0]))
shot('cross', (xc, cy, fz + 2.2), (xc, cy + 10.0, fz + 2.2), ortho=10.0, clip=0.01, res=(1200, 800), cull=False,
     meta=dict(center=[xc, fz + 2.2], scale=10.0, cy=cy, slope=SLOPE))
bpy.data.objects.remove(rb)

# exterior views (terrain visible)
ter = terrain('t_ext', 5.0, drop=0.02)
base_plane()
prox.hide_render = True
tz = min(3.0, 0.45 * bbmax.z)
shot('ext', (10.5, -14.0, 7.0), (0.0, 1.5, tz), lens=30, res=(1200, 700))
prox.hide_render = False
shot('front', (0.0, -9.0, 1.65), (0.0, 0.0, 1.25), lens=28, res=(1200, 700))
# eye height walk-in: from outside to near the joint
shot('eye1', (route_at(0)[0], -3.5, EYE), tuple(look_ahead(0.0, 5.0) + np.array([0, 0, EYE - 0.25])), lens=22, res=(1200, 700))
for tag, f in (('eye2', 0.45), ('eye3', 0.8)):
    e, tg = eye_from(S * f)
    shot(tag, e, tg, lens=22, res=(1200, 700))
ter.hide_render = True
prox.hide_render = True
# first-person close-ups at 45 cm
p = route_at(S * 0.42)
o_ = Vector((p[0], p[1], p[2] + MID))
best = None
for d in (Vector((1, 0, 0)), Vector((-1, 0, 0)), Vector((0.7, 0.7, 0)).normalized(), Vector((-0.7, 0.7, 0)).normalized()):
    h = tree.ray_cast(o_, d, 8.0)
    if h[0] is not None and (best is None or h[3] < best[3]):
        best = (h[0], d, h[1], h[3])
if best is not None:
    print('closeup wall at distance %.2f' % best[3])
    shot('close_wall', best[0] - best[1] * 0.45, best[0], lens=24, res=(1200, 700))
p = route_at(S * 0.55)
hf = tree.ray_cast(Vector((p[0], p[1] + 0.8, p[2] + 2.0)), Vector((0, 0, -1)), 6.0)
if hf[0] is not None:
    shot('close_floor', hf[0] + Vector((0, -0.25, 0.45)), hf[0] + Vector((0, 0.6, 0)), lens=24, res=(1200, 700))
plan_view()
print('REVIEW DONE', NAME, MODE)

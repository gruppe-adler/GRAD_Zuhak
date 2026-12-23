"""Top-down 'rock margin' picture of one room shell: what the cavity looks like against its grid footprint.

    blender -b --factory-startup --python-exit-code 1 --python cave_margin_sheet.py -- <shell_dir> <out.png>

Reads <shell_dir>/*_shellgen.fbx (LOD0) and *_shellgen.json (footprint, openings). Cuts the shell every 1 m, fills the cut with the even-odd rule on a 0.15 m raster (no loop
chaining: it does not care about broken or touching loops), takes the air that is not connected to the outside as the cavity, and draws it flat, looking down:
    warm grey = rock (union over all heights)       dark brown = cavity (union over all heights)      light spots inside the brown = rock pillars at the widest height
    thin grey = 4 m tile grid        black box = footprint        blue line = inner edge of the 1-tile ring
    green line = 1.5 m inside the footprint edge (the rule so far)     amber line = 1.0 m inside the edge (the relaxed rule being considered)
    red squares = cavity within 1.5 m of the edge     orange squares = within 1.0 m      (not drawn near an outlet: those are meant to reach the edge)
    blue squares = outlets (numbered)
Prints the minimum distance and writes <out>.json. Offline; nothing is installed.
"""
import bpy, sys, os, json, math
import numpy as np
from mathutils import Vector

argv = sys.argv[sys.argv.index('--') + 1:]
SHELL_DIR, OUT_PNG = argv[0], argv[1]
STEP = 1.0
RES = 0.15
NEAR_OUTLET = 5.5
WIN = 0.8                      # the cavity is looked for inside the footprint + this much
bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene

shell_fbx = next(os.path.join(SHELL_DIR, f) for f in os.listdir(SHELL_DIR) if f.endswith('_shellgen.fbx'))
shell_json = next(os.path.join(SHELL_DIR, f) for f in os.listdir(SHELL_DIR) if f.endswith('_shellgen.json'))
info = json.load(open(shell_json))
FP = info['footprint']
X0, Y0, X1, Y1 = FP['x0'], FP['y0'], FP['x1'], FP['y1']
TILE = FP.get('tile', 4.0)
name = info.get('name', os.path.basename(SHELL_DIR))
outlets = [(o['xy'][0], o['xy'][1]) for o in info.get('openings', []) if o.get('outlet')]
az_out = [math.radians(o.get('azimuth_deg', 0.0)) for o in info.get('openings', []) if o.get('outlet')]

before = set(bpy.data.objects)
bpy.ops.import_scene.fbx(filepath=shell_fbx)
new = [o for o in bpy.data.objects if o not in before]
ob = next(o for o in new if o.type == 'MESH' and 'LOD0' in o.name)
me = ob.data
me.calc_loop_triangles()
nv, nt = len(me.vertices), len(me.loop_triangles)
V = np.empty(nv * 3, np.float32)
me.vertices.foreach_get('co', V)
V = V.reshape(-1, 3)
T = np.empty(nt * 3, np.int64)
me.loop_triangles.foreach_get('vertices', T)
T = T.reshape(-1, 3)
M = np.array(ob.matrix_world)
V = (V @ M[:3, :3].T + M[:3, 3]).astype(np.float32)
print('shell', name, 'verts', nv, 'tris', nt, 'z', V[:, 2].min(), V[:, 2].max())
for o_ in new:
    bpy.data.objects.remove(o_)          # the imported shell itself must not render under the drawing


def cut_segments(z):
    s = V[:, 2] >= z
    a = s[T]
    mixed = a.any(1) & ~a.all(1)
    Tm, am = T[mixed], a[mixed]
    if len(Tm) == 0:
        return np.zeros((0, 4))
    cnt = am.sum(1)
    lone_pos = np.where(cnt == 1, am.argmax(1), (~am).argmax(1))
    r = np.arange(len(Tm))
    lone = Tm[r, lone_pos]
    pts = []
    for off in (1, 2):
        oth = Tm[r, (lone_pos + off) % 3]
        za, zb = V[lone, 2], V[oth, 2]
        t = np.clip((z - za) / np.where(zb == za, 1e-9, zb - za), 0, 1)
        pts.append(V[lone, :2] + (V[oth, :2] - V[lone, :2]) * t[:, None])
    return np.concatenate([pts[0], pts[1]], 1).astype(np.float64)      # xa ya xb yb


gx0, gy0 = min(X0, float(V[:, 0].min())) - 1.0, min(Y0, float(V[:, 1].min())) - 1.0
gx1, gy1 = max(X1, float(V[:, 0].max())) + 1.0, max(Y1, float(V[:, 1].max())) + 1.0
NX, NY = int(math.ceil((gx1 - gx0) / RES)), int(math.ceil((gy1 - gy0) / RES))
xc = gx0 + (np.arange(NX) + 0.5) * RES
yc = gy0 + (np.arange(NY) + 0.5) * RES
XC, YC = np.meshgrid(xc, yc)                      # [NY, NX]
dist_edge = np.minimum(np.minimum(XC - X0, X1 - XC), np.minimum(YC - Y0, Y1 - YC))      # > 0 inside the footprint
window = dist_edge > -WIN
near_out = np.zeros_like(window)
for (ox, oy), az in zip(outlets, az_out):
    # the bay and tube of an outlet: beyond its rim (towards the edge), as wide as the funnel bay (7.6 m) plus 0.5 m
    ux, uy = math.cos(az), math.sin(az)
    along = (XC - ox) * ux + (YC - oy) * uy
    lat = np.abs((XC - ox) * uy - (YC - oy) * ux)
    near_out |= (along > -0.8) & (along < 12.0) & (lat < 4.9)


def rock_mask(seg):
    mask = np.zeros((NY, NX), bool)
    xa, ya, xb, yb = seg[:, 0], seg[:, 1], seg[:, 2], seg[:, 3]
    for j in range(NY):
        y = yc[j]
        sel = (ya > y) != (yb > y)
        if not sel.any():
            continue
        x = xa[sel] + (y - ya[sel]) * (xb[sel] - xa[sel]) / (yb[sel] - ya[sel])
        x.sort()
        for k in range(0, len(x) - 1, 2):
            i0 = int(np.searchsorted(xc, x[k]))
            i1 = int(np.searchsorted(xc, x[k + 1]))
            mask[j, i0:i1] = True
    return mask


def label(mask):
    """4-connected components of a boolean mask (iterative flood fill, small raster)"""
    lab = np.zeros(mask.shape, np.int32)
    n = 0
    ny, nx = mask.shape
    for j0 in range(ny):
        for i0 in np.nonzero(mask[j0] & (lab[j0] == 0))[0]:
            if lab[j0, i0]:
                continue
            n += 1
            stack = [(j0, int(i0))]
            lab[j0, i0] = n
            while stack:
                j, i = stack.pop()
                for dj, di in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                    jj, ii = j + dj, i + di
                    if 0 <= jj < ny and 0 <= ii < nx and mask[jj, ii] and not lab[jj, ii]:
                        lab[jj, ii] = n
                        stack.append((jj, ii))
    return lab, n


zlo, zhi = float(V[:, 2].min()), float(V[:, 2].max())
levels = [zlo + 0.5 + i * STEP for i in range(int((zhi - zlo - 1.0) / STEP) + 1)]
cell = RES * RES
# the shell's outlet tubes are open at their outer end, so the cavity and the outside are connected through them. Each tube is plugged (blocked) while the cavity is
# looked for; afterwards the plugged cells are given back to the cavity only where they are inside the rock mass (rock at some height) and touch the cavity.
blocked = np.zeros_like(window)
for (ox, oy), az in zip(outlets, az_out):
    ux, uy = math.cos(az), math.sin(az)
    along = (XC - ox) * ux + (YC - oy) * uy
    lat = np.abs((XC - ox) * uy - (YC - oy) * ux)
    blocked |= (along > -0.3) & (along < 12.0) & (lat < 4.8)
edge = window & ~(np.roll(window, 1, 0) & np.roll(window, -1, 0) & np.roll(window, 1, 1) & np.roll(window, -1, 1))
rk_l = [rock_mask(cut_segments(z)) for z in levels]
rock_union = np.zeros((NY, NX), bool)
for rk in rk_l:
    rock_union |= rk
cav_union = np.zeros((NY, NX), bool)
best, best_area, rock_best, cav_best = None, -1.0, None, None
for z, rk in zip(levels, rk_l):
    air = (~rk) & window
    lab, n = label(air & ~blocked)
    cav = np.zeros_like(air)
    for k in range(1, n + 1):
        comp = lab == k
        if comp.sum() * cell < 1.5 or (comp & edge).any():
            continue                          # a speck, or air that reaches the edge of the search window: the outside
        cav |= comp
    tube = air & blocked & rock_union
    lab2, n2 = label(tube)
    grow = np.roll(cav, 1, 0) | np.roll(cav, -1, 0) | np.roll(cav, 1, 1) | np.roll(cav, -1, 1)
    for k in range(1, n2 + 1):
        comp = lab2 == k
        if (comp & grow).any():
            cav |= comp
    cav_union |= cav
    a_ = cav.sum() * cell
    if a_ > best_area:
        best, best_area, rock_best, cav_best = z, a_, rk, cav
print('levels', len(levels), 'widest cavity at z=%.1f (%.0f m2)' % (best, best_area))

# ---- distances (cavity cells inside the window; negative = beyond the footprint edge)
chk = cav_union & ~near_out
mind = float(dist_edge[chk].min()) if chk.any() else 99.0
iy, ix = np.unravel_index(np.argmin(np.where(chk, dist_edge, 99)), dist_edge.shape) if chk.any() else (0, 0)
mind_at = (float(xc[ix]), float(yc[iy]))
bad15, bad10 = {}, {}
for j, i in zip(*np.nonzero(chk & (dist_edge < 1.5))):
    key = (int(round(xc[i] / 0.5)), int(round(yc[j] / 0.5)))
    (bad10 if dist_edge[j, i] < 1.0 else bad15)[key] = (float(xc[i]), float(yc[j]))
for k in list(bad15):
    if k in bad10:
        del bad15[k]
bay_sq = {}
chk_b = cav_union & near_out & (dist_edge < 1.5) & (dist_edge > 0.0)       # bay and tube side, inside the footprint: the link / plug fills it
for j, i in zip(*np.nonzero(chk_b)):
    bay_sq[(int(round(xc[i] / 0.5)), int(round(yc[j] / 0.5)))] = (float(xc[i]), float(yc[j]))
mind_bay = float(dist_edge[cav_union & near_out & (dist_edge > 0.0)].min()) if (cav_union & near_out & (dist_edge > 0.0)).any() else 99.0
print('bay side (inside the footprint): closest %.2f m, squares %d' % (mind_bay, len(bay_sq)))
print('min cavity-to-edge %.2f m at (%.1f, %.1f) (not near outlets); squares <1.5: %d, <1.0: %d' % (mind, mind_at[0], mind_at[1], len(bad15), len(bad10)))


# ---- drawing (flat colours, ortho, looking down)
def mat(nm, col):
    m = bpy.data.materials.new(nm)
    m.diffuse_color = (*col, 1.0)
    return m


def add_mesh(nm, verts, faces, m, z):
    me_ = bpy.data.meshes.new(nm)
    me_.from_pydata([(x, y, z) for x, y in verts], [], faces)
    me_.materials.append(m)
    o = bpy.data.objects.new(nm, me_)
    sc.collection.objects.link(o)
    return o


def runs_mesh(nm, mask, m, z):
    verts, faces = [], []
    for j in range(NY):
        row = mask[j]
        if not row.any():
            continue
        d = np.diff(np.concatenate([[0], row.astype(np.int8), [0]]))
        for s_, e_ in zip(np.nonzero(d == 1)[0], np.nonzero(d == -1)[0]):
            x0_, x1_ = gx0 + s_ * RES, gx0 + e_ * RES
            y0_, y1_ = gy0 + j * RES, gy0 + (j + 1) * RES
            k = len(verts)
            verts += [(x0_, y0_), (x1_, y0_), (x1_, y1_), (x0_, y1_)]
            faces.append((k, k + 1, k + 2, k + 3))
    return add_mesh(nm, verts, faces, m, z)


def strips(nm, polylines, w, m, z, closed=True):
    verts, faces = [], []
    for p in polylines:
        n = len(p)
        rng = range(n) if closed else range(n - 1)
        for i in rng:
            a, b = p[i], p[(i + 1) % n]
            dx, dy = b[0] - a[0], b[1] - a[1]
            L = math.hypot(dx, dy)
            if L < 1e-6:
                continue
            nx, ny = -dy / L * w / 2, dx / L * w / 2
            k = len(verts)
            verts += [(a[0] + nx, a[1] + ny), (b[0] + nx, b[1] + ny), (b[0] - nx, b[1] - ny), (a[0] - nx, a[1] - ny)]
            faces.append((k, k + 1, k + 2, k + 3))
    return add_mesh(nm, verts, faces, m, z)


def squares(nm, pts, s, m, z):
    verts, faces = [], []
    for (x, y) in pts:
        k = len(verts)
        verts += [(x - s, y - s), (x + s, y - s), (x + s, y + s), (x - s, y + s)]
        faces.append((k, k + 1, k + 2, k + 3))
    return add_mesh(nm, verts, faces, m, z)


def text(nm, s, x, y, size, col, z=9.0):
    cu = bpy.data.curves.new(nm, 'FONT')
    cu.body = s
    cu.size = size
    cu.align_x = 'CENTER'
    o = bpy.data.objects.new(nm, cu)
    o.location = (x, y, z)
    cu.materials.append(mat(nm, col))
    sc.collection.objects.link(o)
    return o


m_rock = mat('rock', (0.84, 0.80, 0.74))
m_cav = mat('cav', (0.30, 0.24, 0.20))
m_line = mat('line', (0.0, 0.0, 0.0))
m_grid = mat('grid', (0.78, 0.78, 0.78))
m_ring = mat('ring', (0.15, 0.35, 0.95))
m_g15 = mat('g15', (0.10, 0.65, 0.20))
m_a10 = mat('a10', (0.95, 0.60, 0.05))
m_red = mat('red', (0.95, 0.05, 0.05))
m_org = mat('org', (1.0, 0.45, 0.0))
m_out = mat('out', (0.1, 0.4, 1.0))
m_pur = mat('pur', (0.55, 0.2, 0.75))

runs_mesh('rock', rock_union | cav_union, m_rock, 0.0)
runs_mesh('cav', cav_union, m_cav, 0.5)
pill = rock_best & cav_union & ~cav_best        # solid at the widest height inside the cavity's reach: pillars and floor humps
runs_mesh('pillars', pill, m_rock, 1.0)

gx = np.arange(X0, X1 + 0.01, TILE)
gy = np.arange(Y0, Y1 + 0.01, TILE)
strips('grid', [[(x, Y0), (x, Y1)] for x in gx] + [[(X0, y), (X1, y)] for y in gy], 0.05, m_grid, -0.5, closed=False)
rect = lambda a, b, c, d: [(a, b), (c, b), (c, d), (a, d)]
strips('footprint', [rect(X0, Y0, X1, Y1)], 0.22, m_line, 3.0)
strips('ring', [rect(X0 + TILE, Y0 + TILE, X1 - TILE, Y1 - TILE)], 0.10, m_ring, 3.0)
strips('g15', [rect(X0 + 1.5, Y0 + 1.5, X1 - 1.5, Y1 - 1.5)], 0.16, m_g15, 3.2)
strips('a10', [rect(X0 + 1.0, Y0 + 1.0, X1 - 1.0, Y1 - 1.0)], 0.16, m_a10, 3.1)
if bad15:
    squares('bad15', list(bad15.values()), 0.28, m_red, 4.0)
# the stretch of the footprint edge that belongs to an outlet (bay + tube): a purple box from just behind the rim to the edge
cor = []
for (ox, oy), az in zip(outlets, az_out):
    ux, uy = math.cos(az), math.sin(az)
    a0, a1, hw = -0.8, 6.6, 4.9
    cor.append([(ox + ux * a + (-uy) * l, oy + uy * a + ux * l) for a, l in ((a0, -hw), (a1, -hw), (a1, hw), (a0, hw))])
if cor:
    strips('corridor', cor, 0.12, m_pur, 3.9)
if bad10:
    squares('bad10', list(bad10.values()), 0.34, m_org, 4.1)
for i, (ox, oy) in enumerate(outlets):
    squares('out%d' % i, [(ox, oy)], 0.45, m_out, 4.2)
    text('ot%d' % i, str(i + 1), ox, oy - 1.9, 1.3, (0.1, 0.4, 1.0))

W, H = X1 - X0, Y1 - Y0
cx, cy = (X0 + X1) / 2, (Y0 + Y1) / 2
title = '%s   %d x %d tiles (%.0f x %.0f m)' % (name.replace('TT_Cave_', ''), FP['nx'], FP['ny'], W, H)
sub = 'closest cavity to the footprint edge, away from the outlet bays: %.2f m' % mind
sub2 = 'green = 1.5 m in, amber = 1.0 m in, blue = ring, purple box = outlet bay (the link fills it).  red/orange squares = room cavity < 1.5 / < 1.0 m'

text('title', title, cx, Y1 + 5.6, 1.9, (0, 0, 0))
text('sub', sub, cx, Y1 + 3.3, 1.2, (0.1, 0.1, 0.1))
text('sub2', sub2, cx, Y1 + 1.6, 0.8, (0.3, 0.3, 0.3))

sc.render.engine = 'BLENDER_WORKBENCH'
sh = sc.display.shading
sh.light = 'FLAT'
sh.color_type = 'MATERIAL'
sh.show_object_outline = False
sc.view_settings.view_transform = 'Standard'
sc.world = bpy.data.worlds.new('w')
sc.world.color = (1, 1, 1)
sc.render.film_transparent = False
pad = 15.0
span_x = max(W, 36.0) + 10.0
sc.render.resolution_x = 1800
sc.render.resolution_y = int(1800 * (H + pad) / span_x)      # frame: Y0 - 5 .. Y1 + 10 around cy + 2.5
cam = bpy.data.cameras.new('cam')
cam.type = 'ORTHO'
cam.ortho_scale = span_x
co = bpy.data.objects.new('cam', cam)
sc.collection.objects.link(co)
co.location = (cx, cy + 2.5 + 0.0, 80.0)
sc.camera = co
sc.render.filepath = OUT_PNG
bpy.ops.render.render(write_still=True)
json.dump({'name': name, 'footprint': FP, 'min_edge_m': round(mind, 2), 'min_at': mind_at, 'bay_side_min_m': round(mind_bay, 2), 'squares_lt_1.5': len(bad15) + len(bad10), 'squares_lt_1.0': len(bad10),
           'widest_level_z': best}, open(os.path.splitext(OUT_PNG)[0] + '.json', 'w'), indent=1)
print('saved', OUT_PNG)

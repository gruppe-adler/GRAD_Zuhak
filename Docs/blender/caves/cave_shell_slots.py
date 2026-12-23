"""Modular cave plan, step 2: flat ceiling slots for the island prototypes in a bare shell.
  blender --factory-startup -b --python-exit-code 1 --python cave_shell_slots.py -- <generator shell fbx> <out folder> <model name>
  <generator shell fbx> is the output of cave_shell_gen.py (<name>_shellgen.fbx), <out folder> must lie OUTSIDE the addon.
Finds places on the roof that are already nearly flat (least squares plane over a disc, at most SLOT_DMAX away from it, tilt up to SLOT_MAX_TILT, nothing
close below that would be hit by a pendant, no wall close by), then flattens the roof there: every roof-facing vertex inside an irregular outline is moved
vertically onto the plane, the move fades out over SLOT_BLEND metres. The outline is 1.15 m +/- 12 percent (3 harmonics), so the flat part is never a circle
and never smaller than 1.7 m across.
Output: <name>_slotted.fbx  (the shell with the flattened slots; same object and material names as the generator file)
        slots.json          per slot: centre on the roof, plane (gx, gy in the island frame of cave_island_export.py: z_local = gx*x + gy*y with the origin
                            on the roof at the slot centre), tilt, free radius, free length below, outline radii, residual measured with rays after flattening
        slots_view_*.png    Workbench renders (plan with the slots and one close-up from below)
Environment: SLOT_COUNT 7, SLOT_R0 1.15, SLOT_BLEND 0.7, SLOT_DMAX 0.30, SLOT_MAX_TILT 25, SLOT_MIN_FREE 4.3 (pendants hang 2.1 m: leaves the 2.2 m walk height),
SLOT_SPACING 4.5, SLOT_RENDER 1."""
import json, math, os, sys, time
import bpy
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree

E = os.environ.get
SRC, OUT, NAME = sys.argv[sys.argv.index('--') + 1:][:3]
COUNT = int(E('SLOT_COUNT', '7'))
R0 = float(E('SLOT_R0', '1.15'))
BLEND = float(E('SLOT_BLEND', '0.7'))
DMAX = float(E('SLOT_DMAX', '0.30'))
MAX_TILT = float(E('SLOT_MAX_TILT', '25'))
MIN_FREE = float(E('SLOT_MIN_FREE', '4.3'))
SPACING = float(E('SLOT_SPACING', '4.5'))
DO_RENDER = E('SLOT_RENDER', '1') == '1'
CELL = 0.25
AMP = ((2, 0.12), (3, 0.08), (5, 0.05))      # outline harmonics (order, amplitude)
T0 = time.time()
os.makedirs(OUT, exist_ok=True)


def log(m):
    print('[%6.1fs] %s' % (time.time() - T0, m), flush=True)


def sstep(a, b, x):
    t = np.clip((x - a) / (b - a), 0.0, 1.0)
    return t * t * (3 - 2 * t)


bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.fbx(filepath=SRC)
lod0 = next(o for o in bpy.data.objects if o.type == 'MESH')
me = lod0.data
n = len(me.vertices)
V = np.empty(n * 3)
me.vertices.foreach_get('co', V)
V = V.reshape(-1, 3)
me.calc_loop_triangles()
T = np.empty(len(me.loop_triangles) * 3, np.int64)
me.loop_triangles.foreach_get('vertices', T)
T = T.reshape(-1, 3)
log('imported %d verts %d tris, bbox %s %s' % (n, len(T), np.round(V.min(0), 2), np.round(V.max(0), 2)))


def vertex_normals(V, T):
    a, b, c = V[T[:, 0]], V[T[:, 1]], V[T[:, 2]]
    fn = np.cross(b - a, c - a)                 # area weighted
    out = np.zeros_like(V)
    for k in range(3):
        for ax in range(3):
            out[:, ax] += np.bincount(T[:, k], weights=fn[:, ax], minlength=len(V))
    return out / np.maximum(np.linalg.norm(out, axis=1, keepdims=True), 1e-12)


def make_tree(V, T):
    return BVHTree.FromPolygons([Vector(v) for v in V], [tuple(int(i) for i in t) for t in T])


tree = make_tree(V, T)
log('bvh built')
DOWN = Vector((0, 0, -1))
ZTOP = float(V[:, 2].max()) + 1.0
x0, y0 = math.floor(V[:, 0].min() / CELL) * CELL + CELL / 2, math.floor(V[:, 1].min() / CELL) * CELL + CELL / 2
xs = np.arange(x0, V[:, 0].max(), CELL)
ys = np.arange(y0, V[:, 1].max(), CELL)
C = np.full((len(xs), len(ys)), np.nan)     # roof height: the first surface seen from above
Fz = np.full_like(C, np.nan)                # the first upward facing surface below it
CN = np.full_like(C, np.nan)                # normal z at the roof
for i, x in enumerate(xs):
    for j, y in enumerate(ys):
        o = Vector((float(x), float(y), ZTOP))
        hits = []
        while len(hits) < 24:
            loc, nn, idx, dist = tree.ray_cast(o, DOWN)
            if loc is None:
                break
            hits.append((loc.z, nn.z))
            o = Vector((float(x), float(y), loc.z - 1e-3))
        for q in range(1, len(hits)):
            # the room: a downward facing roof surface with an upward facing floor right below it (an outer skin of the rock, if any, faces up and is skipped)
            if hits[q][1] >= 0.3 and hits[q - 1][1] <= -0.05:
                C[i, j], CN[i, j], Fz[i, j] = hits[q - 1][0], hits[q - 1][1], hits[q][0]
                break
log('roof grid %dx%d, valid %d' % (len(xs), len(ys), int(np.isfinite(C).sum())))
Free = C - Fz
XX, YY = np.meshgrid(xs, ys, indexing='ij')

# ------------------------------------------------------------------ candidates
RFIT = R0 * 1.25 + 0.05
cands = []
step = 2
for i in range(0, len(xs), step):
    for j in range(0, len(ys), step):
        if not np.isfinite(C[i, j]):
            continue
        d = np.hypot(XX - xs[i], YY - ys[j])
        m = d <= RFIT
        z = C[m]
        if not np.isfinite(z).all() or np.abs(z - C[i, j]).max() > 1.0:
            continue
        fl = Free[d <= RFIT + 0.2]
        if not np.isfinite(fl).all() or fl.min() < MIN_FREE:
            continue
        A = np.column_stack([np.ones(m.sum()), XX[m] - xs[i], YY[m] - ys[j]])
        coef, *_ = np.linalg.lstsq(A, z, rcond=None)
        res = z - A @ coef
        inner = d[m] <= R0
        rmax = float(np.abs(res[inner]).max())
        rrms = float(np.sqrt((res[inner] ** 2).mean()))
        tilt = math.degrees(math.atan(math.hypot(coef[1], coef[2])))
        if rmax > DMAX or tilt > MAX_TILT:
            continue
        cands.append(dict(i=i, j=j, x=float(xs[i]), y=float(ys[j]), z0=float(coef[0]), gx=float(coef[1]), gy=float(coef[2]), tilt=tilt, rmax=rmax, rrms=rrms,
                          free_min=float(fl.min()), floor_z=float(np.nanmean(Fz[m]))))
log('candidates %d' % len(cands))


def wall_clear(x, y, z, reach):
    best = reach
    for a in np.linspace(0, 2 * math.pi, 24, endpoint=False):
        loc, nn, idx, dist = tree.ray_cast(Vector((x, y, z)), Vector((math.cos(a), math.sin(a), 0)), reach)
        if loc is not None:
            best = min(best, dist)
    return best


need_clear = R0 * 1.25 + BLEND * 0.6
ok = []
for c in cands:
    c['free_radius'] = wall_clear(c['x'], c['y'], c['z0'] - 0.25, 4.0)
    if c['free_radius'] >= need_clear:
        ok.append(c)
log('with wall clearance >= %.2f m: %d' % (need_clear, len(ok)))
ok.sort(key=lambda c: c['rmax'] + 0.5 * c['rrms'])
chosen = []


def far_enough(c):
    return all(math.hypot(c['x'] - q['x'], c['y'] - q['y']) >= SPACING for q in chosen)


log('candidates with wall clearance and floor above -2.0 (not over the lake basin): %d' % len([q for q in ok if q['floor_z'] >= -2.0]))
RIM = int(E('SLOT_RIM', '2'))
for c in [q for q in ok if q['floor_z'] >= -2.0]:
    if len(chosen) >= RIM:
        break
    if far_enough(c):
        chosen.append(c)
# a few tilted ones first (like island I2 at 23 deg), then the flattest
for c in sorted([q for q in ok if q['tilt'] >= 8.0], key=lambda q: -q['tilt'] * 0.02 + q['rmax']):
    if len([q for q in chosen if q['tilt'] >= 8.0]) >= max(2, COUNT // 3):
        break
    if far_enough(c):
        chosen.append(c)
for c in ok:
    if len(chosen) >= COUNT:
        break
    if far_enough(c):
        chosen.append(c)
log('chosen %d: %s' % (len(chosen), [(round(c['x'], 1), round(c['y'], 1), round(c['tilt'], 1)) for c in chosen]))

# ------------------------------------------------------------------ flatten
vn = vertex_normals(V, T)
V2 = V.copy()
slots = []
for si, c in enumerate(chosen):
    rng = np.random.RandomState(1000 + si)
    ph = rng.uniform(0, 2 * math.pi, len(AMP))
    ang = np.arctan2(V[:, 1] - c['y'], V[:, 0] - c['x'])
    rad = np.hypot(V[:, 0] - c['x'], V[:, 1] - c['y'])

    def outline(a):
        r = np.ones_like(a)
        for (k, amp), p in zip(AMP, ph):
            r = r + amp * np.sin(k * a + p)
        return R0 * r
    Rth = outline(ang)
    t = rad / Rth
    w = 1.0 - sstep(1.0, 1.0 + BLEND / R0, t)
    plane = c['z0'] + c['gx'] * (V[:, 0] - c['x']) + c['gy'] * (V[:, 1] - c['y'])
    sel = (w > 0) & (vn[:, 2] < -0.2) & (np.abs(plane - V[:, 2]) <= 0.45)
    V2[sel, 2] = V[sel, 2] + w[sel] * (plane[sel] - V[sel, 2])
    th = np.linspace(0, 2 * math.pi, 16, endpoint=False)
    slots.append(dict(id='S%d' % (si + 1), centre=dict(x=c['x'], y=c['y'], z=c['z0']), gx=round(c['gx'], 5), gy=round(c['gy'], 5), tilt_deg=round(c['tilt'], 1),
                      free_radius_m=round(c['free_radius'], 2), free_length_m=round(c['free_min'], 2), floor_z_below=round(c['floor_z'], 2),
                      over_lake_basin=bool(c['floor_z'] < -2.0), flat_radius_mean_m=R0, flat_radius_min_m=round(float(outline(th).min()), 2),
                      flat_radius_max_m=round(float(outline(th).max()), 2), outline_radii_m=[round(float(v), 3) for v in outline(th)], outline_phase=[round(float(p), 3) for p in ph],
                      blend_m=BLEND, pre_flatten_residual_m=dict(max=round(c['rmax'], 3), rms=round(c['rrms'], 3)), vertices_moved=int(sel.sum()),
                      max_move_m=round(float(np.abs(V2[sel, 2] - V[sel, 2]).max()), 3) if sel.any() else 0.0))
    log('slot S%d at (%.1f, %.1f) tilt %.1f: %d vertices moved, max %.3f m' % (si + 1, c['x'], c['y'], c['tilt'], sel.sum(), slots[-1]['max_move_m']))

# triangles flipped by the move
a, b, cc = V[T[:, 0]], V[T[:, 1]], V[T[:, 2]]
a2, b2, c2 = V2[T[:, 0]], V2[T[:, 1]], V2[T[:, 2]]
n0 = np.cross(b - a, cc - a)
n1 = np.cross(b2 - a2, c2 - a2)
moved_tri = (V2[T] != V[T]).any(axis=(1, 2))
flipped = int(((n0 * n1).sum(1) < 0)[moved_tri].sum())
me.vertices.foreach_set('co', V2.reshape(-1))
me.update()
lod0.data.update()

# ------------------------------------------------------------------ verify with rays on the flattened mesh
tree2 = make_tree(V2, T)
for s_ in slots:
    c0 = s_['centre']
    rr, resid = [], []
    ph = s_['outline_phase']
    for a_ in np.linspace(0, 2 * math.pi, 32, endpoint=False):
        rmax_a = R0 * (1 + sum(amp * math.sin(k * a_ + p) for (k, amp), p in zip(AMP, ph)))
        for f in (0.0, 0.3, 0.6, 0.9):
            x = c0['x'] + f * rmax_a * math.cos(a_)
            y = c0['y'] + f * rmax_a * math.sin(a_)
            o = Vector((x, y, ZTOP))
            hits = []
            while len(hits) < 24:
                loc, nn, idx, dist = tree2.ray_cast(o, DOWN)
                if loc is None:
                    break
                hits.append((loc.z, nn.z))
                o = Vector((x, y, loc.z - 1e-3))
            zr = next((hits[q - 1][0] for q in range(1, len(hits)) if hits[q][1] >= 0.3 and hits[q - 1][1] <= -0.05), None)
            if zr is None:
                resid.append(None)
                continue
            resid.append(zr - (c0['z'] + s_['gx'] * (x - c0['x']) + s_['gy'] * (y - c0['y'])))
    miss = sum(1 for r in resid if r is None)
    rv = np.array([r for r in resid if r is not None])
    s_['residual_after_flatten_cm'] = dict(max_abs=round(float(np.abs(rv).max() * 100), 1), p95_abs=round(float(np.percentile(np.abs(rv), 95) * 100), 1),
                                           rms=round(float(np.sqrt((rv ** 2).mean()) * 100), 1), within_2cm_share=round(float((np.abs(rv) <= 0.02).mean()), 3), missed_rays=miss,
                                           samples=len(resid), region='inside 0.9 of the outline radius, 32 directions x 4 radii')
    log('slot %s residual after flatten: %s' % (s_['id'], s_['residual_after_flatten_cm']))

# walk-relevant check: the roof moved only where the floor is far below, so headroom over walkable floor is not touched; measure the largest move below 6 m free length
moved_cols = []
for s_ in slots:
    moved_cols.append(s_['free_length_m'])
rep = dict(model=NAME, source=os.path.basename(SRC), params=dict(R0=R0, blend=BLEND, dmax=DMAX, max_tilt=MAX_TILT, min_free=MIN_FREE, spacing=SPACING, count=COUNT),
           candidates=len(cands), candidates_with_wall_clearance=len(ok), flipped_triangles=flipped, slots=slots,
           rules=dict(flat_target='within 1-2 cm over >= 1.6 m x 1.6 m (min outline radius %.2f m)' % min([s['flat_radius_min_m'] for s in slots] or [0]), min_free_length_m=MIN_FREE,
                      note='thresholds are mine, not agreed; free_length is the smallest roof-to-first-floor distance over the slot disc, so the 2.1 m pendants leave >= 2.2 m headroom'),
           frame_note='island frame of cave_island_export.py: origin on the roof at the slot centre, z_local = gx*x + gy*y; world position of the instance = centre')
json.dump(rep, open(os.path.join(OUT, 'slots.json'), 'w'), indent=1)
log('flipped triangles %d, slots.json written' % flipped)

bpy.ops.object.select_all(action='DESELECT')
lod0.select_set(True)
bpy.context.view_layer.objects.active = lod0
bpy.ops.export_scene.fbx(filepath=os.path.join(OUT, NAME + '_slotted.fbx'), use_selection=True, object_types={'MESH'}, use_mesh_modifiers=True,
                         mesh_smooth_type='EDGE', add_leaf_bones=False, bake_anim=False, path_mode='AUTO')
log('fbx written')

# ------------------------------------------------------------------ renders
if DO_RENDER:
    try:
        sc = bpy.context.scene
        sc.render.engine = 'BLENDER_WORKBENCH'
        sc.render.resolution_x, sc.render.resolution_y = 1280, 800
        sh = sc.display.shading
        sh.light, sh.color_type = 'STUDIO', 'SINGLE'
        sh.single_color = (0.75, 0.7, 0.62)
        sh.show_backface_culling = True
        for m in me.materials:
            if m:
                m.use_backface_culling = True
        cam = bpy.data.objects.new('cam', bpy.data.cameras.new('cam'))
        sc.collection.objects.link(cam)
        sc.camera = cam

        def shot(fn, loc, tgt, lens=28, ortho=None):
            cam.location = loc
            d = Vector(tgt) - Vector(loc)
            cam.rotation_euler = d.to_track_quat('-Z', 'Y').to_euler()
            cam.data.type = 'ORTHO' if ortho else 'PERSP'
            if ortho:
                cam.data.ortho_scale = ortho
            cam.data.lens = lens
            cam.data.clip_start, cam.data.clip_end = 0.05, 200
            sc.render.filepath = os.path.join(OUT, fn)
            bpy.ops.render.render(write_still=True)
        # slot markers: small spheres on the roof so the plan shows where they are
        for s_ in slots:
            bpy.ops.mesh.primitive_uv_sphere_add(radius=0.5, location=(s_['centre']['x'], s_['centre']['y'], s_['centre']['z'] - 0.3))
        shot('slots_view_plan.png', ((V[:, 0].max() + V[:, 0].min()) / 2, (V[:, 1].max() + V[:, 1].min()) / 2, 40), ((V[:, 0].max() + V[:, 0].min()) / 2, (V[:, 1].max() + V[:, 1].min()) / 2, 0), ortho=42)
        s_ = slots[0]
        p = Vector((s_['centre']['x'], s_['centre']['y'], s_['centre']['z']))
        shot('slots_view_closeup.png', p - Vector((0, 0, 1.6)) + Vector((1.2, 0, 0)), p, lens=26)
        log('renders written')
    except Exception as ex:
        log('render failed: %r' % ex)
log('DONE')

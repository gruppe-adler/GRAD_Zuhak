"""W2_overrides: exec'd by W2_v5.py (after the v4/v5 helpers exist, before the build) to turn the generator into one wave-2 asset.
Select with the environment variable W2_ASSET (key in W2_assets.ASSETS).  Built on the same idea as the NR_overrides of the new-rooms
agent (shape = signed distance function, shell = offset surface, openings cut as in build_room), re-written for the W2 shape engine.

PARAMETERS (all in W2_assets.py; everything random is seeded, the same numbers give the same cave)
  grid   sdf sample spacing (m) for the marching-tetrahedra surface;  voxel  remesh voxel of the void and the outer shell (m)
  vox5   v5 merge voxel (m);  budget  triangles of the merged surface;  coll  collider triangles;  fill  small fill formations (before rejects)
  excl   no formations closer than this to a wall (m);  rho_scale  wall distance that counts as 'room centre' for the floor shaping
  crawl_mask  1: roughening is scaled down where the headroom is low (keeps the clearance);  min_clear  the clearance the route must keep
"""
import os as _os
import sys as _sys
_sys.path.insert(0, _HERE5)
import numpy as np
import W2_helpers as WH
import W2_engine as WE
import W2_assets as WA

ASSET_KEY = os.environ['W2_ASSET']
shape, _prm = WA.build(ASSET_KEY)
NAME = shape.name
_base_p = dict(VARIANTS['A'])
_base_p.update(COMMON)
_base_p.update(_prm)
P.clear()
P.update(_base_p)
P['name'] = NAME
P['asset'] = NAME
P['openings'] = [(o['side'], o['along']) for o in shape.openings]
P['_off'] = Vector((random.Random(P['seed']).uniform(-90, 90), random.Random(P['seed'] + 1).uniform(-90, 90), random.Random(P['seed'] + 2).uniform(-90, 90)))
P['_shape'] = shape
P['nr_skip_traverse'] = True
P['nr_nobasinz'] = True
VOX, BUDGET = P['vox5'], P['budget']
COLL_TARGET = P['coll']
HOLE_GROW = VOX * 0.5
FILL_CEIL = P['fill']
FLOOR_EDGE, CEIL_EDGE, WALL_EDGE, GOUR_EDGE = [float(os.environ.get(k, d)) for k, d in
                                               (('CAVE_FLOOR_EDGE', '0.10'), ('CAVE_CEIL_EDGE', '0.12'), ('CAVE_WALL_EDGE', '0.20'), ('CAVE_GOUR_EDGE', '0.07'))]
RENDER = False


# ---------------------------------------------------------------------------------------------------------------------
# fast 2D lookups (bilinear), so per-vertex fields cost microseconds

class Grid2D:
    def __init__(self, fn, x0, x1, y0, y1, h):
        self.x0, self.y0, self.h = x0, y0, h
        xs = np.arange(x0, x1 + h, h, dtype=np.float32)
        ys = np.arange(y0, y1 + h, h, dtype=np.float32)
        X, Y = np.meshgrid(xs, ys, indexing='ij')
        self.a = fn(X, Y).astype(np.float64)
        self.nx, self.ny = self.a.shape

    def get(self, x, y):
        u = (x - self.x0) / self.h
        v = (y - self.y0) / self.h
        i = min(max(int(math.floor(u)), 0), self.nx - 2)
        j = min(max(int(math.floor(v)), 0), self.ny - 2)
        fu, fv = min(max(u - i, 0.0), 1.0), min(max(v - j, 0.0), 1.0)
        a = self.a
        return (a[i, j] * (1 - fu) * (1 - fv) + a[i + 1, j] * fu * (1 - fv) + a[i, j + 1] * (1 - fu) * fv + a[i + 1, j + 1] * fu * fv)

    def getv(self, X, Y):
        u = (np.asarray(X) - self.x0) / self.h
        v = (np.asarray(Y) - self.y0) / self.h
        i = np.clip(np.floor(u).astype(int), 0, self.nx - 2)
        j = np.clip(np.floor(v).astype(int), 0, self.ny - 2)
        fu, fv = np.clip(u - i, 0, 1), np.clip(v - j, 0, 1)
        a = self.a
        return a[i, j] * (1 - fu) * (1 - fv) + a[i + 1, j] * fu * (1 - fv) + a[i, j + 1] * (1 - fu) * fv + a[i + 1, j + 1] * fu * fv


_lo, _hi = shape.bounds()
FG = Grid2D(shape.floor2d, _lo[0], _hi[0], _lo[1], _hi[1], 0.1)
WDG = Grid2D(shape.W2, _lo[0], _hi[0], _lo[1], _hi[1], 0.1)
HDG = Grid2D(shape.head2d, _lo[0], _hi[0], _lo[1], _hi[1], 0.1)
FLOORZ = FG.get
FLOORV = FG.getv
RHO = lambda x, y: min(1.2, max(0.0, 1.0 - WDG.get(x, y) / P['rho_scale']))
EXCLUDE = (lambda x, y: WDG.get(x, y) < P['excl'] or shape.exclude2d(x, y)) if hasattr(shape, 'exclude2d') else (lambda x, y: WDG.get(x, y) < P['excl'])


def _dug_zone(c):
    if not shape.dug:
        return False
    d = shape.dug_sd(np.array([c.x]), np.array([c.y]), np.array([c.z]))
    return bool(d[0] > -0.45)


def WMASK(c):
    """scale of the wall/ceiling/floor roughening: smaller where the headroom is low (the crawl clearance must hold) and in a dug tube"""
    m = 1.0
    if P.get('crawl_mask'):
        h = HDG.get(c.x, c.y)
        m = 0.30 + 0.70 * smooth(clamp01((h - 1.7) / 0.9))
        zr = (c.z - FG.get(c.x, c.y)) / max(h, 0.3)                 # the middle of the walls may be rough (the clearance is floor to roof)
        mid = smooth(clamp01((zr - 0.18) / 0.15)) * smooth(clamp01((0.68 - zr) / 0.15))
        m = max(m, 0.85 * mid)
    if shape.dug:
        d = shape.dug_sd(np.array([c.x]), np.array([c.y]), np.array([c.z]))
        if d[0] > -0.35 and d[0] < 0.35:
            m = min(m, 0.22)
    return m


# routes: formations keep clear of them (path_dist), the walkable width is the half width
_RT = [(pts, shape.route_hw.get(k, 1.2)) for k, r in shape.routes.items() for pts in [r['pts']]]


def _pdist(x, y, pts):
    best = 1e9
    for i in range(len(pts) - 1):
        ax, ay = pts[i]
        bx, by = pts[i + 1]
        dx, dy = bx - ax, by - ay
        l2 = dx * dx + dy * dy
        t = max(0.0, min(1.0, ((x - ax) * dx + (y - ay) * dy) / l2)) if l2 > 0 else 0.0
        best = min(best, math.hypot(x - ax - t * dx, y - ay - t * dy))
    return best


def path_dist(x, y):
    if not _RT:
        return 9.0
    return min(max(0.0, _pdist(x, y, pts) - max(0.0, hw - 1.0)) for pts, hw in _RT)


def plan_pools(P, V2):
    P['_basins'] = []


def plan_gours(P):
    gs = []
    for g in shape.gours:
        gs.append(dict(g))
    P['_gours'] = gs


# ---------------------------------------------------------------------------------------------------------------------
# the shell: air from the sdf, rind from the offset sdf, openings cut as in build_room

def op_frame(op):
    """(out, lat, A) of an opening: the axis line is A + out * t. Default: the side's axis, A = lat * along. A free socket (op has 'yaw', lake_odd):
    out turned by yaw degrees (counter-clockwise from above) off the side's axis, the line passes through the mouth point op['xy']"""
    out, lat = SIDE[op['side']]
    if op.get('yaw') is None:
        return out, lat, lat * op['along']
    a = math.radians(op['yaw'])
    ca, sa = math.cos(a), math.sin(a)
    out = Vector((out.x * ca - out.y * sa, out.x * sa + out.y * ca, 0.0))
    lat = Vector((lat.x * ca - lat.y * sa, lat.x * sa + lat.y * ca, 0.0))
    m = Vector((op['xy'][0], op['xy'][1], 0.0))
    return out, lat, m - out * m.dot(out)


def probe_opening_w2(tree, side, along, dz, pf, op=None):
    out, lat = SIDE[side]
    A = lat * along
    if op is not None and op.get('yaw') is not None:
        out, lat, A = op_frame(op)
        pf = Vector((op['xy'][0], op['xy'][1], 0.0)).dot(out) - op['back']          # start the rays `back` metres inside the mouth point
    dists = []
    for dx in (-0.7, 0.0, 0.7):
        for z in (0.25, 1.0, 1.9):
            o = (A + lat * dx + out * pf) if (op is not None and op.get('yaw') is not None) else (lat * (along + dx) + out * pf)
            o = o + Vector((0, 0, z + dz))
            hit = tree.ray_cast(o, out)
            if hit[0] is not None:
                dists.append(hit[3] + pf)
    return min(dists), max(dists)


def build_room(P):
    t0 = time.time()
    sh = P['_shape']
    piece = Piece(P['name'])
    piece.frames = False
    lo, hi = sh.bounds()
    h = P['grid']
    S, org = WH.eval_grid(sh.sdf, lo, hi, h)
    Ssh = sh.shell_sdf(S, h)
    # The outer (rind) surface must be CLOSED inside the grid: if it reaches a grid face the marching surface is open there, the voxel remesh of an open
    # mesh comes out with volume 0 and the shell is only the void surface (Bubble, Travertine, Cleft 2026-12-20). Grow the grid on every touched face.
    if os.environ.get('SHELL_GRID_GROW', '1') == '1':
        lo, hi = list(lo), list(hi)
        for _it in range(6):
            lim = 0.35
            faces = [(0, 0, -1), (0, 1, 1), (1, 0, -1), (1, 1, 1), (2, 0, -1), (2, 1, 1)]      # (axis, low/high end, direction)
            grow = []
            for ax, hiend, sg in faces:
                sl = [slice(None)] * 3
                sl[ax] = -1 if hiend else 0
                if float(Ssh[tuple(sl)].min()) < lim:
                    grow.append((ax, hiend))
            if not grow:
                break
            for ax, hiend in grow:
                if hiend:
                    hi[ax] += 1.6
                else:
                    lo[ax] -= 1.6
            print('outer rind touches the grid on %s: grid grown 1.6 m (pass %d)' % (['xyz'[a] + ('+' if e else '-') for a, e in grow], _it + 1), flush=True)
            S, org = WH.eval_grid(sh.sdf, tuple(lo), tuple(hi), h)
            Ssh = sh.shell_sdf(S, h)
    vv, tv = WH.mt_surface(S, org, h, 0.0)
    vo, to_ = WH.mt_surface(Ssh, org, h, 0.0)
    P['_sdf'] = (S, org, h)
    print('sdf grid %s: void mesh %d tris, outer mesh %d tris (%.1f s)' % (S.shape, len(tv), len(to_), time.time() - t0))
    bm_v = WH.to_bmesh(vv, tv)
    bm_o = WH.to_bmesh(vo, to_)
    bmesh.ops.recalc_face_normals(bm_v, faces=bm_v.faces[:])
    bmesh.ops.recalc_face_normals(bm_o, faces=bm_o.faces[:])
    V2 = remesh(bm_v, P['voxel'])
    S_out = remesh(bm_o, P['voxel'])
    bm_v.free()
    bm_o.free()
    print('remeshed: void %d faces (vol %.0f), outer %d faces (vol %.0f) (%.1f s)' % (len(V2.faces), V2.calc_volume(), len(S_out.faces), S_out.calc_volume(), time.time() - t0))
    tree = BVHTree.FromBMesh(V2)
    ob_s = to_object(S_out, P['name'] + '_tmp_outer')
    ob_v = to_object(V2.copy(), P['name'] + '_tmp_void')
    cutters = [ob_v]
    collar = bmesh.new()
    stubs, opens = [], []
    for op in sh.openings:
        side, along, dz = op['side'], op['along'], op['dz']
        out, lat, A_ = op_frame(op)                      # default: A_ = lat * along, so everything below is unchanged for the axis-aligned sockets
        far = max(v.co.dot(out) for v in ob_s.data.vertices)
        wmin, wmax = probe_opening_w2(tree, side, along, dz, op['pf'], op)
        base = A_ + out * wmin
        base.z = dz
        start = A_ + out * (wmax + 0.55)
        end = A_ + out * max(far + 0.35, wmax + 1.4)
        start.z = dz
        end.z = dz
        hole = bmesh.new()
        hole_end = A_ + out * (wmax + 2.2)
        hole_end.z = dz
        dug_op = op.get('dug', False)
        outlet_op = op.get('outlet', False)
        if outlet_op:
            # Oversized organic outlet: no kit-ring shape, no 90-deg corners
            # Cap height gently if a small room's local ceiling is lower than 3.6 m
            local_h = op.get('local_head_m', 3.6)
            h_scale = min(1.0, max(0.72, (local_h - 0.15) / 3.60))
            prof = [(px, pz * h_scale) for (px, pz) in WE.CAVE_OUTLET]
            prism(hole, [(base - out * 0.6, out), (hole_end, out)], offset(prof, 0.001))
            cutters.append(to_object(hole, P['name'] + '_tmp_hole'))
            if not WE.BAY:               # the old straight collar tube thickened the wall round the hole; with the funnel bay (SHELL_BAY=1) the shell rind does that and a leftover collar shows as thin vertical slabs at the bay rim
                prism(collar, [(base - out * 0.6, out), (start + out * 0.25, out)], offset(prof, SHELL - 0.05))
            stubs.append((start, start + out * 0.45, out, 'outlet', prof))
            opens.append(dict(side=side, base=base, out=out, lat=lat, wmin=wmin, wmax=wmax, end=start + out * 0.45, dz=dz, outlet=True))
            up = tree.ray_cast(base - out * 0.3 + Vector((0, 0, 0.3)), Vector((0, 0, 1)))
            print('outlet %s yaw %.1f az %.1f (off90 %.1f) dz %.2f: wall %.2f..%.2f, h_scale %.2f, headroom %.2f' % (
                side, op.get('yaw', 0.0), op.get('azimuth_deg', 0.0), op.get('dist_from_cardinal_deg', 0.0),
                dz, wmin, wmax, h_scale, (up[0].z - dz) if up[0] is not None else -999.0))
            # Headroom guard (added 2026-12-20 after Travertine outlet 4: yaw 15.3 deg, wall -0.10..6.06, the up-ray never hit the
            # void mesh and the shipped shell was deformed on that side). Fail the build loudly instead of shipping a broken shell.
            # SHELL_HEADROOM_GUARD=0 disables (e.g. to reproduce the old behaviour on purpose).
            if _os.environ.get('SHELL_HEADROOM_GUARD', '1') != '0':
                if up[0] is None:
                    raise RuntimeError('HEADROOM DEFECT at outlet idx %s (side %s, az %.1f, yaw %.1f, wall %.2f..%.2f): '
                                       'the up-ray from the outlet floor never hits the void mesh (no ceiling over the funnel)' % (
                                           op.get('outlet_index'), side, op.get('azimuth_deg', 0.0), op.get('yaw', 0.0), wmin, wmax))
                # The rim ceiling itself may dip below the socket (the outlet prism ~3.6 m tall carves that open), so the
                # height rule checks where the room takes over from the throat: 1.0 m inside the rim (base is at the lowest
                # rim point, prism mouth reaches base - out*0.6) the void must still give >= 2.0 m over the socket floor.
                # (2026-12-20, after two Lake regen iterations: a rim dip gave a false positive, and a ray placed past
                # hole_end lands outside the rim in rock and never hits. This spot mirrors the planner's 0.9 m probe.)
                # Local-floor measurement (2026-12-20, after the Collapse gen3/gen4 false positives): the old ray started
                # at a fixed dz+0.30 m and hit the UNDERSIDE of a raised mouth bank (Collapse's boulder cone: mesh floor
                # 0.77-1.02 m at the ray-2 spot while the void above is 8-10 m tall; SDF positive = rock below, air above).
                # A bank inside the prism footprint is carved away, so it is NOT a defect. Find the void floor at the
                # ray-2 column first (SDF scan up from dz, air = sdf < -0.05), then measure the ceiling over THAT floor.
                # A floor more than 1.5 m above the socket still fails: the mouth would open into a bank wall.
                p2 = base - out * 1.0
                f2 = None
                for zk in range(0, 76):
                    zq = dz + zk * 0.1
                    if float(sh.sdf(np.array([[p2.x]]), np.array([[p2.y]]), np.array([[zq]]))) < -0.05:
                        f2 = zq
                        break
                up2 = tree.ray_cast(p2 + Vector((0, 0, (f2 - dz) + 0.3)) if f2 is not None else p2 + Vector((0, 0, 0.3)), Vector((0, 0, 1)))
                if f2 is None or f2 > dz + 1.5 or up2[0] is None or (up2[0].z - f2) < 2.0:
                    raise RuntimeError('HEADROOM DEFECT at outlet idx %s (side %s, az %.1f, yaw %.1f): throat-exit headroom %.2f m over local floor %s m (rim %.2f m, wall %.2f..%.2f)' % (
                        op.get('outlet_index'), side, op.get('azimuth_deg', 0.0), op.get('yaw', 0.0),
                        (up2[0].z - f2) if (up2[0] is not None and f2 is not None) else -999.0,
                        ('%.2f above socket' % (f2 - dz)) if f2 is not None else 'none (no void at the column)',
                        (up[0].z - dz) if up[0] is not None else -999.0, wmin, wmax))
            continue
        prof = WE.RING_S if dug_op else INNER           # a dug opening has the NEW TT dug kit's ring (1.6 x 2.2, fillet 0.3, no timber)
        if dug_op:
            _prism_base(hole, [(base - out * 0.3, out), (hole_end, out)], offset(prof, 0.001 + HOLE_GROW))
        else:
            prism(hole, [(base - out * 0.3, out), (hole_end, out)], offset(INNER, 0.001))
        cutters.append(to_object(hole, P['name'] + '_tmp_hole'))
        prism(collar, [(base - out * 0.3, out), (start + out * 0.3, out)], offset(offset(prof, SHELL), -0.05) if dug_op else offset(OUTER, -0.05))
        stubs.append((start, end, out, dug_op, None))
        opens.append(dict(side=side, base=base, out=out, lat=lat, wmin=wmin, wmax=wmax, end=end, dz=dz))
        up = tree.ray_cast(base - out * 0.3 + Vector((0, 0, 0.3)), Vector((0, 0, 1)))
        print('opening %s along %.1f dz %.2f: wall at %.2f..%.2f, stub %.2f..%.2f, headroom %.2f' % (side, along, dz, wmin, wmax, wmax + 0.55, far + 0.35, up[3] if up[0] is not None else -1))
    ob_collar = to_object(collar, P['name'] + '_tmp_collar')
    m = ob_s.modifiers.new('collar', 'BOOLEAN')
    m.operation = 'UNION'
    m.solver = 'EXACT'
    m.object = ob_collar
    sky = getattr(sh, 'sky_shaft', None)
    if sky is not None:
        sx, sy, sr = sky['x'], sky['y'], sky['r']
        z_top = sky['z_top']
        br, bh, sd = sky['berm_r'], sky['berm_h'], sky['skirt_drop']
        # Camouflage terrain berm + skirt around the upper shaft exit to cover terrain holes (thick 70cm+ rim, 96 segs)
        bm_b = bmesh.new()
        n_seg = 96
        radii = [sr * 0.50, sr + 0.05, sr + 0.35, sr + 0.75, sr + 1.25, sr + 2.00, br]
        z_top_ring = [z_top + bh * 0.85, z_top + bh * 0.96, z_top + bh, z_top + bh * 0.88, z_top + bh * 0.45, z_top - sd * 0.25, z_top - sd]
        z_bot_ring = [z_top - 1.30, z_top - 1.30, z_top - 1.30, z_top - 1.30, z_top - 1.30, z_top - sd - 0.50, z_top - sd - 0.80]
        top_rings, bot_rings = [], []
        for ri, (rr, zt, zb) in enumerate(zip(radii, z_top_ring, z_bot_ring)):
            tr, br_v = [], []
            for k in range(n_seg):
                ang = 2.0 * math.pi * k / n_seg
                wob = 1.0 + (0.07 * math.sin(ang * 3 + 0.7) + 0.04 * math.cos(ang * 5 - 1.1)) * (ri / (len(radii) - 1))
                px, py = sx + rr * wob * math.cos(ang), sy + rr * wob * math.sin(ang)
                dz_n = (0.05 * math.sin(ang * 3 + ri) + 0.03 * math.cos(ang * 5)) if ri >= 2 else 0.0
                tr.append(bm_b.verts.new((px, py, zt + dz_n)))
                br_v.append(bm_b.verts.new((px, py, zb)))
            top_rings.append(tr)
            bot_rings.append(br_v)
        for ri in range(len(radii) - 1):
            for k in range(n_seg):
                k2 = (k + 1) % n_seg
                bm_b.faces.new((top_rings[ri][k], top_rings[ri + 1][k], top_rings[ri + 1][k2], top_rings[ri][k2]))
                bm_b.faces.new((bot_rings[ri][k2], bot_rings[ri + 1][k2], bot_rings[ri + 1][k], bot_rings[ri][k]))
        for k in range(n_seg):
            k2 = (k + 1) % n_seg
            bm_b.faces.new((bot_rings[0][k], bot_rings[0][k2], top_rings[0][k2], top_rings[0][k]))
            bm_b.faces.new((top_rings[-1][k], top_rings[-1][k2], bot_rings[-1][k2], bot_rings[-1][k]))
        bmesh.ops.recalc_face_normals(bm_b, faces=bm_b.faces[:])
        ob_berm = to_object(bm_b, P['name'] + '_tmp_berm')
        mb = ob_s.modifiers.new('sky_berm', 'BOOLEAN')
        mb.operation = 'UNION'
        mb.solver = 'EXACT'
        mb.object = ob_berm
        cutters.append(ob_berm)
        # Open shaft cutter punching cleanly through the top shell and thick berm
        bm_sc = bmesh.new()
        bmesh.ops.create_cone(bm_sc, cap_ends=True, cap_tris=False, segments=96,
                              radius1=sr, radius2=sr, depth=z_top + 2.5,
                              matrix=Matrix.Translation((sx, sy, (z_top + 2.5) * 0.5 + 0.5)))
        bmesh.ops.recalc_face_normals(bm_sc, faces=bm_sc.faces[:])
        ob_sc = to_object(bm_sc, P['name'] + '_tmp_skycut')
        cutters.append(ob_sc)
    for c in cutters:
        if c.name.endswith('_tmp_berm'):
            continue
        m = ob_s.modifiers.new('cut', 'BOOLEAN')
        m.operation = 'DIFFERENCE'
        m.solver = 'EXACT'
        m.object = c
    dg = bpy.context.evaluated_depsgraph_get()
    me = bpy.data.meshes.new_from_object(ob_s.evaluated_get(dg))
    for c in cutters + [ob_collar]:
        bpy.data.objects.remove(c)
    bpy.data.objects.remove(ob_s)
    piece.bm.from_mesh(me)
    print('shell after boolean: %d faces, volume %.1f (void %.1f) (%.1f s)' % (len(piece.bm.faces), piece.bm.calc_volume(), V2.calc_volume(), time.time() - t0))
    bpy.data.meshes.remove(me)
    for a, b, out, dug, oprof in stubs:
        if dug == 'outlet':
            # Short organic rock lip only — no long straight kit-ring stub/sleeve
            sweep(piece.bm, [(a, out), (b, out)], oprof, offset(oprof, SHELL), closed=True, mat=0)
            piece.frames = False
            piece.socket(a, out, joint_too=False)
        elif dug:
            # the new dug kit's ring: stub = ring .. ring + 0.6 m of earth, sleeve as in tunnelkit_build_clear.py; NO timber frame
            sweep(piece.bm, [(a, out), (b, out)], WE.RING_S, offset(WE.RING_S, SHELL), closed=True, mat=0)
            piece.socket(b, out, joint_too=False)
            sweep(piece.bm, [(b - out * SLEEVE, out), (b + out * SLEEVE, out)], offset(WE.RING_S, SHELL - SLEEVE_IN), offset(WE.RING_S, SHELL + SLEEVE_T), closed=True, mat=0)
        else:
            if os.environ.get('W2_SHORT_STUB', '0') == '1' and (b - a).length > 0.6:
                _fid = piece.bm.faces.layers.int.get('rem_stub') or piece.bm.faces.layers.int.new('rem_stub')
                mid_rem = b - out * 0.18
                mid_keep = b - out * 0.35
                _ns1 = max(2, math.ceil((mid_rem - a).length / 0.25))
                _rem_pts = [(a + (mid_rem - a) * (i / _ns1), out) for i in range(_ns1 + 1)]
                _f_rem = sweep(piece.bm, _rem_pts, INNER, OUTER, closed=True, mat=0)
                for _f in _f_rem:
                    if _f.is_valid:
                        _f[_fid] = -1
                inner_flare = offset(INNER, 0.08)
                _kpts = [(mid_keep, out), (b - out * 0.14, out), (b, out)]
                _kprofs = [inner_flare, INNER, INNER]
                _ra, _rb = [], []
                for _pos, _pa in zip(_kpts, _kprofs):
                    _p, _tan = _pos
                    _right = _tan.cross(Z).normalized()
                    _ra.append([piece.bm.verts.new(v) for v in ring(_p, _right, _pa)])
                    _rb.append([piece.bm.verts.new(v) for v in ring(_p, _right, OUTER)])
                _n = len(INNER)
                for _i in range(len(_kpts) - 1):
                    for _rs in (_ra, _rb):
                        for _k in range(_n):
                            _k2 = (_k + 1) % _n
                            _f = piece.bm.faces.new((_rs[_i][_k], _rs[_i][_k2], _rs[_i + 1][_k2], _rs[_i + 1][_k]))
                            _f.material_index = 0
                for _i in (0, len(_kpts) - 1):
                    for _k in range(_n):
                        _k2 = (_k + 1) % _n
                        _f = piece.bm.faces.new((_ra[_i][_k], _ra[_i][_k2], _rb[_i][_k2], _rb[_i][_k]))
                        _f.material_index = 0
                piece.frames = False
                piece.socket(b, out)
            else:
                sweep(piece.bm, [(a, out), (b, out)], INNER, OUTER, closed=True, mat=0)
                piece.frames = False
                piece.socket(b, out)
    piece.frames = False
    P['_open'] = opens
    P['_paths'] = [Vector((o['base'].x, o['base'].y, 0)) for o in opens]
    plan_pools(P, V2)
    print('shell built in %.1f s' % (time.time() - t0))
    return piece, V2


# ---------------------------------------------------------------------------------------------------------------------
# post steps used by W2_v5.py

MAT_DUG = 4          # the inside of a dug tube (TT_EarthDug in the FBX): the TT dug kit's own earth material in the end


def w2_retag(fbm):
    """faces of the merged surface that lie on a dug tube become MAT_DUG"""
    if not shape.dug:
        return 0
    faces = [f for f in fbm.faces if f.material_index == MAT_EARTH]
    if not faces:
        return 0
    C = np.array([tuple(f.calc_center_median()) for f in faces], dtype=np.float32)
    dd = shape.dug_sd(C[:, 0], C[:, 1], C[:, 2])
    cs = shape.sdf(C[:, 0], C[:, 1], C[:, 2], with_dug=False)
    sel = (np.abs(dd) < 0.09) & (cs > -0.02)
    n = 0
    for f, k in zip(faces, sel):
        if k:
            f.material_index = MAT_DUG
            n += 1
    print('dug tube faces: %d of %d inside faces' % (n, len(faces)))
    return n


# collision: the inner surface only (the outer skin is the terrain's business), decimated
def w2_collider(final_bm, utm, ob_lod):
    cb = final_bm.copy()
    cl = cb.faces.layers.int.get('collide')
    # collide == 0 only drops the separate small formations kept out of the remesh (fid > 0). The remeshed surface got its collide flag from the
    # nearest face before the remesh (transfer), so the rock round a small stalactite's root inherited collide 0: a HOLE in the collider's roof
    # (or floor, round a small stalagmite). Found with W2_check (columns with no air interval); not an issue the older rooms ever tested.
    fl = cb.faces.layers.int.get('fid')
    drop = [f for f in cb.faces if (cl is not None and fl is not None and f[cl] == 0 and f[fl] > 0) or f.material_index == MAT_GROUND]
    bmesh.ops.delete(cb, geom=drop, context='FACES')
    # buried faces: a face whose normal ray runs through solid rock (hits the BACK of a surface) is inside the rock (the stubs' outer skins
    # that split_inside called 'earth in earth'): not part of the walkable inner surface
    cb.faces.ensure_lookup_table()
    nowood = cb.copy()                                  # the timber frames are open ribbons just in front of the wall: they must not count as 'rock' for the test
    bmesh.ops.delete(nowood, geom=[f for f in nowood.faces if f.material_index == MAT_WOOD], context='FACES')
    tr = BVHTree.FromBMesh(nowood)
    buried = []
    for f in cb.faces:
        if f.material_index == MAT_WOOD:
            continue
        n = f.normal
        h = tr.ray_cast(f.calc_center_median() + n * 0.02, n, 3.0)
        if h[0] is not None and h[1].dot(n) > 0.0:
            buried.append(f)
    bmesh.ops.delete(cb, geom=buried, context='FACES')
    nowood.free()
    print('collider: %d buried faces dropped' % len(buried))
    utm.data.clear_geometry()
    cb.to_mesh(utm.data)
    cb.free()
    n_full = len(utm.data.polygons)
    if n_full > COLL_TARGET:
        md = utm.modifiers.new('dec', 'DECIMATE')
        md.ratio = COLL_TARGET / n_full
        md.use_collapse_triangulate = True
        dg = bpy.context.evaluated_depsgraph_get()
        me_c = bpy.data.meshes.new_from_object(utm.evaluated_get(dg))
        utm.modifiers.clear()
        old = utm.data
        utm.data = me_c
        bpy.data.meshes.remove(old)
    return n_full, len(utm.data.polygons)


def verify(piece, lod):
    """W2: every opening's end ring still has all its profile points (INNER, 11 for a cave opening; the dug kit's ring, 24, for a dug one), no open edges"""
    me_ = lod.data
    ok_ = []
    for (pos, out), op in zip(piece.sockets, shape.openings):
        prof = WE.RING_S if op.get('dug') else INNER
        lat = out.cross(Z).normalized()
        found = 0
        for (px, pz) in prof:
            target = pos + lat * px + Z * pz
            if any((v.co - target).length < 2e-3 for v in me_.vertices):
                found += 1
        ok_.append('%d/%d' % (found, len(prof)))
    bm_ = bmesh.new()
    bm_.from_mesh(me_)
    open_edges = sum(1 for e in bm_.edges if len(e.link_faces) != 2)
    bm_.free()
    xs = [v.co.x for v in me_.vertices]
    ys = [v.co.y for v in me_.vertices]
    lo_, hi_ = Vector((min(xs), min(ys), 0)), Vector((max(xs), max(ys), 0))
    facing = []
    for pos, out in piece.sockets:
        gaps = {(1, 0): hi_.x - pos.x, (-1, 0): pos.x - lo_.x, (0, 1): hi_.y - pos.y, (0, -1): pos.y - lo_.y}
        best = min(gaps, key=gaps.get)
        facing.append(best == (round(out.x), round(out.y)))
    return ok_, open_edges, facing

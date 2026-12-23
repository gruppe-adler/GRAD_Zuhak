"""Karez kit (K_): a hand-dug gravity-fed water gallery, crouch height, no supports, a small groundwater stream in a channel
cut into the floor. Design and decisions: Docs/KarezKit.md (memory: karez-kit-project).

Builds on tunnelkit_build_clear.py (exec'd with CL_NORUN): the same sweep, noise (only away from the void), joint sleeves and
tongues, tunnel UVs, TT_Earth / TT_Ground materials. New here:
  * the K ring: an egg-shaped section (no flat crown, walls leaning in, pointed parabolic arch) with a U channel in the floor's
    middle. It differs from the crouch ring C, so karez pieces only join karez pieces (socket size K in GZ_TunnelCatalog);
    Trans_K_C leads into the crouch tunnels
  * the channel bed is its own material slot TT_KarezBed (wet earth), kept smooth (no noise) so the water fits
  * two water layers in the channel, on the LOD0 model only (not in the collider): TT_WaterFlow (MatRiver, TT_Karez_Flow.emat:
    refraction and flow) and TT_WaterSurface 1 cm ABOVE it (colour and torch glints, TT_Karez_Water.emat). UV v runs along the piece, from
    opening "1" (upstream) to opening "2" (downstream)
  * socket "1" is always UPSTREAM, "2" downstream. Bends come as _L and _R so the water keeps running the same way

Run (headless, background):
  blender --factory-startup -b --python-exit-code 1 --python Docs/blender/karez/karez_build.py
Environment: KZ_OUT_DIR (default <scratch>/karez_staging, OUTSIDE the addon), KZ_ONLY=a,b (piece names containing one of these)
"""
import bpy, bmesh, math, os, sys
from mathutils import Vector

HERE = os.path.dirname(os.path.abspath(__file__))
CL_NORUN = True
CL_EXPORT = False
exec(compile(open(os.path.join(HERE, '..', 'tunnelkit_build_clear.py'), encoding='utf-8').read(), 'tunnelkit_build_clear.py', 'exec'))

KZ_OUT = os.environ.get('KZ_OUT_DIR', os.path.join(os.environ.get('TEMP', 'C:/Temp'), 'karez_staging'))
KZ_ONLY = [s for s in os.environ.get('KZ_ONLY', '').split(',') if s]

# ---------------------------------------------------------------------------------------------------------------------
# The K ring
K_HW = 0.62          # half width at the floor (1.24 m)
K_BULGE = 0.05       # the walls lean out by this much before the arch closes in
K_H = 1.64           # clear height at the crown (crouch, the C ring's height)
K_R = 0.12           # fillet floor - wall
CH_TOP = 0.26        # channel: half width at the floor (user reference 2026-12-22: a wide shallow wet run, not a cut gutter)
CH_BOT = 0.15        # half width of its flat bottom
CH_D = 0.075         # depth below the floor
CH_MEANDER = 0.13    # the channel wanders this far off the middle between the joints
WATER_Z = -CH_D + 0.035    # the flowing layer (3.5 cm of water)
COLOUR_Z = 0.01            # the coloured layer ABOVE it (2026-12-23): MatRiver writes opaque pixels, a layer below it never shows
WATER_FRONT = 2.6          # K_Outlet: no coloured layer in front of this y, there the flow layer in daylight is enough
WATER_HW = 0.142           # half width of the water strip (its edges tuck 1-2 mm into the channel walls)

CLASSES['K'] = dict(hw=K_HW, H=K_H, r=K_R, mp=0.80, wall_amp=0.09, floor_amp=0.015)
VARIANTS[('K', '')] = dict(w=2 * K_HW + 0.10, ww=0.08, h=K_H + 0.06, hw_=0.05)
TONGUE_LEN['K'] = 0.30
TONGUE_DEEP['K'] = 0.12

REFINE = 0.16        # finer than the kit's 0.25: the big lumps and ledges are geometry (~22k tris on a 4 m piece)
MAT_BED = 4          # build-time only: becomes TT_KarezBed (slot 2) after finish()


def mk_karez(hw, H, r, nf=3, na=9, flat=False, ch=None):
    """Closed counter-clockwise section (x across, z up from the floor). Right half from the floor up: fillet, a leaning wall,
    a parabolic arch to just off the centre; the left half mirrored; then the channel from left to right across the floor.
    flat: the channel's points laid on the floor (z 0), for the shell, the sleeves and the tongues' outside, whose offsets
    would fold over the channel's notch. Always 2 * (nf + 1 + 1 + na) + 6 points"""
    right = []
    for k in range(nf + 1):
        a = math.radians(-90 + 90 * k / nf)
        right.append((hw - r + r * math.cos(a), r + r * math.sin(a)))
    zs = 0.36 * H                                   # where the arch starts
    right.append((hw + K_BULGE * hw / K_HW, zs))
    for i in range(1, na + 1):
        t = i / na
        # x falls from the wall to 0.06 m off the centre, z rises; the exponent makes the arch pointed rather than round
        x = 0.06 + (hw + K_BULGE * hw / K_HW - 0.06) * math.cos(t * math.pi / 2) ** 0.85
        z = zs + (H - zs) * math.sin(t * math.pi / 2) ** 0.95
        right.append((x, z))
    left = [(-x, z) for x, z in reversed(right)]
    return right + left + channel(ch or (CH_TOP, CH_BOT, CH_D), flat)


def channel(ch, flat=False):
    """The channel's six points from left to right: ch = (half width at the floor, half width of the bottom, depth)"""
    top, bot, d = ch[:3]
    cx = ch[3] if len(ch) > 3 else 0.0
    pts = [(-top, 0.0), (-top + (top - bot) * 0.35, -d * 0.62), (-bot, -d), (bot, -d), (top - (top - bot) * 0.35, -d * 0.62), (top, 0.0)]
    pts = [(x + cx, z) for x, z in pts]
    if flat:
        pts = [(x, 0.0) for x, _ in pts]
    return pts


def water_half_width(ch, z):
    """Half width of the channel at height z (below the floor), from its right side; None where the bottom is above z"""
    pts = [(x - (ch[3] if len(ch) > 3 else 0.0), z) for x, z in channel(ch)[3:]]
    if z < pts[0][1]:
        return None
    for (x0, z0), (x1, z1) in zip(pts[:-1], pts[1:]):
        if z0 <= z <= z1:
            t = (z - z0) / max(z1 - z0, 1e-6)
            return x0 + (x1 - x0) * t
    return pts[-1][0]


def mk_c34():
    """The crouch ring C (mk_profile of the kit) with the K section's point structure: the same fillet / wall / arch counts and
    six points on the floor where the channel would be, so the two morph point for point"""
    c = CLASSES['C']
    return mk_profile(c['hw'], c['H'], c['r'], nf=3, na=9) + channel((CH_TOP, CH_BOT, 0.0), flat=True)


def ring_k(flat=False):
    return mk_karez(K_HW, K_H, K_R, flat=flat)


_ring_profile_kit = ring_profile


def ring_profile(cls):
    if cls == 'K':
        return ring_k()
    return _ring_profile_kit(cls)


# 2026-12-23 light leaks: the kit's split_inside() turns every face the sky can see through an opening into TT_Ground, a terrain
# material that takes sky light. Under an air shaft that was the gallery's floor. K_EYES: eye points of the piece being finished;
# what they see stays earth. K_WEIGHT: extra factor on the roughening (0 near a junction edge or an open rim, where moving
# neighbouring faces along different normals folded them over)
K_EYES, K_WEIGHT = [], None
_split_inside_kit = split_inside


def split_inside(bm):
    _split_inside_kit(bm)
    if not K_EYES:
        return
    from mathutils.bvhtree import BVHTree
    bm.faces.ensure_lookup_table()
    tree = BVHTree.FromBMesh(bm)
    back = 0
    for f in bm.faces:
        if f.material_index not in (MAT_GROUND, MAT_HIDDEN):
            continue
        pts = [f.calc_center_median()] + [f.calc_center_median().lerp(v.co, 0.8) for v in f.verts]
        for e in K_EYES:
            seen = False
            for q in pts:
                d = q - e
                L = d.length
                if L < 1e-6 or f.normal.dot(d) >= 0:
                    continue
                hit = tree.ray_cast(e, d / L, L + 0.01)
                if hit[2] == f.index:
                    seen = True
                    break
            if seen:
                f.material_index = MAT_EARTH
                back += 1
                break
    print('faces kept as earth (visible from inside, the kit made them TT_Ground): %d' % back, flush=True)


def edge_weight(points, r0, r1):
    """0 within r0 of the points, 1 from r1 on"""
    from mathutils.kdtree import KDTree
    kd = KDTree(len(points))
    for i, q in enumerate(points):
        kd.insert(q, i)
    kd.balance()
    return lambda co: smooth(clamp01((kd.find(co)[2] - r0) / (r1 - r0)))


def even_out(bm, inside, long_=0.075, short=0.03, rounds=6):
    """Remesh a patch in place: long edges split, short ones collapsed, diagonals flipped, a light smoothing. The booleans leave
    slivers of 30 cm x 5 mm along a junction; rounding those folds them into flaps"""
    def patch_edges():
        vs = inside()
        return vs, [e for e in {e for v in vs for e in v.link_edges} if len(e.link_faces) == 2 and e.verts[0] in vs and e.verts[1] in vs]
    for _ in range(rounds):
        vs, es = patch_edges()
        cut = [e for e in es if e.calc_length() > long_]
        if cut:
            bmesh.ops.subdivide_edges(bm, edges=cut, cuts=1)
            bmesh.ops.triangulate(bm, faces=[f for f in bm.faces if len(f.verts) > 3])
        vs, es = patch_edges()
        touched, merge = set(), {}
        for e in sorted(es, key=lambda e: e.calc_length()):
            if e.calc_length() > short:
                break
            a, b = e.verts
            na, nb = {x.other_vert(a) for x in a.link_edges}, {x.other_vert(b) for x in b.link_edges}
            if touched & (na | nb | {a, b}) or len(na & nb) != 2 or any(len(x.link_edges) < 4 for x in na & nb):     # only where the surface stays one, no doubled triangles
                continue
            merge[a] = b
            touched |= na | nb | {a, b}
        if merge:
            bmesh.ops.weld_verts(bm, targetmap=merge)
        vs, es = patch_edges()
        fs = {f for e in es for f in e.link_faces}
        bmesh.ops.beautify_fill(bm, faces=list(fs), edges=[e for e in es if e.calc_face_angle(0.0) < math.radians(50)], method='AREA')
        # a vertex with three neighbours is a splinter: out, its three faces become one
        for v in list(inside()):
            if v.is_valid and len(v.link_edges) == 3:
                bmesh.ops.dissolve_verts(bm, verts=[v])
        bmesh.ops.triangulate(bm, faces=[f for f in bm.faces if len(f.verts) > 3])
        vs, es = patch_edges()
        new = [(v, v.co.lerp(sum((e.other_vert(v).co for e in v.link_edges), Vector()) / len(v.link_edges), 0.3)) for v in vs]
        for v, co in new:
            v.co = co


def refill_fins(bm, inside, sharp=70, grow=2):
    """Faces folded back on each other that no smoothing opens: the disc round them is cut out and filled anew from its rim"""
    bm.normal_update()
    vs = inside()
    bad = {v for v in vs for e in v.link_edges if len(e.link_faces) == 2 and e.calc_face_angle(0.0) > math.radians(sharp)}
    if not bad:
        return 0
    region = set(bad)
    for _ in range(grow):
        region |= {e.other_vert(v) for v in region for e in v.link_edges}
    region &= vs
    faces = {f for v in region for f in v.link_faces}
    for _ in range(20):                         # no face hanging on by a corner: every rim vertex has just two rim edges
        rim = {}
        for f in faces:
            for e in f.edges:
                if len([g for g in e.link_faces if g in faces]) == 1:
                    for v in e.verts:
                        rim.setdefault(v, set()).add(e)
        pinched = [v for v, es in rim.items() if len(es) != 2]
        if not pinched:
            break
        faces |= {f for v in pinched for f in v.link_faces}
    if any(f.material_index != MAT_EARTH for f in faces):
        faces = {f for f in faces if f.material_index == MAT_EARTH}
    rim_edges = [e for e in {e for f in faces for e in f.edges} if len([g for g in e.link_faces if g in faces]) == 1]
    bmesh.ops.delete(bm, geom=list(faces), context='FACES')
    rim_edges = [e for e in rim_edges if e.is_valid]
    new = bmesh.ops.holes_fill(bm, edges=rim_edges, sides=0)['faces']
    new = bmesh.ops.triangulate(bm, faces=new, quad_method='BEAUTY', ngon_method='BEAUTY')['faces']
    tuv = uv_layers(bm)[2]
    for f in new:
        f.material_index = MAT_EARTH
        f.smooth = True
        f[tuv] = 0
    return len(bad)


def round_edge(points, reach=0.22, rounds=24):
    """piece.sculpt: the junction edge worn round (Laplacian on what lies near it), after the noise"""
    from mathutils.kdtree import KDTree
    kd = KDTree(len(points))
    for i, q in enumerate(points):
        kd.insert(q, i)
    kd.balance()

    def run(bm):
        def near():
            return {v for v in bm.verts if v.link_faces and all(f.material_index == MAT_EARTH for f in v.link_faces) and kd.find(v.co)[2] < reach}
        if os.environ.get('KZ_DUMP'):
            me_ = bpy.data.meshes.new('d'); bm.to_mesh(me_); bpy.data.libraries.write(os.environ['KZ_DUMP'], {me_}, fake_user=True)
        def relax(n, amount):
            vs = near()
            for _ in range(n):
                new = [(v, v.co.lerp(sum((e.other_vert(v).co for e in v.link_edges), Vector()) / len(v.link_edges), amount * (1 - smooth(clamp01(kd.find(v.co)[2] / reach))))) for v in vs]
                for v, co in new:
                    v.co = co
        relax(12, 0.6)                          # unfold first: remeshing keeps what is folded
        even_out(bm, near)
        relax(rounds, 0.6)
        fins = 0
        for it in range(12):
            n = refill_fins(bm, near, grow=2 + it // 4)
            if not n:
                break
            fins += n
            even_out(bm, near, rounds=3)
            relax(10, 0.6)
        relax(30, 0.6)                          # the refilled spots even with the rest of the corner
        for f in [f for f in bm.faces if all(len(e.link_faces) == 1 for e in f.edges)]:      # a lone triangle a refill left behind
            bm.faces.remove(f)
        gaps = [e for e in bm.edges if len(e.link_faces) == 1]
        if gaps:
            filled = bmesh.ops.holes_fill(bm, edges=gaps, sides=0)['faces']
            for f in bmesh.ops.triangulate(bm, faces=filled)['faces']:
                f.material_index, f.smooth = MAT_EARTH, True
        for e in [e for e in bm.edges if not e.link_faces]:
            bm.edges.remove(e)
        for v in [v for v in bm.verts if not v.link_faces]:
            bm.verts.remove(v)
        w = near()
        bm.normal_update()
        ang = sorted((math.degrees(e.calc_face_angle(0.0)), tuple(round(c, 2) for c in e.verts[0].co)) for e in {e for v in w for e in v.link_edges} if len(e.link_faces) == 2)
        open_ = sum(1 for e in bm.edges if len(e.link_faces) != 2)
        print('junction edge rounded: %d verts, %d folded ones refilled, sharpest %s, edges without two faces %s' % (len(w), fins, ang[-3:], open_), flush=True)
    return run


def mend_uvs(bm):
    """Earth faces whose tunnel UVs are squeezed or stretched (junctions, the shaft's foot, moved vertices): finish() then projects them
    flat, as it does all faces without tunnel UVs"""
    tu, tv, tuv = uv_layers(bm)
    n = 0
    bm.normal_update()
    for f in bm.faces:
        if f.material_index != MAT_EARTH or not f[tuv]:
            continue
        q = [(v[tu], v[tv]) for v in f.verts]
        ratio = max(math.hypot(q[i][0] - q[i - 1][0], q[i][1] - q[i - 1][1]) / max((f.verts[i].co - f.verts[i - 1].co).length, 1e-6) for i in range(len(q)))
        area = abs((q[1][0] - q[0][0]) * (q[2][1] - q[0][1]) - (q[1][1] - q[0][1]) * (q[2][0] - q[0][0])) / 2 / max(f.calc_area(), 1e-9)
        if ratio > 1.7 or area < 0.5:
            f[tuv] = 0
            n += 1
    print('UVs mended on %d of %d faces' % (n, len(bm.faces)), flush=True)


class KPiece(Piece):
    """A karez piece: sleeves and the tongues' outside from the flat section (an offset of the notch would fold)"""

    def socket(self, pos, outward, cls=None, u_way=1):
        cls = cls or self.cls
        if cls != 'K':
            return Piece.socket(self, pos, outward, cls, u_way)
        out = Vector((outward.x, outward.y, 0)).normalized()
        self.sockets.append((pos.copy(), out, cls))
        flat = ring_k(flat=True)
        sleeve = [(pos - out * SLEEVE, out), (pos + out * SLEEVE, out)]
        sweep(self.bm, sleeve, offset(flat, SHELL - SLEEVE_IN), offset(flat, SHELL + SLEEVE_T), mat=MAT_EARTH)
        length, deep = TONGUE_LEN[cls], TONGUE_DEEP[cls]
        ring_in = ring_k()
        xs = [-0.06, 0.0] + [length * k / 6 for k in range(1, 7)]
        inners = [offset(ring_in, TONGUE_SET + (deep - TONGUE_SET) * (max(x, 0.0) / length) ** 1.6) for x in xs]
        outer = offset(flat, deep + 0.18)
        sweep(self.bm, [(pos + out * x, out) for x in xs], inners, [outer] * len(xs), mat=MAT_EARTH,
              us=[u_way * x for x in xs], vref=ring_in)


def k_variation(piece, samples):
    """Per sample (hw, H, shift): the ring at both ends, a slow wobble in width, height and line between (hand-dug: the diggers
    followed the line by eye from shaft to shaft)"""
    v = VARIANTS[('K', '')]
    dist = arc_lengths(samples)
    L = dist[-1]
    ramp = max(0.25, min(W_RAMP, L / 2 - W_EASE))
    ph = seed_of(piece.name) * 2 * math.pi
    out = []
    for s in dist:
        e = min(s, L - s)
        kw = smooth(clamp01((e - W_EASE) / ramp))
        kh = smooth(clamp01(e / H_RAMP))
        w_t = v['w'] + v['ww'] * math.sin(2 * math.pi * s / WOBBLE + ph)
        h_t = v['h'] + v['hw_'] * math.sin(2 * math.pi * s / 2.3 + ph + 2.1)
        hw = K_HW + kw * (w_t / 2 - K_HW)
        H = K_H + kh * (h_t - K_H)
        shift = kw * 0.07 * math.sin(2 * math.pi * s / 3.7 + ph * 1.7)
        cx = kw * CH_MEANDER * math.sin(2 * math.pi * s / 3.1 + ph * 2.3)
        out.append((hw, H, shift, cx))
    return out


def k_corridor(piece, samples):
    var = k_variation(piece, samples)
    piece.path = samples
    piece.var = var
    piece.ch = [(CH_TOP, CH_BOT, CH_D, cx) for _, _, _, cx in var]
    inners = [mk_karez(hw, H, K_R, ch=ch) for (hw, H, _, _), ch in zip(var, piece.ch)]
    outers = [offset(mk_karez(hw, H, K_R, flat=True), SHELL) for hw, H, _, _ in var]
    shifts = [v[2] for v in var]
    faces = sweep(piece.bm, samples, inners, outers, mat=MAT_EARTH, shifts=shifts, us=tube_u(samples))
    piece.socket(samples[0][0], -samples[0][1], u_way=-1)
    piece.socket(samples[-1][0], samples[-1][1])
    mark_bed(piece)
    return var


def channel_at(piece, i):
    return piece.ch[i] if getattr(piece, 'ch', None) else (CH_TOP, CH_BOT, CH_D, 0.0)


def mark_bed(piece):
    """The channel's faces (below the floor, near the line): no noise (MAT_BED is not MAT_EARTH), their own slot later"""
    bed = piece.bm.faces.layers.int.get('bed') or piece.bm.faces.layers.int.new('bed')
    for f in piece.bm.faces:
        if f.material_index != MAT_EARTH:
            continue
        c = f.calc_center_median()
        z0 = floor_z_at(piece, c)
        top, _, d = channel_at(piece, nearest_sample(piece, c))[:3]
        if -d - 0.01 < c.z - z0 < -0.003 and lateral(piece, c) < top + 0.01:
            f[bed] = 1


def nearest_sample(piece, p):
    best, bi = 1e9, 0
    for i, (pos, tan) in enumerate(piece.path):
        d = (Vector((p.x, p.y)) - Vector((pos.x, pos.y))).length
        if d < best:
            best, bi = d, i
    return bi


def floor_z_at(piece, p):
    return piece.path[nearest_sample(piece, p)][0].z


def lateral(piece, p):
    i = nearest_sample(piece, p)
    pos, tan = piece.path[i]
    _, right = frame_at(pos, tan)
    ch = channel_at(piece, i)
    c = pos + right * (piece.var[i][2] + (ch[3] if len(ch) > 3 else 0.0))       # from the channel's middle
    d = p - c
    return abs(d.dot(right))


def water(piece, at):
    """The two water strips along the channel: [(verts, faces, material slot)]"""
    bm = bmesh.new()
    uv = bm.loops.layers.uv.new('UVMap')
    path, chs, var = getattr(piece, 'stream', None) or (piece.path, piece.ch, piece.var)       # an outlet's water runs on past the piece
    dist = tube_u(path)
    outlet = bool(getattr(piece, 'stream', None))
    for slot, dz in ((3, COLOUR_Z), (4, 0.0)):
        rows = []
        for i, (pos, tan) in enumerate(path):
            ch = chs[i]
            hw = water_half_width(ch, WATER_Z + dz)
            if hw is None or (outlet and slot == 3 and pos.y < WATER_FRONT):
                rows.append(None)
                continue
            hw = min(hw + 0.002, hw * 1.02)
            p, right = frame_at(pos, tan)
            p = p + right * (var[i][2] + (ch[3] if len(ch) > 3 else 0.0)) + Z * (WATER_Z + dz) + at
            rows.append((bm.verts.new(p - right * hw), bm.verts.new(p + right * hw)))
        for i in range(len(rows) - 1):
            a, b = rows[i], rows[i + 1]
            if a is None or b is None:
                continue
            f = bm.faces.new((a[0], a[1], b[1], b[0]))
            f.material_index = slot
            for l, (u, v) in zip(f.loops, ((0, dist[i]), (1, dist[i]), (1, dist[i + 1]), (0, dist[i + 1]))):
                l[uv].uv = (u, v / REPEAT)
    bmesh.ops.triangulate(bm, faces=bm.faces[:])
    return bm


def k_materials():
    out = []
    for name, col in (('TT_KarezBed', (0.25, 0.2, 0.15, 1)), ('TT_WaterSurface', (0.1, 0.2, 0.25, 1)), ('TT_WaterFlow', (0.3, 0.5, 0.6, 1))):
        m = bpy.data.materials.get(name) or bpy.data.materials.new(name)
        m.diffuse_color = col
        out.append(m)
    return out


def k_finish(piece, at=Vector((0, 0, 0)), collection=None):
    """finish() of the kit, then: channel faces to TT_KarezBed (LOD0 and collider), the water strips onto LOD0"""
    bed_lay = piece.bm.faces.layers.int.get('bed')
    if bed_lay is not None:
        for f in piece.bm.faces:
            if f[bed_lay]:
                f.material_index = MAT_STEP       # finish(): no noise on MAT_STEP, then back to TT_Earth (the 'bed' layer remembers)
    global K_EYES, K_WEIGHT
    K_EYES = [p0 + Z * h for p0, _ in (piece.path if not getattr(piece, 'no_water', False) else []) for h in (0.5, 1.3)] + list(getattr(piece, 'eyes', []))
    K_WEIGHT = getattr(piece, 'weight', None)
    shape = piece.sculpt
    if shape:                                 # pieces with a junction: their UVs suffer there
        def shape_and_mend(bm):
            shape(bm)
            mend_uvs(bm)
        piece.sculpt = shape_and_mend
    objs = finish(piece, at, collection)
    K_EYES, K_WEIGHT = [], None
    lod, utm = objs[0], objs[1]
    for o in (lod, utm):
        me = o.data
        for m in k_materials():
            me.materials.append(m)
        attr = me.attributes.get('bed')
        if attr is not None:
            vals = [0] * len(me.polygons)
            attr.data.foreach_get('value', vals)
            for p, b in zip(me.polygons, vals):
                if b:
                    p.material_index = 2
            me.attributes.remove(me.attributes['bed'])
        elif bed_lay is not None:
            raise RuntimeError('channel faces lost: no bed attribute on %s' % me.name)
        if getattr(piece, 'no_water', False) and o is lod:
            all_earth = getattr(piece, 'all_earth', False)
            for p in me.polygons:
                if all_earth:
                    p.material_index = 0
                else:
                    c, n = p.center, p.normal
                    # the ring-shaped ends too are earth (2026-12-23): neighbouring bores differ by up to 15 cm, so they are seen from above
                    p.material_index = 0 if (c.x * n.x + c.y * n.y) < -0.01 or abs(n.z) > 0.5 else 1
        if piece.name.startswith('Karez_ShaftCollar'):    # the top metre of the bore at most 0.545 m: a tilted heap's throat stays in the wall
            for v in me.vertices:
                r = math.hypot(v.co.x, v.co.y)
                if r > 0.85 and v.co.z > -0.8:            # the lip 14 cm wider: on a steep slope the heap's uphill side left a gap
                    k = 1 + 0.6 * (r - 0.85) / r * smooth(clamp01((v.co.z + 0.8) / 0.3))
                    v.co.x, v.co.y = v.co.x * k, v.co.y * k
                elif 0.51 < r < 0.70 and v.co.z < -0.10:
                    w = smooth(clamp01((v.co.z + 1.45) / 0.3)) * smooth(clamp01((-0.10 - v.co.z) / 0.08))
                    k = 1 + ((0.51 + 0.035 * (1 - math.exp(-(r - 0.51) / 0.035))) / r - 1) * w
                    v.co.x, v.co.y = v.co.x * k, v.co.y * k
        if piece.name == 'K_Shaft' and o is lod:          # the shaft's top end, under the bottom segment: seen from above, so earth
            for p in me.polygons:
                if p.material_index == 1 and p.normal.z > 0.5 and abs(p.center.z - SHAFT_TOP_Z) < 0.12 and math.hypot(p.center.x, p.center.y - SHAFT_Y) < 1.12:
                    p.material_index = 0
        if o is utm:
            while len(me.materials) > 3:
                me.materials.pop()
    if not getattr(piece, 'no_water', False):
        wbm = water(piece, Vector((0, 0, 0)))
        bm = bmesh.new()
        bm.from_mesh(lod.data)
        uvl = bm.loops.layers.uv.verify()
        wuv = wbm.loops.layers.uv['UVMap']
        vmap = {}
        for v in wbm.verts:
            vmap[v] = bm.verts.new(v.co)
        col = bm.loops.layers.color.get('Col')
        for f in wbm.faces:
            nf = bm.faces.new([vmap[v] for v in f.verts])
            nf.material_index = f.material_index
            nf.smooth = True
            for l, lw in zip(nf.loops, f.loops):
                l[uvl].uv = lw[wuv].uv
                if col:
                    l[col] = (1.0, 1.0, 1.0, 1.0)
        bm.to_mesh(lod.data)
        bm.free()
        wbm.free()
    if getattr(piece, 'extra', None):
        for o in (lod, utm):
            if o is lod:
                o.data.materials.append(bpy.data.materials.get('TT_OutletBed') or bpy.data.materials.new('TT_OutletBed'))
            slot = len(o.data.materials) - 1 if o is lod else 2
            xbm = piece.extra(piece)
            xuv = xbm.loops.layers.uv['UVMap']
            xcol = xbm.loops.layers.color.get('Col')
            bm = bmesh.new()
            bm.from_mesh(o.data)
            uvl = bm.loops.layers.uv.verify()
            col = bm.loops.layers.color.get('Col')
            if not col and xcol and o is lod:           # the kit's pieces have no vertex colours: white, 0 on the terrain material
                col = bm.loops.layers.color.new('Col')
                for f in bm.faces:
                    w = 0.0 if o.data.materials[f.material_index].name.startswith('TT_Ground') else 1.0
                    for l in f.loops:
                        l[col] = (w, w, w, 1.0)
            vmap = {v: bm.verts.new(v.co) for v in xbm.verts}
            for f in xbm.faces:
                nf = bm.faces.new([vmap[v] for v in f.verts])
                nf.material_index = slot
                nf.smooth = True
                for l, lx in zip(nf.loops, f.loops):
                    l[uvl].uv = lx[xuv].uv
                    if col:
                        l[col] = lx[xcol] if xcol else (1.0, 1.0, 1.0, 1.0)
            bm.to_mesh(o.data)
            bm.free()
            xbm.free()
    return objs


# ---------------------------------------------------------------------------------------------------------------------
# Pieces

def build_k_straight(length=4):
    p = KPiece('K_Straight_%d' % length, 'K')
    k_corridor(p, path_straight(float(length)))
    return p


def build_k_curve(side, angle=30):
    """A meander: 4 m of gallery turning by angle, to the left or right seen from upstream (socket "1")"""
    p = KPiece('K_Curve_%d_%s' % (angle, side), 'K')
    samples = path_arc(4.0 / math.radians(angle), degrees=angle, steps=16)
    if side == 'L':
        samples = [(Vector((-q.x, q.y, q.z)), Vector((-t.x, t.y, t.z))) for q, t in samples]
    k_corridor(p, samples)
    return p


TRANS_LEN_KC = 3.2


def build_trans_kc():
    """Trans_K_C: the karez (opening "1", upstream) into the crouch tunnels ("2"). The channel deepens into a sump pool where the
    water stands and seeps away (y 0.6 .. 1.3), ends in a sloping lip, then the egg section widens into the crouch ring"""
    p = KPiece('Trans_K_C', 'K')
    n = int(round(TRANS_LEN_KC / 0.1))
    samples = [(Vector((0, TRANS_LEN_KC * i / n, 0)), Vector((0, 1, 0))) for i in range(n + 1)]
    c34 = mk_c34()
    inners, outers, chs = [], [], []
    for pos, _ in samples:
        y = pos.y
        sump = smooth(clamp01((y - 0.55) / 0.35)) * (1 - smooth(clamp01((y - 1.15) / 0.12)))
        end = 1 - smooth(clamp01((y - 1.15) / 0.55))        # the channel's depth goes to nothing over the lip (0.55 m: not steep)
        depth = CH_D + 0.25 * sump if y <= 1.15 else (CH_D + 0.25) * end
        ch = (CH_TOP + 0.06 * sump, CH_BOT + 0.05 * sump, depth)
        t = smooth(clamp01((y - 1.6) / 0.9))
        k = mk_karez(K_HW, K_H, K_R, ch=ch)
        kf = mk_karez(K_HW, K_H, K_R, flat=True)
        inners.append(lerp_profile(k, c34, t))
        outers.append(offset(lerp_profile(kf, c34, t), SHELL + 0.1 * sump))
        chs.append(ch)
    p.path = samples
    p.var = [(K_HW, K_H, 0.0, 0.0)] * len(samples)
    p.ch = chs
    sweep(p.bm, samples, inners, outers, mat=MAT_EARTH, us=tube_u(samples))
    p.socket(samples[0][0], Vector((0, -1, 0)), 'K', u_way=-1)
    p.socket(samples[-1][0], Vector((0, 1, 0)), 'C')
    mark_bed(p)
    return p


# ---------------------------------------------------------------------------------------------------------------------
# K_Side_C_<R|L>: a 4 m gallery with a crouch tunnel leaving through its side wall (user 2026-12-22). Built as solids:
# (earth of the gallery + earth of the stub) - (the gallery's void + the stub's void), one exact boolean, so the stub's
# arch meets the gallery's arch cleanly. The channel runs straight through. Opening "3" is the crouch ring (catalog:
# K_Side_* bone "3" = size C). Tunnel UVs (along / round, as sweep() gives them) are put back on afterwards.

SIDE_Y = 2.0       # where the stub leaves the gallery (its middle)
SIDE_LEN = 2.3     # opening "3" this far from the gallery's centre line


def loft(bm, samples, profiles, shifts=None):
    """A closed solid through per-sample profiles (same point count), both ends capped"""
    rings = []
    for i, (pos, tan) in enumerate(samples):
        p, right = frame_at(pos, tan)
        if shifts:
            p = p + right * shifts[i]
        rings.append([bm.verts.new(v) for v in ring(p, right, profiles[i])])
    n = len(profiles[0])
    for i in range(len(samples) - 1):
        for k in range(n):
            k2 = (k + 1) % n
            bm.faces.new((rings[i][k], rings[i][k2], rings[i + 1][k2], rings[i + 1][k]))
    bm.faces.new(rings[0])
    bm.faces.new(list(reversed(rings[-1])))


def _profile_uv_param(points, tv, q):
    """tv of the nearest point to q (2D) on the closed polyline points"""
    best, val = 1e9, 0.0
    n = len(points)
    for i in range(n):
        a = Vector(points[i])
        b = Vector(points[(i + 1) % n])
        ab = b - a
        L2 = ab.length_squared
        t = 0.0 if L2 < 1e-12 else max(0.0, min(1.0, (q - a).dot(ab) / L2))
        d = (a + ab * t - q).length
        if d < best:
            best, val = d, tv[i] + (tv[(i + 1) % n] - tv[i]) * t
    return best, val


def _tunnel_uvs(bm, tubes):
    """tubes: one list per tube part of rings [(origin, right, axis, u_at_origin, profile)] (the gallery: one ring per sample).
    Every vertex takes the tube whose wall it lies on (nearest), its u from the distance along that tube and v from the
    nearest ring's profile (as sweep() does); faces whose corners fall on different tubes keep box UVs (finish())"""
    tu, tv, tuv = uv_layers(bm)
    prepared = []
    for rings in tubes:
        rs = []
        for origin, right, axis, u0, prof in rings:
            pts, crown = with_mids(prof, mid_edges(prof))
            rs.append((origin, right, axis, u0, pts, profile_v(pts, crown)))
        prepared.append(rs)
    owner = {}
    for v in bm.verts:
        best = None
        for k, rs in enumerate(prepared):
            r = min(rs, key=lambda q: abs((v.co - q[0]).dot(q[2])))       # the ring nearest along the tube
            origin, right, axis, u0, pts, vals = r
            rel = v.co - origin
            d, val = _profile_uv_param(pts, vals, Vector((rel.dot(right), rel.z)))
            if best is None or d < best[0]:
                best = (d, k, u0 + rel.dot(axis), val)
        if best[0] < 0.35:
            v[tu] = best[2]
            v[tv] = best[3]
            owner[v] = best[1]
    for f in bm.faces:
        ks = {owner.get(v, -1) for v in f.verts}
        f[tuv] = 1 if len(ks) == 1 and -1 not in ks else 0


def build_k_side(side='R'):
    sx = 1.0 if side == 'R' else -1.0
    p = KPiece('K_Side_C_%s' % side, 'K')
    samples = path_straight(4.0)
    var = k_variation(p, samples)
    p.path = samples
    p.var = var
    p.ch = [(CH_TOP, CH_BOT, CH_D, cx) for _, _, _, cx in var]
    inners = [mk_karez(hw, H, K_R, ch=ch) for (hw, H, _, _), ch in zip(var, p.ch)]
    outers = [offset(mk_karez(hw, H, K_R, flat=True), SHELL) for hw, H, _, _ in var]
    shifts = [v[2] for v in var]

    earth = bmesh.new()
    loft(earth, samples, outers, shifts)
    ob = to_object(earth, p.name + '_tmp_earth')

    c_in = ring_profile('C')
    c_dir = Vector((sx, 0, 0))
    stub = [(Vector((0, SIDE_Y, 0)) + c_dir * d, c_dir) for d in (0.0, SIDE_LEN * 0.5, SIDE_LEN)]
    stub_earth = bmesh.new()
    loft(stub_earth, stub, [offset(c_in, SHELL)] * len(stub))
    o_stub = to_object(stub_earth, p.name + '_tmp_stub_earth')

    # the voids reach past the ends, so the end faces of the earth open up (no coplanar faces for the boolean)
    ext = [(samples[0][0] - Vector((0, 0.05, 0)), samples[0][1])] + samples + [(samples[-1][0] + Vector((0, 0.05, 0)), samples[-1][1])]
    void = bmesh.new()
    loft(void, ext, [inners[0]] + inners + [inners[-1]], [shifts[0]] + shifts + [shifts[-1]])
    o_void = to_object(void, p.name + '_tmp_void')
    stub_void = bmesh.new()
    loft(stub_void, [(Vector((0, SIDE_Y, 0)), c_dir), (Vector((0, SIDE_Y, 0)) + c_dir * (SIDE_LEN + 0.05), c_dir)], [c_in, c_in])
    o_svoid = to_object(stub_void, p.name + '_tmp_stub_void')

    for cutter, op in ((o_stub, 'UNION'), (o_void, 'DIFFERENCE'), (o_svoid, 'DIFFERENCE')):
        m = ob.modifiers.new(op.lower(), 'BOOLEAN')
        m.operation = op
        m.solver = 'EXACT'
        m.object = cutter
    dg = bpy.context.evaluated_depsgraph_get()
    me = bpy.data.meshes.new_from_object(ob.evaluated_get(dg))
    for o in (ob, o_stub, o_void, o_svoid):
        bpy.data.objects.remove(o)
    p.bm.from_mesh(me)
    bpy.data.meshes.remove(me)
    for f in p.bm.faces:
        f.material_index = MAT_EARTH

    # the junction edge from the two profiles themselves, every 2 cm. (Before, it came from the boolean's vertices, which left gaps of
    # 30 cm near the foot: there the rounding was uneven and left a crinkle, user 2026-12-23)
    def gallery_x(y, z):
        i = min(range(len(samples)), key=lambda i: abs(samples[i][0].y - y))
        o, right = frame_at(*samples[i])
        xs = []
        prof = inners[i]
        for (x0, z0), (x1, z1) in zip(prof, prof[1:] + prof[:1]):
            if min(z0, z1) <= z <= max(z0, z1) and abs(z1 - z0) > 1e-6:
                xs.append(((x0 + (x1 - x0) * (z - z0) / (z1 - z0)) + shifts[i]) * right.x)
        xs = [x for x in xs if x * sx > 0.05]
        return max(xs, key=abs) if xs else None
    edge = []
    for (t0, z0), (t1, z1) in zip(c_in, c_in[1:] + c_in[:1]):
        n = max(1, int(math.hypot(t1 - t0, z1 - z0) / 0.02))
        for k in range(n):
            t_, z = t0 + (t1 - t0) * k / n, z0 + (z1 - z0) * k / n
            if z < 0.03:
                continue
            x = gallery_x(SIDE_Y + t_, z)
            if x is not None:
                edge.append(Vector((x, SIDE_Y + t_, z)))
    print('junction edge: %d points, z %.2f to %.2f' % (len(edge), min(q.z for q in edge), max(q.z for q in edge)), flush=True)
    p.weight = edge_weight(edge, 0.12, 0.55)
    p.sculpt = round_edge(edge, reach=0.28)

    # tunnel UVs: the gallery (u = y, as tube_u gives a 4 m straight; each ring as swept) and the stub (u = 0 at opening "3")
    gallery = []
    for (pos, tan), prof, sh in zip(samples, inners, shifts):
        o, right = frame_at(pos, tan)
        gallery.append((o + right * sh, right, Vector((0, 1, 0)), pos.y, prof))      # u = y along a 4 m straight
    s_origin, s_right = frame_at(Vector((0, SIDE_Y, 0)), c_dir)
    stub_rings = [(s_origin + c_dir * SIDE_LEN, s_right, -c_dir, 0.0, c_in)]
    _tunnel_uvs(p.bm, [gallery, stub_rings])

    p.socket(samples[0][0], -samples[0][1], u_way=-1)
    p.socket(samples[-1][0], samples[-1][1])
    p.socket(Vector((0, SIDE_Y, 0)) + c_dir * SIDE_LEN, c_dir, 'C')
    p.eyes = [Vector((0, SIDE_Y, 0)) + c_dir * d + Z * h for d in (0.4, 0.9, 1.4, 1.9) for h in (0.3, 0.8, 1.3)]
    mark_bed(p)
    return p


SHAFT_Y = 2.0
SHAFT_R = 0.48
SHAFT_TOP_Z = 2.50


def _cyl_ring(bm, z, r, segs=16, noise_amp=0.0, seed=0.0):
    verts = []
    for i in range(segs):
        a = 2.0 * math.pi * i / segs
        rr = r
        if noise_amp > 0.0:
            rr += noise_amp * (0.6 * math.sin(a * 3.0 + seed) + 0.4 * math.cos(a * 5.0 + seed * 1.7))
        verts.append(bm.verts.new((rr * math.cos(a), SHAFT_Y + rr * math.sin(a), z)))
    return verts


def _cyl_tube_uvs(bm, cy_y=SHAFT_Y, r=SHAFT_R):
    uv = bm.loops.layers.uv.verify()
    for f in bm.faces:
        c = f.calc_center_median()
        ang0 = math.atan2(c.y - cy_y, c.x)
        for l in f.loops:
            ang = math.atan2(l.vert.co.y - cy_y, l.vert.co.x)
            da = (ang - ang0 + math.pi) % (2.0 * math.pi) - math.pi
            l[uv].uv = ((ang0 + da) * r / 32.0, l.vert.co.z / 32.0)


def build_k_shaft():
    """K_Shaft: 4 m karez straight with a vertical 0.96 m air shaft rising from the crown to z = 2.50 m."""
    p = KPiece('K_Shaft', 'K')
    samples = path_straight(4.0)
    var = k_variation(p, samples)
    p.path = samples
    p.var = var
    p.ch = [(CH_TOP, CH_BOT, CH_D, cx) for _, _, _, cx in var]
    inners = [mk_karez(hw, H, K_R, ch=ch) for (hw, H, _, _), ch in zip(var, p.ch)]
    outers = [offset(mk_karez(hw, H, K_R, flat=True), SHELL) for hw, H, _, _ in var]
    shifts = [v[2] for v in var]

    earth = bmesh.new()
    loft(earth, samples, outers, shifts)
    ob = to_object(earth, p.name + '_tmp_earth')

    # Vertical shaft earth collar (z = 1.2 .. SHAFT_TOP_Z)
    shaft_prof_out = [( (SHAFT_R + SHELL) * math.cos(2 * math.pi * k / 16), (SHAFT_R + SHELL) * math.sin(2 * math.pi * k / 16) ) for k in range(16)]
    shaft_prof_in  = [( SHAFT_R * math.cos(2 * math.pi * k / 16), SHAFT_R * math.sin(2 * math.pi * k / 16) ) for k in range(16)]

    def make_cyl_solid(prof, z0, z1, name):
        bm_c = bmesh.new()
        r0 = [bm_c.verts.new((px, SHAFT_Y + py, z0)) for px, py in prof]
        r1 = [bm_c.verts.new((px, SHAFT_Y + py, z1)) for px, py in prof]
        n = len(prof)
        for k in range(n):
            k2 = (k + 1) % n
            bm_c.faces.new((r0[k], r0[k2], r1[k2], r1[k]))
        bm_c.faces.new(list(reversed(r0)))
        bm_c.faces.new(r1)
        bmesh.ops.recalc_face_normals(bm_c, faces=bm_c.faces[:])
        return to_object(bm_c, name)

    o_s_earth = make_cyl_solid(shaft_prof_out, 1.20, SHAFT_TOP_Z, p.name + '_tmp_searth')
    o_s_void  = make_cyl_solid(shaft_prof_in,  0.90, SHAFT_TOP_Z + 0.05, p.name + '_tmp_svoid')

    ext = [(samples[0][0] - Vector((0, 0.05, 0)), samples[0][1])] + samples + [(samples[-1][0] + Vector((0, 0.05, 0)), samples[-1][1])]
    void = bmesh.new()
    loft(void, ext, [inners[0]] + inners + [inners[-1]], [shifts[0]] + shifts + [shifts[-1]])
    o_void = to_object(void, p.name + '_tmp_void')

    for cutter, op in ((o_s_earth, 'UNION'), (o_void, 'DIFFERENCE'), (o_s_void, 'DIFFERENCE')):
        m = ob.modifiers.new(op.lower(), 'BOOLEAN')
        m.operation = op
        m.solver = 'EXACT'
        m.object = cutter
    dg = bpy.context.evaluated_depsgraph_get()
    me = bpy.data.meshes.new_from_object(ob.evaluated_get(dg))
    for o in (ob, o_s_earth, o_void, o_s_void):
        bpy.data.objects.remove(o)
    p.bm.from_mesh(me)
    bpy.data.meshes.remove(me)
    for f in p.bm.faces:
        f.material_index = MAT_EARTH

    gallery = []
    for (pos, tan), prof, sh in zip(samples, inners, shifts):
        o, right = frame_at(pos, tan)
        gallery.append((o + right * sh, right, Vector((0, 1, 0)), pos.y, prof))
    _tunnel_uvs(p.bm, [gallery])
    # Re-project shaft wall faces (above crown z > 1.55) with seam-free cylindrical UV set 1
    uv = p.bm.loops.layers.uv.verify()
    for f in p.bm.faces:
        c = f.calc_center_median()
        if c.z > 1.55 and math.hypot(c.x, c.y - SHAFT_Y) < SHAFT_R + 0.12:
            ang0 = math.atan2(c.y - SHAFT_Y, c.x)
            for l in f.loops:
                ang = math.atan2(l.vert.co.y - SHAFT_Y, l.vert.co.x)
                da = (ang - ang0 + math.pi) % (2.0 * math.pi) - math.pi
                l[uv].uv = ((ang0 + da) * SHAFT_R / 32.0, l.vert.co.z / 32.0)

    p.socket(samples[0][0], -samples[0][1], u_way=-1)
    p.socket(samples[-1][0], samples[-1][1])
    # the edge where the shaft breaks through the crown: on the shaft's wall, at the gallery's arch height there
    edge = []
    for k in range(96):
        a = 2 * math.pi * k / 96
        x, y = SHAFT_R * math.cos(a), SHAFT_Y + SHAFT_R * math.sin(a)
        i = min(range(len(samples)), key=lambda i: abs(samples[i][0].y - y))
        prof = inners[i]
        z = max((q[1] + (r[1] - q[1]) * ((x - shifts[i]) - q[0]) / (r[0] - q[0]) for q, r in zip(prof, prof[1:] + prof[:1])
                 if min(q[0], r[0]) <= x - shifts[i] <= max(q[0], r[0]) and abs(r[0] - q[0]) > 1e-6), default=1.6)
        edge.append(Vector((x, y, z)))
    we = edge_weight(edge, 0.05, 0.4)
    p.weight = lambda co: we(co) * (smooth(clamp01((SHAFT_TOP_Z - 0.06 - co.z) / 0.4)) if co.z > 1.9 else 1.0)       # the rim fits the segments
    p.sculpt = round_edge(edge, reach=0.2)
    p.eyes = [Vector((0, SHAFT_Y, h)) for h in (0.6, 1.3, 1.9, 2.3)]
    mark_bed(p)
    return p


def build_shaft_seg(height=2):
    """Karez_ShaftSeg_<H>: stackable vertical air-shaft tube (z = 0..H, centered at X=0, Y=0)."""
    from mathutils import noise as mnoise
    p = KPiece('Karez_ShaftSeg_%d' % height, 'K')
    segs = 32
    nz = int(round(height / 0.125))
    r_in, r_out = SHAFT_R, SHAFT_R + SHELL
    in_rings, out_rings = [], []
    for zi in range(nz + 1):
        z = height * zi / nz
        # Smoothly taper irregularities to 0 at bottom (z=0) and top (z=height) so stacked segments snap seamlessly
        edge_t = min(z, height - z) / 0.25
        env = clamp01(edge_t)
        env = env * env * (3.0 - 2.0 * env)
        in_ring, out_ring = [], []
        for k in range(segs):
            a = 2.0 * math.pi * k / segs
            ca, sa = math.cos(a), math.sin(a)
            pt = Vector((ca * 0.9, sa * 0.9, z * 0.85))
            n_macro = mnoise.noise(pt * 1.4 + Vector((2.1, 4.7, 1.3)))
            n_med = mnoise.noise(pt * 3.8 + Vector((7.3, 1.9, 5.5)))
            ledge = 0.35 * math.sin(z * 5.5 + 1.8 * n_macro)
            disp = env * (0.05 + 0.06 * n_macro + 0.026 * n_med + 0.02 * ledge)
            ri = r_in + min(0.16, max(0.0, disp))          # only outwards since 2026-12-23: the collar slides inside the bore
            in_ring.append(p.bm.verts.new((ri * ca, ri * sa, z)))
            out_ring.append(p.bm.verts.new((r_out * ca, r_out * sa, z)))
        in_rings.append(in_ring)
        out_rings.append(out_ring)
    for zi in range(nz):
        for k in range(segs):
            k2 = (k + 1) % segs
            f_in = p.bm.faces.new((in_rings[zi][k], in_rings[zi][k2], in_rings[zi + 1][k2], in_rings[zi + 1][k]))
            f_in.material_index = MAT_EARTH
            f_in.smooth = True
            f_out = p.bm.faces.new((out_rings[zi][k2], out_rings[zi][k], out_rings[zi + 1][k], out_rings[zi + 1][k2]))
            f_out.material_index = MAT_EARTH
    for k in range(segs):
        k2 = (k + 1) % segs
        p.bm.faces.new((in_rings[0][k2], in_rings[0][k], out_rings[0][k], out_rings[0][k2])).material_index = MAT_EARTH
        p.bm.faces.new((in_rings[-1][k], in_rings[-1][k2], out_rings[-1][k2], out_rings[-1][k])).material_index = MAT_EARTH
    bmesh.ops.recalc_face_normals(p.bm, faces=p.bm.faces[:])
    _cyl_tube_uvs(p.bm, cy_y=0.0, r=SHAFT_R)
    p.no_water = True
    p.path = [(Vector((0, 0, -10.0)), Vector((0, 1, 0)))]
    p.var = [(K_HW, K_H, 0.0, 0.0)]
    p.ch = [(CH_TOP, CH_BOT, CH_D, 0.0)]
    p.eyes = [Vector((0, 0, height * t)) for t in (0.15, 0.5, 0.85)]
    return p


COLLAR_R = 0.465


def build_shaft_collar(name='Karez_ShaftCollar', length=3.3):
    """Karez_ShaftCollar (2026-12-23): the top of the air shaft, always UPRIGHT, its origin on the ground. The spoil mound (Karez_ShaftHead)
    tilts with the slope and sits round it; the collar's thick earth wall closes the wedge between tilted mound and upright shaft.
    It reaches `length` down and telescopes into the top segment (bore 1.5 cm narrower), so any ground height fits without a
    segment sticking out of the ground. The daylight fades down it: its AO runs from 1 at the lip to 0 at 2.4 m.
    The short ones (_25, _17) are for a gallery close under the ground: no segment fits between, and a longer collar would hang into
    the gallery (GZ_TunnelSnapTool.ExtendKarezShaftToSurface picks)"""
    from mathutils import noise as mnoise
    p = KPiece(name, 'K')
    segs = 40
    # (r, z) from the bottom of the bore up over the worn lip and down the outside
    prof = [(COLLAR_R, -length)] + [(COLLAR_R, -length + 0.15 * i) for i in range(1, int(round((length - 0.15) / 0.15)))]
    prof += [(COLLAR_R + 0.015, -0.10), (COLLAR_R + 0.06, -0.03), (0.60, 0.0), (0.72, 0.015), (0.86, -0.01), (1.00, -0.09), (1.08, -0.40),
             (1.08, -1.0), (1.08, -length)]
    rings = []
    for k in range(segs):
        a = 2 * math.pi * k / segs
        ca, sa = math.cos(a), math.sin(a)
        ring_ = []
        for r, z in prof:
            q = Vector((ca, sa, z * 0.9))
            n1, n2 = mnoise.noise(q * 1.3 + Vector((3.3, 1.1, 7.0))), mnoise.noise(q * 3.6 + Vector((0.4, 8.8, 2.0)))
            if r < 0.5 and z < -0.05:         # the bore: into the earth only, nothing at its foot
                e = smooth(clamp01((z + length) / 0.5))
                r += e * min(0.13, max(0.0, 0.045 + 0.055 * n1 + 0.03 * n2))
            elif z > -0.55:
                r += 0.03 * n1 + 0.02 * n2
                z += 0.05 * n1 + 0.025 * n2
            ring_.append(p.bm.verts.new((r * ca, r * sa, z)))
        rings.append(ring_)
    n = len(prof)
    for k in range(segs):
        for i in range(n):
            f = p.bm.faces.new((rings[k][i], rings[(k + 1) % segs][i], rings[(k + 1) % segs][(i + 1) % n], rings[k][(i + 1) % n]))
            f.material_index = MAT_EARTH
            f.smooth = True
    bmesh.ops.recalc_face_normals(p.bm, faces=p.bm.faces[:])
    _cyl_tube_uvs(p.bm, cy_y=0.0, r=SHAFT_R)
    p.no_water = True
    p.all_earth = True
    p.ao_fade = (0.0, -2.4)
    p.path = [(Vector((0, 0, -20.0)), Vector((0, 1, 0)))]
    p.var = [(K_HW, K_H, 0.0, 0.0)]
    p.ch = [(CH_TOP, CH_BOT, CH_D, 0.0)]
    p.eyes = [Vector((0, 0, z)) for z in (-3.0, -2.0, -1.0, -0.3, 0.6)] + [Vector((1.3 * math.cos(a), 1.3 * math.sin(a), 0.5)) for a in (0, 1.05, 2.1, 3.14, 4.2, 5.25)]
    return p


OUT_LEN = 10.8           # right through Cliff_Karez: its bore ends 10.3 m behind the front and vanishes inside this piece's 0.6 m walls
STREAM_END = -5.2        # the streambed runs out of the cave mouth to here


def outlet_z(y):
    """The floor line: a steady fall from the socket (0.10) to the piece's front (0), on down through the cave mouth"""
    return 0.10 * y / OUT_LEN if y >= 0 else 0.045 * y


def outlet_cx(y):
    """The stream wanders in the cave mouth"""
    return 0.0 if y > 0 else 0.22 * math.sin(y * 1.15) * smooth(clamp01(-y / 1.2))


def outlet_half(y):
    """Half width of the streambed strip: wider than the cave's floor inside the rock (its edges are buried in the walls), a
    tapering wet run outside. The cave itself: CAVE in Docs/blender/cliffs/prep_karez_cliff.py"""
    if y > -0.4:
        return 0.78
    if y > -3.2:
        return 0.78 + 0.85 * smooth(clamp01((-0.4 - y) / 2.4))
    return 1.63 - 0.95 * smooth(clamp01((-3.2 - y) / 2.0))


def streambed(piece):
    """The floor of the cave mouth as part of the piece: continues the gallery's floor and channel into the open. No stones in
    it (user rule 2026-12-23: debris prefabs in K_Outlet.et). Its own slot TT_OutletBed (daylight material)"""
    from mathutils import noise as mnoise
    bm = bmesh.new()
    uv = bm.loops.layers.uv.new('UVMap')
    # NO vertex colours: without them MatTerrainObject shows the painted ground everywhere (what we want), and with a white layer on the
    # model the MatRiver water lost its flow in the engine (user 2026-12-23)
    ny, nx = 64, 34
    rows = []
    for i in range(ny + 1):
        y = BED_TOP + (STREAM_END - BED_TOP) * i / ny
        half, cx, z0 = outlet_half(y), outlet_cx(y), outlet_z(y)
        row = []
        for j in range(nx + 1):
            t = 2 * j / nx - 1
            x = half * (0.45 * t + 0.55 * t ** 3) if True else 0
            d = abs(x - cx)
            q = Vector((x, y, 0))
            z = z0 + 0.018 * mnoise.noise(q * 2.3) + 0.008 * mnoise.noise(q * 7.0)
            if d < CH_TOP + 0.02:
                z = z0 - CH_D * (1 - smooth(clamp01((d - CH_BOT * 0.8) / (CH_TOP - CH_BOT * 0.8))))
            z -= 0.22 * smooth(clamp01((abs(t) - 0.80) / 0.20))                     # the edges go under
            z -= 0.07 * smooth(clamp01((y - 0.05) / 0.55))                          # sinks flat under the gallery's floor
            z -= 0.35 * smooth(clamp01((STREAM_END + 0.9 - y) / 0.9))                # and into the ground at the far end
            row.append(bm.verts.new((x, y, z)))
        rows.append(row)
    for i in range(ny):
        for j in range(nx):
            bm.faces.new((rows[i][j], rows[i + 1][j], rows[i + 1][j + 1], rows[i][j + 1]))
    bmesh.ops.triangulate(bm, faces=bm.faces[:])
    bm.normal_update()
    for f in bm.faces:
        n = f.normal
        ax = 2 if abs(n.z) > 0.45 else (0 if abs(n.x) > abs(n.y) else 1)
        u, v_ = [(1, 2), (0, 2), (0, 1)][ax]
        f.smooth = True
        for l in f.loops:
            l[uv].uv = (l.vert.co[u] / 32.0, l.vert.co[v_] / 32.0)
    return bm


BED_TOP = 0.6            # the streambed reaches this far in, under the gallery's floor
RIM_Y = -1.0             # the gallery's front, inside the rock of the cliff's neck


def rim_radius(rim, y, x, z):
    """Distance from the axis (0, z0) to the cliff's surface in the direction of (x, z), at y (Docs/blender/cliffs/measure_karez_rim.py)"""
    ys = rim['y']
    f = max(0.0, min(len(ys) - 1.001, (y - ys[0]) / (ys[1] - ys[0])))
    a = (math.degrees(math.atan2(z - rim['z0'], x)) % 360) / rim['deg']
    i, j = int(f), int(a)
    n = len(rim['r'][0])
    r0, r1 = ((1 - (a - j)) * row[j % n] + (a - j) * row[(j + 1) % n] for row in (rim['r'][i], rim['r'][i + 1]))
    return r0 + (r1 - r0) * (f - i)


def rim_fit(rim, prof, y):
    """The gallery's section fitted to the rock (user 2026-12-23: no step at the joint): at RIM_Y under the cliff's surface, coming
    through it at a very flat angle along a ragged line round y -0.7, 30 mm in front of it from y -0.4 on (less: the rock pokes through in shards), then over 1.4 m into the
    gallery's own section. The floor sinks flat under the streambed. prof: x is mirrored (the path runs along -y)"""
    from mathutils import noise as mnoise
    if y >= 1.5:
        return prof
    own = smooth(clamp01((y - 0.1) / 1.4))
    out = []
    for px, z in prof:
        x = -px
        if z <= 0.001:                                      # floor and channel
            out.append((px, z - 0.07 * smooth(clamp01((0.5 - y) / 0.5)) - 0.08 * smooth(clamp01(-y / 0.4))))
            continue
        dz = z - rim['z0']
        r = math.hypot(x, dz)
        rc = rim_radius(rim, min(y, 0.1), x, z)
        lift = -0.015 + 0.045 * smooth(clamp01((y + 0.88 + 0.22 * mnoise.noise(Vector((x * 2.2, 3.7, z * 2.2)))) / 0.45))
        if y < 0.1:                                         # the front edge under the rock whichever way the rock flares there
            deep = max(rim_radius(rim, y + d, x, z) for d in (-0.4, -0.3, -0.2, -0.1, 0.0)) + 0.16
            f = 1 - smooth(clamp01((y - RIM_Y - 0.02) / 0.16))
            rc, lift = rc + (deep - rc) * f, lift * (1 - f)
        rn = max(r - 0.12, min(r + 0.8, rc - lift))
        k = (rn + (r - rn) * own) / r
        out.append((-x * k, rim['z0'] + dz * k))
    return out


def build_k_outlet():
    """K_Outlet: 10.8 m of gallery behind a cave mouth in a cliff (Cliff_Karez_*, prep_karez_cliff.py). Socket "1" (upstream) at y 10.8, outside the
    cliff's back (until 2026-12-23 it was at 4.5, inside an open bore that looked like the entrance from behind),
    z 0.10. The front (RIM_Y) sits INSIDE the rock and the walls
    come out of the cliff's surface flat, see rim_fit (until 2026-12-23 they started behind the cliff's rim: a step). The streambed and the water run on out through the cave to y STREAM_END (2026-12-23: before,
    the piece ended in the cliff face, in a cliff carved for another size)"""
    p = KPiece('K_Outlet', 'K')
    import json
    rim = json.load(open(os.path.join(HERE, 'outlet_rim.json')))
    at_ = lambda y: (Vector((0.0, y, outlet_z(y))), Vector((0.0, -1.0, 0.0)))
    back = [at_(OUT_LEN - (OUT_LEN - 1.5) * i / 37) for i in range(38)] + [at_(1.5 - 0.1 * i) for i in range(1, 16)]
    front = [at_(-0.08 * i) for i in range(1, int(-RIM_Y / 0.08) + 1)] + [at_(RIM_Y)]
    samples = back + front
    var = k_variation(p, back) + [(K_HW, K_H, 0.0, -outlet_cx(q.y)) for q, _ in front]
    p.path, p.var = samples, var
    p.ch = [(CH_TOP, CH_BOT, CH_D, cx) for _, _, _, cx in var]
    inners, outers = [], []
    for (pos, _), (hw, H, _, _), ch in zip(samples, var, p.ch):
        inners.append(rim_fit(rim, mk_karez(hw, H, K_R, ch=ch), pos.y))
        # in front of y 0 thinner, to stay inside the rock
        ring = offset(mk_karez(hw, H, K_R, flat=True), SHELL - 0.3 * smooth(clamp01(-pos.y / 0.4)))
        if pos.y < 0.1:                                 # never inside the section (it opens wide at the front edge)
            for q, (ix, iz) in enumerate(inners[-1]):
                (ox, oz), zc = ring[q], rim['z0']
                ro, ri = math.hypot(ox, oz - zc), math.hypot(ix, iz - zc)
                if ro < ri + 0.2:
                    ring[q] = type(ring[q])((ox * (ri + 0.2) / ro, zc + (oz - zc) * (ri + 0.2) / ro))
        outers.append(ring)
    sweep(p.bm, samples, inners, outers, mat=MAT_EARTH, shifts=[v[2] for v in var], us=tube_u(samples))
    p.socket(samples[0][0], -samples[0][1], u_way=-1)
    mark_bed(p)
    p.weight = lambda co: smooth(clamp01((co.y - 0.25) / 0.6))        # the hidden front keeps its shape
    p.fine_weight = lambda co: smooth(clamp01((co.y + 0.6) / 1.6))    # pick marks and pebbles fade in behind the seam with the rock
    p.ao_mul = lambda co: 0.23 + 0.77 * smooth(clamp01((co.y - 1.8) / 1.4))      # the cliff's own AO round the opening is 0.22 (measured)
    p.deep = 3.0             # behind this: TT_EarthDeep, no daylight (the outlet's joint and the gaps between its probes shone as rings)
    p.eyes = [Vector((x, y, z)) for y in (-0.6, -0.2) for x in (-0.3, 0.3) for z in (0.4, 1.2)]
    out = [(Vector((0.0, -0.15 * i, outlet_z(-0.15 * i))), Vector((0.0, -1.0, 0.0))) for i in range(1, int(-STREAM_END / 0.15) - 3) if -0.15 * i < RIM_Y - 0.05]
    # frame_at's right for a tangent of -y is -x: the wander is mirrored for the channel record
    # the last 1.6 m: the water gets narrower and sinks into the gravel (before: a hard straight edge)
    last = out[-1][0].y
    left = [smooth(clamp01((q.y - last) / 1.6)) for q, _ in out]
    out = [(Vector((0.0, q.y, q.z - 0.16 * (1 - f))), t) for (q, t), f in zip(out, left)]
    p.stream = (samples + out, p.ch + [(CH_TOP * (0.25 + 0.75 * f), CH_BOT * (0.25 + 0.75 * f), CH_D, -outlet_cx(q.y)) for (q, _), f in zip(out, left)], var + [(K_HW, K_H, 0.0, 0.0)] * len(out))
    p.extra = streambed
    return p


def k_set():
    return [lambda: build_k_straight(4), lambda: build_k_curve('L'), lambda: build_k_curve('R'), build_trans_kc,
            lambda: build_k_side('R'), lambda: build_k_side('L'),
            build_k_shaft, lambda: build_shaft_seg(2), lambda: build_shaft_seg(4), build_shaft_collar,
            lambda: build_shaft_collar('Karez_ShaftCollar_25', 2.5), lambda: build_shaft_collar('Karez_ShaftCollar_17', 1.7),
            build_k_outlet]


exec(compile(open(os.path.join(HERE, 'karez_detail.py'), encoding='utf-8').read(), 'karez_detail.py', 'exec'))


def k_export(piece):
    objs = k_finish(piece)
    if KZ_BAKE and not getattr(piece, 'no_bake', False):
        os.makedirs(KZ_OUT, exist_ok=True)
        me = objs[0].data
        bake_piece(piece, objs[0], KZ_OUT)
        if getattr(piece, 'deep', None):
            me.materials.append(bpy.data.materials.get('TT_EarthDeep') or bpy.data.materials.new('TT_EarthDeep'))
            inner = [i for i, m in enumerate(me.materials) if m.name in ('TT_Earth', 'TT_KarezBed')]
            for q in me.polygons:
                if q.material_index in inner and q.center.y > piece.deep:
                    q.material_index = len(me.materials) - 1
    bpy.ops.object.select_all(action='DESELECT')
    for o in objs:
        o.select_set(True)
    bpy.context.view_layer.objects.active = objs[0]
    os.makedirs(KZ_OUT, exist_ok=True)
    path = os.path.join(KZ_OUT, piece.name + '.fbx')
    bpy.ops.export_scene.fbx(filepath=path, use_selection=True, object_types={'MESH', 'EMPTY'}, use_mesh_modifiers=True,
                             mesh_smooth_type='EDGE', add_leaf_bones=False, bake_anim=False, path_mode='AUTO')
    me = objs[0].data
    per = {}
    for poly in me.polygons:
        per[me.materials[poly.material_index].name] = per.get(me.materials[poly.material_index].name, 0) + 1
    print('%s: %d triangles %s, %d openings -> %s' % (piece.name, len(me.polygons), per, len(piece.sockets), path), flush=True)
    for o in objs:
        data = o.data
        bpy.data.objects.remove(o)
        if data and data.users == 0:
            bpy.data.meshes.remove(data)


def run():
    for b in k_set():
        piece = b()
        if KZ_ONLY and not any(s in piece.name for s in KZ_ONLY):
            piece.bm.free()
            continue
        k_export(piece)
    print('karez exported', flush=True)


if globals().get('KZ_NORUN'):
    pass
else:
    run()

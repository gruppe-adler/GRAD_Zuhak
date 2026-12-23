"""Room definitions for the three-Tripo-reference round (2026-12-21): the plan outlines, niches, cuts and the metadata the
pipeline needs (fire pit, niche centres for the mask, props with their floor positions, the apertures a ray may leave by).

Loaded by rn_build.py after the tunnel kit builder was exec'd into the same namespace (SkewRoom, extrude, arched, ccw_plan,
inset, bmesh, Vector, math ... are all names from that builder).

  alcove   : TT_Room_Alcove    - larger, tunnel-connectable, shady. Reference: "ancient alcove" (rock niche shelf, plank-covered
                                 floor pit). The niche is a Buddha-statue niche misused as a sleeping nook / store.
  dwelling : TT_Room_CliffDwelling - faces the outer cliff wall (open mouth to daylight) and has one tunnel opening behind.
                                 Reference: "desert cave dwelling" (cave mouth in a cliff, fire pit, soot-black ceiling crack).
The third reference, "survival shelter", is a log bunk bed: it is a prop (rn_props.py), not a room.
"""


def pointed_niche(wall_point, into, width, z0, height, depth, flare=0.0, steps=12):
    """A lancet / ogee headed niche (Buddha-statue niche shape): straight sides up to a third of the height, then a pointed arch.
    Starts 0.1 m inside the room. flare: how much wider the back is than the mouth (a niche that undercuts)."""
    into = Vector(into).normalized()
    across = into.cross(Z).normalized()
    r = width / 2
    spring = z0 + (height - z0) * 0.38
    outline = [(-r, z0), (r, z0)]
    for i in range(steps + 1):
        t = i / steps
        x = r * (1 - t ** 1.75) ** 0.72
        outline.append((x, spring + (height - spring) * t))
    # the left half mirrored back down
    left = [(-x, z) for x, z in reversed(outline[2:-1])]
    ring_pts = outline[:2] + outline[2:] + left
    bm = bmesh.new()
    rings = []
    for d, grow in ((-0.1, 1.0), (depth, 1.0 + flare / max(r, 0.1))):
        base = Vector((wall_point[0], wall_point[1], 0)) + into * d
        rings.append([bm.verts.new(base + across * x * grow + Z * z) for x, z in ring_pts])
    n = len(ring_pts)
    for i in range(n):
        j = (i + 1) % n
        bm.faces.new((rings[0][i], rings[0][j], rings[1][j], rings[1][i]))
    bm.faces.new(rings[0])
    bm.faces.new(list(reversed(rings[1])))
    return bm


def loft(profile, base, into, d0, d1, s0=1.0, s1=1.0, lift=0.0):
    """A prism/loft along 'into' from depth d0 to d1 (profile: (x across, z up) points around, scaled s0 at d0 and s1 at d1)"""
    into = Vector(into).normalized()
    across = into.cross(Z).normalized()
    bm = bmesh.new()
    rings = []
    for d, s in ((d0, s0), (d1, s1)):
        p = Vector((base[0], base[1], 0)) + into * d
        rings.append([bm.verts.new(p + across * x * s + Z * (z * s + lift)) for x, z in profile])
    n = len(profile)
    for i in range(n):
        j = (i + 1) % n
        bm.faces.new((rings[0][i], rings[0][j], rings[1][j], rings[1][i]))
    bm.faces.new(rings[0])
    bm.faces.new(list(reversed(rings[1])))
    return bm


class Spec:
    """What the pipeline needs besides the mesh"""
    def __init__(self):
        self.mask_niches = []      # (centre, radius): the 'plaster' layer (mask B)
        self.mask_soot = []        # (centre, radius): the soot layer (mask G) round the fire / smoke crack
        self.props = []            # dicts: model, wall/floor anchor in room space, yaw degrees (about +Z), note
        self.apertures = []        # (centre xy, out xy, half width, height): ways a ray may legally leave the room
        self.fire = None
        self.interior_pts = []     # points inside the air, for the ray tests
        self.camera = {}           # preview cameras (eye, target)
        self.open_to_sky_side = False
        self.dirt_blobs = []       # (centre, radius, strength): the soot (DIRT mask, R channel), inside
        self.dirt_streak = None    # (exit point, out dir, along dir, height): soot streak on the outer face above the flue exit
        self.flue = None           # dict(points=[...], radius): the bored channel, for the ray test and the pipe prop
        self.windows = []          # dicts: wall, t, size, sill: window openings (each gets its own tarp prop)


def tube(points, radius, seg=16):
    """A closed round bore along a polyline (points: Vector list). Rings are perpendicular to the segment direction at each end; an elbow is made
    by two overlapping tubes, so call it once per straight run."""
    bm = bmesh.new()
    rings = []
    a, b = Vector(points[0]), Vector(points[1])
    d = (b - a).normalized()
    u = d.cross(Z)
    u = u.normalized() if u.length > 1e-4 else Vector((1, 0, 0))
    v = d.cross(u).normalized()
    for p in (a, b):
        rings.append([bm.verts.new(p + (u * math.cos(2 * math.pi * k / seg) + v * math.sin(2 * math.pi * k / seg)) * radius) for k in range(seg)])
    for i in range(seg):
        j = (i + 1) % seg
        bm.faces.new((rings[0][i], rings[0][j], rings[1][j], rings[1][i]))
    bm.faces.new(rings[0])
    bm.faces.new(list(reversed(rings[1])))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    return bm


def sphere_bm(c, radius, seg=16):
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=seg, v_segments=seg // 2 + 1, radius=radius)
    bmesh.ops.translate(bm, vec=Vector(c), verts=bm.verts[:])
    return bm


def wall_pt(room, i, t, out=0.0):
    return room.on_wall(i, t, out)


# ---------------------------------------------------------------------------------------------------------------------
# 1. The alcove

def alcove():
    r = SkewRoom('TT_Room_Alcove')
    P = [(-3.6, -2.6), (0.4, -3.3), (3.9, -2.2), (4.3, 0.9), (2.6, 3.2), (-0.8, 3.6), (-3.9, 2.1), (-4.4, -0.6)]
    H = [2.7, 2.9, 2.6, 3.0, 2.8, 3.3, 2.7, 2.6]
    r.outline(P, H, crown=(0.3, 0.2, 3.55), r=0.4)
    sp = Spec()
    # --- the statue niche in the long back wall (wall 4), used as a sleeping / storage nook: a halo recess, the niche itself
    #     (floor raised to a 0.5 m sleeping ledge), and a deep inner nook
    a, b, along, n = r.wall(4)
    c = a.lerp(b, 0.5)
    halo = pointed_niche(wall_pt(r, 4, 0.5), (n.x, n.y, 0), 2.5, 0.0, 2.85, 0.2)
    r.cut(halo)
    r.cut(pointed_niche(wall_pt(r, 4, 0.5), (n.x, n.y, 0), 1.75, 0.5, 2.55, 0.62, flare=0.1))
    r.cut(pointed_niche(wall_pt(r, 4, 0.5), (n.x, n.y, 0), 1.15, 0.52, 2.1, 1.25))
    sp.mask_niches.append((Vector((c.x + n.x * 0.5, c.y + n.y * 0.5, 1.5)), 1.9))
    # a lamp niche each side of it, a shelf niche (the reference's pot shelf) in wall 2, one in wall 5
    r.niche(4, 0.17, 0.32, 1.3, 0.4, 0.24)
    r.niche(4, 0.83, 0.32, 1.3, 0.4, 0.24)
    r.niche(2, 0.45, 0.85, 0.85, 0.85, 0.5)
    r.niche(5, 0.3, 0.5, 1.0, 0.55, 0.35)
    for i, t, z in ((4, 0.17, 1.5), (4, 0.83, 1.5), (2, 0.45, 1.3), (5, 0.3, 1.25)):
        q = wall_pt(r, i, t)
        nn = r.wall(i)[3]
        sp.mask_niches.append((Vector((q.x + nn.x * 0.2, q.y + nn.y * 0.2, z)), 0.75))
    # --- floor pit (a cistern / cold store) covered with planks: the planks are a separate prop
    pit = [Vector(p) for p in [(-2.15, -1.05), (-0.85, -1.3), (-0.55, -0.15), (-1.95, 0.15)]]
    r.cut_late(extrude(ccw_plan(pit), -0.45, 0.06, 0.08))
    cx, cy = sum(p.x for p in pit) / 4, sum(p.y for p in pit) / 4
    sp.props.append(dict(model='Room_LatrinePit', pos=(cx, cy, 0.0), yaw=-8.0, abs=True, size=(1.8, 1.6, 0.5), note='sculpted earthen latrine pit'))
    sp.props.append(dict(model='Room_PitCover', pos=(cx, cy, 0.0), yaw=-8.0, abs=True, size=(1.1, 1.8, 0.1), note='squat-latrine plank frame over the pit'))
    # --- an earth pillar breaks the line between the two openings, a bench along the south wall, a second step by the nook
    r.pillar([(0.75, -0.7), (1.85, -1.0), (2.15, 0.1), (1.2, 0.75), (0.55, 0.25)], bevel=0.2)
    r.ledge(0, 0.08, 0.55, 0.9, 0.42, 0.07)
    r.ledge(4, 0.12, 0.3, 0.8, 0.22, 0.05)
    # --- the openings
    r.opening(1, 0.5)
    r.opening(6, 0.5)
    # --- the bunk bed (survival shelter reference) stands in the east end, its head to the wall
    sp.props.append(dict(model='Room_BunkLog', pos=(3.0, 0.1, 0.0), yaw=-7.4, size=(1.1, 2.1, 1.8),
                         note='log bunk bed, from the survival shelter reference'))
    for i, t in ((4, 0.17), (4, 0.83)):          # the lamp niches blacken the wall above them
        q = wall_pt(r, i, t)
        nn = r.wall(i)[3]
        sp.dirt_blobs.append((Vector((q.x + nn.x * 0.15, q.y + nn.y * 0.15, 1.9)), 0.8, 0.9))
    sp.interior_pts = [(-3.0, -0.6, 1.2), (-0.2, -2.3, 1.2), (0.2, 2.2, 1.2), (3.2, -0.9, 1.2), (3.3, 2.0, 1.2), (-2.6, 1.2, 1.2), (0.1, 1.0, 1.2), (-1.4, -2.2, 1.2)]
    sp.camera = dict(overview=((-3.2, -1.9, 1.5), (c.x, c.y, 1.2)), overview2=((3.2, 1.7, 1.55), (-2.0, -0.4, 0.9)),
                     close_niche=(None, None), pit=((-1.2, -0.45, 1.4), (-1.35, -0.5, 0.0)))
    sp.niche_wall = (4, 0.5)
    return r, sp


# ---------------------------------------------------------------------------------------------------------------------
# 2. The cliff-facing dwelling

def dwelling_v1():
    """the first version (2026-12-21): two rock windows with hanging tarps, box-block facade. RN_DWELL=v1 builds it."""
    r = SkewRoom('TT_Room_CliffDwelling')
    P = [(-2.7, -2.2), (0.6, -2.6), (3.0, -1.6), (3.3, 1.4), (0.9, 2.9), (-2.0, 2.6), (-3.2, 0.2)]
    H = [2.5, 2.65, 2.4, 2.55, 2.35, 2.6, 2.45]
    r.outline(P, H, crown=(0.1, 0.3, 2.95), r=0.4)
    sp = Spec()
    sp.open_to_sky_side = True
    a, b, along, n = r.wall(0)          # the front wall: faces the cliff outside
    c = a.lerp(b, 0.46)
    out = Vector((n.x, n.y, 0)).normalized()
    # --- the door opening to the outside (the door itself is a prop the user already has and stays out of the model): 1.3 m wide, 2.25 m
    #     high, rounded head, plain flat jambs and a level threshold so a frame can sit in it; it runs straight through the 0.6 m shell
    prof = [(-0.65, 0.0), (-0.67, 0.9), (-0.64, 1.8), (-0.46, 2.12), (0.0, 2.27), (0.46, 2.12), (0.63, 1.8), (0.66, 0.9), (0.65, 0.0)]
    prof = list(reversed(prof))
    r.cut_late(loft(prof, c, out, -0.25, SHELL + 2.4, 1.0, 1.0, lift=-0.012))      # late: the shell builder grows a block round every early cut (that made boxes in front of the door)
    sp.apertures.append((Vector((c.x + out.x * 0.2, c.y + out.y * 0.2)), Vector((out.x, out.y)), 0.75, 2.4))
    sp.door = dict(pos=(c.x + out.x * 0.3, c.y + out.y * 0.3, 0.0), out=(out.x, out.y), width=1.3, height=2.25)
    # --- the porch / terrace in front of it: a ledge of the cliff that slopes off, its top level with the floor at the mouth
    q = [Vector((c.x, c.y)) + along * dx + n * dy for dx, dy in [(-2.7, 0.2), (2.4, 0.2), (3.1, 2.1), (1.5, 3.1), (-0.8, 3.3), (-2.9, 2.2)]]
    r.add(extrude(ccw_plan(q), -1.4, [0.0, 0.0, -0.22, -0.32, -0.38, -0.25], 0.14))
    # --- cliff mass standing above the shell. The facade (walls 0 and 1 and the corner round them) is the outer cliff face: it is built from
    #     a base block plus many angular boulders of different size sticking out of it (ledges, overhangs, buttresses) so it has no flat plane
    #     and no straight edge; the other sides only need to disappear into the rock.
    rng = random.Random(14)
    mass_out = inset(r.corners, SHELL - 0.04)
    pts = []
    for k, p in enumerate(mass_out):
        pts.append(Vector((p.x + rng.uniform(-0.35, 0.35), p.y + rng.uniform(-0.35, 0.35))))
    r.add(extrude(ccw_plan(pts), r.height + 0.22, [5.2, 6.0, 5.5, 6.2, 5.0, 5.8, 5.3][:len(pts)], 0.35))
    door_t = 0.46

    def block(cx, cy, cz, hx, hd, hz, yaw, tilt):
        """an angular rock block (a jittered box, tilted a little): hx along the wall, hd out of the wall, hz high"""
        bmr = bmesh.new()
        bmesh.ops.create_cube(bmr, size=2.0)
        for v in bmr.verts:
            x, y, z = v.co.x * hx, v.co.y * hd, v.co.z * hz
            x += rng.uniform(-0.22, 0.22) * hx
            z += rng.uniform(-0.26, 0.26) * hz
            y += rng.uniform(-0.05, 0.05)
            z += y * math.sin(tilt) * 0.4
            v.co = Vector((cx + x * math.cos(yaw) - y * math.sin(yaw), cy + x * math.sin(yaw) + y * math.cos(yaw), cz + z))
        bmesh.ops.recalc_face_normals(bmr, faces=bmr.faces[:])
        return bmr

    rows = [1.5, 2.7, 3.9, 5.0]
    fire_x = Vector((0.3, -0.2))                   # keep the stretch of face round the flue exit free of blocks: a plain face the soot streak can run up
    zx_ = 4.35
    for wi in ((0, 1, 6, 2) if not os.environ.get('RN_NOROCKS') else ()):
        wa_, wb_, wal_, wn_ = r.wall(wi)
        L_ = (wb_ - wa_).length
        for zr in rows:
            x_ = -0.5 if wi in (0, 1) else 0.0
            while x_ < L_ + (0.5 if wi in (0, 1) else -0.4):
                tall = rng.random() < 0.28                    # a narrow, tall fracture block between the slabs
                hx = rng.uniform(0.35, 0.6) if tall else rng.uniform(0.5, 1.4)
                hz = rng.uniform(0.95, 1.5) if tall else rng.uniform(0.32, 0.8)
                hd = rng.uniform(0.34, 0.6)
                t = (x_ + hx) / L_
                z0 = zr + rng.uniform(-0.55, 0.55)
                z0 = min(z0, 4.6 + hz)                       # every block overlaps the base mass (whose lowest top is 4.9): nothing floats
                keep = True
                if wi == 0 and abs(t - door_t) * L_ < 1.2 + hx and z0 - hz < 2.8:
                    keep = False
                if wi == 0 and abs((x_ + hx) - (fire_x - wa_).dot(wal_)) < hx + 0.85 and z0 + hz > zx_ - 1.3 and z0 - hz < 7.5:
                    keep = False
                if wi == 1 and min(abs(t - 0.25), abs(t - 0.75)) * L_ < 0.95 + hx and z0 - hz < 2.45 and z0 + hz > 0.9:
                    keep = False
                if keep and (wi in (0, 1) or rng.random() < 0.55):
                    q = wa_ + wal_ * (x_ + hx) if wi in (0, 1) else wa_.lerp(wb_, 0.5) + wal_ * (x_ + hx - L_ * 0.5)
                    off = hd + 0.08 + rng.uniform(0.0, 0.1)
                    r.add(block(q.x + wn_.x * off, q.y + wn_.y * off, z0, hx, hd, hz, math.atan2(wal_.y, wal_.x) + rng.uniform(-0.2, 0.2), rng.uniform(-0.3, 0.3)))
                x_ += hx * rng.uniform(1.0, 1.5)
    # --- inside: fire pit (a shallow bowl), a soot fissure up the ceiling over it, a raised sleeping ledge, lamp niches
    fire = Vector((0.3, -0.2))
    bw_ = bmesh.new()                       # a shallow bowl: walls lean outwards going up (nothing undercut), a flat bottom, an open top above the floor
    ring_lo = [bw_.verts.new((fire.x + 0.40 * math.cos(2 * math.pi * k / 9 + 0.3), fire.y + 0.36 * math.sin(2 * math.pi * k / 9 + 0.3), -0.16)) for k in range(9)]
    ring_hi = [bw_.verts.new((fire.x + 0.58 * math.cos(2 * math.pi * k / 9 + 0.3), fire.y + 0.53 * math.sin(2 * math.pi * k / 9 + 0.3), 0.07)) for k in range(9)]
    for k in range(9):
        k2 = (k + 1) % 9
        bw_.faces.new((ring_lo[k], ring_lo[k2], ring_hi[k2], ring_hi[k]))
    ring_md = [bw_.verts.new((fire.x + 0.20 * math.cos(2 * math.pi * k / 9 + 0.3), fire.y + 0.18 * math.sin(2 * math.pi * k / 9 + 0.3), -0.16)) for k in range(9)]
    cen = bw_.verts.new((fire.x, fire.y, -0.16))
    for k in range(9):                      # the bottom is cut into a centre fan and a ring of quads: small faces survive the rounding and the deformation
        k2 = (k + 1) % 9
        bw_.faces.new((cen, ring_md[k2], ring_md[k]))
        bw_.faces.new((ring_md[k], ring_md[k2], ring_lo[k2], ring_lo[k]))
    bw_.faces.new(ring_hi)
    bmesh.ops.recalc_face_normals(bw_, faces=bw_.faces[:])
    r.cut_late(bw_)
    sp.fire = (fire.x, fire.y, 0.0)
    # --- the chimney: a real flue bored from the ceiling over the fire up into the cliff mass and out of the cliff face (0.135 m radius for
    #     a 0.125 m stove pipe), light-tight: the pipe prop fills it. Cut late, after the cliff mass is added.
    FR = 0.135
    zc, zx = 2.0, 4.35                       # floor of the bore (inside the room air) / height of the exit on the face
    RB = 0.22                                # centre-line radius of the elbow (the pipe prop bends the same way)
    p_top = Vector((fire.x, fire.y, zx))
    dist_wall = (Vector((a.x, a.y)) - Vector((fire.x, fire.y))).dot(Vector((out.x, out.y)))      # fire to the front wall plane along 'out'
    d_exit = dist_wall + SHELL + 1.5        # ends 0.35 m beyond the nominal face: the face is irregular, the cut must open on it
    o3 = Vector((out.x, out.y, 0))
    path = [Vector((fire.x, fire.y, zc)), p_top - Z * RB]
    for k in range(1, 7):                    # quarter circle, vertical -> towards 'out'
        ang = math.radians(90 * k / 6)
        path.append(p_top - Z * RB + Z * (RB * math.sin(ang)) + o3 * (RB * (1 - math.cos(ang))))
    path.append(Vector((fire.x + out.x * d_exit, fire.y + out.y * d_exit, zx)))
    for q0, q1 in zip(path[:-1], path[1:]):
        if (q1 - q0).length > 1e-3:
            r.cut_late(tube([q0, q1], FR))
    for q in path[1:-1]:
        r.cut_late(sphere_bm(q, FR))
    sp.flue = dict(radius=FR, points=[tuple(q) for q in path], out=(out.x, out.y), d_exit=d_exit, zc=zc, zx=zx, bend_r=RB, origin=(fire.x, fire.y, zc))
    # --- two window openings in wall 1 (each gets its own tarp prop)
    wa, wb, walong, wn = r.wall(1)
    for t in (0.25, 0.75):
        wc = wa.lerp(wb, t)
        wprof = [(-0.47, 0.0), (0.47, 0.0), (0.5, 0.55), (0.3, 0.76), (-0.3, 0.76), (-0.5, 0.55)]
        wprof = [(x, z) for x, z in wprof]
        wo = Vector((wn.x, wn.y, 0)).normalized()
        r.cut_late(loft(list(reversed(wprof)), wc, wo, -0.2, SHELL + 1.8, 1.0, 1.15, lift=1.05))
        sp.windows.append(dict(wall=1, t=t, center=(wc.x, wc.y, 1.05), out=(wo.x, wo.y), along=(walong.x, walong.y), width=0.98, height=0.76))
        sp.apertures.append((Vector((wc.x + wo.x * 0.1, wc.y + wo.y * 0.1)), Vector((wo.x, wo.y)), 0.6, 1.9))
        sp.props.append(dict(model='Room_TarpWindow' + 'AB'[len(sp.windows) - 1], pos=(wc.x - wo.x * 0.04, wc.y - wo.y * 0.04, 1.05), yaw=math.degrees(math.atan2(-wo.x, wo.y)),
                             size=(1.16, 0.1, 1.0), abs=True, note='blue/grey plastic sheet hung inside the window, nailed to a batten'))
    yaw_out = math.degrees(math.atan2(-out.x, out.y))        # a prop's local +Y turned to point out of the cliff
    sp.props.append(dict(model='Room_StovePipe', pos=(fire.x, fire.y, zc), yaw=yaw_out, size=(0.3, 0.3, 0.3), abs=True,
                         note='bent sheet-metal stove pipe, runs in the bored flue from over the fire to outside the cliff face'))
    # --- soot: over the hearth and round the flue's mouth in the ceiling (DIRT mask), a streak up the outer face above the exit
    sp.dirt_blobs.append((Vector((fire.x, fire.y, 2.55)), 2.0, 1.0))
    sp.dirt_blobs.append((Vector((fire.x, fire.y, 2.9)), 1.0, 1.0))
    sp.dirt_blobs.append((Vector((fire.x, fire.y, 0.0)), 1.0, 0.8))
    sp.dirt_streak = (Vector((fire.x + out.x * (dist_wall + SHELL + 0.35), fire.y + out.y * (dist_wall + SHELL + 0.35), zx)), Vector((out.x, out.y, 0)), Vector((along.x, along.y, 0)).normalized(), 2.6)
    sp.mask_soot.append((Vector((fire.x, fire.y + 0.2, 2.6)), 1.9))
    sp.mask_soot.append((Vector((fire.x, fire.y, 0.0)), 1.1))
    r.ledge(2, 0.15, 0.82, 1.0, 0.4, 0.07)                 # the sleeping ledge along the east wall
    r.ledge(5, 0.2, 0.78, 0.7, 0.28, 0.05)
    r.niche(3, 0.5, 0.36, 1.2, 0.42, 0.25)
    r.niche(6, 0.55, 0.5, 1.0, 0.55, 0.32)
    r.niche(5, 0.5, 0.4, 1.2, 0.45, 0.25)
    for i, t, z in ((3, 0.5, 1.4), (6, 0.55, 1.3), (5, 0.5, 1.4)):
        q = wall_pt(r, i, t)
        nn = r.wall(i)[3]
        sp.mask_niches.append((Vector((q.x + nn.x * 0.2, q.y + nn.y * 0.2, z)), 0.7))
    # --- the way into the tunnel system, behind
    r.opening(4, 0.5)
    sp.props.append(dict(model='Room_FireRing', pos=(fire.x, fire.y, 0.0), yaw=0.0, size=(1.2, 1.2, 0.2), note='stone ring round the fire bowl'))
    sp.interior_pts = [(-1.8, -0.9, 1.2), (1.9, -0.6, 1.2), (-1.4, 1.6, 1.2), (1.9, 1.6, 1.2), (0.1, 1.0, 1.2), (-2.2, 0.2, 1.2), (0.9, -1.3, 1.2)]
    sp.camera = dict(overview=((-0.2, 2.0, 1.55), (c.x, c.y, 1.2)), overview2=((2.1, -1.0, 1.5), (-2.0, 1.0, 1.0)))
    sp.mouth = (c, out, along)
    sp.flue_exit_dir = out
    return r, sp


exec(open(os.path.join(ADDON, 'Docs', 'blender', 'rooms_new', 'rn_dwelling2.py'), encoding='utf-8').read(), globals())
ROOMS = {'alcove': alcove, 'dwelling': dwelling_v1 if E('RN_DWELL') == 'v1' else dwelling}

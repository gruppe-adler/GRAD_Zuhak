"""Doorway fillet for the reworked TT rooms (exec'd by rw_room.py and rw_check.py).

A kit room's doorway is two meshes: the room (its wall, and the hole cut 0.04 m wider than the ring) and a separate tube from the
wall's face to the joint (tunnelkit_build_rooms.Room.build). Where they meet there was a hard 90 degree edge plus a 4 cm ledge
(the tube's start cap). Rounding cannot run over two meshes, so the fillet is made by hand, in the door's cross-section
(d: distance out from the ring profile, t: depth behind the wall's base line).

RW_DOOR_MODE=dive (default):
  - the tube carries the whole fillet: its first 0.6 m is re-spaced so its rings run round a quarter circle of radius DOOR_R
    (kit depth 0.16 at the fillet's end, DOOR_LIP proud of the wall, 0.32 / 0.34 at 30 / 60 degrees, 0.47 on the reveal, 0.6 unchanged)
  - the circle is sheared onto the room's real wall (found by ray), so over the lintel and at the jambs' feet, where the wall
    is the hall's 45 degree ceiling / floor bevel, it still runs tangent from the reveal onto that bevel
  - its start ring (the start cap's inner edge) goes DIVE past the fillet's end and DIVE behind the wall (checked against the
    room by ray), so the tube crosses the wall at about 45 degrees and the line where the two meet is clean; the lip and the cap
    sit further back in the earth
  - the room is pushed ROOM_BEHIND behind the tube wherever the fillet covers it (never past the fillet's end)
  - the floor of the doorway is left alone (the fillet fades out towards it); nothing changes within 0.6 m of the joint plane
RW_DOOR_MODE=flush: the first try (tube start laid flat on the wall, room laid along the same circle 0.04 m further out). The two
meshes met almost tangentially there and the wall's unevenness showed as a row of teeth along the doorway.
"""
import math
from mathutils import Vector
from mathutils.bvhtree import BVHTree

DOOR_R = 0.2           # fillet radius at the jambs and the lintel
DOOR_EXT = 0.03        # the tube's start ring runs on along the wall by this much past the fillet's end
DOOR_SPAN = 0.6        # the tube is reshaped only this far behind the wall (it is 1.2 m long)
G_KNOTS = [(0.0, 0.0), (0.16, 0.0586), (0.32, 0.2), (0.34, 0.215), (0.6, 0.6)]
NBINS = 48
DOOR_LOD_KEEP = set()  # vertex indices of the tubes' start rings (inner and outer edge of the start cap): the LODs keep them
DOOR_LOD_KEEP2 = set()  # the tubes' first 0.36 m (start cap, flare, the lip's step)
_Z = Vector((0, 0, 1))


def _ss(a, b, x):
    t = min(max((x - a) / (b - a), 0.0), 1.0)
    return t * t * (3 - 2 * t)


def mk_profile(hw, H, r, nf=4, na=6):
    """tunnelkit_build_clear.mk_profile: flat floor, fillet r into the wall, straight wall, elliptical shoulder, flat crown"""
    cr = min(0.3, hw * 0.45)
    zws = r + 0.55 * (H - r)
    right = []
    for k in range(nf + 1):
        a = math.radians(-90 + 90 * k / nf)
        right.append((hw - r + r * math.cos(a), r + r * math.sin(a)))
    right.append((hw, zws))
    for i in range(1, na + 1):
        a = math.radians(90 * i / na)
        right.append((cr + (hw - cr) * math.cos(a), zws + (H - zws) * math.sin(a)))
    left = [(-x, z) for x, z in reversed(right)]
    return right + left


PROF = [Vector(p) for p in mk_profile(0.8, 2.2, 0.3)]        # ring 'S'
SEGL = [(PROF[(i + 1) % len(PROF)] - PROF[i]).length for i in range(len(PROF))]
PERIM = sum(SEGL)


def prof_query(q):
    """signed distance from the ring profile (outside +), arc length of the nearest point, outward normal there (2D)"""
    best = None
    acc = 0.0
    n = len(PROF)
    for i in range(n):
        a, b = PROF[i], PROF[(i + 1) % n]
        ab = b - a
        k = max(0.0, min(1.0, (q - a).dot(ab) / ab.length_squared))
        c = a + ab * k
        dd = (q - c).length
        if best is None or dd < best[0]:
            best = (dd, acc + k * SEGL[i], c, ab)
        acc += SEGL[i]
    inside = False
    for i in range(n):
        a, b = PROF[i], PROF[(i + 1) % n]
        if (a.y > q.y) != (b.y > q.y):
            if a.x + (q.y - a.y) * (b.x - a.x) / (b.y - a.y) > q.x:
                inside = not inside
    d = -best[0] if inside else best[0]
    ab = best[3].normalized()
    nrm = Vector((ab.y, -ab.x))          # counter-clockwise profile: outward is to the right of the edge
    return d, best[1], nrm


def G(t):
    for (a, ga), (b, gb) in zip(G_KNOTS, G_KNOTS[1:]):
        if t <= b:
            return ga + (gb - ga) * (max(t, a) - a) / (b - a)
    return t


def fn(x):
    """depth of the quarter circle (radius 1, tangent to the wall at x=0, to the reveal at x=1): how far out from the ring"""
    if x <= 0.0:
        return 1.0
    if x >= 1.0:
        return 0.0
    return 1.0 - math.sqrt(max(0.0, 1.0 - (1.0 - x) ** 2))


def door_frames(sockets):
    fr = []
    for sp, out in sockets:
        base = sp - out * 1.2
        base = Vector((base.x, base.y, 0.0))
        fr.append((base, out, _Z.cross(out)))
    return fr


def islands(bm):
    isl = {}
    cur = 0
    for v in bm.verts:
        if v in isl:
            continue
        st = [v]
        isl[v] = cur
        while st:
            u = st.pop()
            for e in u.link_edges:
                o = e.other_vert(u)
                if o not in isl:
                    isl[o] = cur
                    st.append(o)
        cur += 1
    return isl


def fillet_doors_flush(bm, sockets, R0=DOOR_R, log=print):
    """RW_DOOR_MODE=flush (first try, 2026-12-22): the tube's start ring laid flat on the wall; the two meshes crossed almost
    tangentially there and the wall's own unevenness showed as a row of teeth along the doorway"""
    bm.verts.ensure_lookup_table()
    bm.normal_update()
    isl = islands(bm)
    size = {}
    for i in isl.values():
        size[i] = size.get(i, 0) + 1
    room_id = max(size, key=size.get)
    room_v = [v for v in bm.verts if isl[v] == room_id]
    room_f = [f for f in bm.faces if isl[f.verts[0]] == room_id]
    rep, junction, tube_verts = [], [], set()
    for di, (base, out, lat) in enumerate(door_frames(sockets)):
        def loc(p):
            rel = p - base
            return rel.dot(out), Vector((rel.dot(lat), p.z))

        # the tube: not the room, starts at the wall, ends at the joint
        span = {}
        for v in bm.verts:
            i = isl[v]
            if i == room_id:
                continue
            t, q = loc(v.co)
            if abs(q.x) > 1.6:
                continue
            lo, hi, c = span.get(i, (9.0, -9.0, 0))
            span[i] = (min(lo, t), max(hi, t), c + 1)
        cands = [(c, i) for i, (lo, hi, c) in span.items() if -0.05 < lo < 0.05 and 1.1 < hi < 1.26]
        if not cands:
            rep.append(dict(door=di, error='no tube found'))
            continue
        tube_id = max(cands)[1]
        tube = [v for v in bm.verts if isl[v] == tube_id]
        DOOR_LOD_KEEP2.update(v.index for v in tube if loc(v.co)[0] < 0.36)
        tube_verts |= set(tube)
        # the rim: how deep the room's wall stands at the hole's edge, per bin round the profile
        bins = [[] for _ in range(NBINS)]
        rq = {}
        for v in room_v:
            t, q = loc(v.co)
            if not (-0.8 < t < 0.7):
                continue
            d, s, pn = prof_query(q)
            if d > R0 + 0.3:
                continue
            rq[v] = (t, d, s, pn)
            if -0.5 < t < 0.3 and 0.0 <= d <= 0.09 and pn.y > -0.9:
                bins[int(s / PERIM * NBINS) % NBINS].append(t)
        raw = [min(b) if b else None for b in bins]
        tw = []
        for i in range(NBINS):
            near = [raw[(i + k) % NBINS] for k in (-1, 0, 1) if raw[(i + k) % NBINS] is not None]
            tw.append(sorted(near)[len(near) // 2] if near else None)

        def tw_at(s):
            x = s / PERIM * NBINS - 0.5
            i0 = math.floor(x)
            f = x - i0
            a, b = tw[i0 % NBINS], tw[(i0 + 1) % NBINS]
            if a is None and b is None:
                return None
            if a is None:
                return b
            if b is None:
                return a
            return a + (b - a) * f

        def r_at(pn):
            return R0 * _ss(-0.97, -0.75, pn.y)

        # 1. the tube. Its start ring: the vertices of the start cap (the faces at the wall end that face the room)
        cap_v = set()
        for f in bm.faces:
            if isl[f.verts[0]] == tube_id and f.normal.dot(-out) > 0.7 and all(loc(w.co)[0] < 0.06 for w in f.verts):
                cap_v.update(f.verts)
        tq = {}
        start_in, start_out = [], []
        moved_t = 0
        for v in tube:
            t, q = loc(v.co)
            if t > door_span + 1e-4:
                continue
            d, s, pn = prof_query(q)
            R = r_at(pn)
            tws = tw_at(s)
            if R < 1e-3 or tws is None:
                continue
            k = R / R0
            pn3 = lat * pn.x + _Z * pn.y
            inner = v.normal.dot(pn3) < 0.0
            tstart = max(tws, 0.0) + 0.006
            tn = tstart + G(t) * (1.0 - tstart / DOOR_SPAN)
            if v in cap_v:
                tn = tstart
            fl = R * fn((tn - tws) / R)
            if v in cap_v:
                fl += DOOR_EXT * k * _ss(-0.03, 0.0, tws)
                (start_in if inner else start_out).append(v)
                if not inner:
                    tn += 0.03
            v.co = v.co + out * ((tn - t) * k) + pn3 * fl
            tq[v] = (s, pn, R, tws, inner)
            moved_t += 1
        # 2. the room's edge of the hole along the quarter circle
        moved_r = 0
        zone = []
        for v, (t, d, s, pn) in rq.items():
            R = r_at(pn)
            tws = tw_at(s)
            if R < 1e-3 or tws is None or d < -0.03 or d > R + 0.15:
                continue
            a, b = d - 0.04, t - tws
            wgt = _ss(-0.12, -0.04, b)              # the room's face in front of the wall plane (floor, coves) stays
            if wgt <= 0.0:
                continue
            if a > b:
                if a >= R:
                    a2, b2 = a, b
                else:
                    phi = (math.pi / 4) * (1.0 - a / R)
                    a2, b2 = R * (1.0 - math.sin(phi)), R * (1.0 - math.cos(phi)) + b * (a / R)
            else:
                if b >= R:
                    a2, b2 = a, b
                else:
                    phi = math.pi / 2 - (math.pi / 4) * (1.0 - b / R)
                    a2, b2 = R * (1.0 - math.sin(phi)) + a * (b / R), R * (1.0 - math.cos(phi))
            tn = tws + b2
            tstart = max(tws, 0.0) + 0.006
            shift = 0.04 * (1.0 - _ss(tstart - 0.01, tstart + 0.04, tn)) * (1.0 - _ss(R, R + 0.12, a2))
            dn = a2 + 0.04 - shift
            pn3 = lat * pn.x + _Z * pn.y
            v.co = v.co + (out * (tn - t) + pn3 * (dn - d)) * wgt
            zone.append((v, R, tws))
            moved_r += 1
        # 3. the room behind the tube where the tube covers it; the tube's start ring behind the room
        tube_in_faces = [f for f in bm.faces if isl[f.verts[0]] == tube_id and all(w in tq and tq[w][4] for w in f.verts)]
        pushed, start_fix, start_max = 0, 0, 0.0
        for rnd in range(3):
            tv = {}
            polys = []
            for f in tube_in_faces:
                polys.append([tv.setdefault(w, len(tv)) for w in f.verts])
            order = sorted(tv, key=tv.get)
            bvh_t = BVHTree.FromPolygons([w.co for w in order], polys)
            sgn_ref = 0
            for f in tube_in_faces[:200]:
                s_, pn_ = tq[f.verts[0]][0], tq[f.verts[0]][1]
                sgn_ref += 1 if f.normal.dot(lat * pn_.x + _Z * pn_.y) < 0 else -1
            flip = -1.0 if sgn_ref < 0 else 1.0              # inner faces must face the tube's air
            for v, R, tws in zone:
                t, q = loc(v.co)
                d, s, pn = prof_query(q)
                tstart = max(tws, 0.0) + 0.006
                if d > R + DOOR_EXT - 0.02 or t < tstart + 0.003:
                    continue
                hit = bvh_t.find_nearest(v.co, 0.35)
                if hit[0] is None:
                    continue
                n = hit[1] * flip
                if (v.co - hit[0]).dot(n) > -0.015:
                    # straight back from the tube's face there (not onto the nearest point, which can lie off to the side and
                    # turn the room's faces over)
                    h2 = bvh_t.ray_cast(v.co + n * 0.2, -n, 0.6)
                    depth = (h2[0] - v.co).dot(-n) if h2[0] is not None else (hit[0] - v.co).dot(-n)
                    v.co = v.co - n * (depth + 0.018)
                    pushed += 1
            rv = {}
            rp = []
            for f in room_f:
                rp.append([rv.setdefault(w, len(rv)) for w in f.verts])
            bvh_r = BVHTree.FromPolygons([w.co for w in sorted(rv, key=rv.get)], rp)
            for v in start_in:
                t, q = loc(v.co)
                hit = bvh_r.ray_cast(v.co - out * 0.6, out, 0.9)
                if hit[0] is None:
                    continue
                th = (hit[0] - base).dot(out)
                if t < th + 0.006:
                    v.co = v.co + out * (th + 0.006 - t)
                    start_fix += 1
                    start_max = max(start_max, th + 0.006 - t)
            for v in start_out:                   # the cap stays tipped back behind its inner edge
                t, _ = loc(v.co)
                ti = min(((w.co - v.co).length, loc(w.co)[0]) for w in start_in)[1] if start_in else t
                if t < ti + 0.02:
                    v.co = v.co + out * (ti + 0.02 - t)
            bm.normal_update()
        junction += [v.co.copy() for v in start_in]
        DOOR_LOD_KEEP.update(v.index for v in start_in + start_out)
        rep.append(dict(door=di, tube_island=tube_id, tube_vertices_moved=moved_t, room_vertices_moved=moved_r,
                        room_pushed_behind_tube=pushed, start_ring=len(start_in), start_pushed_behind_room=start_fix,
                        start_push_max_mm=round(1000 * start_max, 1),
                        rim_depth_m=[None if x is None else round(x, 3) for x in tw]))
        log('door %d: tube island %d, %d tube / %d room vertices moved, %d room pushed behind the tube, start ring %d (%d behind the '
            'room, max %.1f mm)' % (di, tube_id, moved_t, moved_r, pushed, len(start_in), start_fix, 1000 * start_max))
    return rep, junction, room_id, isl


# RW_DOOR_MODE=dive (default): the tube carries the whole fillet and dives into the wall at its start
DIVE = 0.04            # the tube's start ring: this far past the fillet's end along the wall and this far behind the wall
DIVE_OUTER = 0.06      # the tube's outer skin (the lip) this much further back into the earth (it faces away from the room)
ROOM_BEHIND = 0.018    # room vertices under the fillet go this far behind the tube
DOOR_LIP = 0.006       # the fillet's end stands this much proud of the wall, so the tube turns back into it at ~50 degrees and the
#                        line where they meet stays clean (tangent, the two met almost flat and the wall's facets showed through)
FLOOR_UNDER = 0.015    # the room's floor under the doorway's floor goes this much further down
TUBE_V_SCALE = 1.15    # the kit's tube UV1 round the ring: 1.15 / 32 per metre (measured on the kitchen's tubes)
UV_FIX = True          # RW_DOOR_UV 1 (default): the tube's UV1 along it re-measured over the new rings; 2: also round it (the
#                        flared rings are longer; sheared the texture badly over the lintel); 0: the kit's UV1 (stretched)
UV_ROUND = False
# the tube's rings in its first 0.6 m (kit depths) and where each goes: start ring dives, 0.16 on the wall (the fillet's end),
# 0.32 and 0.34 at 30 and 60 degrees round the quarter circle, 0.47 on the reveal, 0.6 unchanged
DIVE_T = [0.0, 0.16, 0.32, 0.34, 0.47, 0.6]
FOOT_FLAT = False      # RW_DOOR_FOOT_FLAT 1: the floor corners' fillet offset sideways only (tried: more faces at the feet
#                        turned over than with the default, along their normal)
SHEAR_K = False        # RW_DOOR_SHEAR_K 1: the shear onto the real wall scaled by the fillet's strength (partial at the feet)
DOOR_FOOT = 0.0        # RW_DOOR_FOOT: the fillet also fades in from the doorway's floor over this height (tried 0.3 / 0.6: the
#                        partly rounded feet stood out over the room's floor bevel as a lip with a dark gap under it). 0: off


def _dive_ab(R, k, tws):
    c30, s30 = math.cos(math.radians(30)), math.sin(math.radians(30))
    return [(R + DIVE * k, DIVE * k), (R, -DOOR_LIP * k), (R * (1 - s30), R * (1 - c30)), (R * (1 - c30), R * (1 - s30)), (0.0, R),
            (0.0, DOOR_SPAN - tws)]


def prof_theta(sq):
    """how far the ring profile has turned at arc length sq, counted from the middle of the floor either way (0 .. pi)"""
    n = len(PROF)
    angs = []
    for i in range(n):
        ab = PROF[(i + 1) % n] - PROF[i]
        nrm = Vector((ab.y, -ab.x)).normalized()
        angs.append(math.atan2(nrm.x, -nrm.y))
    acc = 0.0
    for i in range(n):
        if sq <= acc + SEGL[i] or i == n - 1:
            f = min(max((sq - acc) / SEGL[i], 0.0), 1.0)
            a0 = abs(angs[i])
            # blend towards the next segment over the second half and from the previous over the first half
            if f >= 0.5:
                a1 = abs(angs[(i + 1) % n])
                return a0 + (a1 - a0) * (f - 0.5)
            a1 = abs(angs[i - 1])
            return a0 + (a1 - a0) * (0.5 - f)
        acc += SEGL[i]
    return 0.0


def _interp(ts, vals, t):
    if t <= ts[0]:
        return vals[0]
    for i in range(len(ts) - 1):
        if t <= ts[i + 1]:
            f = (t - ts[i]) / (ts[i + 1] - ts[i])
            return tuple(a + (b - a) * f for a, b in zip(vals[i], vals[i + 1]))
    return vals[-1]


def fillet_doors(bm, sockets, R0=DOOR_R, log=print):
    import os
    if os.environ.get('RW_DOOR_MODE', 'dive') == 'flush':
        return fillet_doors_flush(bm, sockets, R0, log)
    global UV_FIX, UV_ROUND, DOOR_FOOT, FOOT_CLEAN, SHEAR_K, FOOT_FLAT
    DOOR_FOOT = float(os.environ.get('RW_DOOR_FOOT', '0'))
    FOOT_CLEAN = os.environ.get('RW_DOOR_FOOT_CLEAN', '1') == '1'
    SHEAR_K = os.environ.get('RW_DOOR_SHEAR_K', '0') == '1'
    FOOT_FLAT = os.environ.get('RW_DOOR_FOOT_FLAT', '0') == '1'
    UV_FIX = os.environ.get('RW_DOOR_UV', '1') in ('1', '2')
    UV_ROUND = os.environ.get('RW_DOOR_UV', '1') == '2'
    bm.verts.ensure_lookup_table()
    bm.normal_update()
    isl = islands(bm)
    size = {}
    for i in isl.values():
        size[i] = size.get(i, 0) + 1
    room_id = max(size, key=size.get)
    room_v = [v for v in bm.verts if isl[v] == room_id]
    room_f = [f for f in bm.faces if isl[f.verts[0]] == room_id]
    rv0 = {}
    rp0 = []
    for f in room_f:
        rp0.append([rv0.setdefault(w, len(rv0)) for w in f.verts])
    bvh_r0 = BVHTree.FromPolygons([w.co.copy() for w in sorted(rv0, key=rv0.get)], rp0)    # the room before any move
    rep, junction = [], []
    for di, (sp, out) in enumerate(sockets):
        lat = _Z.cross(out)
        span = {}
        for v in bm.verts:
            i = isl[v]
            if i == room_id:
                continue
            rel = v.co - sp
            al = rel.dot(out)
            if abs(rel.dot(lat)) > 1.6:
                continue
            lo, hi, c = span.get(i, (9.0, -9.0, 0))
            span[i] = (min(lo, al), max(hi, al), c + 1)
        cands = [(c, i, lo) for i, (lo, hi, c) in span.items() if -0.06 < hi < 0.06 and -2.5 < lo < -0.9]
        if not cands:
            rep.append(dict(door=di, error='no tube found'))
            continue
        _, tube_id, tube_lo = max(cands)
        tube_len = -tube_lo
        base = Vector((sp.x - out.x * tube_len, sp.y - out.y * tube_len, 0.0))
        if tube_len > 1.24:
            step = tube_len / 8.0
            dive_t = [0.0, step, 2.0 * step, 2.2 * step, 3.0 * step, 4.0 * step]
            door_span = 4.0 * step
        else:
            dive_t = DIVE_T
            door_span = DOOR_SPAN
        t_end_ring = dive_t[1]

        def loc(p):
            rel = p - base
            return rel.dot(out), Vector((rel.dot(lat), p.z))

        tube = [v for v in bm.verts if isl[v] == tube_id]
        DOOR_LOD_KEEP2.update(v.index for v in tube if loc(v.co)[0] < door_span * 0.6)
        bins = [[] for _ in range(NBINS)]
        rq = {}
        for v in room_v:
            t, q = loc(v.co)
            if not (-0.8 < t < 0.7):
                continue
            d, s, pn = prof_query(q)
            if d > R0 + 0.3:
                continue
            rq[v] = (t, d, s, pn)
            if -0.5 < t < 0.3 and 0.0 <= d <= 0.09 and pn.y > -0.9:
                bins[int(s / PERIM * NBINS) % NBINS].append(t)
        raw = [min(b) if b else None for b in bins]
        tw = []
        for i in range(NBINS):
            near = [raw[(i + k) % NBINS] for k in (-1, 0, 1) if raw[(i + k) % NBINS] is not None]
            tw.append(sorted(near)[len(near) // 2] if near else None)

        def tw_at(s):
            x = s / PERIM * NBINS - 0.5
            i0 = math.floor(x)
            f = x - i0
            a, b = tw[i0 % NBINS], tw[(i0 + 1) % NBINS]
            if a is None and b is None:
                return None
            if a is None:
                return b
            if b is None:
                return a
            return a + (b - a) * f

        def _u_foot(q):
            if q.y >= 0.305:
                return 1.0
            if abs(q.x) <= 0.50:
                return 0.0
            return math.asin(min(1.0, max(0.0, (abs(q.x) - 0.50) / 0.30))) / (math.pi / 2)

        def r_at(pn, q=None, z=9.0):
            # 2026-12-22 v2 previews: faded by the profile normal alone, the radius jumped from full to none between two
            # segments of the floor corner's quarter circle, the offset along their normals folded the corner (a dark wedge at
            # every jamb's foot); it now also fades with the height over the doorway's floor (RW_DOOR_FOOT m, 0: off)
            r = R0 * _ss(-0.97, -0.75, pn.y)
            if FOOT_CLEAN and DOOR_FOOT == 0 and not FOOT_FLAT and not SHEAR_K and (q is not None and q.y < 0.305):
                return R0 * _ss(0.0, 1.0, _u_foot(q))
            return r * _ss(0.0, DOOR_FOOT, z) if DOOR_FOOT > 0 else r

        def wall_t(p):
            """depth of the (unmoved) room wall in front of point p, along the door's axis"""
            h = bvh_r0.ray_cast(p - out * 0.7, out, 1.2)
            return None if h[0] is None else (h[0] - base).dot(out)

        cap_v, cap_f = set(), set()
        for f in bm.faces:
            if isl[f.verts[0]] == tube_id and f.normal.dot(-out) > 0.7 and all(loc(w.co)[0] < 0.06 for w in f.verts):
                cap_v.update(f.verts)
                cap_f.add(f)
        # Jamb reference tws at z=0.32 (left and right) so the foot forms a smooth ruled surface to the floor
        _, s_jR, _ = prof_query(Vector((0.8, 0.32)))
        _, s_jL, _ = prof_query(Vector((-0.8, 0.32)))
        tw_jamb = {1: tw_at(s_jR), -1: tw_at(s_jL)}
        uvfix = {}
        # 1. the tube: re-spaced round the quarter circle; the start ring past the fillet's end and behind the wall
        tq = {}
        start_in, start_out, ring_end = [], [], []
        moved_t, start_fix, start_max = 0, 0, 0.0
        for v in tube:
            t, q = loc(v.co)
            if t > door_span + 1e-4:
                continue
            d, s, pn = prof_query(q)
            R = r_at(pn, q, q.y)
            tws = tw_at(s)
            if R < 1e-3 or tws is None:
                continue
            clean_foot = FOOT_CLEAN and DOOR_FOOT == 0 and not FOOT_FLAT and not SHEAR_K and q.y < 0.305
            u = _u_foot(q) if clean_foot else 1.0
            co0 = v.co.copy()
            k = R / R0
            pn3 = lat * pn.x + _Z * pn.y
            if FOOT_FLAT and pn.y < 0.0 and abs(pn.x) > 1e-3:
                # the floor corners: out sideways only (along their own normal the corner was pushed down through the
                # doorway's floor and folded at the jambs' feet)
                pn3 = lat * math.copysign(1.0, pn.x)
            elif clean_foot and abs(q.x) > 1e-3:
                # purely horizontal flare on the floor-corner quarter circle: C1-continuous with the vertical jamb at
                # q.y = 0.30 (where pn = (±1, 0)) and never drives any vertex downward into the floor (z < 0)
                pn3 = lat * math.copysign(1.0, q.x)
            inner = v.normal.dot(pn3) < 0.0
            ab = _dive_ab(R, k, tws)
            ab[-1] = (0.0, door_span - tws)
            a, b = (ab[0] if v in cap_v else _interp(dive_t, ab, t))
            if not inner:
                b += DIVE_OUTER * k * (1.0 - _ss(door_span * 0.58, door_span, t))
            # sheared onto the room's real wall: where it is not upright (the ceiling and floor bevels over the lintel and at
            # the jambs' feet) the circle follows it, still tangent to wall and reveal
            sw = 1.0 if t <= dive_t[4] else max(0.0, (door_span - t) / (door_span - dive_t[4]))
            bw = 0.0
            if sw > 0:
                if clean_foot:
                    # probe the room's 45-deg floor bevel at this vertex's flared horizontal position (or just outside the hole)
                    probe_x = math.copysign(max(abs(q.x) + a, 0.86), q.x) if abs(q.x) > 1e-3 else q.x
                    th = wall_t(base + lat * probe_x + _Z * max(q.y, 0.015))
                else:
                    th = wall_t(v.co + pn3 * (max(a, 0.06) - d))
                if th is not None:
                    bw = min(max(th - tws, -0.45), 0.3)
                    if clean_foot:
                        bw *= _ss(0.08, 0.35, u)
            b += bw * sw * (k if SHEAR_K else 1.0)
            kt = k
            tn = t + (tws + b - t) * kt
            nv = v.co + out * (tn - t) + pn3 * a
            if inner and (v in cap_v or abs(t - t_end_ring) < 0.035):
                th = wall_t(nv)
                if th is not None and abs(th - tws) < 0.25:
                    if v in cap_v and tn < th + DIVE * k * 0.75:          # the start ring stays well behind the wall
                        dt = min(th + DIVE * k * 0.75 - tn, 0.12)
                        nv += out * dt
                        start_fix += 1
                        start_max = max(start_max, dt)
                    elif v not in cap_v and abs(t - t_end_ring) < 0.035 and tn > th - DOOR_LIP * k:   # the fillet's end proud
                        nv -= out * min(tn - th + DOOR_LIP * k, 0.12)
            if v in cap_v:
                (start_in if inner else start_out).append(v)
            elif inner and abs(t - t_end_ring) < 0.035:
                ring_end.append(v)
            v.co = nv
            tq[v] = (s, pn, R, tws, inner)
            moved_t += 1
            if inner and UV_FIX:
                # the kit's UV1 on the tube: u = (depth - tube_len) / 32 along it, v = arc length from the floor's middle / 32
                # round it; the re-spaced, flared rings get the lengths they now have
                P = []
                for j, ((ka, kb), T) in enumerate(zip(ab, dive_t)):
                    bwj = 0.0
                    if j < 5:
                        thj = wall_t(co0 + pn3 * (max(ka, 0.06) - d))
                        if thj is not None:
                            bwj = min(max(thj - tws, -0.45), 0.3)
                    P.append((ka, T + (tws + kb + bwj * (k if SHEAR_K else 1.0) - T) * kt))
                tt = 0.0 if v in cap_v else t
                i0 = max(i for i in range(len(dive_t) - 1) if dive_t[i] <= tt + 1e-9)
                f_ = (tt - dive_t[i0]) / (dive_t[i0 + 1] - dive_t[i0])
                pc = (P[i0][0] + (P[i0 + 1][0] - P[i0][0]) * f_, P[i0][1] + (P[i0 + 1][1] - P[i0][1]) * f_)
                L = math.hypot(P[i0 + 1][0] - pc[0], P[i0 + 1][1] - pc[1])
                L += sum(math.hypot(P[j + 1][0] - P[j][0], P[j + 1][1] - P[j][1]) for j in range(i0 + 1, len(P) - 1))
                uvfix[v] = (-(tube_len - door_span) - L, a * prof_theta(s) * TUBE_V_SCALE if UV_ROUND else 0.0)
        for v in start_out:                   # the cap stays tipped back behind its inner edge
            t, _ = loc(v.co)
            ti = min(((w.co - v.co).length, loc(w.co)[0]) for w in start_in)[1] if start_in else t
            if t < ti + 0.02:
                v.co = v.co + out * (ti + 0.02 - t)
        uv_set = 0
        if uvfix and bm.loops.layers.uv:
            uvl = bm.loops.layers.uv[0]
            for f in bm.faces:
                if isl[f.verts[0]] != tube_id or f in cap_f:
                    continue
                for l in f.loops:
                    if l.vert in uvfix:
                        uu, dv = uvfix[l.vert]
                        l[uvl].uv = (uu / 32.0, l[uvl].uv.y + dv / 32.0)
                        uv_set += 1
        bm.normal_update()
        # 2. the room behind the tube wherever the fillet covers it (never past the fillet's end: there the wall stays and the
        # tube dives behind it, so the two cross at a clear angle)
        tube_in_faces = [f for f in bm.faces if isl[f.verts[0]] == tube_id and all(w in tq and tq[w][4] for w in f.verts)]
        zone = []
        for v, (t, d, s, pn) in rq.items():
            if v.normal.z > 0.75 and v.co.z < 0.12:
                continue
            q_v = Vector(((v.co - base).dot(lat), v.co.z))
            R = r_at(pn, q_v, v.co.z)
            tws = tw_at(s)
            clean_foot = FOOT_CLEAN and DOOR_FOOT == 0 and not FOOT_FLAT and not SHEAR_K and v.co.z < 0.35
            if R < 1e-3 or tws is None:
                continue
            t_min = tws - (0.30 if clean_foot else 0.05)
            if d < R + 0.004 and t > t_min and d > -0.05:
                # near the fillet's end only what really stands in front of the tube (no margin: that tilted the wall there)
                zone.append((v, ROOM_BEHIND - 0.004 if d < 0.96 * R else 0.006))
        pushed = set()
        push_max = 0.0
        for rnd in range(3):
            tv = {}
            polys = []
            for f in tube_in_faces:
                polys.append([tv.setdefault(w, len(tv)) for w in f.verts])
            bvh_t = BVHTree.FromPolygons([w.co for w in sorted(tv, key=tv.get)], polys)
            sgn_ref = 0
            for f in tube_in_faces[:200]:
                pn_ = tq[f.verts[0]][1]
                sgn_ref += 1 if f.normal.dot(lat * pn_.x + _Z * pn_.y) < 0 else -1
            flip = -1.0 if sgn_ref < 0 else 1.0              # inner faces must face the tube's air
            for v, tol in zone:
                hit = bvh_t.find_nearest(v.co, 0.35)
                if hit[0] is None:
                    continue
                n = hit[1] * flip
                rel_ = v.co - hit[0]
                if (rel_ - n * rel_.dot(n)).length > (0.05 if v.co.z < 0.35 else 0.03):      # not over the tube (nearest point on its border, off to one side)
                    continue
                if rel_.dot(n) > -tol:
                    h2 = bvh_t.ray_cast(v.co + n * 0.2, -n, 0.6)
                    depth = (h2[0] - v.co).dot(-n) if h2[0] is not None else (hit[0] - v.co).dot(-n)
                    mv = depth + ROOM_BEHIND
                    if mv > 0:
                        np_ = Vector((n.x, n.y, 0.0)).normalized() if (v.co.z < 0.12 and n.z > 0 and math.hypot(n.x, n.y) > 0.2) else n
                        v.co = v.co - np_ * mv
                        pushed.add(v)
                        push_max = max(push_max, mv)
            bm.normal_update()
        # the room's floor under the doorway's floor (the kit left it 5 mm below; the room's floor relief later pushed it up
        # through the tube's floor in patches): FLOOR_UNDER further down, and kept out of the relief (junction)
        under = []
        thresh = []
        for v in room_v:
            t, q = loc(v.co)
            if -0.35 < t < 0.35 and abs(q.x) < 1.15 and q.y < 0.40:
                thresh.append(v)
            if not (0.02 < t < min(0.95, tube_len - 0.45)):
                continue
            d, s, pn = prof_query(q)
            if pn.y < -0.9 and -0.05 < d < 0.06:
                # not at the doorway's threshold: there the kit's 5 mm stays (deeper showed as a dark crack under the edge)
                v.co = v.co + (lat * pn.x + _Z * pn.y) * FLOOR_UNDER * _ss(0.04, 0.14, t)
                under.append(v)
        bm.normal_update()
        junction += [v.co.copy() for v in start_in + ring_end] + [v.co.copy() for v in pushed] + [v.co.copy() for v in under + thresh]
        DOOR_LOD_KEEP.update(v.index for v in start_in + start_out)
        rep.append(dict(door=di, mode='dive', room_floor_under_tube=len(under), tube_island=tube_id, tube_vertices_moved=moved_t, tube_uv1_corners_set=uv_set, room_vertices_moved=len(pushed),
                        room_pushed_behind_tube=len(pushed), room_push_max_mm=round(1000 * push_max, 1),
                        start_ring=len(start_in), fillet_end_ring=len(ring_end), start_pushed_behind_room=start_fix,
                        start_push_max_mm=round(1000 * start_max, 1),
                        rim_depth_m=[None if x is None else round(x, 3) for x in tw]))
        log('door %d (dive): tube island %d, %d tube vertices moved, %d room pushed behind the tube (max %.1f mm), start ring %d '
            '(%d moved back behind the wall, max %.1f mm), fillet end ring %d' % (di, tube_id, moved_t, len(pushed),
                                                                                   1000 * push_max, len(start_in), start_fix,
                                                                                   1000 * start_max, len(ring_end)))
    return rep, junction, room_id, isl

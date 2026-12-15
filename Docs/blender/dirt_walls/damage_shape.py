"""Dirt walls, damage states, step 1: shapes.

  blender -b --factory-startup --python-exit-code 1 -P damage_shape.py -- <staging_root> <out_dir> <piece,piece,..>

<staging_root> holds work/, work_plaster/, work_xs/, work_xxs/ with the DirtWall_shapes.blend of shape_dirt_walls.py
(read only). A piece is LongL, LongR, ShortL, ... (one half of a long wall) or XS, XXS (a small wall, one piece).
Per piece, <out_dir>/<piece>.blend gets:

  DirtWall_<piece>              intact (a half: closed, with the expansion joint at its inner end)
  DirtWall_<piece>_Cracked      light damage: cracks, a dent, spalled patches, soot, a few fallen clods
  DirtWall_<piece>_BreachedA    crouch hole (sill + debris below, blast cavity above, open at the crown): funnel, mid-wall
  DirtWall_<piece>_BreachedB    crouch hole towards the joint: chimney with a side bulge, gap at the crown stays narrow
  DirtWall_<piece>_Rubble       torn down: stump at the outer end, low trough, small stump at the joint
  HIGH_<piece>, HIGH_<piece>_Cracked   what the normal map of each state is baked from (joint and cracks included)

XS, XSB, XSC and XXS get Cracked, BreachedA and BreachedB (crumbled: lower, not narrower). All coordinates stay in the
frame of the source wall (X along the wall); the export step moves each piece to its origin.
The joint: both halves meet in the plane x = mid exactly. Each half has a narrow V groove along its end (they add up
to one crack ~5 cm wide and ~4.5 cm deep, running over the crown), and the right half's front face and the left half's
back face are drawn in 1.4 cm over the last 45 cm: a small offset, like two sections of a real mud wall.
"""
import json
import math
import os
import random
import sys

import bmesh
import bpy
import numpy as np
from mathutils import Matrix, Vector, noise

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import damage_common as dc
import damage_cracks as cr

ARGS = sys.argv[sys.argv.index("--") + 1:]
STAGE_ROOT, OUT, PIECES = ARGS[0], ARGS[1], ARGS[2].split(",")
S = dc.shape_tools()
HEIGHT = dc.HEIGHT
SILL = S.SILL
JOINT_REACH = 0.45
LOG = lambda m: dc.log("DMG", m)


# ---------------------------------------------------------------- pieces and the joint

class Piece:
    """side -1: left half, +1: right half, 0: a whole small wall."""

    def __init__(self, name, family, side, lo, hi, plaster):
        self.name, self.family, self.side, self.lo, self.hi, self.plaster = name, family, side, lo, hi, plaster
        self.mid = (lo + hi) / 2
        self.xlo = lo if side <= 0 else self.mid
        self.xhi = hi if side >= 0 else self.mid
        self.joint = self.mid if side else None

    @property
    def length(self):
        return self.xhi - self.xlo

    def at(self, dist):
        """x at `dist` metres from the outer end (a half) or from the left end (a whole wall)."""
        return self.xlo + dist if self.side <= 0 else self.xhi - dist

    def dist(self, x):
        return x - self.xlo if self.side <= 0 else self.xhi - x

    def limit_x(self, x, size):
        """Keep debris on its own side of the joint."""
        if self.side < 0:
            return min(max(x, self.xlo - 0.15 + size * 0.5), self.mid - 0.04 - size * 0.55)
        if self.side > 0:
            return max(min(x, self.xhi + 0.15 - size * 0.5), self.mid + 0.04 + size * 0.55)
        return min(max(x, self.lo - 0.35 + size * 0.5), self.hi + 0.35 - size * 0.5)

    def info(self):
        return {"name": self.name, "family": self.family, "side": self.side, "lo": self.lo, "hi": self.hi,
                "mid": self.mid, "xlo": self.xlo, "xhi": self.xhi, "plaster": self.plaster}


def joint_field(P, N, piece, seed):
    """Displacement of the surface along the joint: a V groove along the end and the small offset of the faces.
    Returns (displacement (n, 3), groove weight (n,))."""
    mid, side = piece.mid, piece.side
    off = Vector((seed % 31 * 0.7, 3.1, 7.7))
    u = np.abs(P[:, 0] - mid)
    disp = np.zeros_like(P)
    groove = np.zeros(len(P))
    horiz = np.hypot(N[:, 1], N[:, 2])
    for i in np.nonzero((u < JOINT_REACH) & (horiz > 0.3))[0]:
        n = np.array((0.0, N[i, 1], N[i, 2])) / max(horiz[i], 1e-6)
        z = float(P[i, 2])
        move = np.zeros(3)
        if u[i] < 0.045:
            depth = 0.045 + 0.015 * noise.noise(Vector((z * 2.3, 0.5, 0.0)) + off)
            width = 0.026 + 0.008 * noise.noise(Vector((z * 3.1, 1.5, 0.0)) + off)
            if u[i] < width:
                t = u[i] / width
                move -= n * depth * (1.0 - t) ** 1.35
                groove[i] = 1.0 - t
        # the offset: the right half's front and the left half's back are drawn in
        w = 1.0 - u[i] / JOINT_REACH
        w = w * w * (3 - 2 * w)
        if side > 0 and N[i, 1] < -0.3:
            move[1] += 0.014 * w
        elif side < 0 and N[i, 1] > 0.3:
            move[1] -= 0.014 * w
        disp[i] = move
    return disp, groove


def cap_open_end(ob):
    """Close the cut with a flat cap (slot 1, broken earth); faces inside the groove get slot 1 as well."""
    bm = bmesh.new()
    bm.from_mesh(ob.data)
    edges = [e for e in bm.edges if e.is_boundary]
    filled = bmesh.ops.triangle_fill(bm, edges=edges, use_beauty=True)
    for f in filled["geom"]:
        if isinstance(f, bmesh.types.BMFace):
            f.material_index = 1
    bmesh.ops.triangulate(bm, faces=bm.faces)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bad = sum(not e.is_manifold for e in bm.edges)
    assert bad == 0, f"{ob.name}: {bad} open edges after capping"
    bm.to_mesh(ob.data)
    bm.free()


def make_half(base, piece):
    """One closed half of the wall with the joint worked into its inner end."""
    seed = sum(map(ord, piece.name)) * 31
    bm = bmesh.new()
    bm.from_mesh(base.data)
    bmesh.ops.bisect_plane(bm, geom=bm.verts[:] + bm.edges[:] + bm.faces[:], plane_co=(piece.mid, 0, 0),
                           plane_no=(piece.side, 0, 0), clear_inner=True)
    half = S.duplicate(base, f"DirtWall_{piece.name}")
    bm.to_mesh(half.data)
    bm.free()
    cap_open_end(half)                       # capped while the cut is still flat, then the groove is worked in
    P = dc.mesh_arrays(half.data).astype(np.float64)
    N = dc.smooth_normals(half.data, 10)       # a wide average: the groove runs straight, no saw teeth
    disp, groove = joint_field(P, N, piece, seed)
    half.data.vertices.foreach_set("co", (P + disp).astype(np.float32).ravel())
    half.data.update()
    me = half.data
    idx = np.empty(len(me.loops), np.int32)
    me.loops.foreach_get("vertex_index", idx)
    mat = np.array([p.material_index for p in me.polygons], np.int32)
    mat[(groove[idx].reshape(-1, 3) > 0.35).all(axis=1)] = 1
    me.polygons.foreach_set("material_index", mat)
    me.update()
    return half


def high_part(high, piece, name, fine=0.0):
    """The part of the untouched high mesh that belongs to this piece, as a new object without custom normals."""
    src = S.duplicate(high, "tmp_high")
    if fine:
        S.apply_modifier(src, "REMESH", mode="VOXEL", voxel_size=fine)
    me = src.data
    me.calc_loop_triangles()
    tv = np.empty(len(me.loop_triangles) * 3, np.int32)
    me.loop_triangles.foreach_get("vertices", tv)
    tv = tv.reshape(-1, 3)
    co = dc.mesh_arrays(me).astype(np.float64)
    cx = co[tv][:, :, 0].mean(axis=1)
    keep = np.ones(len(tv), bool)
    if piece.side:
        keep = piece.side * (cx - piece.mid) > -0.03
    sel = tv[keep]
    used, inv = np.unique(sel, return_inverse=True)
    new = bpy.data.meshes.new(name)
    new.vertices.add(len(used))
    new.vertices.foreach_set("co", co[used].astype(np.float32).ravel())
    new.loops.add(len(sel) * 3)
    new.loops.foreach_set("vertex_index", inv.astype(np.int32).ravel())
    new.polygons.add(len(sel))
    new.polygons.foreach_set("loop_start", np.arange(0, len(sel) * 3, 3, dtype=np.int32))
    new.polygons.foreach_set("loop_total", np.full(len(sel), 3, np.int32))
    new.polygons.foreach_set("use_smooth", np.ones(len(sel), bool))
    new.update(calc_edges=True)
    ob = bpy.data.objects.new(name, new)
    bpy.context.scene.collection.objects.link(ob)
    S.remove(src)
    return ob


def displace(ob, field):
    """Move every vertex of `ob` along its smoothed normal by field(P, N) (m, into the surface)."""
    P = dc.mesh_arrays(ob.data).astype(np.float64)
    N = dc.smooth_normals(ob.data)
    d = field(P, N)
    ob.data.vertices.foreach_set("co", (P - N * d[:, None]).astype(np.float32).ravel())
    ob.data.update()


def joint_high(ob, piece):
    if not piece.side:
        return
    P = dc.mesh_arrays(ob.data).astype(np.float64)
    N = dc.smooth_normals(ob.data, 10)
    disp, _ = joint_field(P, N, piece, sum(map(ord, piece.name)) * 31)
    ob.data.vertices.foreach_set("co", (P + disp).astype(np.float32).ravel())
    ob.data.update()


# ---------------------------------------------------------------- debris

def fit_x(piece, ob):
    """Move an object along X until it is on its own side of the joint."""
    xs = [v.co.x for v in ob.data.vertices]
    if piece.side < 0 and max(xs) > piece.mid - 0.02:
        ob.data.transform(Matrix.Translation((piece.mid - 0.02 - max(xs), 0, 0)))
    if piece.side > 0 and min(xs) < piece.mid + 0.02:
        ob.data.transform(Matrix.Translation((piece.mid + 0.02 - min(xs), 0, 0)))
    return ob


def place(piece, pile, ob, x, y, rnd, tilt=0.4, sink=0.28):
    size = max(ob.dimensions.x, ob.dimensions.y)
    pile.drop(ob, piece.limit_x(x, size), y, rnd, tilt, sink)
    return fit_x(piece, ob)      # a rotated clod can reach further than its size said


def soften(ob, rounds, piece):
    """S.soften with the joint plane left alone (its cap has to stay flat)."""
    bm = bmesh.new()
    bm.from_mesh(ob.data)
    zone = {v for f in bm.faces if f.material_index == 1 for v in f.verts}
    for _ in range(3):
        zone |= {e.other_vert(v) for v in zone for e in v.link_edges}
    zone = [v for v in zone if v.co.z > -0.05 and (not piece.side or abs(v.co.x - piece.mid) > 0.03)]
    for _ in range(rounds):
        bmesh.ops.smooth_vert(bm, verts=zone, factor=0.5, use_axis_x=True, use_axis_y=True, use_axis_z=True)
    bm.normal_update()

    def lumps(p):
        cell = noise.voronoi(p * 7.5 + Vector((noise.noise(p * 3.0), 0, noise.noise(p * 3.0 + Vector((4, 1, 7))))),
                             distance_metric="DISTANCE", exponent=2.5)[0]
        return ((0.42 - cell[0]) * 0.05 + noise.noise(p * 5.0) * 0.022 + noise.noise(p * 17.0) * 0.010
                + noise.noise(p * 41.0) * 0.004)

    moves = [(v, v.normal * lumps(v.co)) for v in zone]
    for v, d in moves:
        v.co += d
    bm.to_mesh(ob.data)
    bm.free()


def finish(ob, piece, tag):
    xs = [v.co.x for v in ob.data.vertices]
    if piece.side < 0:
        assert max(xs) <= piece.mid + 2e-3, f"{ob.name}: reaches {max(xs) - piece.mid:.4f} m past the joint"
    if piece.side > 0:
        assert min(xs) >= piece.mid - 2e-3, f"{ob.name}: reaches {piece.mid - min(xs):.4f} m past the joint"
    LOG(f"{ob.name}: {len(ob.data.polygons)} tris, x {min(xs):.3f}..{max(xs):.3f}")


# ---------------------------------------------------------------- cracked

def flat_end(N, P, piece):
    """Normals for displacing: the cap at the joint has to stay in its plane, so there is no X part there."""
    N = N.copy()
    if piece.side:
        near = np.abs(P[:, 0] - piece.mid) < 0.05
        N[near, 0] = 0.0
        N[near] /= np.maximum(np.linalg.norm(N[near], axis=1, keepdims=True), 1e-9)
    return N


def refine_high(ob, plan, passes=2):
    """Cut the edges in and around the cracks and spalls in two (twice), so a crack a centimetre wide is more than a
    triangle wide in the bake source."""
    for k in range(passes):
        P = dc.mesh_arrays(ob.data).astype(np.float64)
        N = dc.smooth_normals(ob.data)
        depth, spall, _ = cr.evaluate(P, N, plan)
        hot = (depth > 1e-4) | (spall > 0.02)
        bm = bmesh.new()
        bm.from_mesh(ob.data)
        bm.verts.ensure_lookup_table()
        edges = [e for e in bm.edges if (hot[e.verts[0].index] or hot[e.verts[1].index]) and e.calc_length() > 0.0075]
        bmesh.ops.subdivide_edges(bm, edges=edges, cuts=1, use_grid_fill=False)
        bmesh.ops.triangulate(bm, faces=[f for f in bm.faces if len(f.verts) > 3])
        bm.to_mesh(ob.data)
        bm.free()
        ob.data.polygons.foreach_set("use_smooth", np.ones(len(ob.data.polygons), bool))
        LOG(f"{ob.name}: refine {k + 1}: {len(edges)} edges cut, {len(ob.data.polygons)} tris")


def cracked(piece, intact, high_j, rnd):
    out = S.duplicate(intact, f"DirtWall_{piece.name}_Cracked")
    margin_outer, margin_joint = (0.60, 0.30) if piece.side else (0.18, 0.18)
    if piece.side <= 0:
        xa, xb = piece.xlo + (margin_outer if piece.side else margin_joint), piece.xhi - margin_joint
    else:
        xa, xb = piece.xlo + margin_joint, piece.xhi - margin_outer
    if xb - xa < 0.25:
        xa, xb = (xa + xb) / 2 - 0.12, (xa + xb) / 2 + 0.12
    plan = cr.plan(rnd, xa, xb, piece.plaster)

    P = dc.mesh_arrays(out.data).astype(np.float64)
    N = dc.smooth_normals(out.data)
    depth, spall, soot = cr.evaluate(P, N, plan)
    out.data.vertices.foreach_set("co", (P - flat_end(N, P, piece) * depth[:, None]).astype(np.float32).ravel())
    out.data.update()
    for name, data in (("spall", spall), ("soot", soot)):
        out.data.attributes.new(name, "FLOAT", "POINT").data.foreach_set("value", data.astype(np.float32))
    LOG(f"{out.name}: crack depth max {depth.max() * 100:.1f} cm, spall {100 * (spall > 0.5).mean():.1f} % of verts, "
        f"soot {100 * (soot > 0.3).mean():.1f} %")
    if not piece.plaster:                  # earth walls: the spalls show the raw earth under the skin
        me = out.data
        idx = np.empty(len(me.loops), np.int32)
        me.loops.foreach_get("vertex_index", idx)
        mat = np.array([p.material_index for p in me.polygons], np.int32)
        mat[(spall[idx].reshape(-1, 3) > 0.55).all(axis=1)] = 1
        me.polygons.foreach_set("material_index", mat)

    # the same field on the bake source, so the cracks are in the normal map
    high_c = S.duplicate(high_j, f"HIGH_{piece.name}_Cracked")
    refine_high(high_c, plan)
    P = dc.mesh_arrays(high_c.data).astype(np.float64)
    N = dc.smooth_normals(high_c.data)
    depth_h, _, _ = cr.evaluate(P, N, plan)
    high_c.data.vertices.foreach_set("co", (P - N * depth_h[:, None]).astype(np.float32).ravel())
    high_c.data.update()

    # a few clods that have come down, below the dent and the spalls
    lo, hi = piece.xlo, piece.xhi
    pile = S.Pile((out,), lo, hi)
    used = []
    d = plan["dent"]
    spots = [(d["x"], d["side"])] + [(sp["x"], sp["side"]) for sp in plan["spalls"]]
    count = 0
    for size, n, slab in ((rnd.uniform(0.17, 0.25), 2, True), (rnd.uniform(0.09, 0.14), 5, False),
                          (rnd.uniform(0.035, 0.07), 14, False)):
        if piece.plaster:
            n = max(2, n // 2)
        for k in range(n):
            x0, side = spots[count % len(spots)]
            count += 1
            used.append(place(piece, pile, S.clod(size * rnd.uniform(0.7, 1.3), rnd, slab=slab or (piece.plaster and k % 2 == 0)),
                              x0 + rnd.gauss(0, 0.28), side * rnd.uniform(0.52, 0.95), rnd,
                              tilt=0.3 if size > 0.1 else 1.2, sink=0.28 if size > 0.1 else 0.35))
    S.join(out, used)
    S.settle(out)
    return out, high_c


# ---------------------------------------------------------------- breaches

FLOOR = 0.55         # m: the sill that stays under a crouch hole (the debris piles against it)
CLEAR = 1.55         # m: the top of the blast cavity (a crouching soldier needs about 1.1 m above the sill)


def crouch_hole(piece, intact, rnd, variant):
    """A hole to crouch through, not a gate: a sill and a pile of debris stay at the bottom, above them a blast funnel
    that only ever widens going up (dirt does not hang over a hole) and opens through the crown.
    A: symmetric funnel in the middle of the wall. B: next to the joint, widening mostly to one side.
    Short halves have no room to widen: near-vertical sides and a lowered, sloping shoulder on the outer post."""
    out = S.duplicate(intact, f"DirtWall_{piece.name}_Breached{variant}")
    L = piece.length
    b = min(0.48, max(0.40, 0.25 * L))                # half the width a soldier needs
    k = min(1.0, max(0.0, ((L - 0.6) / 2 - b) / 0.25))   # a short half has less room for the bulge
    # dirt does not hang over a hole: the opening only ever widens going up (a blast funnel), so every post leans
    # away from it and is thickest at the bottom. A short half has no room to widen, its sides stay near vertical.
    if variant == "A":
        wide_l = wide_r = 0.30 * k
    else:
        wide_l, wide_r = 0.08 * k, 0.30 * k
    lean = 0.10 * (0.3 + 0.7 * k)                         # m per metre of height, even at the narrowest
    top = HEIGHT + 0.5
    zs = np.linspace(FLOOR, top, 12)

    def half(z, wide):
        u = min(1.0, max(0.0, (z - 1.0) / (top - 1.0)))
        u = u * u * (3 - 2 * u)
        return b + lean * (z - FLOOR) + wide * u

    hl = [half(z, wide_l) for z in zs]
    hr = [half(z, wide_r) for z in zs]
    reach_l, reach_r = max(hl), max(hr)
    wall = 0.28 if k >= 0.6 else 0.36                    # wall left beside the funnel (thicker on a short half: no thin spikes)
    near, far = wall + reach_l, L - wall - reach_r       # distances from the outer end that leave that much wall each side
    if variant == "A":
        dist = min(max(0.47 * L, near), far)
    elif piece.side:
        dist = min(far, L - 0.32 - reach_r)            # next to the joint, 32 cm of wall left against it
    else:
        dist = 0.5 * L
    if near > far:
        dist = (near + far) / 2
    cx = piece.at(dist)
    pts_l, pts_r = [], []
    xl, xr = 1e9, -1e9
    for i, z in enumerate(zs):
        xl = min(xl, cx - hl[i] + rnd.uniform(-0.07, 0.06))        # running min / max: no overhang from the ragged edge
        xr = max(xr, cx + hr[i] + rnd.uniform(-0.06, 0.07))
        pts_l.append((xl, float(z)))
        pts_r.append((xr, float(z)))
    # the floor of the cavity: ragged, not a straight cut
    floor = [(pts_r[0][0] - k_ / 4 * (pts_r[0][0] - pts_l[0][0]), FLOOR + rnd.uniform(-0.05, 0.07)) for k_ in range(1, 4)]
    cutter = S.prism(pts_l + pts_r[::-1] + floor, -1.3, 1.3, "cutter")
    S.jagged(cutter, 0.05, 0.09, 3.0)
    S.cut(out, cutter)
    S.remove(cutter)
    if k < 0.6:
        # a short half has no room for a bulge: tear the shoulder off the post on the outer side so the hole does not
        # read as a gate frame (low and ragged at the free end, rising towards the gap)
        sgn = -1.0 if piece.side <= 0 else 1.0
        x_far = piece.at(-0.3)
        x_gap = cx + sgn * 0.25
        z1 = rnd.uniform(1.75, 1.95)                              # height of the post next to the hole
        z0 = z1 - rnd.uniform(0.28, 0.40)                         # lower at the free end: about 45 degrees, not a spike
        pts = [(x_far, z0), (x_far + (x_gap - x_far) * 0.5, z0 + (z1 - z0) * 0.55 + rnd.uniform(-0.04, 0.04)),
               (x_gap, z1), (x_gap, top + 0.4), (x_far, top + 0.4)]
        shoulder = S.prism(pts, -1.3, 1.3, "shoulder")
        S.jagged(shoulder, 0.05, 0.09, 3.0)
        S.cut(out, shoulder)
        S.remove(shoulder)
    S.keep_islands(out, 2500)
    S.grounded_only(out)
    soften(out, 22, piece)
    LOG(f"{out.name}: crouch hole, sill {FLOOR:.2f} m, opening {2 * b:.2f} m at the sill, {hl[-1] + hr[-1]:.2f} m at the crown (funnel, no overhang), centre {dist:.2f} m from the outer end")
    if variant == "A":
        return debris_breach(out, piece, cx, rnd, lumps=7, mid=24, fine=44, heap_h=0.30, spread=1.15)
    return debris_breach(out, piece, cx, rnd, lumps=6, mid=20, fine=40, heap_h=0.34, spread=1.0)


def breach_A(piece, intact, rnd):
    return crouch_hole(piece, intact, rnd, "A")


def breach_B(piece, intact, rnd):
    return crouch_hole(piece, intact, rnd, "B")


def crumble(piece, intact, rnd, variant):
    """Small walls (XS, XSB, XSC, XXS): the upper part crumbles away along a torn line, as wide as before but much
    lower. A: low at the left end, rising to the right. B: the other way round and lower still."""
    out = S.duplicate(intact, f"DirtWall_{piece.name}_Breached{variant}")
    lo, hi = piece.lo, piece.hi
    wide = piece.name != "XXS"
    low, high = ((0.45, 1.30) if wide else (0.40, 1.00)) if variant == "A" else ((0.95, 0.40) if wide else (0.75, 0.35))
    pts = []
    n = 8
    for i in range(n + 1):
        t = i / n
        pts.append((lo - 0.3 + t * (hi - lo + 0.6), max(0.18, low + (high - low) * t ** 1.3 + rnd.uniform(-0.09, 0.12))))
    cutter = S.prism(pts + [(hi + 0.3, HEIGHT + 0.8), (lo - 0.3, HEIGHT + 0.8)], -1.3, 1.3, "cutter")
    S.jagged(cutter, 0.06, 0.11, 2.8)
    S.cut(out, cutter)
    S.keep_islands(out, 1500)
    S.remove(cutter)
    S.grounded_only(out)
    soften(out, 22, piece)
    LOG(f"{out.name}: crumbled, torn line {low:.2f} m at the left end, {high:.2f} m at the right")
    at = piece.lo + (0.25 if variant == "A" else 0.7) * (hi - lo)
    return debris_breach(out, piece, at, rnd, lumps=5, mid=20, fine=40, heap_h=0.26, spread=0.9)


def debris_breach(out, piece, cx, rnd, lumps, mid, fine, heap_h, spread):
    mound = S.heap(piece.limit_x(cx, 1.4), 0.62 * spread + 0.1, 0.95, heap_h, rnd, "heap")
    fit_x(piece, mound)
    pile = S.Pile((out, mound), piece.xlo, piece.xhi)
    used = [mound]
    for i in range(lumps):
        x = cx + rnd.choice((-1, 1)) * rnd.uniform(0.5, 0.95) * spread
        used.append(place(piece, pile, S.clod(rnd.uniform(0.26, 0.44), rnd, slab=i % 3 == 0), x,
                          S.side_of(i) * rnd.uniform(0.55, 1.3), rnd))
    for i in range(mid):
        x, y = cx + rnd.gauss(0, 0.5 * spread), S.side_of(i) * min(1.5, abs(rnd.gauss(0, 0.75)))
        used.append(place(piece, pile, S.clod(rnd.uniform(0.11, 0.22), rnd), x, y, rnd))
    for i in range(fine):
        x, y = cx + rnd.gauss(0, 0.6 * spread), S.side_of(i) * min(1.7, abs(rnd.gauss(0, 0.9)))
        used.append(place(piece, pile, S.clod(rnd.uniform(0.045, 0.09), rnd, pebble=i % 7 == 0), x, y, rnd, 1.2, 0.35))
    S.join(out, used)
    S.settle(out)
    return out


# ---------------------------------------------------------------- rubble

def rubble(piece, intact, rnd):
    out = S.duplicate(intact, f"DirtWall_{piece.name}_Rubble")
    lo, hi, L = piece.xlo, piece.xhi, piece.length
    n = 9
    line = []
    for i in range(n):
        s = i / (n - 1)                                  # 0 at the outer end (left end of a whole wall), 1 at the joint
        outer = 1.25 if piece.side else 0.9
        inner = 0.70 if piece.side else 0.9
        z = (0.16 + (outer * HEIGHT / 2.6 - 0.16) * max(0.0, 1.0 - s / 0.42) ** 2.2
             + (inner - 0.16) * max(0.0, (s - 0.60) / 0.40) ** 2.2 + rnd.uniform(-0.08, 0.16))
        x = piece.at(s * L) if piece.side else lo + s * L
        line.append((x, max(0.14, z)))
    line.sort()
    far = (lo - 0.3, hi + 0.3)
    line = [(far[0], line[0][1])] + line + [(far[1], line[-1][1])]
    cutter = S.prism(line + [(far[1], HEIGHT + 0.8), (far[0], HEIGHT + 0.8)], -1.3, 1.3, "cutter")
    S.jagged(cutter, 0.06, 0.11, 2.6)
    S.cut(out, cutter)
    S.keep_islands(out, 1300)
    S.remove(cutter)
    S.grounded_only(out)
    soften(out, 22, piece)

    inner_x = piece.mid - piece.side * 0.06 if piece.side else hi
    outer_x = piece.xlo - 0.2 if piece.side <= 0 else piece.xhi + 0.2
    a, b = sorted((outer_x, inner_x))
    c = (a + b) / 2
    mound = S.heap(c, (b - a) * 0.36, 0.95, 0.34, rnd, "heap")
    fit_x(piece, mound)
    pile = S.Pile((out, mound), lo, hi)
    used = [mound]

    def spot():
        return rnd.uniform(a, b)

    for i in range(max(4, int(L * 3.0))):
        used.append(place(piece, pile, S.clod(rnd.uniform(0.28, 0.50), rnd, slab=i % 3 == 0), spot(),
                          S.side_of(i) * min(1.1, abs(rnd.gauss(0, 0.5))), rnd))
    for i in range(int(L * 12)):
        used.append(place(piece, pile, S.clod(rnd.uniform(0.11, 0.24), rnd), spot(),
                          S.side_of(i) * min(1.4, abs(rnd.gauss(0, 0.65))), rnd))
    for i in range(int(L * 22)):
        used.append(place(piece, pile, S.clod(rnd.uniform(0.045, 0.09), rnd, pebble=i % 7 == 0), spot(),
                          S.side_of(i) * min(1.7, abs(rnd.gauss(0, 0.85))), rnd, 1.2, 0.35))
    S.join(out, used)
    S.settle(out)
    return out


# ---------------------------------------------------------------- run

def main():
    for name in PIECES:
        family = name[:-1] if name[-1] in "LR" and name[:-1] in dc.FAMILIES and dc.FAMILIES[name[:-1]][1] else name
        side = {"L": -1, "R": 1}[name[-1]] if family != name else 0
        src_dir = dc.FAMILIES[family][0]
        bpy.ops.wm.open_mainfile(filepath=f"{STAGE_ROOT}/{src_dir}/DirtWall_shapes.blend")
        for o in list(bpy.data.objects):
            if o.name not in (f"DirtWall_{family}", f"HIGH_{family}"):
                bpy.data.objects.remove(o)
        for kind in (bpy.data.meshes, bpy.data.materials, bpy.data.images):
            for x in list(kind):
                if x.users == 0:
                    kind.remove(x)
        base, high = bpy.data.objects[f"DirtWall_{family}"], bpy.data.objects[f"HIGH_{family}"]
        for o in (base, high):
            o.location = (0, 0, 0)
            o.rotation_euler = (0, 0, 0)
            o.scale = (1, 1, 1)
        high.data.materials.clear()
        for img in list(bpy.data.images):
            bpy.data.images.remove(img)
        lo, hi = dc.body_span(base.data)
        plaster = family.startswith("Plaster")
        piece = Piece(name, family, side, lo, hi, plaster)
        rnd = random.Random(sum(map(ord, name)) * 7919)
        LOG(f"{name}: wall body {lo:.3f}..{hi:.3f} m, piece {piece.xlo:.3f}..{piece.xhi:.3f} ({piece.length:.2f} m)")

        if side:
            intact = make_half(base, piece)
            high_j = high_part(high, piece, f"HIGH_{name}", fine=0.006 if plaster else 0.0)
            joint_high(high_j, piece)
            LOG(f"{intact.name}: {len(intact.data.polygons)} tris (joint at x = {piece.mid:.3f})")
        else:
            intact = S.duplicate(base, f"DirtWall_{name}")
            high_j = high_part(high, piece, f"HIGH_{name}", fine=0.0)
        S.remove(base)
        S.remove(high)
        high_j.name = high_j.data.name = f"HIGH_{name}"      # a whole small wall: the source's own name is free now

        results = []
        if side:
            results.append(intact)
        crack, high_c = cracked(piece, intact, high_j, rnd)
        results.append(crack)
        if side:
            results.append(breach_A(piece, intact, rnd))
            results.append(breach_B(piece, intact, rnd))
            results.append(rubble(piece, intact, rnd))
        else:
            results.append(crumble(piece, intact, rnd, "A"))
            results.append(crumble(piece, intact, rnd, "B"))
            S.remove(intact)
        for ob in results:
            finish(ob, piece, name)
        for k, ob in enumerate(results):
            ob.location = (0, -k * 6.0, 0)
        for ob in (high_j, high_c):
            ob.data.materials.clear()
        for ob in results:
            me = ob.data
            names = [m.name if m else "" for m in me.materials]
            index = np.array([p.material_index for p in me.polygons], np.int32)
            index = np.array([1 if names[i] == "Broken" else 0 for i in index], np.int32)   # slot 0 Outer, 1 Broken
            me.materials.clear()
            me.materials.append(S.material("Outer", (0.40, 0.29, 0.18)))
            me.materials.append(S.material("Broken", (0.23, 0.15, 0.085)))
            me.polygons.foreach_set("material_index", index)
            me.update()
        os.makedirs(OUT, exist_ok=True)
        json.dump(piece.info(), open(f"{OUT}/{name}.json", "w"), indent=1)
        bpy.ops.wm.save_as_mainfile(filepath=f"{OUT}/{name}.blend")
        LOG(f"{name}: saved")


main()

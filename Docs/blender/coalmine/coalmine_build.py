"""Bauform-A Coal Mine Expansion MVP Pack builder for Shashpul (GRAD Zuhak).

Builds 9 modular, watertight, light-tight underground coal-mine assets matching vanilla
`CoalMineShaft_USSR_01_10m.et` and `RailwayTrackRuin_01_5m.et` (0.735 m gauge),
snapping on an exact 4.000 m vertical stacking grid + Shashpul `TT_` tunnel sockets:
  1. CoalMine_BlindShaftTop_01 - Upper blind-shaft headframe + hoist winch room + down shaft (Z=-4.0)
  2. CoalMine_ShaftMidLanding_01 - Mid-level pass-through landing (Z=-4.0..+4.0) + West TT_ socket
  3. CoalMine_ShaftBottom_01   - Pit-bottom cavern (Z=-2.95..+8.0) + sump + mezzanine + 2 TT_ sockets
  4. CoalMine_ShaftTube_4m     - Stackable 4.000 m concrete hoistway + emergency ladderway tube
  5. Mine_Cage_01              - Standalone scriptable elevator cage (0.735 m interior rails)
  6. CoalMine_Adapter_TT       - Standalone CoalMine -> TT_ standing tunnel adapter (North socket)
  7. CoalMine_Curve30_01       - 30-degree curved double-track haulage drift (R = 20 m)
  8. CoalMine_TrackSwitch_01   - 10 m double-track crossover switch + frog + cast-iron throw stand
  9. CoalMine_Airlock_01       - 10 m ventilation double blast-door airlock + side dispatch alcove

Run headless:
  "C:/Program Files/Blender Foundation/Blender 4.5/blender.exe" --factory-startup -b --python Docs/blender/coalmine/coalmine_build.py

Optional env:
  CM_OUT_DIR=<dir>   output folder for FBX + manifest + textures (default Docs/blender/coalmine/staging)
  CM_ONLY=a,b        comma-separated substring filter for piece names
  CM_NO_BAKE=1       skip Cycles UV2 MCR/GLOBAL_MASK baking (fast geometry-only pass)
"""
import bpy
import bmesh
import hashlib
import json
import math
import os
import sys
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree

ADDON = r"C:\Users\nomisum\Documents\my games\ArmaReforgerWorkbench\addons\Shashpul"
_THIS_FILE = globals().get("__file__", os.path.join(ADDON, "Docs", "blender", "coalmine", "coalmine_build.py"))
HERE = os.path.dirname(os.path.abspath(_THIS_FILE))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

OUT_DIR = os.environ.get("CM_OUT_DIR", os.path.join(HERE, "staging"))
TEX_OUT_DIR = os.path.join(OUT_DIR, "textures")
ONLY = [s.strip() for s in os.environ.get("CM_ONLY", "").split(",") if s.strip()]
CM_NORUN = globals().get("CM_NORUN", False)
CM_NO_BAKE = os.environ.get("CM_NO_BAKE", "0") == "1"

Z_UP = Vector((0.0, 0.0, 1.0))

MAT_NAMES = [
    "CM_Concrete",       # 0
    "CM_ConcreteBlock",  # 1
    "CM_MetalRust",      # 2
    "CM_MetalRail",      # 3
    "CM_Wood",           # 4
    "CM_GroundCoal",     # 5
    "CM_Rock",           # 6
    "CM_SumpWater",      # 7
    "TT_Earth",          # 8
]
(
    M_CONCRETE,
    M_BLOCK,
    M_METAL_RUST,
    M_METAL_RAIL,
    M_WOOD,
    M_GROUND,
    M_ROCK,
    M_WATER,
    M_TT_EARTH,
) = range(len(MAT_NAMES))

# True vanilla pixel dimensions measured from data*.pak (1024px _SharedData vs 2048px Terrain)
MAT_TEX_RES = {
    M_CONCRETE: 1024.0,
    M_BLOCK: 1024.0,
    M_METAL_RUST: 1024.0,
    M_METAL_RAIL: 1024.0,
    M_WOOD: 1024.0,
    M_GROUND: 2048.0,
    M_ROCK: 1024.0,
    M_WATER: 1024.0,
    M_TT_EARTH: 512.0,
}

# Real-world UV scale calibrated so even worst 54-deg diagonal faces achieve >= 1024 px/m:
#   1024px maps: 1/0.72 -> 1422 px/m ortho, ~1080 px/m worst diagonal
#   2048px maps: 1/1.40 -> 1463 px/m ortho, ~1110 px/m worst diagonal
UV_SCALE = {
    M_CONCRETE: 1.0 / 0.72,
    M_BLOCK: 1.0 / 0.72,
    M_METAL_RUST: 1.0 / 0.72,
    M_METAL_RAIL: 1.0 / 0.72,
    M_WOOD: 1.0 / 0.70,
    M_GROUND: 1.0 / 1.40,
    M_ROCK: 1.0 / 0.72,
    M_WATER: 1.0 / 0.72,
    M_TT_EARTH: 1.0 / 2.2 / 16.0,  # Matches TT_Earth.emat TilingU/V 16
}

# Exact vanilla CoalMineShaft_01_10m + RailwayTrackRuin_01_5m constants (Blender Z-up)
FLOOR_Z = 0.153
RAIL_TOP_Z = 0.216
TRACK_CENTERS = (-0.735, 0.735)
RAIL_OFFSETS = (-0.3675, 0.3675)  # 0.735m gauge -> +-1.1025, +-0.3675
SHELL_THICK = 0.65
COLLAR_REACH = 0.25

# Shared Bauform-A vertical shaft footprint (Blender XY; X: hoistway [-2.10..+2.10], ladderway [-3.65..-2.25])
SHAFT_HOIST_X0, SHAFT_HOIST_X1 = -2.10, 2.10
SHAFT_LAD_X0, SHAFT_LAD_X1 = -3.65, -2.25
SHAFT_Y0, SHAFT_Y1 = 3.80, 7.00
SHAFT_OUT_X0, SHAFT_OUT_X1 = -4.30, 2.75
SHAFT_OUT_Y0, SHAFT_OUT_Y1 = 3.15, 7.65
CAGE_CENTER_X, CAGE_CENTER_Y = -0.95, 5.40  # Midpoint of left cage bay [-1.95..-0.10] centered on track -0.735? Wait:
# Note: left track center is -0.735; cage center at (-0.95, 5.40) -> rails inside cage are at local X = -0.1525 and +0.5825!
# World X = -0.95 - 0.1525 = -1.1025 and -0.95 + 0.5825 = -0.3675 -> 0.0mm error against left track!

# Exact TT_ standing walk ring (CLASSES['S'] from tunnelkit_build_clear.py)
TT_HW = 0.80
TT_H = 2.20
TT_R = 0.30
TT_MP_Z = 1.00
TT_SHELL = 0.60
TT_SLEEVE = 0.25
TT_SLEEVE_IN = 0.10
TT_SLEEVE_T = 0.30


# -------------------------------------------------------------------------------------------------
# Profiles & Geometry Primitives
# -------------------------------------------------------------------------------------------------

def smoothstep(t):
    t = min(max(t, 0.0), 1.0)
    return t * t * (3.0 - 2.0 * t)


def mk_tt_profile(hw=TT_HW, H=TT_H, r=TT_R, nf=4, na=6):
    """Exact 24-point CCW profile from tunnelkit_build_clear.py."""
    cr = min(0.3, hw * 0.45)
    zws = r + 0.55 * (H - r)
    right = []
    for k in range(nf + 1):
        a = math.radians(-90.0 + 90.0 * k / nf)
        right.append((hw - r + r * math.cos(a), r + r * math.sin(a)))
    right.append((hw, zws))
    for i in range(1, na + 1):
        a = math.radians(90.0 * i / na)
        right.append((cr + (hw - cr) * math.cos(a), zws + (H - zws) * math.sin(a)))
    left = [(-x, z) for x, z in reversed(right)]
    return right + left


def mk_mine_profile():
    """Closed CCW inner profile matching vanilla CoalMineShaft_01_10m / 10m_metalcover."""
    floor = [
        (-2.720, FLOOR_Z),
        (-1.600, FLOOR_Z),
        (0.000, FLOOR_Z),
        (1.600, FLOOR_Z),
        (2.720, FLOOR_Z),
    ]
    right_arch = [
        (2.710, 0.650),
        (2.600, 1.292),
        (2.358, 1.809),
        (2.091, 2.240),
        (1.632, 2.669),
        (1.032, 2.992),
        (0.350, 3.150),
        (0.000, 3.160),
    ]
    left_arch = [(-x, z) for x, z in reversed(right_arch[:-1])]
    pts = floor + right_arch + left_arch
    edge_mats = [M_GROUND if i < len(floor) - 1 else M_CONCRETE for i in range(len(pts))]
    return pts, edge_mats


def mk_mine_arch_pts():
    """Open arch curve from (-2.72, FLOOR_Z) over crown to (+2.72, FLOOR_Z)."""
    right = [
        (0.000, 3.160),
        (0.350, 3.150),
        (1.032, 2.992),
        (1.632, 2.669),
        (2.091, 2.240),
        (2.358, 1.809),
        (2.600, 1.292),
        (2.710, 0.650),
        (2.720, FLOOR_Z),
    ]
    left = [(-x, z) for x, z in reversed(right[1:])]
    return left + right


def offset_profile(profile, d):
    n = len(profile)
    pts = [Vector((p[0], p[1])) for p in profile]
    out = []
    for i in range(n):
        a, b, c = pts[i - 1], pts[i], pts[(i + 1) % n]
        e1 = (b - a).normalized()
        e2 = (c - b).normalized()
        n1 = Vector((e1.y, -e1.x))
        n2 = Vector((e2.y, -e2.x))
        bis = n1 + n2
        bis = n1 if bis.length < 1e-6 else bis.normalized()
        k = d / max(bis.dot(n1), 0.25)
        out.append((b.x + bis.x * k, b.y + bis.y * k))
    return out


def frame_at(pos, tangent):
    t = Vector((tangent.x, tangent.y, 0.0)).normalized()
    return pos, t.cross(Z_UP).normalized()


def ring_3d(pos, right, profile):
    return [pos + right * p[0] + Z_UP * p[1] for p in profile]


def sweep_closed_shell(bm, samples, prof_in, prof_out, edge_mats=None, default_mat=M_CONCRETE, outer_mat=M_CONCRETE, cap_ends=True):
    per_in = isinstance(prof_in[0], list)
    per_out = isinstance(prof_out[0], list)
    rings_in, rings_out = [], []
    for i, (pos, tan) in enumerate(samples):
        p, right = frame_at(pos, tan)
        pi = prof_in[i] if per_in else prof_in
        po = prof_out[i] if per_out else prof_out
        rings_in.append([bm.verts.new(v) for v in ring_3d(p, right, pi)])
        rings_out.append([bm.verts.new(v) for v in ring_3d(p, right, po)])
    n = len(rings_in[0])
    faces = []
    for i in range(len(samples) - 1):
        for k in range(n):
            k2 = (k + 1) % n
            m_in = edge_mats[k] if edge_mats else default_mat
            fi = bm.faces.new((rings_in[i][k], rings_in[i][k2], rings_in[i + 1][k2], rings_in[i + 1][k]))
            fi.material_index = m_in
            fo = bm.faces.new((rings_out[i][k], rings_out[i + 1][k], rings_out[i + 1][k2], rings_out[i][k2]))
            fo.material_index = outer_mat
            faces.extend((fi, fo))
    if cap_ends:
        for idx, rev in ((0, False), (len(samples) - 1, True)):
            for k in range(n):
                k2 = (k + 1) % n
                if not rev:
                    fc = bm.faces.new((rings_in[idx][k], rings_out[idx][k], rings_out[idx][k2], rings_in[idx][k2]))
                else:
                    fc = bm.faces.new((rings_in[idx][k], rings_in[idx][k2], rings_out[idx][k2], rings_out[idx][k]))
                fc.material_index = edge_mats[k] if edge_mats else default_mat
                faces.append(fc)
    return faces


def add_prism(bm, samples, profile, mat=M_METAL_RAIL, cap_ends=True):
    per = isinstance(profile[0], list)
    rings = []
    for i, (pos, tan) in enumerate(samples):
        p, right = frame_at(pos, tan)
        prof = profile[i] if per else profile
        rings.append([bm.verts.new(v) for v in ring_3d(p, right, prof)])
    n = len(rings[0])
    faces = []
    for i in range(len(samples) - 1):
        for k in range(n):
            k2 = (k + 1) % n
            f = bm.faces.new((rings[i][k], rings[i][k2], rings[i + 1][k2], rings[i + 1][k]))
            f.material_index = mat
            faces.append(f)
    if cap_ends:
        f0 = bm.faces.new(list(reversed(rings[0])))
        f1 = bm.faces.new(rings[-1])
        f0.material_index = mat
        f1.material_index = mat
        faces.extend((f0, f1))
    return faces


def add_box(bm, lo, hi, mat=M_CONCRETE, xform=None, uv_tag=0):
    tag_layer = bm.faces.layers.int.get("wood_tag") or bm.faces.layers.int.new("wood_tag")
    r = bmesh.ops.create_cube(bm, size=1.0)
    verts = r["verts"]
    for v in verts:
        p = Vector((
            lo[0] if v.co.x < 0 else hi[0],
            lo[1] if v.co.y < 0 else hi[1],
            lo[2] if v.co.z < 0 else hi[2],
        ))
        v.co = xform @ p if xform else p
    faces = list({f for v in verts for f in v.link_faces})
    for f in faces:
        f.material_index = mat
        f[tag_layer] = uv_tag
    return faces


def add_oriented_box(bm, center, axis_x, axis_y, axis_z, hx, hy, hz, mat=M_WOOD, uv_tag=0):
    m = Matrix((
        (axis_x.x, axis_y.x, axis_z.x, center.x),
        (axis_x.y, axis_y.y, axis_z.y, center.y),
        (axis_x.z, axis_y.z, axis_z.z, center.z),
        (0.0, 0.0, 0.0, 1.0),
    ))
    return add_box(bm, (-hx, -hy, -hz), (hx, hy, hz), mat=mat, xform=m, uv_tag=uv_tag)


def add_beveled_box(bm, lo, hi, bevel=0.008, segs=2, mat=M_CONCRETE, xform=None, uv_tag=0):
    tag_layer = bm.faces.layers.int.get("wood_tag") or bm.faces.layers.int.new("wood_tag")
    r = bmesh.ops.create_cube(bm, size=1.0)
    verts = r["verts"]
    for v in verts:
        p = Vector((
            lo[0] if v.co.x < 0 else hi[0],
            lo[1] if v.co.y < 0 else hi[1],
            lo[2] if v.co.z < 0 else hi[2],
        ))
        v.co = xform @ p if xform else p
    orig_faces = list({f for v in verts for f in v.link_faces})
    orig_edges = list({e for v in verts for e in v.link_edges})
    for f in orig_faces:
        f.material_index = mat
        f[tag_layer] = uv_tag
    max_b = max(1e-4, min(abs(hi[0] - lo[0]), abs(hi[1] - lo[1]), abs(hi[2] - lo[2])) * 0.35)
    b_off = min(bevel, max_b)
    ret = bmesh.ops.bevel(bm, geom=orig_edges, offset=b_off, segments=segs, affect="EDGES", clamp_overlap=True)
    all_faces = set(f for f in orig_faces if f.is_valid)
    for v in ret.get("verts", []):
        for f in v.link_faces:
            all_faces.add(f)
    for f in ret.get("faces", []):
        if f.is_valid:
            all_faces.add(f)
    for f in all_faces:
        f.material_index = mat
        f[tag_layer] = uv_tag
    return list(all_faces)


def add_beveled_oriented_box(bm, center, axis_x, axis_y, axis_z, hx, hy, hz, bevel=0.008, segs=2, mat=M_WOOD, uv_tag=0):
    m = Matrix((
        (axis_x.x, axis_y.x, axis_z.x, center.x),
        (axis_x.y, axis_y.y, axis_z.y, center.y),
        (axis_x.z, axis_y.z, axis_z.z, center.z),
        (0.0, 0.0, 0.0, 1.0),
    ))
    return add_beveled_box(bm, (-hx, -hy, -hz), (hx, hy, hz), bevel=bevel, segs=segs, mat=mat, xform=m, uv_tag=uv_tag)


def add_cylinder_between(bm, p0, p1, radius, segs=10, mat=M_METAL_RUST, cap=True):
    vec = p1 - p0
    length = vec.length
    if length < 1e-5:
        return []
    z_ax = vec.normalized()
    ref = Vector((0, 0, 1)) if abs(z_ax.z) < 0.9 else Vector((1, 0, 0))
    x_ax = ref.cross(z_ax).normalized()
    y_ax = z_ax.cross(x_ax).normalized()
    r0, r1 = [], []
    for k in range(segs):
        a = 2.0 * math.pi * k / segs
        off = (x_ax * math.cos(a) + y_ax * math.sin(a)) * radius
        r0.append(bm.verts.new(p0 + off))
        r1.append(bm.verts.new(p1 + off))
    faces = []
    for k in range(segs):
        k2 = (k + 1) % segs
        f = bm.faces.new((r0[k], r0[k2], r1[k2], r1[k]))
        f.material_index = mat
        faces.append(f)
    if cap:
        f0 = bm.faces.new(list(reversed(r0)))
        f1 = bm.faces.new(r1)
        f0.material_index = mat
        f1.material_index = mat
        faces.extend((f0, f1))
    return faces


def add_ibeam_between(bm, p0, p1, width=0.14, depth=0.14, flange_t=0.020, web_t=0.020, mat=M_METAL_RUST):
    """True 12-vertex extruded H/I-beam between p0 and p1."""
    vec = p1 - p0
    if vec.length < 1e-5:
        return []
    z_ax = vec.normalized()
    ref = Vector((0, 1, 0)) if abs(z_ax.y) < 0.9 else Vector((1, 0, 0))
    x_ax = ref.cross(z_ax).normalized()
    y_ax = z_ax.cross(x_ax).normalized()
    hw, hd, hwt = width * 0.5, depth * 0.5, web_t * 0.5
    prof = [
        (-hw, -hd), (hw, -hd), (hw, -hd + flange_t), (hwt, -hd + flange_t),
        (hwt, hd - flange_t), (hw, hd - flange_t), (hw, hd), (-hw, hd),
        (-hw, hd - flange_t), (-hwt, hd - flange_t), (-hwt, -hd + flange_t), (-hw, -hd + flange_t),
    ]
    r0 = [bm.verts.new(p0 + x_ax * u + y_ax * v) for u, v in prof]
    r1 = [bm.verts.new(p1 + x_ax * u + y_ax * v) for u, v in prof]
    faces = []
    n = len(prof)
    for k in range(n):
        k2 = (k + 1) % n
        f = bm.faces.new((r0[k], r0[k2], r1[k2], r1[k]))
        f.material_index = mat
        faces.append(f)
    f0 = bm.faces.new(list(reversed(r0)))
    f1 = bm.faces.new(r1)
    f0.material_index = mat
    f1.material_index = mat
    return faces + [f0, f1]


# -------------------------------------------------------------------------------------------------
# AAA Industrial Coal Mine Details (H/I-Beams, Lagging, Gutters, Cable Trays, Lamps, Rails)
# -------------------------------------------------------------------------------------------------

def add_ibeam_arch_rib(bm, pos, tan, width=0.14, depth=0.15, flange_t=0.022, web_t=0.024):
    """Continuous watertight 12-vertex H/I-beam arch rib + bolted floor footplates + crown splice."""
    arch = mk_mine_arch_pts()
    _, right = frame_at(pos, tan)

    # Offset points along arch normal
    pts2 = []
    norms2 = []
    for k, pt in enumerate(arch):
        p = Vector(pt)
        if k == 0:
            t2 = (Vector(arch[1]) - p).normalized()
        elif k == len(arch) - 1:
            t2 = (p - Vector(arch[-2])).normalized()
        else:
            t2 = (Vector(arch[k + 1]) - Vector(arch[k - 1])).normalized()
        n2 = Vector((-t2.y, t2.x))
        if n2.dot(Vector((0.0, 1.5)) - p) < 0:
            n2 = -n2
        pts2.append(p)
        norms2.append(n2)

    hw = width * 0.5
    hwt = web_t * 0.5
    # Build 12-vertex cross-section at each arch node in (tan, n2) plane:
    # (u_tan, d_inward) around CCW loop
    sec = [
        (-hw, 0.0), (hw, 0.0), (hw, flange_t), (hwt, flange_t),
        (hwt, depth - flange_t), (hw, depth - flange_t), (hw, depth), (-hw, depth),
        (-hw, depth - flange_t), (-hwt, depth - flange_t), (-hwt, flange_t), (-hw, flange_t),
    ]
    rings = []
    for p2, n2 in zip(pts2, norms2):
        base_3d = pos + right * p2.x + Z_UP * p2.y
        inward_3d = (right * n2.x + Z_UP * n2.y).normalized()
        rings.append([bm.verts.new(base_3d + tan * u + inward_3d * d) for u, d in sec])

    faces = []
    n_sec = len(sec)
    for k in range(len(rings) - 1):
        for s in range(n_sec):
            s2 = (s + 1) % n_sec
            f = bm.faces.new((rings[k][s], rings[k][s2], rings[k + 1][s2], rings[k + 1][s]))
            f.material_index = M_METAL_RUST
            faces.append(f)
    f0 = bm.faces.new(list(reversed(rings[0])))
    f1 = bm.faces.new(rings[-1])
    f0.material_index = M_METAL_RUST
    f1.material_index = M_METAL_RUST

    # Bolted floor baseplates at both feet + crown splice plate with 4 bolts
    for sx in (-2.62, 2.62):
        add_oriented_box(bm, pos + right * sx + Z_UP * (FLOOR_Z + 0.014), right, tan, Z_UP, 0.14, 0.12, 0.014, mat=M_METAL_RAIL)
        for bx in (-0.09, 0.09):
            for by in (-0.07, 0.07):
                add_oriented_box(bm, pos + right * (sx + bx) + tan * by + Z_UP * (FLOOR_Z + 0.032), right, tan, Z_UP, 0.015, 0.015, 0.008, mat=M_METAL_RAIL)
    # Crown splice fishplate
    add_oriented_box(bm, pos + Z_UP * (3.16 - depth * 0.5), right, tan, Z_UP, 0.22, width * 0.56, 0.045, mat=M_METAL_RAIL)


def add_corrugated_lagging(bm, samples, z_min=0.45, z_max=2.15):
    """Continuous trapezoidal steel lagging ribs hugging both side walls along tunnel samples."""
    arch = mk_mine_arch_pts()

    def side_strip(is_right):
        pts = [p for p in arch if (p[0] > 1.8 if is_right else p[0] < -1.8) and z_min <= p[1] <= z_max]
        if len(pts) < 2:
            return
        for k in range(len(pts) - 1):
            a, b = Vector(pts[k]), Vector(pts[k + 1])
            mid = (a + b) * 0.5
            inward = Vector((-mid.x, 1.5 - mid.y)).normalized()
            span_z = (b - a).length
            tangent2 = (b - a).normalized()
            for sub in (-0.25, 0.25):
                sub_mid = a.lerp(b, 0.5 + sub)
                w_off = span_z * 0.16
                prof_cor = []
                for c_u, c_d in ((-w_off, 0.0), (w_off, 0.0), (w_off * 0.72, 0.022), (-w_off * 0.72, 0.022)):
                    pt2 = sub_mid + tangent2 * c_u + inward * c_d
                    prof_cor.append((pt2.x, pt2.y))
                add_prism(bm, samples, prof_cor, mat=M_METAL_RUST, cap_ends=True)

    side_strip(False)
    side_strip(True)


def add_wall_utilities(bm, samples, add_gutter=True, add_cable_tray=True, add_air_pipes=True, add_lamps=False):
    """Concrete lower bumper curbs, slotted drainage gutter grate, 3-cable tray, and air pipes."""
    n = len(samples)
    if add_gutter:
        gutter_prof = [(-2.68, FLOOR_Z), (-2.44, FLOOR_Z), (-2.44, FLOOR_Z + 0.06), (-2.68, FLOOR_Z + 0.24)]
        add_prism(bm, samples, gutter_prof, mat=M_CONCRETE, cap_ends=True)
        for s_off in (-2.38, -2.30, -2.22):
            grate_p = [(s_off - 0.015, FLOOR_Z), (s_off + 0.015, FLOOR_Z), (s_off + 0.015, FLOOR_Z + 0.016), (s_off - 0.015, FLOOR_Z + 0.016)]
            add_prism(bm, samples, grate_p, mat=M_METAL_RUST, cap_ends=True)
        curb_r = [(2.46, FLOOR_Z), (2.70, FLOOR_Z), (2.70, FLOOR_Z + 0.24), (2.46, FLOOR_Z + 0.06)]
        add_prism(bm, samples, curb_r, mat=M_CONCRETE, cap_ends=True)

    if add_cable_tray:
        tray_p = [(-2.46, 1.70), (-2.20, 1.70), (-2.20, 1.76), (-2.22, 1.76), (-2.22, 1.72), (-2.44, 1.72), (-2.44, 1.76), (-2.46, 1.76)]
        add_prism(bm, samples, tray_p, mat=M_METAL_RUST, cap_ends=True)
        for cx in (-2.40, -2.33, -2.26):
            c_prof = [(cx + 0.018 * math.cos(2 * math.pi * k / 8), 1.745 + 0.018 * math.sin(2 * math.pi * k / 8)) for k in range(8)]
            add_prism(bm, samples, c_prof, mat=M_METAL_RAIL, cap_ends=True)

    if add_air_pipes:
        for pz, pr in ((1.32, 0.032), (1.48, 0.024)):
            p_prof = [(2.46 + pr * math.cos(2 * math.pi * k / 10), pz + pr * math.sin(2 * math.pi * k / 10)) for k in range(10)]
            add_prism(bm, samples, p_prof, mat=M_METAL_RUST, cap_ends=True)
        for i in range(1, n - 1, max(1, n // 4)):
            pos, tan = samples[i]
            _, right = frame_at(pos, tan)
            add_beveled_oriented_box(bm, pos + right * 2.52 + Z_UP * 1.40, right, tan, Z_UP, 0.10, 0.04, 0.14, bevel=0.005, segs=1, mat=M_METAL_RAIL)


def add_vent_duct(bm, samples, x_off=1.92, z_off=2.12, radius=0.20):
    """18-segment overhead ventilation duct with bolted coupling flanges & arch hanger brackets."""
    duct_prof = [
        (x_off + radius * math.cos(2.0 * math.pi * k / 18), z_off + radius * math.sin(2.0 * math.pi * k / 18))
        for k in range(18)
    ]
    add_prism(bm, samples, duct_prof, mat=M_METAL_RUST, cap_ends=True)
    pts = []
    for pos, tan in samples:
        p, right = frame_at(pos, tan)
        pts.append(p + right * x_off + Z_UP * z_off)
    for i in range(1, len(pts) - 1):
        if i % 4 == 2:
            t_dir = (pts[i + 1] - pts[i]).normalized()
            add_cylinder_between(bm, pts[i] - t_dir * 0.045, pts[i] + t_dir * 0.045, radius + 0.038, segs=18, mat=M_METAL_RAIL, cap=True)
            add_cylinder_between(bm, pts[i], pts[i] + Z_UP * 0.48, 0.022, segs=8, mat=M_METAL_RUST, cap=True)


# True Vignoles narrow-gauge rail profile (exact 0.065m crowned head at Z=0.216m, base seated on tie-plate at FLOOR_Z+0.020)
RAIL_PROF = [
    (-0.044, FLOOR_Z + 0.020),
    (0.044, FLOOR_Z + 0.020),
    (0.044, FLOOR_Z + 0.024),
    (0.016, FLOOR_Z + 0.027),
    (0.010, FLOOR_Z + 0.030),
    (0.010, FLOOR_Z + 0.045),
    (0.0325, FLOOR_Z + 0.050),
    (0.0325, RAIL_TOP_Z - 0.003),
    (0.022, RAIL_TOP_Z),
    (-0.022, RAIL_TOP_Z),
    (-0.0325, RAIL_TOP_Z - 0.003),
    (-0.0325, FLOOR_Z + 0.050),
    (-0.010, FLOOR_Z + 0.045),
    (-0.010, FLOOR_Z + 0.030),
    (-0.016, FLOOR_Z + 0.027),
    (-0.044, FLOOR_Z + 0.024),
]


def _resample_path(samples, step_s=0.35):
    dists = [0.0]
    for i in range(1, len(samples)):
        dists.append(dists[-1] + (samples[i][0] - samples[i - 1][0]).length)
    total = max(dists[-1], 1e-4)
    n_seg = max(2, int(round(total / step_s)))
    out = []
    for k in range(n_seg + 1):
        s_val = total * k / n_seg
        j = 0
        while j < len(dists) - 2 and dists[j + 1] < s_val:
            j += 1
        seg_l = max(dists[j + 1] - dists[j], 1e-6)
        u = min(max((s_val - dists[j]) / seg_l, 0.0), 1.0)
        pos = samples[j][0].lerp(samples[j + 1][0], u)
        tan = samples[j][1].lerp(samples[j + 1][1], u).normalized()
        out.append((s_val, total, pos, tan))
    return out


def add_displaced_ballast(bm, samples, half_w=2.10, step_s=0.35, nx=18, z_base=FLOOR_Z, chunk_density=1):
    """Closed manifold 3D displaced coal ballast bed fading cleanly to z_base at ends & shoulders."""
    pts_s = _resample_path(samples, step_s=step_s)
    # Precompute cross-section stations x in [-half_w..+half_w] (bottom closed across 2 verts for manifold prism)
    xs = [-half_w + (2.0 * half_w) * i / (nx - 1) for i in range(nx)]
    rings = []
    for s_val, total, pos, tan in pts_s:
        p, right = frame_at(pos, tan)
        end_fade = smoothstep(min(s_val, total - s_val) / 0.45)
        ring = []
        # Bottom edge vertices tucked inside (convex trapezoid, never coplanar with FLOOR_Z!)
        ring.append(bm.verts.new(p + right * (half_w - 0.06) + Z_UP * (z_base - 0.035)))
        ring.append(bm.verts.new(p + right * (-half_w + 0.06) + Z_UP * (z_base - 0.035)))
        for x in xs:
            edge_fade = smoothstep((half_w - abs(x)) / 0.38)
            track_lump = max(
                math.exp(-((x + 0.735) / 0.58) ** 2),
                math.exp(-((x - 0.735) / 0.58) ** 2),
            )
            wp = p + right * x
            undul = (
                0.0045 * math.sin(wp.x * 4.7 + wp.y * 3.1)
                + 0.0028 * math.cos(wp.x * 11.3 - wp.y * 8.9)
            )
            fade = edge_fade * end_fade
            dz = -0.003 * (1.0 - fade) + max(0.001, 0.004 + 0.011 * track_lump + undul) * fade
            ring.append(bm.verts.new(wp + Z_UP * (z_base + dz)))
        rings.append(ring)

    n_r = len(rings[0])
    for i in range(len(rings) - 1):
        for k in range(n_r):
            k2 = (k + 1) % n_r
            f = bm.faces.new((rings[i][k], rings[i][k2], rings[i + 1][k2], rings[i + 1][k]))
            f.material_index = M_GROUND
    for ring, rev in ((rings[0], True), (rings[-1], False)):
        f = bm.faces.new(list(reversed(ring)) if rev else ring)
        f.material_index = M_GROUND

    # Scatter subtle faceted 3D coal/stone chunks along outer ballast shoulders (clear of rails & center)
    if chunk_density > 0:
        for idx, (s_val, total, pos, tan) in enumerate(pts_s):
            if s_val < 0.6 or s_val > total - 0.6 or (idx % max(1, 2 // chunk_density) != 0):
                continue
            _, right = frame_at(pos, tan)
            for side in (-1.0, 1.0):
                h_seed = idx * 17 + (3 if side > 0 else 7)
                rx = side * (1.48 + (h_seed % 5) * 0.08)
                ang = (h_seed % 11) * 0.55
                ax = (right * math.cos(ang) + tan * math.sin(ang)).normalized()
                ay = (tan * math.cos(ang) - right * math.sin(ang)).normalized()
                sz = 0.024 + (h_seed % 3) * 0.008
                add_beveled_oriented_box(
                    bm,
                    pos + right * rx + Z_UP * (z_base + sz * 0.35),
                    ax,
                    ay,
                    Z_UP,
                    sz * 1.25,
                    sz * 0.95,
                    sz * 0.65,
                    bevel=sz * 0.25,
                    segs=1,
                    mat=M_GROUND,
                )


def add_rail_along(bm, samples, x_offset, mat=M_METAL_RAIL):
    shifted = []
    for pos, tan in samples:
        p, right = frame_at(pos, tan)
        shifted.append((p + right * x_offset, tan))
    add_prism(bm, shifted, RAIL_PROF, mat=mat, cap_ends=True)


def add_detailed_track(bm, samples, sleeper_step=0.64, sleeper_start=0.32, sleeper_end_pad=0.25):
    """Exact 0.735m gauge double tracks + beveled sleepers + seated forged tie-plates/clips + fishplates."""
    for tc in TRACK_CENTERS:
        for ro in RAIL_OFFSETS:
            add_rail_along(bm, samples, tc + ro, mat=M_METAL_RAIL)

    dists = [0.0]
    for i in range(1, len(samples)):
        dists.append(dists[-1] + (samples[i][0] - samples[i - 1][0]).length)
    total = dists[-1]

    def sample_at_s(s_val):
        j = 0
        while j < len(dists) - 2 and dists[j + 1] < s_val:
            j += 1
        seg_len = max(dists[j + 1] - dists[j], 1e-6)
        u = min(max((s_val - dists[j]) / seg_len, 0.0), 1.0)
        pos = samples[j][0].lerp(samples[j + 1][0], u)
        tan = samples[j][1].lerp(samples[j + 1][1], u).normalized()
        _, right = frame_at(pos, tan)
        return pos, tan, right

    s = sleeper_start
    idx = 0
    while s <= total - sleeper_end_pad + 1e-4:
        pos, tan, right = sample_at_s(s)
        for tc in TRACK_CENTERS:
            idx += 1
            h_var = ((idx * 37 % 7) - 3) * 0.0005
            yaw_var = math.radians(((idx * 53 % 9) - 4) * 0.25)
            r_var = (right * math.cos(yaw_var) + tan * math.sin(yaw_var)).normalized()
            t_var = (tan * math.cos(yaw_var) - right * math.sin(yaw_var)).normalized()
            # Beveled sleeper top sits cleanly at FLOOR_Z + 0.014 (embedded in ballast at bottom FLOOR_Z - 0.015)
            c = pos + right * tc + Z_UP * (FLOOR_Z - 0.0005 + h_var)
            add_beveled_oriented_box(bm, c, r_var, t_var, Z_UP, 0.62, 0.092, 0.0145, bevel=0.005, segs=2, mat=M_WOOD, uv_tag=idx)
            # Seated forged steel tie-plates (M_METAL_RAIL, flush on sleeper top FLOOR_Z + 0.014 .. 0.020)
            for ro in RAIL_OFFSETS:
                pc = pos + right * (tc + ro) + Z_UP * (FLOOR_Z + 0.017)
                add_beveled_oriented_box(bm, pc, right, tan, Z_UP, 0.088, 0.086, 0.003, bevel=0.0015, segs=1, mat=M_METAL_RAIL)
                for side in (-0.056, 0.056):
                    add_beveled_oriented_box(
                        bm,
                        pos + right * (tc + ro + side) + Z_UP * (FLOOR_Z + 0.024),
                        right,
                        tan,
                        Z_UP,
                        0.014,
                        0.018,
                        0.004,
                        bevel=0.0012,
                        segs=1,
                        mat=M_METAL_RUST,
                    )
        s += sleeper_step

    if total >= 3.5:
        pos_f, tan_f, right_f = sample_at_s(total * 0.5)
        for tc in TRACK_CENTERS:
            for ro in RAIL_OFFSETS:
                for side in (-0.017, 0.017):
                    add_beveled_oriented_box(
                        bm,
                        pos_f + right_f * (tc + ro + side) + Z_UP * (FLOOR_Z + 0.037),
                        right_f,
                        tan_f,
                        Z_UP,
                        0.007,
                        0.18,
                        0.011,
                        bevel=0.0015,
                        segs=1,
                        mat=M_METAL_RUST,
                    )


def add_mine_collar(bm, pos, out_dir):
    mine_in, _ = mk_mine_profile()
    c_in = offset_profile(mine_in, SHELL_THICK - 0.12)
    c_out = offset_profile(mine_in, SHELL_THICK + 0.22)
    sweep_closed_shell(bm, [(pos - out_dir * 0.30, out_dir), (pos + out_dir * COLLAR_REACH, out_dir)], c_in, c_out, default_mat=M_CONCRETE, outer_mat=M_CONCRETE)


def add_buffer_stop(bm, center_pos, tan, track_x):
    _, right = frame_at(center_pos, tan)
    c = center_pos + right * track_x
    for side in (-0.3675, 0.3675):
        p_foot = c + right * side - tan * 0.35 + Z_UP * RAIL_TOP_Z
        p_top = c + right * side + tan * 0.25 + Z_UP * (RAIL_TOP_Z + 0.42)
        p_rear = c + right * side + tan * 0.55 + Z_UP * RAIL_TOP_Z
        add_cylinder_between(bm, p_foot, p_top, 0.038, segs=10, mat=M_METAL_RUST)
        add_cylinder_between(bm, p_rear, p_top, 0.038, segs=10, mat=M_METAL_RUST)
    add_beveled_oriented_box(bm, c + tan * 0.18 + Z_UP * (RAIL_TOP_Z + 0.36), right, tan, Z_UP, 0.56, 0.09, 0.11, bevel=0.010, segs=2, mat=M_WOOD, uv_tag=901)
    add_beveled_oriented_box(bm, c + tan * 0.08 + Z_UP * (RAIL_TOP_Z + 0.36), right, tan, Z_UP, 0.50, 0.012, 0.075, bevel=0.003, segs=1, mat=M_METAL_RAIL)


def add_railing(bm, p0, p1, h=1.08, posts=3):
    add_cylinder_between(bm, p0 + Z_UP * h, p1 + Z_UP * h, 0.026, segs=10, mat=M_METAL_RUST)
    add_cylinder_between(bm, p0 + Z_UP * (h * 0.54), p1 + Z_UP * (h * 0.54), 0.020, segs=10, mat=M_METAL_RUST)
    d = p1 - p0
    if d.length > 0.05:
        dn = d.normalized()
        rn = dn.cross(Z_UP).normalized()
        add_beveled_oriented_box(bm, (p0 + p1) * 0.5 + Z_UP * 0.06, dn, rn, Z_UP, d.length * 0.5, 0.015, 0.06, bevel=0.004, segs=1, mat=M_METAL_RUST)
    for k in range(posts):
        frac = k / max(1, posts - 1)
        pp = p0.lerp(p1, frac)
        add_cylinder_between(bm, pp, pp + Z_UP * h, 0.026, segs=10, mat=M_METAL_RUST)


def add_tt_stub_with_sleeve(bm, base_pos, out_dir, stub_len=1.20, ramp_start_z=FLOOR_Z, ramp_len=1.00):
    tt_in = mk_tt_profile()
    tt_out = offset_profile(tt_in, TT_SHELL)
    edge_mats = [M_TT_EARTH] * len(tt_in)

    s_vals = [-0.25, 0.0, 0.35, 0.70, min(ramp_len, stub_len - 0.15), stub_len]
    clean_s = []
    for s in s_vals:
        if not clean_s or s > clean_s[-1] + 0.02:
            clean_s.append(s)
    if clean_s[-1] < stub_len - 1e-4:
        clean_s.append(stub_len)

    samples, profs_in, profs_out = [], [], []
    for s in clean_s:
        t = smoothstep(s / max(ramp_len, 0.1)) if s >= 0 else 0.0
        z_floor = ramp_start_z * (1.0 - t)
        samples.append((base_pos + out_dir * s + Z_UP * z_floor, out_dir))
        profs_in.append(tt_in)
        profs_out.append(tt_out)
    sweep_closed_shell(bm, samples, profs_in, profs_out, edge_mats=edge_mats, outer_mat=M_TT_EARTH)

    sock_pos = base_pos + out_dir * stub_len
    slv_in = offset_profile(tt_in, TT_SHELL - TT_SLEEVE_IN)
    slv_out = offset_profile(tt_in, TT_SHELL + TT_SLEEVE_T)
    sweep_closed_shell(
        bm,
        [(sock_pos - out_dir * TT_SLEEVE, out_dir), (sock_pos + out_dir * TT_SLEEVE, out_dir)],
        slv_in,
        slv_out,
        default_mat=M_TT_EARTH,
        outer_mat=M_TT_EARTH,
    )

    _, right = frame_at(base_pos, out_dir)
    f_pos = base_pos + out_dir * 0.12
    for sx in (-0.90, 0.90):
        add_beveled_oriented_box(bm, f_pos + right * sx + Z_UP * 1.15, right, out_dir, Z_UP, 0.11, 0.14, 1.15, bevel=0.012, segs=2, mat=M_WOOD, uv_tag=801)
    add_beveled_oriented_box(bm, f_pos + Z_UP * 2.34, right, out_dir, Z_UP, 1.05, 0.16, 0.12, bevel=0.012, segs=2, mat=M_WOOD, uv_tag=802)
    return sock_pos


# -------------------------------------------------------------------------------------------------
# Shared Bauform-A Vertical Shaft Helpers (4.000m grid + Emergency Ladderway)
# -------------------------------------------------------------------------------------------------

def add_shaft_vertical_collar(bm, z_seam):
    """+-0.25m overlap collar around outer shaft shell [SHAFT_OUT_X0..X1, Y0..Y1] at horizontal seam z_seam."""
    in_p = [
        (SHAFT_OUT_X0 + 0.06, SHAFT_OUT_Y0 + 0.06),
        (SHAFT_OUT_X1 - 0.06, SHAFT_OUT_Y0 + 0.06),
        (SHAFT_OUT_X1 - 0.06, SHAFT_OUT_Y1 - 0.06),
        (SHAFT_OUT_X0 + 0.06, SHAFT_OUT_Y1 - 0.06),
    ]
    out_p = [
        (SHAFT_OUT_X0 - 0.24, SHAFT_OUT_Y0 - 0.24),
        (SHAFT_OUT_X1 + 0.24, SHAFT_OUT_Y0 - 0.24),
        (SHAFT_OUT_X1 + 0.24, SHAFT_OUT_Y1 + 0.24),
        (SHAFT_OUT_X0 - 0.24, SHAFT_OUT_Y1 + 0.24),
    ]
    r0_in = [bm.verts.new(Vector((x, y, z_seam - 0.25))) for x, y in in_p]
    r1_in = [bm.verts.new(Vector((x, y, z_seam + 0.25))) for x, y in in_p]
    r0_out = [bm.verts.new(Vector((x, y, z_seam - 0.25))) for x, y in out_p]
    r1_out = [bm.verts.new(Vector((x, y, z_seam + 0.25))) for x, y in out_p]
    faces = []
    for k in range(4):
        k2 = (k + 1) % 4
        faces.append(bm.faces.new((r0_in[k], r1_in[k], r1_in[k2], r0_in[k2])))
        faces.append(bm.faces.new((r0_out[k], r0_out[k2], r1_out[k2], r1_out[k])))
        faces.append(bm.faces.new((r0_in[k], r0_in[k2], r0_out[k2], r0_out[k])))
        faces.append(bm.faces.new((r1_in[k], r1_out[k], r1_out[k2], r1_in[k2])))
    for f in faces:
        f.material_index = M_CONCRETE


def add_shaft_internals(bm, z0, z1, include_ladder_platform_at_z0=True, open_south_ladder_door=False):
    """Build hoistway I-beam guide rails, buntons, slotted divider, counterweight cable, and emergency ladderway."""
    # 1. Hoistway guide I-beams (X = -2.02, -0.04, +0.04, +2.02 at Y=5.40) + corner stanchions
    for gx in (-2.02, -0.04, 0.04, 2.02):
        add_ibeam_between(bm, Vector((gx, 5.40, z0)), Vector((gx, 5.40, z1)), width=0.14, depth=0.14, mat=M_METAL_RUST)
    for gx in (-2.02, 0.0, 2.02):
        for gy in (3.88, 6.92):
            add_box(bm, (gx - 0.07, gy - 0.07, z0), (gx + 0.07, gy + 0.07, z1), mat=M_METAL_RUST)

    # Horizontal steel bunton cross-beams every 2.0m
    zb = z0 + 2.0
    while zb <= z1 - 0.2:
        add_ibeam_between(bm, Vector((0.0, 3.88, zb)), Vector((0.0, 6.92, zb)), width=0.12, depth=0.12, mat=M_METAL_RUST)
        add_box(bm, (-2.06, 3.84, zb - 0.06), (2.06, 3.92, zb + 0.06), mat=M_METAL_RUST)
        add_box(bm, (-2.06, 6.88, zb - 0.06), (2.06, 6.96, zb + 0.06), mat=M_METAL_RUST)
        zb += 2.0

    # Right-bay vertical counterweight hoist cables (X = +0.85, +1.05, Y = 5.40)
    add_cylinder_between(bm, Vector((0.85, 5.40, z0)), Vector((0.85, 5.40, z1)), 0.022, segs=8, mat=M_METAL_RAIL)
    add_cylinder_between(bm, Vector((1.05, 5.40, z0)), Vector((1.05, 5.40, z1)), 0.022, segs=8, mat=M_METAL_RAIL)

    # 2. Slotted concrete/steel divider wall between hoistway (-2.10) and ladderway (-2.25)
    add_box(bm, (-2.25, 3.80, z0), (-2.10, 4.70, z1), mat=M_BLOCK)
    add_box(bm, (-2.25, 6.10, z0), (-2.10, 7.00, z1), mat=M_BLOCK)
    # Center bars across viewing slot [Y=4.70..6.10]
    add_box(bm, (-2.23, 4.70, z0), (-2.12, 6.10, z0 + 0.25), mat=M_BLOCK)
    zs = z0 + 1.0
    while zs < z1 - 0.2:
        add_box(bm, (-2.22, 4.70, zs - 0.06), (-2.13, 6.10, zs + 0.06), mat=M_METAL_RUST)
        zs += 1.0

    # 3. Emergency Ladderway (X: -3.65..-2.25, Y: 3.80..7.00)
    if include_ladder_platform_at_z0:
        # Steel landing / rest platform at z0 (flush top at z0 + 0.153 on landing levels, or z0 + 0.08 in tube)
        plat_top = z0 + FLOOR_Z
        # North half & side walk around climb-through hatch [X: -3.45..-2.45, Y: 4.10..5.25]
        add_box(bm, (-3.65, 5.25, plat_top - 0.08), (-2.25, 7.00, plat_top), mat=M_METAL_RAIL)
        add_box(bm, (-3.65, 3.80, plat_top - 0.08), (-2.25, 4.10, plat_top), mat=M_METAL_RAIL)
        add_box(bm, (-3.65, 4.10, plat_top - 0.08), (-3.45, 5.25, plat_top), mat=M_METAL_RAIL)
        add_box(bm, (-2.45, 4.10, plat_top - 0.08), (-2.25, 5.25, plat_top), mat=M_METAL_RAIL)
        # Hatch safety rail along North & West sides of hatch opening
        add_railing(bm, Vector((-3.42, 5.25, plat_top)), Vector((-2.48, 5.25, plat_top)), h=0.95, posts=2)
        # 2-step steel plinth at North wall (X: -3.35..-2.55, Y: 6.20..6.95) so 0.40m + 3.59m vanilla ladder = 3.99m!
        add_box(bm, (-3.35, 6.20, plat_top), (-2.55, 6.95, plat_top + 0.20), mat=M_METAL_RUST)
        add_box(bm, (-3.35, 6.55, plat_top + 0.20), (-2.55, 6.95, plat_top + 0.40), mat=M_METAL_RUST)
        # Visual steel ladder wall brackets on North ladderway wall (Y = 6.90)
        for bz in (plat_top + 1.2, plat_top + 2.4, plat_top + 3.6):
            if bz < z1 - 0.1:
                add_box(bm, (-3.22, 6.72, bz - 0.04), (-2.68, 7.00, bz + 0.04), mat=M_METAL_RUST)


# -------------------------------------------------------------------------------------------------
# Boolean Helper & 9 Piece Builders
# -------------------------------------------------------------------------------------------------

def to_temp_obj(bm, name):
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    ob = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(ob)
    return ob


def boolean_cut_shell(shell_bm, cutter_bms, name):
    shell_obj = to_temp_obj(shell_bm, name + "_tmp_shell")
    cut_objs = []
    for idx, cbm in enumerate(cutter_bms):
        co = to_temp_obj(cbm, f"{name}_tmp_cut_{idx}")
        cut_objs.append(co)
        mod = shell_obj.modifiers.new(f"cut_{idx}", "BOOLEAN")
        mod.operation = "DIFFERENCE"
        mod.solver = "EXACT"
        mod.object = co
    dg = bpy.context.evaluated_depsgraph_get()
    eval_me = bpy.data.meshes.new_from_object(shell_obj.evaluated_get(dg))
    out_bm = bmesh.new()
    out_bm.from_mesh(eval_me)
    bpy.data.meshes.remove(eval_me)
    for co in cut_objs:
        me = co.data
        bpy.data.objects.remove(co)
        bpy.data.meshes.remove(me)
    sme = shell_obj.data
    bpy.data.objects.remove(shell_obj)
    bpy.data.meshes.remove(sme)
    return out_bm


class MinePiece:
    def __init__(self, name, track_center_x=True):
        self.name = name
        self.bm = bmesh.new()
        self.sockets = []
        self.mine_ports = []
        self.probe_centers = []
        self.track_center_x = track_center_x

    def add_tt_socket(self, pos, out_dir):
        self.sockets.append((pos.copy(), Vector((out_dir.x, out_dir.y, 0.0)).normalized()))
        self.mine_ports.append((pos + Z_UP * 1.0, Vector((out_dir.x, out_dir.y, 0.0)).normalized()))


def path_straight(y0, y1, step=1.0):
    n = max(1, math.ceil(abs(y1 - y0) / step))
    dy = (y1 - y0) / n
    sgn = 1.0 if y1 >= y0 else -1.0
    return [(Vector((0.0, y0 + dy * i, 0.0)), Vector((0.0, sgn, 0.0))) for i in range(n + 1)]


def build_blind_shaft_top():
    """Piece 1: CoalMine_BlindShaftTop_01 - Upper headframe hall + East winch room + downward shaft (Z=-4.0)."""
    p = MinePiece("CoalMine_BlindShaftTop_01")

    # Stepped non-self-intersecting outer solid:
    # Build main headframe + winch hall [X:-4.70..+6.45, Y:-4.40..+8.95, Z:-0.60..+8.60]
    # and add the lower shaft sleeve [Z:-4.00..+0.15] cleanly WITHOUT boolean self-overlap!
    shell = bmesh.new()
    add_box(shell, (-4.75, -4.40, -0.60), (6.45, 8.95, 8.60), mat=M_CONCRETE)

    cutters = []
    # Main headframe hall [X:-4.10..+2.75, Y:-3.75..+8.30, arched roof Z=5.8..7.8]
    c_hall = bmesh.new()
    hall_prof = [
        (-4.10, FLOOR_Z), (2.75, FLOOR_Z), (2.75, 5.80), (1.80, 7.10),
        (-0.70, 7.80), (-3.15, 7.10), (-4.10, 5.80),
    ]
    add_prism(c_hall, [(Vector((0.0, -3.75, 0.0)), Vector((0.0, 1.0, 0.0))), (Vector((0.0, 8.30, 0.0)), Vector((0.0, 1.0, 0.0)))], hall_prof, mat=M_CONCRETE)
    cutters.append(c_hall)

    # East Hoist Winch Room (Windenkammer): X[+2.50..+5.80], Y[+1.60..+8.00], Z[FLOOR_Z..+4.65]
    c_winch = bmesh.new()
    add_box(c_winch, (2.50, 1.60, FLOOR_Z), (5.80, 8.00, 4.65), mat=M_CONCRETE)
    cutters.append(c_winch)

    # Downward shaft pit cutout through floor [-3.65..+2.10, Y:3.80..7.00, Z:-0.70..+0.25]
    c_shaft = bmesh.new()
    add_box(c_shaft, (SHAFT_LAD_X0, SHAFT_Y0, -0.70), (SHAFT_HOIST_X1, SHAFT_Y1, 0.25), mat=M_CONCRETE)
    cutters.append(c_shaft)

    # South mine entry cutter
    mine_in, _ = mk_mine_profile()
    c_south = bmesh.new()
    add_prism(c_south, [(Vector((0.0, -4.60, 0.0)), Vector((0.0, 1.0, 0.0))), (Vector((0.0, -3.50, 0.0)), Vector((0.0, 1.0, 0.0)))], mine_in, mat=M_CONCRETE)
    cutters.append(c_south)

    p.bm = boolean_cut_shell(shell, cutters, p.name)
    bmesh.ops.dissolve_degenerate(p.bm, dist=0.001, edges=p.bm.edges[:])

    # Attach non-boolean lower shaft neck [Z: -4.000 .. -0.600] + vertical overlap collar at Z=-4.000
    shaft_in = [(SHAFT_LAD_X0, SHAFT_Y0), (SHAFT_HOIST_X1, SHAFT_Y0), (SHAFT_HOIST_X1, SHAFT_Y1), (SHAFT_LAD_X0, SHAFT_Y1)]
    shaft_out = [(SHAFT_OUT_X0, SHAFT_OUT_Y0), (SHAFT_OUT_X1, SHAFT_OUT_Y0), (SHAFT_OUT_X1, SHAFT_OUT_Y1), (SHAFT_OUT_X0, SHAFT_OUT_Y1)]
    r0i = [p.bm.verts.new(Vector((x, y, -4.000))) for x, y in shaft_in]
    r1i = [p.bm.verts.new(Vector((x, y, -0.600))) for x, y in shaft_in]
    r0o = [p.bm.verts.new(Vector((x, y, -4.000))) for x, y in shaft_out]
    r1o = [p.bm.verts.new(Vector((x, y, -0.600))) for x, y in shaft_out]
    for k in range(4):
        k2 = (k + 1) % 4
        for verts in (
            (r0i[k], r1i[k], r1i[k2], r0i[k2]),
            (r0o[k], r0o[k2], r1o[k2], r1o[k]),
            (r0i[k], r0i[k2], r0o[k2], r0o[k]),
            (r1i[k], r1o[k], r1o[k2], r1i[k2]),
        ):
            f = p.bm.faces.new(verts)
            f.material_index = M_CONCRETE
    add_shaft_vertical_collar(p.bm, -4.000)

    # South CoalMine entry neck + collar
    mine_in, edge_mats = mk_mine_profile()
    mine_out = offset_profile(mine_in, SHELL_THICK)
    sweep_closed_shell(p.bm, [(Vector((0.0, -5.00, 0.0)), Vector((0.0, 1.0, 0.0))), (Vector((0.0, -3.65, 0.0)), Vector((0.0, 1.0, 0.0)))], mine_in, mine_out, edge_mats=edge_mats, outer_mat=M_CONCRETE)
    add_mine_collar(p.bm, Vector((0.0, -5.00, 0.0)), Vector((0.0, -1.0, 0.0)))

    # Double tracks, 3D displaced ballast strip, beveled steel landing apron & right buffer stop
    add_displaced_ballast(p.bm, path_straight(-5.00, 2.20, step=0.45), half_w=2.10, step_s=0.35, chunk_density=1)
    add_detailed_track(p.bm, path_straight(-5.00, 3.72, step=0.9), sleeper_step=0.65, sleeper_start=0.32, sleeper_end_pad=0.30)
    add_beveled_box(p.bm, (-1.95, 2.20, FLOOR_Z - 0.020), (1.95, 3.78, FLOOR_Z - 0.002), bevel=0.005, segs=1, mat=M_METAL_RAIL)
    add_buffer_stop(p.bm, Vector((0.0, 3.35, 0.0)), Vector((0.0, 1.0, 0.0)), +0.735)

    # Shaft internals Z[-4.000..0.000] (ladder platform at -4.000) + upper headframe guide columns to Z=7.20
    add_shaft_internals(p.bm, -4.000, 0.0, include_ladder_platform_at_z0=True)
    for gx in (-2.02, -0.04, 0.04, 2.02):
        add_ibeam_between(p.bm, Vector((gx, 5.40, 0.0)), Vector((gx, 5.40, 7.10)), width=0.14, depth=0.14, mat=M_METAL_RUST)
    for gx in (-2.02, 0.0, 2.02):
        for gy in (3.88, 6.92):
            add_beveled_box(p.bm, (gx - 0.07, gy - 0.07, FLOOR_Z), (gx + 0.07, gy + 0.07, 6.20), bevel=0.008, segs=1, mat=M_METAL_RUST)

    # Shaft perimeter safety railings (left bay open for Mine_Cage_01 docking, right bay closed gate + grate)
    add_railing(p.bm, Vector((-2.15, 3.75, FLOOR_Z)), Vector((-2.15, 7.05, FLOOR_Z)), posts=3)
    add_railing(p.bm, Vector((-2.15, 7.05, FLOOR_Z)), Vector((2.15, 7.05, FLOOR_Z)), posts=4)
    add_railing(p.bm, Vector((2.15, 7.05, FLOOR_Z)), Vector((2.15, 3.75, FLOOR_Z)), posts=3)
    add_railing(p.bm, Vector((0.05, 3.75, FLOOR_Z)), Vector((2.15, 3.75, FLOOR_Z)), posts=3)
    for gy in (4.1, 4.6, 5.1, 5.6, 6.1, 6.6):
        add_beveled_box(p.bm, (0.10, gy - 0.04, FLOOR_Z - 0.04), (1.98, gy + 0.04, FLOOR_Z - 0.01), bevel=0.004, segs=1, mat=M_METAL_RUST)
    # Ladderway entrance safety gate on West side & plinth at landing
    add_beveled_box(p.bm, (-3.65, 3.76, FLOOR_Z), (-3.50, 3.84, 2.30), bevel=0.006, segs=1, mat=M_METAL_RUST)
    add_beveled_box(p.bm, (-2.40, 3.76, FLOOR_Z), (-2.25, 3.84, 2.30), bevel=0.006, segs=1, mat=M_METAL_RUST)
    add_beveled_box(p.bm, (-3.65, 3.76, 2.22), (-2.25, 3.84, 2.35), bevel=0.006, segs=1, mat=M_METAL_RUST)

    # Overhead Sheave Headframe Bridge (Z = 5.45..6.45) + 24-seg Spoked Grooved Sheave Wheels (O 1.80m)
    for by in (4.85, 5.95):
        add_ibeam_between(p.bm, Vector((-2.35, by, 5.55)), Vector((2.45, by, 5.55)), width=0.18, depth=0.26, mat=M_METAL_RUST)
    for sx in (-0.95, 0.95):
        cy, cz = 5.40, 6.35
        for by in (4.85, 5.95):
            add_beveled_box(p.bm, (sx - 0.16, by - 0.14, 5.65), (sx + 0.16, by + 0.14, 6.45), bevel=0.010, segs=2, mat=M_METAL_RAIL)
        add_cylinder_between(p.bm, Vector((sx, 4.75, cz)), Vector((sx, 6.05, cz)), 0.08, segs=16, mat=M_METAL_RAIL)
        add_cylinder_between(p.bm, Vector((sx, 5.26, cz)), Vector((sx, 5.54, cz)), 0.22, segs=16, mat=M_METAL_RUST)
        R_wheel = 0.88
        for k in range(24):
            a0 = 2.0 * math.pi * k / 24.0
            a1 = 2.0 * math.pi * (k + 1) / 24.0
            p0 = Vector((sx, cy + R_wheel * math.cos(a0), cz + R_wheel * math.sin(a0)))
            p1 = Vector((sx, cy + R_wheel * math.cos(a1), cz + R_wheel * math.sin(a1)))
            add_cylinder_between(p.bm, p0, p1, 0.075, segs=8, mat=M_METAL_RUST)
        for k in range(6):
            a = 2.0 * math.pi * k / 6.0
            p_rim = Vector((sx, cy + R_wheel * math.cos(a), cz + R_wheel * math.sin(a)))
            add_cylinder_between(p.bm, Vector((sx, cy, cz)), p_rim, 0.044, segs=8, mat=M_METAL_RUST)

    # East Hoist Winch Room Machinery (X: 3.10..5.45, Y: 4.30..6.70)
    add_beveled_box(p.bm, (3.15, 4.30, FLOOR_Z), (5.55, 6.75, FLOOR_Z + 0.52), bevel=0.015, segs=2, mat=M_CONCRETE)
    drum_z = FLOOR_Z + 1.40
    for dy in (4.45, 6.55):
        add_beveled_box(p.bm, (3.65, dy - 0.14, FLOOR_Z + 0.52), (4.25, dy + 0.14, drum_z + 0.12), bevel=0.012, segs=2, mat=M_METAL_RUST)
    add_cylinder_between(p.bm, Vector((3.95, 4.68, drum_z)), Vector((3.95, 6.32, drum_z)), 0.70, segs=24, mat=M_METAL_RAIL)
    # Helical wire-rope wrap ribs along hoist drum barrel
    for wr_idx in range(14):
        wy_wr = 4.74 + wr_idx * 0.112
        add_cylinder_between(p.bm, Vector((3.95, wy_wr - 0.016, drum_z)), Vector((3.95, wy_wr + 0.016, drum_z)), 0.722, segs=24, mat=M_METAL_RUST)
    add_cylinder_between(p.bm, Vector((3.95, 4.58, drum_z)), Vector((3.95, 4.68, drum_z)), 0.84, segs=24, mat=M_METAL_RUST)
    add_cylinder_between(p.bm, Vector((3.95, 6.32, drum_z)), Vector((3.95, 6.42, drum_z)), 0.84, segs=24, mat=M_METAL_RUST)
    add_beveled_box(p.bm, (4.65, 5.15, FLOOR_Z + 0.52), (5.35, 6.05, FLOOR_Z + 1.32), bevel=0.012, segs=2, mat=M_METAL_RUST)
    add_cylinder_between(p.bm, Vector((4.25, 5.55, drum_z)), Vector((4.85, 5.55, drum_z)), 0.22, segs=14, mat=M_METAL_RAIL)
    add_beveled_box(p.bm, (3.30, 2.35, FLOOR_Z), (4.25, 3.05, FLOOR_Z + 0.98), bevel=0.012, segs=2, mat=M_METAL_RUST)
    add_cylinder_between(p.bm, Vector((3.65, 2.70, FLOOR_Z + 0.98)), Vector((3.65, 2.55, FLOOR_Z + 1.35)), 0.022, segs=8, mat=M_METAL_RAIL)
    add_railing(p.bm, Vector((2.85, 3.30, FLOOR_Z)), Vector((2.85, 7.60, FLOOR_Z)), posts=4)

    # Taut steel hoist cables: drum -> sheaves -> down shaft
    add_cylinder_between(p.bm, Vector((3.95, 5.10, drum_z + 0.65)), Vector((-0.95, 5.10, 6.35 + 0.85)), 0.022, segs=8, mat=M_METAL_RAIL)
    add_cylinder_between(p.bm, Vector((-0.95, 5.40, 6.35 + 0.85)), Vector((-0.95, 5.40, -4.0)), 0.024, segs=8, mat=M_METAL_RAIL)
    add_cylinder_between(p.bm, Vector((3.95, 5.85, drum_z + 0.65)), Vector((0.95, 5.85, 6.35 + 0.85)), 0.022, segs=8, mat=M_METAL_RAIL)

    # Cavern I-beam ribs & overhead vent hood (bulkhead lamps mounted via .et)
    for cy in (-2.0, 0.6, 3.2, 7.6):
        add_ibeam_between(p.bm, Vector((-4.02, cy, FLOOR_Z)), Vector((-4.02, cy, 5.80)), width=0.16, depth=0.16, mat=M_METAL_RUST)
        add_ibeam_between(p.bm, Vector((2.66, cy, FLOOR_Z)), Vector((2.66, cy, 5.80)), width=0.16, depth=0.16, mat=M_METAL_RUST)
        add_ibeam_between(p.bm, Vector((-4.02, cy, 5.75)), Vector((-0.70, cy, 7.68)), width=0.16, depth=0.16, mat=M_METAL_RUST)
        add_ibeam_between(p.bm, Vector((-0.70, cy, 7.68)), Vector((2.66, cy, 5.75)), width=0.16, depth=0.16, mat=M_METAL_RUST)
    add_vent_duct(p.bm, path_straight(-5.0, -3.55, step=0.48), x_off=1.92, z_off=2.12, radius=0.20)
    add_beveled_box(p.bm, (1.66, -3.76, 1.86), (2.18, -3.66, 2.38), bevel=0.008, segs=1, mat=M_METAL_RUST)

    p.mine_ports.append((Vector((0.0, -5.0, 1.4)), Vector((0.0, -1.0, 0.0))))
    p.mine_ports.append((Vector((-0.8, 5.4, -4.0)), Vector((0.0, 0.0, -1.0))))
    p.probe_centers.extend([Vector((-0.6, 0.5, 2.0)), Vector((4.2, 5.0, 2.0))])
    return p


def build_shaft_mid_landing():
    """Piece 2: CoalMine_ShaftMidLanding_01 - 8.000m pass-through mid-level station (Z=-4..+4) + West TT_ socket."""
    p = MinePiece("CoalMine_ShaftMidLanding_01")

    # Main landing cavern shell [X:-5.95..+4.25, Y:-4.40..+8.30, Z:-0.60..+4.000]
    shell = bmesh.new()
    add_box(shell, (-5.95, -4.40, -0.60), (4.25, 8.30, 4.000), mat=M_CONCRETE)

    cutters = []
    # Landing hall interior [X:-5.35..+3.60, Y:-3.75..+7.65, Z:FLOOR_Z..+3.35]
    c_hall = bmesh.new()
    add_box(c_hall, (-5.35, -3.75, FLOOR_Z), (3.60, 7.65, 3.35), mat=M_CONCRETE)
    cutters.append(c_hall)

    # Through-going shaft opening [X:-3.65..+2.10, Y:+3.80..+7.00, Z:-0.70..+4.10]
    c_shaft = bmesh.new()
    add_box(c_shaft, (SHAFT_LAD_X0, SHAFT_Y0, -0.70), (SHAFT_HOIST_X1, SHAFT_Y1, 4.10), mat=M_CONCRETE)
    cutters.append(c_shaft)

    # South mine entry cutter
    mine_in, _ = mk_mine_profile()
    c_south = bmesh.new()
    add_prism(c_south, [(Vector((0.0, -4.60, 0.0)), Vector((0.0, 1.0, 0.0))), (Vector((0.0, -3.50, 0.0)), Vector((0.0, 1.0, 0.0)))], mine_in, mat=M_CONCRETE)
    cutters.append(c_south)

    # West TT_ portal cutter at X=-6.10..-5.15, Y=+1.50
    tt_in = mk_tt_profile()
    c_west = bmesh.new()
    add_prism(c_west, [(Vector((-5.15, 1.50, FLOOR_Z)), Vector((-1.0, 0.0, 0.0))), (Vector((-6.15, 1.50, 0.0)), Vector((-1.0, 0.0, 0.0)))], tt_in, mat=M_TT_EARTH)
    cutters.append(c_west)

    p.bm = boolean_cut_shell(shell, cutters, p.name)
    bmesh.ops.dissolve_degenerate(p.bm, dist=0.001, edges=p.bm.edges[:])

    # Non-boolean lower shaft neck [Z: -4.000 .. -0.600] + vertical overlap collars at -4.000 & +4.000
    shaft_in = [(SHAFT_LAD_X0, SHAFT_Y0), (SHAFT_HOIST_X1, SHAFT_Y0), (SHAFT_HOIST_X1, SHAFT_Y1), (SHAFT_LAD_X0, SHAFT_Y1)]
    shaft_out = [(SHAFT_OUT_X0, SHAFT_OUT_Y0), (SHAFT_OUT_X1, SHAFT_OUT_Y0), (SHAFT_OUT_X1, SHAFT_OUT_Y1), (SHAFT_OUT_X0, SHAFT_OUT_Y1)]
    r0i = [p.bm.verts.new(Vector((x, y, -4.000))) for x, y in shaft_in]
    r1i = [p.bm.verts.new(Vector((x, y, -0.600))) for x, y in shaft_in]
    r0o = [p.bm.verts.new(Vector((x, y, -4.000))) for x, y in shaft_out]
    r1o = [p.bm.verts.new(Vector((x, y, -0.600))) for x, y in shaft_out]
    for k in range(4):
        k2 = (k + 1) % 4
        for verts in (
            (r0i[k], r1i[k], r1i[k2], r0i[k2]),
            (r0o[k], r0o[k2], r1o[k2], r1o[k]),
            (r0i[k], r0i[k2], r0o[k2], r0o[k]),
            (r1i[k], r1o[k], r1o[k2], r1i[k2]),
        ):
            f = p.bm.faces.new(verts)
            f.material_index = M_CONCRETE
    add_shaft_vertical_collar(p.bm, -4.000)
    add_shaft_vertical_collar(p.bm, 4.000)

    # South CoalMine entry neck + collar
    mine_in, edge_mats = mk_mine_profile()
    mine_out = offset_profile(mine_in, SHELL_THICK)
    sweep_closed_shell(p.bm, [(Vector((0.0, -5.00, 0.0)), Vector((0.0, 1.0, 0.0))), (Vector((0.0, -3.65, 0.0)), Vector((0.0, 1.0, 0.0)))], mine_in, mine_out, edge_mats=edge_mats, outer_mat=M_CONCRETE)
    add_mine_collar(p.bm, Vector((0.0, -5.00, 0.0)), Vector((0.0, -1.0, 0.0)))

    # West TT_ stub [X=-5.35 .. -6.55] -> socket "1" at (-6.55, 1.50, 1.00)
    sock1 = add_tt_stub_with_sleeve(p.bm, Vector((-5.35, 1.50, 0.0)), Vector((-1.0, 0.0, 0.0)), stub_len=1.20, ramp_start_z=FLOOR_Z, ramp_len=0.95)
    p.add_tt_socket(sock1, Vector((-1.0, 0.0, 0.0)))

    # Double tracks, 3D displaced ballast, beveled apron, buffer stop, safety railings
    add_displaced_ballast(p.bm, path_straight(-5.00, 2.20, step=0.45), half_w=2.10, step_s=0.35, chunk_density=1)
    add_detailed_track(p.bm, path_straight(-5.00, 3.72, step=0.9), sleeper_step=0.65, sleeper_start=0.32, sleeper_end_pad=0.30)
    add_beveled_box(p.bm, (-1.95, 2.20, FLOOR_Z - 0.020), (1.95, 3.78, FLOOR_Z - 0.002), bevel=0.005, segs=1, mat=M_METAL_RAIL)
    add_buffer_stop(p.bm, Vector((0.0, 3.35, 0.0)), Vector((0.0, 1.0, 0.0)), +0.735)

    # Shaft internals for both lower [-4..0] and upper [0..+4]
    add_shaft_internals(p.bm, -4.000, 0.0, include_ladder_platform_at_z0=True)
    add_shaft_internals(p.bm, 0.0, 4.000, include_ladder_platform_at_z0=True)
    add_railing(p.bm, Vector((-2.15, 3.75, FLOOR_Z)), Vector((-2.15, 7.05, FLOOR_Z)), posts=3)
    add_railing(p.bm, Vector((-2.15, 7.05, FLOOR_Z)), Vector((2.15, 7.05, FLOOR_Z)), posts=4)
    add_railing(p.bm, Vector((2.15, 7.05, FLOOR_Z)), Vector((2.15, 3.75, FLOOR_Z)), posts=3)
    add_railing(p.bm, Vector((0.05, 3.75, FLOOR_Z)), Vector((2.15, 3.75, FLOOR_Z)), posts=3)
    # Ladderway landing doorway frame & masonry flanking piers (real vanilla switchgear & lamps mounted via .et)
    add_beveled_box(p.bm, (-5.35, 0.10, FLOOR_Z), (-5.20, 0.62, 2.75), bevel=0.012, segs=2, mat=M_BLOCK)
    add_beveled_box(p.bm, (-5.35, 2.38, FLOOR_Z), (-5.20, 2.90, 2.75), bevel=0.012, segs=2, mat=M_BLOCK)
    add_ibeam_between(p.bm, Vector((-5.25, 0.0, FLOOR_Z)), Vector((-5.25, 0.0, 3.30)), mat=M_METAL_RUST)
    add_ibeam_between(p.bm, Vector((3.50, 0.0, FLOOR_Z)), Vector((3.50, 0.0, 3.30)), mat=M_METAL_RUST)
    add_ibeam_between(p.bm, Vector((-5.25, 0.0, 3.22)), Vector((3.50, 0.0, 3.22)), mat=M_METAL_RUST)

    p.mine_ports.append((Vector((0.0, -5.0, 1.4)), Vector((0.0, -1.0, 0.0))))
    p.mine_ports.append((Vector((-0.8, 5.4, -4.0)), Vector((0.0, 0.0, -1.0))))
    p.mine_ports.append((Vector((-0.8, 5.4, 4.0)), Vector((0.0, 0.0, 1.0))))
    p.probe_centers.append(Vector((-0.5, 0.5, 1.6)))
    return p


def build_shaft_bottom():
    """Piece 3: CoalMine_ShaftBottom_01 - Pit-bottom cavern (Z=-2.95..+8.000), open top shaft, sump, mezzanine, 2 TT_ sockets."""
    p = MinePiece("CoalMine_ShaftBottom_01")

    # Main cavern monolith: X[-6.00..+5.65], Y[-4.40..+9.85], Z[-2.95..+8.000] (exact 8.000m top!)
    shell = bmesh.new()
    add_box(shell, (-6.00, -4.40, -2.95), (5.65, 9.85, 8.000), mat=M_CONCRETE)

    cutters = []
    # Vaulted cavern interior [X:-5.35..+5.00, Y:-3.75..+9.20, arched roof Z=5.35..7.35]
    c_cav = bmesh.new()
    cav_prof = [
        (-5.35, FLOOR_Z), (5.00, FLOOR_Z), (5.00, 5.35), (4.30, 6.30),
        (2.80, 7.00), (0.00, 7.35), (-2.80, 7.00), (-4.55, 6.30), (-5.35, 5.35),
    ]
    add_prism(c_cav, [(Vector((0.0, -3.75, 0.0)), Vector((0.0, 1.0, 0.0))), (Vector((0.0, 9.20, 0.0)), Vector((0.0, 1.0, 0.0)))], cav_prof, mat=M_CONCRETE)
    cutters.append(c_cav)

    # Open-top hoistway + ladderway cutout [X:-3.65..+2.10, Y:+3.80..+7.00, Z:-2.20..+8.15]
    c_shaft = bmesh.new()
    add_box(c_shaft, (SHAFT_LAD_X0, SHAFT_Y0, -2.20), (SHAFT_HOIST_X1, SHAFT_Y1, 8.15), mat=M_CONCRETE)
    cutters.append(c_shaft)

    # South mine tunnel opening
    mine_in, _ = mk_mine_profile()
    c_south = bmesh.new()
    add_prism(c_south, [(Vector((0.0, -4.60, 0.0)), Vector((0.0, 1.0, 0.0))), (Vector((0.0, -3.50, 0.0)), Vector((0.0, 1.0, 0.0)))], mine_in, mat=M_CONCRETE)
    cutters.append(c_south)

    # West TT_ portal cutter at X=-6.15..-5.15, Y=+1.50
    tt_in = mk_tt_profile()
    c_west = bmesh.new()
    add_prism(c_west, [(Vector((-5.15, 1.50, FLOOR_Z)), Vector((-1.0, 0.0, 0.0))), (Vector((-6.15, 1.50, 0.0)), Vector((-1.0, 0.0, 0.0)))], tt_in, mat=M_TT_EARTH)
    cutters.append(c_west)

    # North TT_ portal cutter at Y=+9.00..+10.05, X=0.0
    c_north = bmesh.new()
    add_prism(c_north, [(Vector((0.0, 9.00, FLOOR_Z)), Vector((0.0, 1.0, 0.0))), (Vector((0.0, 10.05, 0.0)), Vector((0.0, 1.0, 0.0)))], tt_in, mat=M_TT_EARTH)
    cutters.append(c_north)

    p.bm = boolean_cut_shell(shell, cutters, p.name)
    bmesh.ops.dissolve_degenerate(p.bm, dist=0.001, edges=p.bm.edges[:])

    # Vertical overlap collar at top seam Z = +8.000m (for stacking ShaftTube_4m / MidLanding)
    add_shaft_vertical_collar(p.bm, 8.000)

    # South CoalMine entry neck + collar
    mine_in, edge_mats = mk_mine_profile()
    mine_out = offset_profile(mine_in, SHELL_THICK)
    sweep_closed_shell(p.bm, [(Vector((0.0, -5.00, 0.0)), Vector((0.0, 1.0, 0.0))), (Vector((0.0, -3.65, 0.0)), Vector((0.0, 1.0, 0.0)))], mine_in, mine_out, edge_mats=edge_mats, outer_mat=M_CONCRETE)
    add_mine_collar(p.bm, Vector((0.0, -5.00, 0.0)), Vector((0.0, -1.0, 0.0)))

    # West & North TT_ adapter stubs
    sock1 = add_tt_stub_with_sleeve(p.bm, Vector((-5.35, 1.50, 0.0)), Vector((-1.0, 0.0, 0.0)), stub_len=1.20, ramp_start_z=FLOOR_Z, ramp_len=0.95)
    p.add_tt_socket(sock1, Vector((-1.0, 0.0, 0.0)))
    sock2 = add_tt_stub_with_sleeve(p.bm, Vector((0.00, 9.20, 0.0)), Vector((0.0, 1.0, 0.0)), stub_len=2.00, ramp_start_z=FLOOR_Z, ramp_len=1.00)
    p.add_tt_socket(sock2, Vector((0.0, 1.0, 0.0)))

    # Double narrow-gauge tracks + 3D displaced ballast + beveled landing apron + right buffer stop
    add_displaced_ballast(p.bm, path_straight(-5.00, 2.20, step=0.45), half_w=2.10, step_s=0.35, chunk_density=1)
    add_detailed_track(p.bm, path_straight(-5.00, 3.72, step=0.9), sleeper_step=0.65, sleeper_start=0.32, sleeper_end_pad=0.30)
    add_beveled_box(p.bm, (-1.95, 2.20, FLOOR_Z - 0.020), (1.95, 3.78, FLOOR_Z - 0.002), bevel=0.005, segs=1, mat=M_METAL_RAIL)
    add_buffer_stop(p.bm, Vector((0.0, 3.35, 0.0)), Vector((0.0, 1.0, 0.0)), +0.735)

    # Left-bay steel cage landing bumper beams in sump (-0.12..+0.04) so Mine_Cage_01 docks flush at FLOOR_Z!
    for by in (4.10, 6.70):
        add_ibeam_between(p.bm, Vector((-2.02, by, -0.04)), Vector((-0.04, by, -0.04)), width=0.14, depth=0.14, mat=M_METAL_RUST)

    # Cavern structural steel H-beams + masonry accents
    for cy in (-2.2, 0.2, 2.6, 8.2):
        add_ibeam_between(p.bm, Vector((-5.25, cy, FLOOR_Z)), Vector((-5.25, cy, 5.35)), width=0.16, depth=0.16, mat=M_METAL_RUST)
        add_ibeam_between(p.bm, Vector((4.88, cy, FLOOR_Z)), Vector((4.88, cy, 5.35)), width=0.16, depth=0.16, mat=M_METAL_RUST)
        add_ibeam_between(p.bm, Vector((-5.25, cy, 5.32)), Vector((-2.80, cy, 6.90)), width=0.16, depth=0.16, mat=M_METAL_RUST)
        add_ibeam_between(p.bm, Vector((-2.80, cy, 6.90)), Vector((0.0, cy, 7.22)), width=0.16, depth=0.16, mat=M_METAL_RUST)
        add_ibeam_between(p.bm, Vector((0.0, cy, 7.22)), Vector((2.80, cy, 6.90)), width=0.16, depth=0.16, mat=M_METAL_RUST)
        add_ibeam_between(p.bm, Vector((2.80, cy, 6.90)), Vector((4.88, cy, 5.32)), width=0.16, depth=0.16, mat=M_METAL_RUST)

    add_box(p.bm, (-5.33, 9.05, FLOOR_Z), (-1.10, 9.22, 3.10), mat=M_BLOCK)
    add_box(p.bm, (1.10, 9.05, FLOOR_Z), (4.98, 9.22, 3.10), mat=M_BLOCK)
    add_box(p.bm, (-5.35, 0.10, FLOOR_Z), (-5.20, 0.62, 2.75), mat=M_BLOCK)
    add_box(p.bm, (-5.35, 2.38, FLOOR_Z), (-5.20, 2.90, 2.75), mat=M_BLOCK)

    # Hoist Shaft & Emergency Ladderway (sump water + 0..4m + 4..8m)
    add_box(p.bm, (SHAFT_LAD_X0 + 0.02, SHAFT_Y0 + 0.02, -2.25), (SHAFT_HOIST_X1 - 0.02, SHAFT_Y1 - 0.02, -2.14), mat=M_WATER)
    add_shaft_internals(p.bm, 0.0, 4.000, include_ladder_platform_at_z0=False)
    add_shaft_internals(p.bm, 4.000, 8.000, include_ladder_platform_at_z0=True)
    # Bottom ladder plinth in ladderway at landing floor [X:-3.35..-2.55, Y:6.20..6.95]
    add_box(p.bm, (-3.35, 6.20, FLOOR_Z), (-2.55, 6.95, FLOOR_Z + 0.20), mat=M_METAL_RUST)
    add_box(p.bm, (-3.35, 6.55, FLOOR_Z + 0.20), (-2.55, 6.95, FLOOR_Z + 0.40), mat=M_METAL_RUST)

    # Shaft perimeter safety railings & right-bay safety grate + suspended steel counterweight (Z=4.6..6.8)
    add_railing(p.bm, Vector((-2.15, 3.75, FLOOR_Z)), Vector((-2.15, 7.05, FLOOR_Z)), posts=3)
    add_railing(p.bm, Vector((-2.15, 7.05, FLOOR_Z)), Vector((2.15, 7.05, FLOOR_Z)), posts=4)
    add_railing(p.bm, Vector((2.15, 7.05, FLOOR_Z)), Vector((2.15, 3.75, FLOOR_Z)), posts=3)
    add_railing(p.bm, Vector((0.05, 3.75, FLOOR_Z)), Vector((2.15, 3.75, FLOOR_Z)), posts=3)
    for gy in (4.1, 4.6, 5.1, 5.6, 6.1, 6.6):
        add_box(p.bm, (0.10, gy - 0.04, FLOOR_Z - 0.04), (1.98, gy + 0.04, FLOOR_Z - 0.01), mat=M_METAL_RUST)
    for gx in (0.35, 0.85, 1.35, 1.85):
        add_box(p.bm, (gx - 0.03, 3.85, FLOOR_Z - 0.05), (gx + 0.03, 6.95, FLOOR_Z - 0.02), mat=M_METAL_RUST)
    # Steel Counterweight Block suspended in right bay at Z=4.6..6.7
    add_box(p.bm, (0.55, 5.10, 4.60), (1.35, 5.70, 6.70), mat=M_METAL_RAIL)
    add_box(p.bm, (0.45, 5.20, 4.75), (1.45, 5.60, 4.95), mat=M_METAL_RUST)
    add_box(p.bm, (0.45, 5.20, 6.35), (1.45, 5.60, 6.55), mat=M_METAL_RUST)

    # East Mezzanine Balcony (Z=3.10m) + 16 beveled steps + volute dewatering pump (switchgear & lamps via .et)
    mez_z = 3.10
    add_beveled_box(p.bm, (2.75, 2.90, mez_z - 0.16), (4.98, 8.85, mez_z), bevel=0.015, segs=2, mat=M_CONCRETE)
    for sy in (3.00, 5.80, 8.65):
        add_ibeam_between(p.bm, Vector((2.90, sy, FLOOR_Z)), Vector((2.90, sy, mez_z - 0.16)), width=0.16, depth=0.16, mat=M_METAL_RUST)
    add_railing(p.bm, Vector((2.82, 2.95, mez_z)), Vector((2.82, 8.80, mez_z)), posts=5)
    n_steps = 16
    y_s0, y_s1 = -0.70, 2.90
    dy_step = (y_s1 - y_s0) / n_steps
    dz_step = (mez_z - FLOOR_Z) / n_steps
    for i in range(n_steps):
        sy0 = y_s0 + dy_step * i
        sy1 = y_s0 + dy_step * (i + 1) + 0.02
        sz_top = FLOOR_Z + dz_step * (i + 1)
        sz_bot = max(FLOOR_Z - 0.05, sz_top - 0.28)
        add_beveled_box(p.bm, (3.65, sy0, sz_bot), (4.98, sy1, sz_top), bevel=0.008, segs=1, mat=M_CONCRETE)
    add_ibeam_between(p.bm, Vector((3.68, y_s0, FLOOR_Z)), Vector((3.68, y_s1, mez_z)), width=0.08, depth=0.14, mat=M_METAL_RUST)
    add_railing(p.bm, Vector((3.68, y_s0, FLOOR_Z)), Vector((3.68, y_s1, mez_z)), h=1.02, posts=4)

    # Detailed Volute Dewatering Pump + flanged pipes under stairs
    add_beveled_box(p.bm, (4.00, 1.55, FLOOR_Z), (4.88, 2.65, FLOOR_Z + 0.22), bevel=0.012, segs=2, mat=M_CONCRETE)
    add_cylinder_between(p.bm, Vector((4.25, 2.05, FLOOR_Z + 0.45)), Vector((4.78, 2.05, FLOOR_Z + 0.45)), 0.20, segs=16, mat=M_METAL_RUST)
    add_cylinder_between(p.bm, Vector((4.15, 2.38, FLOOR_Z + 0.45)), Vector((4.38, 2.38, FLOOR_Z + 0.45)), 0.26, segs=16, mat=M_METAL_RAIL)
    add_cylinder_between(p.bm, Vector((4.26, 2.38, FLOOR_Z + 0.65)), Vector((4.26, 2.38, 2.15)), 0.08, segs=12, mat=M_METAL_RAIL)
    add_cylinder_between(p.bm, Vector((4.26, 2.38, 2.15)), Vector((5.02, 2.38, 2.15)), 0.08, segs=12, mat=M_METAL_RAIL)

    # South vent hood
    add_vent_duct(p.bm, path_straight(-5.0, -3.55, step=0.48), x_off=1.92, z_off=2.12, radius=0.20)
    add_beveled_box(p.bm, (1.66, -3.76, 1.86), (2.18, -3.66, 2.38), bevel=0.008, segs=1, mat=M_METAL_RUST)

    p.mine_ports.append((Vector((0.0, -5.0, 1.4)), Vector((0.0, -1.0, 0.0))))
    p.mine_ports.append((Vector((-0.8, 5.4, 8.0)), Vector((0.0, 0.0, 1.0))))
    p.probe_centers.extend([Vector((0.0, 0.0, 1.8)), Vector((-4.2, 5.5, 1.8)), Vector((3.5, 5.5, 4.2))])
    return p


def build_shaft_tube_4m():
    """Piece 4: CoalMine_ShaftTube_4m - Stackable 4.000m vertical shaft tube + emergency ladderway."""
    p = MinePiece("CoalMine_ShaftTube_4m", track_center_x=False)
    shaft_in = [(SHAFT_LAD_X0, SHAFT_Y0), (SHAFT_HOIST_X1, SHAFT_Y0), (SHAFT_HOIST_X1, SHAFT_Y1), (SHAFT_LAD_X0, SHAFT_Y1)]
    shaft_out = [(SHAFT_OUT_X0, SHAFT_OUT_Y0), (SHAFT_OUT_X1, SHAFT_OUT_Y0), (SHAFT_OUT_X1, SHAFT_OUT_Y1), (SHAFT_OUT_X0, SHAFT_OUT_Y1)]

    # Build in 1.0m segments with subtle concrete pour-joint ribs
    z_steps = [0.0, 1.0, 2.0, 3.0, 4.0]
    rings_in = [[p.bm.verts.new(Vector((x, y, z))) for x, y in shaft_in] for z in z_steps]
    rings_out = [[p.bm.verts.new(Vector((x, y, z))) for x, y in shaft_out] for z in z_steps]
    for zi in range(len(z_steps) - 1):
        for k in range(4):
            k2 = (k + 1) % 4
            for verts in (
                (rings_in[zi][k], rings_in[zi + 1][k], rings_in[zi + 1][k2], rings_in[zi][k2]),
                (rings_out[zi][k], rings_out[zi][k2], rings_out[zi + 1][k2], rings_out[zi + 1][k]),
            ):
                f = p.bm.faces.new(verts)
                f.material_index = M_CONCRETE
    for zi, rev in ((0, False), (-1, True)):
        for k in range(4):
            k2 = (k + 1) % 4
            verts = (rings_in[zi][k], rings_in[zi][k2], rings_out[zi][k2], rings_out[zi][k]) if not rev else (rings_in[zi][k], rings_out[zi][k], rings_out[zi][k2], rings_in[zi][k2])
            f = p.bm.faces.new(verts)
            f.material_index = M_CONCRETE

    add_shaft_vertical_collar(p.bm, 0.0)
    add_shaft_vertical_collar(p.bm, 4.0)
    add_shaft_internals(p.bm, 0.0, 4.0, include_ladder_platform_at_z0=True)

    p.mine_ports.append((Vector((-0.8, 5.4, 0.0)), Vector((0.0, 0.0, -1.0))))
    p.mine_ports.append((Vector((-0.8, 5.4, 4.0)), Vector((0.0, 0.0, 1.0))))
    p.probe_centers.append(Vector((-0.8, 5.4, 2.0)))
    return p


def build_mine_cage():
    """Piece 5: Mine_Cage_01 - Standalone scriptable elevator cage (origin = (-0.95, +5.40, 0.00) in station)."""
    p = MinePiece("Mine_Cage_01", track_center_x=False)

    # Beveled steel floor deck: X[-0.82..+0.82], Y[-1.42..+1.42], Z[0.053..0.153]
    add_beveled_box(p.bm, (-0.82, -1.42, 0.053), (0.82, 1.42, FLOOR_Z), bevel=0.008, segs=2, mat=M_METAL_RAIL)
    # Under-deck structural chassis beams
    for cy in (-1.20, 0.0, 1.20):
        add_beveled_box(p.bm, (-0.80, cy - 0.06, -0.02), (0.80, cy + 0.06, 0.053), bevel=0.006, segs=1, mat=M_METAL_RUST)

    # Seated steel rail-mounting channel stringers + exact 0.735m narrow-gauge Vignoles rails inside cage
    for rx in (-0.1525, 0.5825):
        add_beveled_box(p.bm, (rx - 0.062, -1.38, FLOOR_Z), (rx + 0.062, 1.36, FLOOR_Z + 0.020), bevel=0.003, segs=1, mat=M_METAL_RUST)
    cage_s = [(Vector((0.0, -1.38, 0.0)), Vector((0.0, 1.0, 0.0))), (Vector((0.0, 1.36, 0.0)), Vector((0.0, 1.0, 0.0)))]
    add_rail_along(p.bm, cage_s, -0.1525, mat=M_METAL_RAIL)
    add_rail_along(p.bm, cage_s, 0.5825, mat=M_METAL_RAIL)

    # 6 structural steel stanchions + X-braced side panels + kickplates
    for cx in (-0.78, 0.78):
        for cy in (-1.36, 0.0, 1.36):
            add_beveled_box(p.bm, (cx - 0.04, cy - 0.04, FLOOR_Z), (cx + 0.04, cy + 0.04, 2.46), bevel=0.006, segs=1, mat=M_METAL_RUST)
    for sx in (-0.79, 0.79):
        add_beveled_box(p.bm, (sx - 0.02, -1.36, FLOOR_Z), (sx + 0.02, 1.36, FLOOR_Z + 0.28), bevel=0.004, segs=1, mat=M_METAL_RUST)
        for sz in (0.95, 1.65, 2.38):
            add_beveled_box(p.bm, (sx - 0.02, -1.36, sz), (sx + 0.02, 1.36, sz + 0.06), bevel=0.004, segs=1, mat=M_METAL_RUST)
        for y0, y1 in ((-1.32, -0.04), (0.04, 1.32)):
            add_cylinder_between(p.bm, Vector((sx, y0, FLOOR_Z + 0.30)), Vector((sx, y1, 2.35)), 0.018, segs=8, mat=M_METAL_RAIL)
            add_cylinder_between(p.bm, Vector((sx, y1, FLOOR_Z + 0.30)), Vector((sx, y0, 2.35)), 0.018, segs=8, mat=M_METAL_RAIL)

    # North rear folding-mesh safety gate & South open entry header
    for sz in (0.45, 1.05, 1.70, 2.34):
        add_beveled_box(p.bm, (-0.76, 1.34, sz), (0.76, 1.40, sz + 0.06), bevel=0.004, segs=1, mat=M_METAL_RUST)
    add_beveled_box(p.bm, (-0.76, -1.40, 2.30), (0.76, -1.32, 2.46), bevel=0.005, segs=1, mat=M_METAL_RUST)

    # Protective canopy roof + lifting bridle & forged shackle (Z=2.42..2.80)
    add_beveled_box(p.bm, (-0.84, -1.44, 2.42), (0.84, 1.44, 2.50), bevel=0.008, segs=2, mat=M_METAL_RUST)
    add_ibeam_between(p.bm, Vector((-0.82, 0.0, 2.55)), Vector((0.82, 0.0, 2.55)), width=0.12, depth=0.14, mat=M_METAL_RAIL)
    add_beveled_box(p.bm, (-0.18, -0.18, 2.58), (0.18, 0.18, 2.82), bevel=0.010, segs=2, mat=M_METAL_RAIL)

    # 4 bolted U-channel guide-rail slipper shoes
    for sx in (-0.86, 0.86):
        for sz in (0.08, 2.42):
            add_beveled_box(p.bm, (sx - 0.08, -0.12, sz - 0.06), (sx + 0.08, 0.12, sz + 0.06), bevel=0.006, segs=2, mat=M_METAL_RAIL)
    return p


def build_adapter_tt():
    """Piece 6: CoalMine_Adapter_TT - Vanilla 10m arch + buffer stops -> masonry bulkhead -> TT_ standing socket."""
    p = MinePiece("CoalMine_Adapter_TT")
    mine_in, edge_mats = mk_mine_profile()
    mine_out = offset_profile(mine_in, SHELL_THICK)
    samples_m = path_straight(0.0, 2.4, step=0.8)
    sweep_closed_shell(p.bm, samples_m, mine_in, mine_out, edge_mats=edge_mats, outer_mat=M_CONCRETE)
    add_mine_collar(p.bm, Vector((0.0, 0.0, 0.0)), Vector((0.0, -1.0, 0.0)))

    add_displaced_ballast(p.bm, path_straight(0.0, 2.35, step=0.45), half_w=2.10, step_s=0.35, chunk_density=1)
    add_detailed_track(p.bm, path_straight(0.0, 1.95, step=0.65), sleeper_step=0.62, sleeper_start=0.28, sleeper_end_pad=0.20)
    for tc in TRACK_CENTERS:
        add_buffer_stop(p.bm, Vector((0.0, 1.45, 0.0)), Vector((0.0, 1.0, 0.0)), tc)
    add_ibeam_arch_rib(p.bm, Vector((0.0, 0.65, 0.0)), Vector((0.0, 1.0, 0.0)))
    add_ibeam_arch_rib(p.bm, Vector((0.0, 1.85, 0.0)), Vector((0.0, 1.0, 0.0)))
    add_wall_utilities(p.bm, samples_m, add_gutter=True, add_cable_tray=True, add_air_pipes=False)

    tt_in = mk_tt_profile()
    door_24 = mk_tt_profile(hw=0.92, H=2.35, r=0.06)
    def mid2(a, b):
        return ((a[0] + b[0]) * 0.5, (a[1] + b[1]) * 0.5)
    mine_out_24 = [
        mine_out[0], mid2(mine_out[0], mine_out[1]), mine_out[1], mine_out[2],
        mid2(mine_out[2], mine_out[3]), mine_out[3], mine_out[4], mid2(mine_out[4], mine_out[5]),
        *mine_out[5:-1], mine_out[-1], mid2(mine_out[-1], mine_out[0]),
    ]
    sweep_closed_shell(p.bm, [(Vector((0.0, 2.40, 0.0)), Vector((0.0, 1.0, 0.0))), (Vector((0.0, 2.90, 0.0)), Vector((0.0, 1.0, 0.0)))], door_24, mine_out_24, default_mat=M_BLOCK, outer_mat=M_CONCRETE)

    neck_samples, neck_in, neck_out = [], [], []
    for s in [2.85, 3.30, 3.85, 4.40, 4.85]:
        k = smoothstep((s - 2.85) / 2.00)
        pi = [(door_24[i][0] * (1 - k) + tt_in[i][0] * k, door_24[i][1] * (1 - k) + tt_in[i][1] * k) for i in range(24)]
        po = offset_profile(pi, SHELL_THICK * (1 - k) + TT_SHELL * k)
        neck_samples.append((Vector((0.0, s, FLOOR_Z * (1.0 - k))), Vector((0.0, 1.0, 0.0))))
        neck_in.append(pi)
        neck_out.append(po)
    sweep_closed_shell(p.bm, neck_samples, neck_in, neck_out, default_mat=M_CONCRETE, outer_mat=M_CONCRETE)
    sock_pos = add_tt_stub_with_sleeve(p.bm, Vector((0.0, 4.80, 0.0)), Vector((0.0, 1.0, 0.0)), stub_len=1.20, ramp_start_z=0.0, ramp_len=0.5)

    for sx in (-0.98, 0.98):
        add_beveled_box(p.bm, (sx - 0.08, 2.36, FLOOR_Z), (sx + 0.08, 2.92, 2.42), bevel=0.010, segs=2, mat=M_WOOD, uv_tag=701)
    add_beveled_box(p.bm, (-1.10, 2.35, 2.33), (1.10, 2.94, 2.48), bevel=0.010, segs=2, mat=M_METAL_RUST)

    p.add_tt_socket(sock_pos, Vector((0.0, 1.0, 0.0)))
    p.mine_ports.append((Vector((0.0, 0.0, 1.4)), Vector((0.0, -1.0, 0.0))))
    p.probe_centers.extend([Vector((0.0, 1.5, 1.5)), Vector((0.0, 4.5, 1.0))])
    return p


def build_curve30():
    """Piece 7: CoalMine_Curve30_01 - 30 deg right curve, R=20m, H/I-beam ribs, lagging, gutters, detailed tracks."""
    p = MinePiece("CoalMine_Curve30_01")
    R, deg, steps = 20.0, 30.0, 24
    samples = []
    for i in range(steps + 1):
        a = math.radians(deg) * i / steps
        samples.append((Vector((R * (1.0 - math.cos(a)), R * math.sin(a), 0.0)), Vector((math.sin(a), math.cos(a), 0.0))))

    mine_in, edge_mats = mk_mine_profile()
    mine_out = offset_profile(mine_in, SHELL_THICK)
    sweep_closed_shell(p.bm, samples, mine_in, mine_out, edge_mats=edge_mats, outer_mat=M_CONCRETE)
    add_mine_collar(p.bm, samples[0][0], -samples[0][1])
    add_mine_collar(p.bm, samples[-1][0], samples[-1][1])
    add_displaced_ballast(p.bm, samples, half_w=2.10, step_s=0.35, chunk_density=1)
    add_detailed_track(p.bm, samples, sleeper_step=0.64, sleeper_start=0.32, sleeper_end_pad=0.25)
    add_corrugated_lagging(p.bm, samples[::2])
    add_wall_utilities(p.bm, samples[::2])
    for idx in (2, 7, 12, 17, 22):
        add_ibeam_arch_rib(p.bm, samples[idx][0], samples[idx][1])
    add_vent_duct(p.bm, samples)

    p.mine_ports.append((samples[0][0] + Z_UP * 1.4, -samples[0][1]))
    p.mine_ports.append((samples[-1][0] + Z_UP * 1.4, samples[-1][1]))
    p.probe_centers.append(samples[12][0] + Z_UP * 1.5)
    return p


def build_track_switch():
    """Piece 8: CoalMine_TrackSwitch_01 - 10m double-track crossover switch + frogs + cast-iron throw stand."""
    p = MinePiece("CoalMine_TrackSwitch_01")
    samples = path_straight(-5.0, 5.0, step=1.0)
    mine_in, edge_mats = mk_mine_profile()
    mine_out = offset_profile(mine_in, SHELL_THICK)
    sweep_closed_shell(p.bm, samples, mine_in, mine_out, edge_mats=edge_mats, outer_mat=M_CONCRETE)
    add_mine_collar(p.bm, Vector((0.0, -5.0, 0.0)), Vector((0.0, -1.0, 0.0)))
    add_mine_collar(p.bm, Vector((0.0, 5.0, 0.0)), Vector((0.0, 1.0, 0.0)))
    add_displaced_ballast(p.bm, samples, half_w=2.10, step_s=0.35, chunk_density=1)

    for tc in TRACK_CENTERS:
        for ro in RAIL_OFFSETS:
            add_rail_along(p.bm, samples, tc + ro, mat=M_METAL_RAIL)

    n_cross, y0, y1 = 28, -3.7, 3.7
    cross_samples = []
    for i in range(n_cross + 1):
        t = i / n_cross
        y = y0 + (y1 - y0) * t
        s = smoothstep(t)
        ds = 6.0 * t * (1.0 - t) / (y1 - y0) * 1.470
        cross_samples.append((Vector((-0.735 + 1.470 * s, y, 0.0006)), Vector((ds, 1.0, 0.0)).normalized()))
    for ro in RAIL_OFFSETS:
        add_rail_along(p.bm, cross_samples, ro, mat=M_METAL_RAIL)

    y, idx = -4.68, 0
    while y <= 4.70:
        idx += 1
        if -3.85 <= y <= 3.85:
            add_beveled_box(p.bm, (-1.34, y - 0.092, FLOOR_Z - 0.015), (1.34, y + 0.092, FLOOR_Z + 0.014), bevel=0.005, segs=2, mat=M_WOOD, uv_tag=idx)
            for tc in TRACK_CENTERS:
                for ro in RAIL_OFFSETS:
                    add_beveled_box(p.bm, (tc + ro - 0.088, y - 0.086, FLOOR_Z + 0.014), (tc + ro + 0.088, y + 0.086, FLOOR_Z + 0.020), bevel=0.0015, segs=1, mat=M_METAL_RAIL)
                    for side in (-0.056, 0.056):
                        add_beveled_box(p.bm, (tc + ro + side - 0.014, y - 0.018, FLOOR_Z + 0.020), (tc + ro + side + 0.014, y + 0.018, FLOOR_Z + 0.028), bevel=0.0012, segs=1, mat=M_METAL_RUST)
        else:
            for tc in TRACK_CENTERS:
                idx += 1
                add_beveled_box(p.bm, (tc - 0.62, y - 0.092, FLOOR_Z - 0.015), (tc + 0.62, y + 0.092, FLOOR_Z + 0.014), bevel=0.005, segs=2, mat=M_WOOD, uv_tag=idx)
                for ro in RAIL_OFFSETS:
                    add_beveled_box(p.bm, (tc + ro - 0.088, y - 0.086, FLOOR_Z + 0.014), (tc + ro + 0.088, y + 0.086, FLOOR_Z + 0.020), bevel=0.0015, segs=1, mat=M_METAL_RAIL)
                    for side in (-0.056, 0.056):
                        add_beveled_box(p.bm, (tc + ro + side - 0.014, y - 0.018, FLOOR_Z + 0.020), (tc + ro + side + 0.014, y + 0.018, FLOOR_Z + 0.028), bevel=0.0012, segs=1, mat=M_METAL_RUST)
        y += 0.62

    for px, py in ((-0.735, -2.1), (0.0, 0.0), (0.735, 2.1)):
        add_beveled_box(p.bm, (px - 0.44, py - 0.44, FLOOR_Z + 0.010), (px + 0.44, py + 0.44, FLOOR_Z + 0.019), bevel=0.002, segs=1, mat=M_METAL_RAIL)
    for gx, gy0, gy1 in ((-1.02, -2.6, -1.6), (1.02, 1.6, 2.6)):
        add_beveled_box(p.bm, (gx - 0.022, gy0, FLOOR_Z + 0.019), (gx + 0.022, gy1, RAIL_TOP_Z - 0.004), bevel=0.003, segs=1, mat=M_METAL_RAIL)

    # Detailed Soviet cast-iron A-frame switch stand on West shoulder (X=-1.71, Y=-3.40)
    add_beveled_box(p.bm, (-2.05, -3.55, FLOOR_Z - 0.02), (-1.28, -3.25, FLOOR_Z + 0.020), bevel=0.006, segs=2, mat=M_WOOD, uv_tag=950)
    add_beveled_box(p.bm, (-1.92, -3.54, FLOOR_Z + 0.020), (-1.50, -3.26, FLOOR_Z + 0.055), bevel=0.004, segs=1, mat=M_METAL_RUST)
    piv = Vector((-1.71, -3.40, FLOOR_Z + 0.36))
    for dx in (-0.14, 0.14):
        for dy in (-0.08, 0.08):
            add_cylinder_between(p.bm, Vector((-1.71 + dx, -3.40 + dy, FLOOR_Z + 0.05)), piv + Vector((0.0, dy * 0.45, 0.0)), 0.022, segs=10, mat=M_METAL_RUST)
    add_beveled_box(p.bm, (-1.77, -3.46, FLOOR_Z + 0.31), (-1.65, -3.34, FLOOR_Z + 0.41), bevel=0.005, segs=1, mat=M_METAL_RUST)
    add_cylinder_between(p.bm, Vector((-1.71, -3.48, FLOOR_Z + 0.36)), Vector((-1.71, -3.32, FLOOR_Z + 0.36)), 0.018, segs=10, mat=M_METAL_RAIL)
    p_weight = Vector((-1.93, -3.40, FLOOR_Z + 0.72))
    p_tip = Vector((-2.06, -3.40, FLOOR_Z + 0.96))
    add_cylinder_between(p.bm, piv, p_tip, 0.020, segs=12, mat=M_METAL_RAIL)
    add_cylinder_between(p.bm, Vector((-1.87, -3.40, FLOOR_Z + 0.62)), Vector((-1.96, -3.40, FLOOR_Z + 0.78)), 0.075, segs=16, mat=M_METAL_RUST)
    add_cylinder_between(p.bm, p_weight, p_tip, 0.028, segs=12, mat=M_METAL_RAIL)
    add_cylinder_between(p.bm, Vector((-1.71, -3.40, FLOOR_Z + 0.032)), Vector((-0.37, -3.40, FLOOR_Z + 0.032)), 0.016, segs=10, mat=M_METAL_RAIL)
    add_cylinder_between(p.bm, piv, Vector((-1.62, -3.40, FLOOR_Z + 0.032)), 0.016, segs=10, mat=M_METAL_RAIL)

    add_corrugated_lagging(p.bm, samples[::2])
    add_wall_utilities(p.bm, samples)
    for ry in (-4.0, -2.0, 0.0, 2.0, 4.0):
        add_ibeam_arch_rib(p.bm, Vector((0.0, ry, 0.0)), Vector((0.0, 1.0, 0.0)))
    add_vent_duct(p.bm, samples)

    p.mine_ports.append((Vector((0.0, -5.0, 1.4)), Vector((0.0, -1.0, 0.0))))
    p.mine_ports.append((Vector((0.0, 5.0, 1.4)), Vector((0.0, 1.0, 0.0))))
    p.probe_centers.append(Vector((0.0, 0.0, 1.5)))
    return p


def build_airlock():
    """Piece 9: CoalMine_Airlock_01 - 10m ventilation double blast-door airlock + side dispatch alcove."""
    p = MinePiece("CoalMine_Airlock_01")
    mine_in, edge_mats = mk_mine_profile()
    alcove_in = [(-3.65 if x < -2.2 and z < 2.25 else x, z) for x, z in mine_in]
    alcove_in[0] = (-3.65, FLOOR_Z)
    alcove_in[-1] = (-3.65, 0.65)
    alcove_in[-2] = (-3.55, 1.29)
    alcove_in[-3] = (-3.25, 1.81)
    alcove_in[-4] = (-2.65, 2.24)

    samples, profs_in, profs_out = [], [], []
    for y in [-5.0, -2.6, -2.0, -1.5, 1.5, 2.0, 2.6, 5.0]:
        t = 1.0 if abs(y) <= 1.55 else (0.0 if abs(y) >= 2.05 else smoothstep((2.05 - abs(y)) / 0.50))
        pi = [(mine_in[k][0] * (1 - t) + alcove_in[k][0] * t, mine_in[k][1] * (1 - t) + alcove_in[k][1] * t) for k in range(len(mine_in))]
        samples.append((Vector((0.0, y, 0.0)), Vector((0.0, 1.0, 0.0))))
        profs_in.append(pi)
        profs_out.append(offset_profile(pi, SHELL_THICK))

    sweep_closed_shell(p.bm, samples, profs_in, profs_out, edge_mats=edge_mats, outer_mat=M_CONCRETE)
    add_mine_collar(p.bm, Vector((0.0, -5.0, 0.0)), Vector((0.0, -1.0, 0.0)))
    add_mine_collar(p.bm, Vector((0.0, 5.0, 0.0)), Vector((0.0, 1.0, 0.0)))

    track_samples = path_straight(-5.0, 5.0, step=1.0)
    add_displaced_ballast(p.bm, track_samples, half_w=2.10, step_s=0.35, chunk_density=1)
    add_detailed_track(p.bm, track_samples, sleeper_step=0.64, sleeper_start=0.32, sleeper_end_pad=0.25)

    for by, swing_sign in ((-2.35, -1.0), (2.35, 1.0)):
        y_lo, y_hi = by - 0.24, by + 0.24
        add_beveled_box(p.bm, (-2.80, y_lo, FLOOR_Z), (-1.55, y_hi, 2.65), bevel=0.012, segs=2, mat=M_BLOCK)
        add_beveled_box(p.bm, (1.55, y_lo, FLOOR_Z), (2.80, y_hi, 2.65), bevel=0.012, segs=2, mat=M_BLOCK)
        add_beveled_box(p.bm, (-2.60, y_lo, 2.48), (2.60, y_hi, 3.22), bevel=0.012, segs=2, mat=M_BLOCK)
        add_beveled_box(p.bm, (-1.62, y_lo - 0.04, FLOOR_Z), (-1.48, y_hi + 0.04, 2.52), bevel=0.008, segs=2, mat=M_METAL_RUST)
        add_beveled_box(p.bm, (1.48, y_lo - 0.04, FLOOR_Z), (1.62, y_hi + 0.04, 2.52), bevel=0.008, segs=2, mat=M_METAL_RUST)
        add_beveled_box(p.bm, (-1.65, y_lo - 0.05, 2.38), (1.65, y_hi + 0.05, 2.54), bevel=0.008, segs=2, mat=M_METAL_RUST)

        for side in (-1.0, 1.0):
            hinge = Vector((side * 1.46, by + swing_sign * 0.24, FLOOR_Z + 0.03))
            ang = math.radians(68.0)
            leaf_dir = Vector((-side * math.cos(ang), swing_sign * math.sin(ang), 0.0)).normalized()
            leaf_norm = leaf_dir.cross(Z_UP).normalized()
            leaf_w, leaf_h = 1.42, 2.30
            leaf_center = hinge + leaf_dir * (leaf_w * 0.5) + Z_UP * (leaf_h * 0.5)
            add_beveled_oriented_box(p.bm, leaf_center, leaf_dir, leaf_norm, Z_UP, leaf_w * 0.5, 0.035, leaf_h * 0.5, bevel=0.006, segs=2, mat=M_METAL_RUST)
            for rz in (0.45, 1.15, 1.85):
                add_beveled_oriented_box(p.bm, hinge + leaf_dir * (leaf_w * 0.5) + Z_UP * rz, leaf_dir, leaf_norm, Z_UP, leaf_w * 0.46, 0.052, 0.04, bevel=0.004, segs=1, mat=M_METAL_RAIL)
            add_cylinder_between(p.bm, hinge + leaf_dir * 0.12 + Z_UP * 0.15, hinge + leaf_dir * (leaf_w - 0.12) + Z_UP * 1.12, 0.016, segs=8, mat=M_METAL_RAIL)
            add_cylinder_between(p.bm, hinge + leaf_dir * 0.12 + Z_UP * 1.22, hinge + leaf_dir * (leaf_w - 0.12) + Z_UP * 2.18, 0.016, segs=8, mat=M_METAL_RAIL)
            add_beveled_oriented_box(p.bm, hinge + leaf_dir * (leaf_w - 0.16) + Z_UP * 1.05, leaf_dir, leaf_norm, Z_UP, 0.06, 0.075, 0.06, bevel=0.005, segs=1, mat=M_METAL_RAIL)
            for hz in (0.35, 1.15, 1.95):
                add_cylinder_between(p.bm, hinge + Z_UP * (hz - 0.08), hinge + Z_UP * (hz + 0.08), 0.04, segs=10, mat=M_METAL_RAIL)

    add_vent_duct(p.bm, track_samples, x_off=1.92, z_off=2.12, radius=0.22)
    add_beveled_box(p.bm, (-3.52, -1.20, FLOOR_Z), (-2.95, 1.20, FLOOR_Z + 0.44), bevel=0.012, segs=2, mat=M_BLOCK)
    add_beveled_box(p.bm, (-3.54, -1.24, FLOOR_Z + 0.44), (-2.92, 1.24, FLOOR_Z + 0.50), bevel=0.008, segs=2, mat=M_WOOD, uv_tag=501)

    for ry in (-4.2, -0.8, 0.8, 4.2):
        add_ibeam_arch_rib(p.bm, Vector((0.0, ry, 0.0)), Vector((0.0, 1.0, 0.0)))

    p.mine_ports.append((Vector((0.0, -5.0, 1.4)), Vector((0.0, -1.0, 0.0))))
    p.mine_ports.append((Vector((0.0, 5.0, 1.4)), Vector((0.0, 1.0, 0.0))))
    p.probe_centers.append(Vector((0.0, 0.0, 1.5)))
    return p


# -------------------------------------------------------------------------------------------------
# Dual UV Generation, Verification, Mesh Creation, Baking & FBX Export
# -------------------------------------------------------------------------------------------------

def apply_uvs(bm):
    """Apply UV0 ('UVMap') >= 1024 px/m metric UVs; wood gets grain-aligned UVs with per-piece offset."""
    uv_layer = bm.loops.layers.uv.verify()
    tag_layer = bm.faces.layers.int.get("wood_tag")
    for f in bm.faces:
        mat = f.material_index
        sc = UV_SCALE[mat]
        if mat == M_WOOD:
            tag = f[tag_layer] if tag_layer else 0
            off_u = (int(hashlib.md5(f"wu_{tag}".encode()).hexdigest()[:4], 16) % 100) * 0.013
            off_v = (int(hashlib.md5(f"wv_{tag}".encode()).hexdigest()[:4], 16) % 100) * 0.017
            edges = sorted(f.edges, key=lambda e: e.calc_length(), reverse=True)
            u_dir = (edges[0].verts[1].co - edges[0].verts[0].co).normalized()
            v_dir = f.normal.cross(u_dir)
            if v_dir.length < 1e-4:
                u_dir, v_dir = Vector((1, 0, 0)), Vector((0, 1, 0))
            else:
                v_dir.normalize()
            for l in f.loops:
                co = l.vert.co
                l[uv_layer].uv = (co.dot(u_dir) * sc + off_u, co.dot(v_dir) * sc + off_v)
        else:
            n = f.normal
            ax = max(range(3), key=lambda i: abs(n[i]))
            u_ax, v_ax = [(1, 2), (0, 2), (0, 1)][ax]
            for l in f.loops:
                co = l.vert.co
                l[uv_layer].uv = (co[u_ax] * sc, co[v_ax] * sc)


def create_global_uv_set(lod_obj):
    """Add non-overlapping UV Set 2 ('UVMap_Global') via Smart UV Project for Enfusion GLOBAL_MASK & MCR."""
    me = lod_obj.data
    me.uv_layers["UVMap"].active = True
    uv2 = me.uv_layers.new(name="UVMap_Global")
    uv2.active = True
    bpy.ops.object.select_all(action="DESELECT")
    lod_obj.select_set(True)
    bpy.context.view_layer.objects.active = lod_obj
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.uv.smart_project(angle_limit=math.radians(66.0), island_margin=0.004, scale_to_bounds=True)
    bpy.ops.object.mode_set(mode="OBJECT")
    me.uv_layers["UVMap"].active = True


def verify_piece(piece, mesh_obj):
    bm = bmesh.new()
    bm.from_mesh(mesh_obj.data)
    bm.verts.ensure_lookup_table()
    bm.edges.ensure_lookup_table()
    bm.faces.ensure_lookup_table()

    open_edges = [e for e in bm.edges if len(e.link_faces) < 2]
    non_man = [e for e in bm.edges if len(e.link_faces) > 2]

    bvh = BVHTree.FromBMesh(bm)
    leaks = 0
    for origin in piece.probe_centers:
        for iz in range(-3, 4):
            for ia in range(16):
                ang = 2.0 * math.pi * ia / 16.0
                phi = iz * 0.22
                d = Vector((math.cos(phi) * math.cos(ang), math.cos(phi) * math.sin(ang), math.sin(phi))).normalized()
                loc, norm, idx, dist = bvh.ray_cast(origin, d, 40.0)
                if loc is None:
                    ok = any((origin + d * (p[0] - origin).dot(d) - p[0]).length < 3.2 and d.dot(p[1]) > 0.20 for p in piece.mine_ports)
                    if not ok:
                        leaks += 1

    xs = [v.co.x for v in bm.verts]
    ys = [v.co.y for v in bm.verts]
    bmin, bmax = Vector((min(xs), min(ys), 0.0)), Vector((max(xs), max(ys), 0.0))
    sock_errs = []
    for i, (spos, sdir) in enumerate(piece.sockets):
        p_test = spos + Z_UP * TT_MP_Z + sdir * 0.05
        hit = bvh.ray_cast(p_test, sdir, 40.0)
        if hit[0] is not None:
            sock_errs.append(f"socket {i+1} ray blocked at {hit[3]:.3f}m")
        gap_map = {(1, 0): abs(bmax.x - spos.x), (-1, 0): abs(spos.x - bmin.x), (0, 1): abs(bmax.y - spos.y), (0, -1): abs(spos.y - bmin.y)}
        key = (int(round(sdir.x)), int(round(sdir.y)))
        if key not in gap_map:
            sock_errs.append(f"socket {i+1} not cardinal: {sdir}")
        else:
            min_gap = min(gap_map.values())
            if gap_map[key] > min_gap + 0.01 or gap_map[key] > 0.30:
                sock_errs.append(f"socket {i+1} bbox gap {gap_map[key]:.3f}m vs min {min_gap:.3f}m")

    # Mine_Cage_01 clearance check inside ShaftTube_4m left bay [-2.02..-0.04, Y:3.80..7.00]
    if piece.name == "Mine_Cage_01":
        wmin_x, wmax_x = CAGE_CENTER_X + min(xs), CAGE_CENTER_X + max(xs)
        wmin_y, wmax_y = CAGE_CENTER_Y + min(ys), CAGE_CENTER_Y + max(ys)
        if wmin_x < -2.10 or wmax_x > 0.02 or wmin_y < 3.85 or wmax_y > 6.95:
            sock_errs.append(f"Mine_Cage_01 world bounds ({wmin_x:.2f}..{wmax_x:.2f}, {wmin_y:.2f}..{wmax_y:.2f}) exceed bay")

    # Honest texel density check using TRUE texture resolutions (1024 vs 2048)
    name_to_idx = {n: i for i, n in enumerate(MAT_NAMES)}
    uv_lay = bm.loops.layers.uv["UVMap"]
    min_cm_td = 99999.0
    min_tt_td = 99999.0
    slot_tris = {}
    for f in bm.faces:
        mname = mesh_obj.data.materials[f.material_index].name
        slot_tris[mname] = slot_tris.get(mname, 0) + 1
        area_3d = f.calc_area()
        if area_3d < 1e-6:
            continue
        uvs = [l[uv_lay].uv for l in f.loops]
        area_uv = 0.0
        for k in range(1, len(uvs) - 1):
            a = uvs[k] - uvs[0]
            b = uvs[k + 1] - uvs[0]
            area_uv += abs(a.x * b.y - a.y * b.x) * 0.5
        m_id = name_to_idx[mname]
        tex_res = MAT_TEX_RES[m_id]
        is_tt = mname == "TT_Earth"
        tile_mult = 16.0 if is_tt else 1.0
        td = math.sqrt((area_uv * (tile_mult ** 2)) / area_3d) * tex_res
        if is_tt:
            min_tt_td = min(min_tt_td, td)
        else:
            min_cm_td = min(min_cm_td, td)

    max_slot_tris = max(slot_tris.values()) if slot_tris else 0
    if max_slot_tris > 60000:
        sock_errs.append(f"max_slot_tris={max_slot_tris} > 60000")

    bm.free()
    report = {
        "name": piece.name,
        "tris": len(mesh_obj.data.polygons),
        "max_slot_tris": max_slot_tris,
        "open_edges": len(open_edges),
        "non_manifold": len(non_man),
        "light_leaks": leaks,
        "socket_errors": sock_errs,
        "min_cm_px_m": round(min_cm_td, 1),
        "min_tt_px_m": round(min_tt_td, 1) if min_tt_td < 90000 else None,
    }
    print("VERIFY:", json.dumps(report), flush=True)
    if open_edges or non_man or leaks or sock_errs or min_cm_td < 1024.0:
        raise RuntimeError(f"Verification failed for {piece.name}: {report}")
    return report


def prune_unused_materials(me):
    old_indices = [p.material_index for p in me.polygons]
    used = sorted(set(old_indices))
    remap = {old: new for new, old in enumerate(used)}
    used_names = [MAT_NAMES[i] for i in used]
    me.materials.clear()
    for mname in used_names:
        mat = bpy.data.materials.get(mname) or bpy.data.materials.new(mname)
        me.materials.append(mat)
    for p, old_idx in zip(me.polygons, old_indices):
        p.material_index = remap[old_idx]
    return used_names


def build_blender_objects(piece, collection=None, at=Vector((0.0, 0.0, 0.0)), with_uv2=True):
    bm = piece.bm
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    bmesh.ops.triangulate(bm, faces=[f for f in bm.faces if len(f.verts) > 3], quad_method="BEAUTY", ngon_method="BEAUTY")
    bm.normal_update()
    apply_uvs(bm)
    for e in bm.edges:
        e.smooth = len(e.link_faces) == 2 and e.calc_face_angle(0.0) <= math.radians(55.0)

    me = bpy.data.meshes.new(piece.name + "_LOD0")
    bm.to_mesh(me)
    bm.free()
    me.uv_layers[0].name = "UVMap"

    for ca in list(me.color_attributes):
        me.color_attributes.remove(ca)
    col_attr = me.color_attributes.new("Col", "BYTE_COLOR", "CORNER")
    col_attr.data.foreach_set("color", [1.0] * (len(me.loops) * 4))

    for mname in MAT_NAMES:
        mat = bpy.data.materials.get(mname) or bpy.data.materials.new(mname)
        me.materials.append(mat)
    used_mats = prune_unused_materials(me)
    for poly in me.polygons:
        poly.use_smooth = True

    coll = collection or bpy.context.scene.collection
    lod = bpy.data.objects.new(piece.name + "_LOD0", me)
    coll.objects.link(lod)
    lod.location = at

    if with_uv2:
        create_global_uv_set(lod)

    # Apply face-area weighted normals before collider copy & keep pure white 'Col' vertex colors
    bpy.ops.object.select_all(action="DESELECT")
    lod.select_set(True)
    bpy.context.view_layer.objects.active = lod
    wn = lod.modifiers.new("WN", "WEIGHTED_NORMAL")
    wn.mode = "FACE_AREA"
    wn.keep_sharp = True
    bpy.ops.object.modifier_apply(modifier=wn.name)
    for ca in list(lod.data.color_attributes):
        lod.data.color_attributes.remove(ca)
    col_attr2 = lod.data.color_attributes.new("Col", "BYTE_COLOR", "CORNER")
    col_attr2.data.foreach_set("color", [1.0] * (len(lod.data.loops) * 4))

    utm = bpy.data.objects.new("UTM_" + piece.name, me.copy())
    utm.data.name = "UTM_" + piece.name
    coll.objects.link(utm)
    utm.location = at

    objs = [lod, utm]
    for i, (pos, out) in enumerate(piece.sockets):
        e = bpy.data.objects.new(str(i + 1) if collection is None else f"{piece.name}.{i + 1}", None)
        e.empty_display_type = "SINGLE_ARROW"
        e.empty_display_size = 0.5
        e.location = at + pos + Z_UP * TT_MP_Z
        e.rotation_euler = (math.radians(-90.0), 0.0, math.atan2(-out.x, out.y))
        coll.objects.link(e)
        objs.append(e)

    return objs, used_mats


def export_piece(piece):
    objs, used_mats = build_blender_objects(piece, with_uv2=True)
    report = verify_piece(piece, objs[0])

    if not CM_NO_BAKE:
        import coalmine_bake
        coalmine_bake.bake_piece_masks(objs[0], piece.name, TEX_OUT_DIR, res=1024, track_center_x=piece.track_center_x)

    bpy.ops.object.select_all(action="DESELECT")
    for o in objs:
        o.select_set(True)
    bpy.context.view_layer.objects.active = objs[0]

    os.makedirs(OUT_DIR, exist_ok=True)
    fbx_path = os.path.join(OUT_DIR, piece.name + ".fbx")
    bpy.ops.export_scene.fbx(
        filepath=fbx_path,
        use_selection=True,
        object_types={"MESH", "EMPTY"},
        use_mesh_modifiers=True,
        mesh_smooth_type="EDGE",
        add_leaf_bones=False,
        bake_anim=False,
        path_mode="AUTO",
    )

    for o in objs:
        data = o.data
        bpy.data.objects.remove(o)
        if data and data.users == 0:
            bpy.data.meshes.remove(data)

    return {
        "name": piece.name,
        "fbx": fbx_path,
        "materials": used_mats,
        "sockets": len(piece.sockets),
        "tris": report["tris"],
    }


ALL_BUILDERS = [
    build_blind_shaft_top,
    build_shaft_mid_landing,
    build_shaft_bottom,
    build_shaft_tube_4m,
    build_mine_cage,
    build_adapter_tt,
    build_curve30,
    build_track_switch,
    build_airlock,
]


def run():
    manifest = []
    for builder in ALL_BUILDERS:
        piece = builder()
        if ONLY and not any(s in piece.name for s in ONLY):
            piece.bm.free()
            continue
        manifest.append(export_piece(piece))
    os.makedirs(OUT_DIR, exist_ok=True)
    mpath = os.path.join(OUT_DIR, "coalmine_manifest.json")
    with open(mpath, "w", encoding="utf-8") as f:
        json.dump(manifest, f, indent=2)
    print(f"EXPORTED {len(manifest)} pieces -> {mpath}", flush=True)


if not CM_NORUN:
    run()

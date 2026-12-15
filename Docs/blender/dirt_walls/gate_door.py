"""Dirt walls: the wooden door leaves and the frame of the vehicle gate.

Built from the same hewn timber, iron and materials as gate_frame.py (tiling scans, nothing baked):
planks with drying cracks and sawn ends, battens and a diagonal brace on the back, strap hinges on the front.

A leaf has its hinge axis at x = 0 and runs towards +X, y is its thickness (planks and straps face -y, battens and
brace +y), z up: the base game's door convention (Door_MetalGate_04_small_LEFT...). The right leaf of the vehicle gate
is the same kind of model, turned round in the prefab (angles 0 180 0, AngleRange +90), as the base game does it.
"""
import math
import random

import bmesh
import bpy
from mathutils import Matrix, Vector

import gate_frame as gf

Z0, Z1 = 0.07, 2.46          # a leaf stands between these heights above its origin (the vanilla gates 0.07..2.48)
PLANK_HALF = 0.022           # half the thickness of a plank
BATTEN_HALF = (0.019, 0.050)  # (half thickness, half height)
BARREL_OUT, BARREL_IN = 0.026, 0.0185    # hinge eye; the frame's pin is 0.018 thick, its face stands 0.025 from the pivot

# the leaves: width (hinge axis to free edge), planks, hinge knuckles (z lo, z hi), where the straps end, batten heights
LEAVES = {
    "Wood": {"width": 1.36, "planks": 8, "knuckles": ((0.45, 0.58), (1.82, 1.95)), "strap": (0.22, 0.22),
             "battens": (0.42, 1.25, 2.08), "latch_z": 1.25, "seed": 41},
    "WideL": {"width": 1.66, "planks": 10, "knuckles": ((0.38, 0.54), (1.12, 1.28), (1.86, 2.02)),
              "strap": (0.60, 0.50, 0.60), "battens": (0.50, 1.20, 1.90), "latch_z": None, "seed": 53},
    "WideR": {"width": 1.66, "planks": 10, "knuckles": ((0.38, 0.54), (1.12, 1.28), (1.86, 2.02)),
              "strap": (0.60, 0.50, 0.60), "battens": (0.50, 1.20, 1.90), "latch_z": None, "seed": 67},
}
HINGE_FACE = -0.025          # the frame's post face, from the leaf's pivot (as the vanilla gates)

# the vehicle gate's frame: both posts carry hinges. Coordinates: x from the middle of the doorway.
WIDE = {"clear": 3.40, "post_out": 1.91, "post_top": 2.80, "knuckles": LEAVES["WideL"]["knuckles"], "seed": 59}

def wide_pivot():
    """x of the left leaf's hinge axis (the right leaf's is the mirror image): a hair inside the post face."""
    return -WIDE["clear"] / 2 - HINGE_FACE


def _group(parts, name):
    for x in bpy.context.view_layer.objects:
        if x:
            x.select_set(False)
    for p in parts:
        p.select_set(True)
    bpy.context.view_layer.objects.active = parts[0]
    bpy.ops.object.join()
    out = parts[0]
    out.name = out.data.name = name
    return out


def _tube(name, x, y, z0, z1, r_out, r_in, rnd, segs=14):
    bm = bmesh.new()

    def ring(r, z):
        return [bm.verts.new((x + r * math.cos(2 * math.pi * i / segs), y + r * math.sin(2 * math.pi * i / segs), z))
                for i in range(segs)]

    ob, ib, ot, it = ring(r_out, z0), ring(r_in, z0), ring(r_out, z1), ring(r_in, z1)
    for i in range(segs):
        j = (i + 1) % segs
        bm.faces.new((ob[i], ob[j], ot[j], ot[i]))
        bm.faces.new((it[i], it[j], ib[j], ib[i]))
        bm.faces.new((ot[i], ot[j], it[j], it[i]))
        bm.faces.new((ib[i], ib[j], ob[j], ob[i]))
    gf._box_uv(bm, rnd)
    return gf._object(name, bm, 1)


def _strap(name, x0, x1, zc, w0, w1, y, t, rnd):
    """A forged strap lying on the face at `y`, thickness `t` outwards (-y), tapering to a rounded point."""
    outline = [(x0, zc - w0 / 2), (x1 - 0.05, zc - w1 / 2), (x1 - 0.015, zc - w1 / 4), (x1, zc),
               (x1 - 0.015, zc + w1 / 4), (x1 - 0.05, zc + w1 / 2), (x0, zc + w0 / 2)]
    bm = bmesh.new()
    back = [bm.verts.new((x, y, z)) for x, z in outline]
    front = [bm.verts.new((x, y - t, z)) for x, z in outline]
    bm.faces.new(back)
    bm.faces.new(front[::-1])
    n = len(outline)
    for i in range(n):
        bm.faces.new((back[i], back[(i + 1) % n], front[(i + 1) % n], front[i]))
    bmesh.ops.bevel(bm, geom=[e for e in bm.edges if e.verts[0] in front and e.verts[1] in front], offset=t * 0.3,
                    segments=1, affect="EDGES")
    gf._box_uv(bm, rnd)
    return gf._object(name, bm, 1)


def _ring(name, centre, big, small, rnd, segs=28, tube=8):
    """A door ring in the xz plane, hanging below `centre`."""
    bm = bmesh.new()
    rows = []
    for i in range(segs):
        a = 2 * math.pi * i / segs
        c = Vector(centre) + Vector((math.cos(a), 0, math.sin(a))) * big
        row = []
        for j in range(tube):
            b = 2 * math.pi * j / tube
            q = c + Vector((math.cos(a), 0, math.sin(a))) * (small * math.cos(b)) + Vector((0, small * math.sin(b), 0))
            row.append(bm.verts.new(q))
        rows.append(row)
    for i in range(segs):
        for j in range(tube):
            bm.faces.new((rows[i][j], rows[(i + 1) % segs][j], rows[(i + 1) % segs][(j + 1) % tube], rows[i][(j + 1) % tube]))
    gf._box_uv(bm, rnd)
    return gf._object(name, bm, 1)


def _staple(name, x, y_plate, y_ring, z_top, tube, rnd):
    """The eye the pull ring hangs from: a pad on the plate and a post that the top of the ring passes through, so
    the ring touches iron on both sides instead of floating in front of the plate."""
    y_front = y_plate - 0.010                                    # the plate is 0.008-0.010 thick
    pad = gf._box(f"{name}_pad", (x - 0.014, y_front - 0.003, z_top - 0.012), (x + 0.014, y_plate, z_top + 0.012), rnd)
    post = gf._box(f"{name}_eye", (x - 0.0045, y_ring - tube * 1.6, z_top - tube * 1.5),
                   (x + 0.0045, y_front - 0.002, z_top + tube * 1.6), rnd)
    return [pad, post]


def _rot_y(ob, angle, move):
    ob.data.transform(Matrix.Translation(move) @ Matrix.Rotation(angle, 4, "Y"))


def leaf(key, name, flip_y=False):
    """One door leaf. Returns the joined object (slots 0 timber, 1 iron, 2 sawn ends) and its collider bounds."""
    cfg = LEAVES[key]
    rnd = random.Random(cfg["seed"])
    width, n = cfg["width"], cfg["planks"]
    parts = []

    # planks: slightly different widths, small gaps, each with its own grain and cracks
    gap = 0.002              # old boards that have swollen shut: only hairline joints
    first, usable = 0.032, width - 0.032 - 0.012
    raw = [rnd.uniform(0.9, 1.1) for _ in range(n)]
    scale = (usable - gap * (n - 1)) / sum(raw)
    x = first
    for i in range(n):
        w = raw[i] * scale
        lo = Z0 + rnd.uniform(0.0, 0.025)
        hi = Z1 - rnd.uniform(0.0, 0.04)
        parts.append(gf.beam(f"{name}_pl{i}", 2, lo, hi, (x + w / 2, rnd.uniform(-0.003, 0.003)), (w / 2, PLANK_HALF),
                             rnd, ragged=0.012, slot=0, end_slot=2, around=20, step=0.14, detail=0.5, bow=0.3))
        x += w + gap

    # battens across the back, and the diagonal from the low hinge corner up to the latch side
    yb = PLANK_HALF + BATTEN_HALF[0] - 0.004
    for k, z in enumerate(cfg["battens"]):
        a, b = 0.02, width - 0.02
        parts.append(gf.beam(f"{name}_batten{k}", 0, a + rnd.uniform(0, 0.01), b - rnd.uniform(0, 0.01), (yb, z),
                             BATTEN_HALF, rnd, ragged=0.012, slot=0, end_slot=2, around=16, step=0.2, detail=0.4, bow=0.3))
    z_lo, z_hi = cfg["battens"][0], cfg["battens"][-1]
    x_lo, x_hi = 0.10, width - 0.10
    length = math.hypot(x_hi - x_lo, z_hi - z_lo)
    brace = gf.beam(f"{name}_brace", 0, -length / 2, length / 2, (yb + 0.002, 0.0), (0.017, 0.042), rnd,
                    ragged=0.012, slot=0, end_slot=2, around=16, step=0.2, detail=0.4, bow=0.3)
    _rot_y(brace, -math.atan2(z_hi - z_lo, x_hi - x_lo), Vector(((x_lo + x_hi) / 2, 0, (z_lo + z_hi) / 2)))
    parts.append(brace)

    # iron: a hinge eye round the pin and a strap over the planks at every knuckle
    y_face = -PLANK_HALF
    for k, ((lo, hi), reach) in enumerate(zip(cfg["knuckles"], cfg["strap"])):
        zc = (lo + hi) / 2
        parts.append(_tube(f"{name}_eye{k}", 0.0, 0.0, lo, hi, BARREL_OUT, BARREL_IN, rnd))
        parts.append(_strap(f"{name}_strap{k}", 0.0, reach, zc, (hi - lo) * 0.70, (hi - lo) * 0.45, y_face, 0.007, rnd))
        for m, f in enumerate((0.15, 0.55, 0.88) if reach > 0.4 else (0.2, 0.75)):
            nx = 0.05 + (reach - 0.12) * f
            parts.append(gf._nail(f"{name}_nail{k}{m}", Vector((nx, y_face - 0.007, zc)), Vector((0, -1, 0)), rnd))
    if cfg["latch_z"]:                                   # a plate and a ring to pull the door by
        zl = cfg["latch_z"]
        parts.append(gf._box(f"{name}_plate", (width - 0.17, y_face - 0.008, zl - 0.05), (width - 0.09, y_face, zl + 0.05), rnd))
        parts += _staple(name, width - 0.13, y_face, y_face - 0.026, zl - 0.02 + 0.032, 0.0055, rnd)
        parts.append(_ring(f"{name}_ring", (width - 0.13, y_face - 0.026, zl - 0.02), 0.032, 0.0055, rnd))
    else:                                                # the wide leaves: a pull ring too, near the meeting edge
        zl = 1.10
        parts.append(gf._box(f"{name}_plate", (width - 0.18, y_face - 0.010, zl - 0.06), (width - 0.07, y_face, zl + 0.06), rnd))
        parts += _staple(name, width - 0.125, y_face, y_face - 0.030, zl - 0.025 + 0.04, 0.0065, rnd)
        parts.append(_ring(f"{name}_ring", (width - 0.125, y_face - 0.030, zl - 0.025), 0.04, 0.0065, rnd))

    out = _group(parts, name)
    bounds = ([-BARREL_OUT, -0.03, Z0], [width, yb + BATTEN_HALF[0] + 0.01, Z1])
    if flip_y:                  # the leaf that is turned round in the prefab: straps must still end up on the same side
        out.data.transform(Matrix.Diagonal((1, -1, 1, 1)))
        out.data.flip_normals()
        bounds = ([bounds[0][0], -bounds[1][1], Z0], [bounds[1][0], 0.03, Z1])
    return out, bounds


def frame_wide(name):
    """The two hinge posts of the vehicle gate and the iron on them. Returns the object (slots 0 timber, 1 iron,
    2 sawn ends: the post tops are seen) and the post bounds."""
    rnd = random.Random(WIDE["seed"])
    half = WIDE["clear"] / 2
    a = (WIDE["post_out"] - half) / 2
    pivot = wide_pivot()
    posts = []
    for tag, sign in (("l", -1), ("r", 1)):
        face = sign * half
        posts.append(gf.beam(f"{name}_post_{tag}", 2, -0.22, WIDE["post_top"], (face + sign * a, rnd.uniform(-0.008, 0.008)),
                             (a, 0.14), rnd, flat=(0, face, sign), ragged=0.02, slot=0, end_slot=2))
    bounds = [([min(v.co[i] for v in p.data.vertices) for i in range(3)],
               [max(v.co[i] for v in p.data.vertices) for i in range(3)]) for p in posts]
    iron = []
    for tag, sign, post in (("l", -1, posts[0]), ("r", 1, posts[1])):
        tree = gf._tree(post)
        face = sign * half
        piv = sign * abs(pivot)
        for k, (lo, hi) in enumerate(WIDE["knuckles"]):
            for part, z0, z1 in (("under", lo - 0.058, lo - 0.003), ("over", hi + 0.003, hi + 0.052)):
                mid = (z0 + z1) / 2
                a0, a1 = sorted((face + sign * 0.012, piv))
                iron.append(gf._box(f"{name}_{tag}_arm{k}{part}", (a0, -0.011, mid - 0.017), (a1, 0.011, mid + 0.017), rnd))
                iron += gf._wrap(f"{name}_{tag}_band{k}{part}", tree, face, -sign, 0.16, mid, 0.048, rnd)
            iron.append(gf._pin(f"{name}_{tag}_pin{k}", piv, lo - 0.058, hi + 0.052, 0.0178, rnd))   # one rod through the hinge
    out = _group(posts + iron, name)
    return out, bounds

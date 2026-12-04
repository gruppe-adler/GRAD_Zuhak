"""Poplar 6: bent, long-stem and clump-rim source trees, made from the pack's trees.

Run inside Blender with the working copy of the source blend open; optional driver_namespace['p6_variants'] = list of
names to make. The results have the same layout as the pack's trees, so the other p6 scripts treat them like any
source tree. Leaves, stalks and twigs are only moved (and turned with a bend), never scaled.

Long stem: same total height, the crown starts higher. The trunk below the crown is stretched, the crown is shortened
(and narrowed a little) and loses whole branches to match.
Bent: the whole tree follows a smooth curve. The curve is stored on the object (custom property 'bend') because
p6_build.py measures the crown outline around the bent axis.
Soft: the straight trees get a very slight single curve (never an S).
Out: for the rim of a clump. The foot stands upright and the upper part leans outwards, towards the light; the side
facing the clump has fewer and shorter branches. Outwards is +x for all of them; the forest generator turns them accordingly.
"""
import bpy
import contextlib
import io
import json
import math
import numpy as np

ROOT = "c:/Users/nomisum/Documents/my games/ArmaReforgerWorkbench/addons/Shashpul/Docs/blender/poplars/"
# new object -> (source tree, kind, value): stem = crown base as a share of the height;
# bend kinds: value = largest offset as a share of the height, then the direction (degrees from +x)
VARIANTS = {
    # sizes are matched so that no trunk is stretched more than about 1.7 x (the 8.6 m tree starts lowest)
    'Poplar Stem35_9m': ('Poplar V6_8.6m', 'stem', 0.35, 0, ('lean', 0.010, 240)),
    'Poplar Stem40_6m': ('Poplar V6_6.6m', 'stem', 0.40, 0, ('lean', 0.013, 355)),
    'Poplar Stem45_7m': ('Poplar V6_7.3m', 'stem', 0.45, 0, ('lean', 0.012, 45)),
    'Poplar Stem50_8m': ('Poplar V6_8m', 'stem', 0.50, 0, ('lean', 0.011, 270)),
    'Poplar Bent_6m': ('Poplar V6_6.6m', 'bow', 0.050, 0),      # bows out, the top comes back
    'Poplar Bent_7m': ('Poplar V6_7.3m', 'lean', 0.085, 100),   # straight foot, the top drifts away
    'Poplar Bent_8m': ('Poplar V6_8m', 'sweep', 0.065, 200),    # curved foot, upright higher up
    'Poplar Bent_9m': ('Poplar V6_8.6m', 'bow', 0.035, 290),    # a slighter bow (the user rejected an S shape)
    # slightly curved versions of the straight trees: upright foot, the top drifts. The curve follows the way the source trunk already wanders (against
    # it, it would cancel out or turn into an S). The generator tables hold the same directions
    'Poplar Soft_6m': ('Poplar V6_6.6m', 'lean', 0.012, 355),
    'Poplar Soft_7m': ('Poplar V6_7.3m', 'lean', 0.011, 45),
    'Poplar Soft_8m': ('Poplar V6_8m', 'lean', 0.012, 270),
    'Poplar Soft_9m': ('Poplar V6_8.6m', 'lean', 0.010, 240),
    'Poplar Soft_12m': ('Poplar Grown_12m', 'lean', 0.010, 45),
    'Poplar Soft_15m': ('Poplar Grown_15m', 'lean', 0.009, 270),
    # small trees: value = factor on height and girth; then the slight curve
    'Poplar Small_2m': ('Poplar V6_6.6m', 'small', 0.30, 0, ('lean', 0.014, 355)),
    'Poplar Small_3m': ('Poplar V6_7.3m', 'small', 0.41, 0, ('lean', 0.013, 45)),
    'Poplar Small_4m': ('Poplar V6_8m', 'small', 0.50, 0, ('lean', 0.014, 270)),
    'Poplar Small_5m': ('Poplar V6_8.6m', 'small', 0.575, 0, ('lean', 0.012, 240)),
    # clump rim (azimuth 0 = outwards); the last value is the share of twigs left on the side facing the clump
    'Poplar Out40_8m': ('Poplar V6_8m', 'stem', 0.40, 0, ('lean', 0.115, 0), 1.0, 0.18),
    'Poplar Out50_12m': ('Poplar Tall_12m', 'stem', 0.50, 0, ('lean', 0.105, 0), 1.0, 0.18),
    'Poplar Out55_14m': ('Poplar Tall_14m', 'stem', 0.55, 0, ('lean', 0.095, 0), 1.0, 0.18),
    # large trees with a very long stem, from the sources p6_grow.py makes for them; slightly bent (kind, offset share,
    # direction), and the largest with a wider branch spread
    'Poplar Stem55_12m': ('Poplar Tall_12m', 'stem', 0.55, 0, ('bow', 0.035, 40)),
    'Poplar Stem60_14m': ('Poplar Tall_14m', 'stem', 0.60, 0, ('lean', 0.050, 150)),
    'Poplar Stem65_16m': ('Poplar Tall_16m', 'stem', 0.65, 0, ('sweep', 0.040, 260)),
    'Poplar Stem70_18m': ('Poplar Tall_18m', 'stem', 0.70, 0, ('bow', 0.030, 320), 1.3),
}
STEM_DENSITY = 1.5   # share of the twigs kept = (crown shortening) ** this
LONG_DENSITY = 0.8   # the same on the long-stem large trees: their short crowns looked see-through at 1.5
SMALL_DENSITY = 1.6  # small trees: share of the twigs kept = factor ** this (as p6_grow.py in reverse)
RIM_REACH = 0.6      # clump-rim trees: how far the branches facing the clump reach, compared with the others
# full-size leaves look coarse on a tree of a few metres: leaves, stalks and twigs of the small ones are scaled
SMALL_LEAF = {'Poplar Small_2m': 0.70, 'Poplar Small_3m': 0.75, 'Poplar Small_4m': 0.82, 'Poplar Small_5m': 0.88}
# a trunk stretched more than this would smear the bark photo: only the foot keeps it, the rest gets the tiling bark
MAX_PHOTO_STRETCH = 1.8
FOOT = 1.0           # m of unstretched photo trunk on those trees

space = bpy.app.driver_namespace
shared = {}
exec(compile(open(ROOT + "p6_assemble.py", encoding="utf-8").read(), "p6_assemble.py", "exec"), shared)


def bend_curve(kind, t):
    """Offset (share of the largest one) at relative height t."""
    if kind == 'bow':
        return np.sin(math.pi * t)
    if kind == 'lean':
        return t ** 2
    assert kind == 'sweep', kind
    return 1.0 - (1.0 - t) ** 3


def drop_branches(d, comp_mat, share, protect, seed):
    """Whole branches go with their twigs (bare wood would be left by dropping twigs alone) until `share` of the
    twigs is left; branches reaching above `protect` stay, so the tree keeps its height."""
    twigs = d['twigs']
    by_branch = {}
    for r in twigs:
        by_branch.setdefault(d['parent'][r], []).append(r)
    rng = np.random.default_rng(seed)
    tubes = [b for b in by_branch if comp_mat[b] in (2, 3) and max(d['base'][r][2] for r in by_branch[b]) < protect]
    rng.shuffle(tubes)
    count, gone, dropped = len(twigs), set(), set()
    for b in tubes:
        if count <= share * len(twigs):
            break
        gone.add(int(b))
        dropped.update(by_branch[b])
        count -= len(by_branch[b])
    return gone, [r for r in twigs if r not in dropped]


def thin_side(d, comp_mat, local, twig_ids, inner, seed):
    """Thin the side facing the clump (-x of the stem): all twigs stay on the outer half, towards the inner side the
    share falls to `inner`. Spread along each branch; a branch left without twigs goes too."""
    trunk = d['comp'] == d['comp'][int(np.argmin(d['co'][:, 2]))]
    p = local[trunk]
    levels, centres = [], []
    for z in np.arange(0.0, local[:, 2].max(), 0.5):
        near = p[np.abs(p[:, 2] - z) < 0.2]
        if len(near):
            levels.append(z); centres.append(np.median(near[:, :2], axis=0))
    centres = np.array(centres)
    foot_z = d['co'][:, 2].min()
    by_branch = {}
    for r in twig_ids:
        by_branch.setdefault(d['parent'][r], []).append(r)
    rng = np.random.default_rng(seed)
    gone, keep = set(), []
    for b, members in by_branch.items():
        members = sorted(members, key=lambda r: float(d['base'][r][2]))
        owed, kept = rng.random(), 0
        for r in members:
            leaves = np.concatenate([local[d['verts_of'](c)] for c in d['twigs'][r]['leaves']]).mean(0)
            z = float(d['base'][r][2] - foot_z)
            rel = leaves[:2] - np.array((np.interp(z, levels, centres[:, 0]), np.interp(z, levels, centres[:, 1])))
            towards_outside = rel[0] / max(float(np.hypot(*rel)), 1e-6)  # 1 = outwards, -1 = into the clump
            owed += inner + (1.0 - inner) * float(np.clip((towards_outside + 0.3) / 0.8, 0.0, 1.0))
            if owed >= 1.0:
                owed -= 1.0
                keep.append(r)
                kept += 1
        if not kept and comp_mat[b] in (2, 3):
            gone.add(int(b))
    return gone, keep


def tiling_trunk(obj, foot, low, high):
    """Give the single stem between low and high (m above the foot) the tiling bark, wrapped without stretch."""
    me = obj.data
    co = np.empty(len(me.vertices) * 3, np.float32); me.vertices.foreach_get('co', co); co = co.reshape(-1, 3) - foot
    lv = np.empty(len(me.loops), np.int32); me.loops.foreach_get('vertex_index', lv)
    start = np.empty(len(me.polygons), np.int32); me.polygons.foreach_get('loop_start', start)
    total = np.empty(len(me.polygons), np.int32); me.polygons.foreach_get('loop_total', total)
    mat = np.empty(len(me.polygons), np.int32); me.polygons.foreach_get('material_index', mat)
    uv = np.empty(len(me.loops) * 2, np.float32); me.uv_layers[0].data.foreach_get('uv', uv); uv = uv.reshape(-1, 2)
    centre = np.add.reduceat(co[lv], start, axis=0) / total[:, None]
    # trunk axis: median of the trunk's own vertices per half metre
    trunk_verts = np.unique(lv[np.repeat(mat == 0, total)])
    wood_verts = np.unique(lv[np.repeat(mat <= 1, total)])
    levels, points = [], []
    for z in np.arange(0.0, high + 0.5, 0.5):
        near = wood_verts[np.abs(co[wood_verts, 2] - z) < 0.2]
        if len(near):
            levels.append(z); points.append(np.median(co[near, :2], axis=0))
    points = np.array(points)

    def axis(z):
        return np.stack([np.interp(z, levels, points[:, 0]), np.interp(z, levels, points[:, 1])], axis=-1)

    radius = np.linalg.norm(co[trunk_verts, :2] - axis(co[trunk_verts, 2]), axis=1)
    mid = (co[trunk_verts, 2] > low) & (co[trunk_verts, 2] < high)
    r_ref = float(np.median(radius[mid]))
    away = np.linalg.norm(centre[:, :2] - axis(centre[:, 2]), axis=1)
    angle = np.arctan2(*(centre[:, :2] - axis(centre[:, 2])).T[::-1])
    jagged = low + 0.12 * np.sin(3 * angle) + 0.07 * np.sin(7 * angle + 1.7)  # no straight ring where the barks meet
    pick = np.where((mat <= 1) & (centre[:, 2] > jagged) & (centre[:, 2] < high) & (away < 3 * r_ref))[0]
    for f in pick:
        loops = np.arange(start[f], start[f] + total[f])
        p = co[lv[loops]]
        rel = p[:, :2] - axis(p[:, 2])
        u = np.arctan2(rel[:, 1], rel[:, 0]) / math.tau + 0.5
        if u.max() - u.min() > 0.5:
            u[u < 0.5] += 1.0
        uv[loops, 0] = u
        uv[loops, 1] = p[:, 2] / (4 * math.pi * r_ref)  # one wrap around the trunk, the bark photo is 1:2
        mat[f] = 1
    me.polygons.foreach_set('material_index', mat)
    me.uv_layers[0].data.foreach_set('uv', uv.ravel())
    me.update()
    return r_ref


def bending(kind, share, azimuth, height):
    """The mapping of a bent tree: (place points, rotation at a height, record for the object)."""
    angle = math.radians(azimuth)
    direction = np.array((math.cos(angle), math.sin(angle)))
    side = np.array((-direction[1], direction[0]))
    reach = share * height

    def offset(z):
        return reach * bend_curve(kind, np.clip(z / height, 0.0, 1.0))

    def tilt(z):
        return np.arctan((offset(z + 0.01) - offset(z - 0.01)) / 0.02)

    def place(p):
        p = np.atleast_2d(p)
        z = p[:, 2]
        a = p[:, :2] @ direction
        b = p[:, :2] @ side
        th = tilt(z)
        out = np.outer(offset(z) + a * np.cos(th), direction) + np.outer(b, side)
        return np.column_stack([out, z - a * np.sin(th)])

    def turn_of(z):
        """Rotation of the tree at height z, for the parts that move as one piece."""
        th = float(tilt(np.array(z)))
        c, s = math.cos(th), math.sin(th)
        d3 = np.array((direction[0], direction[1], 0.0))
        up = np.array((0.0, 0.0, 1.0))
        rot = np.eye(3) - np.outer(d3, d3) - np.outer(up, up)
        return rot + c * np.outer(d3, d3) + c * np.outer(up, up) + s * np.outer(d3, up) - s * np.outer(up, d3)

    return place, turn_of, [kind, float(reach), float(azimuth), height]


def make(name, source_name, kind, value, azimuth=0.0, curve=None, spread=1.0, inner=None):
    space['p6_tree'] = source_name
    with contextlib.redirect_stdout(io.StringIO()):
        exec(compile(open(ROOT + "p6_analyze.py", encoding="utf-8").read(), "p6_analyze.py", "exec"), {})
    d = space['p6']
    co, comp, comp_mat, verts_of = d['co'].astype(float), d['comp'], d['comp_mat'], d['verts_of']
    source = shared['Source'](d)
    zmin = co[:, 2].min()
    foot = co[co[:, 2] < zmin + 0.05].mean(0)
    foot[2] = zmin
    local = co - foot
    height = float(local[:, 2].max())
    wood = np.where(comp_mat <= 3)[0]
    twigs = d['twigs']
    keep_wood, keep_twigs = set(wood.tolist()), list(twigs)
    note = ''

    if kind == 'stem':
        base_z = float(np.percentile([s['origin'][2] - zmin for s in d['sprays']], 1))
        new_base = value * height
        assert new_base > base_z, '%s already has its crown above %.0f%%' % (source_name, 100 * value)
        shrink = (height - new_base) / (height - base_z)
        trunk = comp == comp[int(np.argmin(co[:, 2]))]
        near = local[trunk & (np.abs(local[:, 2] - base_z) < 0.15)]
        axis = np.median(near[:, :2], axis=0)

        long_stem = new_base / base_z > MAX_PHOTO_STRETCH
        keep_z = FOOT if long_stem else 0.0

        def place(p):
            """Where a point of the source (relative to the foot) goes."""
            p = np.atleast_2d(p).copy()
            z = p[:, 2]
            above = np.clip((z - base_z) / 0.5, 0.0, 1.0)  # the narrowing fades in over half a metre
            narrow = 1.0 - above * (1.0 - math.sqrt(shrink) * spread)
            p[:, 0] = axis[0] + (p[:, 0] - axis[0]) * narrow
            p[:, 1] = axis[1] + (p[:, 1] - axis[1]) * narrow
            if inner is not None:  # the branches facing the clump are shorter
                p[:, 0] = np.where(p[:, 0] < axis[0], axis[0] + (p[:, 0] - axis[0]) * (1.0 - above * (1.0 - RIM_REACH)),
                                   p[:, 0])
            stretched = keep_z + (z - keep_z) * (new_base - keep_z) / (base_z - keep_z)
            p[:, 2] = np.where(z < keep_z, z, np.where(z < base_z, stretched, new_base + (z - base_z) * shrink))
            return p

        turn_of = None
        if long_stem or inner is not None:
            # a wider crown gets some more twigs, or it would turn see-through
            gone, keep_twigs = shared['thin_evenly'](d, comp_mat, shrink ** LONG_DENSITY * math.sqrt(spread), int(value * 100))
        else:
            gone, keep_twigs = drop_branches(d, comp_mat, shrink ** STEM_DENSITY, zmin + 0.82 * height, int(value * 100))
        keep_wood -= gone
        if inner is not None:
            gone, keep_twigs = thin_side(d, comp_mat, local, keep_twigs, inner, int(value * 1000))
            keep_wood -= gone
        note = 'crown base %.2f -> %.2f m (trunk stretched %.2f x, crown %.2f x)' % (
            base_z, new_base, (new_base - keep_z) / (base_z - keep_z), shrink)
        if long_stem:
            note += '; tiling bark above %.1f m' % keep_z
        bend = None
    elif kind == 'small':
        def place(p):
            return np.atleast_2d(p) * value

        turn_of, bend = None, None
        # smaller leaves need a few more twigs, or the crown thins out
        gone, keep_twigs = shared['thin_evenly'](d, comp_mat, min(value ** SMALL_DENSITY / SMALL_LEAF[name], 1.0),
                                                 int(value * 1000))
        keep_wood -= gone
        note = 'wood x %.3f' % value
    else:
        place, turn_of, bend = bending(kind, value, azimuth, height)
        note = '%s, up to %.2f m' % (kind, bend[1])

    if curve:  # bend the lengthened tree: first the stem mapping, then the curve
        straight = place
        top = float(straight(np.array((0.0, 0.0, height)))[0, 2])  # the small trees are lower than their source
        curved, curved_turn, bend = bending(curve[0], curve[1], curve[2], top)

        def place(p):
            return curved(straight(p))

        def turn_of(z):
            return curved_turn(float(straight(np.array((0.0, 0.0, z)))[0, 2]))

        note += '; %s bend up to %.2f m' % (curve[0], bend[1])

    parts = []
    kept = np.array(sorted(keep_wood))
    ids = np.concatenate([verts_of(c) for c in kept])
    parts.append((source.faces_of(kept), ids, foot + place(local[ids])))
    for r in keep_twigs:
        components = twigs[r]['stems'] + twigs[r]['stalks'] + twigs[r]['leaves']
        ids = np.concatenate([verts_of(c) for c in components])
        base = d['base'][r].astype(float) - foot
        moved = place(base)[0]
        arm = local[ids] - base
        if turn_of:
            arm = arm @ turn_of(base[2]).T
        parts.append((source.faces_of(components), ids, foot + moved + arm * SMALL_LEAF.get(name, 1.0)))

    def limb_bark(material, uv):
        uv[material == 1, 1] *= value  # smaller limbs, fewer repeats of the bark

    obj = shared['assemble'](source, name, parts, limb_bark if kind == 'small' else None)
    if kind == 'stem' and long_stem:
        note += ' (trunk radius %.2f m)' % tiling_trunk(obj, foot, keep_z, new_base)
    if bend:
        obj['bend'] = json.dumps(bend)  # kind, largest offset (m), direction (degrees), height (m)
    obj['leaf_size'] = SMALL_LEAF.get(name, 1.0)  # p6_build.py sizes the leaf cards with it
    z = np.array([v.co.z for v in obj.data.vertices])
    print('%s from %s: height %.2f m, twigs %d -> %d; %s'
          % (name, source_name, float(z.max() - z.min()), len(twigs), len(keep_twigs), note))


for name in space.get('p6_variants') or list(VARIANTS):
    make(name, *VARIANTS[name])

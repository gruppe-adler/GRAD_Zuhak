"""Poplar 6: a forked and a pollarded source tree.

Run inside Blender with the working copy of the source blend open. The results have the same layout as the pack's
trees. Leaves, stalks and twigs are only moved and turned, never scaled. The trunk pieces for the colliders are
stored on the object (custom property 'stems': pairs of rings [x, y, z, radius] relative to the foot).

Forked: one trunk to FORK_Z, then two unequal leaders in a narrow V, each with a thinned, narrower copy of the
crown; trunk and leaders are one generated skin (after photos of real forks). Pollard: the trunk of the 15 m tree cut at HEAD_Z with a swollen head, from which long upright branches of the
same tree grow as young shoots.
"""
import bmesh
import bpy
import contextlib
import io
import json
import math
import numpy as np

ROOT = "c:/Users/nomisum/Documents/my games/ArmaReforgerWorkbench/addons/Shashpul/Docs/blender/poplars/"
FORK_Z = 0.9                         # m: where the trunk splits
# The two leaders, unequal on purpose (equal ones looked built): a main stem that nearly carries straight on, and a
# thinner, shorter side leader leaving at an angle. Direction (degrees), how far it moves off the axis (m), over what
# height it turns upright again (m), height factor, thickness, crown width, share of the twigs, turn of the crown copy
# about its own axis, seed
LEADERS = ((24.0, 0.15, 1.0, 1.0, 0.90, 0.80, 0.62, 0.0, 1),
           (197.0, 0.46, 0.85, 0.82, 0.76, 0.66, 0.40, 150.0, 2))
HEAD_Z, SHOOTS, GIRTH = 2.4, 16, 1.4  # m: where the pollard is cut, number of shoots, trunk thickening

space = bpy.app.driver_namespace
shared = {}
exec(compile(open(ROOT + "p6_assemble.py", encoding="utf-8").read(), "p6_assemble.py", "exec"), shared)


def analyse(source_name):
    space['p6_tree'] = source_name
    with contextlib.redirect_stdout(io.StringIO()):
        exec(compile(open(ROOT + "p6_analyze.py", encoding="utf-8").read(), "p6_analyze.py", "exec"), {})
    d = space['p6']
    co = d['co'].astype(float)
    zmin = co[:, 2].min()
    foot = co[co[:, 2] < zmin + 0.05].mean(0)
    foot[2] = zmin
    source = shared['Source'](d)
    face_z = np.add.reduceat((co - foot)[d['loop_vert'], 2], d['loop_start']) / source.loop_total
    return d, co, co - foot, foot, source, face_z


def trunk_axis(d, local):
    """Axis and radius of the single trunk as functions of height, from its own faces (slot 0)."""
    used = d['loop_vert'][np.repeat(d['face_mat'] == 0, np.diff(np.append(d['loop_start'], len(d['loop_vert']))))]
    p = local[np.unique(used)]
    levels, centres, radii = [], [], []
    for z in np.arange(0.0, p[:, 2].max(), 0.25):
        near = p[np.abs(p[:, 2] - z) < 0.12]
        if len(near) > 8:
            c = np.median(near[:, :2], axis=0)
            levels.append(z); centres.append(c); radii.append(np.median(np.linalg.norm(near[:, :2] - c, axis=1)))
    centres = np.array(centres)

    def axis(z):
        return np.stack([np.interp(z, levels, centres[:, 0]), np.interp(z, levels, centres[:, 1])], axis=-1)

    return axis, lambda z: float(np.interp(z, levels, radii))


def faces_in(d, source, components, face_z, low, high):
    """Faces of the components whose centre is between two heights, and the vertices they use."""
    faces = source.faces_of(components)
    faces = faces[(face_z[faces] >= low) & (face_z[faces] < high)]
    loops = np.concatenate([np.arange(d['loop_start'][f], d['loop_start'][f] + source.loop_total[f]) for f in faces])
    return faces, np.unique(d['loop_vert'][loops])


def finish(name, source, parts, stems, note):
    obj = shared['assemble'](source, name, parts)
    obj['stems'] = json.dumps(stems)
    z = np.array([v.co.z for v in obj.data.vertices])
    print('%s: height %.2f m; %s' % (name, float(z.max() - z.min()), note))
    return obj


def wood_profile(d, local, trunk_comp):
    """Axis and radius of the single trunk over its whole height."""
    p = local[d['comp'] == trunk_comp]
    levels, centres, radii = [], [], []
    for z in np.arange(0.0, p[:, 2].max(), 0.2):
        near = p[np.abs(p[:, 2] - z) < 0.12]
        if len(near) > 6:
            c = (near[:, :2].max(0) + near[:, :2].min(0)) / 2
            levels.append(z); centres.append(c); radii.append(np.median(np.linalg.norm(near[:, :2] - c, axis=1)))
    centres, radii = np.array(centres), np.minimum.accumulate(np.array(radii))
    top = float(p[:, 2].max())

    def axis(z):
        return np.stack([np.interp(z, levels, centres[:, 0]), np.interp(z, levels, centres[:, 1])], axis=-1)

    return axis, lambda z: float(np.interp(z, levels, radii)), top


def lumps(angle, z, seed):
    """Slow irregularity of a cross-section: no stem is round."""
    return (1.0 + 0.065 * math.sin(2 * angle + 3.1 * z + seed) + 0.045 * math.sin(3 * angle - 5.3 * z + 2 * seed)
            + 0.035 * math.sin(11.0 * z + angle + seed))


def fork_wood(obj, foot, axis, radius, top, leaders):
    """Add the trunk with its two leaders to the mesh as one continuous skin.

    Round trunk, swelling under the union, the cross-section turning into a figure of eight which splits along its
    waist into the two leaders (the waist stays as the crotch ridge). UVs wrap the tiling bark once around each stem
    (slot 1). leaders: two dicts with 'place' (source points -> forked points), 'radius' (source z -> m).
    """
    N, QUARTER, SADDLE = 16, 4, 3
    verts, faces, uvs = [], [], []

    def add(p):
        verts.append(foot + np.asarray(p, float))
        return len(verts) - 1

    def band(low, high, v_low, v_high):
        n = len(low)
        for j in range(n):
            k = (j + 1) % n
            faces.append((low[j], low[k], high[k], high[j]))
            uvs.append(((j / n, v_low), ((j + 1) / n, v_low), ((j + 1) / n, v_high), (j / n, v_high)))

    def centre(i, z):
        return leaders[i]['place'](np.append(axis(z), z))[0]

    # height (source) at which the two stems stand clear enough of each other to part
    split = FORK_Z
    while split < FORK_Z + 1.0:
        gap = np.linalg.norm((centre(0, split) - centre(1, split))[:2])
        if gap > 1.0 * (leaders[0]['radius'](split) + leaders[1]['radius'](split)):
            break
        split += 0.005
    towards = (centre(0, split) - centre(1, split))[:2]
    phi = math.atan2(towards[1], towards[0])
    angles = [phi + 2 * math.pi * j / N for j in range(N)]

    def swell(z):  # the thickening around the union, fading out into the leaders
        return 1.0 + 0.16 * math.exp(-((z - FORK_Z) / 0.22) ** 2)

    def section(z, angle):
        """Distance from the middle to the outline of the two (softly merged) circles at height z."""
        w = min(max((z - FORK_Z + 0.3) / (split - FORK_Z + 0.3), 0.0), 1.0)  # 0 round trunk .. 1 two stems
        circles = []
        for i in (0, 1):
            c = centre(i, max(z, FORK_Z))[:2] if z > FORK_Z else axis(z)
            r = radius(z) + (leaders[i]['radius'](z) - radius(z)) * w * w
            circles.append((c, r))
        thicker = swell(z)
        middle = (circles[0][0] * circles[0][1] + circles[1][0] * circles[1][1]) / (circles[0][1] + circles[1][1])
        way = np.array((math.cos(angle), math.sin(angle)))
        low, high = 0.0, 0.8
        for _ in range(30):
            mid = (low + high) / 2
            p = middle + way * mid
            a, b = (np.linalg.norm(p - c) - r * thicker for c, r in circles)
            k = 0.035
            h = max(k - abs(a - b), 0.0) / k
            if min(a, b) - h * h * k / 4 < 0:
                low = mid
            else:
                high = mid
        return middle, way, low

    heights = [0.0, 0.05, 0.12, 0.24, 0.4]
    heights += list(np.linspace(0.55, split, max(5, int((split - 0.55) / 0.07) + 1)))
    wrap = 4 * math.pi * radius(0.4)  # one photo tile: once around, twice as long
    previous = None
    for z in heights:
        ring = []
        for angle in angles:
            middle, way, dist = section(z, angle)
            p = middle + way * dist * lumps(angle, z, 1.0)
            ring.append(add((p[0], p[1], z)))
        if previous:
            band(previous[0], ring, previous[1] / wrap, z / wrap)
        previous = (ring, z)
    ring = previous[0]

    # the waist: a few points across the middle, shared by both leaders
    front, back = ring[QUARTER], ring[N - QUARTER]
    saddle = []
    for s in range(1, SADDLE + 1):
        t = s / (SADDLE + 1)
        p = verts[front] + (verts[back] - verts[front]) * t - foot
        p[2] += 0.014 * math.sin(math.pi * t)  # a rounded saddle, no notch
        saddle.append(add(p))
    loops = ([ring[(j - QUARTER) % N] for j in range(2 * QUARTER + 1)] + saddle,
             [ring[j] for j in range(QUARTER, N - QUARTER + 1)] + saddle[::-1])

    for i, loop in enumerate(loops):
        n = len(loop)
        r_of = leaders[i]['radius']
        origin = centre(i, split)
        shape = np.array([verts[v] - foot - origin for v in loop])  # the half of the figure of eight, to start from
        start = np.unwrap(np.arctan2(shape[:, 1], shape[:, 0]))
        even = start[0] + 2 * math.pi * np.arange(n) / n
        even += np.mean(start - even)
        previous, v_at, z_at, step = loop, split / wrap, split, 0.045
        scale = 4 * math.pi * r_of(split)
        while z_at + step < top - 0.15:
            z = z_at + step
            blend = min((z - split) / 0.32, 1.0)
            blend = blend * blend * (3 - 2 * blend)
            c = centre(i, z)
            new = []
            for j in range(n):
                r = r_of(z) * swell(z) * lumps(even[j], z, 2.0 + 3 * i)
                circle = np.array((math.cos(even[j]) * r, math.sin(even[j]) * r, 0.0))
                new.append(add(c + shape[j] * (1 - blend) + circle * blend))
            v_new = v_at + step / scale
            band(previous, new, v_at, v_new)
            previous, v_at, z_at = new, v_new, z
            step = step if z - split < 0.32 else min(step * 1.25, 0.3)
        tip = add(centre(i, top))
        for j in range(n):
            faces.append((previous[j], previous[(j + 1) % n], tip))
            uvs.append(((j / n, v_at), ((j + 1) / n, v_at), ((j + 0.5) / n, v_at + 0.3)))

    me = obj.data
    bm = bmesh.new()
    bm.from_mesh(me)
    layer = bm.loops.layers.uv.active
    made = [bm.verts.new(tuple(map(float, p))) for p in verts]
    for face, uv in zip(faces, uvs):
        f = bm.faces.new([made[k] for k in face])
        f.material_index = 1
        for loop, w in zip(f.loops, uv):
            loop[layer].uv = w
    bm.to_mesh(me)
    bm.free()
    print('  fork wood: parts at %.2f m, %d faces' % (split, len(faces)))


def forked(name='Poplar Forked', source_name='Poplar V6_8m'):
    d, co, local, foot, source, face_z = analyse(source_name)
    comp_mat, verts_of, twigs = d['comp_mat'], d['verts_of'], d['twigs']
    trunk_comp = d['comp'][int(np.argmin(co[:, 2]))]
    axis, radius, wood_top = wood_profile(d, local, trunk_comp)
    height = float(local[:, 2].max())
    parts, leaders = [], []
    total = 0
    for degrees, part, ease, tall, thick, crown, share, turned, seed in LEADERS:
        way = np.array((math.cos(math.radians(degrees)), math.sin(math.radians(degrees))))
        a = math.radians(turned)
        spin = np.array(((math.cos(a), -math.sin(a)), (math.sin(a), math.cos(a))))

        def place(p, way=way, spin=spin, part=part, ease=ease, tall=tall, thick=thick, crown=crown, seed=seed):
            p = np.atleast_2d(p)
            z = p[:, 2]
            up = np.maximum(z - FORK_Z, 0.0)
            slim = 1.0 - (1.0 - thick) * np.clip(up / 0.4, 0.0, 1.0)  # each leader is thinner than the trunk
            narrow = 1.0 - (1.0 - crown) * np.clip((z - 2.0) / 0.8, 0.0, 1.0)  # and its crown narrower
            off = (p[:, :2] - axis(z)) @ spin.T * (slim * narrow)[:, None]
            new_z = np.where(z > FORK_Z, FORK_Z + up * tall, z)
            xy = axis(new_z) + off + np.outer(part * (1.0 - np.exp(-(up / ease) ** 1.45)), way)
            # a slight crook, different for both: nothing grows ruler straight
            crook = 0.035 * np.clip(up / 0.8, 0.0, 1.0) * np.sin(1.35 * up + 2.2 * seed)
            xy = xy + np.outer(crook, (-way[1], way[0]))
            return np.column_stack([xy, new_z])

        def turn(spin=spin):
            m = np.eye(3)
            m[:2, :2] = spin
            return m

        def leader_radius(z, thick=thick):
            up = max(z - FORK_Z, 0.0)
            return radius(z) * (1.0 - (1.0 - thick) * min(up / 0.4, 1.0))

        leaders.append({'place': place, 'radius': leader_radius})
        gone, keep = shared['thin_evenly'](d, comp_mat, share, seed)
        wood = [c for c in np.where(comp_mat <= 3)[0] if int(c) not in gone and c != trunk_comp]
        ids = np.concatenate([verts_of(c) for c in wood])
        parts.append((source.faces_of(wood), ids, foot + place(local[ids])))
        for r in keep:
            components = twigs[r]['stems'] + twigs[r]['stalks'] + twigs[r]['leaves']
            ids = np.concatenate([verts_of(c) for c in components])
            base = d['base'][r].astype(float) - foot
            parts.append((source.faces_of(components), ids, foot + place(base)[0] + (local[ids] - base) @ turn().T))
        total += len(keep)

    # collider pieces: the trunk, then two per leader
    stems = [[[*map(float, axis(0.0)), 0.0, radius(0.1)], [*map(float, axis(FORK_Z)), FORK_Z, radius(FORK_Z)]]]
    for leader in leaders:
        marks = [FORK_Z, 1.9, 3.0]
        line = [leader['place'](np.append(axis(z), z))[0] for z in marks]
        stems += [[[*map(float, line[i]), leader['radius'](marks[i]) * 0.95],
                   [*map(float, line[i + 1]), leader['radius'](marks[i + 1]) * 0.9]] for i in range(2)]
    obj = finish(name, source, parts, stems, 'twigs %d -> %d (source height %.2f)' % (len(twigs), total, height))
    fork_wood(obj, foot, axis, radius, wood_top, leaders)


def pollard(name='Poplar Pollard', source_name='Poplar Grown_15m'):
    d, co, local, foot, source, face_z = analyse(source_name)
    comp_mat, verts_of, twigs = d['comp_mat'], d['verts_of'], d['twigs']
    axis, radius = trunk_axis(d, local)
    trunk_comp = d['comp'][int(np.argmin(co[:, 2]))]
    rng = np.random.default_rng(24)
    head_axis, head_r = axis(HEAD_Z), radius(HEAD_Z) * GIRTH

    # trunk: cut, with a swollen head where the shoots keep being harvested
    faces, ids = faces_in(d, source, [trunk_comp], face_z, -1.0, HEAD_Z)
    p = local[ids].copy()
    p[:, 2] = np.minimum(p[:, 2], HEAD_Z)
    knob = np.clip((p[:, 2] - (HEAD_Z - 0.4)) / 0.3, 0.0, 1.0)
    swell = 1.0 + knob * knob * (3 - 2 * knob) * 0.6
    p[:, :2] = axis(p[:, 2]) + (p[:, :2] - axis(p[:, 2])) * (GIRTH * swell)[:, None]  # pollards grow stout
    parts = [(faces, ids, foot + p)]

    # shoots: long branches that already point mostly up, so that their twigs hardly have to turn
    by_branch = {}
    for r in twigs:
        by_branch.setdefault(d['parent'][r], []).append(r)
    candidates = []
    for c in np.where(np.isin(comp_mat, [2, 3]))[0]:
        if c not in by_branch:
            continue
        v = verts_of(c)
        base, tip = local[v[:6]].mean(0), local[v[-1]]
        reach = tip - base
        length = float(np.linalg.norm(reach))
        if length > 0.7 and reach[2] / length > 0.7:
            candidates.append((length, int(c), base, reach / length))
    candidates.sort(key=lambda item: -item[0])
    pool = candidates[:5 * SHOOTS]
    picks = [pool[i] for i in rng.choice(len(pool), min(SHOOTS, len(pool)), replace=False)]
    count = 0
    for i, (length, c, base, way) in enumerate(picks):
        angle = i * 2.39996 + rng.uniform(-0.3, 0.3)          # golden angle: spread all round the head
        out = math.sqrt((i + 0.5) / len(picks))                # 0 middle .. 1 rim
        lean = math.radians(5 + 30 * out + rng.uniform(-5, 5))
        target = np.array((math.sin(lean) * math.cos(angle), math.sin(lean) * math.sin(angle), math.cos(lean)))
        v_, c_ = np.cross(way, target), float(way @ target)
        k = np.array(((0, -v_[2], v_[1]), (v_[2], 0, -v_[0]), (-v_[1], v_[0], 0)))
        turn = np.eye(3) + k + k @ k / (1.0 + c_)
        root = np.array((head_axis[0] + 0.8 * head_r * out * math.cos(angle),
                         head_axis[1] + 0.8 * head_r * out * math.sin(angle), HEAD_Z - 0.1))
        ids = verts_of(c)
        parts.append((source.faces_of([c]), ids, foot + root + (local[ids] - base) @ turn.T))
        for r in by_branch[c]:
            components = twigs[r]['stems'] + twigs[r]['stalks'] + twigs[r]['leaves']
            ids = np.concatenate([verts_of(x) for x in components])
            parts.append((source.faces_of(components), ids, foot + root + (local[ids] - base) @ turn.T))
            count += 1

    obj_stems = [[[*map(float, axis(0.0)), 0.0, radius(0.1) * GIRTH], [*map(float, head_axis), HEAD_Z, head_r * 1.4]]]
    obj = finish(name, source, parts, obj_stems, 'cut at %.1f m (trunk radius %.2f m), %d shoots of %.1f-%.1f m, %d twigs'
                 % (HEAD_Z, head_r, len(picks), min(x[0] for x in picks), max(x[0] for x in picks), count))
    # close the cut
    me = obj.data
    bm = bmesh.new()
    bm.from_mesh(me)
    rim = [e for e in bm.edges if e.is_boundary and all(abs(v.co.z - foot[2] - HEAD_Z) < 0.2 for v in e.verts)
           and e.link_faces[0].material_index == 0]
    for v in {v for e in rim for v in e.verts}:  # the cut is level
        v.co.z = foot[2] + HEAD_Z
    made = bmesh.ops.holes_fill(bm, edges=rim, sides=0)['faces']
    layer = bm.loops.layers.uv.active
    for f in made:
        f.material_index = 0
        for loop in f.loops:  # a patch of the trunk photo, flat over the cut
            off = loop.vert.co - f.calc_center_median()
            loop[layer].uv = (0.17 + off.x * 0.5, 0.45 + off.y * 0.5)
    bm.to_mesh(me)
    bm.free()
    print('  cap faces', len(made), 'from rim edges', len(rim))


for part in space.get('p6_shapes') or ['forked', 'pollard']:
    {'forked': forked, 'pollard': pollard}[part]()

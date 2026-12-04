"""Poplar 6: larger source trees with leaves, twigs and stalks at their real size.

Run inside Blender with the working copy of the source blend open. Makes one mesh object per entry of GROWN in the
same layout as the pack's trees (slot 0 trunk, 1 limbs, 2/3 branches, 4 twigs, 5 stalks, 6-9 leaves), so the other
p6 scripts treat it like any source tree.

Trunk and branches are scaled about the foot; every twig moves with its place on the branch but keeps its size, and
more copies of it, turned about the branch, are set along the longer branch.
"""
import bpy
import contextlib
import io
import math
import os
import numpy as np

ROOT = "c:/Users/nomisum/Documents/my games/ArmaReforgerWorkbench/addons/Shashpul/Docs/blender/poplars/"
# new object -> (source tree, factor on height and girth)
GROWN = {'Poplar Grown_12m': ('Poplar V6_7.3m', 1.63), 'Poplar Grown_15m': ('Poplar V6_8m', 1.86),
         # only sources for the long-stem large trees of p6_variants.py
         'Poplar Tall_12m': ('Poplar V6_8.6m', 1.38), 'Poplar Tall_14m': ('Poplar V6_6.6m', 2.11),
         'Poplar Tall_16m': ('Poplar V6_8m', 1.98), 'Poplar Tall_18m': ('Poplar V6_7.3m', 2.44)}
DENSITY_POWER = 1.6   # twigs grow with factor ** this (2 would keep the leaf area per crown surface)
SPREAD = 0.14         # how far (m, times the factor) a copy sits from its original along the branch

space = bpy.app.driver_namespace
shared = {}
exec(compile(open(ROOT + "p6_assemble.py", encoding="utf-8").read(), "p6_assemble.py", "exec"), shared)


def turn(axis, angle):
    x, y, z = axis / np.linalg.norm(axis)
    c, s = math.cos(angle), math.sin(angle)
    return np.array(((c + x * x * (1 - c), x * y * (1 - c) - z * s, x * z * (1 - c) + y * s),
                     (y * x * (1 - c) + z * s, c + y * y * (1 - c), y * z * (1 - c) - x * s),
                     (z * x * (1 - c) - y * s, z * y * (1 - c) + x * s, c + z * z * (1 - c))))


def grow(name, source_name, factor):
    space['p6_tree'] = source_name
    with contextlib.redirect_stdout(io.StringIO()):
        exec(compile(open(ROOT + "p6_analyze.py", encoding="utf-8").read(), "p6_analyze.py", "exec"), {})
    d = space['p6']
    co, comp, comp_mat, verts_of = d['co'].astype(float), d['comp'], d['comp_mat'], d['verts_of']
    loop_vert, loop_start, face_mat = d['loop_vert'], d['loop_start'], d['face_mat']
    source = shared['Source'](d)
    zmin = co[:, 2].min()
    foot = co[co[:, 2] < zmin + 0.05].mean(0)
    foot[2] = zmin
    big = foot + (co - foot) * factor
    rng = np.random.default_rng(int(factor * 100))

    parts = []  # (faces, vertex ids, their new positions)

    def add(faces, vertex_ids, positions):
        parts.append((faces, vertex_ids, positions))

    wood = np.where(comp_mat <= 3)[0]
    ids = np.concatenate([verts_of(c) for c in wood])
    add(source.faces_of(wood), ids, big[ids])

    lines = {}
    for c in np.where(np.isin(comp_mat, [2, 3]))[0]:
        v = verts_of(c)
        pts = np.vstack([big[v[:-1]].reshape(-1, 6, 3).mean(1), big[v[-1]]])
        lines[c] = (pts, np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(pts, axis=0), axis=1))]))

    def on_line(c, arc):
        pts, along = lines[c]
        i = int(np.clip(np.searchsorted(along, arc) - 1, 0, len(along) - 2))
        step = pts[i + 1] - pts[i]
        t = (arc - along[i]) / max(along[i + 1] - along[i], 1e-9)
        return pts[i] + step * t, step / max(np.linalg.norm(step), 1e-9)

    def arc_of(c, point):
        pts, along = lines[c]
        a, step = pts[:-1], np.diff(pts, axis=0)
        t = np.clip(((point - a) * step).sum(1) / np.maximum((step ** 2).sum(1), 1e-12), 0, 1)
        i = int(np.argmin(((a + step * t[:, None] - point) ** 2).sum(1)))
        return along[i] + t[i] * (along[i + 1] - along[i])

    extra = factor ** DENSITY_POWER - 1.0
    count = 0
    for r, twig in d['twigs'].items():
        components = twig['stems'] + twig['stalks'] + twig['leaves']
        faces = source.faces_of(components)
        ids = np.concatenate([verts_of(c) for c in components])
        base = d['base'][r].astype(float)
        new_base = foot + (base - foot) * factor
        add(faces, ids, new_base + (co[ids] - base))
        count += 1
        branch = d['parent'][r]
        if branch not in lines:
            continue  # on a limb: no centre line to spread copies along
        arc = arc_of(branch, new_base)
        centre, _ = on_line(branch, arc)
        length = lines[branch][1][-1]
        for _ in range(int(extra) + int(rng.random() < extra % 1)):
            at = float(np.clip(arc + rng.uniform(-SPREAD, SPREAD) * factor, 0.03 * length, length))
            where, tangent = on_line(branch, at)
            rot = turn(tangent, rng.uniform(0, 2 * math.pi))
            add(faces, ids, where + (new_base - centre) @ rot.T + (co[ids] - base) @ rot.T)
            count += 1

    def limb_bark(material, uv):
        # repeat the bark up the longer limbs instead of stretching it. Not the trunk (slot 0): its photo is used
        # once from foot to top and has dark margins that would show as bands
        uv[material == 1, 1] *= factor

    obj = shared['assemble'](source, name, parts, limb_bark)
    z = np.array([v.co.z for v in obj.data.vertices])
    print('%s from %s x %.2f: height %.2f m, twigs %d -> %d, faces %d'
          % (name, source_name, factor, float(z.max() - z.min()), len(d['twigs']), count, len(obj.data.polygons)))


for name in space.get('p6_grow') or list(GROWN):  # optional: only some of them
    grow(name, *GROWN[name])

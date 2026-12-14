"""Gives a cliff a rock skirt: its outline carried on downwards as steep broken walls, so the cliff can be raised over
uneven ground without its base hanging in the air. Works on a prepped ridge; the result goes through
integrate_meshy_cliffs.py, which keeps the original ground level as the pivot (spec key pivot_z).

  blender -b --factory-startup -P Docs/blender/cliffs/add_skirt.py -- <prepped ridges> <out> --only 07 [--depth 9]
writes <out>/<NN>/<NN>.fbx and <out>/<NN>.json (target_m, pivot_z)
"""
import argparse
import importlib.util
import json
import math
import os
import sys

import bmesh
import bpy
import numpy as np
from mathutils import Vector, noise

HERE = os.path.dirname(os.path.abspath(__file__))
spec = importlib.util.spec_from_file_location("prep_tripo_ridges", os.path.join(HERE, "prep_tripo_ridges.py"))
prep = importlib.util.module_from_spec(spec)
spec.loader.exec_module(prep)

JOIN = 2.2          # m above the old base: the skirt starts inside the cliff here
TRIM = 1.9          # the thin apron at ground level below this goes, the walls replace it
LEAN = 10.0         # degrees from vertical, inwards
CELL = 0.25


def footprint(ob):
    """Plan outline of the cliff where the skirt joins it: small gaps closed, thin tongues dropped"""
    co = prep.get_co(ob.data)
    solid, lo = prep.voxelise(ob, co)
    zc = lo[2] + (np.arange(solid.shape[2]) + 0.5) * CELL
    f = solid[:, :, (zc > JOIN) & (zc < JOIN + 0.5)].any(axis=2)
    f = dilate(dilate(f, 3), 3, erode=True)
    return dilate(dilate(f, 3, erode=True), 3), lo


def dilate(a, times, erode=False):
    a = ~a if erode else a.copy()
    for _ in range(times):
        g = a.copy()
        g[1:] |= a[:-1]
        g[:-1] |= a[1:]
        g[:, 1:] |= a[:, :-1]
        g[:, :-1] |= a[:, 1:]
        a = g
    return ~a if erode else a


def depth_inside(f):
    """Metres from the outline, for every cell inside it"""
    d = np.zeros(f.shape)
    cur, k = f.copy(), 0
    while cur.any():
        d[cur] = k * CELL
        nxt = dilate(cur, 1, erode=True)
        if k % 2:       # alternate 4 and 8 neighbours: rounder than a diamond
            diag = nxt.copy()
            diag[1:-1, 1:-1] &= cur[2:, 2:] & cur[:-2, :-2] & cur[2:, :-2] & cur[:-2, 2:]
            nxt = diag
        cur, k = nxt, k + 1
    return d


def skirt_voxels(f, lo, depth):
    """Solid cells from -depth up to JOIN: the outline, shrinking with depth, broken into buttresses and clefts"""
    dist = depth_inside(f)
    nz = int(math.ceil((depth + JOIN) / CELL))
    grid = np.zeros((*f.shape, nz), bool)
    xy = np.argwhere(f)
    lean = math.tan(math.radians(LEAN))
    for k in range(nz):
        z = -depth + (k + 0.5) * CELL
        below = max(JOIN - z, 0.0)
        for i, j in xy:
            if dist[i, j] > below * lean + 3.0:          # well inside: always rock
                grid[i, j, k] = True
                continue
            p = Vector((lo[0] + i * CELL, lo[1] + j * CELL, z * 0.45))
            # buttresses a few metres wide, joints between them, finer breakup
            cell = noise.voronoi(p * 0.38)[1][0]
            cut = (noise.cell(cell * 5.17) + 1.0) * 0.55 + noise.fractal(p * 0.9, 0.9, 2.0, 3) * 0.35
            cut *= min(below / 1.5, 1.0)                  # flush with the cliff where it joins
            grid[i, j, k] = dist[i, j] >= below * lean + cut - 0.01
    return grid


def voxel_mesh(grid, origin):
    """Closed surface of a voxel solid"""
    g = np.pad(grid, 1)
    verts, faces, ids = [], [], {}

    def vid(c):
        key = tuple(c)
        if key not in ids:
            ids[key] = len(verts)
            verts.append(tuple(origin + (np.array(key) - 1) * CELL))
        return ids[key]
    quads = {   # neighbour direction -> corners, counter clockwise seen from outside
        (1, 0, 0): ((1, 0, 0), (1, 1, 0), (1, 1, 1), (1, 0, 1)), (-1, 0, 0): ((0, 0, 0), (0, 0, 1), (0, 1, 1), (0, 1, 0)),
        (0, 1, 0): ((0, 1, 0), (0, 1, 1), (1, 1, 1), (1, 1, 0)), (0, -1, 0): ((0, 0, 0), (1, 0, 0), (1, 0, 1), (0, 0, 1)),
        (0, 0, 1): ((0, 0, 1), (1, 0, 1), (1, 1, 1), (0, 1, 1)), (0, 0, -1): ((0, 0, 0), (0, 1, 0), (1, 1, 0), (1, 0, 0)),
    }
    for direction, corners in quads.items():
        exposed = g & ~np.roll(g, tuple(-d for d in direction), axis=(0, 1, 2))
        for c in np.argwhere(exposed):
            faces.append([vid(c + np.array(k)) for k in corners])
    return verts, faces


def big_normals(grid, origin, co, radius=1.0):
    """Outward direction of the skirt at each point, taken from the voxel shape blurred over a metre or so"""
    pad = 10
    a = np.pad(grid.astype(np.float64), ((0, 0), (0, 0), (pad, pad)), mode="edge")   # no lid, no floor
    for _ in range(2):
        for axis in range(3):
            a = prep.box_blur(a, int(radius / CELL), axis)
    grads = np.gradient(a)
    t = (co - origin) / CELL - 0.5
    t[:, 2] += pad
    t = np.clip(t, 0, np.array(a.shape) - 1.001)
    i = t.astype(int)
    w = t - i
    out = np.zeros_like(co)
    for corner in range(8):
        o = np.array([(corner >> k) & 1 for k in range(3)])
        weight = np.prod(np.where(o, w, 1.0 - w), axis=1)
        j = i + o
        for k in range(3):
            out[:, k] -= weight * grads[k][j[:, 0], j[:, 1], j[:, 2]]
    return out / np.maximum(np.linalg.norm(out, axis=1, keepdims=True), 1e-9)


def rock_walls(ob, donors, ground, seed, grid, origin):
    """Everything up to the join: take the voxel steps out, then press the donor walls' relief into it"""
    me = ob.data
    co = prep.get_co(me)
    low = co[:, 2] < ground + JOIN + 0.3
    ev = np.empty(len(me.edges) * 2, dtype=np.int64)
    me.edges.foreach_get("vertices", ev)
    ev = ev.reshape(-1, 2)
    a = np.concatenate([ev[:, 0], ev[:, 1]])
    b = np.concatenate([ev[:, 1], ev[:, 0]])
    keep = low[a]
    a, b = a[keep], b[keep]
    deg = np.maximum(np.bincount(a, minlength=len(co)), 1)[:, None]
    for _ in range(60):
        avg = np.stack([np.bincount(a, weights=co[b, k], minlength=len(co)) for k in range(3)], axis=1) / deg
        co[low] += 0.6 * (avg[low] - co[low])
    me.vertices.foreach_set("co", co.astype(np.float32).ravel())
    me.update()
    n = big_normals(grid, origin, co)      # relief pushes out of the big form, not out of every bump
    nh = n.copy()
    nh[:, 2] = 0.0
    side = np.linalg.norm(nh, axis=1)
    nh /= np.maximum(side[:, None], 1e-9)
    weight = prep.smoothstep(ground + JOIN + 0.3, ground + JOIN - 0.7, co[:, 2]) * prep.smoothstep(0.3, 0.7, side)
    wx, wy = np.abs(nh[:, 0]) ** 6, np.abs(nh[:, 1]) ** 6
    tot = np.maximum(wx + wy, 1e-9)
    off = np.random.default_rng(seed).uniform(0.0, 60.0, size=(4, 2))
    d = np.zeros(len(co))
    for (rel, step), w, u, o, o2 in ((donors[0], wy / tot, co[:, 0], off[0], off[2]),
                                     (donors[1], wx / tot, co[:, 1], off[1], off[3])):
        big = prep.sample(rel, step, u / 1.3 + o[0], co[:, 2] / 1.3 + o[1])
        fine = prep.sample(rel, step, u * 1.6 + o2[0], co[:, 2] * 1.6 + o2[1])
        d += w * (big * 0.75 + fine * 0.35)
    d = np.clip(d, -1.3, 0.7)          # deep clefts are fine, far-out knobs read as spikes
    co += nh * (d * weight)[:, None]
    me.vertices.foreach_set("co", co.astype(np.float32).ravel())
    me.update()
    prep.log(f"  walls: {int((weight > 0.5).sum())} verts given relief, mean |d| {np.abs(d[weight > 0.5]).mean():.2f} m")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("src")
    ap.add_argument("out")
    ap.add_argument("--only", required=True)
    ap.add_argument("--depth", type=float, default=9.0)
    args = ap.parse_args(sys.argv[sys.argv.index("--") + 1:])
    donors = [prep.donor_relief(args.src, n) for n in prep.DONORS]
    for name in args.only.split(","):
        prep.log(f"=== skirt {name}, {args.depth:.0f} m ===")
        bpy.ops.wm.read_factory_settings(use_empty=True)
        bpy.ops.import_scene.fbx(filepath=os.path.join(args.src, name, name + ".fbx"))
        ob = next(o for o in bpy.data.objects if o.type == "MESH")
        ob.data.transform(ob.matrix_world)
        ob.matrix_world.identity()
        f, lo = footprint(ob)
        grid = skirt_voxels(f, lo, args.depth)
        verts, faces = voxel_mesh(grid, np.array([lo[0], lo[1], -args.depth]))
        # the cliff without its apron, plus the skirt, fused by the voxel remesh
        bm = bmesh.new()
        bm.from_mesh(ob.data)
        cut = bmesh.ops.bisect_plane(bm, geom=bm.verts[:] + bm.edges[:] + bm.faces[:], plane_co=(0, 0, TRIM),
                                     plane_no=(0, 0, 1), clear_inner=True)
        rim = [e for e in bm.edges if e.is_boundary]
        bmesh.ops.holes_fill(bm, edges=rim, sides=0)
        base = len(bm.verts)
        new = [bm.verts.new(v) for v in verts]
        for face in faces:
            bm.faces.new([new[i] for i in face])
        bm.to_mesh(ob.data)
        bm.free()
        ob.data.update()
        prep.log(f"  skirt {len(faces)} faces on a cliff of {base} verts")
        prep.remesh(ob)
        # stand it on 0 again for the relief pass, which leaves flat bases alone
        co = prep.get_co(ob.data)
        co[:, 2] += args.depth
        ob.data.vertices.foreach_set("co", co.astype(np.float32).ravel())
        ob.data.update()
        rock_walls(ob, donors, args.depth, int(name) + 3, grid, np.array([lo[0], lo[1], 0.0]))
        prep.remesh(ob)     # no despike: it reads the wall relief as spikes, the input is despiked already
        prep.decimate(ob, prep.HP_TRIS)
        prep.seal(ob)
        folder = os.path.join(args.out, name)
        os.makedirs(folder, exist_ok=True)
        ob.data.materials.clear()
        for o in bpy.data.objects:
            o.select_set(o is ob)
        bpy.ops.export_scene.fbx(filepath=os.path.join(folder, name + ".fbx"), use_selection=True, object_types={"MESH"},
                                 apply_unit_scale=True, axis_forward="-Z", axis_up="Y", use_mesh_modifiers=False,
                                 mesh_smooth_type="FACE", add_leaf_bones=False, bake_anim=False)
        co = prep.get_co(ob.data)
        size = co.max(axis=0) - co.min(axis=0)
        info = dict(target_m=float(max(size[0], size[1])), pivot_z=float(args.depth - co[:, 2].min()))
        json.dump(info, open(os.path.join(args.out, name + ".json"), "w"), indent=1)
        prep.log(f"  size {np.round(size, 1).tolist()} {info}")


main()

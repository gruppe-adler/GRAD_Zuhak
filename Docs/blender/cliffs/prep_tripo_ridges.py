"""Prepare the Tripo ridge cliffs for integrate_meshy_cliffs.py.

Image-to-3D fills the sides the source image never showed with smooth, featureless surfaces (a few huge triangles).
This remeshes each model to an even density, finds the LARGE plain areas (low normal variation) and presses real rock
relief into them, taken from the detailed front walls of two of the same cliffs, then decimates to a workable
high-poly and writes <src>/prepped/<NN>/<NN>.fbx (metres, 50 m long side).

  blender -b --factory-startup -P Docs/blender/cliffs/prep_tripo_ridges.py -- <src_root> [--only 01,02] [--preview DIR]
"""
import argparse
import glob
import math
import os
import sys

import bmesh
import bpy
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree

LONG_M = 50.0
VOXEL = 0.07         # m, even density so the big flat triangles can carry relief
CELL = 0.75          # m, roughness / smoothed-normal grid
ROUGH_PLAIN = 0.02   # normal variance below this: fully plain
ROUGH_ROCK = 0.075   # above this: already detailed, untouched
STRENGTH = 1.0
HP_TRIS = 2500000
DONORS = ("04", "08")  # long detailed walls facing -Y


def log(m):
    print(f"[PREP] {m}", flush=True)


def load(src, name):
    """Import one source FBX, bake transforms, centre it on the base and scale the long side to LONG_M."""
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.fbx(filepath=glob.glob(os.path.join(src, name, "*.fbx"))[0])
    ob = next(o for o in bpy.data.objects if o.type == "MESH")
    ob.data.transform(ob.matrix_world)
    ob.matrix_world.identity()
    co = get_co(ob.data)
    lo, hi = co.min(axis=0), co.max(axis=0)
    s = LONG_M / max(hi[0] - lo[0], hi[1] - lo[1])
    co = (co - [(lo[0] + hi[0]) / 2, (lo[1] + hi[1]) / 2, lo[2]]) * s
    ob.data.vertices.foreach_set("co", co.astype(np.float32).ravel())
    ob.data.update()
    return ob


def remesh(ob):
    bpy.context.view_layer.objects.active = ob
    ob.select_set(True)
    ob.data.remesh_voxel_size = VOXEL
    ob.data.remesh_voxel_adaptivity = 0.0
    bpy.ops.object.voxel_remesh()
    log(f"  voxel remesh {VOXEL} m -> {len(ob.data.polygons)} polys")


def get_co(me):
    co = np.empty(len(me.vertices) * 3, dtype=np.float32)
    me.vertices.foreach_get("co", co)
    return co.reshape(-1, 3).astype(np.float64)


def box_blur(a, r, axis):
    pad = [(0, 0)] * a.ndim
    pad[axis] = (r + 1, r)
    c = np.cumsum(np.pad(a, pad, mode="edge"), axis=axis)
    n = a.shape[axis]
    return (np.take(c, range(2 * r + 1, 2 * r + 1 + n), axis=axis) - np.take(c, range(0, n), axis=axis)) / (2 * r + 1)


def donor_relief(src, name, step=0.1):
    """High-passed depth of the donor's -Y wall as a (rows=z, cols=x) map in metres, positive = sticking out."""
    ob = load(src, name)
    co = get_co(ob.data)
    bvh = BVHTree.FromObject(ob, bpy.context.evaluated_depsgraph_get())
    x0, x1 = co[:, 0].min(), co[:, 0].max()
    h = co[:, 2].max()
    xs = np.arange(x0 + 0.12 * (x1 - x0), x0 + 0.72 * (x1 - x0), step)
    zs = np.arange(0.10 * h, 0.55 * h, step)
    d = np.full((len(zs), len(xs)), np.nan)
    ydir = Vector((0.0, 1.0, 0.0))
    ystart = float(co[:, 1].min()) - 2.0
    for i, z in enumerate(zs):
        for j, x in enumerate(xs):
            hit = bvh.ray_cast(Vector((float(x), ystart, float(z))), ydir)
            if hit[0] is not None:
                d[i, j] = hit[0].y
    d = np.where(np.isnan(d), np.nanmedian(d), d)
    base = d
    for _ in range(3):
        base = box_blur(box_blur(base, int(2.5 / step), 0), int(2.5 / step), 1)
    rel = np.clip(base - d, -1.5, 1.5)
    log(f"donor {name}: relief {rel.shape[1] * step:.0f} x {rel.shape[0] * step:.0f} m, "
        f"p5={np.percentile(rel, 5):.2f} p95={np.percentile(rel, 95):.2f}")
    return rel.astype(np.float32), step


def sample(rel, step, u, v):
    """Bilinear lookup with mirrored tiling (seamless in both directions)."""
    h, w = rel.shape

    def mirror(t, n):
        t = np.mod(t / step, 2.0 * (n - 1))
        return np.where(t > n - 1, 2.0 * (n - 1) - t, t)

    x, y = mirror(u, w), mirror(v, h)
    xi = np.clip(x.astype(np.int64), 0, w - 2)
    yi = np.clip(y.astype(np.int64), 0, h - 2)
    fx, fy = x - xi, y - yi
    return (rel[yi, xi] * (1 - fx) * (1 - fy) + rel[yi, xi + 1] * fx * (1 - fy)
            + rel[yi + 1, xi] * (1 - fx) * fy + rel[yi + 1, xi + 1] * fx * fy)


def smoothstep(e0, e1, x):
    t = np.clip((x - e0) / (e1 - e0), 0.0, 1.0)
    return t * t * (3.0 - 2.0 * t)


def add_detail(ob, donors, seed):
    """Displace the large plain areas of ob."""
    me = ob.data
    nf = len(me.polygons)
    co = get_co(me)
    fn = np.empty(nf * 3, dtype=np.float32)
    me.polygons.foreach_get("normal", fn)
    fa = np.empty(nf, dtype=np.float32)
    me.polygons.foreach_get("area", fa)
    fc = np.empty(nf * 3, dtype=np.float32)
    me.polygons.foreach_get("center", fc)
    fn, fc = fn.reshape(-1, 3), fc.reshape(-1, 3)
    fa[fn[:, 2] < -0.7] = 0.0   # the flat underside must not count: it bent the directions at the base into a smooth lip

    lo = co.min(axis=0) - 2 * CELL
    dim = (np.ceil((co.max(axis=0) - lo) / CELL) + 3).astype(int)
    idx = np.ravel_multi_index(((fc - lo) / CELL).astype(int).T, dim)
    size = int(np.prod(dim))
    acc = [np.bincount(idx, weights=fn[:, k] * fa, minlength=size).reshape(dim) for k in range(3)]
    area = np.bincount(idx, weights=fa, minlength=size).reshape(dim)

    def blur3(a, r):
        for ax in range(3):
            a = box_blur(a, r, ax)
        return a

    # roughness: how much the face normals disagree inside a ~2 m window
    s = [blur3(a, 1) for a in acc]
    sa = blur3(area, 1)
    rough = 1.0 - np.sqrt(s[0] ** 2 + s[1] ** 2 + s[2] ** 2) / np.maximum(sa, 1e-9)
    plain = np.where(sa > 1e-6, smoothstep(ROUGH_ROCK, ROUGH_PLAIN, rough), 0.0)
    w_area = np.where(area > 0, area, 0)
    # averages over the surface only. The wide one (~5 m) says whether the plain patch is LARGE (single flat block faces
    # do not count), the narrow one (~3 m) where it is, so a large patch is filled right up to the rock around it.
    wide = blur3(plain * w_area, 3) / np.maximum(blur3(w_area, 3), 1e-9)
    local = blur3(plain * w_area, 2) / np.maximum(blur3(w_area, 2), 1e-9)
    plain = smoothstep(0.18, 0.42, wide) * smoothstep(0.08, 0.6, local)
    # displacement direction: normals averaged over ~5 m, so blocks push out of the big form, not the small bumps
    nrm = np.stack([blur3(a, 3) for a in acc], axis=-1)
    nrm /= np.maximum(np.linalg.norm(nrm, axis=-1, keepdims=True), 1e-9)

    g = (co - lo) / CELL - 0.5
    gi = np.floor(g).astype(int)
    gf = g - gi
    w_v = np.zeros(len(co))
    n_v = np.zeros((len(co), 3))
    for dx in (0, 1):
        for dy in (0, 1):
            for dz in (0, 1):
                k = np.clip(gi + [dx, dy, dz], 0, dim - 1)
                t = (gf[:, 0] if dx else 1 - gf[:, 0]) * (gf[:, 1] if dy else 1 - gf[:, 1]) * (gf[:, 2] if dz else 1 - gf[:, 2])
                w_v += t * plain[k[:, 0], k[:, 1], k[:, 2]]
                n_v += t[:, None] * nrm[k[:, 0], k[:, 1], k[:, 2]]
    n_v /= np.maximum(np.linalg.norm(n_v, axis=1, keepdims=True), 1e-9)

    # keep the base outline, the undersides and the flat tops (terrain slot) as they are
    weight = w_v * smoothstep(0.0, 0.5, co[:, 2]) * smoothstep(-0.4, 0.0, n_v[:, 2]) \
        * smoothstep(0.93, 0.78, n_v[:, 2])

    # box projection onto the two vertical planes; v is stretched to make up for the slope
    rng = np.random.default_rng(seed)
    off = rng.uniform(0.0, 60.0, size=(4, 2))
    wx, wy = np.abs(n_v[:, 0]) ** 6, np.abs(n_v[:, 1]) ** 6
    tot = np.maximum(wx + wy, 1e-9)
    wx, wy = wx / tot, wy / tot
    v = co[:, 2] * 1.25
    d = np.zeros(len(co))
    for (rel, step), w_axis, u, o, o2 in ((donors[seed % 2], wy, co[:, 0], off[0], off[2]),
                                          (donors[(seed + 1) % 2], wx, co[:, 1], off[1], off[3])):
        big = sample(rel, step, u / 1.8 + o[0], v / 1.8 + o[1])           # large columns and blocks
        fine = sample(rel, step, u + o2[0], v + o2[1])                    # donor scale: cracks and ledges
        d += w_axis * (big * 1.5 + fine * 0.6)

    co += n_v * (d * weight * STRENGTH)[:, None]
    me.vertices.foreach_set("co", co.astype(np.float32).ravel())
    me.update()
    hit = weight > 0.5
    log(f"  plain share of the surface, weight>0.5: {hit.mean() * 100:.1f}%  "
        f"mean |d| there: {np.abs(d[hit]).mean() if hit.any() else 0:.2f} m")


SPIKE_H = 0.25      # m, voxel of the spike search
SPIKE_R = 1.25      # m, ball radius: rock thinner than twice this counts as protruding
SPIKE_OUT = 0.6     # m beyond the opened solid before it is flattened
SPIKE_Z = 1.5       # m, the thin skirt at ground level is buried and stays


def voxelise(ob, co):
    """Solid voxels of the closed mesh (ray parity per vertical column)."""
    bvh = BVHTree.FromObject(ob, bpy.context.evaluated_depsgraph_get())
    pad = int(SPIKE_R / SPIKE_H) + 3
    lo = co.min(axis=0) - pad * SPIKE_H
    dim = np.ceil((co.max(axis=0) - lo) / SPIKE_H).astype(int) + pad
    solid = np.zeros(dim, bool)
    up = Vector((0.0, 0.0, 1.0))
    zc = lo[2] + (np.arange(dim[2]) + 0.5) * SPIKE_H
    for i in range(dim[0]):
        x = float(lo[0] + (i + 0.5) * SPIKE_H + 1.3e-4)
        for j in range(dim[1]):
            y = float(lo[1] + (j + 0.5) * SPIKE_H + 0.7e-4)
            hits, z = [], float(lo[2] - 1.0)
            while True:
                p = bvh.ray_cast(Vector((x, y, z)), up)[0]
                if p is None:
                    break
                hits.append(p.z)
                z = p.z + 1e-4
            for a, b in zip(hits[0::2], hits[1::2]):
                solid[i, j] |= (zc >= a) & (zc <= b)
    return solid, lo


def morph(a, r, erode):
    """Binary erosion / dilation with a ball of radius r voxels (the grid has an empty margin)."""
    op = np.logical_and if erode else np.logical_or
    out = a.copy()
    for i in range(-r, r + 1):
        for j in range(-r, r + 1):
            for k in range(-r, r + 1):
                if 0 < i * i + j * j + k * k <= r * r + 1:
                    off = (i, j, k)
                    s = tuple(slice(max(0, -o), a.shape[n] - max(0, o)) for n, o in enumerate(off))
                    d = tuple(slice(max(0, o), a.shape[n] - max(0, -o)) for n, o in enumerate(off))
                    op(out[d], a[s], out=out[d])
    return out


def protrusion(ob):
    """Per vertex: metres outside the morphologically opened solid (0 for ordinary rock, capped at 4)."""
    co = get_co(ob.data)
    solid, lo = voxelise(ob, co)
    r = int(SPIKE_R / SPIKE_H + 0.5)
    cur = morph(morph(solid, r, True), r, False)
    idx = np.clip(((co - lo) / SPIKE_H).astype(int), 0, np.array(solid.shape) - 1)
    out = np.full(len(co), 4.0)
    todo = np.ones(len(co), bool)
    for k in range(16):
        inside = cur[idx[:, 0], idx[:, 1], idx[:, 2]] & todo
        out[inside] = k * SPIKE_H
        todo &= ~inside
        cur = morph(cur, 1, False)
    return out


def despike(ob, rings=6, iters=2500):
    """Flatten thin horns and blades: smooth the protruding patches with their surroundings held fixed, so each one
    relaxes into the surface spanning its base."""
    me = ob.data
    co = get_co(me)
    flag = (protrusion(ob) >= SPIKE_OUT) & (co[:, 2] > SPIKE_Z)
    n0 = int(flag.sum())
    if not n0:
        log("  despike: nothing protrudes")
        return
    ev = np.empty(len(me.edges) * 2, dtype=np.int64)
    me.edges.foreach_get("vertices", ev)
    ev = ev.reshape(-1, 2)
    for _ in range(rings):
        hit = flag[ev[:, 0]] | flag[ev[:, 1]]
        flag[ev[hit].ravel()] = True
    free = np.nonzero(flag)[0]
    local = np.full(len(co), -1, dtype=np.int64)
    local[free] = np.arange(len(free))
    a = np.concatenate([ev[:, 0], ev[:, 1]])
    b = np.concatenate([ev[:, 1], ev[:, 0]])
    keep = flag[a]
    a, b = local[a[keep]], b[keep]
    deg = np.maximum(np.bincount(a, minlength=len(free)), 1)[:, None]
    before = co[free].copy()
    for _ in range(iters):
        avg = np.stack([np.bincount(a, weights=co[b, k], minlength=len(free)) for k in range(3)], axis=1) / deg
        co[free] += 0.9 * (avg - co[free])
    me.vertices.foreach_set("co", co.astype(np.float32).ravel())
    me.update()
    moved = np.linalg.norm(co[free] - before, axis=1)
    log(f"  despike: {n0} protruding verts, {len(free)} smoothed, moved max {moved.max():.2f} m")


def decimate(ob, tris):
    ob.data.calc_loop_triangles()
    n = len(ob.data.loop_triangles)
    m = ob.modifiers.new("dec", "DECIMATE")
    m.ratio = min(1.0, tris / n)
    m.use_collapse_triangulate = True
    me = bpy.data.meshes.new_from_object(ob.evaluated_get(bpy.context.evaluated_depsgraph_get()))
    ob.modifiers.clear()
    old, ob.data = ob.data, me
    bpy.data.meshes.remove(old)


def seal(ob):
    """Decimation can leave a few non-manifold spots and loose scraps; the importer wants one closed shell."""
    bm = bmesh.new()
    bm.from_mesh(ob.data)
    for _ in range(5):
        seen, parts = set(), []
        for f in bm.faces:
            if f in seen:
                continue
            seen.add(f)
            stack, part = [f], []
            while stack:
                g = stack.pop()
                part.append(g)
                for e in g.edges:
                    for h in e.link_faces:
                        if h not in seen:
                            seen.add(h)
                            stack.append(h)
            parts.append(part)
        parts.sort(key=len, reverse=True)
        if len(parts) > 1:
            bmesh.ops.delete(bm, geom=[f for c in parts[1:] for f in c], context="FACES")
        bad = {v for e in bm.edges if not e.is_manifold for v in e.verts}
        if not bad and len(parts) == 1:
            break
        if bad:
            bmesh.ops.delete(bm, geom=list(bad), context="VERTS")
        holes = [e for e in bm.edges if e.is_boundary]
        if holes:
            filled = bmesh.ops.holes_fill(bm, edges=holes, sides=0)["faces"]
            bmesh.ops.triangulate(bm, faces=filled)
    left = sum(1 for e in bm.edges if not e.is_manifold)
    bm.normal_update()
    bm.to_mesh(ob.data)
    bm.free()
    log(f"  sealed: non-manifold edges left {left}")


def render_sides(ob, out, name):
    sc = bpy.context.scene
    sc.render.engine = "BLENDER_WORKBENCH"
    sh = sc.display.shading
    sh.light = "STUDIO"
    sh.color_type = "SINGLE"
    sh.single_color = (0.55, 0.55, 0.55)
    sh.show_cavity = True
    sc.render.resolution_x, sc.render.resolution_y = 800, 600
    sc.view_settings.view_transform = "Standard"
    cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam"))
    sc.collection.objects.link(cam)
    sc.camera = cam
    cam.data.type = "ORTHO"
    cam.data.ortho_scale = LONG_M * 1.2
    ctr = Vector((0, 0, ob.dimensions.z / 2))
    for tag, az in (("S", -90), ("E", 0), ("N", 90), ("W", 180)):
        a, e = math.radians(az), math.radians(15)
        direction = Vector((math.cos(e) * math.cos(a), math.cos(e) * math.sin(a), math.sin(e)))
        cam.location = ctr + direction * LONG_M * 3
        cam.rotation_euler = (-direction).to_track_quat("-Z", "Y").to_euler()
        sc.render.filepath = os.path.join(out, f"{name}_{tag}.png")
        bpy.ops.render.render(write_still=True)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("src")
    ap.add_argument("--only", default="")
    ap.add_argument("--preview", default="")
    args = ap.parse_args(sys.argv[sys.argv.index("--") + 1:])
    names = [n for n in args.only.split(",") if n] or [f"{i:02d}" for i in range(1, 11)]
    donors = [donor_relief(args.src, n) for n in DONORS]
    for name in names:
        log(f"=== {name} ===")
        ob = load(args.src, name)
        remesh(ob)
        add_detail(ob, donors, int(name))
        remesh(ob)          # again: merges the places where pushed-out rock ran into itself
        despike(ob)         # the stamped relief leaves thin horns where it was pushed out of a sharp edge
        remesh(ob)
        decimate(ob, HP_TRIS)
        seal(ob)
        out_dir = os.path.join(args.src, "prepped", name)
        os.makedirs(out_dir, exist_ok=True)
        ob.data.materials.clear()
        bpy.ops.export_scene.fbx(filepath=os.path.join(out_dir, f"{name}.fbx"), object_types={"MESH"},
                                 apply_unit_scale=True, axis_forward="-Z", axis_up="Y", use_mesh_modifiers=False,
                                 mesh_smooth_type="FACE", add_leaf_bones=False, bake_anim=False)
        if args.preview:
            os.makedirs(args.preview, exist_ok=True)
            render_sides(ob, args.preview, name)


if __name__ == "__main__":
    main()

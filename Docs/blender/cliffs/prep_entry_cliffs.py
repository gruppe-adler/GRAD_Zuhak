"""Cliffs that hide a tunnel mouth: one ridge per tunnel size, scaled just tall enough. The script looks for a spot that
the ridge's own shape already hides (behind a rib, under an overhang) and can be walked to, and carves only the mouth and,
where needed, a shallow niche in front of it. The result goes through integrate_meshy_cliffs.py like any cliff, so the cut
gets the cliff's own textures.

  blender -b --factory-startup -P Docs/blender/cliffs/prep_entry_cliffs.py -- <prepped ridges> <out> [--only Walk]
                                                                            [--pick N] [--preview DIR]
writes <out>/<variant>/<variant>.fbx and <out>/<variant>.json (mouth point and direction in the importer's frame)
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

# the passage of each size (tunnelkit_build_cliff_entry.py): half width, height, socket drop, ramp length
# ridges: the candidates of this size as (ridge, length in m); the three sizes never share one
SIZES = {
    "Walk": dict(ridges=[("09", 38.0), ("06", 28.0), ("01", 24.0), ("03", 26.0), ("04", 28.0)], hw=0.80, H=2.20, drop=4.0, run=10.5),
    "Crouch": dict(ridges=[("08", 24.0), ("07", 24.0), ("02", 22.0), ("10", 24.0)], hw=0.70, H=1.64, drop=3.5, run=9.5),
    "Prone": dict(ridges=[("06", 20.0), ("04", 20.0), ("03", 20.0), ("01", 18.0), ("07", 20.0), ("10", 20.0), ("08", 20.0), ("05", 22.0)], hw=0.60, H=0.965, drop=2.9, run=8.0),
}
LEAD, TAIL, EASE = 1.0, 1.5, 0.9
NICHE = (0.8, 1.6, 2.4)     # how far the carved niche may reach out from the mouth; the shortest that connects wins
FLOORS = (0.5, 0.9, 1.4)    # height of the mouth floor (= ground level) above the ridge's base
SCREEN = (-35, -22, -10, 0, 10, 22, 35)     # degrees off straight ahead
AHEAD = 10                  # rays within this angle must all be stopped, or one looks straight into the mouth


def floor_z(s, c):
    """Floor of the passage relative to the mouth, s metres in (same curve as the passage mesh)"""
    t = min(max(s - LEAD, 0.0), c["run"])
    slope = c["drop"] / (c["run"] - EASE)
    if t < EASE:
        return -slope * t * t / (2 * EASE)
    if t > c["run"] - EASE:
        rest = c["run"] - t
        return -c["drop"] + slope * rest * rest / (2 * EASE)
    return -slope * (t - EASE / 2)


def niche_hw(c):
    return c["hw"] + 0.30


def niche_h(c):
    return max(c["H"] + 0.35, 1.5)


class Solid:
    def __init__(self, ob):
        co = prep.get_co(ob.data)
        self.grid, self.lo = prep.voxelise(ob, co)
        self.co = co

    def inside(self, pts):
        i = ((pts - self.lo) / prep.SPIKE_H).astype(int)
        ok = np.all((i >= 0) & (i < np.array(self.grid.shape)), axis=-1)
        i = np.where(ok[..., None], i, 0)
        return self.grid[i[..., 0], i[..., 1], i[..., 2]] & ok

    def reachable(self, c, z):
        """Ground cells that can be walked (crawled) to from outside the model, floor at height z"""
        zc = self.lo[2] + (np.arange(self.grid.shape[2]) + 0.5) * prep.SPIKE_H
        body = (zc > z + 0.3) & (zc < z + min(c["H"], 1.7))
        blocked = self.grid[:, :, body].any(axis=2)
        fat = blocked.copy()                    # half a body's width away from the rock
        fat[1:] |= blocked[:-1]
        fat[:-1] |= blocked[1:]
        fat[:, 1:] |= blocked[:, :-1]
        fat[:, :-1] |= blocked[:, 1:]
        free = ~fat
        seen = np.zeros_like(free)
        seen[0], seen[-1], seen[:, 0], seen[:, -1] = free[0], free[-1], free[:, 0], free[:, -1]
        while True:
            grow = seen.copy()
            grow[1:] |= seen[:-1]
            grow[:-1] |= seen[1:]
            grow[:, 1:] |= seen[:, :-1]
            grow[:, :-1] |= seen[:, 1:]
            grow &= free
            if np.array_equal(grow, seen):
                return seen
            seen = grow


def samples(c):
    """Point sets in the mouth frame: (s into the rock, lateral, height above the mouth floor)"""
    hw, H = c["hw"], c["H"]
    cover = []
    for s in np.arange(0.3, LEAD + c["run"], 0.5):
        f = floor_z(s, c)
        for lat, h in ((-hw - 0.55, 0.3), (hw + 0.55, 0.3), (-hw - 0.5, H * 0.75), (hw + 0.5, H * 0.75),
                       (0.0, H + 0.55), (-hw * 0.7, H + 0.45), (hw * 0.7, H + 0.45)):
            if f + h > 0.15:          # what is below ground needs no rock
                cover.append((s, lat, f + h))
    wall = [(0.3, lat, H + 0.35) for lat in (-hw - 0.4, -hw * 0.6, hw * 0.6, hw + 0.4)]
    wall += [(0.3, lat, h) for lat in (-hw - 0.4, hw + 0.4) for h in (0.3, H * 0.7)]
    # overhang: rock somewhere above the ground just in front of the mouth (one column per row)
    over = [[(s, lat, niche_h(c) + k * 0.4) for k in range(1, 9)] for s in (-0.4, -1.0, -1.7, -2.5) for lat in (-0.5, 0.5)]
    # the screen: rays out of the mouth; the middle ones have to be stopped by a rib, the wider ones add to the score
    screen = [[(-s * math.cos(a), s * math.sin(a), h) for s in np.arange(2.8, 11.0, 0.35)]
              for a in np.radians(SCREEN) for h in (H * 0.35, H * 0.75)]
    return np.array(cover, float), np.array(wall, float), np.array(over, float), np.array(screen, float)


def to_world(local, P, d, z):
    """local (n, 3) around mouth points P (m, 2) heading d (2,), ground height z -> (m, n, 3)"""
    side = np.array([-d[1], d[0]])
    xy = P[:, None, :] + local[None, :, 0:1] * d + local[None, :, 1:2] * side
    h = np.broadcast_to(local[None, :, 2:3] + z, xy.shape[:2] + (1,))
    return np.concatenate([xy, h], axis=2)


def visibility(solid, c, P, d, z, length):
    """Share of standing viewpoints (10, 18 and 30 m away, all around) from which any part of the mouth is visible"""
    side = np.array([-d[1], d[0]])
    az = np.radians(np.arange(0, 360, 7.5))
    seen = total = 0
    for dist in (10.0, 18.0, 30.0):
        for a in az:
            eye = np.array([P[0] + dist * math.cos(a), P[1] + dist * math.sin(a), z + 1.7])
            if solid.inside(eye):
                continue
            total += 1
            for lat, h in ((0.0, c["H"] * 0.5), (-c["hw"] * 0.6, c["H"] * 0.3), (c["hw"] * 0.6, c["H"] * 0.3),
                           (0.0, c["H"] * 0.85)):
                tgt = np.array([*(P - d * 0.1 + side * lat), z + h])
                n = int(np.linalg.norm(tgt - eye) / 0.2)
                pts = eye + (tgt - eye) * np.linspace(0, 1, n)[:, None]
                rel = pts[:, :2] - P
                s, l = rel @ d, rel @ side
                niche = (s < 0) & (s > -length) & (np.abs(l) < niche_hw(c)) & (pts[:, 2] < z + niche_h(c))
                if not np.any(solid.inside(pts) & ~niche):
                    seen += 1
                    break
    return seen / max(total, 1)


def search(solid, c):
    cover, wall, over, screen = samples(c)
    lo, hi = solid.co.min(axis=0), solid.co.max(axis=0)
    gx, gy = np.meshgrid(np.arange(lo[0], hi[0], 0.4), np.arange(lo[1], hi[1], 0.4))
    P0 = np.stack([gx.ravel(), gy.ravel()], axis=1)
    found = []
    for z in FLOORS:
        reach = solid.reachable(c, z)
        P1 = P0[solid.inside(np.column_stack([P0, np.full(len(P0), z + 0.8)]))]
        for a in np.radians(np.arange(0, 360, 6)):
            d = np.array([math.cos(a), math.sin(a)])
            P = P1[solid.inside(to_world(wall, P1, d, z)).mean(axis=1) >= 0.99]
            if not len(P):
                continue
            cv = solid.inside(to_world(cover, P, d, z)).mean(axis=1)
            P, cv = P[cv >= 0.96], cv[cv >= 0.96]
            # the shortest niche that ends on ground one can get to
            length = np.zeros(len(P))
            for L in NICHE[::-1]:
                q = ((P - d * (L + 0.3) - solid.lo[:2]) / prep.SPIKE_H).astype(int)
                q = np.clip(q, 0, np.array(reach.shape) - 1)
                length[reach[q[:, 0], q[:, 1]]] = L
            keep = length > 0
            P, cv, length = P[keep], cv[keep], length[keep]
            if not len(P):
                continue
            columns = solid.inside(to_world(over.reshape(-1, 3), P, d, z)).reshape(len(P), *over.shape[:2])
            roof = columns.any(axis=2).mean(axis=1)
            rays = solid.inside(to_world(screen.reshape(-1, 3), P, d, z)).reshape(len(P), *screen.shape[:2])
            stopped = rays.any(axis=2)
            hidden = stopped.mean(axis=1)
            ahead = stopped[:, np.repeat(np.abs(SCREEN) <= AHEAD, 2)].all(axis=1)
            score = roof * 1.5 + cv - length * 0.25 + hidden * 3.0
            for k in np.nonzero(ahead)[0]:
                found.append((float(score[k]), P[k], d, z, float(length[k]), float(cv[k]), float(roof[k]),
                              float(hidden[k])))
    found.sort(key=lambda f: -f[0])
    # spread the shortlist out, then rank it by how well the mouth is hidden
    short = []
    for f in found:
        if all(np.linalg.norm(f[1] - g[1]) > 1.2 or float(f[2] @ g[2]) < 0.9 for g in short):
            short.append(f)
        if len(short) >= 500:
            break
    ranked = []
    for f in short:
        v = visibility(solid, c, f[1], f[2], f[3], f[4])
        ranked.append((f[0] - 9.0 * v, v) + f[1:])
    ranked.sort(key=lambda f: -f[0])
    prep.log(f"  candidates {len(found)}, checked {len(short)}" + (f", best seen from {ranked[0][1] * 100:.0f}%" if ranked else ""))
    return ranked


def chunks(p):
    """Blocky rock: one random offset per flat Voronoi cell plus a little fine noise (about -0.6 .. 0.6)"""
    q = p * 1.1
    q.z *= 1.8
    cell = noise.voronoi(q)[1][0]
    return noise.cell(cell * 7.31) * 0.4 + noise.fractal(p * 2.3, 0.8, 2.0, 3) * 0.2


def cutter(c, P, d, z, length):
    """The void as one closed sweep: the rough niche, the tight opening that leaves a rock rim around the passage's end,
    then the room for the passage itself"""
    side = Vector((-d[1], d[0], 0.0))
    fwd = Vector((d[0], d[1], 0.0))
    origin = Vector((P[0], P[1], z))
    total = LEAD + c["run"] + TAIL
    rows = []       # (s, half width, height, roughness)
    for s in np.arange(-length - 0.3, -0.45, 0.15):
        rows.append((float(s), niche_hw(c), niche_h(c), 0.5))
    rows += [(-0.40, c["hw"] + 0.20, c["H"] + 0.20, 0.15), (-0.20, c["hw"] + 0.06, c["H"] + 0.06, 0.0),
             (0.65, c["hw"] + 0.06, c["H"] + 0.06, 0.0), (0.80, c["hw"] + 0.22, c["H"] + 0.18, 0.0)]
    rows += [(float(s), c["hw"] + 0.22, c["H"] + 0.18, 0.0) for s in np.arange(1.1, total + 0.6, 0.3)]
    bm = bmesh.new()
    rings = []
    for s, hw, h, rough in rows:
        base = origin + fwd * s + Vector((0, 0, floor_z(s, c) - 0.06 if s > 0 else -0.06))
        r = min(hw, h) * 0.5
        outline = [(-hw, 0.0), (hw, 0.0)]
        outline += [(hw, (h - r) * k / 7) for k in range(1, 7)]
        outline += [(hw - r + r * math.cos(t), h - r + r * math.sin(t)) for t in np.linspace(0, math.pi / 2, 7)]
        outline += [(-hw + r + r * math.cos(t), h - r + r * math.sin(t)) for t in np.linspace(math.pi / 2, math.pi, 7)]
        outline += [(-hw, (h - r) * k / 7) for k in range(6, 0, -1)]
        ring = []
        for x, y in outline:
            p = base + side * x + Vector((0, 0, y))
            if y > 0.0 and rough > 0.0:     # broken walls and roof, pushed outwards only
                out = (side * x + Vector((0, 0, max(y - h * 0.5, 0.0)))).normalized()
                p += out * max(chunks(p) + 0.2, 0.0) * rough
            ring.append(bm.verts.new(p))
        rings.append(ring)
    for a, b in zip(rings, rings[1:]):
        for i in range(len(a)):
            j = (i + 1) % len(a)
            bm.faces.new((a[i], a[j], b[j], b[i]))
    bm.faces.new(rings[0][::-1])
    bm.faces.new(rings[-1])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    me = bpy.data.meshes.new("cutter")
    bm.to_mesh(me)
    bm.free()
    ob = bpy.data.objects.new("cutter", me)
    bpy.context.scene.collection.objects.link(ob)
    return ob


def carve(ob, tool):
    before = np.ptp(prep.get_co(ob.data), axis=0)
    m = ob.modifiers.new("cut", "BOOLEAN")
    m.operation = "DIFFERENCE"
    m.object = tool
    m.solver = "MANIFOLD"
    me = bpy.data.meshes.new_from_object(ob.evaluated_get(bpy.context.evaluated_depsgraph_get()))
    ob.modifiers.clear()
    old, ob.data = ob.data, me
    bpy.data.meshes.remove(old)
    bpy.data.objects.remove(tool, do_unlink=True)
    if not len(ob.data.vertices) or np.any(np.ptp(prep.get_co(ob.data), axis=0) < before * 0.8):
        raise RuntimeError("the boolean cut destroyed the mesh")


def preview(ob, solid, c, P, d, z, out, name):
    sc = bpy.context.scene
    sc.render.engine = "BLENDER_WORKBENCH"
    sh = sc.display.shading
    sh.light, sh.color_type, sh.single_color, sh.show_cavity, sh.show_shadows = "STUDIO", "SINGLE", (0.55, 0.5, 0.45), True, True
    sc.view_settings.view_transform = "Standard"
    sc.render.resolution_x, sc.render.resolution_y = 800, 560
    bpy.ops.mesh.primitive_plane_add(size=200, location=(0, 0, z))
    ground = bpy.context.object
    cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam"))
    sc.collection.objects.link(cam)
    sc.camera = cam
    fwd, side = Vector((d[0], d[1], 0)), Vector((-d[1], d[0], 0))
    mouth = Vector((P[0], P[1], z + 1.0))
    top = max(v.co.z for v in ob.data.vertices)
    centre = Vector((0, 0, z + (top - z) * 0.4))

    def free(distance, turn, h):
        a = math.atan2(-d[1], -d[0]) + math.radians(turn)
        return Vector((P[0] + distance * math.cos(a), P[1] + distance * math.sin(a), z + h))

    def clear(pos):
        return not solid.inside(np.array(pos))

    def pick(distance, h):
        for turn in (0, 20, -20, 40, -40, 60, -60, 90, -90):
            if clear(free(distance, turn, h)):
                return free(distance, turn, h)
        return free(distance, 0, h + 8)
    views = {
        "far": (pick(24, 1.7), mouth, 35),
        "near": (pick(8, 1.7), mouth, 24),
        "atmouth": (free(2.6, 0, 1.4), mouth, 18),
        "side1": (centre + side * 40 + Vector((0, 0, 4)), centre, 40),
        "side2": (centre - side * 40 + Vector((0, 0, 4)), centre, 40),
        "top": (centre + Vector((0, 0, 70)), centre, 50),
    }
    for tag, (pos, look, lens) in views.items():
        cam.location = pos
        cam.data.lens = lens
        cam.rotation_euler = (look - pos).to_track_quat("-Z", "Y").to_euler()
        sc.render.filepath = os.path.join(out, f"{name}_{tag}.png")
        bpy.ops.render.render(write_still=True)
    bpy.data.objects.remove(ground, do_unlink=True)


def load_ridge(src, ridge, length):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.fbx(filepath=os.path.join(src, ridge, ridge + ".fbx"))
    ob = next(o for o in bpy.data.objects if o.type == "MESH")
    ob.data.transform(ob.matrix_world)
    ob.matrix_world.identity()
    co = prep.get_co(ob.data)
    lo, hi = co.min(axis=0), co.max(axis=0)
    s = length / max(hi[0] - lo[0], hi[1] - lo[1])
    co = (co - [(lo[0] + hi[0]) / 2, (lo[1] + hi[1]) / 2, lo[2]]) * s
    ob.data.vertices.foreach_set("co", co.astype(np.float32).ravel())
    ob.data.update()
    prep.decimate(ob, 700000)
    prep.seal(ob)
    prep.remesh(ob)          # a clean closed surface, the boolean needs it
    return ob


def smooth_cut(ob, c, P, d, z, length, iters=4):
    """Takes the saw teeth off the carved edges (they come from remeshing a sharp boolean)"""
    me = ob.data
    co = prep.get_co(me)
    rel = co[:, :2] - P
    s, l = rel @ d, rel @ np.array([-d[1], d[0]])
    near = (s > -length - 0.8) & (s < 1.2) & (np.abs(l) < niche_hw(c) + 1.0) & (co[:, 2] > z + 0.05) \
        & (co[:, 2] < z + niche_h(c) + 1.0)
    ev = np.empty(len(me.edges) * 2, dtype=np.int64)
    me.edges.foreach_get("vertices", ev)
    ev = ev.reshape(-1, 2)
    a = np.concatenate([ev[:, 0], ev[:, 1]])
    b = np.concatenate([ev[:, 1], ev[:, 0]])
    keep = near[a]
    a, b = a[keep], b[keep]
    deg = np.maximum(np.bincount(a, minlength=len(co)), 1)[:, None]
    for _ in range(iters):
        avg = np.stack([np.bincount(a, weights=co[b, k], minlength=len(co)) for k in range(3)], axis=1) / deg
        co[near] += 0.6 * (avg[near] - co[near])
    me.vertices.foreach_set("co", co.astype(np.float32).ravel())
    me.update()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("src")
    ap.add_argument("out")
    ap.add_argument("--only", default="")
    ap.add_argument("--pick", type=int, default=0)
    ap.add_argument("--preview", default="")
    args = ap.parse_args(sys.argv[sys.argv.index("--") + 1:])
    os.makedirs(args.out, exist_ok=True)
    for name, c in SIZES.items():
        if args.only and name not in args.only.split(","):
            continue
        best = None
        for ridge, size in c["ridges"]:
            prep.log(f"=== {name}: ridge {ridge} at {size:.0f} m ===")
            ranked = search(Solid(load_ridge(args.src, ridge, size)), c)
            if ranked and (best is None or ranked[0][0] > best[0][0]):
                best = (ranked[min(args.pick, len(ranked) - 1)], ridge, size)
        if best is None:
            raise RuntimeError(f"{name}: no hidden place for an entrance on any of its ridges")
        (score, vis, P, d, z, length, cv, roof, hidden), ridge, size = best
        ob = load_ridge(args.src, ridge, size)
        solid = Solid(ob)
        prep.log(f"  -> ridge {ridge}: mouth ({P[0]:.1f},{P[1]:.1f},{z}) heading {math.degrees(math.atan2(d[1], d[0])):.0f} deg,"
                 f" niche {length} m, seen from {vis * 100:.0f}%, cover {cv:.2f}, overhang {roof:.2f}, rib in front {hidden:.2f}")
        carve(ob, cutter(c, P, d, z, length))
        prep.remesh(ob)
        smooth_cut(ob, c, P, d, z, length)
        prep.decimate(ob, 700000)
        prep.seal(ob)
        if args.preview:
            os.makedirs(args.preview, exist_ok=True)
            preview(ob, solid, c, P, d, z, args.preview, name)
        folder = os.path.join(args.out, name)
        os.makedirs(folder, exist_ok=True)
        for o in bpy.data.objects:
            o.select_set(o is ob)
        ob.data.materials.clear()
        bpy.ops.export_scene.fbx(filepath=os.path.join(folder, f"{name}.fbx"), use_selection=True, object_types={"MESH"},
                                 apply_unit_scale=True, axis_forward="-Z", axis_up="Y", use_mesh_modifiers=False,
                                 mesh_smooth_type="FACE", add_leaf_bones=False, bake_anim=False)
        # the importer centres x/y on the bounding box, puts the lowest point at 0 and scales the long side to target_m
        co = prep.get_co(ob.data)
        lo, hi = co.min(axis=0), co.max(axis=0)
        shift = [(lo[0] + hi[0]) / 2, (lo[1] + hi[1]) / 2, lo[2]]
        info = dict(ridge=ridge, target_m=float(max(hi[0] - lo[0], hi[1] - lo[1])),
                    height_above_ground=float(hi[2] - z), mouth=[float(P[0] - shift[0]), float(P[1] - shift[1]),
                                                                 float(z - shift[2])],
                    heading=[float(d[0]), float(d[1])], niche=float(length), seen_share=float(vis))
        json.dump(info, open(os.path.join(args.out, name + ".json"), "w"), indent=1)
        prep.log(f"  {info}")


if __name__ == "__main__":
    main()

"""Cliff entries, second version (crawl entry as pilot, shape accepted by the user 2026-12-26, then walk and crouch): the mouth is one dug passage in the cliff's own rock instead of a funnel, a step and the kit's ring.
Same ridge, size and mouth point as prep_entry_cliffs.py found, so placed entries keep fitting; only the cut differs.

- from the open air to RIM (2 m in) the passage is rock: wide and uneven outside, narrowing gradually, slightly bent, no flat walls, no straight edges;
- at RIM an uneven rock rim, 4 to 10 cm outside the clear size of the kit ring, hides the front of the tunnel mesh, which starts just behind it
  (tunnelkit_build_cliff_entry.py, START);
- the relief is added after the remesh, only outwards, so the clear size of the crawl class is kept everywhere.

  blender -b --factory-startup --python-exit-code 1 -P prep_entry_cliff_dug.py -- <prepped ridges> <place.json> <out> [--size Walk|Crouch|Prone] [--preview DIR]
place.json: list of places, the first one is used (ridge, size, P, d, z, niche, vis). Writes <out>/<Size>/<Size>.fbx and <out>/<Size>.json (importer's frame)."""
import argparse, importlib.util, json, math, os, sys
import bmesh, bpy
import numpy as np
from mathutils import Matrix, Vector, noise
from mathutils.bvhtree import BVHTree

HERE = os.path.dirname(os.path.abspath(__file__))
_s = importlib.util.spec_from_file_location("prep_entry_cliffs", os.path.join(HERE, "prep_entry_cliffs.py"))
pe = importlib.util.module_from_spec(_s)
_s.loader.exec_module(pe)
prep = pe.prep

RIDGE, SIZE = "08", 20.0          # crawl entry, when place.json does not name them
RIM = 2.0            # m into the rock where the kit mesh takes over
MOUTH_HW, MOUTH_H = 0.26, 0.38      # how much wider (each side) and higher than the ring the passage is at the open end
RIM_OVER = 0.05      # smallest gap between the ring's clear size and the rim
LIP = 0.38           # how far the rim reaches over the tunnel mesh at most: its edge runs in and out, a rim in one plane looks like a door frame
ROOM_W, ROOM_H = 0.34, 0.50          # room for the tunnel mesh behind the rim, over the ring; less than its flared front and rock shows through its ceiling
BEND = 0.30          # sideways swing of the passage, gone at the rim
SEG = 48


def ease(t):
    t = min(max(t, 0.0), 1.0)
    return t * t * (3 - 2 * t)


class Dug:
    """the passage as a function: s metres into the rock -> centre, size, floor"""

    def __init__(self, c, P, d, z, length):
        self.c, self.length, self.z = c, length, z
        self.P = Vector((P[0], P[1], z))
        self.f = Vector((d[0], d[1], 0.0))
        self.r = Vector((-d[1], d[0], 0.0))
        self.s0 = -length - 0.3

    def size(self, s):
        k = 1.0 - ease((s - self.s0) / (RIM - self.s0))          # 1 outside, 0 at the rim
        return self.c["hw"] + RIM_OVER + MOUTH_HW * k, self.c["H"] + RIM_OVER + MOUTH_H * k

    def side(self, s):
        return BEND * math.sin(math.pi * min(max((RIM - s) / (RIM - self.s0), 0.0), 1.0)) if s < RIM else 0.0

    def floor(self, s):
        return (pe.floor_z(s, self.c) if s > 0 else 0.0) - 0.06

    def local(self, p):
        q = Vector(p) - self.P
        return q.dot(self.f), q.dot(self.r), q.z


def cutter(g):
    """dense rings of a rounded, uneven section up to the rim, then the room for the tunnel mesh"""
    c = g.c
    total = pe.LEAD + c["run"] + pe.TAIL
    bm = bmesh.new()
    rings = []
    rows = list(np.arange(g.s0, RIM + 0.001, 0.08)) + list(np.arange(RIM + 0.05, RIM + LIP + 0.13, 0.06)) + list(np.arange(RIM + 0.7, total + 0.6, 0.3))
    # the rim's edge: the same all round the seam, 0 to LIP behind RIM
    lip = [LIP * ease(0.5 + 1.1 * noise.noise(Vector((1.7 * math.cos(2 * math.pi * k / SEG) + 5.3 * c["H"], 1.7 * math.sin(2 * math.pi * k / SEG), 2.2)))) for k in range(SEG)]
    for s in rows:
        s = float(s)
        ring = []
        for k in range(SEG):
            rock = s <= RIM + 0.001 + lip[k]
            hw, h = g.size(min(s, RIM)) if rock else (c["hw"] + ROOM_W, c["H"] + ROOM_H)
            base = g.P + g.f * s + g.r * (g.side(s) if rock else 0.0) + Vector((0, 0, g.floor(s) - (0.0 if rock else 0.10)))
            a = 2 * math.pi * k / SEG
            ca, sa = math.cos(a), math.sin(a)
            n = 3.2 if rock else 5.0                 # rounded rectangle: it must contain the ring's clear size
            q = (abs(ca) ** n + abs(sa) ** n) ** (-1.0 / n)
            x, y = hw * q * ca, h * 0.5 + h * 0.5 * q * sa
            p = base + g.r * x + Vector((0, 0, y))
            if rock:
                far = ease((RIM - s) / 1.2)
                w = 0.5 + 0.5 * noise.noise(p * 0.9 + Vector((3.1, 7.7, 1.3)))          # broad bulges, different on every side
                v = 0.5 + 0.5 * noise.noise(p * 2.3)
                push = (0.015 + 0.07 * v * v) * (1 - far) + far * (0.42 * max(w - 0.35, 0.0) * 1.5 + 0.12 * v)
                out = g.r * ca + Vector((0, 0, max(sa, -0.15)))
                p += out * push
            ring.append(bm.verts.new(p))
        rings.append(ring)
    for a, b in zip(rings, rings[1:]):
        for i in range(SEG):
            j = (i + 1) % SEG
            bm.faces.new((a[i], a[j], b[j], b[i]))
    bm.faces.new(rings[0][::-1])
    bm.faces.new(rings[-1])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    bmesh.ops.triangulate(bm, faces=bm.faces[:])
    me = bpy.data.meshes.new("cutter")
    bm.to_mesh(me)
    bm.free()
    ob = bpy.data.objects.new("cutter", me)
    bpy.context.scene.collection.objects.link(ob)
    return ob


def relief(ob, g, tree):
    """tool marks and broken rock on the cut surface, only into the rock; nothing on the rim, less on the floor; the outer edge is rounded by smooth_near"""
    me = ob.data
    me.update()
    co = prep.get_co(me)
    vn = np.empty(len(co) * 3)
    me.vertices.foreach_get("normal", vn)
    vn = vn.reshape(-1, 3)
    rel = co - np.array(g.P)
    s = rel @ np.array(g.f)
    cand = np.nonzero((s > g.s0 - 0.5) & (s < RIM - 0.02) & (np.abs(rel @ np.array(g.r)) < 2.0 + g.c["hw"]) & (rel[:, 2] > -1.5) & (rel[:, 2] < 2.0 + g.c["H"]))[0]
    moved = 0
    for i in cand:
        p = Vector(co[i])
        if tree.find_nearest(p, 0.10)[0] is None:
            continue
        fade = ease((RIM - s[i]) / 0.5)
        up = max(vn[i][2], 0.0)
        r = max(pe.chunks(p * 1.6) + 0.15, 0.0) * 0.24 + max(0.5 + 0.5 * noise.fractal(p * 3.5, 0.7, 2.0, 4), 0.0) * 0.07
        co[i] -= vn[i] * r * fade * (1.0 - 0.75 * up)
        moved += 1
    me.vertices.foreach_set("co", co.astype(np.float32).ravel())
    me.update()
    return moved


def smooth_near(ob, g, tree, dist, iters):
    me = ob.data
    co = prep.get_co(me)
    rel = co - np.array(g.P)
    s = rel @ np.array(g.f)
    near = np.zeros(len(co), bool)
    for i in np.nonzero((s > g.s0 - 1.0) & (s < RIM + 0.3) & (np.abs(rel @ np.array(g.r)) < 2.4 + g.c["hw"]) & (rel[:, 2] > -1.5) & (rel[:, 2] < 2.2 + g.c["H"]))[0]:
        near[i] = tree.find_nearest(Vector(co[i]), dist)[0] is not None
    ev = np.empty(len(me.edges) * 2, dtype=np.int64)
    me.edges.foreach_get("vertices", ev)
    ev = ev.reshape(-1, 2)
    a, b = np.concatenate([ev[:, 0], ev[:, 1]]), np.concatenate([ev[:, 1], ev[:, 0]])
    keep = near[a]
    a, b = a[keep], b[keep]
    deg = np.maximum(np.bincount(a, minlength=len(co)), 1)[:, None]
    for _ in range(iters):
        avg = np.stack([np.bincount(a, weights=co[b, k], minlength=len(co)) for k in range(3)], axis=1) / deg
        co[near] += 0.6 * (avg[near] - co[near])
    me.vertices.foreach_set("co", co.astype(np.float32).ravel())
    me.update()


def grow(a, it):
    """voxels grown by it steps, alternating the 6- and 26-neighbourhood (roughly round)"""
    for k in range(it):
        b = a.copy()
        if k % 2:
            for ax in range(3):
                c = b.copy()
                lo, hi = [slice(None)] * 3, [slice(None)] * 3
                lo[ax], hi[ax] = slice(None, -1), slice(1, None)
                c[tuple(hi)] |= b[tuple(lo)]
                c[tuple(lo)] |= b[tuple(hi)]
                b = c
        else:
            for ax in range(3):
                lo, hi = [slice(None)] * 3, [slice(None)] * 3
                lo[ax], hi[ax] = slice(None, -1), slice(1, None)
                b[tuple(hi)] |= a[tuple(lo)]
                b[tuple(lo)] |= a[tuple(hi)]
        a = b
    return a


def euler(a):
    """bodies - through-holes + cavities of a set of voxels"""
    a = np.pad(a, 1)
    n = 0
    for dx in (0, 1):
        for dy in (0, 1):
            for dz in (0, 1):          # cells of the grid spanned along the axes where d = 0
                b = a
                for ax, d in enumerate((dx, dy, dz)):
                    if d:
                        lo, hi = [slice(None)] * 3, [slice(None)] * 3
                        lo[ax], hi[ax] = slice(None, -1), slice(1, None)
                        b = b[tuple(lo)] | b[tuple(hi)]
                n += (-1) ** (3 - dx - dy - dz) * int(b.sum())
    return n


def plug_holes(ob, keep, h, reach):
    """closes small tunnels right through thin rock (the ridge has several near its foot). Returns the number of plugs; keep: the passage's cutter, stays open"""
    old, prep.SPIKE_H = prep.SPIKE_H, h
    grid, lo = prep.voxelise(ob, prep.get_co(ob.data))
    prep.SPIKE_H = old
    n = int(round(reach / h))
    grid = np.pad(grid, n + 1)
    lo = np.array(lo) - (n + 1) * h
    added = ~grow(~grow(grid, n), n) & ~grid
    left = {tuple(i) for i in np.argwhere(added)}
    cubes, plugs = [], 0
    while left:
        st = [left.pop()]
        comp = []
        while st:
            v = st.pop()
            comp.append(v)
            for a in (-1, 0, 1):
                for b in (-1, 0, 1):
                    for c in (-1, 0, 1):
                        w = (v[0] + a, v[1] + b, v[2] + c)
                        if w in left:
                            left.remove(w)
                            st.append(w)
        q = np.array(comp)
        a, b = np.maximum(q.min(0) - 2, 0), q.max(0) + 3
        part = grid[a[0]:b[0], a[1]:b[1], a[2]:b[2]]
        full = part.copy()
        full[tuple((q - a).T)] = True
        if euler(full) <= euler(part):
            continue
        pts = lo + (q + 0.5) * h
        if any(keep.find_nearest(Vector(p), 3.0)[0] is not None and (Vector(p) - keep.find_nearest(Vector(p))[0]).dot(keep.find_nearest(Vector(p))[1]) < h for p in pts[::7]):
            continue                       # part of the passage
        plugs += 1
        cubes += list(pts)
        prep.log("  plug at %s, %d voxels of %.2f m" % (np.round(pts.mean(0), 1), len(q), h))
    if cubes:
        bm = bmesh.new()
        bm.from_mesh(ob.data)
        for p in cubes:
            bmesh.ops.create_cube(bm, size=h * 1.5, matrix=Matrix.Translation(Vector(p)))
        bm.to_mesh(ob.data)
        bm.free()
        prep.remesh(ob)
        t = BVHTree.FromPolygons([Vector(p) + Vector(o) * h * 0.75 for p in cubes for o in ((-1, -1, 0), (1, -1, 0), (0, 1, 0))], [(3 * i, 3 * i + 1, 3 * i + 2) for i in range(len(cubes))])
        soften(ob, t, 3 * h, 5)
    return plugs


def soften(ob, tree, dist, iters):
    me = ob.data
    co = prep.get_co(me)
    near = np.array([tree.find_nearest(Vector(p), dist)[0] is not None for p in co])
    ev = np.empty(len(me.edges) * 2, dtype=np.int64)
    me.edges.foreach_get("vertices", ev)
    ev = ev.reshape(-1, 2)
    a, b = np.concatenate([ev[:, 0], ev[:, 1]]), np.concatenate([ev[:, 1], ev[:, 0]])
    k = near[a]
    a, b = a[k], b[k]
    deg = np.maximum(np.bincount(a, minlength=len(co)), 1)[:, None]
    for _ in range(iters):
        avg = np.stack([np.bincount(a, weights=co[b, j], minlength=len(co)) for j in range(3)], axis=1) / deg
        co[near] += 0.6 * (avg[near] - co[near])
    me.vertices.foreach_set("co", co.astype(np.float32).ravel())
    me.update()


def stuff_holes(ob, keep, widest=0.45, sample=200000):
    """the small holes plug_holes misses: from the surface straight across the air; closed all round there but open to both sides = a hole through thin rock.
    Balls of rock go in. keep: the passage's cutter, stays open"""
    t = BVHTree.FromObject(ob, bpy.context.evaluated_depsgraph_get())
    co, no = prep.get_co(ob.data), np.array([v.normal for v in ob.data.vertices])
    idx = np.random.default_rng(1).permutation(len(co))[:sample]
    ring = [(math.cos(j * math.pi / 6), math.sin(j * math.pi / 6)) for j in range(12)]
    balls = []
    for i in idx:
        p, n = Vector(co[i]), Vector(no[i])
        h = t.ray_cast(p + n * 0.004, n, widest)
        if h[0] is None or h[3] < 0.004:
            continue
        r = h[3] / 2
        c = p + n * r
        near = keep.find_nearest(c, 1.0)
        if near[0] is not None:
            continue
        a = n.orthogonal().normalized()
        b = n.cross(a)
        for x, y in ring[:6]:
            ax = a * x + b * y
            s = n.cross(ax)
            if t.ray_cast(c, ax, 2.0)[0] is None and t.ray_cast(c, -ax, 2.0)[0] is None and all(t.ray_cast(c, n * u + s * v, 1.2)[0] is not None for u, v in ring):
                balls.append((c, max(t.ray_cast(c, n * u + s * v, 1.2)[3] for u, v in ring[::3])))
                break
    if not balls:
        return 0
    bm = bmesh.new()
    bm.from_mesh(ob.data)
    for c, r in balls:
        bmesh.ops.create_icosphere(bm, subdivisions=2, radius=min(r, widest) + 0.06, matrix=Matrix.Translation(c))
    bm.to_mesh(ob.data)
    bm.free()
    prep.remesh(ob)
    q = BVHTree.FromPolygons([c + Vector(o) * 0.02 for c, r in balls for o in ((-1, -1, 0), (1, -1, 0), (0, 1, 0))], [(3 * i, 3 * i + 1, 3 * i + 2) for i in range(len(balls))])
    soften(ob, q, 0.35, 4)
    prep.log("  stuffed %d balls at %s" % (len(balls), sorted({tuple(round(x) for x in c) for c, r in balls})))
    return len(balls)


def through_holes(ob):
    """tunnels through the closed mesh; 1 is right: the passage, in at the mouth, out at the base"""
    me = ob.data
    ev = np.empty(len(me.edges) * 2, dtype=np.int64)
    me.edges.foreach_get("vertices", ev)
    ev = ev.reshape(-1, 2)
    p = np.arange(len(me.vertices))
    while True:
        q = p.copy()
        np.minimum.at(q, ev[:, 0], p[ev[:, 1]])
        np.minimum.at(q, ev[:, 1], p[ev[:, 0]])
        q = q[q]
        if np.array_equal(q, p):
            break
        p = q
    return len(np.unique(p)) - (len(me.vertices) - len(me.edges) + len(me.polygons)) // 2


def clearance(ob, g):
    """smallest width and height along the rock part, measured on the finished mesh; the ring needs 2 hw x H"""
    t = BVHTree.FromObject(ob, bpy.context.evaluated_depsgraph_get())
    w = h = 9.0
    for s in np.arange(0.0, RIM + 0.1, 0.05):
        s = float(s)
        c0 = g.P + g.f * s + g.r * g.side(s) + Vector((0, 0, g.floor(s) + g.c["H"] * 0.5))
        for dx in (-0.35, 0.0, 0.35):
            p = c0 + g.r * dx
            u, dn = t.ray_cast(p, Vector((0, 0, 1)), 9)[3], t.ray_cast(p, Vector((0, 0, -1)), 9)[3]
            h = min(h, (u or 9) + (dn or 9))
        for dz in (-0.25, 0.0, 0.25):
            p = c0 + Vector((0, 0, dz))
            l, r = t.ray_cast(p, g.r, 9)[3], t.ray_cast(p, -g.r, 9)[3]
            w = min(w, (l or 9) + (r or 9))
    return w, h


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("src"), ap.add_argument("place"), ap.add_argument("out"), ap.add_argument("--preview", default=""), ap.add_argument("--size", default="Prone", choices=list(pe.SIZES))
    a = ap.parse_args(sys.argv[sys.argv.index("--") + 1:])
    pl = json.load(open(a.place))[0]
    c, P, d, z = pe.SIZES[a.size], np.array(pl["P"]), np.array(pl["d"]), pl["z"]
    ob = pe.load_ridge(a.src, pl.get("ridge", RIDGE), pl.get("size", SIZE))
    solid = pe.Solid(ob)
    g = Dug(c, P, d, z, pl["niche"])
    tool = cutter(g)
    tree = BVHTree.FromObject(tool, bpy.context.evaluated_depsgraph_get())
    pe.carve(ob, tool)
    prep.remesh(ob)
    smooth_near(ob, g, tree, 0.12, 3)
    prep.log("  relief on %d points" % relief(ob, g, tree))
    prep.remesh(ob)                       # the relief folds the rock into itself in places; folds bake as black spots
    smooth_near(ob, g, tree, 0.30, 1)
    for h, reach in ((0.10, 0.4), (0.06, 0.3), (0.10, 0.8)):
        n = through_holes(ob)
        prep.log("  through-holes: %d (1 is the passage)" % n)
        if n <= 1:
            break
        plug_holes(ob, tree, h, reach)
    for _ in range(4):
        if through_holes(ob) <= 1 or not stuff_holes(ob, tree):
            break
    prep.log("DUG through-holes left %d" % through_holes(ob))
    prep.decimate(ob, 700000)
    prep.seal(ob)
    w, h = clearance(ob, g)
    prep.log("DUG clear width %.2f (needs %.2f), height %.2f (needs %.2f)" % (w, 2 * c["hw"], h, c["H"]))
    if a.preview:
        os.makedirs(a.preview, exist_ok=True)
        pe.preview(ob, solid, c, P, d, z, a.preview, "Dug" if a.size == "Prone" else "Dug" + a.size)
    folder = os.path.join(a.out, a.size)
    os.makedirs(folder, exist_ok=True)
    for o in bpy.data.objects:
        o.select_set(o is ob)
    ob.data.materials.clear()
    bpy.ops.export_scene.fbx(filepath=os.path.join(folder, a.size + ".fbx"), use_selection=True, object_types={"MESH"}, apply_unit_scale=True, axis_forward="-Z", axis_up="Y",
                             use_mesh_modifiers=False, mesh_smooth_type="FACE", add_leaf_bones=False, bake_anim=False)
    co = prep.get_co(ob.data)
    lo, hi = co.min(axis=0), co.max(axis=0)
    shift = np.array([(lo[0] + hi[0]) / 2, (lo[1] + hi[1]) / 2, lo[2]])
    at = lambda s: [float(x) for x in np.array(g.P + g.f * s + Vector((0, 0, g.floor(s) + c["H"] / 2))) - shift]
    json.dump(dict(ridge=pl.get("ridge", RIDGE), target_m=float(max(hi[0] - lo[0], hi[1] - lo[1])), height_above_ground=float(hi[2] - z), mouth=[float(P[0] - shift[0]), float(P[1] - shift[1]), float(z - shift[2])],
                   heading=[float(d[0]), float(d[1])], niche=float(pl["niche"]), seen_share=float(pl["vis"]), start=RIM + 0.05,
                   protect=[dict(a=at(g.s0), b=at(pe.LEAD + c["run"]), r=0.9 + c["hw"])]), open(os.path.join(a.out, a.size + ".json"), "w"), indent=1)


if __name__ == "__main__":
    main()

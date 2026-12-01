"""Probe volumes, placed by how far daylight has to travel to reach a surface.

    blender --background --factory-startup --python lighting.py

Reads _scratch/game.blend, writes volumes.json.

Whatever lies in a volume gets the dim cave probe; whatever lies in none gets the
open sky, also deep inside the rock (which looks like haze). So:
  LIT   surfaces within NEAR metres of daylight, measured through the air: no volume.
  DARK  surfaces further than FAR metres from daylight: fully inside a volume.
  in between: the Lerp fade of the volumes.
Boxes are grown as large as these rules allow, reaching freely into solid rock.
"""
import bpy, json, math, os
import numpy as np
import openvdb as vdb

HERE = os.path.dirname(os.path.abspath(__file__))


def load(name):
    path = os.path.join(HERE, name)
    ns = {"__file__": path, "__name__": "x"}
    exec(compile(open(path, encoding="utf-8").read(), path, "exec"), ns)
    return ns


PLAN, G = load("tunnel_plan.py"), load("build_game.py")
NODES, EDGES = PLAN["NODES"], PLAN["EDGES"]
CUTS, SECTIONS, PIVOT = G["CUTS"], G["SECTIONS"], np.array(G["PIVOT"], np.float64)

VS = 0.3                 # daylight grid
SOURCE = 0.14            # share of upward directions that must reach the sky to count as daylight
NEAR, FAR = 1.2, 3.2     # metres of air from daylight: lit below NEAR, dark above FAR
LERPS = (1.5, 0.8, 0.0)  # fade distances a volume may use (m)
LIT_LIMIT = 0.25         # weight a daylit surface may receive
FULL = 0.85              # weight that counts as dark
MAX_VOLUMES = 38         # per model; Workbench warned at 43
STEP = 0.4
SEEDS = 10
# exposure of a volume by how far (m of air) the surfaces it darkens are from daylight
EV_BY_DEPTH = ((3.0, -0.5), (5.0, -1.0), (8.0, -1.5), (1e9, -2.5))   # finer steps so the first metres darken too (user: make the entrance darker)


def volume_ev(surface, box):
    near = np.nonzero(np.linalg.norm(surface.p - box[0], axis=1) < 18)[0]
    mine = near[(weight(surface.p[near], box) >= FULL) & surface.dark[near]]
    depth = float(np.median(surface.d[mine])) if len(mine) else 0.0
    return next(ev for limit, ev in EV_BY_DEPTH if depth < limit)


# ------------------------------------------------------------------ daylight field
def solid_grid():
    me = bpy.data.objects["walk_collider"].data
    co = np.empty(len(me.vertices) * 3, np.float32)
    me.vertices.foreach_get("co", co)
    me.calc_loop_triangles()
    tr = np.empty(len(me.loop_triangles) * 3, np.int32)
    me.loop_triangles.foreach_get("vertices", tr)
    grid = vdb.FloatGrid.createLevelSetFromPolygons(
        co.reshape(-1, 3).astype(np.float64), triangles=tr.reshape(-1, 3).astype(np.uint32),
        transform=vdb.createLinearTransform(voxelSize=VS), halfWidth=3)
    origin = np.floor(np.array([-58, -23, -3.6]) / VS).astype(int)
    shape = tuple(np.ceil(np.array([116, 46, 29]) / VS).astype(int))
    f = np.empty(shape, np.float32)
    grid.copyToArray(f, ijk=tuple(int(v) for v in origin))
    return f < 0, origin


def sky_share(solid, want_up=False):
    """For every air cell the share of 17 upward / level grid directions that leave the grid.
    want_up: also return the share of the 9 upward directions alone (is the cell open to the sky above?)."""
    air = ~solid
    total = np.zeros(solid.shape, np.float32)
    up = np.zeros(solid.shape, np.float32)
    dirs = [(i, j, k) for i in (-1, 0, 1) for j in (-1, 0, 1) for k in (0, 1) if (i, j, k) != (0, 0, 0)]
    weights = [2.0 if d[2] else 1.0 for d in dirs]
    for d, w in zip(dirs, weights):
        axis = 2 if d[2] else (0 if d[0] else 1)
        rest = [a for a in range(3) if a != axis]
        reach = air.copy()
        n = solid.shape[axis]
        order = range(n - 2, -1, -1) if d[axis] > 0 else range(1, n)
        for i in order:
            src = [slice(None)] * 3
            src[axis] = i + d[axis]
            ahead = reach[tuple(src)]
            for r_i, a in enumerate(rest):          # shift sideways along the other components
                if d[a]:
                    ahead = np.roll(ahead, -d[a], r_i)
                    edge = [slice(None)] * 2
                    edge[r_i] = -1 if d[a] > 0 else 0
                    ahead[tuple(edge)] = True
            dst = [slice(None)] * 3
            dst[axis] = i
            reach[tuple(dst)] &= ahead
        total += reach * w
        if d[2]:
            up += reach * w
    if want_up:
        return total / sum(weights), up / sum(w for d, w in zip(dirs, weights) if d[2])
    return total / sum(weights)


def daylight_distance(solid, share):
    """Metres of air to the nearest daylit cell."""
    air = ~solid
    dist = np.full(solid.shape, 99.0, np.float32)
    front = air & (share > SOURCE)
    dist[front] = 0
    reached = front.copy()
    for step in range(1, int(70 / VS)):          # stops early once nothing is left
        grow_ = np.zeros_like(front)
        for ax in range(3):
            grow_ |= np.roll(front, 1, ax) | np.roll(front, -1, ax)
        if step % 2 == 0:                          # diagonal neighbours every other step: rounder distances
            for ax in range(3):
                for bx in range(ax + 1, 3):
                    for a in (1, -1):
                        for b in (1, -1):
                            grow_ |= np.roll(np.roll(front, a, ax), b, bx)
        front = grow_ & air & ~reached
        if not front.any():
            break
        dist[front] = step * VS
        reached |= front
    return dist


class Surface:
    def __init__(self):
        bpy.ops.wm.open_mainfile(filepath=os.path.join(HERE, "_scratch", "game.blend"))
        points, normals, edges, tris = [], [], [], []
        count = 0
        for o in bpy.data.objects:
            if not o.name.startswith("P_"):
                continue
            me = o.data
            me.calc_loop_triangles()
            tris.append(np.array([t.vertices[:] for t in me.loop_triangles], np.int64).reshape(-1, 3) + count)
            co = np.empty(len(me.vertices) * 3, np.float32)
            me.vertices.foreach_get("co", co)
            no = np.empty(len(me.vertices) * 3, np.float32)
            me.attributes["src_no"].data.foreach_get("vector", no)
            ev = np.empty(len(me.edges) * 2, np.int32)
            me.edges.foreach_get("vertices", ev)
            points.append(co.reshape(-1, 3) + PIVOT)
            normals.append(no.reshape(-1, 3))
            edges.append(ev.reshape(-1, 2) + count)
            count += len(me.vertices)
        self.p = np.concatenate(points).astype(np.float64)
        self.n = np.concatenate(normals).astype(np.float64)
        self.n /= np.maximum(np.linalg.norm(self.n, axis=1, keepdims=True), 1e-9)
        self.edges = np.concatenate(edges)

        solid, origin = solid_grid()
        share, up = sky_share(solid, want_up=True)
        dist = daylight_distance(solid, share)
        # a surface takes the distance of the air just in front of it
        best = np.full(len(self.p), 99.0)
        open_above = np.zeros(len(self.p))
        for ahead in (0.3, 0.55, 0.85):
            i = np.clip(np.round((self.p + self.n * ahead) / VS).astype(int) - origin, 0, np.array(solid.shape) - 1)
            best = np.minimum(best, dist[i[:, 0], i[:, 1], i[:, 2]])
            open_above = np.maximum(open_above, up[i[:, 0], i[:, 1], i[:, 2]])
        self.d = best
        self.up = open_above       # share of the upward directions that reach the sky from the air in front
        self.lit = best < NEAR
        self.dark = (best > FAR) & (best < 90) & (self.p[:, 2] > -0.5)   # 99 = sealed cavity, never seen
        self.lit |= self.p[:, 2] <= -0.5           # the footing below ground
        print("surface vertices", len(self.p), "daylit", int(self.lit.sum()), "dark", int(self.dark.sum()),
              "between", int((~self.lit & ~self.dark).sum()), "unreached", int((best >= 90).sum()), flush=True)
        self.tri = np.concatenate(tris)
        self._samples()

    def _samples(self, per_area=0.1, most=12):
        """Points inside the triangles too: a volume box can cut through a large triangle whose corners all lie outside.
        sp = positions, sd = daylight distance interpolated from the corners."""
        a, b, c = (self.p[self.tri[:, k]] for k in range(3))
        area = 0.5 * np.linalg.norm(np.cross(b - a, c - a), axis=1)
        rng = np.random.default_rng(5)
        fixed = np.array([[1 / 3, 1 / 3, 1 / 3], [0.5, 0.5, 0], [0, 0.5, 0.5], [0.5, 0, 0.5]])
        corner_p = np.stack([a, b, c], 1)                                  # (T, 3, 3)
        corner_d = self.d[self.tri]                                        # (T, 3)
        sp = [np.einsum("kj,tjc->tkc", fixed, corner_p).reshape(-1, 3)]
        sd = [(fixed @ corner_d.T).T.reshape(-1)]
        extra = np.clip(np.floor(area / per_area) - 4, 0, most).astype(int)
        for j in range(most):
            idx = np.nonzero(extra > j)[0]
            if not len(idx):
                break
            u = rng.random((len(idx), 2))
            flip = u.sum(1) > 1
            u[flip] = 1 - u[flip]
            w = np.stack([1 - u.sum(1), u[:, 0], u[:, 1]], 1)               # (n, 3)
            sp.append(np.einsum("nj,njc->nc", w, corner_p[idx]))
            sd.append((w * corner_d[idx]).sum(1))
        self.sp, self.sd = np.concatenate(sp), np.concatenate(sd)
        print("surface samples inside triangles:", len(self.sp), flush=True)


def weight(points, box):
    centre, axes, lo, hi, lerp = box
    q = (points - centre) @ axes.T
    depth = np.minimum(q - lo, hi - q).min(axis=1)
    if lerp <= 0:
        return (depth > 0).astype(np.float32)
    return np.clip(depth / lerp, 0, 1)


# ------------------------------------------------------------------ growing boxes
def orientation(seed):
    """Boxes run along the nearest passage; stairs tilt with their slope."""
    best, pick = 1e9, None
    for a, b, kind, width, height in EDGES:
        pa, pb = np.array(NODES[a][0]) + [0, 0, 1.2], np.array(NODES[b][0]) + [0, 0, 1.2]
        t = np.clip((seed - pa) @ (pb - pa) / ((pb - pa) @ (pb - pa)), 0, 1)
        d = np.linalg.norm(seed - (pa + (pb - pa) * t))
        if d < best:
            best, pick = d, (pa, pb, kind)
    pa, pb, kind = pick
    along = pb - pa
    if kind != "stairs":
        along = along * [1, 1, 0]
    along /= np.linalg.norm(along)
    side = np.array([-along[1], along[0], 0.0])
    side /= np.linalg.norm(side)
    return np.stack([along, side, np.cross(along, side)])


def grow(surface, ids, seed, axes, lerp, limit=(9.0, 6.0, 5.5)):
    """Largest box around seed that keeps daylit surfaces (nearly) unshaded (limit: largest half size per axis)."""
    q = (surface.p[ids] - seed) @ axes.T
    lit = surface.lit[ids]
    half = lerp + 0.35
    lo = np.array([-half, -half, -half])
    hi = np.array([half, half, half])
    q_lit = q[lit]
    between = q[~lit & ~surface.dark[ids]]

    def bad(lo, hi):
        depth = np.minimum(q_lit - lo, hi - q_lit).min(axis=1)
        if lerp <= 0:
            # a hard face must not cross daylight, nor run through the half light
            return int((depth > 0).sum()) + int((np.minimum(between - lo, hi - between).min(axis=1) > -0.25).sum()) // 4
        return int((depth / lerp > LIT_LIMIT).sum())

    if bad(lo, hi) > 2:
        return None
    limit = np.array(limit)
    open_faces = [(axis, side) for axis in (0, 1, 2) for side in (0, 1)]
    while open_faces:
        for face in list(open_faces):
            axis, side = face
            new_lo, new_hi = lo.copy(), hi.copy()
            (new_hi if side else new_lo)[axis] += STEP if side else -STEP
            if max(new_hi[axis], -new_lo[axis]) > limit[axis] or bad(new_lo, new_hi) > 2:
                open_faces.remove(face)
                continue
            lo, hi = new_lo, new_hi
    return (seed, axes, lo, hi, lerp)


def choose(surface):
    rng = np.random.default_rng(3)
    dark_ids = np.nonzero(surface.dark)[0]
    todo = surface.dark.copy()
    dead = np.zeros(len(surface.p), bool)
    cells = {}
    for i, key in enumerate(map(tuple, np.floor(surface.p / 4.0).astype(int))):
        cells.setdefault(key, []).append(i)

    def around(point):
        c = np.floor(point / 4.0).astype(int)
        ids = []
        for x in range(c[0] - 3, c[0] + 4):
            for y in range(c[1] - 2, c[1] + 3):
                for z in range(c[2] - 2, c[2] + 3):
                    ids += cells.get((x, y, z), [])
        return np.array(ids)

    boxes = []
    used = {letter: 0 for letter in SECTIONS}
    edges_x = [-1e9, *CUTS, 1e9]

    def sections_of(box):
        centre, axes, lo, hi, _ = box
        corners = np.array([[x, y, z] for x in (lo[0], hi[0]) for y in (lo[1], hi[1]) for z in (lo[2], hi[2])]) @ axes + centre
        return [SECTIONS[k] for k in range(len(SECTIONS))
                if corners[:, 0].max() > edges_x[k] and corners[:, 0].min() < edges_x[k + 1]]

    while True:
        open_ids = np.nonzero(todo & ~dead)[0]
        full = [l for l in SECTIONS if used[l] >= MAX_VOLUMES]
        if full:
            k = np.searchsorted(CUTS, surface.p[open_ids, 0])
            open_ids = open_ids[~np.isin(np.array(list(SECTIONS))[k], full)]
        if len(open_ids) < 12:
            break
        best = None
        for s in rng.choice(open_ids, min(SEEDS, len(open_ids)), replace=False):
            point = surface.p[s] + surface.n[s] * 0.9        # the middle of the passage, not the wall
            ids = around(point)
            axes = orientation(point)
            for lerp in LERPS:
                box = grow(surface, ids, point, axes, lerp)
                if box is None or any(used[l] >= MAX_VOLUMES for l in sections_of(box)):
                    continue
                full_here = weight(surface.p[ids], box) >= FULL
                gain = int((full_here & todo[ids]).sum())
                if best is None or gain > best[0]:
                    best = (gain, box, ids[full_here])
        if best is None or best[0] < 8:
            dead[rng.choice(open_ids, min(SEEDS * 4, len(open_ids)), replace=False)] = True
            continue
        _, box, done = best
        boxes.append(box)
        todo[done] = False
        for l in sections_of(box):
            used[l] += 1
        if len(boxes) % 20 == 0:
            print("  ", len(boxes), "volumes,", round(float(1 - todo[dark_ids].mean()), 3), "of the dark surface covered", flush=True)
    return boxes, sections_of


def report(surface, boxes):
    w = np.zeros(len(surface.p), np.float32)
    for box in boxes:
        near = np.nonzero(np.linalg.norm(surface.p - box[0], axis=1) < 18)[0]
        w[near] = np.maximum(w[near], weight(surface.p[near], box))
    a, b = surface.edges[:, 0], surface.edges[:, 1]
    length = np.linalg.norm(surface.p[a] - surface.p[b], axis=1)
    jump = np.abs(w[a] - w[b])
    hard = (jump > 0.5) & (jump / np.maximum(length, 0.05) > 1.5)
    stats = {
        "volumes": len(boxes),
        "dark_surface_fully_dark": round(float((w[surface.dark] >= FULL).mean()), 3),
        "dark_surface_still_open_sky": round(float((w[surface.dark] < 0.4).mean()), 3),
        "daylit_surface_shaded": round(float((w[surface.lit] > 0.4).mean()), 4),
        "hard_edge_metres": round(float(length[hard].sum() / 2), 1),
    }
    return stats, w


def main():
    surface = Surface()
    boxes, sections_of = choose(surface)
    stats, w = report(surface, boxes)
    print("final", stats, flush=True)
    result = {"stats": stats, "sections": {}}
    edges_x = [-1e9, *CUTS, 1e9]
    evs = {id(b): volume_ev(surface, b) for b in boxes}
    print("volumes by EV", {v: list(evs.values()).count(v) for v in sorted(set(evs.values()))}, flush=True)
    for k, letter in enumerate(SECTIONS):
        mine = [b for b in boxes if letter in sections_of(b)]
        out = []
        for box in mine:
            centre, axes, lo, hi, lerp = box
            middle = centre + ((lo + hi) / 2) @ axes
            out.append({"center": (middle - PIVOT).round(4).tolist(), "axes": axes.round(6).tolist(),
                        "size": (hi - lo).round(4).tolist(), "lerp": int(round(lerp * 100)), "ev": evs[id(box)], "far_ev": 0})
        # the probe sits in the biggest volume of the section
        home = [b for b in out if edges_x[k] <= b["center"][0] + PIVOT[0] < edges_x[k + 1]] or out
        probe = max(home, key=lambda b: np.prod(b["size"]))["center"]
        result["sections"][letter] = {"probe": probe, "boxes": out}
        print(letter, len(out), "volumes, lerp",
              {v: sum(b["lerp"] == v for b in out) for v in sorted({b["lerp"] for b in out})})
    json.dump(result, open(os.path.join(HERE, "volumes.json"), "w"), indent=1)


if __name__ == "__main__":
    main()

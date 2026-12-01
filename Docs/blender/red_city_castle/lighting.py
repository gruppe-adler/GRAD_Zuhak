"""Probe volumes (BOXVOL) for everything the sky cannot see into.

    blender --background --factory-startup --python lighting.py

Reads _scratch/game.blend (needs build_game.py -- mesh), writes volumes.json.
A box follows each tunnel, stair and hall. It is only kept where its middle is
enclosed and it holds no surface that sees the sky: whatever lies inside a
volume gets the indoor probe, also when looked at from outside.
Open-topped rooms therefore get no volume.
"""
import bpy, json, math, os
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree

HERE = os.path.dirname(os.path.abspath(__file__))


def load(name):
    path = os.path.join(HERE, name)
    ns = {"__file__": path, "__name__": "x"}
    exec(compile(open(path).read(), path, "exec"), ns)
    return ns


PLAN, G = load("tunnel_plan.py"), load("build_game.py")
NODES, EDGES, HALLS = PLAN["NODES"], PLAN["EDGES"], PLAN["HALLS"]
CUTS, SECTIONS, PIVOT = G["CUTS"], G["SECTIONS"], np.array(G["PIVOT"], np.float64)

PIECE = 0.75            # length of the test pieces along a passage
MARGINS = (1.0, 0.6, 0.35, 0.15)   # reach into the rock around a passage, widest that fits
MARGIN = 0.45           # reach of the hall boxes
CENTRE_OPEN = 0.10      # share of the sphere a passage middle may see of the sky
SURFACE_OPEN = 0.25     # share of its hemisphere above which a surface counts as outdoor
TOLERATE = 4            # outdoor vertices a piece may clip
# Entrances. Lerp (cm in the xob settings) blends from every face of a volume inwards, so an
# entrance volume is roomy: ENTRY_LERP metres of margin around the passage and twice that along it.
ENTRY_LERPS = (2.0, 1.5, 1.0)   # metres from daylight to full darkness, longest that fits
ENTRY_OPEN_LIMIT = 0.05         # share of an entrance volume allowed to be open wall shaded over half
ENTRY_EV = 0            # base exposure of the entrance volumes
ENTRY_FAR_EV = 0        # extra exposure when seen from far away
ENTRY_START_OPEN = 0.06 # the gradient starts where the passage middle sees less sky than this
ZONE = []               # points that no hard (Lerp 0) volume may contain
MAX_VOLUMES = 38        # per model; Workbench warns "Suspicious number of probe volumes" above this


def sphere(n):
    i = np.arange(n) + 0.5
    z = 1 - 2 * i / n
    a = i * math.pi * (3 - math.sqrt(5))
    r = np.sqrt(1 - z * z)
    return np.stack([r * np.cos(a), r * np.sin(a), z], 1)


DIRS = [Vector(d) for d in sphere(96)]


class Scene:
    def __init__(self):
        bpy.ops.wm.open_mainfile(filepath=os.path.join(HERE, "_scratch", "game.blend"))
        self.bvh = BVHTree.FromObject(bpy.data.objects["walk_collider"], bpy.context.evaluated_depsgraph_get())
        points, normals, carved = [], [], []
        for o in bpy.data.objects:
            if not o.name.startswith("P_"):
                continue
            me = o.data
            co = np.empty(len(me.vertices) * 3, np.float32)
            me.vertices.foreach_get("co", co)
            no = np.empty(len(me.vertices) * 3, np.float32)
            me.attributes["src_no"].data.foreach_get("vector", no)
            points.append(co.reshape(-1, 3) + PIVOT)
            carved.append(np.full(len(me.vertices), o.name.endswith("_Cave")))
            normals.append(no.reshape(-1, 3))
        self.p = np.concatenate(points).astype(np.float64)
        self.n = np.concatenate(normals).astype(np.float64)
        self.carved = np.concatenate(carved)
        self.exposure = np.full(len(self.p), -1.0)
        self.cells = {}
        for i, key in enumerate(map(tuple, np.floor(self.p / 3.0).astype(int))):
            self.cells.setdefault(key, []).append(i)

    def open_share(self, point, normal=None):
        seen = total = 0
        origin = Vector(point)
        for d in DIRS:
            if normal is not None and d.dot(normal) < 0.15:
                continue
            total += 1
            seen += self.bvh.ray_cast(origin, d, 200.0)[0] is None
        return seen / max(total, 1)

    def surface_open(self, i):
        if self.exposure[i] < 0:
            n = Vector(self.n[i]).normalized()
            self.exposure[i] = self.open_share(Vector(self.p[i]) + n * 0.12, n)
        return self.exposure[i]

    def inside(self, box):
        c, axes, half = box
        reach = np.abs(axes.T) @ half
        lo, hi = np.floor((c - reach) / 3.0).astype(int), np.floor((c + reach) / 3.0).astype(int)
        ids = []
        for x in range(lo[0], hi[0] + 1):
            for y in range(lo[1], hi[1] + 1):
                for z in range(lo[2], hi[2] + 1):
                    ids += self.cells.get((x, y, z), [])
        if not ids:
            return np.empty(0, int)
        ids = np.array(ids)
        local = (self.p[ids] - c) @ axes.T
        return ids[np.all(np.abs(local) <= half, 1)]

    def outdoor_count(self, box, stop=TOLERATE):
        count = 0
        for i in self.inside(box):
            if self.surface_open(i) > SURFACE_OPEN:
                count += 1
                if count > stop:
                    break
        return count


def oriented(start, end, width, low, high):
    """Box whose long axis runs from floor point to floor point (axes as rows)."""
    d = end - start
    length = np.linalg.norm(d)
    along = d / length
    side = np.array([-along[1], along[0], 0.0])
    side /= np.linalg.norm(side)
    up = np.cross(along, side)
    pitch_cos = math.hypot(along[0], along[1])
    mid = (start + end) / 2 + np.array([0, 0, (low + high) / 2])
    return mid, np.stack([along, side, up]), np.array([length / 2, width / 2, (high - low) / 2 * pitch_cos])


def blocked(box):
    """True if a hard volume would cut into an entrance gradient."""
    if not ZONE:
        return False
    c, axes, half = box
    return bool(np.any(np.all(np.abs((ZONE[0] - c) @ axes.T) <= half, 1)))


def entry_weight(box, points, lerp):
    """Assumed blend of an entrance volume: depth below the nearest face over the Lerp distance."""
    c, axes, half = box
    depth = np.min(half - np.abs((points - c) @ axes.T), axis=1)
    return np.clip(depth / lerp, 0, 1)


def shaded_open_share(scene, box, lerp):
    """How much of what lies in the volume is open wall that gets more than half darkened."""
    ids = scene.inside(box)
    if not len(ids):
        return 0.0
    ids = ids[::max(len(ids) // 400, 1)]
    heavy = ids[entry_weight(box, scene.p[ids], lerp) > 0.5]
    return sum(scene.surface_open(i) > SURFACE_OPEN for i in heavy) / len(ids)


def entrance_boxes(scene):
    """One roomy volume per passage mouth, and the zone where its gradient runs."""
    entries, zone = [], []
    for a, b, kind, width, height in EDGES:
        for near, far in ((a, b), (b, a)):
            if NODES[near][1] != "mouth":
                continue
            pm = np.array(NODES[near][0], float)
            d = (np.array(NODES[far][0], float) - pm) * [1, 1, 0]
            d /= np.linalg.norm(d)
            start = None
            for s in np.arange(0.0, 4.01, 0.25):        # from the passage opening inwards
                if scene.open_share(pm + d * s + [0, 0, height * 0.55]) < ENTRY_START_OPEN:
                    start = s
                    break
            if start is None:
                print("  no enclosed start at", near)
                continue
            side = np.array([-d[1], d[0], 0.0])
            axes = np.stack([d, side, [0, 0, 1.0]])
            found = None
            # prefer a long blend; push it deeper into the passage before shortening it
            # a short stub into a hall cannot take a long fade without swallowing the hall
            run = float(np.linalg.norm(np.array(NODES[far][0], float) - pm))
            longest = 2.0 if run > 6.0 else (1.5 if run > 4.5 else 1.0)
            for lerp in [l for l in ENTRY_LERPS if l <= longest]:
                for deeper in (0.0, 0.75, 1.5, 2.25):
                    length = 2 * lerp + 0.5
                    centre = pm + d * (start + deeper + length / 2) + [0, 0, height / 2]
                    half = np.array([length / 2, width / 2 + lerp, height / 2 + lerp])
                    box = (centre, axes, half)
                    if shaded_open_share(scene, box, lerp) <= ENTRY_OPEN_LIMIT:
                        found = box, lerp, deeper
                        break
                if found:
                    break
            if not found:
                print("  entrance", near, "left hard: every blend shades open walls")
                continue
            box, lerp, deeper = found
            start += deeper
            if deeper:
                print("  entrance", near, "blend starts", deeper, "m further in, over", lerp, "m")
            entries.append({"name": near, "box": box, "lerp": lerp})
            for u in np.arange(-0.2, lerp - 0.1, 0.25):
                for v in (-width / 2, 0.0, width / 2):
                    for z in (0.1, height / 2, height):
                        zone.append(pm + d * (start + u) + side * v + [0, 0, z])
    ZONE.clear()
    ZONE.append(np.array(zone))
    return entries


def box_for(start, end, width, height, margin, stairs):
    low = -max(margin, 0.65 if stairs else 0.45)
    return oriented(start, end, width + 2 * margin, low, height + max(margin, 0.45))


def passage_boxes(scene):
    out = []
    for a, b, kind, width, height in EDGES:
        pa, pb = np.array(NODES[a][0], float), np.array(NODES[b][0], float)
        flat_dir = (pb - pa) * [1, 1, 0]
        flat_dir /= np.linalg.norm(flat_dir)
        # the passage itself plus a collar over the joint at junctions (not out of a mouth)
        ext_a = 0.0 if NODES[a][1] == "mouth" else width / 2 + 0.3
        ext_b = 0.0 if NODES[b][1] == "mouth" else width / 2 + 0.3
        runs = [(pa - flat_dir * ext_a, pa), (pa, pb), (pb, pb + flat_dir * ext_b)]
        for start, end in runs:
            span = np.linalg.norm(end - start)
            if span < 0.05:
                continue
            pieces = max(int(round(span / PIECE)), 1)
            run = None              # (start, end, margin)
            for k in range(pieces + 1):
                fit = None
                if k < pieces:
                    s, e = start + (end - start) * k / pieces, start + (end - start) * (k + 1) / pieces
                    mid = (s + e) / 2 + [0, 0, height * 0.55]
                    if scene.open_share(mid) < CENTRE_OPEN:
                        for margin in MARGINS:
                            piece = box_for(s, e, width, height, margin, kind == "stairs")
                            if not blocked(piece) and scene.outdoor_count(piece) <= TOLERATE:
                                fit = margin
                                break
                if run and fit != run[2]:
                    d = (run[1] - run[0]) / np.linalg.norm(run[1] - run[0])
                    out.append(box_for(run[0] - d * 0.1, run[1] + d * 0.1, width, height, run[2], kind == "stairs"))
                    run = None
                if fit is not None:
                    run = (run[0] if run else s, e, fit)
    return out


def hall_boxes(scene):
    out = []
    for name, (sx, sy, h) in HALLS.items():
        c = np.array(NODES[name][0], float)
        whole = (c + [0, 0, h / 2], np.eye(3), np.array([sx / 2 + MARGIN, sy / 2 + MARGIN, h / 2 + MARGIN]))
        if not blocked(whole) and scene.outdoor_count(whole) <= TOLERATE:
            out.append(whole)
            continue
        half = whole[2] * [1 / 3, 1 / 3, 1]
        for i in (-1, 0, 1):
            for j in (-1, 0, 1):
                box = (whole[0] + [i * half[0] * 2, j * half[1] * 2, 0], np.eye(3), half + [0.03, 0.03, 0])
                if not blocked(box) and scene.outdoor_count(box) <= TOLERATE:
                    out.append(box)
    return out


def covered_mask(scene, boxes):
    mask = np.zeros(len(scene.p), bool)
    for box in boxes:
        mask[scene.inside(box)] = True
    return mask


def entry_cover(scene, entries, ids):
    """Which of the vertices the entrance volumes already darken fully."""
    done = np.zeros(len(ids), bool)
    for e in entries:
        done |= entry_weight(e["box"], scene.p[ids], e["lerp"]) > 0.9
    return done


def fill_gaps(scene, boxes, wanted):
    """Carved, enclosed surface still without a volume: a box per 1.6 m cell."""
    covered = covered_mask(scene, boxes)
    cells = {}
    for i in wanted:
        if not covered[i]:
            cells.setdefault(tuple(np.floor(scene.p[i] / 1.6).astype(int)), []).append(i)
    extra = []
    for key, ids in cells.items():
        if len(ids) < 8:
            continue
        pts = scene.p[ids]
        for grow in (0.5, 0.2):
            lo = np.maximum(pts.min(0) - grow, np.array(key) * 1.6 - grow)
            hi = np.minimum(pts.max(0) + grow, np.array(key) * 1.6 + 1.6 + grow)
            box = ((lo + hi) / 2, np.eye(3), np.maximum((hi - lo) / 2, 0.25))
            if not blocked(box) and scene.outdoor_count(box, stop=1) <= 1:
                extra.append(box)
                break
    return extra


def bridged(scene, boxes):
    """Longer candidates: two neighbouring boxes on one line become one, where that stays valid."""
    out = []
    for i, (c1, a1, h1) in enumerate(boxes):
        for c2, a2, h2 in boxes[i + 1:]:
            if np.abs(a1 - a2).max() > 0.02:
                continue
            d = (c2 - c1) @ a1.T
            if abs(d[1]) > 0.4 or abs(d[2]) > 0.4 or abs(d[0]) > h1[0] + h2[0] + 1.6:
                continue
            lo = min(-h1[0], d[0] - h2[0])
            hi = max(h1[0], d[0] + h2[0])
            half = np.array([(hi - lo) / 2, min(h1[1], h2[1]), min(h1[2], h2[2])])
            box = (c1 + a1[0] * (lo + hi) / 2, a1, half)
            if not blocked(box) and scene.outdoor_count(box, stop=2 * TOLERATE) <= 2 * TOLERATE:
                out.append(box)
    return out


def pick(scene, candidates, points, weight, limit, already):
    """Greedy cover: always the box that adds the most still unlit points."""
    covers = []
    for c, axes, half in candidates:
        local = (points - c) @ axes.T
        covers.append(np.all(np.abs(local) <= half, 1))
    covers = np.array(covers)
    lit = already.copy()
    chosen = []
    while len(chosen) < limit:
        gain = (covers & ~lit) @ weight
        best = int(gain.argmax())
        if gain[best] < 1.5:
            break
        chosen.append(candidates[best])
        lit |= covers[best]
    return chosen, lit


def main():
    scene = Scene()
    entries = entrance_boxes(scene)
    print("entrance volumes", len(entries), "blend lengths",
          {l: sum(e["lerp"] == l for e in entries) for l in ENTRY_LERPS}, flush=True)
    boxes = passage_boxes(scene) + hall_boxes(scene)
    print("passage and hall volumes", len(boxes), flush=True)
    rng = np.random.default_rng(5)
    sample = rng.choice(len(scene.p), 40000, replace=False)
    # every carved vertex that the sky cannot see must end up dark
    carved = np.nonzero(scene.carved)[0]
    carved = carved[rng.permutation(len(carved))[:30000]]
    deep = np.array([i for i in carved if scene.surface_open(i) < 0.04])
    wanted = deep[~entry_cover(scene, entries, deep)]
    pockets = fill_gaps(scene, boxes, wanted)
    boxes += pockets
    stats = {"gap_volumes": len(pockets), "carved_enclosed_vertices": int(len(deep)),
             "of_those_darkened_by_entrances": round(1 - len(wanted) / len(deep), 3)}
    print("stats", stats, flush=True)

    candidates = boxes + bridged(scene, boxes)
    print("candidates", len(candidates), flush=True)
    # what has to be lit: enclosed surface, and the middle of every enclosed stretch of passage (counts more)
    middles = []
    for a, b, kind, width, height in EDGES:
        pa, pb = np.array(NODES[a][0], float), np.array(NODES[b][0], float)
        for t in np.linspace(0, 1, int(np.linalg.norm(pb - pa) / 0.4) + 1):
            for z in (0.15, height * 0.55, height - 0.2):
                p = pa + (pb - pa) * t + [0, 0, z]
                if scene.open_share(p) < CENTRE_OPEN:
                    middles.append(p)
    points = np.concatenate([scene.p[deep], np.array(middles)])
    weight = np.concatenate([np.ones(len(deep)), np.full(len(middles), 2.0)])

    edges_x = [-1e9, *CUTS, 1e9]
    result = {"stats": stats, "sections": {}}
    total_lit = np.zeros(len(points), bool)
    used = []
    for k, letter in enumerate(SECTIONS):
        inside_x = (points[:, 0] >= edges_x[k]) & (points[:, 0] < edges_x[k + 1])
        near = []
        for c, axes, half in candidates:
            reach = np.abs(axes.T) @ half
            if c[0] + reach[0] > edges_x[k] and c[0] - reach[0] < edges_x[k + 1]:
                near.append((c, axes, half))
        doors = []
        for e in entries:
            c, axes, half = e["box"]
            reach = np.abs(axes.T) @ half
            if c[0] + reach[0] > edges_x[k] and c[0] - reach[0] < edges_x[k + 1]:
                doors.append(e)
        by_doors = np.zeros(int(inside_x.sum()), bool)
        for e in doors:
            by_doors |= entry_weight(e["box"], points[inside_x], e["lerp"]) > 0.8
        mine, lit = pick(scene, near, points[inside_x], weight[inside_x], MAX_VOLUMES - len(doors), by_doors)
        total_lit[np.nonzero(inside_x)[0][lit]] = True
        used += mine + [e["box"] for e in doors]
        home = [b for b in mine if edges_x[k] <= b[0][0] < edges_x[k + 1]] or mine
        probe = max(home, key=lambda b: np.prod(b[2]))[0]
        result["sections"][letter] = {
            "probe": [round(float(v), 3) for v in probe - PIVOT],
            "boxes": [{"center": (c - PIVOT).round(4).tolist(), "axes": axes.round(6).tolist(),
                       "size": (half * 2).round(4).tolist(), "lerp": lerp, "ev": ev, "far_ev": far}
                      for (c, axes, half), lerp, ev, far in
                      [(e["box"], int(e["lerp"] * 100), ENTRY_EV, ENTRY_FAR_EV) for e in doors]
                      + [(box, 0, 0, 0) for box in mine]],
        }
        print(letter, len(doors), "entrance +", len(mine), "volumes, lit share of its points", round(float(lit.mean()), 3),
              "probe at", result["sections"][letter]["probe"])
    covered = covered_mask(scene, used)
    dark = entry_cover(scene, entries, deep) | covered_mask(scene, [b for b in used if not any(b is e["box"] for e in entries)])[deep]
    stats["carved_enclosed_surface_fully_dark"] = round(float(dark.mean()), 3)
    partly = np.zeros(len(deep))
    for e in entries:
        partly = np.maximum(partly, entry_weight(e["box"], scene.p[deep], e["lerp"]))
    fading = np.zeros(len(deep), bool)               # inside an entrance volume: meant to be half lit
    for e in entries:
        fading |= entry_weight(e["box"], scene.p[deep], e["lerp"]) > 0
    leak = ~dark & ~fading
    stats["leaks_carved_surface_without_any_volume"] = round(float(leak.mean()), 3)
    cells = {}
    for i in deep[leak]:
        cells.setdefault(tuple((np.floor(scene.p[i] / 4.0) * 4).astype(int)), []).append(i)
    for key, ids in sorted(cells.items(), key=lambda kv: -len(kv[1]))[:8]:
        print("  leak spot around", [int(v) for v in key], len(ids), "samples")
    stats["final_passage_middles_covered"] = round(float(total_lit[len(deep):].mean()), 3)
    stats["final_outdoor_share_of_covered_surface"] = round(
        sum(scene.surface_open(i) > SURFACE_OPEN for i in sample if covered[i]) / max(int(covered[sample].sum()), 1), 4)
    # how much the entrance gradients darken surfaces that see the sky
    outside = np.array([i for i in sample if scene.surface_open(i) > SURFACE_OPEN])
    shade = np.zeros(len(outside))
    for e in entries:
        shade = np.maximum(shade, entry_weight(e["box"], scene.p[outside], e["lerp"]))
    hard = np.zeros(len(outside), bool)
    for box in used:
        if not any(box is e["box"] for e in entries):
            hard |= np.isin(outside, scene.inside(box))
    stats["outdoor_surface_inside_hard_volumes"] = round(float(hard.mean()), 4)
    stats["outdoor_surface_darkened_over_half"] = round(float((shade > 0.5).mean()), 4)
    stats["outdoor_surface_darkened_over_fifth"] = round(float((shade > 0.2).mean()), 4)
    print("final", stats, flush=True)
    json.dump(result, open(os.path.join(HERE, "volumes.json"), "w"), indent=1)


main()

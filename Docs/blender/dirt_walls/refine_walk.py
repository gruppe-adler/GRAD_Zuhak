"""Can a player walk through a breach? Places chains of colliders the way the GZ tool does and sends a standing body
through, across the wall.

    blender -b --factory-startup -P refine_walk.py -- <engine dir> <export.json> <chain> [<chain> ...]
    chain: LongL,LongL_BreachedA,LongR_BreachedB,LongR     (a trailing * turns a piece round)

Body: a cylinder of RADIUS, 1.8 m tall, that steps up at most STEP and walks slopes up to SLOPE. Only the colliders count.
Prints the width of the gap (tracks 5 cm apart that get through, plus the body) and the highest point and steepest slope."""
import json
import math
import sys

import bpy
import numpy as np
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree

ENGINE, EXPORT, *CHAINS = sys.argv[sys.argv.index("--") + 1:]
MODELS = json.load(open(EXPORT))["models"]
RADIUS, TALL, STEP, SLOPE, R = 0.30, 1.80, 0.30, 45.0, 0.05


def collider(key):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.fbx(filepath=f"{ENGINE}/DirtWall_01_{key}.fbx")
    v, t = [], []
    for o in bpy.data.objects:
        if o.type == "MESH" and o.name.startswith(("UTM", "UCX", "UBX")):
            o.data.calc_loop_triangles()
            n = len(v)
            v += [o.matrix_world @ p.co for p in o.data.vertices]
            t += [tuple(n + i for i in f.vertices) for f in o.data.loop_triangles]
    assert t, key
    return v, t


cache = {}
bad = 0
for chain in CHAINS:
    v, t, x, spans = [], [], 0.0, []
    names = chain.split(",")
    for i, name in enumerate(names):
        key = name.rstrip("*")
        if key not in cache:
            cache[key] = collider(key)
        base = key.split("_")[0]
        body = MODELS[base]["body_m"]
        if i:
            x -= 0.1 if "XXS" in (base, names[i - 1].split("_")[0].rstrip("*")) else 0.5
        m = Matrix.Translation((x, 0, 0))
        if name.endswith("*"):
            m = m @ Matrix.Translation((body, 0, 0)) @ Matrix.Rotation(math.pi, 4, "Z")
        cv, ct = cache[key]
        n = len(v)
        v += [m @ p for p in cv]
        t += [tuple(n + i for i in f) for f in ct]
        spans.append((x, x + body))
        x += body
    tree = BVHTree.FromPolygons(v, t)
    # heights on a 5 cm grid: the lowest top a body can stand on is what a ray from above meets
    xs, ys = np.arange(0.0, x, R), np.arange(-2.3, 2.3 + R / 2, R)
    top = np.zeros((len(xs), len(ys)))
    for a, px in enumerate(xs):
        for b, py in enumerate(ys):
            hit = tree.ray_cast(Vector((px, py, 4)), Vector((0, 0, -1)))
            top[a, b] = max(0.0, hit[0].z) if hit[0] else 0.0
    k = int(round(RADIUS / R))
    disc = [(a, b) for a in range(-k, k + 1) for b in range(-k, k + 1) if a * a + b * b <= k * k]
    ok, peak, steep = [], 0.0, 0.0
    for a in range(k, len(xs) - k):
        free, z, path = True, 0.0, []
        for b in range(k, len(ys) - k):
            ground = top[a + np.array([-1, 0, 0, 0, 1]), b + np.array([0, -1, 0, 1, 0])].mean()     # what the feet rest on
            around = max(top[a + i, b + j] for i, j in disc)
            if ground - z > STEP or around - ground > STEP + 0.15:       # a step too high, or a wall beside the body
                free = False
                break
            z = ground
            path.append(z)
        if free:
            p = np.array(path)
            slope = np.degrees(np.arctan(np.abs(p[6:] - p[:-6]) / (6 * R)))      # over 30 cm, a stride
            if slope.max() <= SLOPE:
                ok.append(a)
                peak, steep = max(peak, p.max()), max(steep, slope.max())
    run = best = 0
    last = None
    for a in ok:
        run = run + 1 if last is not None and a == last + 1 else 1
        best, last = max(best, run), a
    width = (best - 1) * R + 2 * RADIUS if best else 0.0
    bad += width < 0.95
    print(f"[WALK] {'ok ' if width >= 0.95 else 'BAD'} {chain}: {width:.2f} m wide, over a heap of {peak:.2f} m, steepest {steep:.0f} deg")
print(f"[WALK] {bad} of {len(CHAINS)} too narrow")

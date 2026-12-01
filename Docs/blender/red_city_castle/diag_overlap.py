"""Do triangles near the user's barrels share texels with other triangles (UV overlap)?

    blender --background --factory-startup --python diag_overlap.py -- marker [marker ...]

Per material object: rasterises every triangle's interior over the UV layout, counts how many triangles cover each
texel, and lists the triangles within RADIUS of the barrel whose texels are mostly shared, with the triangle that wins
(the one painted last), and degenerate (zero area in UV) triangles.
"""
import os, sys, math
import bpy
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
G = {"__file__": os.path.join(HERE, "build_game.py"), "__name__": "x"}
exec(compile(open(os.path.join(HERE, "build_game.py"), encoding="utf-8").read(), "build_game.py", "exec"), G)
PIVOT, CUTS, RES = np.array(G["PIVOT"], np.float64), G["CUTS"], G["RES"]
msrc = open(os.path.join(HERE, "markers.py")).read().split("def main")[0]
M = {"__file__": os.path.join(HERE, "markers.py"), "__name__": "m"}
exec(compile(msrc, "markers.py", "exec"), M)

RADIUS = 3.0
names = sys.argv[sys.argv.index("--") + 1:]
bpy.ops.wm.open_mainfile(filepath=os.path.join(HERE, "_scratch", "game.blend"))


def analyse(ob, res):
    me = ob.data
    me.calc_loop_triangles()
    uv = np.empty(len(me.loops) * 2, np.float32)
    me.uv_layers[0].data.foreach_get("uv", uv)
    uv = uv.reshape(-1, 2) * res - 0.5
    loops = np.array([t.loops for t in me.loop_triangles])
    verts = np.array([t.vertices for t in me.loop_triangles])
    co = np.empty(len(me.vertices) * 3, np.float32)
    me.vertices.foreach_get("co", co)
    co = co.reshape(-1, 3).astype(np.float64) + PIVOT
    corner = uv[loops]
    lo = np.maximum(np.floor(corner.min(1) - 1).astype(int), 0)
    hi = np.minimum(np.ceil(corner.max(1) + 1).astype(int), res - 1)
    count = np.zeros((res, res), np.int16)
    owner = np.full((res, res), -1, np.int32)
    first = np.full((res, res), -1, np.int32)
    texels = []
    degenerate = np.zeros(len(verts), bool)
    for i in range(len(verts)):
        (x0, y0), (x1, y1), (x2, y2) = corner[i]
        den = (y1 - y2) * (x0 - x2) + (x2 - x1) * (y0 - y2)
        if abs(den) < 1e-9:
            degenerate[i] = True
            texels.append(None)
            continue
        xs = np.arange(lo[i, 0], hi[i, 0] + 1)
        ys = np.arange(lo[i, 1], hi[i, 1] + 1)[:, None]
        a = ((y1 - y2) * (xs - x2) + (x2 - x1) * (ys - y2)) / den
        b = ((y2 - y0) * (xs - x2) + (x0 - x2) * (ys - y2)) / den
        inside = (a >= 0) & (b >= 0) & (1 - a - b >= 0)
        iy, ix = np.nonzero(inside)
        iy, ix = iy + lo[i, 1], ix + lo[i, 0]
        texels.append((iy, ix))
        fresh = count[iy, ix] == 0
        first[iy[fresh], ix[fresh]] = i
        count[iy, ix] += 1
        owner[iy, ix] = i
    centre = co[verts].mean(1)
    nrm = np.cross(co[verts[:, 1]] - co[verts[:, 0]], co[verts[:, 2]] - co[verts[:, 0]])
    nrm /= np.maximum(np.linalg.norm(nrm, axis=1, keepdims=True), 1e-9)
    shared = np.zeros(len(verts))
    partner = np.full(len(verts), -1)
    for i, t in enumerate(texels):
        if t is not None and len(t[0]):
            shared[i] = float((count[t] > 1).mean())
            if shared[i] > 0.2:
                other = np.where(owner[t] != i, owner[t], first[t])     # the triangle painted first or last here
                other = other[(other != i) & (other >= 0)]
                if len(other):
                    partner[i] = np.bincount(other).argmax()
    return centre, nrm, shared, owner, degenerate, count, partner


cache = {}
for name in names:
    pos = np.array(M["MARKERS"][name])
    section = G["SECTIONS"][int(np.searchsorted(CUTS, pos[0]))]
    print("\n=== %s plan (%.1f %.1f %.1f) -> section %s" % (name, *pos, section), flush=True)
    for mname in G["MATERIALS"]:
        ob = bpy.data.objects["P_%s_%s" % (section, mname)]
        if ob.name not in cache:
            cache[ob.name] = analyse(ob, RES[mname])
        centre, nrm, shared, owner, degenerate, count, partner = cache[ob.name]
        near = np.nonzero(np.linalg.norm(centre - pos, axis=1) < RADIUS)[0]
        if not len(near):
            print("  %-6s no triangles within %.0f m" % (mname, RADIUS))
            continue
        bad = near[(shared[near] > 0.2) | degenerate[near]]
        print("  %-6s %d triangles within %.0f m; %d mostly shared or degenerate (%d degenerate); overall shared texels %.3f"
              % (mname, len(near), RADIUS, len(bad), int(degenerate[near].sum()), float((count > 1).sum() / max((count > 0).sum(), 1))))
        for i in sorted(bad, key=lambda i: -shared[i])[:8]:
            j = partner[i]
            print("      tri at (%.1f %.1f %.1f) normal (%.1f %.1f %.1f) shared %.2f%s%s"
                  % (*centre[i], *nrm[i], shared[i], "  DEGENERATE" if degenerate[i] else "",
                     ("   overlaps tri at (%.1f %.1f %.1f) normal (%.1f %.1f %.1f), %.2f m apart"
                      % (*centre[j], *nrm[j], float(np.linalg.norm(centre[j] - centre[i]))) if j >= 0 else "")))

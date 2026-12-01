"""What do the volume boxes do around each of the user's barrels, and would a longer fade work?

    blender --background --factory-startup --python inspect_barrels.py

For every barrel: the boxes that reach it (lerp, size, weight at the barrel), the surface around it (daylit, half
light, dark; weights), and a trial where the boxes that fade there get lerp 5 m.
"""
import json, os, re, math
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
ADDON = os.path.normpath(os.path.join(HERE, "..", "..", ".."))
src = open(os.path.join(HERE, "lighting.py"), encoding="utf-8").read()
L = {"__file__": os.path.join(HERE, "lighting.py"), "__name__": "lib"}
exec(compile(src, "lighting", "exec"), L)
PIVOT, weight, FULL = L["PIVOT"], L["weight"], L["FULL"]

msrc = open(os.path.join(HERE, "markers.py")).read().split("def main")[0]
M = {"__file__": os.path.join(HERE, "markers.py"), "__name__": "m"}
exec(compile(msrc, "markers.py", "exec"), M)
MARKERS = M["MARKERS"]

boxes, labels, seen = [], [], set()
for letter, section in json.load(open(os.path.join(HERE, "volumes.json")))["sections"].items():
    for n, b in enumerate(section["boxes"]):
        key = (tuple(b["center"]), tuple(b["size"]))
        if key in seen:
            continue
        seen.add(key)
        half = np.array(b["size"]) / 2
        boxes.append([np.array(b["center"]) + PIVOT, np.array(b["axes"]), -half, half, b["lerp"] / 100])
        labels.append("%s#%d" % (letter, n))

surface = L["Surface"]()


def weights(bxs):
    w = np.zeros(len(surface.p), np.float32)
    for box in bxs:
        near = np.nonzero(np.linalg.norm(surface.p - box[0], axis=1) < 22)[0]
        w[near] = np.maximum(w[near], weight(surface.p[near], tuple(box)))
    return w


w0 = weights(boxes)
for name, pos in MARKERS.items():
    p = np.array(pos)
    print("\n=== %s  plan (%.1f %.1f %.1f)" % (name, *p), flush=True)
    near = np.nonzero(np.linalg.norm(surface.p - p, axis=1) < 2.0)[0]
    if len(near):
        print("  surface within 2 m: %d verts, daylit %d, half %d, dark %d; weights min/med/max %.2f %.2f %.2f; daylight dist med %.1f"
              % (len(near), surface.lit[near].sum(), (~surface.lit[near] & ~surface.dark[near]).sum(), surface.dark[near].sum(),
                 w0[near].min(), np.median(w0[near]), w0[near].max(), np.median(surface.d[near])))
    for k, box in enumerate(boxes):
        centre, axes, lo, hi, lerp = box
        q = (p - centre) @ axes.T
        inside_margin = np.minimum(q - lo, hi - q).min()
        if inside_margin < -4:
            continue
        print("  %-5s lerp %3d cm  size %s  margin at barrel %+.2f m  weight there %.2f"
              % (labels[k], round(lerp * 100), np.round(hi - lo, 1).tolist(), inside_margin,
                 float(weight(p[None], tuple(box))[0])))
    # trial: every box with a fade (0 < weight < 1) within 3 m gets 5 m of fade
    close = np.nonzero(np.linalg.norm(surface.p - p, axis=1) < 3.0)[0]
    ids = []
    for k, box in enumerate(boxes):
        if len(close):
            ww = weight(surface.p[close], tuple(box))
            if ((ww > 0.02) & (ww < 0.98)).any():
                ids.append(k)
    if not ids:
        print("  trial: no box fades here")
        continue
    trial = [list(b) for b in boxes]
    for k in ids:
        trial[k][4] = 5.0
    wt = weights(trial)
    around = np.nonzero(np.linalg.norm(surface.p - p, axis=1) < 6.0)[0]
    d_, l_ = around[surface.dark[around]], around[surface.lit[around] & (surface.p[around, 2] > -0.5)]
    print("  trial lerp 5 m on %s:" % [labels[k] for k in ids])
    print("    within 6 m: dark surface >= FULL  now %.2f -> %.2f;  daylit surface w>0.25  now %d -> %d of %d"
          % (float((w0[d_] >= FULL).mean()) if len(d_) else 0, float((wt[d_] >= FULL).mean()) if len(d_) else 0,
             int((w0[l_] > 0.25).sum()), int((wt[l_] > 0.25).sum()), len(l_)))
    allb = np.nonzero(surface.dark)[0]
    outer = np.nonzero(surface.lit & (surface.p[:, 2] > -0.5))[0]
    print("    whole castle: dark fully dark %.3f -> %.3f;  daylit w>0.25 %d -> %d"
          % (float((w0[allb] >= FULL).mean()), float((wt[allb] >= FULL).mean()),
             int((w0[outer] > 0.25).sum()), int((wt[outer] > 0.25).sum())), flush=True)

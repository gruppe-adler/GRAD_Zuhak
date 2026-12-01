"""Volume darkening around barrels: by daylight distance, bright interior surface and visible dark surface.

    SPOTS=name1,name2 RADIUS=5 blender --background --factory-startup --python diag_spot2.py
"""
import json, os
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
src = open(os.path.join(HERE, "lighting.py"), encoding="utf-8").read()
L = {"__file__": os.path.join(HERE, "lighting.py"), "__name__": "lib"}
exec(compile(src, "lighting", "exec"), L)
PIVOT, weight, FULL = L["PIVOT"], L["weight"], L["FULL"]
msrc = open(os.path.join(HERE, "markers.py")).read().split("def main")[0]
M = {"__file__": os.path.join(HERE, "markers.py"), "__name__": "m"}
exec(compile(msrc, "markers.py", "exec"), M)
spots = os.environ.get("SPOTS", ",".join(M["MARKERS"])).split(",")
RADIUS = float(os.environ.get("RADIUS", "5"))

boxes, labels, seen = [], [], set()
for letter, section in json.load(open(os.path.join(HERE, "volumes.json")))["sections"].items():
    for n, b in enumerate(section["boxes"]):
        key = (tuple(b["center"]), tuple(b["size"]))
        if key in seen:
            continue
        seen.add(key)
        half = np.array(b["size"]) / 2
        boxes.append((np.array(b["center"]) + PIVOT, np.array(b["axes"]), -half, half, b["lerp"] / 100))
        labels.append("%s#%d lerp %d ev %s" % (letter, n, b["lerp"], b["ev"]))

surface = L["Surface"]()
for name in spots:
    p = np.array(M["MARKERS"][name])
    near = np.nonzero(np.linalg.norm(surface.p - p, axis=1) < RADIUS)[0]
    W = np.stack([weight(surface.p[near], box) for box in boxes])
    w, owner = W.max(0), W.argmax(0)
    print("\n=== %s plan (%.1f %.1f %.1f): %d vertices within %.0f m" % (name, *p, len(near), RADIUS), flush=True)
    d = surface.d[near]
    print("  darkening by distance of the surface from daylight (air in front of it):")
    for lo, hi in ((0, 1.2), (1.2, 2.0), (2.0, 3.2), (3.2, 5.0), (5.0, 8.0), (8.0, 90.0)):
        sel = (d >= lo) & (d < hi) & (surface.p[near, 2] > -0.5)
        if sel.any():
            print("    %4.1f-%4.1f m: %5d verts  mean weight %.2f  min %.2f  max %.2f   open sky above %.2f (verts over 0.25: %d)"
                  % (lo, hi, sel.sum(), w[sel].mean(), w[sel].min(), w[sel].max(), surface.up[near][sel].mean(),
                     int((surface.up[near][sel] > 0.25).sum())))
    bright = [i for i in range(len(near)) if surface.dark[near[i]] and w[i] < FULL]
    print("  dark surface (> 3.2 m from daylight) not fully dark: %d" % len(bright))
    for i in sorted(bright, key=lambda i: w[i])[:8]:
        j = near[i]
        print("     plan (%.1f %.1f %.1f)  daylight %.1f m  w %.2f  nearest box %s"
              % (*surface.p[j], surface.d[j], w[i], labels[owner[i]]))
    seen_dark = [i for i in range(len(near)) if surface.lit[near[i]] and surface.p[near[i], 2] > -0.5 and w[i] > 0.1]
    print("  daylit surface darkened (w > 0.1): %d" % len(seen_dark))
    for i in sorted(seen_dark, key=lambda i: -w[i])[:8]:
        j = near[i]
        print("     plan (%.1f %.1f %.1f)  normal (%.1f %.1f %.1f)  daylight %.1f m  w %.2f  by %s"
              % (*surface.p[j], *surface.n[j], surface.d[j], w[i], labels[owner[i]]))
    # points inside the triangles too
    SP = np.concatenate([surface.sp, surface.p])
    SD = np.concatenate([surface.sd, surface.d])
    ns = np.nonzero((np.linalg.norm(SP - p, axis=1) < RADIUS) & (SP[:, 2] > -0.5))[0]
    WS = np.stack([weight(SP[ns], box) for box in boxes])
    ws, os_ = WS.max(0), WS.argmax(0)
    litp = SD[ns] < 0.6
    print("  surface points incl. inside triangles: %d; daylit (< 0.6 m) %d, of which darkened over 0.1: %d, over 0.5: %d"
          % (len(ns), int(litp.sum()), int((litp & (ws > 0.1)).sum()), int((litp & (ws > 0.5)).sum())))
    for i in sorted(np.nonzero(litp & (ws > 0.1))[0], key=lambda i: -ws[i])[:6]:
        print("     plan (%.1f %.1f %.1f)  daylight %.1f m  w %.2f  by %s" % (*SP[ns[i]], SD[ns[i]], ws[i], labels[os_[i]]))
    boxes_here = [(labels[k], float(weight(p[None], boxes[k])[0])) for k in range(len(boxes))
                  if np.minimum(((p - boxes[k][0]) @ boxes[k][1].T) - boxes[k][2], boxes[k][3] - ((p - boxes[k][0]) @ boxes[k][1].T)).min() > -3]
    print("  boxes within 3 m of the barrel (weight at the barrel):", [(a, round(b, 2)) for a, b in boxes_here])

"""Which non-dark surface does a volume darken around a barrel?

    SPOT=tiny_black_triangle_at_wall blender --background --factory-startup --python diag_spot.py
"""
import json, os
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
src = open(os.path.join(HERE, "lighting.py"), encoding="utf-8").read()
L = {"__file__": os.path.join(HERE, "lighting.py"), "__name__": "lib"}
exec(compile(src, "lighting", "exec"), L)
PIVOT, weight = L["PIVOT"], L["weight"]
msrc = open(os.path.join(HERE, "markers.py")).read().split("def main")[0]
M = {"__file__": os.path.join(HERE, "markers.py"), "__name__": "m"}
exec(compile(msrc, "markers.py", "exec"), M)
p = np.array(M["MARKERS"][os.environ.get("SPOT", "tiny_black_triangle_at_wall")])
RADIUS = float(os.environ.get("RADIUS", "3"))

boxes, labels, seen = [], [], set()
for letter, section in json.load(open(os.path.join(HERE, "volumes.json")))["sections"].items():
    for n, b in enumerate(section["boxes"]):
        key = (tuple(b["center"]), tuple(b["size"]))
        if key in seen:
            continue
        seen.add(key)
        half = np.array(b["size"]) / 2
        boxes.append((np.array(b["center"]) + PIVOT, np.array(b["axes"]), -half, half, b["lerp"] / 100))
        labels.append("%s#%d lerp %d" % (letter, n, b["lerp"]))

surface = L["Surface"]()
near = np.nonzero(np.linalg.norm(surface.p - p, axis=1) < RADIUS)[0]
W = np.stack([weight(surface.p[near], box) for box in boxes])
w = W.max(0)
owner = W.argmax(0)
print("\nbarrel at plan (%.1f %.1f %.1f): %d surface vertices within %.1f m" % (*p, len(near), RADIUS))
hit = [i for i in range(len(near)) if w[i] > 0.15 and not surface.dark[near[i]]]
print("non-dark vertices darkened by a volume (w > 0.15): %d" % len(hit))
for i in sorted(hit, key=lambda i: -w[i])[:30]:
    j = near[i]
    print("   plan (%.1f %.1f %.1f)  %-10s daylight %.1f m  normal (%.1f %.1f %.1f)  w %.2f  by %s"
          % (*surface.p[j], "daylit" if surface.lit[j] else "half-light", surface.d[j], *surface.n[j], w[i], labels[owner[i]]))

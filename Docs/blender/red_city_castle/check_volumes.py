"""Where are the probe volumes missing? Walks every passage and the carved surfaces.

    blender --background --factory-startup --python check_volumes.py
"""
import json, os
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
src = open(os.path.join(HERE, "lighting.py")).read().replace("\nmain()\n", "\n")
L = {"__file__": os.path.join(HERE, "lighting.py"), "__name__": "x"}
exec(compile(src, "lighting", "exec"), L)
NODES, EDGES, PIVOT = L["NODES"], L["EDGES"], L["PIVOT"]

scene = L["Scene"]()
data = json.load(open(os.path.join(HERE, "volumes.json")))["sections"]
boxes, seen = [], set()
for section in data.values():
    for b in section["boxes"]:
        key = tuple(b["center"])
        if key not in seen:
            seen.add(key)
            boxes.append((np.array(b["center"]) + PIVOT, np.array(b["axes"]), np.array(b["size"]) / 2))


def inside(p):
    return any(np.all(np.abs((p - c) @ axes.T) <= half) for c, axes, half in boxes)


print("--- passages: enclosed samples without a volume")
total = missing = 0
for a, b, kind, width, height in EDGES:
    pa, pb = np.array(NODES[a][0]), np.array(NODES[b][0])
    n = int(np.linalg.norm(pb - pa) / 0.25) + 1
    gaps = []
    for t in np.linspace(0, 1, n):
        p = pa + (pb - pa) * t + [0, 0, height * 0.55]
        open_share = scene.open_share(p)
        if open_share < 0.10:
            total += 1
            if not inside(p):
                missing += 1
                gaps.append((round(float(t), 2), round(open_share, 2)))
    if gaps:
        print(f"{a:>10} - {b:<10} {len(gaps)} of {n}: from t={gaps[0][0]} to {gaps[-1][0]}")
print("enclosed passage samples covered:", total - missing, "of", total)

rng = np.random.default_rng(11)
deep = [i for i in rng.choice(len(scene.p), 30000, replace=False) if scene.surface_open(i) < 0.04]
lost = [i for i in deep if not inside(scene.p[i])]
carved = []
dist = []
for i in lost:
    p = scene.p[i]
    best = 99.0
    for a, b, kind, width, height in EDGES:
        pa, pb = np.array(NODES[a][0]) + [0, 0, height / 2], np.array(NODES[b][0]) + [0, 0, height / 2]
        t = np.clip((p - pa) @ (pb - pa) / ((pb - pa) @ (pb - pa)), 0, 1)
        best = min(best, float(np.linalg.norm(p - (pa + (pb - pa) * t))) - width / 2)
    dist.append(best)
dist = np.array(dist)
print("--- surfaces: enclosed", len(deep), "uncovered", len(lost))
for lo, hi, label in ((-9, 1.0, "within 1 m of a tunnel wall"), (1.0, 3.0, "1-3 m off"), (3.0, 99, "elsewhere (rooms, caves, crevices)")):
    print(f"   {label}: {int(((dist >= lo) & (dist < hi)).sum())}")
cells = {}
for i, d in zip(lost, dist):
    cells.setdefault(tuple((np.floor(scene.p[i] / 5.0) * 5).astype(int)), []).append(d)
for key, d in sorted(cells.items(), key=lambda kv: -len(kv[1]))[:14]:
    print("   around", key, len(d), "samples, nearest tunnel", round(float(min(d)), 1))

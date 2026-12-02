"""Where does a probe volume darken the OUTSIDE of the castle?

    blender --background --factory-startup --python find_leaks.py

Tests every surface vertex that is open to daylight against all volume boxes
(with a much lower threshold than check_lighting.py) and prints the clusters
with world coordinates the user can place a barrel at, plus the volume that
causes them.
"""
import json, math, os, re
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
ADDON = os.path.normpath(os.path.join(HERE, "..", "..", ".."))
src = open(os.path.join(HERE, "lighting.py"), encoding="utf-8").read()
L = {"__file__": os.path.join(HERE, "lighting.py"), "__name__": "lib"}
exec(compile(src, "lighting", "exec"), L)
PIVOT, weight = L["PIVOT"], L["weight"]

layer = open(os.path.join(ADDON, "worlds", "gradzuhak_Layers", "castle.layer"), encoding="utf-8").read()
head = layer[:layer.index("$grp")]
ox, oy, oz = map(float, re.search(r"coords (\S+) (\S+) (\S+)", head).groups())
yaw = math.radians(float(re.search(r"angles \S+ (\S+)", head).group(1)))


def world(p):
    """Plan coordinates -> world position of the placed prefab."""
    c, s = math.cos(yaw), math.sin(yaw)
    return (ox + p[0] * c + p[1] * s, oy + p[2] - PIVOT[2], oz - p[0] * s + p[1] * c)


boxes, labels, seen = [], [], set()
for letter, section in json.load(open(os.path.join(HERE, "volumes.json")))["sections"].items():
    for n, b in enumerate(section["boxes"]):
        key = (tuple(b["center"]), tuple(b["size"]))
        if key in seen:
            continue
        seen.add(key)
        half = np.array(b["size"]) / 2
        boxes.append((np.array(b["center"]) + PIVOT, np.array(b["axes"]), -half, half, b["lerp"] / 100))
        labels.append("%s#%d (lerp %d cm, ev %s)" % (letter, n, b["lerp"], b["ev"]))

surface = L["Surface"]()
w = np.zeros(len(surface.p), np.float32)
owner = np.full(len(surface.p), -1)
for k, box in enumerate(boxes):
    near = np.nonzero(np.linalg.norm(surface.p - box[0], axis=1) < 18)[0]
    wk = weight(surface.p[near], box)
    better = wk > w[near]
    w[near[better]] = wk[better]
    owner[near[better]] = k


def report(mask, title, size=2.0, show=25):
    ids = np.nonzero(mask)[0]
    print("---", title, len(ids), "vertices", flush=True)
    cells = {}
    for i in ids:
        cells.setdefault(tuple(np.floor(surface.p[i] / size).astype(int)), []).append(i)
    for key, members in sorted(cells.items(), key=lambda kv: -len(kv[1]))[:show]:
        c = surface.p[members].mean(0)
        wc = world(c)
        print("  %4d verts  w max %.2f  plan (%6.1f %6.1f %5.1f)  world (%.1f %.1f %.1f)  daylight %.1f m  %s"
              % (len(members), w[members].max(), *c, *wc, float(np.median(surface.d[members])),
                 labels[int(np.bincount(owner[members][owner[members] >= 0]).argmax())]), flush=True)


report(surface.lit & (w > 0.05), "LEAK: daylit surface (< %.1f m from sky) inside a volume" % L["NEAR"])
report(surface.lit & (w > 0.5), "  ... strong (weight > 0.5)")
report(~surface.lit & ~surface.dark & (w > 0.5), "HALF: between daylit and dark, weight > 0.5")

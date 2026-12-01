"""Self review of the probe volumes in volumes.json (simulated, max blend).

    blender --background --factory-startup --python check_lighting.py

Prints where dark surface is still open to the sky (haze), where daylit surface
is shaded (black patches) and where the light jumps (hard edges), clustered, with
the nearest passage. check_volumes.py is the older box-only variant.
"""
import json, os
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
src = open(os.path.join(HERE, "lighting.py"), encoding="utf-8").read()
L = {"__file__": os.path.join(HERE, "lighting.py"), "__name__": "lib"}
exec(compile(src, "lighting", "exec"), L)
NODES, EDGES, PIVOT = L["NODES"], L["EDGES"], L["PIVOT"]


def boxes_from_json():
    out, seen = [], set()
    for section in json.load(open(os.path.join(HERE, "volumes.json")))["sections"].values():
        for b in section["boxes"]:
            key = (tuple(b["center"]), tuple(b["size"]))
            if key not in seen:
                seen.add(key)
                half = np.array(b["size"]) / 2
                out.append((np.array(b["center"]) + PIVOT, np.array(b["axes"]), -half, half, b["lerp"] / 100))
    return out


def passage(p):
    best = (1e9, "")
    for a, b, *_ in EDGES:
        pa, pb = np.array(NODES[a][0]) + [0, 0, 1.2], np.array(NODES[b][0]) + [0, 0, 1.2]
        t = np.clip((p - pa) @ (pb - pa) / ((pb - pa) @ (pb - pa)), 0, 1)
        d = np.linalg.norm(p - (pa + (pb - pa) * t))
        if d < best[0]:
            best = (d, "%s-%s at %d%%" % (a, b, round(100 * t)))
    return "%s (%.1f m off)" % (best[1], best[0])


def clusters(surface, mask, title, size=3.0, show=10):
    ids = np.nonzero(mask)[0]
    print("---", title, len(ids), "vertices")
    cells = {}
    for i in ids:
        cells.setdefault(tuple(np.floor(surface.p[i] / size).astype(int)), []).append(i)
    for key, members in sorted(cells.items(), key=lambda kv: -len(kv[1]))[:show]:
        c = surface.p[members].mean(0)
        print("   %4d at (%6.1f %5.1f %5.1f)  daylight dist %.1f  %s"
              % (len(members), *c, float(np.median(surface.d[members])), passage(c)))


surface = L["Surface"]()
boxes = boxes_from_json()
stats, w = L["report"](surface, boxes)
print("stats", stats)
clusters(surface, surface.dark & (w < 0.4), "HAZE: dark surface still under open sky")
clusters(surface, surface.lit & (w > 0.4), "BLACK: daylit surface inside a volume")
a, b = surface.edges[:, 0], surface.edges[:, 1]
length = np.linalg.norm(surface.p[a] - surface.p[b], axis=1)
jump = np.abs(w[a] - w[b])
hard = np.zeros(len(surface.p), bool)
hard[a[(jump > 0.5) & (jump / np.maximum(length, 0.05) > 1.5)]] = True
clusters(surface, hard, "HARD EDGE")

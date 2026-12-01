"""Pull the probe volume boxes back from daylit and half-lit outer surfaces (dark specks on the outside).

    blender --background --factory-startup --python trim_leaks.py

A vertex may receive at most THRESHOLD of a volume's darkening when it is daylit; half-lit surface (1.2-3.2 m of air
from daylight) may receive a share that ramps up with that distance, plus SLACK. For every vertex over its share the
nearest box face is moved inward. Several SLACK values are tried on the same starting boxes (env SLACKS="0.15,0.3,0.5");
the mildest one that keeps >= MIN_DARK of the deep surface fully dark and <= MAX_OPEN of it under open sky is written to
volumes.json (backup: _scratch/volumes_before_trim.json), else the one with the most dark coverage.
"""
import copy, json, os, shutil
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
src = open(os.path.join(HERE, "lighting.py"), encoding="utf-8").read()
L = {"__file__": os.path.join(HERE, "lighting.py"), "__name__": "lib"}
exec(compile(src, "lighting", "exec"), L)
PIVOT, weight = L["PIVOT"], L["weight"]

THRESHOLD = 0.08      # share of a volume's darkening a daylit surface may still receive
MIN_SIZE = 0.6        # a box never gets thinner than this (m)
SLACKS = [float(s) for s in os.environ.get("SLACKS", "0.15,0.3,0.5").split(",")]
MIN_DARK, MAX_OPEN = 0.95, 0.01

path = os.path.join(HERE, "volumes.json")
os.makedirs(os.path.join(HERE, "_scratch"), exist_ok=True)
backup = os.path.join(HERE, "_scratch", "volumes_before_trim.json")
if not os.path.exists(backup):
    shutil.copy(path, backup)
data = json.load(open(path))

# one entry per distinct box; boxes shared by two sections are changed in both
unique = {}
for section in data["sections"].values():
    for b in section["boxes"]:
        unique.setdefault((tuple(b["center"]), tuple(b["size"])), []).append(b)
start = []
for key, copies in unique.items():
    b = copies[0]
    half = np.array(b["size"], np.float64) / 2
    start.append({"idx": [(s, section["boxes"].index(c)) for s, section in data["sections"].items() for c in section["boxes"]
                          if any(c is x for x in copies)],
                  "mid": np.array(b["center"], np.float64) + PIVOT, "axes": np.array(b["axes"], np.float64),
                  "lo": -half, "hi": half.copy(), "lerp": b["lerp"] / 100})

surface = L["Surface"]()
half_lit = ~surface.lit & ~surface.dark & (surface.p[:, 2] > -0.5)       # 1.2-3.2 m of air from daylight
outer = (surface.lit & (surface.p[:, 2] > -0.5)) | half_lit
print("outer surface vertices", int(outer.sum()), "of which half-light", int(half_lit.sum()), flush=True)
ramp = np.clip((surface.d - L["NEAR"]) / (L["FAR"] - L["NEAR"]), 0, 1)


def tup(it):
    return (it["mid"], it["axes"], it["lo"], it["hi"], it["lerp"])


def run(slack):
    allowed_w = np.full(len(surface.p), THRESHOLD, np.float32)
    allowed_w[half_lit] = np.maximum(THRESHOLD, ramp[half_lit] + slack)
    items = copy.deepcopy(start)
    trimmed = 0
    for it in items:
        near = np.nonzero(outer & (np.linalg.norm(surface.p - it["mid"], axis=1) < 18))[0]
        for _ in range(600):
            w = weight(surface.p[near], tup(it))
            over = w - allowed_w[near]
            bad = near[over > 0]
            if not len(bad):
                break
            worst = bad[np.argmax(over[over > 0])]
            q = (surface.p[worst] - it["mid"]) @ it["axes"].T
            margins = np.concatenate([q - it["lo"], it["hi"] - q])      # six faces
            face = int(np.argmin(margins))
            axis = face % 3
            allowed = allowed_w[worst] * it["lerp"] - 0.03              # hard faces end 3 cm beyond the vertex
            if face < 3:
                it["lo"][axis] = q[axis] - allowed
            else:
                it["hi"][axis] = q[axis] + allowed
            if it["hi"][axis] - it["lo"][axis] < MIN_SIZE:
                it["hi"][axis] = max(it["hi"][axis], it["lo"][axis] + MIN_SIZE)
                break
            trimmed += 1
    stats, _ = L["report"](surface, [tup(it) for it in items])
    print("slack %.2f: trimmed %d faces  %s" % (slack, trimmed, stats), flush=True)
    return items, stats


results = [(s,) + run(s) for s in SLACKS]
good = [r for r in results if r[2]["dark_surface_fully_dark"] >= MIN_DARK and r[2]["dark_surface_still_open_sky"] <= MAX_OPEN]
slack, items, stats = good[0] if good else max(results, key=lambda r: r[2]["dark_surface_fully_dark"])
print("chosen slack", slack, "(meets the coverage targets)" if good else "(no slack meets the coverage targets)", flush=True)

for it in items:
    centre = it["mid"] + ((it["lo"] + it["hi"]) / 2) @ it["axes"]
    size = it["hi"] - it["lo"]
    for s, n in it["idx"]:
        b = data["sections"][s]["boxes"][n]
        b["center"] = (centre - PIVOT).round(4).tolist()
        b["size"] = size.round(4).tolist()
data["stats"] = stats
json.dump(data, open(path, "w"), indent=1)
print("volumes.json rewritten")

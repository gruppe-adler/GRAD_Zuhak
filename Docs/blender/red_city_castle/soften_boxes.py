"""Longer fades where the user asked for them (barrels named *increase_lerp*), plus a look at one wall spot.

    blender --background --factory-startup --python soften_boxes.py

Every box whose fade crosses surface near such a barrel is regrown around the same middle with the longest fade
that still keeps the surrounding dark surface dark (a fade of L metres only reaches full darkness on surface that is
at least 0.85 L inside every face of the box, so the box has to grow with it) and spares daylit surface.
Rewrites volumes.json (backup: _scratch/volumes_before_soften.json); run trim_leaks.py afterwards.
"""
import json, os, shutil
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
src = open(os.path.join(HERE, "lighting.py"), encoding="utf-8").read()
L = {"__file__": os.path.join(HERE, "lighting.py"), "__name__": "lib"}
exec(compile(src, "lighting", "exec"), L)
PIVOT, weight, FULL, grow = L["PIVOT"], L["weight"], L["FULL"], L["grow"]
msrc = open(os.path.join(HERE, "markers.py")).read().split("def main")[0]
M = {"__file__": os.path.join(HERE, "markers.py"), "__name__": "m"}
exec(compile(msrc, "markers.py", "exec"), M)
MARKERS = M["MARKERS"]

FADES = (5.0, 4.0, 3.0, 2.5, 2.0)          # metres, longest first
LIMIT = (10.0, 8.0, 7.0)                    # largest half size per axis for the long fades
KEEP = 0.03                                 # dark surface around the box may lose this share of "fully dark"

path = os.path.join(HERE, "volumes.json")
backup = os.path.join(HERE, "_scratch", "volumes_before_soften.json")
if not os.path.exists(backup):
    shutil.copy(path, backup)
data = json.load(open(path))
unique = {}
labels = {}
for letter, section in data["sections"].items():
    for n, b in enumerate(section["boxes"]):
        key = (tuple(b["center"]), tuple(b["size"]))
        unique.setdefault(key, []).append(b)
        labels.setdefault(key, "%s#%d" % (letter, n))
items = []
for key, copies in unique.items():
    b = copies[0]
    half = np.array(b["size"], np.float64) / 2
    items.append({"copies": copies, "label": labels[key], "mid": np.array(b["center"], np.float64) + PIVOT,
                  "axes": np.array(b["axes"], np.float64), "lo": -half, "hi": half.copy(), "lerp": b["lerp"] / 100})

surface = L["Surface"]()
outer = np.nonzero(surface.lit & (surface.p[:, 2] > -0.5))[0]
dark = np.nonzero(surface.dark)[0]


def tup(it):
    return (it["mid"], it["axes"], it["lo"], it["hi"], it["lerp"])


def weights(its):
    w = np.zeros(len(surface.p), np.float32)
    for it in its:
        near = np.nonzero(np.linalg.norm(surface.p - it["mid"], axis=1) < 24)[0]
        w[near] = np.maximum(w[near], weight(surface.p[near], tup(it)))
    return w


w0 = weights(items)

# ---- the wall spot: what is darkened right at the barrel?
p = np.array(MARKERS["tiny_black_triangle_at_wall"])
near = np.nonzero((np.linalg.norm(surface.p - p, axis=1) < 2.5) & (w0 > 0.3))[0]
print("\n=== tiny_black_triangle_at_wall: %d vertices within 2.5 m with weight > 0.3" % len(near))
cls = lambda i: "daylit" if surface.lit[i] else ("dark" if surface.dark[i] else "half-light")
for i in near[:25]:
    owner = max(items, key=lambda it: float(weight(surface.p[i:i + 1], tup(it))[0]))
    print("   plan (%.1f %.1f %.1f)  %-10s daylight %.1f m  w %.2f  box %s lerp %d cm"
          % (*surface.p[i], cls(i), surface.d[i], w0[i], owner["label"], round(owner["lerp"] * 100)), flush=True)

# ---- longer fades
targets = []
for name, pos in MARKERS.items():
    if "increase_lerp" not in name:
        continue
    pos = np.array(pos)
    close = np.nonzero(np.linalg.norm(surface.p - pos, axis=1) < 3.0)[0]
    for it in items:
        ww = weight(surface.p[close], tup(it))
        if ((ww > 0.02) & (ww < 0.98)).any() and not any(it is t[1] for t in targets):
            targets.append((name, it))
print("\nboxes to soften:", [(n, it["label"]) for n, it in targets], flush=True)

for name, it in targets:
    region = dark[np.linalg.norm(surface.p[dark] - it["mid"], axis=1) < 16]
    before = float((w0[region] >= FULL).mean()) if len(region) else 1.0
    ids = np.nonzero(np.linalg.norm(surface.p - it["mid"], axis=1) < 26)[0]
    chosen = None
    for fade in FADES:
        if fade <= it["lerp"] + 0.01:
            break
        box = grow(surface, ids, it["mid"].copy(), it["axes"], fade, LIMIT)
        if box is None:
            print("  %s (%s): fade %.1f m: daylit surface in the way" % (it["label"], name, fade), flush=True)
            continue
        seed, axes, lo, hi, lerp = box
        trial = dict(it, mid=seed + ((lo + hi) / 2) @ axes, lo=-(hi - lo) / 2, hi=(hi - lo) / 2, lerp=fade)
        wt = weights([trial if x is it else x for x in items])
        after = float((wt[region] >= FULL).mean()) if len(region) else 1.0
        leaks = int((wt[outer] > 0.25).sum())
        print("  %s (%s): fade %.1f m  box %s  dark here %.2f -> %.2f  daylit w>0.25: %d"
              % (it["label"], name, fade, np.round(hi - lo, 1).tolist(), before, after, leaks), flush=True)
        if after >= before - KEEP and leaks == 0:
            chosen = trial
            break
    if chosen is None:
        print("  %s (%s): no longer fade fits without losing darkness or lighting the outside" % (it["label"], name), flush=True)
        continue
    it.update(mid=chosen["mid"], lo=chosen["lo"], hi=chosen["hi"], lerp=chosen["lerp"])
    w0 = weights(items)
    print("  -> %s now fades over %.1f m" % (it["label"], it["lerp"]), flush=True)

for it in items:
    centre = it["mid"] + ((it["lo"] + it["hi"]) / 2) @ it["axes"]
    half = (it["hi"] - it["lo"]) / 2
    for b in it["copies"]:
        b["center"] = (centre - PIVOT).round(4).tolist()
        b["size"] = (half * 2).round(4).tolist()
        b["lerp"] = int(round(it["lerp"] * 100))
stats, _ = L["report"](surface, [tup(it) for it in items])
data["stats"] = stats
json.dump(data, open(path, "w"), indent=1)
print("\nafter:", stats, "\nvolumes.json rewritten", flush=True)

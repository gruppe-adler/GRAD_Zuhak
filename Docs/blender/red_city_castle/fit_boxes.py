"""Fit the probe volume boxes to what may and may not be darkened (replaces trim_leaks.py).

    blender --background --factory-startup --python fit_boxes.py

Constraint per surface point (the share of a volume's darkening it may receive). Points are the mesh corners AND
samples inside every triangle (a box can cut through a large triangle whose corners all lie outside it):
  daylit      (< NEAR_FIT m of air from daylight)               THRESHOLD
  half-light  (NEAR_FIT .. FAR m)                               ramp with the distance from daylight + SLACK
  dark        (> FAR m)                                         no limit
1. Every box is pulled in where it breaks the constraint, then every face is pushed outward as far as it allows.
2. A box face is a plane through the whole box, so one blocking point can cut off a lot of deep surface. Gaps (surface
   that is far too light for its distance from daylight) are therefore filled with extra boxes grown under the same
   constraint, entrance boxes with a longer fade so the darkness ramps in from the doorway.
Several SLACK values may be tried (env SLACKS="0,0.2"); the smallest one that keeps >= MIN_DARK of the deep surface fully
dark and <= MAX_OPEN of it under open sky is written to volumes.json (backup of the input: _scratch/volumes_before_fit.json).
"""
import copy, json, os, shutil
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
src = open(os.path.join(HERE, "lighting.py"), encoding="utf-8").read()
L = {"__file__": os.path.join(HERE, "lighting.py"), "__name__": "lib"}
exec(compile(src, "lighting", "exec"), L)
PIVOT, CUTS, SECTIONS = L["PIVOT"], L["CUTS"], L["SECTIONS"]

THRESHOLD = 0.08
NEAR_FIT, FAR_FIT = float(os.environ.get("NEAR_FIT", "0.5")), float(os.environ.get("FAR_FIT", "2.2"))
MIN_LERP = float(os.environ.get("MIN_LERP", "0.8"))      # no hard-faced boxes: they cut a straight line across visible surface
MIN_SIZE = 0.6
MAX_SIZE = np.array([24.0, 18.0, 14.0])                     # largest box (full size per axis, m)
GROW_STEP, GROW_STEPS = 0.2, 18
SLACKS = [float(s) for s in os.environ.get("SLACKS", "0.0").split(",")]
MIN_DARK, MAX_OPEN = 0.96, 0.01
FILL_FADES = tuple(float(x) for x in os.environ.get("FILL_FADES", "1.8,0.8").split(","))   # fades tried for gap-filling boxes (m)
FILL_SEEDS, FILL_ROUNDS, FILL_MIN_GAIN, SECTION_CAP = 10, 90, 8, 38

path = os.path.join(HERE, "volumes.json")
os.makedirs(os.path.join(HERE, "_scratch"), exist_ok=True)
backup = os.path.join(HERE, "_scratch", "volumes_before_fit.json")
if os.environ.get("KEEP_BACKUP") != "1" or not os.path.exists(backup):
    shutil.copy(path, backup)
data = json.load(open(path))

unique = {}
for letter, section in data["sections"].items():
    for n, b in enumerate(section["boxes"]):
        unique.setdefault((tuple(b["center"]), tuple(b["size"])), []).append((letter, n))
start = []
for key, where in unique.items():
    b = data["sections"][where[0][0]]["boxes"][where[0][1]]
    half = np.array(b["size"], np.float64) / 2
    start.append({"idx": where, "mid": np.array(b["center"], np.float64) + PIVOT, "axes": np.array(b["axes"], np.float64),
                  "lo": -half, "hi": half.copy(), "lerp": b["lerp"] / 100, "ev": b["ev"]})

surface = L["Surface"]()
P = np.concatenate([surface.sp, surface.p])
D = np.concatenate([surface.sd, surface.d])
above_ground = P[:, 2] > -0.5
lit_pts = (D < NEAR_FIT) & above_ground
half_pts = (D >= NEAR_FIT) & (D <= L["FAR"]) & above_ground
constrained = np.nonzero(lit_pts | half_pts)[0]
ramp = np.clip((D - NEAR_FIT) / (FAR_FIT - NEAR_FIT), 0, 1)
REACH = float(np.linalg.norm(MAX_SIZE) / 2 + 2)
print("constrained points", len(constrained), "(daylit %d, half-light %d)" % (int(lit_pts.sum()), int(half_pts.sum())), flush=True)

# surface corners that should be dark (or partly dark) by their distance from daylight
V, VD = surface.p, surface.d
want_mask = (VD >= NEAR_FIT) & (VD < 90) & (V[:, 2] > -0.5)
target = np.where(VD >= L["FAR"], L["FULL"], np.clip((VD - NEAR_FIT) / (FAR_FIT - NEAR_FIT), 0, 1) * L["FULL"])


def tup(it):
    return (it["mid"], it["axes"], it["lo"], it["hi"], it["lerp"])


def wq(Q, lo, hi, lerp):
    depth = np.minimum(Q - lo, hi - Q).min(axis=1)
    if lerp <= 0:
        return (depth > 0).astype(np.float32)
    return np.clip(depth / lerp, 0, 1)


def local(it, allowed):
    near = constrained[np.linalg.norm(P[constrained] - it["mid"], axis=1) < REACH]
    return (P[near] - it["mid"]) @ it["axes"].T, allowed[near]


def pull_in(it, Q, lim):
    count = 0
    lerp = it["lerp"]
    for _ in range(800):
        over = wq(Q, it["lo"], it["hi"], lerp) - lim
        if not (over > 0).any():
            break
        worst = int(np.argmax(over))
        q = Q[worst]
        face = int(np.argmin(np.concatenate([q - it["lo"], it["hi"] - q])))
        axis = face % 3
        keep = lim[worst] * lerp - 0.03
        if face < 3:
            it["lo"][axis] = q[axis] - keep
        else:
            it["hi"][axis] = q[axis] + keep
        if it["hi"][axis] - it["lo"][axis] < MIN_SIZE:
            it["hi"][axis] = it["lo"][axis] + MIN_SIZE
            break
        count += 1
    return count


def push_out(it, Q, lim):
    count = 0
    lerp = it["lerp"]
    for _ in range(2):
        for face in range(6):
            axis = face % 3
            sign = -1.0 if face < 3 else 1.0
            for _ in range(GROW_STEPS):
                if it["hi"][axis] - it["lo"][axis] + GROW_STEP > MAX_SIZE[axis]:
                    break
                pos = it["lo"][axis] if face < 3 else it["hi"][axis]
                # only points near the moving face can change: within the fade inside, and the slab outside
                rel = sign * (Q[:, axis] - pos)
                band = np.nonzero((rel > -lerp - 0.05) & (rel < GROW_STEP + 0.05))[0]
                if face < 3:
                    it["lo"][axis] -= GROW_STEP
                else:
                    it["hi"][axis] += GROW_STEP
                if len(band) and (wq(Q[band], it["lo"], it["hi"], lerp) > lim[band]).any():
                    if face < 3:
                        it["lo"][axis] += GROW_STEP
                    else:
                        it["hi"][axis] -= GROW_STEP
                    break
                count += 1
    return count


def faces_clear(it, Q, margin=2.0):
    """True when no daylit / half-light point lies within `margin` m of the box surface: a hard face there cannot be seen."""
    depth = np.minimum(Q - it["lo"], it["hi"] - Q).min(axis=1)
    return not (np.abs(depth) < margin).any()


def sections_of(it):
    lo, hi, axes, mid = it["lo"], it["hi"], it["axes"], it["mid"]
    corners = np.array([[x, y, z] for x in (lo[0], hi[0]) for y in (lo[1], hi[1]) for z in (lo[2], hi[2])]) @ axes + mid
    edges_x = [-1e9, *CUTS, 1e9]
    return [SECTIONS[k] for k in range(len(SECTIONS)) if corners[:, 0].max() > edges_x[k] and corners[:, 0].min() < edges_x[k + 1]]


def weights_on(items, pts):
    w = np.zeros(len(pts), np.float32)
    for it in items:
        near = np.nonzero(np.linalg.norm(pts - it["mid"], axis=1) < REACH)[0]
        if len(near):
            w[near] = np.maximum(w[near], wq((pts[near] - it["mid"]) @ it["axes"].T, it["lo"], it["hi"], it["lerp"]))
    return w


def fill(items, allowed, rng):
    """Add boxes where surface is far too light for its distance from daylight."""
    w = weights_on(items, V)
    used = {s: 0 for s in SECTIONS}
    for it in items:
        for s in sections_of(it):
            used[s] += 1
    added = 0
    for round_ in range(FILL_ROUNDS):
        gaps = np.nonzero(want_mask & (w < target - 0.25))[0]
        if len(gaps) < FILL_MIN_GAIN:
            break
        best = None
        for s in rng.choice(gaps, min(FILL_SEEDS, len(gaps)), replace=False):
            point = V[s] + surface.n[s] * 0.9                           # the middle of the passage, not the wall
            axes = L["orientation"](point)
            for fade in FILL_FADES + (0.0,):
                half = max(0.5, fade * 0.35)
                it = {"idx": None, "mid": point.copy(), "axes": axes, "lo": np.full(3, -half), "hi": np.full(3, half),
                      "lerp": fade, "ev": 0.0}
                Q, lim = local(it, allowed)
                if (wq(Q, it["lo"], it["hi"], fade) > lim).any():
                    continue
                push_out(it, Q, lim)
                if fade == 0.0 and not faces_clear(it, Q):
                    continue
                near = np.nonzero(np.linalg.norm(V[gaps] - point, axis=1) < REACH)[0]
                if not len(near):
                    continue
                wn = wq((V[gaps[near]] - point) @ axes.T, it["lo"], it["hi"], fade)
                gain = int((wn > w[gaps[near]] + 0.25).sum())
                if any(used[x] >= SECTION_CAP for x in sections_of(it)):
                    continue
                if best is None or gain > best[0]:
                    best = (gain, it)
        if best is None or best[0] < FILL_MIN_GAIN:
            rng.shuffle(gaps)       # try other places next round; stop when nothing helps for a few rounds
            if round_ > 6 and best is None:
                break
            continue
        it = best[1]
        # the exposure by how deep the surfaces are that the new box darkens
        it["ev"] = L["volume_ev"](surface, tup(it))
        items.append(it)
        for x in sections_of(it):
            used[x] += 1
        w = np.maximum(w, weights_on([it], V))
        added += 1
    return added


def run(slack):
    allowed = np.full(len(P), THRESHOLD, np.float32)
    allowed[half_pts] = np.maximum(THRESHOLD, ramp[half_pts] + slack)
    items = copy.deepcopy(start)
    pulled = pushed = 0
    hardened = 0
    for it in items:
        was_hard = it["lerp"] <= 0
        it["lerp"] = max(it["lerp"], MIN_LERP)
        Q, lim = local(it, allowed)
        pulled += pull_in(it, Q, lim)
        pushed += push_out(it, Q, lim)
        if was_hard and faces_clear(it, Q):          # a hard face deep in the rock is invisible and covers more
            it["lerp"] = 0.0
            pushed += push_out(it, Q, lim)
            hardened += 1
    print("  boxes that keep hard faces (invisible, deep inside):", hardened, flush=True)
    before, _ = L["report"](surface, [tup(it) for it in items])
    added = fill(items, allowed, np.random.default_rng(11))
    stats, _ = L["report"](surface, [tup(it) for it in items])
    w = weights_on(items, P)
    # hard edges that a player can see: a jump in darkness over a short stretch of surface that is not deep inside
    wv = weights_on(items, V)
    ea, eb = surface.edges[:, 0], surface.edges[:, 1]
    length = np.linalg.norm(V[ea] - V[eb], axis=1)
    jump = np.abs(wv[ea] - wv[eb])
    seen = (np.minimum(VD[ea], VD[eb]) < 4.0) & (V[ea, 2] > -0.5)
    stats["visible_hard_edge_metres"] = round(float(length[(jump > 0.5) & (jump / np.maximum(length, 0.05) > 1.5) & seen].sum() / 2), 1)
    stats["daylit_points_over_0.25"] = int((w[lit_pts] > 0.25).sum())
    stats["daylit_points_over_0.1"] = int((w[lit_pts] > 0.1).sum())
    print("slack %.2f: pulled %d, pushed %d steps; before filling %s" % (slack, pulled, pushed, before), flush=True)
    print("   filled with %d new boxes: %s" % (added, stats), flush=True)
    return items, stats


results = [(s,) + run(s) for s in SLACKS]
good = [r for r in results if r[2]["dark_surface_fully_dark"] >= MIN_DARK and r[2]["dark_surface_still_open_sky"] <= MAX_OPEN]
slack, items, stats = good[0] if good else max(results, key=lambda r: r[2]["dark_surface_fully_dark"])
print("chosen slack", slack, "(meets the coverage targets)" if good else "(no slack meets the coverage targets)", flush=True)

# the exposure of every box by the depth of the surface it darkens (EV_BY_DEPTH in lighting.py)
for it in items:
    it["ev"] = L["volume_ev"](surface, tup(it))
print("volumes by Ev:", {v: [i["ev"] for i in items].count(v) for v in sorted({i["ev"] for i in items})}, flush=True)

# write back: existing boxes keep their place in their sections, new ones go into every section they touch
for section in data["sections"].values():
    section["boxes"] = []
fresh = json.load(open(backup))
originals = {(l, n): b for l, s in fresh["sections"].items() for n, b in enumerate(s["boxes"])}
for it in items:
    centre = it["mid"] + ((it["lo"] + it["hi"]) / 2) @ it["axes"]
    entry = {"center": (centre - PIVOT).round(4).tolist(), "axes": it["axes"].round(6).tolist(),
             "size": (it["hi"] - it["lo"]).round(4).tolist(), "lerp": int(round(it["lerp"] * 100)),
             "ev": it["ev"], "far_ev": 0}
    if it["idx"]:
        entry["far_ev"] = originals[it["idx"][0]].get("far_ev", 0)
    # a box belongs to the models it started in plus any it has grown into
    for letter in sorted({l for l, n in (it["idx"] or [])} | set(sections_of(it))):
        data["sections"][letter]["boxes"].append(dict(entry))
for letter, section in data["sections"].items():
    print("section", letter, "now", len(section["boxes"]), "boxes")
data["stats"] = stats
json.dump(data, open(path, "w"), indent=1)
print("volumes.json rewritten")

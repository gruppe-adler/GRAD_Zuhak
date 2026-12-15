"""Dirt walls, step 2c: blend the maps of every piece into one shared pattern towards its two ends (see dw_ends.py).

  blender -b --factory-startup --python-exit-code 1 -P blend_ends.py -- <work_dir> profile
  blender -b --factory-startup --python-exit-code 1 -P blend_ends.py -- <work_dir> apply [--only Long,Short_Breached]

The first run measures how dirty a wall usually is at each height (dirt_profile.json). The second reads the maps from
<work_dir>/../work_maps_orig (copied there on first use, so it can be repeated) and writes the blended ones to
<work_dir>. The textures of the pieces stay what they are in the middle.
"""
import json
import os
import shutil
import sys

import bpy
import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import dw_ends as ends

args = sys.argv[sys.argv.index("--") + 1:]
WORK, MODE = args[0], args[1]
ONLY = args[args.index("--only") + 1].split(",") if "--only" in args else None
ORIG = os.path.join(os.path.dirname(os.path.normpath(WORK)), "work_maps_orig")
PROFILE = f"{WORK}/dirt_profile.json"
INTACT = ("Long", "LongB", "Short", "ShortB", "Round", "XS", "XSB", "XSC", "Gate")


def log(m):
    print("[ENDS]", m, flush=True)


def body_span(me):
    x = [v.co.x for v in me.vertices if 0.3 < v.co.z < 2.0]
    return float(np.percentile(x, 0.5)), float(np.percentile(x, 99.5))


def raster(ob, values, size, bleed):
    """Per-corner values (triangles x 3 x channels) painted into the UV square (as in texture_dirt_walls.py)."""
    uv = np.empty(len(ob.data.loops) * 2, np.float32)
    ob.data.uv_layers[0].data.foreach_get("uv", uv)
    tri_uv = uv.reshape(-1, 3, 2) * size
    img = np.zeros((size, size, values.shape[2]), np.float32)
    filled = np.zeros((size, size), bool)
    for p, w in zip(tri_uv, values):
        lo = np.clip(np.floor(p.min(axis=0)).astype(int) - 1, 0, size - 1)
        hi = np.clip(np.ceil(p.max(axis=0)).astype(int) + 1, 0, size - 1)
        xs, ys = np.meshgrid(np.arange(lo[0], hi[0] + 1) + 0.5, np.arange(lo[1], hi[1] + 1) + 0.5)
        d = (p[1, 1] - p[2, 1]) * (p[0, 0] - p[2, 0]) + (p[2, 0] - p[1, 0]) * (p[0, 1] - p[2, 1])
        if abs(d) < 1e-9:
            continue
        l0 = ((p[1, 1] - p[2, 1]) * (xs - p[2, 0]) + (p[2, 0] - p[1, 0]) * (ys - p[2, 1])) / d
        l1 = ((p[2, 1] - p[0, 1]) * (xs - p[2, 0]) + (p[0, 0] - p[2, 0]) * (ys - p[2, 1])) / d
        l2 = 1 - l0 - l1
        inside = (l0 >= -0.02) & (l1 >= -0.02) & (l2 >= -0.02)
        if not inside.any():
            continue
        iy, ix = (ys[inside] - 0.5).astype(int), (xs[inside] - 0.5).astype(int)
        img[iy, ix] = np.outer(l0[inside], w[0]) + np.outer(l1[inside], w[1]) + np.outer(l2[inside], w[2])
        filled[iy, ix] = True
    for _ in range(bleed):
        for axis, step in ((0, 1), (0, -1), (1, 1), (1, -1)):
            grow = ~filled & np.roll(filled, step, axis)
            img[grow] = np.roll(img, step, axis)[grow]
            filled |= grow
    return img, filled


def positions(ob, size):
    """x, y, z of every texel of the map (and which texels belong to the mesh)."""
    me = ob.data
    assert len(me.loops) == 3 * len(me.polygons), ob.name
    vert = np.empty(len(me.loops), np.int32)
    me.loops.foreach_get("vertex_index", vert)
    co = np.empty(len(me.vertices) * 3, np.float32)
    me.vertices.foreach_get("co", co)
    return raster(ob, co.reshape(-1, 3)[vert].reshape(-1, 3, 3), size, 4)


def read(path):
    img = bpy.data.images.load(path)
    img.colorspace_settings.name = "Non-Color"
    img.alpha_mode = "CHANNEL_PACKED"
    w, h = img.size
    a = np.empty(w * h * 4, np.float32)
    img.pixels.foreach_get(a)
    bpy.data.images.remove(img)
    return a.reshape(h, w, 4)


def write(path, data):
    h, w = data.shape[:2]
    img = bpy.data.images.new("out", w, h, alpha=True)
    img.colorspace_settings.name = "Non-Color"
    img.alpha_mode = "CHANNEL_PACKED"
    img.pixels.foreach_set(np.clip(data, 0, 1).astype(np.float32).ravel())
    img.filepath_raw = path
    img.file_format = "TIFF"
    img.save()
    bpy.data.images.remove(img)


def halve(a):
    h = a.shape[0] // 2
    return a.reshape(h, 2, h, 2, -1).mean(axis=(1, 3))


bpy.ops.wm.open_mainfile(filepath=f"{WORK}/DirtWall_textured.blend")
objects = {o.name[len("DirtWall_"):]: o for o in bpy.data.objects if o.name.startswith("DirtWall_")}
spans = {k: body_span(o.data) for k, o in objects.items() if "_" not in k}

if MODE == "profile":
    bins = np.linspace(0, 2.7, 28)
    total, count = np.zeros(len(bins) - 1), np.zeros(len(bins) - 1)
    for key in INTACT:
        if key not in objects:
            continue
        ob = objects[key]
        dirt = read(f"{ORIG}/DirtWall_{key}_DIRT.tif" if os.path.exists(ORIG) else f"{WORK}/DirtWall_{key}_DIRT.tif")
        size = dirt.shape[0]
        pos, filled = positions(ob, size)
        lo, hi = spans[key]
        inner = filled & (ends.end_distance(pos[..., 0], lo, hi) > 1.0) & (np.abs(pos[..., 1]) < 0.6)
        idx = np.clip(np.digitize(pos[..., 2][inner], bins) - 1, 0, len(bins) - 2)
        total += np.bincount(idx, dirt[..., 0][inner], len(bins) - 1)
        count += np.bincount(idx, minlength=len(bins) - 1)
        log(f"profile {key}: {inner.sum()} texels")
    centres = (bins[:-1] + bins[1:]) / 2
    prof = np.where(count > 0, total / np.maximum(count, 1), np.nan)
    ok = np.isfinite(prof)
    json.dump({"z": centres[ok].tolist(), "dirt": prof[ok].tolist()}, open(PROFILE, "w"), indent=1)
    log("profile " + " ".join(f"{v:.2f}" for v in prof[ok]))
    sys.exit(0)

profile = json.load(open(PROFILE))
os.makedirs(ORIG, exist_ok=True)
for key, ob in sorted(objects.items()):
    if ONLY and key not in ONLY:
        continue
    names = {kind: f"DirtWall_{key}_{kind}.tif" for kind in ("MASK", "DIRT", "NMO")}
    for kind, name in names.items():           # the untouched maps, kept the first time
        if not os.path.exists(f"{ORIG}/{name}"):
            shutil.copy(f"{WORK}/{name}", f"{ORIG}/{name}")
    mask, dirt, nmo = (read(f"{ORIG}/{names[k]}") for k in ("MASK", "DIRT", "NMO"))
    big = nmo.shape[0]
    pos, filled = positions(ob, big)
    lo, hi = spans[key.split("_")[0]]
    d = ends.end_distance(pos[..., 0], lo, hi)

    # normals and occlusion: flat towards the end
    w = np.where(filled, ends.weight(d, ends.FADE_MAP), 0.0)[..., None]
    nmo[..., 0:2] = nmo[..., 0:2] * (1 - w) + 0.5 * w
    nmo[..., 3:4] = nmo[..., 3:4] * (1 - w) + 0.92 * w

    if key.startswith("Plaster"):              # smooth render: its mask is wear at the foot, its dirt is its own
        write(f"{WORK}/{names['NMO']}", nmo)
        log(f"{key}: normals only")
        continue

    # mask and dirt at their own size
    if mask.shape[0] != big:
        pos, filled, d = halve(pos), halve(filled[..., None].astype(np.float32))[..., 0] > 0.5, halve(d[..., None])[..., 0]
    w2 = np.where(filled, ends.weight(d, ends.FADE_MAP), 0.0)
    sel = w2 > 0.004
    yy, xx = np.nonzero(sel)
    plates = ends.canonical_plates(d[sel], pos[..., 1][sel], pos[..., 2][sel])
    mask[yy, xx, 0] = mask[yy, xx, 0] * (1 - w2[sel]) + plates * w2[sel]
    shared = ends.canonical_dirt(pos[..., 2][sel], profile["z"], profile["dirt"])
    for c in range(3):
        dirt[yy, xx, c] = dirt[yy, xx, c] * (1 - w2[sel]) + shared * w2[sel]
    for kind, data in (("MASK", mask), ("DIRT", dirt), ("NMO", nmo)):
        write(f"{WORK}/{names[kind]}", data)
    log(f"{key}: {int(sel.sum())} texels blended, span {lo:.2f}..{hi:.2f}")

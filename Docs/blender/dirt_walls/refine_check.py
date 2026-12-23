"""Dirt walls, refinement: acceptance check of the FBX files.

  blender -b --factory-startup --python-exit-code 1 -P refine_check.py -- <engine dir> <export.json> [--addon <DirtWall_01 folder>] [--joints] [--part 0/4]

Per model: triangles and slots per LOD, UVs inside 0..1, no zero area UVs, slots as in the addon's xob.meta, normals outward.
Over all intact pieces: how far the faces of two pieces are apart where they meet (the step one sees at a joint).
"""
import json
import os
import re
import sys

import bpy
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree
from mathutils.geometry import barycentric_transform

a = sys.argv[sys.argv.index("--") + 1:]
DIR, EXPORT = a[0], json.load(open(a[1]))
ADDON = a[a.index("--addon") + 1] if "--addon" in a else None
SKIP = a[a.index("--skip") + 1].split(",") if "--skip" in a else []
INTACT = [k for k in (*EXPORT["models"], *EXPORT["variants"]) if "_" not in k and "Plaster" not in k and k not in SKIP]
rows, problems, faces, phase, streaks = {}, [], {}, {}, {}
only = "--joints" in a
part, parts = (int(v) for v in a[a.index("--part") + 1].split("/")) if "--part" in a else (0, 1)     # k/n: several side by side
for i, (key, model) in enumerate({**EXPORT["models"], **EXPORT["variants"]}.items()):
    if i % parts != part:
        continue
    path = f"{DIR}/DirtWall_01_{key}.fbx"
    if (only and key not in INTACT) or key in SKIP:
        continue
    if not os.path.exists(path):
        problems.append(f"{key}: no FBX")
        continue
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.fbx(filepath=path)
    lods = sorted((o for o in bpy.data.objects if re.search(r"_LOD\d", o.name)), key=lambda o: o.name)
    cols = [o for o in bpy.data.objects if o not in lods and o.type == "MESH"]
    names = [m.name.split(".")[0].replace(f"DirtWall_01_{key}_", "") for m in lods[0].data.materials]
    for o in lods:
        me = o.data
        mat = np.empty(len(me.polygons), np.int32)
        me.polygons.foreach_get("material_index", mat)
        per = np.bincount(mat, minlength=len(names))
        if per.max() > 65000 or (o is lods[0] and per.min() == 0):
            problems.append(f"{o.name}: triangles per slot {per}")
        if any(len(p.vertices) != 3 for p in me.polygons):
            problems.append(f"{o.name}: not triangles only")
        uv = np.empty(len(me.loops) * 2, np.float32)
        me.uv_layers[0].data.foreach_get("uv", uv)
        wall = np.repeat([not n.startswith("Timber") for n in np.array(names)[mat]], 3)
        t = uv.reshape(-1, 2)[wall]
        if t.min() < -0.001 or t.max() > 1.001:
            problems.append(f"{o.name}: UVs {t.min():.3f}..{t.max():.3f}")
        if o is lods[0]:
            t = uv.reshape(-1, 3, 2)
            ar = np.abs((t[:, 1, 0] - t[:, 0, 0]) * (t[:, 2, 1] - t[:, 0, 1]) - (t[:, 2, 0] - t[:, 0, 0]) * (t[:, 1, 1] - t[:, 0, 1])) / 2
            if (ar < 1e-12).mean() > 0.002:
                problems.append(f"{o.name}: {(ar < 1e-12).sum()} faces without UV area")
    if len(lods) != 5 or not cols:
        problems.append(f"{key}: {len(lods)} LODs, {len(cols)} colliders")
    if names != model["slots"]:
        problems.append(f"{key}: slots {names} != {model['slots']}")
    if ADDON:
        meta = open(f"{ADDON}/DirtWall_01_{key}.xob.meta", encoding="utf-8").read()
        want = {s.replace(f"DirtWall_01_{key}_", "") for s in re.findall(r'SourceMaterial "([^"]+)"', meta)}
        if want != set(names):
            problems.append(f"{key}: Workbench knows slots {sorted(want)}, the FBX has {names}")
        geo = set(re.findall(r"GeometryParam (\S+) \{", meta))
        if geo != {c.name for c in cols}:
            problems.append(f"{key}: Workbench knows colliders {sorted(geo)}, the FBX has {[c.name for c in cols]}")
    o = lods[0]
    me = o.data
    me.transform(o.matrix_world)
    me.calc_loop_triangles()
    co = np.array([v.co for v in me.vertices])
    tri = np.array([t.vertices for t in me.loop_triangles])
    vol = np.einsum("ij,ij->i", co[tri[:, 0]], np.cross(co[tri[:, 1]], co[tri[:, 2]])).sum() / 6
    if vol <= 0:
        problems.append(f"{key}: inside out")
    rows[key] = len(tri)
    if any(s.startswith("Broken") for s in names) and key.endswith(("_BreachedA", "_BreachedB", "_Rubble")):
        # streaks: share of the visible earth whose texture is pulled more than 2.5 times
        tu3 = np.array([[(*me.uv_layers[0].data[l].uv,) for l in t.loops] for t in me.loop_triangles])
        P1, P2 = co[tri[:, 1]] - co[tri[:, 0]], co[tri[:, 2]] - co[tri[:, 0]]
        real = np.linalg.norm(np.cross(P1, P2), axis=1)
        q1, q2 = tu3[:, 1] - tu3[:, 0], tu3[:, 2] - tu3[:, 0]
        flat = np.abs(q1[:, 0] * q2[:, 1] - q1[:, 1] * q2[:, 0]) * model["atlas_m"] ** 2
        seen = co[tri].mean(1)[:, 2] > 0.02
        pulled = real[seen & (real > 2.5 * flat)].sum() / real[seen].sum()
        streaks[key] = pulled
    body = model.get("body_m") or EXPORT["models"][key.split("_")[0]]["body_m"]
    high = co[co[:, 2] > 0.75]
    if len(high) and "--phase" in a and (high[:, 0].min() < -0.03 or high[:, 0].max() > body + 0.03):
        problems.append(f"{key}: sticks out past its ends above the heaps, {high[:, 0].min():.2f}..{high[:, 0].max():.2f} of {body}")
    base_z = EXPORT["models"][key.split("_")[0].replace("XXSF", "XXS")]["max"][2]
    if co[:, 2].max() > base_z + 0.06 or ("--phase" in a and not any(s.startswith("Timber") for s in names) and co[:, 2].max() > 2.70):
        problems.append(f"{key}: crown at {co[:, 2].max():.2f}")
    if key in INTACT:
        tree = BVHTree.FromPolygons(co.tolist(), tri.tolist())
        inset = 0.05 if key.startswith("XXS") else 0.25
        for end, plane in (("left", inset), ("right", body - inset)):
            for face, d in (("front", -1), ("back", 1)):
                # seen from in front of either face: the coordinate along the joint is the same for both
                prof, shift = [], []
                for s in (-0.02, 0.0, 0.02):
                    for z in np.arange(0.05, 2.35, 0.02):
                        hit = tree.ray_cast(Vector((plane - d * s, d * 2.0, z)), Vector((0, -d, 0)))
                        prof.append(abs(hit[0].y) if hit[0] else np.nan)
                        if hit[0] and model.get("refined", "--phase" in a) and z > 0.3:
                            loops = me.loop_triangles[hit[2]].loops
                            tu = [me.uv_layers[0].data[l].uv.to_3d() for l in loops]
                            q = barycentric_transform(hit[0], *[Vector(co[v]) for v in tri[hit[2]]], *tu)
                            m = model["atlas_m"]                      # atlas metres from the left and from the top
                            du, dv = q.x * m - (0.30 + s), (1 - q.y) * m - (2.76 - z)
                            shift.append(max(abs((du + 1) % 2 - 1), abs((dv + 1) % 2 - 1)))
                if shift:
                    phase[f"{key} {end} {face}"] = (float(np.mean(np.array(shift) > 0.004)), float(np.median(shift)))
                faces[f"{key} {end} {face}"] = (prof, end, face)
base = {}
P = np.array([p for p, _, _ in faces.values()])
print(f"[CHK] {len(rows)} models, LOD0 {sum(rows.values())} triangles in all")
# which ends can meet: a left end seen from the front meets right ends (front) and, turned round, ... every end meets every end
d = []
for i in range(len(P)):
    for j in range(i + 1, len(P)):
        d.append(np.abs(P[i] - P[j]))
d = np.array(d) * 1000
if len(d):
    print(f"[CHK] step where two pieces meet, all {len(d)} pairs of ends: median {np.nanmedian(d):.1f} mm, 95 % {np.nanquantile(d, .95):.1f} mm, 99 % {np.nanquantile(d, .99):.1f} mm")
mid = np.nanmedian(P, axis=0) if len(P) else None
for name, p in zip(faces, P):
    off = np.abs(p - mid) * 1000
    if np.nanquantile(off, 0.9) > 6:
        print(f"[CHK] {name}: 90 % within {np.nanquantile(off, .9):.0f} mm of the common face, worst at z {0.05 + 0.02 * (np.nanargmax(off) % 115):.2f}, misses {np.isnan(p).sum()}")
if streaks:
    worst = max(streaks, key=streaks.get)
    print(f"[CHK] texture pulled over 2.5 times: mean {np.mean(list(streaks.values())) * 100:.1f} % of the visible surface, worst {worst} {streaks[worst] * 100:.1f} %")
if phase:
    bad = {k: v for k, v in phase.items() if v[0] > 0.10}
    print(f"[CHK] texture phase right at {len(phase) - len(bad)} of {len(phase)} joint faces")
    for k, v in bad.items():
        print(f"[CHK] {k}: {v[0] * 100:.0f} % of the face out of phase, median {v[1] * 1000:.0f} mm")
for p in problems:
    print("[CHK] PROBLEM", p)
print("[CHK]", len(problems), "problems")

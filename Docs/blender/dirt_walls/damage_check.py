"""Dirt walls, damage states: numeric checks on the exported FBX (LOD0 of every model).

  blender -b --factory-startup --python-exit-code 1 -P damage_check.py -- <work_dir> <out.json> [<piece> ...]

Per model: open edges, non-manifold edges, islands that hang in the air, bounding box, debris on both sides of the wall,
the widest free passage for breach states (rays along Y at z 0.5 .. 1.8; the passage a soldier needs is 0.8 m wide),
and per LOD the triangles per slot (limit 65000). Per half pair: the two halves meet at the joint and add up to
the length of the full wall of the existing set.
"""
import json
import os
import sys

import bmesh
import bpy
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import damage_common as dc

args = sys.argv[sys.argv.index("--") + 1:]
WORK, OUTJSON, PIECES = args[0], args[1], args[2:]
FULL = json.load(open(os.path.join(os.path.dirname(WORK), "work", "engine", "export.json")))["models"]
result = {}
BODY = {}


def load(path):
    before = set(bpy.data.objects)
    bpy.ops.import_scene.fbx(filepath=path)
    new = [o for o in bpy.data.objects if o not in before]
    return new


def islands(bm):
    seen, out = set(), []
    for v in bm.verts:
        if v in seen:
            continue
        seen.add(v)
        stack, part = [v], [v]
        while stack:
            x = stack.pop()
            for e in x.link_edges:
                y = e.other_vert(x)
                if y not in seen:
                    seen.add(y)
                    stack.append(y)
                    part.append(y)
        out.append(part)
    return out


def hanging(parts):
    """Islands whose lowest point is above the ground and that touch no other island (clods rest on the heap or bite
    into the wall, so a touching island is held)."""
    trees = []
    for part in parts:
        verts = {v: i for i, v in enumerate(part)}
        faces = {f for v in part for f in v.link_faces}
        trees.append(BVHTree.FromPolygons([v.co.copy() for v in part], [[verts[v] for v in f.verts] for f in faces]))
    out = []
    for i, part in enumerate(parts):
        if min(v.co.z for v in part) <= 0.03:
            continue
        if not any(j != i and trees[i].overlap(trees[j]) for j in range(len(parts))):
            out.append(len(part))
    return out


def passage(ob):
    """Widest run of x (m) along which a ray along Y at every height 0.5 .. 1.8 m hits nothing."""
    me = ob.data
    tree = BVHTree.FromPolygons([v.co for v in me.vertices], [p.vertices[:] for p in me.polygons])
    xs = np.arange(min(v.co.x for v in me.vertices), max(v.co.x for v in me.vertices), 0.04)
    free = []
    for x in xs:
        ok = all(tree.ray_cast((x, -4, z), (0, 1, 0))[0] is None for z in np.arange(0.5, 1.81, 0.1))
        free.append(ok)
    best = run = 0
    for ok in free:
        run = run + 1 if ok else 0
        best = max(best, run)
    return best * 0.04


if PIECES and PIECES[0] == "--baseline":        # the same measures on existing full-wall FBX, for comparison
    for key in PIECES[1:]:
        name = f"DirtWall_01_{key}"
        objs = load(os.path.join(os.path.dirname(WORK), "work", "engine", f"{name}.fbx"))
        lod0 = next(o for o in objs if o.name.endswith("_LOD0"))
        bm = bmesh.new()
        bm.from_mesh(lod0.data)
        parts = islands(bm)
        print("[BASE]", key, "open", sum(e.is_boundary for e in bm.edges), "nonmanifold", sum(not e.is_manifold for e in bm.edges),
              "islands", len(parts), "hanging", hanging(parts), flush=True)
        bm.free()
        for o in objs:
            bpy.data.objects.remove(o)
    sys.exit(0)

for piece in PIECES:
    export = json.load(open(f"{WORK}/export_{piece}.json"))
    info = export["piece"]
    if piece in export["models"]:
        BODY[piece] = export["models"][piece]["body_m"]
    for key, model in export["models"].items():
        name = f"DirtWall_01_{key}"
        objs = load(f"{WORK}/engine/{name}.fbx")
        lod0 = next(o for o in objs if o.name.startswith(f"{name}_LOD0") or o.name == f"{name}_LOD0")
        me = lod0.data
        bm = bmesh.new()
        bm.from_mesh(me)
        open_edges = sum(e.is_boundary for e in bm.edges)
        nonman = sum(not e.is_manifold for e in bm.edges)
        parts = islands(bm)
        floating = hanging(parts)
        co = dc.mesh_arrays(me)
        lo, hi = co.min(axis=0), co.max(axis=0)
        low = co[(co[:, 2] < 0.5) & (np.abs(co[:, 1]) > 0.55)]
        left, right = int((low[:, 1] < 0).sum()), int((low[:, 1] > 0).sum())
        per_lod = {}
        for o in objs:
            if "_LOD" in o.name and o.type == "MESH":
                n = np.bincount([p.material_index for p in o.data.polygons], minlength=len(o.data.materials))
                per_lod[o.name.split("_LOD")[-1][:1]] = {"tris": int(n.sum()), "max_slot": int(n.max())}
        state = key[len(piece):]
        rec = {"open_edges": open_edges, "nonmanifold": nonman, "islands": len(parts), "floating_islands": floating,
               "min": [round(float(v), 3) for v in lo], "max": [round(float(v), 3) for v in hi],
               "debris_front_back": [left, right], "lod": per_lod, "slots": model["slots"]}
        if state in ("_BreachedA", "_BreachedB"):
            rec["free_passage_m"] = round(passage(lod0), 2)
        elif state in ("", "_Cracked", "_Rubble"):
            rec["free_passage_m"] = round(passage(lod0), 2) if state != "_Rubble" else None
        bm.free()
        result[key] = rec
        print("[CHECK]", key, json.dumps(rec), flush=True)
        for o in objs:
            bpy.data.objects.remove(o)
json.dump(result, open(OUTJSON, "w"), indent=1)

# halves: joint and total length against the full wall
for fam in ("Long", "LongB", "Round", "Short", "ShortB", "Plaster", "PlasterS"):
    for state in ("", "_Cracked", "_BreachedA", "_BreachedB", "_Rubble"):
        L, R = result.get(f"{fam}L{state}"), result.get(f"{fam}R{state}")
        if not (L and R):
            continue
        print("[PAIR]", fam + state, "left max x", L["max"][0], "right min x", R["min"][0], flush=True)
    a, b = result.get(f"{fam}L"), result.get(f"{fam}R")
    if a and b:
        full = FULL[fam]["body_m"]
        print("[PAIR]", fam, "body of the halves", BODY[fam + "L"], "+", BODY[fam + "R"], "=", round(BODY[fam + "L"] + BODY[fam + "R"], 3),
              "full wall body", full, flush=True)

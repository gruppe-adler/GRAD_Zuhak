"""Dirt walls, damage states, step 3: LODs, colliders and FBX.

  blender -b --factory-startup --python-exit-code 1 -P damage_export.py -- <work_dir> <piece> [<piece> ...]

Reads <work_dir>/DirtWall_textured_<piece>.blend (+ shapes/<piece>.json), writes <work_dir>/engine/
DirtWall_01_<piece><state>.fbx and export_<piece>.json. Same LOD chain, slot split and colliders as
export_dirt_walls.py (its functions are borrowed). Origin: the left end of the piece on the ground, length along +X:
a left half starts at its outer end, a right half at the joint (so the right half is placed at x = length of the
left half and the two bounding boxes meet exactly); XS and XXS start at their left end as the existing models do.
The end geometry fix (same crown height, faces drawn in) is applied to the OUTER end; the JOINT end is rounded
(round_joint: quarter circle in plan, crown dips), not left as a flat cut.
"""
import json
import os
import sys

import bpy
import numpy as np
from mathutils import Matrix

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import damage_common as dc
import dw_ends

WORK, PIECES = sys.argv[sys.argv.index("--") + 1], sys.argv[sys.argv.index("--") + 2:]
OUT = f"{WORK}/engine"
PREFIX = "DirtWall_01"
os.makedirs(OUT, exist_ok=True)
JOINT_RADIUS = 0.45    # m over which the joint end is drawn in to a rounded bullnose (it was a flat cut)
JOINT_FLOOR = 0.30     # fraction of the thickness left at the very end
JOINT_DIP = 0.08       # m the crown drops at the very end


def round_joint(me, joint_x, direction):
    """Round the cut end of a half: in plan a quarter circle, and the crown dips a little, so the end can run into a
    neighbour or stand at a corner without showing a flat cut."""
    n = len(me.vertices)
    co = np.empty(n * 3, np.float32)
    me.vertices.foreach_get("co", co)
    co = co.reshape(-1, 3)
    t = np.clip((co[:, 0] - joint_x) * direction / JOINT_RADIUS, 0.0, 1.0)
    p = np.sqrt(1.0 - (1.0 - t) ** 2)
    co[:, 1] *= JOINT_FLOOR + (1.0 - JOINT_FLOOR) * p
    up = dw_ends.smooth((co[:, 2] - 1.5) / 1.0)
    co[:, 2] -= JOINT_DIP * (1.0 - p) * up
    me.vertices.foreach_set("co", co.ravel())
    me.update()


def cap_to_outer(me, joint_x, direction):
    """The cut plane at the joint of a half is made of 'Broken' faces (the inside of the wall: straw fibres). Once the
    end is rounded they form a stripe down the middle of the nose that looks stitched in. Give them the outer skin
    like the rest of the nose."""
    idx = np.empty(len(me.polygons), np.int32)
    me.polygons.foreach_get("material_index", idx)
    moved = 0
    for k, poly in enumerate(me.polygons):
        if idx[k] != 1:
            continue
        along = (poly.center.x - joint_x) * direction
        if -0.06 <= along <= 0.12 and abs(poly.normal.x) > 0.2:    # only the plane itself: a breach wall further in stays 'Broken'
            idx[k] = 0
            moved += 1
    me.polygons.foreach_set("material_index", idx)
    me.update()
    return moved


E = dc.borrow("export_dirt_walls.py", {
    "LOD_RATIO", "SECTION_LIMIT", "CHUNK", "COLLIDER_TRIS", "BASE_REACH", "KINDS", "activate", "modifier", "new_object",
    "copy", "mat", "islands", "split_slots", "body_span", "trim_base", "clean_trimesh", "export_fbx", "colliders"},
    extra={"OUT": OUT, "log": lambda m: dc.log("EXP", m)})

for piece in PIECES:
    bpy.ops.wm.open_mainfile(filepath=f"{WORK}/DirtWall_textured_{piece}.blend")
    info = json.load(open(f"{WORK}/shapes/{piece}.json"))
    report = {"piece": info, "models": {}}
    atlas = json.load(open(f"{WORK}/report_{piece}.json"))
    sources = sorted((o for o in bpy.data.objects if o.name.startswith("DirtWall_")), key=lambda o: o.name)
    for o in sources:
        o.location = (0, 0, 0)
    bpy.context.view_layer.update()
    for src in sources:
        key = src.name[len("DirtWall_"):]
        state = key[len(piece):]
        name = f"{PREFIX}_{key}"
        me = src.data
        origin = info["mid"] if info["side"] > 0 else info["lo"]
        me.transform(Matrix.Translation((-origin, 0, 0)))
        length = info["xhi"] - info["xlo"]
        if state == "":
            if info["side"] <= 0:
                E.trim_base(me, length)
            else:                                           # right half: the outer end is at x = length
                E.trim_base(me, length)
        if info["side"] < 0:
            dw_ends.fix_geometry(me, 0.0, length + 20.0, 2.6)
        elif info["side"] > 0:
            dw_ends.fix_geometry(me, -20.0, length, 2.6)
        else:
            dw_ends.fix_geometry(me, 0.0, length, 2.6)
        # every end is rounded, the joint end and the outer end alike: a flat cut shows at a corner or a free end
        if info["side"] < 0:
            round_joint(me, length, -1)                      # left half: the joint is at its right end
            round_joint(me, 0.0, 1)                          # and its outer end at x = 0
            dc.log("EXP", f"{name}: {cap_to_outer(me, length, -1)} joint faces to the outer skin")
        elif info["side"] > 0:
            round_joint(me, 0.0, 1)                          # right half: the joint is at x = 0
            round_joint(me, length, -1)                      # and its outer end at x = length
            dc.log("EXP", f"{name}: {cap_to_outer(me, 0.0, 1)} joint faces to the outer skin")
        else:                                                # a column: both ends, the bullnoses must not overlap
            radius = min(JOINT_RADIUS, 0.4 * length)
            dw_ends.round_end(me, 0.0, 1, radius)
            dw_ends.round_end(me, length, -1, radius)
        slots = E.split_slots(me, name)
        me = src.data
        for a in list(me.color_attributes):
            me.color_attributes.remove(a)
        col = me.color_attributes.new("Col", "BYTE_COLOR", "CORNER")
        col.data.foreach_set("color", [1.0] * (len(me.loops) * 4))
        for a in ("stone", "straw", "thin", "spall", "soot"):
            if a in me.attributes:
                me.attributes.remove(me.attributes[a])
        assert len(me.uv_layers) == 1, (name, len(me.uv_layers))
        cols, stats, boxes = E.colliders(src, name, set())
        tris, lo, hi = E.export_fbx(name, src, len(slots), cols)
        report["models"][key] = {"atlas_m": atlas["models"][src.name]["atlas_m"], "slots": slots, "lod_tris": tris,
                                 "colliders": stats, "timber_boxes": boxes, "min": lo, "max": hi,
                                 "body_m": round(length, 3), "nmo": atlas["models"][src.name]["nmo"],
                                 "mask": atlas["models"][src.name]["mask"]}
        dc.log("EXP", f"{name}: LODs {tris}, slots {slots}, x {lo[0]:.3f}..{hi[0]:.3f}")
    json.dump(report, open(f"{WORK}/export_{piece}.json", "w"), indent=1)
dc.log("EXP", "done")

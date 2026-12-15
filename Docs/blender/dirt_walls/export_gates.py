"""Dirt walls: the wooden door leaves and the vehicle gate's frame as FBX (LOD chain and collider box each).

  blender -b --factory-startup --python-exit-code 1 -P export_gates.py -- <work_dir>

Adds Door_Wood, Door_WideL, Door_WideR and GateFrame_Wide to <work_dir>/engine/export.json ("frames", like the other
gate frames) and writes their FBX next to the walls'. Nothing is written into the addon here; write_wb.py does that.
"""
import json
import os
import sys

import bmesh
import bpy
from mathutils import Vector

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import gate_door

WORK = sys.argv[sys.argv.index("--") + 1]
OUT = f"{WORK}/engine"
PREFIX = "DirtWall_01"
LOD_RATIO = (1.0, 0.5, 0.22, 0.09, 0.035)
SECTION_LIMIT = 65000


def log(m):
    print(f"[GATES] {m}", flush=True)


def mat(name):
    return bpy.data.materials.get(name) or bpy.data.materials.new(name)


def activate(o):
    bpy.context.view_layer.update()
    for x in bpy.context.view_layer.objects:
        if x:
            x.select_set(False)
    o.select_set(True)
    bpy.context.view_layer.objects.active = o


def copy(src, name):
    o = src.copy()
    o.data = src.data.copy()
    o.name = o.data.name = name
    bpy.context.scene.collection.objects.link(o)
    return o


def box_collider(name, lo, hi):
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    bmesh.ops.scale(bm, verts=bm.verts, vec=Vector(hi) - Vector(lo))
    bmesh.ops.translate(bm, verts=bm.verts, vec=(Vector(lo) + Vector(hi)) / 2)
    bmesh.ops.triangulate(bm, faces=bm.faces[:])
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    me.materials.append(mat("Timber_col"))
    o = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(o)
    o["usage"] = "BuildingFireView"
    return o


def export_fbx(name, src, slot_count, cols, fname=None):
    lods = []
    for i, ratio in enumerate(LOD_RATIO):
        o = copy(src, f"{name}_LOD{i}")
        if ratio < 1:
            m = o.modifiers.new("m", "DECIMATE")
            m.ratio = ratio
            m.use_collapse_triangulate = True
            activate(o)
            bpy.ops.object.modifier_apply(modifier=m.name)
        lods.append(o)
    for o in lods:
        per = [0] * slot_count
        for p in o.data.polygons:
            per[p.material_index] += 1
        assert max(per) <= SECTION_LIMIT, (o.name, per)
    for x in bpy.context.view_layer.objects:
        if x:
            x.select_set(False)
    for o in lods + cols:
        o.select_set(True)
    bpy.context.view_layer.objects.active = lods[0]
    bpy.ops.export_scene.fbx(filepath=f"{OUT}/{fname or name}.fbx", use_selection=True, object_types={"MESH"},
                             use_mesh_modifiers=True, mesh_smooth_type="EDGE", add_leaf_bones=False,
                             bake_anim=False, path_mode="AUTO", use_custom_props=True)
    lo = [round(min(v.co[i] for v in lods[0].data.vertices), 3) for i in range(3)]
    hi = [round(max(v.co[i] for v in lods[0].data.vertices), 3) for i in range(3)]
    tris = [len(o.data.polygons) for o in lods]
    for o in lods + cols:
        bpy.data.objects.remove(o)
    return tris, lo, hi


def finish(o, key, slots, boxes, fname=None):
    name = f"{PREFIX}_{key}"
    for i, slot in enumerate(slots):
        o.data.materials[i] = mat(f"{name}_{slot}")
    used = {p.material_index for p in o.data.polygons}
    assert used <= set(range(len(slots))), (name, used)
    col = o.data.color_attributes.new("Col", "BYTE_COLOR", "CORNER")
    col.data.foreach_set("color", [1.0] * (len(o.data.loops) * 4))
    cols = [box_collider(f"UCX_{name}_Timber{i:02d}", lo, hi) for i, (lo, hi) in enumerate(boxes)]
    tris, lo, hi = export_fbx(name, o, len(slots), cols, fname)
    log(f"{name}: LODs {tris}, size {[round(h - l, 2) for l, h in zip(lo, hi)]}")
    bpy.data.objects.remove(o)
    return {"slots": slots, "lod_tris": tris, "colliders": {}, "timber_boxes": len(boxes), "min": lo, "max": hi}


bpy.ops.wm.read_factory_settings(use_empty=True)
os.makedirs(OUT, exist_ok=True)
report = json.load(open(f"{OUT}/export.json"))
report.setdefault("frames", {})
report["doors"] = {}
for key, leaf_key in (("Door_Wood", "Wood"), ("Door_WideL", "WideL"), ("Door_WideR", "WideR")):
    o, bounds = gate_door.leaf(leaf_key, f"{PREFIX}_{key}", flip_y=(leaf_key == "WideR"))
    report["frames"][key] = finish(o, key, ["Timber", "Iron", "TimberEnd"], [bounds])
    report["doors"][key] = {"width": gate_door.LEAVES[leaf_key]["width"]}
# The fallen leaves: the same models under the same names, but with the collider box inset at both side edges. The
# box of the standing leaf touches the frame post on the hinge side; a leaf that falls out of the frame with that box
# jams against the posts and the rough earth jambs ("glued to the bottom corner").
FALLEN_INSET = 0.05
for key, leaf_key in (("Door_Wood", "Wood"), ("Door_WideL", "WideL"), ("Door_WideR", "WideR")):
    o, bounds = gate_door.leaf(leaf_key, f"{PREFIX}_{key}", flip_y=(leaf_key == "WideR"))
    lo, hi = list(bounds[0]), list(bounds[1])
    lo[0] += FALLEN_INSET
    hi[0] -= FALLEN_INSET
    finish(o, key, ["Timber", "Iron", "TimberEnd"], [(lo, hi)], fname=f"{PREFIX}_{key}_Fallen")
o, bounds = gate_door.frame_wide(f"{PREFIX}_GateFrame_Wide")
report["frames"]["GateFrame_Wide"] = finish(o, "GateFrame_Wide", ["Timber", "Iron", "TimberEnd"], bounds)
report["wide_pivot"] = round(gate_door.wide_pivot(), 4)
json.dump(report, open(f"{OUT}/export.json", "w"), indent=1)
log("done")

"""Dirt walls, step 3: LODs, colliders and FBX.

  blender -b --factory-startup --python-exit-code 1 -P export_dirt_walls.py -- <work_dir> [--only Long,Gate]

Reads DirtWall_textured.blend, writes <work_dir>/engine/DirtWall_01_<model>.fbx and export.json. Nothing is
written into the addon here; write_wb.py does that in the right order.
Each wall's origin is its left end on the ground (as the game's own walls), length along +X. The intact,
breached and rubble models share that origin, so the damage states swap in place.
"""
import json
import math
import os
import sys

import bmesh
import bpy
import numpy as np
from mathutils import Matrix, Vector

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import dw_ends
import gate_frame

WORK = sys.argv[sys.argv.index("--") + 1]
OUT = f"{WORK}/engine"
PREFIX = "DirtWall_01"
LOD_RATIO = (1.0, 0.5, 0.22, 0.09, 0.035)
SECTION_LIMIT = 65000
CHUNK = 60000          # a material group is split along the wall into slots no bigger than this
COLLIDER_TRIS = 2500
BASE_REACH = 0.08      # m the ground mat of an intact wall may stick out past its ends
GATES = ("Gate", "GateWide")
FLIPPED = ("Long", "LongB", "Short", "ShortB", "Round", "XXS")   # also exported turned round, as <name>F
ONLY = sys.argv[sys.argv.index("--only") + 1].split(",") if "--only" in sys.argv else None


def log(m):
    print(f"[EXP] {m}", flush=True)


def activate(o):
    bpy.context.view_layer.update()
    for x in bpy.context.view_layer.objects:
        if x:
            x.select_set(False)
    o.select_set(True)
    bpy.context.view_layer.objects.active = o


def modifier(o, kind, **settings):
    m = o.modifiers.new("m", kind)
    for k, v in settings.items():
        setattr(m, k, v)
    activate(o)
    bpy.ops.object.modifier_apply(modifier=m.name)


def new_object(name, me):
    o = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(o)
    return o


def copy(src, name):
    o = src.copy()
    o.data = src.data.copy()
    o.name = o.data.name = name
    bpy.context.scene.collection.objects.link(o)
    return o


def mat(name):
    return bpy.data.materials.get(name) or bpy.data.materials.new(name)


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


KINDS = ("Mud", "Broken", "Timber", "TimberEnd")      # source materials of a wall; TimberEnd = sawn ends of the gate lintel


def split_slots(me, name):
    """Source materials 0 face, 1 broken, 2 timber, 3 timber ends -> engine slots Mud, Mud2.., Broken, Broken2.., Timber."""
    old = np.array([p.material_index for p in me.polygons], np.int32)
    x = np.array([p.center.x for p in me.polygons])
    new = np.zeros(len(old), np.int32)
    slots = []
    for source, kind in enumerate(KINDS):
        faces = np.nonzero(old == source)[0]
        if not len(faces):
            continue
        parts = -(-len(faces) // CHUNK)
        for i, chunk in enumerate(np.array_split(faces[np.argsort(x[faces], kind="stable")], parts)):
            new[chunk] = len(slots)
            slots.append(kind + (str(i + 1) if i else ""))
    me.materials.clear()
    for slot in slots:
        me.materials.append(mat(f"{name}_{slot}"))
    me.polygons.foreach_set("material_index", new)
    return slots


def source_slots(me, slots):
    """Back from engine slots (Mud, Mud2, ..) to source materials, so the mesh can be split again."""
    index = np.array([p.material_index for p in me.polygons], np.int32)
    source = np.array([KINDS.index(s.rstrip("0123456789")) for s in slots], np.int32)
    me.polygons.foreach_set("material_index", source[index])


def body_span(me):
    """Where the wall itself starts and ends; percentiles, so a straw tuft or stone does not count."""
    x = [v.co.x for v in me.vertices if 0.3 < v.co.z < 2.0]
    return float(np.percentile(x, 0.5)), float(np.percentile(x, 99.5))


def trim_base(me, end):
    """Squeeze ground mat remnants in: the wall generator measures pieces by their bounding box."""
    co = np.empty(len(me.vertices) * 3, np.float32)
    me.vertices.foreach_get("co", co)
    co = co.reshape(-1, 3)
    x, z = co[:, 0].copy(), co[:, 2]
    low = np.clip((0.45 - z) / 0.25, 0.0, 1.0)           # full below 0.2 m, nothing above 0.45 m
    for limit, side in ((-BASE_REACH, -1.0), (end + BASE_REACH, 1.0)):
        over = np.maximum((x - limit) * side, 0.0)
        if over.max() > 0:                               # within BASE_REACH again, order of verts kept
            co[:, 0] -= side * low * over * (1.0 - min(1.0, BASE_REACH / over.max()))
    me.vertices.foreach_set("co", co.ravel())
    me.update()


def clean_trimesh(o):
    """Closed, manifold, triangles only (a trimesh does not collide from behind)."""
    bm = bmesh.new()
    bm.from_mesh(o.data)
    bmesh.ops.dissolve_degenerate(bm, dist=1e-4, edges=bm.edges[:])
    bmesh.ops.triangulate(bm, faces=bm.faces[:])
    for _ in range(6):
        bad = [e for e in bm.edges if not e.is_manifold]
        if not bad:
            break
        verts = {v for e in bad for v in e.verts}
        bmesh.ops.delete(bm, geom=list({f for v in verts for f in v.link_faces}), context="FACES")
        bmesh.ops.delete(bm, geom=[e for e in bm.edges if not e.link_faces], context="EDGES")
        bmesh.ops.delete(bm, geom=[v for v in bm.verts if not v.link_faces], context="VERTS")
        bmesh.ops.holes_fill(bm, edges=[e for e in bm.edges if e.is_boundary], sides=0)
        bmesh.ops.triangulate(bm, faces=bm.faces[:])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    bad = sum(not e.is_manifold for e in bm.edges)
    tris = len(bm.faces)
    bm.to_mesh(o.data)
    bm.free()
    return tris, bad


def export_fbx(name, src, slot_count, cols):
    """LOD chain of `src` plus the colliders, as one FBX. Returns the triangle count per LOD and LOD0's bounds."""
    lods = []
    for i, ratio in enumerate(LOD_RATIO):
        o = copy(src, f"{name}_LOD{i}")
        if ratio < 1:
            modifier(o, "DECIMATE", ratio=ratio, use_collapse_triangulate=True)
        lods.append(o)
    for o in lods:
        per = np.bincount([p.material_index for p in o.data.polygons], minlength=slot_count)
        assert per.max() <= SECTION_LIMIT, (o.name, per)
    for x in bpy.context.view_layer.objects:
        if x:
            x.select_set(False)
    for o in lods + cols:
        o.select_set(True)
    bpy.context.view_layer.objects.active = lods[0]
    bpy.ops.export_scene.fbx(filepath=f"{OUT}/{name}.fbx", use_selection=True, object_types={"MESH"},
                             use_mesh_modifiers=True, mesh_smooth_type="EDGE", add_leaf_bones=False,
                             bake_anim=False, path_mode="AUTO", use_custom_props=True)
    lo = [round(min(v.co[i] for v in lods[0].data.vertices), 3) for i in range(3)]
    hi = [round(max(v.co[i] for v in lods[0].data.vertices), 3) for i in range(3)]
    tris = [len(o.data.polygons) for o in lods]
    for o in lods + cols:
        bpy.data.objects.remove(o)
    return tris, lo, hi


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
    o = new_object(name, me)
    o["usage"] = "BuildingFireView"
    return o


def colliders(src, name, timber_slots):
    """One trimesh over the wall and heap (the loose clods stay walk-through), one box per timber."""
    out, stats = [], {}
    earth = copy(src, f"UTM_{name}_Earth")
    bm = bmesh.new()
    bm.from_mesh(earth.data)
    drop, boxes = [], []
    for part in islands(bm):
        lo = Vector([min(v.co[i] for v in part) for i in range(3)])
        hi = Vector([max(v.co[i] for v in part) for i in range(3)])
        face = next((f for v in part for f in v.link_faces), None)
        if face and face.material_index in timber_slots:
            boxes.append((lo, hi))
            drop.extend(part)
        elif (hi - lo).length < 0.9:
            drop.extend(part)
    bmesh.ops.delete(bm, geom=drop, context="VERTS")
    bm.to_mesh(earth.data)
    bm.free()
    modifier(earth, "REMESH", mode="VOXEL", voxel_size=0.06)
    modifier(earth, "SMOOTH", factor=0.5, iterations=2)
    tris = sum(len(p.vertices) - 2 for p in earth.data.polygons)
    modifier(earth, "DECIMATE", ratio=min(1.0, COLLIDER_TRIS / tris), use_collapse_triangulate=True)
    stats[earth.name] = clean_trimesh(earth)
    out.append(earth)
    for i, (lo, hi) in enumerate(boxes):
        bm = bmesh.new()
        bmesh.ops.create_cube(bm, size=1.0)
        bmesh.ops.scale(bm, verts=bm.verts, vec=hi - lo)
        bmesh.ops.translate(bm, verts=bm.verts, vec=(lo + hi) / 2)
        bmesh.ops.triangulate(bm, faces=bm.faces[:])
        me = bpy.data.meshes.new(f"UCX_{name}_Timber{i:02d}")
        bm.to_mesh(me)
        bm.free()
        out.append(new_object(me.name, me))
    for o in out:
        me = o.data
        for a in list(me.color_attributes):
            me.color_attributes.remove(a)
        while me.uv_layers:
            me.uv_layers.remove(me.uv_layers[0])
        me.materials.clear()
        me.materials.append(mat("Timber_col" if o.name.startswith("UCX") else "Earth_col"))
        o["usage"] = "BuildingFireView"
    return out, stats, len(boxes)


bpy.ops.wm.open_mainfile(filepath=f"{WORK}/DirtWall_textured.blend")
os.makedirs(OUT, exist_ok=True)
atlas = json.load(open(f"{WORK}/report.json"))
sources = sorted((o for o in bpy.data.objects if o.name.startswith("DirtWall_") and not o.name.startswith("DirtWall_LongC")), key=lambda o: o.name)   # LongC was dropped
for o in sources:
    o.location = (0, 0, 0)
bpy.context.view_layer.update()            # matrix_world is stale until then
for o in sources:
    o.data.transform(o.matrix_world)
    o.matrix_world.identity()
# the left end of each intact wall becomes the origin of all of its states
spans = {o.name[len("DirtWall_"):]: body_span(o.data) for o in sources if "_" not in o.name[len("DirtWall_"):]}
starts = {k: v[0] for k, v in spans.items()}
report = {"tile_m": atlas["tile_m"], "dirt_color": atlas["dirt_color"], "dirt_opacity": atlas["dirt_opacity"],
          "models": {}}
report["variants"] = {}
if ONLY:                                    # keep what the other models reported last time
    report = json.load(open(f"{OUT}/export.json"))
    sources = [o for o in sources if o.name[len("DirtWall_"):] in ONLY]

for src in sources:
    key = src.name[len("DirtWall_"):]
    wall = key.split("_")[0]
    name = f"{PREFIX}_{key}"
    if key == "Gate":
        gate_frame.replace_timber(src, 2)               # before the move: the doorway is still around x = 0
    # (the vehicle gate has no lintel and no placeholder timber: its posts come with the frame model)
    me = src.data
    me.transform(Matrix.Translation((-starts[wall], 0, 0)))
    if key == wall:
        trim_base(me, spans[wall][1] - starts[wall])
    # the ends meet the neighbours in the generator: same crown height, faces drawn in a little (dw_ends.py)
    if not key.startswith("Plaster"):       # the rendered walls are made straight and flush: pulling their ends in only
        dw_ends.fix_geometry(me, 0.0, spans[wall][1] - starts[wall], 2.6)     # cuts a groove into the joint
    if wall in ("XS", "XSB", "XSC", "XXS"):     # a column is a free-standing pier: both ends rounded, none a flat cut
        span = spans[wall][1] - starts[wall]
        radius = min(dw_ends.ROUND_RADIUS, 0.4 * span)
        dw_ends.round_end(me, 0.0, 1, radius)
        dw_ends.round_end(me, span, -1, radius)
    if key in GATES:                            # a gate runs into its neighbours like the halves do: rounded nose, overlap 0.5 m
        span = spans[wall][1] - starts[wall]
        dw_ends.round_end(me, 0.0, 1)
        dw_ends.round_end(me, span, -1)
    slots = split_slots(me, name)
    timber_slots = {i for i, s in enumerate(slots) if s.startswith("Timber")}
    me = src.data
    for a in list(me.color_attributes):
        me.color_attributes.remove(a)
    col = me.color_attributes.new("Col", "BYTE_COLOR", "CORNER")   # MatPBRMulti multiplies by it
    col.data.foreach_set("color", [1.0] * (len(me.loops) * 4))
    for a in ("stone", "straw", "thin"):
        if a in me.attributes:
            me.attributes.remove(me.attributes[a])
    assert len(me.uv_layers) == 1, (name, len(me.uv_layers))

    cols, stats, boxes = colliders(src, name, timber_slots)
    tris, lo, hi = export_fbx(name, src, len(slots), cols)
    report["models"][key] = {
        "atlas_m": atlas["models"][src.name]["atlas_m"], "slots": slots,
        "lod_tris": tris, "colliders": stats, "timber_boxes": boxes, "min": lo, "max": hi,
    }
    if key == wall:
        length = spans[wall][1] - starts[wall]
        report["models"][key]["body_m"] = round(length, 3)
    if key == wall and key in FLIPPED:
        # the same wall turned half round about its middle: the other face to the front, textures shared
        turned = copy(src, f"{name}F")
        source_slots(turned.data, slots)
        turned.data.transform(Matrix.Translation((length, 0, 0)) @ Matrix.Rotation(math.pi, 4, "Z"))
        flip_slots = split_slots(turned.data, f"{name}F")
        assert flip_slots == slots, (name, flip_slots, slots)
        t_cols, t_stats, t_boxes = colliders(turned, f"{name}F", set())
        t_tris, t_lo, t_hi = export_fbx(f"{name}F", turned, len(flip_slots), t_cols)
        report["variants"][f"{key}F"] = {"base": key, "slots": flip_slots, "lod_tris": t_tris, "colliders": t_stats,
                                         "timber_boxes": t_boxes, "min": t_lo, "max": t_hi, "body_m": round(length, 3)}
        bpy.data.objects.remove(turned)
        log(f"{name}F: LODs {t_tris}")
    if key in GATES:
        report.setdefault("gate_centre", {})[key] = round(-starts[key], 4)     # the doorway was cut around x = 0
        if key == "Gate":
            report["gate_centre_x"] = report["gate_centre"][key]
    log(f"{name}: LODs {tris}, collider {stats}")

if any(o.name == "DirtWall_Gate" for o in sources):    # the posts and hinges, one model per door
    report.setdefault("frames", {})            # the door leaves and the vehicle gate frame (export_gates.py) stay
    report.setdefault("door_x", {})
    for prefab, door in gate_frame.DOORS.items():
        key = f"GateFrame_{door['name']}"
        name = f"{PREFIX}_{key}"
        o, posts = gate_frame.frame(door, name)
        for i, slot in enumerate(("Timber", "Iron")):
            o.data.materials[i] = mat(f"{name}_{slot}")
        assert {p.material_index for p in o.data.polygons} == {0, 1}, name
        col = o.data.color_attributes.new("Col", "BYTE_COLOR", "CORNER")
        col.data.foreach_set("color", [1.0] * (len(o.data.loops) * 4))
        cols = [box_collider(f"UCX_{name}_Timber{i:02d}", lo, hi) for i, (lo, hi) in enumerate(posts)]
        tris, lo, hi = export_fbx(name, o, 2, cols)
        report["frames"][key] = {"slots": ["Timber", "Iron"], "lod_tris": tris, "colliders": {},
                                 "timber_boxes": len(posts), "min": lo, "max": hi}
        report["door_x"][prefab] = round(gate_frame.door_x(door), 4)
        log(f"{name}: LODs {tris}")
        bpy.data.objects.remove(o)

json.dump(report, open(f"{OUT}/export.json", "w"), indent=1)
log("done")

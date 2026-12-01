"""Game meshes -> one FBX per section with LOD chain and collider, plus a walk test.

    blender --background --factory-startup --python export_engine.py

Reads _scratch/game.blend. Writes Prefabs/Structures/ZohakCastle_01/*.fbx and
export_report.json. +Y in Blender is +Z in Enfusion, so the long front of the
castle (-Y here) faces -Z in the engine.
"""
import bpy, bmesh, json, math, os, time
import numpy as np
from mathutils import Vector

HERE = os.path.dirname(os.path.abspath(__file__))
SCRATCH = os.path.join(HERE, "_scratch")


def load(name):
    path = os.path.join(HERE, name)
    ns = {"__file__": path, "__name__": "x"}
    exec(compile(open(path).read(), path, "exec"), ns)
    return ns


G = load("build_game.py")
NAME, SECTIONS, MATERIALS, DEST, PIVOT = G["NAME"], G["SECTIONS"], G["MATERIALS"], G["DEST"], G["PIVOT"]
activate, apply, tris_of, log = G["activate"], G["apply"], G["tris_of"], G["log"]
SECTION_LIMIT = G["SECTION_LIMIT"]
LODS = 6


def join(name, parts):
    bpy.ops.object.select_all(action="DESELECT")
    copies = []
    for p in parts:
        c = p.copy()
        c.data = p.data.copy()
        bpy.context.scene.collection.objects.link(c)
        c.select_set(True)
        copies.append(c)
    bpy.context.view_layer.objects.active = copies[0]
    bpy.ops.object.join()
    o = copies[0]
    o.name = o.data.name = name
    me = o.data
    me.validate()
    for key in [a.name for a in me.attributes if a.name.startswith("src_")]:
        me.attributes.remove(me.attributes[key])
    for a in list(me.color_attributes):
        me.color_attributes.remove(a)
    colour = me.color_attributes.new("Col", "BYTE_COLOR", "CORNER")      # MatPBRMulti multiplies by it
    colour.data.foreach_set("color", [1.0] * (len(me.loops) * 4))
    assert [l.name for l in me.uv_layers] == ["UVMap"]
    return o


def split_big_slots(o):
    """A material slot above the 16 bit section size goes into extra slots (suffix 2, 3)."""
    me = o.data
    index = np.empty(len(me.polygons), np.int32)
    me.polygons.foreach_get("material_index", index)
    centres = np.empty(len(me.polygons) * 3, np.float32)
    me.polygons.foreach_get("center", centres)
    centres = centres.reshape(-1, 3)
    for slot in range(len(me.materials)):
        faces = np.nonzero(index == slot)[0]
        parts = math.ceil(len(faces) / (SECTION_LIMIT * 0.9))
        if parts < 2:
            continue
        order = faces[np.argsort(centres[faces, 0])]
        base = me.materials[slot].name
        for k, chunk in enumerate(np.array_split(order, parts)[1:], 2):
            mat = bpy.data.materials.get(f"{base}{k}") or bpy.data.materials.new(f"{base}{k}")
            me.materials.append(mat)
            index[chunk] = len(me.materials) - 1
    me.polygons.foreach_set("material_index", index)


def protect_border(o):
    """Vertices on the cut between sections keep their place in every LOD."""
    me = o.data
    uses = np.zeros(len(me.edges), np.int32)
    loop_edge = np.empty(len(me.loops), np.int32)
    me.loops.foreach_get("edge_index", loop_edge)
    np.add.at(uses, loop_edge, 1)
    ev = np.empty(len(me.edges) * 2, np.int32)
    me.edges.foreach_get("vertices", ev)
    ev = ev.reshape(-1, 2)
    co = np.empty(len(me.vertices) * 3, np.float32)
    me.vertices.foreach_get("co", co)
    x = co.reshape(-1, 3)[:, 0] + PIVOT.x
    border = np.unique(ev[uses == 1])
    near_cut = border[np.min(np.abs(x[border][:, None] - np.array(G["CUTS"])[None, :]), axis=1) < 2.0]
    keep = np.ones(len(me.vertices), bool)
    keep[near_cut] = False
    group = o.vertex_groups.get("free") or o.vertex_groups.new(name="free")
    group.add(np.nonzero(keep)[0].tolist(), 1.0, "REPLACE")


def section_counts(o):
    me = o.data
    uv = me.uv_layers[0].data
    out = {}
    for p in me.polygons:
        entry = out.setdefault(me.materials[p.material_index].name, [0, set()])
        entry[0] += 1
        for li in p.loop_indices:
            entry[1].add((me.loops[li].vertex_index, round(uv[li].uv.x, 5), round(uv[li].uv.y, 5)))
    return {k: (count, len(verts)) for k, (count, verts) in out.items()}


DUMMY = "dummyvolume_D3975B51F51E6BD5"


def volume_objects(entries):
    """BOXVOL_nn boxes from lighting.py: size in the mesh, orientation on the object."""
    from mathutils import Matrix, Vector
    mat = bpy.data.materials.get(DUMMY) or bpy.data.materials.new(DUMMY)
    out = []
    for i, box in enumerate(entries, 1):
        name = "BOXVOL_%02d" % i
        b = bmesh.new()
        bmesh.ops.create_cube(b, size=1.0)
        for v in b.verts:
            v.co = Vector((v.co.x * box["size"][0], v.co.y * box["size"][1], v.co.z * box["size"][2]))
        me = bpy.data.meshes.new(name)
        b.to_mesh(me)
        b.free()
        me.materials.append(mat)
        o = bpy.data.objects.new(name, me)
        bpy.context.scene.collection.objects.link(o)
        rotation = Matrix(box["axes"]).transposed().to_4x4()      # rows are the box axes
        o.matrix_world = Matrix.Translation(box["center"]) @ rotation
        out.append(o)
    return out


def main():
    bpy.ops.wm.open_mainfile(filepath=os.path.join(SCRATCH, "game.blend"))
    scene = bpy.context.scene
    os.makedirs(DEST, exist_ok=True)
    report = {"sections": {}}
    colliders = []
    volumes = json.load(open(os.path.join(HERE, "volumes.json")))["sections"]
    for letter in SECTIONS:
        lod0 = join(f"{NAME}_{letter}_LOD0", [bpy.data.objects[f"P_{letter}_{m}"] for m in MATERIALS])
        apply(lod0, "TRIANGULATE", keep_custom_normals=True)
        split_big_slots(lod0)
        protect_border(lod0)
        lods = [lod0]
        for i in range(1, LODS):
            o = lods[-1].copy()
            o.data = o.data.copy()
            o.name = o.data.name = f"{NAME}_{letter}_LOD{i}"
            scene.collection.objects.link(o)
            apply(o, "DECIMATE", ratio=0.5, use_collapse_triangulate=True, vertex_group="free")
            o.data.validate()
            lods.append(o)
        for o in lods:
            o.vertex_groups.clear()
        counts = section_counts(lod0)
        for mat, (t, v) in counts.items():
            assert t <= SECTION_LIMIT and v <= SECTION_LIMIT, (letter, mat, t, v)
        col = bpy.data.objects[f"UTM_{NAME}_{letter}"]
        colliders.append(col)
        boxes = volume_objects(volumes[letter]["boxes"])
        bpy.ops.object.select_all(action="DESELECT")
        for o in lods + [col] + boxes:
            o.hide_set(False)
            o.select_set(True)
        bpy.context.view_layer.objects.active = lod0
        bpy.ops.export_scene.fbx(filepath=os.path.join(os.environ.get("EXPORT_DIR", DEST), f"{NAME}_{letter}.fbx"), use_selection=True,
                                 object_types={"MESH"}, use_mesh_modifiers=True, mesh_smooth_type="OFF",
                                 add_leaf_bones=False, bake_anim=False, path_mode="AUTO", use_custom_props=True)
        count = len(boxes)
        for o in boxes:                      # names repeat in the next section
            mesh = o.data
            bpy.data.objects.remove(o)
            bpy.data.meshes.remove(mesh)
        report["sections"][letter] = {
            "volumes": count,
            "lods": [tris_of(o) for o in lods],
            "materials": [m.name for m in lod0.data.materials],
            "counts": counts,
            "collider_tris": tris_of(col),
            "dimensions_m": [round(v, 2) for v in lod0.dimensions],
        }
        log("exported", letter, report["sections"][letter]["lods"], list(counts))

    # walk test on the colliders as the engine will have them
    walk = load("check_walk.py")
    joined = bpy.data.objects["walk_collider"]      # closed shell, reference coordinates
    stand = walk["standable"](joined.name)
    report["walk_missing_in_tunnels"] = walk["check_tunnels"](joined.name, stand_origin=stand)
    report["walk_missing_from_outside"] = walk["check"](joined.name)
    json.dump(report, open(os.path.join(HERE, "export_report.json"), "w"), indent=1)
    log("done")


main()

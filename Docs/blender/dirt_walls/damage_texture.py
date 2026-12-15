"""Dirt walls, damage states, step 2: LOD0 meshes, UVs, normal/occlusion bake and the MatPBRMulti mask.

  blender -b --factory-startup --python-exit-code 1 -P damage_texture.py -- <shapes_dir> <work_dir> <layer_dir> <piece> [--only Cracked,Rubble]

Reads <shapes_dir>/<piece>.blend (damage_shape.py), writes <work_dir>/DirtWall_textured_<piece>.blend,
report_<piece>.json and per model DirtWall_<piece><state>_{NMO,MASK,DIRT}.tif. Same recipe as texture_dirt_walls.py
(the borrowed functions are the ones of that script); what differs:

* NMO bake 2048 for every piece: a half is half the surface, so 2048 is ~220 px/m (the 4096 maps of the full walls
  are ~310 px/m, the existing 2048 maps of their damaged states ~135 px/m).
* MASK and DIRT 1024 (~110 px/m): they only choose between tiling layers and carry smooth dirt.
* the triangle budget follows the length of the piece.
* `spall` (plaster: worn through to the earth) and `soot` (dirt amount and darker occlusion) of the Cracked state.
* the high mesh of the Cracked state is its own (cracks included); every state of a half uses the high mesh with the joint.
"""
import json
import math
import os
import sys

import bmesh
import bpy
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import damage_common as dc

ARGS = sys.argv[sys.argv.index("--") + 1:]
SHAPES, WORK, LAYERS, PIECE = ARGS[:4]
ONLY = ARGS[ARGS.index("--only") + 1].split(",") if "--only" in ARGS else None
MASK = 1024
BAKE = 2048
STONE_NMO = os.path.join(dc.ADDON, "Prefabs", "Rocks", "Cliffs", "_Layers", "CliffLayer_StoneDark_NMO.tif")
LOD0_TRIS, LOD0_TRIS_DAMAGED = 170000, 200000
TRIS_PER_M, PLASTER_TRIS_PER_M = 42000, 17000
T = dc.borrow("texture_dirt_walls.py", {
    "HEIGHT", "DIRT_COLOR", "DIRT_OPACITY", "PLATES_SHARE", "TILE", "FACE_LAYERS", "BROKEN_LAYERS", "PLASTER_LAYERS",
    "activate", "slot_names", "unwrap", "raster", "weathering", "plates", "point_attribute", "worn_through",
    "save_map", "preview_material"},
    extra={"log": lambda m: dc.log("TEX", m), "LAYERS": LAYERS, "STONE_NMO": STONE_NMO, "MASK": MASK})
activate, raster = T.activate, T.raster


def reduce(ob, plaster, state):
    """Decimate to the budget of this piece, triangles only, smooth with sharp edges from 60 degrees."""
    tris = sum(len(p.vertices) - 2 for p in ob.data.polygons)
    length = ob.dimensions.x
    per_m = PLASTER_TRIS_PER_M if plaster else TRIS_PER_M
    extra = {"": 12000, "_Cracked": 18000}.get(state, 30000)
    budget = min(LOD0_TRIS if state in ("", "_Cracked") else LOD0_TRIS_DAMAGED, int(length * per_m) + extra)
    if tris > budget:
        mod = ob.modifiers.new("d", "DECIMATE")
        mod.ratio = budget / tris
        activate(ob)
        bpy.ops.object.modifier_apply(modifier=mod.name)
    bm = bmesh.new()
    bm.from_mesh(ob.data)
    bmesh.ops.triangulate(bm, faces=bm.faces)
    bmesh.ops.dissolve_degenerate(bm, edges=bm.edges, dist=1e-5)
    bmesh.ops.triangulate(bm, faces=bm.faces)
    bm.to_mesh(ob.data)
    bm.free()
    ob.data.polygons.foreach_set("use_smooth", np.ones(len(ob.data.polygons), bool))
    ob.data.set_sharp_from_angle(angle=math.radians(60))


def paint_mask(ob, broken, seed, ao, path, dirt_path):
    me = ob.data
    plaster = "_Plaster" in ob.name or ob.name.startswith("DirtWall_Plaster")
    vert = np.empty(len(me.loops), np.int32)
    me.loops.foreach_get("vertex_index", vert)
    face = 1 - np.repeat(broken.astype(np.float32), 3)
    weights = np.zeros((len(me.loops), 4), np.float32)
    first = T.worn_through(ob, seed) if plaster else T.plates(ob, seed)
    if plaster:
        first = np.maximum(first, T.point_attribute(me, "spall"))      # where the render has come off: earth shows
    weights[:, 0] = first[vert] * face
    weights[:, 1] = T.point_attribute(me, "stone")[vert]
    if not plaster:
        weights[:, 2] = np.maximum(T.point_attribute(me, "straw") * 0.55, T.point_attribute(me, "thin"))[vert]
    weights[:, 3] = T.weathering(ob)[vert] * face * (0.5 if plaster else 1.0)
    img, _ = raster(ob, weights.reshape(-1, 3, 4), MASK, 6)
    k = ao.shape[0] // MASK
    small = ao.reshape(MASK, k, MASK, k).mean(axis=(1, 3))
    dirt = np.clip(img[..., 3] * 0.75 + np.clip((0.92 - small) * 1.3, 0, 0.65), 0, 1)
    dirt *= 1 - np.clip(img[..., 2] * 1.6, 0, 1)
    if plaster:
        dirt *= 0.6
    soot = T.point_attribute(me, "soot")
    if soot.any():                                         # the blackened patches of the Cracked state
        s, _ = raster(ob, soot[vert].reshape(-1, 3, 1), MASK, 6)
        dirt = np.clip(dirt + s[..., 0] * 0.95, 0, 1)
    return T.save_map(ob.name + "_MASK", img[..., :3], path), T.save_map(ob.name + "_DIRT", dirt[..., None], dirt_path)


def bake_surface(ob, high, broken, size, path):
    """As texture_dirt_walls.bake_surface, with the soot darkening the occlusion."""
    me = ob.data
    target = bpy.data.materials.new("bake")
    target.use_nodes = True
    node = target.node_tree.nodes.new("ShaderNodeTexImage")
    target.node_tree.nodes.active = node
    me.materials.clear()
    me.materials.append(target)

    def bake(kind, samples):
        img = bpy.data.images.new("bake_" + kind, size, size, float_buffer=True)
        img.colorspace_settings.name = "Non-Color"
        node.image = img
        bpy.context.scene.cycles.samples = samples
        activate(ob)
        high.select_set(True)
        bpy.ops.object.bake(type=kind, use_selected_to_active=True, cage_extrusion=0.025, max_ray_distance=0.06,
                            margin=8, normal_space="TANGENT")
        a = np.empty(size * size * 4, np.float32)
        img.pixels.foreach_get(a)
        bpy.data.images.remove(img)
        return a.reshape(size, size, 4)

    nor = bake("NORMAL", 4)
    ao = bake("AO", 16)
    me.materials.clear()
    bpy.data.materials.remove(target)

    tree = BVHTree.FromPolygons([v.co for v in high.data.vertices], [p.vertices[:] for p in high.data.polygons])
    on = np.array([tree.find_nearest(p.center)[3] < 0.025 for p in me.polygons]) & ~broken
    valid, _ = raster(ob, np.repeat(on.astype(np.float32), 3).reshape(-1, 3, 1), size, 8)
    flat = (valid[..., 0] < 0.5) | (nor[..., :3].sum(axis=2) < 0.2)
    nor[flat] = (0.5, 0.5, 1, 1)
    occlusion = np.where(flat, 1.0, np.clip(ao[..., 0], 0.25, 1.0)).astype(np.float32)
    vert = np.empty(len(me.loops), np.int32)
    me.loops.foreach_get("vertex_index", vert)
    thin, _ = raster(ob, T.point_attribute(me, "thin")[vert].reshape(-1, 3, 1), size, 8)
    occlusion = np.maximum(occlusion, 0.85 * thin[..., 0])
    soot = T.point_attribute(me, "soot")
    if soot.any():
        s, _ = raster(ob, soot[vert].reshape(-1, 3, 1), size, 8)
        occlusion = occlusion * (1.0 - 0.5 * np.clip(s[..., 0], 0, 1))
    nmo = np.zeros((size, size, 4), np.float32)
    nmo[..., 0] = nor[..., 0]
    nmo[..., 1] = 1.0 - nor[..., 1]
    nmo[..., 3] = occlusion
    img = bpy.data.images.new(ob.name + "_NMO", size, size, alpha=True)
    img.colorspace_settings.name = "Non-Color"
    img.alpha_mode = "CHANNEL_PACKED"
    img.pixels.foreach_set(nmo.ravel())
    img.filepath_raw = path
    img.file_format = "TIFF"
    img.save()
    bpy.data.images.remove(img)
    return occlusion


def main():
    bpy.ops.wm.open_mainfile(filepath=f"{SHAPES}/{PIECE}.blend")
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    prefs = bpy.context.preferences.addons["cycles"].preferences
    for kind in ("OPTIX", "CUDA", "HIP"):
        try:
            prefs.compute_device_type = kind
        except TypeError:
            continue
        prefs.get_devices()
        if any(d.type == kind for d in prefs.devices):
            for d in prefs.devices:
                d.use = d.type == kind
            scene.cycles.device = "GPU"
            break
    scene.world = bpy.data.worlds.new("bake_world")
    scene.world.light_settings.distance = 0.12
    info = json.load(open(f"{SHAPES}/{PIECE}.json"))
    family, plaster = info["family"], info["plaster"]
    seed = sum(map(ord, family)) * 7919                  # both halves share it: the plate pattern runs on across the joint
    report = {"tile_m": T.TILE, "dirt_color": T.DIRT_COLOR, "dirt_opacity": T.DIRT_OPACITY, "piece": info, "models": {}}
    walls = sorted((o for o in bpy.data.objects if o.name.startswith("DirtWall_")), key=lambda o: o.name)
    highs = [o for o in bpy.data.objects if o.name.startswith("HIGH_")]
    for o in walls + highs:
        o.location = (0, 0, 0)
        o.hide_render = True
    if ONLY:                                              # --only Intact,Cracked,BreachedA,...
        wanted = ["" if s == "Intact" else "_" + s for s in ONLY]
        for o in [o for o in walls if o.name[len("DirtWall_" + PIECE):] not in wanted]:
            walls.remove(o)
            bpy.data.objects.remove(o)
    for ob in walls:
        state = ob.name[len("DirtWall_" + PIECE):]
        key = PIECE + state
        high = bpy.data.objects.get(f"HIGH_{PIECE}_Cracked") if state == "_Cracked" else bpy.data.objects[f"HIGH_{PIECE}"]
        reduce(ob, plaster, state)
        atlas_m = T.unwrap(ob)
        names = T.slot_names(ob)
        slot = np.array([{"Broken": 1, "Timber": 2}.get(names[p.material_index], 0) for p in ob.data.polygons], np.int32)
        for o in walls + highs:
            o.hide_render = o not in (ob, high)
        ao = bake_surface(ob, high, slot == 1, BAKE, f"{WORK}/{ob.name}_NMO.tif")
        mask, dirt = paint_mask(ob, slot == 1, seed, ao, f"{WORK}/{ob.name}_MASK.tif", f"{WORK}/{ob.name}_DIRT.tif")
        nmo = f"{WORK}/{ob.name}_NMO.tif"
        layers = T.PLASTER_LAYERS if plaster else T.FACE_LAYERS
        ob.data.materials.clear()
        ob.data.materials.append(T.preview_material(ob.name, layers, mask, dirt, nmo, atlas_m))
        ob.data.materials.append(T.preview_material(ob.name + "_Broken", T.BROKEN_LAYERS, mask, dirt, nmo, atlas_m))
        ob.data.polygons.foreach_set("material_index", slot)
        ob.hide_render = True
        tris = [int((slot == i).sum()) for i in range(2)]
        report["models"][ob.name] = {"atlas_m": round(atlas_m, 4), "tris_mud": tris[0], "tris_broken": tris[1],
                                     "tris_timber": 0, "nmo": BAKE, "mask": MASK}
        dc.log("TEX", f"{ob.name}: {tris[0]} face + {tris[1]} broken tris, bake {BAKE}, atlas {atlas_m:.2f} m")
    for o in highs:
        bpy.data.objects.remove(o)
    for o in walls:
        o.hide_render = False
    for _ in range(2):
        for block in (bpy.data.meshes, bpy.data.materials, bpy.data.images):
            for x in list(block):
                if x.users == 0:
                    block.remove(x)
    json.dump(report, open(f"{WORK}/report_{PIECE}.json", "w"), indent=1)
    bpy.ops.wm.save_as_mainfile(filepath=f"{WORK}/DirtWall_textured_{PIECE}.blend")
    dc.log("TEX", f"{PIECE}: saved")


main()

"""Dirt walls, step 2: LOD0 meshes, one UV set, the normal/occlusion bake and the MatPBRMulti mask.

  blender -b --factory-startup --python-exit-code 1 -P texture_dirt_walls.py -- <work_dir> <layer_dir>

Reads <work_dir>/DirtWall_shapes.blend. Writes DirtWall_textured.blend, per model <name>_{NMO,MASK,DIRT}.tif and
report.json. No colour is baked: colour comes from tiling layers. The NMO is Tripo's surface (normals and
occlusion) baked onto the game mesh; Tripo's colour only decided where the stone and straw layers go.

--only <models> --tag <t> builds a subset into DirtWall_textured_<t>.blend, so several can run side by side;
merge_dirt_walls.py joins them.

Two materials share the mask:
  wall face     black = mud (fine cracks), R = large plates, G = stone, B = straw
  broken earth  black = broken earth,                        G = stone, B = straw
"""
import json
import math
import os
import sys

import bmesh
import bpy
import numpy as np
from mathutils import Vector, noise
from mathutils.bvhtree import BVHTree

ARGS = sys.argv[sys.argv.index("--") + 1:]
WORK, LAYERS = ARGS[:2]
ONLY = ARGS[ARGS.index("--only") + 1].split(",") if "--only" in ARGS else None
TAG = "_" + ARGS[ARGS.index("--tag") + 1] if "--tag" in ARGS else ""
ADDON = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", ".."))
STONE_NMO = os.path.join(ADDON, "Prefabs", "Rocks", "Cliffs", "_Layers", "CliffLayer_StoneDark_NMO.tif")
LOD0_TRIS = 170000            # most an intact wall gets; step 3 splits the slots so none passes the XOB limit of 65k
LOD0_TRIS_DAMAGED = 200000
TRIS_PER_M = 42000            # shorter pieces get proportionally fewer (plus their two ends)
MASK = 2048
BAKE = 4096                   # normal bake of the intact walls
BAKE_DAMAGED = 2048           # the damaged states are seen less and there are twice as many
DIRT_COLOR = (0.105, 0.068, 0.038)   # linear; damp soil and grime
DIRT_OPACITY = 0.8
HEIGHT = 2.6
PLATES_SHARE = 0.35           # of the wall face
# metres covered by one repeat of each layer
TILE = {"Mud": 2.0, "Plates": 1.2, "Broken": 1.3, "Stone": 1.5, "Straw": 1.1, "Plaster": 3.0}
FACE_LAYERS = ("Mud", "Plates", "Stone", "Straw")
BROKEN_LAYERS = ("Broken", None, "Stone", "Straw")
PLASTER_LAYERS = ("Plaster", "Mud", "Stone", None)   # new render; earth only shows where it is worn through
PLASTER_TRIS_PER_M = 17000                           # smooth surfaces need far fewer triangles


def log(m):
    print(f"[TEX] {m}", flush=True)


def activate(ob):
    bpy.context.view_layer.update()
    for o in bpy.context.view_layer.objects:
        if o:
            o.select_set(False)
    bpy.context.view_layer.objects.active = ob
    ob.select_set(True)


def slot_names(ob):
    return [m.name if m else "" for m in ob.data.materials]


def reduce(ob):
    tris = sum(len(p.vertices) - 2 for p in ob.data.polygons)
    damaged = ob.name.endswith(("_Breached", "_Rubble"))
    length = ob.dimensions.x
    per_m = PLASTER_TRIS_PER_M if "_Plaster" in ob.name else TRIS_PER_M
    budget = min(LOD0_TRIS_DAMAGED if damaged else LOD0_TRIS,
                 int(length * per_m) + (50000 if damaged else 20000))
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


def unwrap(ob):
    """One UV set in metres, projected per side of a smoothed copy so islands stay whole, packed into 0..1."""
    bm = bmesh.new()
    bm.from_mesh(ob.data)
    bm.normal_update()
    bm.faces.ensure_lookup_table()
    normals = [f.normal.copy() for f in bm.faces]
    for _ in range(4):
        normals = [sum((normals[g.index] for e in f.edges for g in e.link_faces), normals[f.index] * 1.0).normalized()
                   for f in bm.faces]
    def facing(n, s):
        return n[s[0]] * s[1]

    side = []
    for f, n in zip(bm.faces, normals):
        a = max(range(3), key=lambda i: abs(n[i]) * (1.0, 1.0, 0.9)[i])
        s = (a, 1 if n[a] >= 0 else -1)
        if facing(f.normal, s) < 0.65:       # the smoothed side would smear this face: use its own
            a = max(range(3), key=lambda i: abs(f.normal[i]))
            s = (a, 1 if f.normal[a] >= 0 else -1)
        side.append(s)
    # tiny patches join the neighbour they share the most border with
    for _ in range(3):
        seen = set()
        for f in bm.faces:
            if f.index in seen:
                continue
            stack, patch, rim = [f], [f], {}
            seen.add(f.index)
            while stack:
                x = stack.pop()
                for e in x.edges:
                    for g in e.link_faces:
                        if side[g.index] == side[x.index]:
                            if g.index not in seen:
                                seen.add(g.index)
                                stack.append(g)
                                patch.append(g)
                        else:
                            rim[side[g.index]] = rim.get(side[g.index], 0) + e.calc_length()
            if len(patch) < 60 and rim:
                best = max(rim, key=rim.get)
                for x in patch:
                    if facing(x.normal, best) > 0.6:
                        side[x.index] = best
    for name in [l.name for l in bm.loops.layers.uv.values()]:
        bm.loops.layers.uv.remove(bm.loops.layers.uv[name])
    uvl = bm.loops.layers.uv.new("UVMap")
    for f in bm.faces:
        a, s = side[f.index]
        for loop in f.loops:
            p = loop.vert.co
            u, v = ((p.y * s, p.z), (-p.x * s, p.z), (p.x, p.y * s))[a]
            loop[uvl].uv = (u, v)
    bm.to_mesh(ob.data)
    bm.free()

    area_m = sum(p.area for p in ob.data.polygons)
    activate(ob)
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.uv.select_all(action="SELECT")
    bpy.ops.uv.pack_islands(rotate=False, scale=True, margin_method="FRACTION", margin=0.002, shape_method="AABB")
    bpy.ops.object.mode_set(mode="OBJECT")
    uv = np.empty(len(ob.data.loops) * 2, np.float32)
    ob.data.uv_layers[0].data.foreach_get("uv", uv)
    tri = uv.reshape(-1, 3, 2).astype(np.float64)
    a, b = tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0]
    area_uv = np.abs(a[:, 0] * b[:, 1] - a[:, 1] * b[:, 0]).sum() / 2
    atlas_m = math.sqrt(area_m / area_uv)      # metres across the whole 0..1 square
    log(f"{ob.name}: atlas spans {atlas_m:.2f} m")
    return atlas_m


def raster(ob, values, size, bleed):
    """Paint per-corner values (triangles x 3 x channels) into the UV square."""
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
    for _ in range(bleed):   # past the island edges, for the mip levels
        for axis, step in ((0, 1), (0, -1), (1, 1), (1, -1)):
            grow = ~filled & np.roll(filled, step, axis)
            img[grow] = np.roll(img, step, axis)[grow]
            filled |= grow
    return img, filled


def weathering(ob):
    """Per vertex dirt amount: damp foot, rain streaks from the crown, grime in the hollows."""
    bm = bmesh.new()
    bm.from_mesh(ob.data)
    bm.normal_update()
    out = np.zeros(len(bm.verts), np.float32)

    def ramp(x, a, b):
        t = max(0.0, min(1.0, (x - a) / (b - a)))
        return t * t * (3 - 2 * t)

    for i, v in enumerate(bm.verts):
        p, n = v.co, v.normal
        side = 1.0 - ramp(abs(n.z), 0.5, 0.85)
        ragged = noise.noise(p * 2.3) * 0.22 + noise.noise(p * 7.0) * 0.10
        foot = 1.0 - ramp(p.z + ragged, 0.12, 0.62)
        column = noise.noise(Vector((p.x * 6.5, p.y * 6.5, p.z * 0.55))) * 0.8 + noise.noise(Vector((p.x * 17, p.y * 17, p.z * 1.4))) * 0.35
        streak = ramp(column, 0.08, 0.5) * ramp(p.z + ragged * 2, 0.7, HEIGHT) * side
        patch = ramp(noise.noise(p * 1.1) + noise.noise(p * 4.0) * 0.4, 0.12, 0.6)
        out[i] = min(1.0, foot * 0.85 + streak * 0.6 + patch * 0.3)
    bm.free()
    return out


def plates(ob, seed):
    """Where the face is made of large plates: ragged patches about a metre across. The same seed for all states
    of a wall keeps the patches in place when it is blown open."""
    off = Vector((seed % 97, seed % 53, seed % 31))
    n = np.array([noise.noise(v.co * 0.9 + off) + 0.3 * noise.noise(v.co * 3.0 + off) + 0.12 * noise.noise(v.co * 11.0)
                  for v in ob.data.vertices], np.float32)
    return np.clip((n - np.quantile(n, 1 - PLATES_SHARE)) / 0.05 + 0.5, 0, 1)


def point_attribute(me, name):
    data = np.zeros(len(me.vertices), np.float32)    # zero on heaps and timber
    if name in me.attributes:
        me.attributes[name].data.foreach_get("value", data)
    return data


def worn_through(ob, seed):
    """New render worn down to the earth: the splash zone at the foot, in ragged patches, and nothing higher."""
    off = Vector((seed % 89, seed % 47, seed % 23))
    out = np.empty(len(ob.data.vertices), np.float32)
    for i, v in enumerate(ob.data.vertices):
        reach = 0.20 + 0.12 * noise.noise(v.co * 4.0 + off) + 0.05 * noise.noise(v.co * 13.0 + off)
        out[i] = min(1.0, max(0.0, (reach - v.co.z) / 0.05)) * 0.9
    return out


def paint_mask(ob, broken, seed, ao, path, dirt_path):
    me = ob.data
    plaster = "_Plaster" in ob.name
    vert = np.empty(len(me.loops), np.int32)
    me.loops.foreach_get("vertex_index", vert)
    face = 1 - np.repeat(broken.astype(np.float32), 3)
    weights = np.zeros((len(me.loops), 4), np.float32)
    weights[:, 0] = (worn_through(ob, seed) if plaster else plates(ob, seed))[vert] * face
    weights[:, 1] = point_attribute(me, "stone")[vert]
    if not plaster:
        weights[:, 2] = np.maximum(point_attribute(me, "straw") * 0.55, point_attribute(me, "thin"))[vert]
    weights[:, 3] = weathering(ob)[vert] * face * (0.5 if plaster else 1.0)
    img, _ = raster(ob, weights.reshape(-1, 3, 4), MASK, 6)
    # the crevices of the bake hold grime
    k = ao.shape[0] // MASK
    small = ao.reshape(MASK, k, MASK, k).mean(axis=(1, 3))
    dirt = np.clip(img[..., 3] * 0.75 + np.clip((0.92 - small) * 1.3, 0, 0.65), 0, 1)
    dirt *= 1 - np.clip(img[..., 2] * 1.6, 0, 1)              # straw stays pale
    if plaster:
        dirt *= 0.6                                             # clean render
    return save_map(ob.name + "_MASK", img[..., :3], path), save_map(ob.name + "_DIRT", dirt[..., None], dirt_path)


def save_map(name, data, path):
    """An 8 bit map; one channel is repeated to grey, three get a solid alpha."""
    size = data.shape[0]
    rgba = np.ones((size, size, 4), np.float32)
    rgba[..., :data.shape[2] if data.shape[2] > 1 else 3] = np.clip(data, 0, 1)
    img = bpy.data.images.new(name, size, size, alpha=True)
    img.colorspace_settings.name = "Non-Color"
    img.alpha_mode = "CHANNEL_PACKED"
    img.pixels.foreach_set(rgba.ravel())
    img.filepath_raw = path
    img.file_format = "TIFF"
    img.save()
    return img


def bake_surface(ob, high, broken, size, path):
    """Tripo's normals and occlusion onto the game mesh, packed as Enfusion NMO. Faces that are not part of the
    original surface (broken earth, clods, footing, timber) stay flat. Returns the occlusion."""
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
    thin, _ = raster(ob, point_attribute(me, "thin")[vert].reshape(-1, 3, 1), size, 8)
    occlusion = np.maximum(occlusion, 0.85 * thin[..., 0])   # thin straw would come out nearly black
    nmo = np.zeros((size, size, 4), np.float32)
    nmo[..., 0] = nor[..., 0]
    nmo[..., 1] = 1.0 - nor[..., 1]             # DirectX green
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


def preview_material(name, layers, mask, dirt, nmo_path, atlas_m):
    """A Blender stand-in for MatPBRMulti: tiling layers blended by the mask, dirt on top, the global NMO."""
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    N = nt.nodes.new
    out = N("ShaderNodeOutputMaterial")
    bsdf = N("ShaderNodeBsdfPrincipled")
    nt.links.new(bsdf.outputs[0], out.inputs[0])
    uv = N("ShaderNodeUVMap")
    uv.uv_map = "UVMap"

    def texture(path_or_image, linear, vector):
        t = N("ShaderNodeTexImage")
        if isinstance(path_or_image, str):
            t.image = bpy.data.images.load(path_or_image, check_existing=True)
        else:
            t.image = path_or_image
        if linear:
            t.image.colorspace_settings.name = "Non-Color"
        t.image.alpha_mode = "CHANNEL_PACKED"
        nt.links.new(vector, t.inputs[0])
        return t

    sep = N("ShaderNodeSeparateColor")
    nt.links.new(texture(mask, True, uv.outputs[0]).outputs["Color"], sep.inputs[0])

    def mix(a, b, fac):
        m = N("ShaderNodeMix")
        m.data_type = "RGBA"
        nt.links.new(fac, m.inputs["Factor"])
        nt.links.new(a, m.inputs[6])
        nt.links.new(b, m.inputs[7])
        return m.outputs[2]

    col = rough = nor = None
    for i, layer in enumerate(layers):
        if layer is None:
            continue
        mapping = N("ShaderNodeMapping")
        k = atlas_m / TILE[layer]
        mapping.inputs["Scale"].default_value = (k, k, 1)
        nt.links.new(uv.outputs[0], mapping.inputs[0])
        nmo_layer = f"{LAYERS}/DirtWallLayer_{layer}_NMO.tif" if layer != "Stone" else STONE_NMO
        bcr = texture(f"{LAYERS}/DirtWallLayer_{layer}_BCR.tif", False, mapping.outputs[0])
        detail = texture(nmo_layer, True, mapping.outputs[0])
        if i == 0:
            col, rough, nor = bcr.outputs["Color"], bcr.outputs["Alpha"], detail.outputs["Color"]
        else:
            fac = sep.outputs[i - 1]
            col = mix(col, bcr.outputs["Color"], fac)
            rough = mix(rough, bcr.outputs["Alpha"], fac)
            nor = mix(nor, detail.outputs["Color"], fac)

    dsep = N("ShaderNodeSeparateColor")
    nt.links.new(texture(dirt, True, uv.outputs[0]).outputs["Color"], dsep.inputs[0])
    amount = N("ShaderNodeMath")
    amount.operation = "MULTIPLY"
    amount.inputs[1].default_value = DIRT_OPACITY
    nt.links.new(dsep.outputs[0], amount.inputs[0])
    grime = N("ShaderNodeRGB")
    grime.outputs[0].default_value = (*DIRT_COLOR, 1)
    col = mix(col, grime.outputs[0], amount.outputs[0])

    def vmath(op, a, b):
        n = N("ShaderNodeVectorMath")
        n.operation = op
        for i, x in enumerate((a, b)):
            if isinstance(x, tuple):
                n.inputs[i].default_value = x
            elif hasattr(x, "links"):
                nt.links.new(x, n.inputs[i])
        return n.outputs[0]

    glob = texture(nmo_path, True, uv.outputs[0])
    occlude = N("ShaderNodeMapRange")
    occlude.inputs["To Min"].default_value = 0.45
    nt.links.new(glob.outputs["Alpha"], occlude.inputs["Value"])
    nt.links.new(vmath("MULTIPLY", col, occlude.outputs[0]), bsdf.inputs["Base Color"])
    nt.links.new(rough, bsdf.inputs["Roughness"])
    # both NMOs are DirectX: flip green back; the two tilts add up, Z is rebuilt by the normalisation
    def opengl(socket):
        return vmath("ADD", vmath("MULTIPLY", socket, (1.0, -1.0, 0.0)), (0.0, 1.0, 0.0))

    both = vmath("ADD", vmath("ADD", opengl(glob.outputs["Color"]), opengl(nor)), (-0.5, -0.5, 1.0))
    nmap = N("ShaderNodeNormalMap")
    nmap.uv_map = "UVMap"
    nt.links.new(both, nmap.inputs["Color"])
    nt.links.new(nmap.outputs[0], bsdf.inputs["Normal"])
    return mat


def timber_material():
    mat = bpy.data.materials["Timber"]
    nt = mat.node_tree
    bsdf = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")
    bsdf.inputs["Base Color"].default_value = (0.11, 0.07, 0.042, 1)
    bsdf.inputs["Roughness"].default_value = 0.85


bpy.ops.wm.open_mainfile(filepath=f"{WORK}/DirtWall_shapes.blend")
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

report = {"tile_m": TILE, "dirt_color": DIRT_COLOR, "dirt_opacity": DIRT_OPACITY, "models": {}}
walls = sorted((o for o in bpy.data.objects if o.name.startswith("DirtWall_")), key=lambda o: o.name)
highs = [o for o in bpy.data.objects if o.name.startswith("HIGH_")]
for o in walls + highs:
    o.location = (0, 0, 0)
    o.hide_render = True
if ONLY:
    for o in [o for o in walls if o.name[len("DirtWall_"):] not in ONLY]:
        walls.remove(o)
        bpy.data.objects.remove(o)
for ob in walls:
    wall = ob.name.split("_")[1]
    damaged = ob.name.endswith(("_Breached", "_Rubble"))
    high = bpy.data.objects[f"HIGH_{wall}"]
    reduce(ob)
    atlas_m = unwrap(ob)
    names = slot_names(ob)
    # slot 0 wall face, 1 broken earth, 2 timber
    slot = np.array([{"Broken": 1, "Timber": 2}.get(names[p.material_index], 0) for p in ob.data.polygons], np.int32)
    size = BAKE_DAMAGED if damaged else BAKE
    for o in walls + highs:
        o.hide_render = o not in (ob, high)     # nothing else may cast occlusion into the bake
    ao = bake_surface(ob, high, slot == 1, size, f"{WORK}/{ob.name}_NMO.tif")
    seed = sum(map(ord, wall)) * 7919
    mask, dirt = paint_mask(ob, slot == 1, seed, ao, f"{WORK}/{ob.name}_MASK.tif", f"{WORK}/{ob.name}_DIRT.tif")
    nmo = f"{WORK}/{ob.name}_NMO.tif"
    ob.data.materials.clear()
    ob.data.materials.append(preview_material(ob.name, PLASTER_LAYERS if "_Plaster" in ob.name else FACE_LAYERS, mask, dirt, nmo, atlas_m))
    ob.data.materials.append(preview_material(ob.name + "_Broken", BROKEN_LAYERS, mask, dirt, nmo, atlas_m))
    if (slot == 2).any():
        ob.data.materials.append(bpy.data.materials["Timber"])
        timber_material()
    ob.data.polygons.foreach_set("material_index", slot)
    ob.hide_render = True
    tris = [int((slot == i).sum()) for i in range(3)]
    report["models"][ob.name] = {"atlas_m": round(atlas_m, 4), "tris_mud": tris[0], "tris_broken": tris[1],
                                 "tris_timber": tris[2]}
    log(f"{ob.name}: {tris[0]} face + {tris[1]} broken + {tris[2]} timber tris, bake {size}")

for o in highs:
    bpy.data.objects.remove(o)
for o in walls:
    o.hide_render = False
for _ in range(2):
    for block in (bpy.data.meshes, bpy.data.materials, bpy.data.images):
        for x in list(block):
            if x.users == 0:
                block.remove(x)
json.dump(report, open(f"{WORK}/report{TAG}.json", "w"), indent=1)
bpy.ops.wm.save_as_mainfile(filepath=f"{WORK}/DirtWall_textured{TAG}.blend")
log("saved")

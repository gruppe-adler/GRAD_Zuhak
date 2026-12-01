"""High-poly castle -> game meshes, split into four sections.

    blender --background --factory-startup --python build_game.py -- mesh
    blender --background --factory-startup --python build_game.py -- bake
    blender --background --factory-startup --python build_game.py -- paint

mesh:  decimate, drop the hidden underside, split into sections A-D (west to east)
       and materials Wall/Ground/Cave, shared normals across every cut, UVs,
       colliders. Writes _scratch/game.blend and _scratch/game_report.json.
bake:  global NMO (tangent normal + occlusion) per section and material.
paint: MaskMap (layers 2-4) and dirt mask per section and material.

Textures go to Prefabs/Structures/ZohakCastle_01/.
"""
import bpy, bmesh, json, math, os, sys, time
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree

HERE = os.path.dirname(os.path.abspath(__file__))
SCRATCH = os.path.join(HERE, "_scratch")
ADDON = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
NAME = "ZohakCastle_01"
# textures go to a staging folder when TEX_DIR is set: Workbench imports a .tif the moment it appears in the
# prefab folder, which fails while Blender is still writing it
DEST = os.environ.get("TEX_DIR") or os.path.join(ADDON, "Prefabs", "Structures", NAME)

SECTIONS = "ABCD"
CUTS = (-27.0, 0.5, 28.0)
MATERIALS = ("Wall", "Ground", "Cave")
LOD0_TRIS = 640_000          # whole castle, about 160k per section
PIVOT = Vector((0.0, 0.0, 2.2))   # ground line of the lower caves
COLLIDER_TRIS = 26_000       # per section
RES = {"Wall": 2048, "Ground": 2048, "Cave": 2048}
AO_FLOOR = {"Wall": 0.45, "Ground": 0.45, "Cave": 0.45}
SECTION_LIMIT = 65000

T0 = time.time()


def log(*a):
    print("GM %6.0fs" % (time.time() - T0), *a, flush=True)


def load(name):
    path = os.path.join(HERE, name)
    ns = {"__file__": path, "__name__": "x"}
    exec(compile(open(path).read(), path, "exec"), ns)
    return ns


Z = load("zones.py")
value_noise, fbm = Z["value_noise"], Z["fbm"]


def activate(ob):
    bpy.ops.object.select_all(action="DESELECT")
    ob.hide_set(False)
    ob.select_set(True)
    bpy.context.view_layer.objects.active = ob


def apply(ob, kind, **settings):
    m = ob.modifiers.new("m", kind)
    for k, v in settings.items():
        setattr(m, k, v)
    activate(ob)
    bpy.ops.object.modifier_apply(modifier=m.name)


def tris_of(ob):
    ob.data.calc_loop_triangles()
    return len(ob.data.loop_triangles)


def arrays(me):
    n = len(me.vertices)
    co = np.empty(n * 3, np.float32)
    me.vertices.foreach_get("co", co)
    no = np.empty(n * 3, np.float32)
    me.vertex_normals.foreach_get("vector", no)
    return co.reshape(-1, 3), no.reshape(-1, 3)


def new_mesh_object(name, co, faces):
    me = bpy.data.meshes.new(name)
    me.from_pydata(co.tolist(), [], faces.tolist())
    me.update()
    ob = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(ob)
    return ob


def subset(co, tri, keep, attrs):
    """Vertices and triangles of the selected faces, with per-vertex attributes carried along."""
    t = tri[keep]
    used, inverse = np.unique(t, return_inverse=True)
    return co[used], inverse.reshape(-1, 3), {k: v[used] for k, v in attrs.items()}


def load_high():
    for o in list(bpy.data.objects):
        bpy.data.objects.remove(o)
    with bpy.data.libraries.load(os.path.join(SCRATCH, "HI_Castle.blend")) as (src, dst):
        dst.objects = ["HI_Castle"]
    hi = bpy.data.objects["HI_Castle"]
    bpy.context.scene.collection.objects.link(hi)
    return hi


def zone_of(me):
    n = len(me.vertices)
    z = np.empty(n * 4, np.float32)
    me.attributes["zone"].data.foreach_get("color", z)
    return z.reshape(-1, 4)[:, :3].copy()


# ---------------------------------------------------------------- stage: mesh
def underside(ob):
    """Delete the bottom skin of the shell: faces looking down with nothing below them."""
    bm = bmesh.new()
    bm.from_mesh(ob.data)
    bm.normal_update()
    bvh = BVHTree.FromBMesh(bm)
    down = Vector((0, 0, -1))
    doomed = []
    for f in bm.faces:
        # the flat bottom of the footing, deep underground; its walls stay closed
        if f.normal.z < -0.5 and f.calc_center_median().z < -2.15:
            doomed.append(f)
    bmesh.ops.delete(bm, geom=doomed, context="FACES")
    # crumbs: small loose islands left by the voxel carve
    seen, crumbs = set(), []
    for f in bm.faces:
        if f in seen:
            continue
        island, stack = [f], [f]
        seen.add(f)
        while stack:
            for e in stack.pop().edges:
                for g in e.link_faces:
                    if g not in seen:
                        seen.add(g)
                        island.append(g)
                        stack.append(g)
        if len(island) < 400:
            crumbs.extend(island)
    if crumbs:
        bmesh.ops.delete(bm, geom=crumbs, context="FACES")
    loose = [v for v in bm.verts if not v.link_faces]
    bmesh.ops.delete(bm, geom=loose, context="VERTS")
    bm.to_mesh(ob.data)
    bm.free()
    log("underside removed", len(doomed), "faces, crumbs", len(crumbs))


def smooth_labels(neigh, labels, rounds):
    """Majority vote over edge neighbours, so box projection charts do not shred."""
    for _ in range(rounds):
        votes = np.zeros((len(labels), 6), np.int16)
        votes[np.arange(len(labels)), labels] += 1
        for k in range(3):
            ok = neigh[:, k] >= 0
            np.add.at(votes, (np.nonzero(ok)[0], labels[neigh[ok, k]]), 1)
        best = votes.argmax(1)
        better = votes[np.arange(len(labels)), best] > votes[np.arange(len(labels)), labels]
        labels = np.where(better, best, labels)
    return labels


def neighbours(tri):
    edges = np.sort(np.stack([tri[:, [0, 1]], tri[:, [1, 2]], tri[:, [2, 0]]], 1).reshape(-1, 2), 1)
    face = np.repeat(np.arange(len(tri)), 3)
    side = np.tile(np.arange(3), len(tri))
    order = np.lexsort((edges[:, 1], edges[:, 0]))
    e, f, s = edges[order], face[order], side[order]
    same = np.all(e[1:] == e[:-1], 1)
    out = np.full((len(tri), 3), -1)
    i = np.nonzero(same)[0]
    out[f[i], s[i]] = f[i + 1]
    out[f[i + 1], s[i + 1]] = f[i]
    return out


def overlap_layers(co, tri, neigh, labels, u, w, depth, cell=0.06, apart=0.25):
    """Layer number per face: faces of one connected chart that lie over each
    other in projection get different numbers, so they do not share texels."""
    chart = np.full(len(tri), -1)
    listed, kinds = neigh.tolist(), labels.tolist()
    count = 0
    for first in range(len(tri)):
        if chart[first] >= 0:
            continue
        chart[first] = count
        stack = [first]
        while stack:
            f = stack.pop()
            for g in listed[f]:
                if g >= 0 and chart[g] < 0 and kinds[g] == kinds[f]:
                    chart[g] = count
                    stack.append(g)
        count += 1
    # 21 sample points per triangle: with only a few, two overlapping triangles of 15-30 cm almost never put a
    # sample into the same grid cell, and stacked floors of one chart (joined by stairs) kept sharing texels
    steps = 5
    bary = np.array([[i, j, steps - i - j] for i in range(steps + 1) for j in range(steps + 1 - i)], np.float64) / steps
    su, sw, sd = (u @ bary.T), (w @ bary.T), (depth @ bary.T)          # (faces, samples)
    face = np.repeat(np.arange(len(tri)), len(bary))
    key_u = np.floor(su / cell).astype(np.int64).ravel()
    key_w = np.floor(sw / cell).astype(np.int64).ravel()
    key_c = chart[face]
    d = sd.ravel()
    order = np.lexsort((d, key_w, key_u, key_c))
    same = ((key_c[order][1:] == key_c[order][:-1]) & (key_u[order][1:] == key_u[order][:-1])
            & (key_w[order][1:] == key_w[order][:-1]))
    jump = np.concatenate([[False], same & (np.diff(d[order]) > apart)])
    start = np.concatenate([[True], ~same])
    total = np.cumsum(jump)
    rank = total - np.maximum.accumulate(np.where(start, total, 0))   # depth steps below, per cell
    layer = np.zeros(len(tri), np.int64)
    np.maximum.at(layer, face[order], rank)
    return np.minimum(layer, 6)


def box_unwrap(ob, rotate):
    """Unique box projected UVs. rotate=False keeps islands upright, so the
    sandstone beds of the tiling layer stay level."""
    me = ob.data
    co, _ = arrays(me)
    me.calc_loop_triangles()
    tri = np.array([t.vertices for t in me.loop_triangles])
    assert len(tri) == len(me.polygons)
    n = np.cross(co[tri[:, 1]] - co[tri[:, 0]], co[tri[:, 2]] - co[tri[:, 0]])
    n /= np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-9)
    neigh = neighbours(tri)
    # classes and charts come from smoothed face normals
    sn = n.copy()
    for _ in range(6):
        acc = sn.copy()
        for k in range(3):
            ok = neigh[:, k] >= 0
            acc[ok] += sn[neigh[ok, k]]
        sn = acc / np.maximum(np.linalg.norm(acc, axis=1, keepdims=True), 1e-9)
    axis = np.argmax(np.abs(sn) * [1.0, 1.0, 1.05], axis=1)
    sign = (sn[np.arange(len(sn)), axis] < 0).astype(int)
    labels = smooth_labels(neigh, axis * 2 + sign, 6)
    # never leave a face on a projection that squashes it
    a, s = labels // 2, labels % 2
    facing = n[np.arange(len(n)), a] * np.where(s, -1, 1)
    bad = facing < 0.3
    best = np.argmax(np.abs(n), 1)
    labels = np.where(bad, best * 2 + (n[np.arange(len(n)), best] < 0), labels)
    a, s = labels // 2, labels % 2
    loops = np.empty(len(me.loops), np.int32)
    me.loops.foreach_get("vertex_index", loops)
    v = co[loops]
    la, ls = np.repeat(a, 3), np.repeat(s, 3)
    flip = np.where(ls, -1.0, 1.0)
    u = np.where(la == 0, v[:, 1] * flip, np.where(la == 1, -v[:, 0] * flip, v[:, 0]))
    w = np.where(la == 2, v[:, 1] * flip, v[:, 2])
    depth = np.where(la == 0, v[:, 0], np.where(la == 1, v[:, 1], v[:, 2]))
    layer = overlap_layers(co, tri, neigh, labels, u.reshape(-1, 3), w.reshape(-1, 3), depth.reshape(-1, 3))
    log("faces moved off overlapping texels", int((layer > 0).sum()))
    uv = np.stack([u + la * 400.0 + ls * 200.0, w + np.repeat(layer, 3) * 150.0], 1)
    uv -= uv.min(0)
    uv /= uv.max()
    if not me.uv_layers:
        me.uv_layers.new(name="UVMap")
    me.uv_layers[0].data.foreach_set("uv", uv.astype(np.float32).ravel())
    activate(ob)
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.context.scene.tool_settings.use_uv_select_sync = True
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.uv.select_all(action="SELECT")
    bpy.ops.uv.average_islands_scale()
    bpy.ops.uv.pack_islands(margin=0.0015, rotate=rotate, shape_method="AABB")
    bpy.ops.object.mode_set(mode="OBJECT")
    return uv_stats(ob)


def uv_stats(ob):
    me = ob.data
    me.calc_loop_triangles()
    uv = np.empty(len(me.loops) * 2, np.float32)
    me.uv_layers[0].data.foreach_get("uv", uv)
    uv = uv.reshape(-1, 3, 2)
    au = np.abs((uv[:, 1, 0] - uv[:, 0, 0]) * (uv[:, 2, 1] - uv[:, 0, 1])
                - (uv[:, 2, 0] - uv[:, 0, 0]) * (uv[:, 1, 1] - uv[:, 0, 1])).sum() / 2
    a3 = sum(t.area for t in me.loop_triangles)
    return {"metres_per_uv": round(math.sqrt(a3 / au), 2), "uv_fill": round(float(au), 3), "area_m2": round(a3, 1)}


def merge_islands(tri, material, smallest=700, rounds=3):
    """A small patch of one material inside another shows as a hard edged polygon:
    hand such patches to whatever surrounds them."""
    neigh = neighbours(tri)
    for _ in range(rounds):
        seen = np.zeros(len(tri), bool)
        changed = 0
        listed, kinds = neigh.tolist(), material.tolist()
        for first in range(len(tri)):
            if seen[first]:
                continue
            kind = kinds[first]
            seen[first] = True
            island, border, stack = [first], [0, 0, 0], [first]
            while stack:
                for g in listed[stack.pop()]:
                    if g < 0:
                        continue
                    if kinds[g] != kind:
                        border[kinds[g]] += 1
                    elif not seen[g]:
                        seen[g] = True
                        island.append(g)
                        stack.append(g)
            if len(island) < smallest and sum(border):
                material[island] = int(np.argmax(border))
                changed += len(island)
        log("merged stray faces", changed)
        if not changed:
            break
    return material


def set_normals(ob, normals):
    me = ob.data
    me.polygons.foreach_set("use_smooth", np.ones(len(me.polygons), bool))
    me.normals_split_custom_set_from_vertices(normals.tolist())


def colliders(hi):
    ob = hi.copy()
    ob.data = hi.data.copy()
    bpy.context.scene.collection.objects.link(ob)
    ob.data.attributes.remove(ob.data.attributes["zone"])
    apply(ob, "REMESH", mode="VOXEL", voxel_size=0.14)
    apply(ob, "SMOOTH", factor=0.5, iterations=2)
    log("collider remesh", tris_of(ob))
    apply(ob, "DECIMATE", ratio=COLLIDER_TRIS * 4.6 / tris_of(ob), use_collapse_triangulate=True)
    ob.data.validate()
    # the walk test needs the closed shell, so keep a copy before the bottom goes
    walk = ob.copy()
    walk.data = ob.data.copy()
    walk.name = "walk_collider"
    bpy.context.scene.collection.objects.link(walk)
    underside(ob)
    me = ob.data
    co, _ = arrays(me)
    me.calc_loop_triangles()
    tri = np.array([t.vertices for t in me.loop_triangles])
    section = np.searchsorted(CUTS, co[tri].mean(1)[:, 0])
    bpy.data.objects.remove(ob)
    out = []
    for i, letter in enumerate(SECTIONS):
        c, t, _ = subset(co, tri, section == i, {})
        name = f"UTM_{NAME}_{letter}"
        o = new_mesh_object(name, c - np.array(PIVOT, np.float32), t)
        mat = bpy.data.materials.get("Stone") or bpy.data.materials.new("Stone")
        o.data.materials.append(mat)
        o["usage"] = "BuildingFireView"
        out.append(o)
        log(name, len(t), "tris")
    return out


def stage_mesh():
    hi = load_high()
    log("high poly", len(hi.data.vertices), "verts")
    cols = colliders(hi)

    lo = hi.copy()
    lo.data = hi.data.copy()
    lo.name = "whole"
    bpy.context.scene.collection.objects.link(lo)
    bpy.data.objects.remove(hi)
    underside(lo)
    apply(lo, "DECIMATE", ratio=LOD0_TRIS / tris_of(lo), use_collapse_triangulate=True)
    lo.data.validate()
    log("decimated", tris_of(lo))

    me = lo.data
    co, no = arrays(me)
    me.calc_loop_triangles()
    tri = np.array([t.vertices for t in me.loop_triangles])
    zone = zone_of(me)
    face_zone = zone[tri].mean(1)
    carved, mud = face_zone[:, 2] > 0.5, face_zone[:, 0] > 0.5
    material = merge_islands(tri, np.where(carved, 2, np.where(mud, 0, 1)))
    section = np.searchsorted(CUTS, co[tri].mean(1)[:, 0])
    bpy.data.objects.remove(lo)

    report = {"sections": {}}
    shift = np.array(PIVOT, np.float32)
    for i, letter in enumerate(SECTIONS):
        report["sections"][letter] = {}
        for m, mname in enumerate(MATERIALS):
            keep = (section == i) & (material == m)
            c, t, extra = subset(co, tri, keep, {"no": no, "zone": zone})
            ob = new_mesh_object(f"P_{letter}_{mname}", c - shift, t)
            mat_name = f"{NAME}_{letter}_{mname}"
            ob.data.materials.append(bpy.data.materials.get(mat_name) or bpy.data.materials.new(mat_name))
            for key, value in extra.items():
                attr = ob.data.attributes.new("src_" + key, "FLOAT_VECTOR", "POINT")
                attr.data.foreach_set("vector", value.astype(np.float32).ravel())
            stats = box_unwrap(ob, rotate=mname == "Cave")
            set_normals(ob, extra["no"])
            stats["tris"] = int(len(t))
            report["sections"][letter][mname] = stats
            log(letter, mname, stats)
    json.dump(report, open(os.path.join(SCRATCH, "game_report.json"), "w"), indent=1)
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(SCRATCH, "game.blend"), compress=False)
    log("saved game.blend")


# ---------------------------------------------------------------- stage: bake
def save_tif(path, rgb, alpha=None):
    res = rgb.shape[0]
    name = os.path.basename(path)
    old = bpy.data.images.get(name)
    if old:
        bpy.data.images.remove(old)
    im = bpy.data.images.new(name, res, res, alpha=alpha is not None, is_data=True)
    im.colorspace_settings.name = "Non-Color"
    if alpha is not None:
        im.alpha_mode = "CHANNEL_PACKED"
    rgba = np.ones((res, res, 4), np.float32)
    rgba[..., :3] = np.clip(rgb, 0, 1)
    if alpha is not None:
        rgba[..., 3] = np.clip(alpha, 0, 1)
    im.pixels.foreach_set(rgba.ravel())
    im.filepath_raw = path
    im.file_format = "TIFF"
    im.save()
    bpy.data.images.remove(im)


def gpu():
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    prefs = bpy.context.preferences.addons["cycles"].preferences
    for kind in ("HIP", "OPTIX", "CUDA", "ONEAPI"):
        try:
            prefs.compute_device_type = kind
        except TypeError:
            continue
        prefs.get_devices()
        found = [d for d in prefs.devices if d.type == kind]
        if found:
            for d in prefs.devices:
                d.use = d.type == kind
            scene.cycles.device = "GPU"
            log("baking on", kind)
            return
    log("baking on CPU")


def pixels(im):
    a = np.empty(im.size[0] * im.size[1] * 4, np.float32)
    im.pixels.foreach_get(a)
    return a.reshape(im.size[1], im.size[0], 4)


def stage_bake():
    bpy.ops.wm.open_mainfile(filepath=os.path.join(SCRATCH, "game.blend"))
    with bpy.data.libraries.load(os.path.join(SCRATCH, "HI_Castle.blend")) as (src, dst):
        dst.objects = ["HI_Castle"]
    hi = bpy.data.objects["HI_Castle"]
    scene = bpy.context.scene
    scene.collection.objects.link(hi)
    shift = -PIVOT
    hi.location = shift
    hi.data.materials.clear()
    gpu()
    if scene.world is None:
        scene.world = bpy.data.worlds.new("w")
    scene.world.light_settings.distance = 1.8
    os.makedirs(DEST, exist_ok=True)
    for letter in SECTIONS:
        for mname in MATERIALS:
            lo = bpy.data.objects[f"P_{letter}_{mname}"]
            res = RES[mname]
            result = {}
            for kind, samples in (("NORMAL", 4), ("AO", 48)):
                im = bpy.data.images.new("bake", res, res, alpha=True, is_data=True)
                im.colorspace_settings.name = "Non-Color"
                im.generated_color = (0, 0, 0, 0)
                mat = lo.data.materials[0]
                mat.use_nodes = True
                node = mat.node_tree.nodes.new("ShaderNodeTexImage")
                node.image = im
                mat.node_tree.nodes.active = node
                for o in scene.objects:
                    o.hide_render = o not in (lo, hi)
                bpy.ops.object.select_all(action="DESELECT")
                hi.select_set(True)
                lo.select_set(True)
                bpy.context.view_layer.objects.active = lo
                scene.cycles.samples = samples
                bake = scene.render.bake
                bake.use_selected_to_active = True
                bake.cage_extrusion = 0.16
                bake.max_ray_distance = 0.36
                bake.margin = 8
                bake.normal_g = "NEG_Y"          # Enfusion / DirectX
                bpy.ops.object.bake(type=kind, use_clear=True)
                result[kind] = pixels(im).copy()
                mat.node_tree.nodes.remove(node)
                bpy.data.images.remove(im)
            normal = result["NORMAL"][..., :3]
            covered = normal[..., 2] > 0.2
            normal[~covered] = (0.5, 0.5, 1.0)
            ao = np.where(covered, result["AO"][..., 0], 1.0)
            floor = AO_FLOOR[mname]
            ao = floor + (1 - floor) * ao
            rgb = normal.copy()
            rgb[..., 2] = 0.0                    # metalness
            save_tif(os.path.join(DEST, f"{NAME}_{letter}_{mname}_NMO.tif"), rgb, ao)
            np.save(os.path.join(SCRATCH, f"ao_{letter}_{mname}.npy"), result["AO"][..., 0].astype(np.float16))
            log("baked", letter, mname, "coverage", round(float(covered.mean()), 3))


# ---------------------------------------------------------------- stage: paint
def raster(ob, res, per_vertex):
    """Per-texel interpolation of vertex data over the UV layout."""
    me = ob.data
    me.calc_loop_triangles()
    uv = np.empty(len(me.loops) * 2, np.float32)
    me.uv_layers[0].data.foreach_get("uv", uv)
    uv = uv.reshape(-1, 2) * res - 0.5
    tri = np.array([t.vertices for t in me.loop_triangles])
    loops = np.array([t.loops for t in me.loop_triangles])
    out = np.zeros((res, res, per_vertex.shape[1]), np.float32)
    cov = np.zeros((res, res), bool)
    corner = uv[loops]
    lo = np.maximum(np.floor(corner.min(1) - 1).astype(int), 0)
    hi = np.minimum(np.ceil(corner.max(1) + 1).astype(int), res - 1)
    for i in range(len(tri)):
        (x0, y0), (x1, y1), (x2, y2) = corner[i]
        den = (y1 - y2) * (x0 - x2) + (x2 - x1) * (y0 - y2)
        if abs(den) < 1e-9:
            continue
        xs = np.arange(lo[i, 0], hi[i, 0] + 1)
        ys = np.arange(lo[i, 1], hi[i, 1] + 1)[:, None]
        a = ((y1 - y2) * (xs - x2) + (x2 - x1) * (ys - y2)) / den
        b = ((y2 - y0) * (xs - x2) + (x0 - x2) * (ys - y2)) / den
        c = 1 - a - b
        # a one texel skirt so the mip chain does not pull in background
        slack = -1.2 / max(math.sqrt(abs(den)), 1.0)
        inside = (a >= slack) & (b >= slack) & (c >= slack)
        if not inside.any():
            continue
        iy, ix = np.nonzero(inside)
        w = np.stack([a[iy, ix], b[iy, ix], c[iy, ix]], 1).astype(np.float32)
        out[iy + lo[i, 1], ix + lo[i, 0]] = w @ per_vertex[tri[i]]
        cov[iy + lo[i, 1], ix + lo[i, 0]] = True
    return out, cov


def step(a, b, v):
    t = np.clip((v - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def layer_weights(mname, p, n, zone):
    """RGB = coverage of layers 2, 3, 4 and the dirt strength. Coverage follows the citadel tower
    (bricks about 40 %, dust 15 %, darker brick 25 %, dirt 25 %).

    Wall:   1 red mud mortar, 2 mud brick, 3 tan lime clay and dust, 4 darker brick
    Ground: 1 red earth, 2 scree, 3 layered sandstone, 4 pale sandstone
    Cave:   1 hewn red rock, 2 scree on the floor, 3 trodden dust on the floor, 4 cracked mud patches
    """
    rock = zone[:, 1]
    up = n[:, 2]
    flat = step(0.55, 0.85, up)
    out = np.zeros((len(p), 3), np.float32)
    if mname == "Wall":
        upright = 1 - step(0.35, 0.6, np.abs(up))
        # brickwork shows in broad stretches where the plaster has fallen, wider than tall
        brick = step(0.47, 0.53, fbm(p * [0.17, 0.17, 0.30] + 3.1, 3, 301) + (value_noise(p * 2.2, 307) - 0.5) * 0.10)
        out[:, 0] = brick * upright
        out[:, 1] = np.maximum(flat * step(0.4, 0.65, fbm(p * 0.9, 3, 303)) * 0.55,
                               step(0.65, 0.73, fbm(p * 0.45 + 9.7, 4, 302)) * 0.55)
        out[:, 2] = brick * upright * step(0.48, 0.60, fbm(p * 0.55 + 1.3, 3, 308))
        streak = value_noise(p * [1.1, 1.1, 0.09], 304) * 0.65 + value_noise(p * [2.6, 2.6, 0.2], 305) * 0.35
        dirt = step(0.56, 0.76, streak) * (1 - flat) * 0.55 + step(0.55, 0.8, fbm(p * 0.11, 3, 306)) * 0.25
    elif mname == "Ground":
        slope = 1 - step(0.4, 0.78, up)
        out[:, 0] = np.maximum(step(0.48, 0.60, fbm(p * 0.45, 4, 311)), slope * 0.35) * (1 - rock)
        ledge = flat * 0.7
        out[:, 1] = rock * (1 - ledge)
        # pale beds on the rock, wind blown dust in loose patches on the earth
        dust = step(0.50, 0.66, fbm(p * 0.22 + 7.0, 4, 314) + (value_noise(p * 1.7, 315) - 0.5) * 0.12)
        out[:, 2] = (rock * (1 - ledge) * step(0.46, 0.60, fbm(p * 0.14 + 5.0, 3, 312))
                     + (1 - rock) * dust * (0.35 + 0.45 * flat))
        dirt = step(0.50, 0.68, fbm(p * 0.16 + 13.0, 4, 313)) * 0.55 * (1 - rock * 0.6)
    else:
        out[:, 0] = step(0.6, 0.85, up)
        out[:, 1] = step(0.6, 0.85, up) * step(0.48, 0.6, fbm(p * 0.8, 3, 321)) * 0.7
        out[:, 2] = (1 - step(0.4, 0.7, up)) * step(0.52, 0.62, fbm(p * 0.45 + 2.0, 3, 323))
        dirt = step(0.45, 0.7, fbm(p * 0.5, 4, 322)) * 0.5
    # colour drift on a large scale keeps any two stretches of wall apart
    dirt = np.clip(dirt + step(0.55, 0.75, fbm(p * 0.09 + 21.0, 3, 330)) * 0.18, 0, 1)
    return out, dirt.astype(np.float32)


def vector_attr(me, name):
    a = np.empty(len(me.vertices) * 3, np.float32)
    me.attributes[name].data.foreach_get("vector", a)
    return a.reshape(-1, 3)


BORDER_FADE = (0.15, 1.1)      # metres from a material border over which the layers fade in
BORDER_DIRT = 0.15


def border_tree():
    """Points that two materials share (they were split from one mesh)."""
    from mathutils import kdtree
    kinds = {}
    for o in bpy.data.objects:
        if not o.name.startswith("P_"):
            continue
        co, _ = arrays(o.data)
        kind = o.name.rsplit("_", 1)[1]
        for key in map(tuple, np.round(co, 3).tolist()):
            kinds.setdefault(key, set()).add(kind)
    shared = [k for k, v in kinds.items() if len(v) > 1]
    tree = kdtree.KDTree(len(shared))
    for i, k in enumerate(shared):
        tree.insert(k, i)
    tree.balance()
    log("material border points", len(shared))
    return tree


def stage_paint():
    bpy.ops.wm.open_mainfile(filepath=os.path.join(SCRATCH, "game.blend"))
    tree = border_tree()
    for letter in SECTIONS:
        for mname in MATERIALS:
            ob = bpy.data.objects[f"P_{letter}_{mname}"]
            me = ob.data
            res = RES[mname]
            co, _ = arrays(me)
            away = np.array([tree.find(c)[2] for c in co.tolist()], np.float32)
            fade_v = step(BORDER_FADE[0], BORDER_FADE[1], away)
            data = np.concatenate([co + np.array(PIVOT, np.float32), vector_attr(me, "src_no"), vector_attr(me, "src_zone"),
                                   fade_v[:, None]], 1)
            tex, cov = raster(ob, res, data)
            fade = tex[cov][:, 9]
            p, n, zone = tex[cov][:, 0:3], tex[cov][:, 3:6], tex[cov][:, 6:9]
            n = n / np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-6)
            weights = np.zeros((len(p), 3), np.float32)
            dirt = np.zeros(len(p), np.float32)
            for k in range(0, len(p), 600_000):
                sl = slice(k, k + 600_000)
                weights[sl], dirt[sl] = layer_weights(mname, p[sl], n[sl], zone[sl])
            weights *= fade[:, None]
            dirt = dirt * fade + BORDER_DIRT * (1 - fade)
            mask = np.zeros((res, res, 3), np.float32)
            mask[cov] = weights
            ao = np.load(os.path.join(SCRATCH, f"ao_{letter}_{mname}.npy")).astype(np.float32)
            cavity = step(0.55, 0.12, ao[cov]) * (0.3 if mname == "Cave" else 0.55)
            dmask = np.zeros((res, res), np.float32)
            dmask[cov] = np.clip(dirt + cavity, 0, 1)
            save_tif(os.path.join(DEST, f"{NAME}_{letter}_{mname}_MASK.tif"), mask)
            save_tif(os.path.join(DEST, f"{NAME}_{letter}_{mname}_DirtMASK.tif"), np.dstack([dmask] * 3))
            log("painted", letter, mname)


if __name__ == "__main__":
    stage = sys.argv[sys.argv.index("--") + 1]
    {"mesh": stage_mesh, "bake": stage_bake, "paint": stage_paint}[stage]()
    log("stage", stage, "done")

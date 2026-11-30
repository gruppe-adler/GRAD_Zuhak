# game stones: LODs, shared UV atlas, normal/AO and foot-dust bakes, convex collider, one FBX per stone
import bpy, bmesh, sys, json, math, os
import numpy as np
from mathutils import Vector, Matrix

dest, work = sys.argv[sys.argv.index("--") + 1:]
PICKS = [2, 7, 12, 16, 17, 21, 29, 30]
RES = 2048
sc = bpy.context.scene


def activate(o):
    bpy.ops.object.select_all(action='DESELECT')
    o.select_set(True)
    bpy.context.view_layer.objects.active = o


def decimate(o, tris):
    activate(o)
    m = o.modifiers.new("d", 'DECIMATE')
    m.ratio = min(1.0, tris / sum(len(q.vertices) - 2 for q in o.data.polygons))
    m.use_collapse_triangulate = True
    bpy.ops.object.modifier_apply(modifier="d")


def copy(o, name):
    c = o.copy()
    c.data = o.data.copy()
    c.name = c.data.name = name
    sc.collection.objects.link(c)
    return c


highs, lows, info = [], [], {}
for n, p in enumerate(PICKS):
    h = bpy.data.objects[f"C{p:02d}"]
    h.data.transform(Matrix.Translation((0, 0, -h["ground"])))   # pivot on the earth line
    h.location = (n * 1.5, 0, 0)
    name = f"SP_StairStone_{n + 1:02d}"
    low = copy(h, name + "_LOD0")
    decimate(low, 700)
    for key in list(low.keys()):
        del low[key]
    low.data.shade_smooth()
    highs.append(h)
    lows.append(low)
for o in list(sc.collection.all_objects):
    if o not in highs and o not in lows:
        bpy.data.objects.remove(o)
bpy.context.view_layer.update()

# one atlas for all stones
mat = bpy.data.materials.new("SP_StairStone")
for low in lows:
    low.data.materials.clear()
    low.data.materials.append(mat)
    while low.data.uv_layers:
        low.data.uv_layers.remove(low.data.uv_layers[0])
    low.data.uv_layers.new(name="UVMap")
for low in lows:                                        # one seam, around the equator below the earth line
    bm = bmesh.new()
    bm.from_mesh(low.data)
    bm.faces.ensure_lookup_table()
    up = [f.calc_center_median().z > -0.012 for f in bm.faces]
    for it in range(3):
        for f in bm.faces:
            nb = [up[g.index] for e in f.edges for g in e.link_faces if g != f]
            if sum(v != up[f.index] for v in nb) >= 2:
                up[f.index] = not up[f.index]
    for e in bm.edges:
        e.seam = len(e.link_faces) == 2 and up[e.link_faces[0].index] != up[e.link_faces[1].index]
    bm.to_mesh(low.data)
    bm.free()
bpy.ops.object.select_all(action='DESELECT')
for low in lows:
    low.hide_set(False)
    low.select_set(True)
bpy.context.view_layer.objects.active = lows[0]
bpy.ops.object.mode_set(mode='EDIT')
bpy.ops.mesh.select_all(action='SELECT')
bpy.ops.uv.unwrap(method='MINIMUM_STRETCH', iterations=60, margin=0.004)
bpy.ops.uv.select_all(action='SELECT')
bpy.ops.uv.average_islands_scale()
bpy.ops.uv.pack_islands(rotate=True, margin=0.006, margin_method='FRACTION')
bpy.ops.object.mode_set(mode='OBJECT')
a3 = a2 = 0.0
for low in lows:
    uv = low.data.uv_layers[0].data
    for p in low.data.polygons:
        q = [Vector(uv[i].uv) for i in p.loop_indices]
        a2 += abs((q[1] - q[0]).cross(q[2] - q[0])) / 2
        a3 += p.area
mpu = math.sqrt(a3 / a2)
print("S m_per_uv", round(mpu, 3), "px/m", round(RES / mpu), "coverage", round(a2, 3), "area m2", round(a3, 2), flush=True)

# ---- bakes
sc.render.engine = 'CYCLES'
pr = bpy.context.preferences.addons["cycles"].preferences
for t in ("OPTIX", "CUDA", "HIP", "ONEAPI"):
    try:
        pr.compute_device_type = t
    except TypeError:
        continue
    pr.get_devices()
    if any(d.type == t for d in pr.devices):
        for d in pr.devices:
            d.use = d.type == t
        sc.cycles.device = 'GPU'
        break
sc.cycles.use_denoising = False


def image(name, fill):
    im = bpy.data.images.new(name, RES, RES, alpha=True, float_buffer=True)
    im.colorspace_settings.name = 'Non-Color'
    im.generated_color = fill
    return im


def read(im):
    px = np.empty(RES * RES * 4, np.float32)
    im.pixels.foreach_get(px)
    return px.reshape(RES, RES, 4)


def node_mat(build):
    m = bpy.data.materials.new("E")
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.clear()
    em = nt.nodes.new("ShaderNodeEmission")
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    nt.links.new(build(nt), em.inputs["Color"])
    nt.links.new(em.outputs[0], out.inputs["Surface"])
    return m


def ao(nt):
    n = nt.nodes.new("ShaderNodeAmbientOcclusion")
    n.samples = 16
    n.only_local = True
    n.inputs["Distance"].default_value = 0.12
    geo = nt.nodes.new("ShaderNodeNewGeometry")
    xyz = nt.nodes.new("ShaderNodeSeparateXYZ")
    nt.links.new(geo.outputs["Position"], xyz.inputs[0])
    mr = nt.nodes.new("ShaderNodeMapRange")
    mr.interpolation_type = 'SMOOTHSTEP'
    mr.inputs["From Min"].default_value = -0.005
    mr.inputs["From Max"].default_value = 0.045
    mr.inputs["To Min"].default_value = 0.35
    mr.inputs["To Max"].default_value = 1.0
    nt.links.new(xyz.outputs["Z"], mr.inputs["Value"])
    mul = nt.nodes.new("ShaderNodeMath")
    mul.operation = 'MULTIPLY'
    nt.links.new(n.outputs["AO"], mul.inputs[0])
    nt.links.new(mr.outputs[0], mul.inputs[1])
    return mul.outputs[0]


def dust(nt):          # 1 at and below the earth line, gone a few cm above it, broken up by noise
    geo = nt.nodes.new("ShaderNodeNewGeometry")
    xyz = nt.nodes.new("ShaderNodeSeparateXYZ")
    nt.links.new(geo.outputs["Position"], xyz.inputs[0])
    noise = nt.nodes.new("ShaderNodeTexNoise")
    noise.inputs["Scale"].default_value = 28
    noise.inputs["Detail"].default_value = 4
    nt.links.new(geo.outputs["Position"], noise.inputs["Vector"])
    j = nt.nodes.new("ShaderNodeMath")
    j.operation = 'MULTIPLY_ADD'
    j.inputs[1].default_value = 0.06
    j.inputs[2].default_value = -0.03
    nt.links.new(noise.outputs["Fac"], j.inputs[0])
    add = nt.nodes.new("ShaderNodeMath")
    add.operation = 'ADD'
    nt.links.new(xyz.outputs["Z"], add.inputs[0])
    nt.links.new(j.outputs[0], add.inputs[1])
    mr = nt.nodes.new("ShaderNodeMapRange")
    mr.interpolation_type = 'SMOOTHSTEP'
    mr.inputs["From Min"].default_value = -0.01
    mr.inputs["From Max"].default_value = 0.035
    mr.inputs["To Min"].default_value = 1.0
    mr.inputs["To Max"].default_value = 0.0
    nt.links.new(add.outputs[0], mr.inputs["Value"])
    c = nt.nodes.new("ShaderNodeCombineColor")
    nt.links.new(mr.outputs[0], c.inputs[0])
    return c.outputs[0]


mat_t = bpy.data.materials.new("BAKE")
mat_t.use_nodes = True
mat_t.node_tree.nodes.new("ShaderNodeTexImage").name = "T"


def bake_all(im, kind, samples, himat, **kw):
    tn = mat_t.node_tree.nodes["T"]
    tn.image = im
    mat_t.node_tree.nodes.active = tn
    sc.cycles.samples = samples
    for h, low in zip(highs, lows):
        if himat:
            h.data.materials.clear()
            h.data.materials.append(himat)
        for o in highs + lows:
            o.hide_render = o not in (h, low)
        # the pair sits at the same spot while it bakes
        low.location = h.location
        bpy.context.view_layer.update()
        bpy.ops.object.select_all(action='DESELECT')
        h.select_set(True)
        low.select_set(True)
        bpy.context.view_layer.objects.active = low
        bpy.ops.object.bake(type=kind, use_selected_to_active=True, cage_extrusion=0.012, max_ray_distance=0.03,
                            margin=8, use_clear=False, **kw)
    return read(im)


for low in lows:
    low.data.materials.clear()
    low.data.materials.append(mat_t)
for h in highs:
    h.hide_set(False)
    h.data.shade_smooth()
nrm = bake_all(image("n", (0.5, 0.5, 1, 0)), 'NORMAL', 8, None, normal_space='TANGENT', normal_r='POS_X', normal_g='NEG_Y', normal_b='POS_Z')
aoa = bake_all(image("ao", (1, 1, 1, 0)), 'EMIT', 32, node_mat(ao))
ao_ = np.clip(aoa[..., 0], 0, 1)
np.save(work + "/st_nmo.npy", np.dstack([nrm[..., 0], nrm[..., 1], np.zeros_like(ao_), ao_]).astype(np.float16))
print("S baked", flush=True)

# ---- LODs, collider, export
for low in lows:
    low.data.materials.clear()
    low.data.materials.append(mat)
    low.hide_render = False
os.makedirs(dest + "/Data", exist_ok=True)


def hull_object(name, pts, ndirs=40):
    k = np.arange(ndirs) + 0.5
    phi = np.arccos(1 - 2 * k / ndirs)
    th = math.pi * (1 + 5 ** 0.5) * k
    dirs = np.stack([np.sin(phi) * np.cos(th), np.sin(phi) * np.sin(th), np.cos(phi)], 1)
    pick = np.unique(np.argmax(pts @ dirs.T, axis=0))
    bm = bmesh.new()
    for q in pts[pick]:
        bm.verts.new(q)
    r = bmesh.ops.convex_hull(bm, input=bm.verts[:])
    loose = [v for v in bm.verts if not v.link_faces]
    bmesh.ops.delete(bm, geom=loose, context='VERTS')
    bmesh.ops.triangulate(bm, faces=bm.faces[:])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    stats = (len(bm.faces), all(e.is_manifold for e in bm.edges))
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    o = bpy.data.objects.new(name, me)
    sc.collection.objects.link(o)
    return o, stats


for n, low in enumerate(lows):
    name = f"SP_StairStone_{n + 1:02d}"
    low.location = (0, 0, 0)
    col = low.data.color_attributes.new("Col", 'BYTE_COLOR', 'CORNER')
    shade = np.ones((len(low.data.loops), 4), np.float32)
    foot = np.array((0.50, 0.46, 0.43), np.float32)
    for li, loop in enumerate(low.data.loops):
        q = low.data.vertices[loop.vertex_index].co
        wobble = 0.006 * math.sin(q.x * 61 + q.y * 17) * math.sin(q.y * 53 - q.x * 29)
        t = min(max((q.z + wobble + 0.005) / 0.055, 0.0), 1.0)
        t = t * t * (3 - 2 * t)
        shade[li, :3] = foot + (1.0 - foot) * t
    col.data.foreach_set("color_srgb", shade.ravel())
    group = [low]
    prev = low
    for i, t in enumerate((320, 150, 70), 1):
        o = copy(prev, f"{name}_LOD{i}")
        decimate(o, t)
        group.append(o)
        prev = o
    c, (tris, closed) = hull_object("UTM_" + name, np.array([v.co for v in low.data.vertices], float))
    c.data.materials.clear()
    c.data.materials.append(bpy.data.materials.get("Rock") or bpy.data.materials.new("Rock"))
    c["usage"] = "RockFireView"
    V = np.array([v.co for v in low.data.vertices])
    info[name] = dict(width=round(float(np.ptp(V[:, 0])), 3), depth=round(float(np.ptp(V[:, 1])), 3),
                      above=round(float(V[:, 2].max()), 3), below=round(float(-V[:, 2].min()), 3),
                      lods=[len(o.data.polygons) for o in group], collider=tris, collider_closed=closed)
    bpy.ops.object.select_all(action='DESELECT')
    for o in group + [c]:
        o.hide_set(False)
        o.select_set(True)
    bpy.context.view_layer.objects.active = low
    bpy.ops.export_scene.fbx(filepath=f"{dest}/Data/{name}.fbx", use_selection=True, object_types={'MESH'}, use_mesh_modifiers=True,
                             mesh_smooth_type='EDGE', add_leaf_bones=False, bake_anim=False, path_mode='AUTO', use_custom_props=True)
    for o in group[1:] + [c]:
        bpy.data.objects.remove(o)
    print("S", name, info[name], flush=True)

json.dump(dict(m_per_uv=round(mpu, 3), stones=info), open(dest + "/Data/SP_StairStones_report.json", "w"), indent=1)
for h in highs:
    bpy.data.objects.remove(h)
for n, low in enumerate(lows):
    low.location = (n * 0.6, 0, 0)
bpy.ops.wm.save_as_mainfile(filepath=work + "/stones_game.blend", compress=False)

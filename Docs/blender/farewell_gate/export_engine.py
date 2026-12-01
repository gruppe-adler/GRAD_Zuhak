"""Export FarewellGate_01.fbx: LOD0..LOD4 chain, 16-bit section split, manifold colliders, clearance check.

    blender --background --factory-startup FarewellGate_01.blend --python export_engine.py

Writes Prefabs/Structures/FarewellGate_01/FarewellGate_01.fbx and FarewellGate_01_export_report.json.
Note on Enfusion axes: Blender FBX default export (-Z forward, Y up) maps Blender (X, Y, Z) -> Enfusion (X, Z, -Y)?
WAIT: Let's match the EXACT FBX export settings of mosque_v5_export.py & citadel_tower/export_engine.py:
  bpy.ops.export_scene.fbx(..., use_selection=True, object_types={'MESH'}, use_mesh_modifiers=True,
                           mesh_smooth_type='EDGE', add_leaf_bones=False, bake_anim=False, path_mode='AUTO')
Under Blender's standard FBX exporter + Enfusion FBX importer:
  +X in Blender = +X in Enfusion
  +Y in Blender = +Z in Enfusion
  +Z in Blender = +Y (up) in Enfusion!
Let's verify against gate_collider_manual.xob:
  Blender X [-11.435..+11.435], Y [-1.76..+1.76], Z [-0.35..+10.02] ->
  Enfusion X [-11.435..+11.435], Y_up [-0.35..+10.02], Z_fwd [-1.76..+1.76]! Exact 1:1 match!
"""
import bpy, bmesh, json, math, os
import numpy as np
from mathutils import Vector, Matrix
from mathutils.bvhtree import BVHTree

NAME = "FarewellGate_01"
HERE = os.path.dirname(os.path.abspath(__file__))
ADDON = os.path.normpath(os.path.join(HERE, "..", "..", ".."))
DEST = os.path.join(ADDON, "Prefabs", "Structures", NAME)
os.makedirs(DEST, exist_ok=True)

SECTION_LIMIT = 60000  # strict margin below Enfusion's 65,535 16-bit section index/vertex limit
USAGE = "BuildingFireView"

SLOT_MAP = {
    "FG_BRICK":  f"{NAME}_Brick",
    "FG_TRIM":   f"{NAME}_Trim",
    "FG_PLINTH": f"{NAME}_Plinth",
    "FG_WOOD":   f"{NAME}_WoodYellow",
    "FG_GLASS":  f"{NAME}_Glass",
    "FG_METAL":  f"{NAME}_Metal",
    "FG_PLAQUE": f"{NAME}_Plaques",
}

scene = bpy.context.scene
coll = scene.collection


def activate(o):
    bpy.ops.object.select_all(action="DESELECT")
    o.hide_set(False)
    o.select_set(True)
    bpy.context.view_layer.objects.active = o


def tris_of(o):
    o.data.calc_loop_triangles()
    return len(o.data.loop_triangles)


# 1. Join all visual Gate_* parts into FarewellGate_01_LOD0 with clean engine material names
src_names = ("Gate_Brick", "Gate_Plinth", "Gate_Trim", "Gate_Wood", "Gate_Glass", "Gate_Metal", "Gate_Plaque")
copies = []
for sname in src_names:
    src = bpy.data.objects[sname]
    c = src.copy()
    c.data = src.data.copy()
    coll.objects.link(c)
    copies.append(c)

bpy.ops.object.select_all(action="DESELECT")
for c in copies:
    c.select_set(True)
bpy.context.view_layer.objects.active = copies[0]
bpy.ops.object.join()
lod0 = copies[0]
lod0.name = lod0.data.name = f"{NAME}_LOD0"

# Triangulate quads cleanly so loop/vertex counts are exact
m_tri = lod0.modifiers.new("tri", "TRIANGULATE")
activate(lod0)
bpy.ops.object.modifier_apply(modifier=m_tri.name)

me0 = lod0.data
me0.validate()

# Replace materials with clean empty engine-named materials (no embedded FBX texture paths)
old_names = [m.name for m in me0.materials]
for i, oname in enumerate(old_names):
    ename = SLOT_MAP[oname]
    emat = bpy.data.materials.get(ename) or bpy.data.materials.new(ename)
    me0.materials[i] = emat

assert len(me0.uv_layers) == 1, [u.name for u in me0.uv_layers]
me0.uv_layers[0].name = "UVMap"

# Pure white corner color attribute 'Col' (MatPBRMulti multiplies albedo by vertex color!)
for a in list(me0.color_attributes):
    me0.color_attributes.remove(a)
col_attr = me0.color_attributes.new("Col", "BYTE_COLOR", "CORNER")
col_attr.data.foreach_set("color", [1.0] * (len(me0.loops) * 4))


def section_stats(o):
    """Return {mat_name: (tri_count, split_vertex_count)}."""
    me = o.data
    uv = me.uv_layers[0].data
    out = {}
    for p in me.polygons:
        mname = me.materials[p.material_index].name
        entry = out.setdefault(mname, [0, set()])
        entry[0] += 1
        for li in p.loop_indices:
            entry[1].add((
                me.loops[li].vertex_index,
                round(uv[li].uv.x, 5),
                round(uv[li].uv.y, 5),
                tuple(round(c, 2) for c in me.corner_normals[li].vector),
            ))
    return {k: (cnt, len(vs)) for k, (cnt, vs) in out.items()}


# Split any slot whose triangle count OR split-vertex count exceeds SECTION_LIMIT (e.g. Trim -> Trim, TrimB, TrimC)
stats0 = section_stats(lod0)
print("Pre-split LOD0 sections:", stats0)
poly_mat = np.empty(len(me0.polygons), np.int32)
me0.polygons.foreach_get("material_index", poly_mat)
centres = np.empty(len(me0.polygons) * 3, np.float32)
me0.polygons.foreach_get("center", centres)
centres = centres.reshape(-1, 3)

extra_slots_map = {}  # new_slot_name -> base_short_name
for slot_idx in range(len(me0.materials)):
    mname = me0.materials[slot_idx].name
    if mname not in stats0:
        continue
    t_cnt, v_cnt = stats0[mname]
    parts = max(math.ceil(t_cnt / SECTION_LIMIT), math.ceil(v_cnt / (SECTION_LIMIT * 0.85)))
    if parts < 2:
        continue
    faces = np.nonzero(poly_mat == slot_idx)[0]
    order = faces[np.argsort(centres[faces, 0])]
    suffixes = "BCDEFG"
    for k, chunk in enumerate(np.array_split(order, parts)[1:]):
        new_mname = f"{mname}{suffixes[k]}"
        nmat = bpy.data.materials.get(new_mname) or bpy.data.materials.new(new_mname)
        me0.materials.append(nmat)
        poly_mat[chunk] = len(me0.materials) - 1
        extra_slots_map[new_mname] = mname
me0.polygons.foreach_set("material_index", poly_mat)
me0.update()

stats0 = section_stats(lod0)
print("Post-split LOD0 sections:", stats0)
for mname, (t_cnt, v_cnt) in stats0.items():
    assert t_cnt <= 65000 and v_cnt <= 65000, f"Section overflow: {mname} tris={t_cnt} verts={v_cnt}"

# 2. Build LOD1 .. LOD4 chain
# Protect main arch, plaque, and plinth outer silhouette while decimating small distant trim first!
LOD_SPECS = [
    (1, 0.52, False),
    (2, 0.25, False),
    (3, 0.12, True),   # drop tiny interior dark/metal details at far distance
    (4, 0.05, True),
]
lods = [lod0]
for lvl, ratio, drop_small in LOD_SPECS:
    o = lod0.copy()
    o.data = lod0.data.copy()
    o.name = o.data.name = f"{NAME}_LOD{lvl}"
    coll.objects.link(o)
    if drop_small:
        bm = bmesh.new()
        bm.from_mesh(o.data)
        # Drop tiny diamond tiles & downpipe brackets at >250m LOD3/LOD4 while keeping main gate silhouette intact
        trim_slots = {i for i, m in enumerate(o.data.materials) if "_Trim" in m.name or "_Metal" in m.name}
        small_faces = [f for f in bm.faces if f.material_index in trim_slots and f.calc_area() < 0.025]
        if small_faces:
            bmesh.ops.delete(bm, geom=small_faces, context="FACES")
        bm.to_mesh(o.data)
        bm.free()
    target_tris = max(1200, int(tris_of(lod0) * ratio))
    cur_t = tris_of(o)
    if cur_t > target_tris:
        m_dec = o.modifiers.new("dec", "DECIMATE")
        m_dec.ratio = target_tris / cur_t
        m_dec.use_collapse_triangulate = True
        activate(o)
        bpy.ops.object.modifier_apply(modifier=m_dec.name)
    lods.append(o)

print("LOD triangle counts:", {o.name: tris_of(o) for o in lods})


# 3. Build Clean, Watertight Manifold Colliders (UTM_FarewellGate_01_Masonry from smooth-ramp Gate_Collider + UCX_Win01..04)
def make_clean_gate_collider():
    src_col = bpy.data.objects["Gate_Collider"]
    o = src_col.copy()
    o.data = src_col.data.copy()
    o.name = o.data.name = f"UTM_{NAME}_Masonry"
    o.hide_set(False)
    o.hide_render = False
    coll.objects.link(o)

    bm = bmesh.new()
    bm.from_mesh(o.data)
    bmesh.ops.remove_doubles(bm, verts=bm.verts[:], dist=1e-4)
    bmesh.ops.dissolve_degenerate(bm, dist=1e-4, edges=bm.edges[:])
    bmesh.ops.triangulate(bm, faces=bm.faces[:])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    open_e = sum(e.is_boundary for e in bm.edges)
    nonman_e = sum(not e.is_manifold for e in bm.edges)
    bm.to_mesh(o.data)
    bm.free()

    if open_e > 0 or nonman_e > 0:
        print(f"UTM_{NAME}_Masonry initial edges open={open_e} nonman={nonman_e}; repairing via 4.5cm voxel remesh...")
        m_rem = o.modifiers.new("rem", "REMESH")
        m_rem.mode = "VOXEL"
        m_rem.voxel_size = 0.045
        m_rem.use_smooth_shade = False
        activate(o)
        bpy.ops.object.modifier_apply(modifier=m_rem.name)

        cur_t = tris_of(o)
        if cur_t > 14000:
            m_dec = o.modifiers.new("dec", "DECIMATE")
            m_dec.ratio = min(1.0, 14000.0 / cur_t)
            m_dec.use_collapse_triangulate = True
            activate(o)
            bpy.ops.object.modifier_apply(modifier=m_dec.name)

        bm = bmesh.new()
        bm.from_mesh(o.data)
        for _ in range(6):
            bmesh.ops.remove_doubles(bm, verts=bm.verts[:], dist=1e-4)
            bmesh.ops.dissolve_degenerate(bm, dist=1e-4, edges=bm.edges[:])
            unvisited = set(bm.faces)
            while unvisited:
                seed = unvisited.pop()
                comp = {seed}
                stack = [seed]
                while stack:
                    f = stack.pop()
                    for e in f.edges:
                        for nf in e.link_faces:
                            if nf in unvisited:
                                unvisited.remove(nf)
                                comp.add(nf)
                                stack.append(nf)
                if len(comp) < 40:
                    bmesh.ops.delete(bm, geom=list(comp), context="FACES")
            bad_faces = {f for e in bm.edges if (not e.is_manifold and not e.is_boundary) for f in e.link_faces}
            if bad_faces:
                bmesh.ops.delete(bm, geom=list(bad_faces), context="FACES")
            loose_e = [e for e in bm.edges if not e.link_faces]
            if loose_e:
                bmesh.ops.delete(bm, geom=loose_e, context="EDGES")
            loose_v = [v for v in bm.verts if not v.link_faces]
            if loose_v:
                bmesh.ops.delete(bm, geom=loose_v, context="VERTS")
            bnd = [e for e in bm.edges if e.is_boundary]
            if bnd:
                bmesh.ops.holes_fill(bm, edges=bnd, sides=0)
            bmesh.ops.triangulate(bm, faces=bm.faces[:])
            open_e = sum(e.is_boundary for e in bm.edges)
            nonman_e = sum(not e.is_manifold for e in bm.edges)
            if open_e == 0 and nonman_e == 0:
                break
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
        bm.to_mesh(o.data)
        bm.free()

    print(f"UTM_{NAME}_Masonry: tris={tris_of(o)}, open_edges={open_e}, nonmanifold_edges={nonman_e}")
    assert open_e == 0 and nonman_e == 0, f"Collider not watertight: open={open_e} nonman={nonman_e}"

    me = o.data
    for a in list(me.color_attributes):
        me.color_attributes.remove(a)
    while me.uv_layers:
        me.uv_layers.remove(me.uv_layers[0])
    me.materials.clear()
    me.materials.append(bpy.data.materials.get("Stone") or bpy.data.materials.new("Stone"))
    o["usage"] = USAGE
    return o


col_masonry = make_clean_gate_collider()
colliders = [col_masonry]

# Window glass/frame solid fire-blocking plates so bullets/grenades hit the recessed windows cleanly
for idx, (sx, sy) in enumerate(((-1, -1), (-1, 1), (1, -1), (1, 1)), 1):
    bm_w = bmesh.new()
    res = bmesh.ops.create_cube(bm_w, size=1.0)
    wy = -1.70 + 0.18 if sy < 0 else 1.70 - 0.18
    for v in res["verts"]:
        v.co = Vector((sx * 8.21 + v.co.x * 0.84, wy + v.co.y * 0.08, 5.02 + v.co.z * 1.56))
    bmesh.ops.triangulate(bm_w, faces=bm_w.faces[:])
    cname = f"UCX_{NAME}_Win{idx:02d}"
    me_w = bpy.data.meshes.new(cname)
    bm_w.to_mesh(me_w)
    bm_w.free()
    me_w.materials.append(bpy.data.materials.get("Wood") or bpy.data.materials.new("Wood"))
    ow = bpy.data.objects.new(cname, me_w)
    ow["usage"] = USAGE
    coll.objects.link(ow)
    colliders.append(ow)


# 4. Automated Clearance Check (Highway Vehicles + Side Pedestrian Passages)
verts_c, polys_c = [], []
for co_ob in colliders:
    n0 = len(verts_c)
    verts_c.extend(v.co.copy() for v in co_ob.data.vertices)
    polys_c.extend([n0 + i for i in p.vertices] for p in co_ob.data.polygons)
bvh = BVHTree.FromPolygons(verts_c, polys_c)

# Check central roadway X in [-4.5, +4.5], Z in [0.2, 5.0] across Y in [-3, +3]: must have ZERO hits!
road_hits = 0
for rx in np.linspace(-4.5, 4.5, 19):
    for rz in (0.5, 1.8, 3.2, 4.8):
        hit = bvh.ray_cast(Vector((float(rx), -3.0, rz)), Vector((0.0, 1.0, 0.0)), 6.0)
        if hit[0] is not None:
            road_hits += 1

# Check both pedestrian arches X = -8.21 and +8.21, Z in [0.3, 2.2] across Y in [-3, +3]: must have ZERO hits!
ped_hits = 0
for px in (-8.21, 8.21):
    for dx in (-0.45, 0.0, 0.45):
        for pz in (0.4, 1.1, 1.8, 2.2):
            hit = bvh.ray_cast(Vector((px + dx, -3.0, pz)), Vector((0.0, 1.0, 0.0)), 6.0)
            if hit[0] is not None:
                ped_hits += 1

print(f"Clearance check -> Central roadway hits: {road_hits} (expect 0), Pedestrian arch hits: {ped_hits} (expect 0)")
assert road_hits == 0 and ped_hits == 0, (road_hits, ped_hits)


def verify_soldier_bridge_traversal(bvh_tree):
    """Walk-test continuous soldier traversal from Left Ground -> Stairs -> Central Bridge -> Right Stairs -> Right Ground."""
    # Key nodes: (x, y, expected_z)
    nodes = [
        (-12.20,  0.72, 0.06),
        (-11.435, 0.72, 0.54),
        (-11.08,  0.72, 0.54),
        ( -6.44,  0.72, 4.32),
        ( -5.90,  0.72, 4.32),
        ( -5.90, -0.72, 4.32),
        ( -6.44, -0.72, 4.32),
        (-10.04, -0.72, 7.36),
        (-10.55, -0.72, 7.36),
        (-10.55,  0.66, 7.36),
        ( -7.00,  0.66, 7.36),
        ( -5.32,  0.52, 7.36),
        (  5.32,  0.52, 7.36),
        (  7.00,  0.66, 7.36),
        ( 10.55,  0.66, 7.36),
        ( 10.55, -0.72, 7.36),
        ( 10.04, -0.72, 7.36),
        (  6.44, -0.72, 4.32),
        (  5.90, -0.72, 4.32),
        (  5.90,  0.72, 4.32),
        (  6.44,  0.72, 4.32),
        ( 11.08,  0.72, 0.54),
        ( 11.435, 0.72, 0.54),
        ( 12.20,  0.72, 0.06),
    ]
    pts = []
    for (x0, y0, z0), (x1, y1, z1) in zip(nodes[:-1], nodes[1:]):
        dist = math.hypot(x1 - x0, y1 - y0)
        steps = max(1, int(math.ceil(dist / 0.15)))
        for k in range(steps):
            t = k / steps
            pts.append((x0 + (x1 - x0) * t, y0 + (y1 - y0) * t, z0 + (z1 - z0) * t))
    pts.append(nodes[-1])

    floors = []
    min_headroom = 99.0
    max_dz = 0.0
    worst_hr_pt = None
    for (x, y, z_exp) in pts:
        hit_dn = bvh_tree.ray_cast(Vector((x, y, z_exp + 0.90)), Vector((0.0, 0.0, -1.0)), 3.0)
        assert hit_dn[0] is not None, f"Missing floor support at ({x:.2f}, {y:.2f}, exp={z_exp:.2f})"
        zf = float(hit_dn[0].z)
        if floors:
            dz = abs(zf - floors[-1])
            if dz > max_dz:
                max_dz = dz
            assert dz <= 0.16, f"Step jump too steep dz={dz:.3f}m at ({x:.2f}, {y:.2f}, z={zf:.2f})"
        floors.append(zf)

        hit_up = bvh_tree.ray_cast(Vector((x, y, zf + 0.15)), Vector((0.0, 0.0, 1.0)), 12.0)
        if hit_up[0] is not None:
            hr = float(hit_up[0].z) - zf
            if hr < min_headroom:
                min_headroom = hr
                worst_hr_pt = (round(x, 2), round(y, 2), round(zf, 2))
            assert hr >= 1.98, f"Low headroom {hr:.3f}m at ({x:.2f}, {y:.2f}, z={zf:.2f})"

    rep = {
        "waypoints": len(pts),
        "min_floor_z": round(min(floors), 3),
        "max_floor_z": round(max(floors), 3),
        "max_step_dz_per_15cm": round(max_dz, 3),
        "min_headroom_m": round(min_headroom, 3),
        "worst_headroom_at": worst_hr_pt,
    }
    print("Soldier bridge walk-test PASSED:", rep)
    return rep


walk_report = verify_soldier_bridge_traversal(bvh)


# 5. Export FBX with only LODs + Colliders
export_objs = lods + colliders
bpy.ops.object.select_all(action="DESELECT")
for o in bpy.data.objects:
    o.hide_set(False)
    o.select_set(o in export_objs)
bpy.context.view_layer.objects.active = lod0

# the model goes to a staging folder when GATE_FBX_OUT is set (Workbench imports an FBX the moment it changes)
FBX_DIR = os.environ.get("GATE_FBX_OUT") or DEST
os.makedirs(FBX_DIR, exist_ok=True)
fbx_path = os.path.join(FBX_DIR, f"{NAME}.fbx")
bpy.ops.export_scene.fbx(
    filepath=fbx_path,
    use_selection=True,
    object_types={"MESH"},
    use_mesh_modifiers=True,
    mesh_smooth_type="EDGE",
    add_leaf_bones=False,
    bake_anim=False,
    path_mode="AUTO",
    use_custom_props=True,
)

export_report = {
    "lods": {o.name: tris_of(o) for o in lods},
    "lod0_sections": stats0,
    "extra_slots": extra_slots_map,
    "materials": [m.name for m in lod0.data.materials],
    "colliders": {o.name: tris_of(o) for o in colliders},
    "dimensions_m": [round(float(v), 3) for v in lod0.dimensions],
    "clearance": {"road_hits": road_hits, "pedestrian_hits": ped_hits},
    "walk_traversal": walk_report,
}
with open(os.path.join(DEST, f"{NAME}_export_report.json"), "w") as f:
    json.dump(export_report, f, indent=2)
print("Exported FBX:", fbx_path, round(os.path.getsize(fbx_path) / 1e6, 2), "MB")

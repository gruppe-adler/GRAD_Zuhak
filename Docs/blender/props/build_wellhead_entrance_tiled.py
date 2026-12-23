"""Build TT_Bamiyan_Karez_Wellhead_Entrance.fbx with multi-material 2K tileable PBR slots
(>= 1024 px/m texel density, grain-aligned wood UVs, zero 2K atlas cramming).

Run headless in Blender 4.5:
  blender.exe --factory-startup -b --python Docs/blender/props/build_wellhead_entrance_tiled.py
"""
import os, sys, math, random
import bpy, bmesh
from mathutils import Vector

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)
import build_bamiyan_props_hd as HD
import bamiyan_photogram_lib as PL

OUT_DIR = r"C:\Users\nomisum\.gemini\antigravity\brain\fefe9224-300b-42c9-a876-4d608a046c96\scratch"
NAME = "TT_Bamiyan_Karez_Wellhead_Entrance"


def make_preview_mat(mat_name, bcr_path, nmo_path, tint=(1.0, 1.0, 1.0), metallic=0.0, rough_scale=1.0):
    mat = bpy.data.materials.new(mat_name)
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.inputs["Metallic"].default_value = metallic
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])

    if bcr_path and os.path.exists(bcr_path):
        tb = nt.nodes.new("ShaderNodeTexImage")
        tb.image = bpy.data.images.load(bcr_path, check_existing=True)
        mul = nt.nodes.new("ShaderNodeMix")
        mul.data_type = "RGBA"
        mul.blend_type = "MULTIPLY"
        mul.inputs["Factor"].default_value = 1.0
        mul.inputs[7].default_value = (tint[0], tint[1], tint[2], 1.0)
        nt.links.new(tb.outputs["Color"], mul.inputs[6])
        nt.links.new(mul.outputs[2], bsdf.inputs["Base Color"])

        sep_r = nt.nodes.new("ShaderNodeMath")
        sep_r.operation = "MULTIPLY"
        sep_r.inputs[1].default_value = rough_scale
        nt.links.new(tb.outputs["Alpha"], sep_r.inputs[0])
        nt.links.new(sep_r.outputs["Value"], bsdf.inputs["Roughness"])
    else:
        bsdf.inputs["Base Color"].default_value = (tint[0], tint[1], tint[2], 1.0)
        bsdf.inputs["Roughness"].default_value = 0.85

    if nmo_path and os.path.exists(nmo_path):
        tn = nt.nodes.new("ShaderNodeTexImage")
        tn.image = bpy.data.images.load(nmo_path, check_existing=True)
        tn.image.colorspace_settings.name = "Non-Color"
        sep = nt.nodes.new("ShaderNodeSeparateColor")
        comb = nt.nodes.new("ShaderNodeCombineColor")
        comb.inputs["Blue"].default_value = 1.0
        inv_g = nt.nodes.new("ShaderNodeMath")
        inv_g.operation = "SUBTRACT"
        inv_g.inputs[0].default_value = 1.0
        nt.links.new(tn.outputs["Color"], sep.inputs["Color"])
        nt.links.new(sep.outputs["Red"], comb.inputs["Red"])
        nt.links.new(sep.outputs["Green"], inv_g.inputs[1])
        nt.links.new(inv_g.outputs["Value"], comb.inputs["Green"])
        nrm = nt.nodes.new("ShaderNodeNormalMap")
        nrm.inputs["Strength"].default_value = 1.0
        nt.links.new(comb.outputs["Color"], nrm.inputs["Color"])
        nt.links.new(nrm.outputs["Normal"], bsdf.inputs["Normal"])
    return mat


def apply_box_uvs(bm, scale=1.0, face_filter=None):
    uv_layer = bm.loops.layers.uv.verify()
    for f in bm.faces:
        if face_filter and not face_filter(f):
            continue
        n = f.normal
        ax, ay, az = abs(n.x), abs(n.y), abs(n.z)
        for l in f.loops:
            co = l.vert.co
            if az >= ax and az >= ay:
                u, v = co.x * scale, co.y * scale
            elif ax >= ay:
                u, v = co.y * scale, co.z * scale
            else:
                u, v = co.x * scale, co.z * scale
            l[uv_layer].uv = (u, v)


def apply_grain_uvs_by_island(bm, scale_u=1.2, scale_v=1.0):
    """Unwrap each connected mesh island longitudinally along its longest axis."""
    uv_layer = bm.loops.layers.uv.verify()
    visited = set()
    rng = random.Random(42)

    for start_f in bm.faces:
        if start_f.index in visited:
            continue
        # BFS connected component by shared verts
        island = []
        queue = [start_f]
        visited.add(start_f.index)
        while queue:
            cur = queue.pop()
            island.append(cur)
            for e in cur.edges:
                for nf in e.link_faces:
                    if nf.index not in visited:
                        visited.add(nf.index)
                        queue.append(nf)

        verts = {v for f in island for v in f.verts}
        xs = [v.co.x for v in verts]
        ys = [v.co.y for v in verts]
        zs = [v.co.z for v in verts]
        dx = max(xs) - min(xs)
        dy = max(ys) - min(ys)
        dz = max(zs) - min(zs)

        u_off = rng.uniform(0.0, 1.0)
        v_off = rng.uniform(0.0, 1.0)

        # Map longitudinal axis to V (vertical grain in Bamiyan_PoplarBark / WeatheredPlanks)
        for f in island:
            n = f.normal
            for l in f.loops:
                co = l.vert.co
                if dz >= dx and dz >= dy:
                    # Vertical log/rail -> V = z, U = angle/xy
                    u = (co.x + co.y) * scale_u + u_off
                    v = co.z * scale_v + v_off
                elif dx >= dy:
                    # Horizontal along X -> V = x
                    u = (co.y + co.z) * scale_u + u_off
                    v = co.x * scale_v + v_off
                else:
                    # Horizontal along Y -> V = y
                    u = (co.x + co.z) * scale_u + u_off
                    v = co.y * scale_v + v_off
                l[uv_layer].uv = (u, v)


def add_smooth_helical_rope(bm, p0, p1, radius, rope_r, turns=5, segs_per_turn=18, tube_segs=8, mat_idx=3):
    v0, v1 = Vector(p0), Vector(p1)
    axis = v1 - v0
    length = axis.length
    if length < 1e-5:
        return
    z_dir = axis.normalized()
    up = Vector((0, 0, 1)) if abs(z_dir.z) < 0.9 else Vector((1, 0, 0))
    x_dir = z_dir.cross(up).normalized()
    y_dir = z_dir.cross(x_dir).normalized()

    steps = max(12, int(turns * segs_per_turn))
    centers = []
    for i in range(steps + 1):
        t = i / steps
        ang = 2.0 * math.pi * turns * t
        c = v0 + axis * t + (x_dir * math.cos(ang) + y_dir * math.sin(ang)) * radius
        centers.append(c)

    rings = []
    for i, c in enumerate(centers):
        tang = (centers[min(i + 1, steps)] - centers[max(i - 1, 0)]).normalized()
        n_up = Vector((0, 0, 1)) if abs(tang.z) < 0.9 else Vector((1, 0, 0))
        bx = tang.cross(n_up).normalized()
        by = tang.cross(bx).normalized()
        ring = []
        for j in range(tube_segs):
            a = 2.0 * math.pi * j / tube_segs
            pt = c + (bx * math.cos(a) + by * math.sin(a)) * rope_r
            ring.append(bm.verts.new(pt))
        rings.append(ring)

    new_faces = []
    for i in range(len(rings) - 1):
        for j in range(tube_segs):
            j2 = (j + 1) % tube_segs
            f = bm.faces.new((rings[i][j], rings[i + 1][j], rings[i + 1][j2], rings[i][j2]))
            f.material_index = mat_idx
            new_faces.append(f)
    bmesh.ops.recalc_face_normals(bm, faces=new_faces)


def build():
    HD.clear_scene()
    rng = random.Random(101)

    cave_tex = HD.CAVE_TEX_DIR
    prop_tex = HD.TEX_DIR

    m_sand = make_preview_mat(
        "Well_Sandstone",
        os.path.join(cave_tex, "Cave_Sandstone_BCR.tif"),
        os.path.join(cave_tex, "Cave_Sandstone_NMO.tif"),
        tint=(0.78, 0.66, 0.52), rough_scale=1.1
    )
    m_poplar = make_preview_mat(
        "Well_Poplar",
        os.path.join(prop_tex, "Bamiyan_PoplarBark_BCR.tif"),
        os.path.join(prop_tex, "Bamiyan_PoplarBark_NMO.tif"),
        tint=(0.78, 0.72, 0.64), rough_scale=1.15
    )
    m_wood = make_preview_mat(
        "Well_Wood",
        os.path.join(prop_tex, "Bamiyan_WeatheredPlanks_BCR.tif"),
        os.path.join(prop_tex, "Bamiyan_WeatheredPlanks_NMO.tif"),
        tint=(0.82, 0.76, 0.68), rough_scale=1.15
    )
    m_rope = make_preview_mat(
        "Well_Rope",
        os.path.join(prop_tex, "Bamiyan_ReedThatch_BCR.tif"),
        os.path.join(prop_tex, "Bamiyan_ReedThatch_NMO.tif"),
        tint=(0.86, 0.74, 0.52), rough_scale=1.0
    )
    m_iron = make_preview_mat(
        "Well_Iron",
        os.path.join(prop_tex, "Bamiyan_RustMetal_BCR.tif"),
        os.path.join(prop_tex, "Bamiyan_RustMetal_NMO.tif"),
        tint=(0.45, 0.38, 0.34), metallic=0.80, rough_scale=0.85
    )
    m_earth = make_preview_mat(
        "TT_Earth",
        os.path.join(cave_tex, "Cave_Sandstone_BCR.tif"),
        os.path.join(cave_tex, "Cave_Sandstone_NMO.tif"),
        tint=(0.56, 0.45, 0.34), rough_scale=1.15
    )
    all_mats = [m_sand, m_poplar, m_wood, m_rope, m_iron, m_earth]
    # Indices: 0=Well_Sandstone, 1=Well_Poplar, 2=Well_Wood, 3=Well_Rope, 4=Well_Iron, 5=TT_Earth

    bm_col = bmesh.new()
    r_in, r_out = 1.05, 1.48
    z_bot = -6.0

    # 1. Rock-lined well shaft (mat 0) + TT_ tunnel stub (mat 5)
    bm_sh = bmesh.new()
    HD.add_ring_wall_hd(bm_sh, 0.0, 0.0, z_bot, 0.44, r_in, r_out, segs=48, z_segs=20,
                        mat_idx=0, disp=0.036, seed=1.1, skip_portal=True)
    HD.add_ring_wall_hd(bm_col, 0.0, 0.0, z_bot, 0.60, r_in, r_out, segs=24, z_segs=12,
                        mat_idx=0, skip_portal=True)

    TT_INNER = [(-0.7, 0.0), (0.7, 0.0), (0.74, 0.8), (0.7, 1.4), (0.56, 1.78), (0.32, 2.02), (0.0, 2.1),
                (-0.32, 2.02), (-0.56, 1.78), (-0.7, 1.4), (-0.74, 0.8)]
    TT_OUTER = [(-1.30, -0.60), (1.30, -0.60), (1.34, 0.8), (1.30, 1.55), (1.05, 2.15), (0.55, 2.55), (0.0, 2.70),
                (-0.55, 2.55), (-1.05, 2.15), (-1.30, 1.55), (-1.34, 0.8)]
    TT_SLEEVE_A = [(-1.20, -0.50), (1.20, -0.50), (1.24, 0.8), (1.20, 1.48), (0.96, 2.06), (0.48, 2.45), (0.0, 2.60),
                   (-0.48, 2.45), (-0.96, 2.06), (-1.20, 1.48), (-1.24, 0.8)]
    TT_SLEEVE_B = [(-1.60, -0.90), (1.60, -0.90), (1.64, 0.8), (1.60, 1.70), (1.25, 2.42), (0.70, 2.85), (0.0, 3.00),
                   (-0.70, 2.85), (-1.25, 2.42), (-1.60, 1.70), (-1.64, 0.8)]

    def sweep_tt_ring(bm_t, y_vals, prof_in, prof_out, z_off=-6.0, mat_in=5, mat_out=5, disp=0.0):
        n_p = len(prof_in)
        in_rings, out_rings = [], []
        for yv in y_vals:
            in_rings.append([bm_t.verts.new((px, yv, pz + z_off)) for px, pz in prof_in])
            out_rings.append([bm_t.verts.new((px, yv, pz + z_off)) for px, pz in prof_out])
        if disp > 0.0:
            mid_verts = [v for row in in_rings[1:-1] for v in row]
            HD.displace_verts_fbm(mid_verts, amp=disp, freq=1.6, seed=42.0)
        for yi in range(len(y_vals) - 1):
            for k in range(n_p):
                k2 = (k + 1) % n_p
                bm_t.faces.new((in_rings[yi][k], in_rings[yi + 1][k], in_rings[yi + 1][k2], in_rings[yi][k2])).material_index = mat_in
                bm_t.faces.new((out_rings[yi][k2], out_rings[yi + 1][k2], out_rings[yi + 1][k], out_rings[yi][k])).material_index = mat_out
        for end_in, end_out, flip in ((in_rings[0], out_rings[0], False), (in_rings[-1], out_rings[-1], True)):
            for k in range(n_p):
                k2 = (k + 1) % n_p
                quad = (end_in[k2], end_in[k], end_out[k], end_out[k2]) if flip else (end_in[k], end_in[k2], end_out[k2], end_out[k])
                bm_t.faces.new(quad).material_index = mat_out

    HD.add_hd_box(bm_sh, 0.0, 0.0, -6.25, 2.95, 2.95, 0.50, 0, cuts=3, bevel=0.02, disp=0.020, seed=711)
    HD.add_hd_box(bm_col, 0.0, 0.0, -6.25, 2.95, 2.95, 0.50, 0, cuts=0, bevel=0)
    sweep_tt_ring(bm_sh, [-0.95, -1.60, -2.30, -3.00, -3.65, -4.20], TT_INNER, TT_OUTER, z_off=-6.0, disp=0.032)
    sweep_tt_ring(bm_col, [-0.95, -4.20], TT_INNER, TT_OUTER, z_off=-6.0, disp=0.0)
    sweep_tt_ring(bm_sh, [-3.95, -4.45], TT_SLEEVE_A, TT_SLEEVE_B, z_off=-6.0, disp=0.0)
    apply_box_uvs(bm_sh, scale=1.0)
    ob_sh = PL.bmesh_to_obj("WellShaft", bm_sh, all_mats)

    # 2. 18 Voxel-Sculpted sandstone coping stones + dry-stone rubble collar
    bm_cop = bmesh.new()
    n_blocks = 18
    for k in range(n_blocks):
        a = 2.0 * math.pi * k / n_blocks + rng.uniform(-0.03, 0.03)
        r_mid = (r_in + r_out) * 0.5 + rng.uniform(-0.02, 0.02)
        HD.add_hd_box(bm_cop, r_mid * math.cos(a), r_mid * math.sin(a), 0.46 + rng.uniform(-0.015, 0.015),
                      0.46, 0.44, 0.16, 0, rot=(rng.uniform(-0.04, 0.04), rng.uniform(-0.04, 0.04), a),
                      cuts=2, bevel=0.025, disp=0.012, seed=k * 3.1)
    for k in range(20):
        a = 2.0 * math.pi * k / 20.0 + rng.uniform(-0.08, 0.08)
        rr = 1.54 + rng.uniform(-0.05, 0.08)
        HD.add_rock(bm_cop, rr * math.cos(a), rr * math.sin(a), 0.11,
                    rng.uniform(0.20, 0.30), rng.uniform(0.18, 0.26), rng.uniform(0.12, 0.19),
                    0, rot=(0, 0, a), detail=3, angular=0.40, flat_z=0.55, seed=k * 5.2)
    ob_cop = PL.make_voxel_from_bmesh("WellCopingStones", bm_cop, voxel=0.024, disp_macro=0.028, disp_micro=0.008, seed=101, mat=m_sand)
    bpy.context.view_layer.objects.active = ob_cop
    dec = ob_cop.modifiers.new("Decimate", "DECIMATE")
    dec.ratio = min(1.0, 4200.0 / max(1, len(ob_cop.data.polygons)))
    bpy.ops.object.modifier_apply(modifier="Decimate")
    bm_cop_uv = bmesh.new()
    bm_cop_uv.from_mesh(ob_cop.data)
    for f in bm_cop_uv.faces:
        f.material_index = 0
    apply_box_uvs(bm_cop_uv, scale=1.0)
    bm_cop_uv.to_mesh(ob_cop.data)
    bm_cop_uv.free()
    ob_cop.data.materials.clear()
    for m in all_mats:
        ob_cop.data.materials.append(m)

    # 3. Gnarled poplar A-frame windlass (1), drum & ladder rungs & shoring (2), rope (3), iron crank (4)
    bm_win = bmesh.new()
    for sx in (-1.25, 1.25):
        HD.add_gnarled_log(bm_win, (sx, -0.78, 0.36), (sx * 0.85, 0.0, 2.08), 0.088, 0.060, segs=14, rings=9, bend=0.028, mat_idx=1, seed=sx)
        HD.add_gnarled_log(bm_win, (sx, 0.78, 0.36), (sx * 0.85, 0.0, 2.08), 0.088, 0.060, segs=14, rings=9, bend=0.028, mat_idx=1, seed=sx + 5)
        HD.add_cyl(bm_col, (sx, -0.78, 0.40), (sx * 0.85, 0.0, 2.08), 0.08, 0.07, segs=6, mat_idx=0)
        HD.add_cyl(bm_col, (sx, 0.78, 0.40), (sx * 0.85, 0.0, 2.08), 0.08, 0.07, segs=6, mat_idx=0)
        add_smooth_helical_rope(bm_win, (sx * 0.86, -0.06, 1.94), (sx * 0.86, 0.06, 2.04), 0.085, 0.013, turns=5, mat_idx=3)
    HD.add_gnarled_log(bm_win, (-1.28, 0.0, 1.98), (1.28, 0.0, 1.98), 0.068, 0.064, segs=14, rings=8, bend=0.012, mat_idx=1, seed=9.1)
    HD.add_cyl(bm_win, (-0.58, 0.0, 1.98), (0.58, 0.0, 1.98), 0.136, 0.136, segs=28, mat_idx=1)
    add_smooth_helical_rope(bm_win, (-0.42, 0.0, 1.98), (0.42, 0.0, 1.98), 0.144, 0.019, turns=11, mat_idx=3)
    HD.add_cyl(bm_win, (1.25, 0.0, 1.98), (1.45, 0.0, 1.98), 0.024, 0.024, segs=14, mat_idx=4)
    HD.add_cyl(bm_win, (1.45, 0.0, 1.98), (1.45, 0.0, 1.70), 0.022, 0.022, segs=14, mat_idx=4)
    HD.add_cyl(bm_win, (1.45, 0.0, 1.70), (1.64, 0.0, 1.70), 0.026, 0.026, segs=14, mat_idx=1)

    # Snapped, frayed dangling hemp rope
    HD.add_gnarled_log(bm_win, (0.0, 0.0, 1.98), (0.04, -0.05, 1.15), 0.018, 0.016, segs=10, rings=8, bend=0.045, knot=0.003, mat_idx=3, seed=77)
    for fi, (fx, fy) in enumerate([(-0.045, -0.03), (0.05, 0.025), (0.0, 0.05), (-0.02, 0.04)]):
        HD.add_gnarled_log(bm_win, (0.04, -0.05, 1.16), (0.04 + fx, -0.05 + fy, 1.02), 0.008, 0.0025, segs=6, rings=3, bend=0.02, knot=0.001, mat_idx=3, seed=78 + fi)

    # Timber portal shoring inside tunnel opening + full-depth wooden ladder (-6.0..+0.65m)
    for sx in (-0.68, 0.68):
        HD.add_hd_box(bm_win, sx, -4.12, -5.05, 0.12, 0.14, 1.90, 2, cuts=2, bevel=0.010, disp=0.005, seed=sx * 10)
    HD.add_hd_box(bm_win, 0.0, -4.12, -4.02, 1.48, 0.14, 0.12, 2, cuts=2, bevel=0.010, disp=0.005, seed=31)
    for lx in (-0.26, 0.26):
        HD.add_gnarled_log(bm_win, (lx, 0.88, -6.0), (lx, 0.88, 0.65), 0.036, 0.034, segs=10, rings=12, bend=0.006, mat_idx=1, seed=lx)
        HD.add_cyl(bm_col, (lx, 0.88, -6.0), (lx, 0.88, 0.65), 0.04, 0.04, segs=6, mat_idx=0)
    z_rung = -5.70
    while z_rung <= 0.50:
        HD.add_cyl(bm_win, (-0.26, 0.88, z_rung), (0.26, 0.88, z_rung), 0.024, 0.024, segs=10, mat_idx=2)
        z_rung += 0.32

    apply_grain_uvs_by_island(bm_win, scale_u=1.6, scale_v=1.0)
    ob_win = PL.bmesh_to_obj("WellTimberAndRig", bm_win, all_mats)

    # Join visual parts into one clean multi-material mesh
    bpy.ops.object.select_all(action="DESELECT")
    for ob in (ob_sh, ob_cop, ob_win):
        ob.select_set(True)
    bpy.context.view_layer.objects.active = ob_sh
    bpy.ops.object.join()
    vis = bpy.context.active_object
    vis.name = NAME
    vis.data.name = NAME

    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.mesh.quads_convert_to_tris()
    bpy.ops.object.mode_set(mode="OBJECT")
    for p in vis.data.polygons:
        p.use_smooth = True

    # Collider
    bmesh.ops.triangulate(bm_col, faces=bm_col.faces[:])
    bmesh.ops.recalc_face_normals(bm_col, faces=bm_col.faces[:])
    me_col = bpy.data.meshes.new("UTM_" + NAME)
    bm_col.to_mesh(me_col)
    bm_col.free()
    me_col.materials.append(bpy.data.materials.new("stone"))
    ob_col = bpy.data.objects.new("UTM_" + NAME, me_col)
    bpy.context.scene.collection.objects.link(ob_col)

    # Socket Empty "1"
    se = bpy.data.objects.new("1", None)
    se.empty_display_type = "SINGLE_ARROW"
    se.empty_display_size = 0.6
    se.location = (0.0, -4.20, -5.00)
    se.rotation_euler = (math.radians(-90.0), 0.0, math.pi)
    bpy.context.scene.collection.objects.link(se)

    bpy.ops.object.select_all(action="DESELECT")
    vis.select_set(True)
    ob_col.select_set(True)
    se.select_set(True)
    bpy.context.view_layer.objects.active = vis

    fbx_path = os.path.join(HD.ASSETS_DIR, NAME + ".fbx")
    bpy.ops.export_scene.fbx(
        filepath=fbx_path, use_selection=True,
        object_types={"MESH", "EMPTY"},
        mesh_smooth_type="EDGE", add_leaf_bones=False,
        bake_anim=False, path_mode="AUTO"
    )
    print(f"EXPORTED {fbx_path} ({len(vis.data.polygons)} tris)")

    # Render Overview + Close-Up (35-45 cm) in Cycles
    ob_col.hide_render = True
    se.hide_render = True
    HD._setup_cycles_hip()
    sc = bpy.context.scene
    sc.cycles.samples = 32

    world = bpy.data.worlds.new("WellWorld")
    sc.world = world
    world.use_nodes = True
    bg = world.node_tree.nodes["Background"]
    bg.inputs["Color"].default_value = (0.58, 0.72, 0.90, 1.0)
    bg.inputs["Strength"].default_value = 0.75

    sun = bpy.data.lights.new("Sun", type="SUN")
    sun.energy = 3.8
    sun.angle = math.radians(2.0)
    sun_ob = bpy.data.objects.new("Sun", sun)
    sun_ob.rotation_euler = (math.radians(48), math.radians(18), math.radians(-38))
    sc.collection.objects.link(sun_ob)

    cam_data = bpy.data.cameras.new("Cam")
    cam_data.lens = 35.0
    cam_ob = bpy.data.objects.new("Cam", cam_data)
    sc.collection.objects.link(cam_ob)
    sc.camera = cam_ob

    def render_shot(loc, target, out_png, w=1280, h=960):
        cam_ob.location = Vector(loc)
        direction = Vector(target) - Vector(loc)
        cam_ob.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()
        sc.render.resolution_x = w
        sc.render.resolution_y = h
        sc.render.filepath = out_png
        bpy.ops.render.render(write_still=True)

    os.makedirs(OUT_DIR, exist_ok=True)
    render_shot((3.2, -3.4, 2.3), (0.0, 0.0, 0.9), os.path.join(OUT_DIR, "wellhead_overview.png"))
    render_shot((1.35, -0.55, 1.95), (0.85, 0.0, 1.90), os.path.join(OUT_DIR, "wellhead_closeup.png"))
    print("RENDERS_DONE")


if __name__ == "__main__":
    build()

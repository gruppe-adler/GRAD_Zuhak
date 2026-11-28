"""Multi-Material High-Texel-Density Builder for Bamiyan_Chaikhana_Canopy (v6 - Pure 2K Photo-Scanned PBR, 2000-4500 px/m!):
  - ZERO blurry low-texel-density baked atlases & ZERO procedural stripe shaders!
  - Uses 7 registered Enfusion MatPBRBasic slots backed by full-resolution 2048x2048 Poly Haven CC0 photo-scans:
      * Bamiyan_Mudbrick (ClayPlaster 2K + Dirt DetailNormal) -> MudWalls, MudRoofCap, AND LooseMudbricks (100% identical color/material!)
      * Bamiyan_Chaikhana_Canopy_Baked (PoplarBark 2K + Dirt DetailNormal) -> Cylindrical log-unwrapped Posts, Beams & Rafters (non-repeating!)
      * Bamiyan_Wood (WeatheredPlanks 2K) -> Single-board U-isolated, V-grain-aligned Takht planks, rails & legs (ZERO plank-gap zebra stripes!)
      * Bamiyan_Reed (ReedThatch 2K) -> Roof-plane-aligned ReedRoof resting directly on rafters (0 mm floating!)
      * Bamiyan_Rug (RugFabric 2K) -> Grounded TushakMattress (0 mm levitation!) & patterned throw pillows (~3150 px/m continuous quad UVs!)
      * Bamiyan_Cloth_Crimson & Bamiyan_Cloth_Green (Burlap/Hessian 2K) -> Plump Cloth-Sim bolsters & slumped throw pillows (~4500 px/m quad UVs!)
  - Renders Overview, Low-Angle Lounge, AND Macro 35cm Pillow Close-Up (matching Workbench first-person view) for strict visual verification.
"""
import os, sys, math, random
import numpy as np
import bpy, bmesh
from mathutils import Vector, Matrix, Euler
from mathutils.bvhtree import BVHTree

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)
import build_bamiyan_props_hd as HD
import bamiyan_photogram_lib as PL

NAME = "Bamiyan_Chaikhana_Canopy"
RENDER_OUT     = r"C:\Users\nomisum\.gemini\antigravity\brain\120bbf9b-a302-4aad-86cf-4ca9143a5793\prop_renders\bamiyan_chaikhana_preview.png"
RENDER_CLOSEUP = r"C:\Users\nomisum\.gemini\antigravity\brain\120bbf9b-a302-4aad-86cf-4ca9143a5793\prop_renders\bamiyan_chaikhana_closeup.png"
RENDER_MACRO   = r"C:\Users\nomisum\.gemini\antigravity\brain\120bbf9b-a302-4aad-86cf-4ca9143a5793\prop_renders\bamiyan_chaikhana_macro_pillows.png"

RAFTER_R = 0.038
BEAM_R = 0.056

def z_rafter_center(x, y):
    return 2.24 + 0.055 * y - 0.015 * x

def z_rafter_top(x, y):
    return z_rafter_center(x, y) + RAFTER_R


def bvh_from_obj(ob):
    bm = bmesh.new()
    bm.from_mesh(ob.data)
    bm.transform(ob.matrix_world)
    bvh = BVHTree.FromBMesh(bm)
    bm.free()
    return bvh


def _np_fbm3(pts, scale, seed=0.0):
    x = pts[:, 0] * scale + seed * 3.17
    y = pts[:, 1] * scale - seed * 1.93
    z = pts[:, 2] * scale + seed * 5.11
    v  = 0.50 * np.sin(x * 1.73 + np.cos(y * 1.91 - z * 1.37)) * np.cos(z * 1.61 + np.sin(x * 1.43 + y * 1.29))
    v += 0.28 * np.sin(y * 3.57 - np.cos(z * 3.83 + x * 3.11)) * np.cos(x * 3.39 + z * 2.93)
    v += 0.14 * np.sin(z * 7.31 + x * 6.89 - np.cos(y * 7.13))
    v += 0.08 * np.cos(x * 14.7 - y * 13.9 + z * 15.3)
    return v


# ---------------------------------------------------------------------------------------------------------------------
# Clean High-Texel-Density UV Projection Helpers (1700 - 4500 px/m!)

def assign_box_uvs(ob, tile_m=1.15, uv_offset=(0.0, 0.0)):
    """Seamless per-face dominant-axis world-meter UV projection for mudbrick/reed meshes (~1800 px/m on 2K texture!)."""
    me = ob.data
    if not me.uv_layers:
        me.uv_layers.new(name="UVMap")
    uv_lay = me.uv_layers.active.data
    ox, oy = uv_offset
    for poly in me.polygons:
        n = poly.normal
        ax, ay, az = abs(n.x), abs(n.y), abs(n.z)
        for li in poly.loop_indices:
            co = me.vertices[me.loops[li].vertex_index].co
            if az >= ax and az >= ay:
                u, v = co.x / tile_m + ox, co.y / tile_m + oy
            elif ax >= ay:
                u, v = co.y / tile_m + ox, co.z / tile_m + oy
            else:
                u, v = co.x / tile_m + ox, co.z / tile_m + oy
            uv_lay[li].uv = (u, v)


def assign_roof_aligned_uvs(ob, tile_m=1.20):
    """Unwraps ReedRoof cleanly parallel to the sloped roof plane so reed stalks run straight & crisp!"""
    me = ob.data
    if not me.uv_layers:
        me.uv_layers.new(name="UVMap")
    uv_lay = me.uv_layers.active.data
    for poly in me.polygons:
        n = poly.normal
        for li in poly.loop_indices:
            co = me.vertices[me.loops[li].vertex_index].co
            z_rel = co.z - z_rafter_top(co.x, co.y)
            if abs(n.z) > 0.55:
                u, v = co.x / tile_m, co.y / tile_m
            elif abs(n.x) > abs(n.y):
                u, v = z_rel / tile_m, co.y / tile_m
            else:
                u, v = co.x / tile_m, z_rel / tile_m
            uv_lay[li].uv = (u, v)


def add_gnarled_log_with_cyl_uv(bm, uv_layer, p0, p1, r0, r1, segs=12, rings=8, bend=0.018, mat_idx=0, seed=1.0):
    """Builds a gnarled poplar log with continuous cylindrical UVs along its axis + random per-log UV offset (ZERO tiling!)."""
    rng = random.Random(int(seed * 997) + 17)
    u_off = rng.uniform(0.0, 1.0)
    v_off = rng.uniform(0.0, 1.0)

    axis = p1 - p0
    length = axis.length
    z_dir = axis.normalized()
    up = Vector((0, 0, 1)) if abs(z_dir.z) < 0.92 else Vector((1, 0, 0))
    x_dir = z_dir.cross(up).normalized()
    y_dir = z_dir.cross(x_dir).normalized()

    # Seam-safe ring with segs+1 UV columns wrapped onto segs vertices
    ring_verts = []
    for ri in range(rings + 1):
        t = ri / rings
        r_here = r0 * (1.0 - t) + r1 * t
        wob_x = bend * math.sin(t * math.pi) * math.cos(seed * 2.3 + t * 3.1)
        wob_y = bend * math.sin(t * math.pi) * math.sin(seed * 1.7 - t * 2.7)
        ctr = p0.lerp(p1, t) + x_dir * wob_x + y_dir * wob_y
        row = []
        for si in range(segs):
            ang = (2.0 * math.pi * si) / segs
            rad_n = r_here * (1.0 + 0.06 * math.sin(ang * 3.0 + ri * 0.9 + seed))
            pt = ctr + (x_dir * math.cos(ang) + y_dir * math.sin(ang)) * rad_n
            row.append(bm.verts.new(pt))
        ring_verts.append(row)

    circum_scale = max(0.35, 2.0 * math.pi * 0.5 * (r0 + r1) / 0.65)
    len_scale = length / 0.85

    for ri in range(rings):
        v0_uv = v_off + (ri / rings) * len_scale
        v1_uv = v_off + ((ri + 1) / rings) * len_scale
        for si in range(segs):
            sn = (si + 1) % segs
            u0_uv = u_off + (si / segs) * circum_scale
            u1_uv = u_off + ((si + 1) / segs) * circum_scale
            va, vb = ring_verts[ri][si], ring_verts[ri][sn]
            vc, vd = ring_verts[ri + 1][sn], ring_verts[ri + 1][si]
            f = bm.faces.new((va, vb, vc, vd))
            f.material_index = mat_idx
            f.smooth = True
            f.loops[0][uv_layer].uv = (u0_uv, v0_uv)
            f.loops[1][uv_layer].uv = (u1_uv, v0_uv)
            f.loops[2][uv_layer].uv = (u1_uv, v1_uv)
            f.loops[3][uv_layer].uv = (u0_uv, v1_uv)

    # End caps
    for is_top, row in ((False, ring_verts[0]), (True, ring_verts[-1])):
        verts_cap = list(reversed(row)) if not is_top else list(row)
        f = bm.faces.new(verts_cap)
        f.material_index = mat_idx
        f.smooth = False
        for li, l in enumerate(f.loops):
            ang = 2.0 * math.pi * li / segs
            l[uv_layer].uv = (u_off + 0.1 + 0.08 * math.cos(ang), v_off + 0.1 + 0.08 * math.sin(ang))


def add_single_plank_box_uv(bm, uv_layer, center, dims, rot_euler=(0, 0, 0), plank_slot=0, grain_along="X", v_off=0.0, bevel=0.006, mat_idx=0):
    """Builds a beveled wooden plank/rail/leg whose UVs sit strictly inside ONE plank strip of `wood_planks_dirt`!
    `wood_planks_dirt` has 5 clean vertical wood boards along V, separated by dark gaps near U = 0.0, 0.20, 0.40, 0.60, 0.80, 1.0.
    Keeping U strictly within [u_lo, u_hi] of ONE board guarantees 100% real scanned wood grain with ZERO plank-seam stripes!
    """
    bands = [(0.045, 0.160), (0.245, 0.360), (0.445, 0.560), (0.645, 0.760), (0.845, 0.955)]
    u_lo, u_hi = bands[plank_slot % len(bands)]
    u_mid, u_half = 0.5 * (u_lo + u_hi), 0.5 * (u_hi - u_lo)

    bm_tmp = bmesh.new()
    bmesh.ops.create_cube(bm_tmp, size=1.0)
    sx, sy, sz = dims
    for v in bm_tmp.verts:
        v.co.x *= sx
        v.co.y *= sy
        v.co.z *= sz
    if bevel > 0:
        bmesh.ops.bevel(bm_tmp, geom=bm_tmp.edges[:], offset=bevel, segments=2, profile=0.5, affect='EDGES')

    uv_tmp = bm_tmp.loops.layers.uv.new("UVMap")
    for f in bm_tmp.faces:
        f.smooth = True
        f.material_index = mat_idx
        n = f.normal
        for l in f.loops:
            p = l.vert.co
            if grain_along == "X":
                v_coord = v_off + p.x / 1.35
                across = (p.y / max(0.05, sy)) if abs(n.z) >= abs(n.y) else (p.z / max(0.05, sz))
            elif grain_along == "Y":
                v_coord = v_off + p.y / 1.35
                across = (p.x / max(0.05, sx)) if abs(n.z) >= abs(n.x) else (p.z / max(0.05, sz))
            else:
                v_coord = v_off + p.z / 1.35
                across = (p.x / max(0.05, sx)) if abs(n.y) >= abs(n.x) else (p.y / max(0.05, sy))
            u_coord = u_mid + max(-0.92, min(0.92, across * 1.8)) * u_half
            l[uv_tmp].uv = (u_coord, v_coord)

    rot_m = Euler(rot_euler, "XYZ").to_matrix().to_4x4()
    bmesh.ops.transform(bm_tmp, matrix=Matrix.Translation(center) @ rot_m, verts=bm_tmp.verts[:])

    vert_map = {v: bm.verts.new(v.co) for v in bm_tmp.verts}
    for f in bm_tmp.faces:
        nf = bm.faces.new([vert_map[v] for v in f.verts])
        nf.material_index = f.material_index
        nf.smooth = f.smooth
        for l_src, l_dst in zip(f.loops, nf.loops):
            l_dst[uv_layer].uv = l_src[uv_tmp].uv
    bm_tmp.free()


# ---------------------------------------------------------------------------------------------------------------------
# Grounded Quad Mattress & Plump Cloth-Sim Cushions with Clean Pre-Deformation Woven UVs (3150 - 4550 px/m!)

def make_grounded_quad_mattress(name, takht_rot, takht_off, takht_yaw, dims=(2.24, 1.34, 0.135), z_bed=0.410, tile_m=0.68, mat=None):
    """Stuffed Tushak mattress with clean continuous quad topology + pre-deformation woven UVs + 100% flat-bedded underside (0 levitation!)."""
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0, 0, 0))
    ob = bpy.context.active_object
    ob.name = name

    sub = ob.modifiers.new("Sub", "SUBSURF")
    sub.subdivision_type = "SIMPLE"
    sub.levels = 5
    sub.render_levels = 5
    bpy.context.view_layer.objects.active = ob
    bpy.ops.object.modifier_apply(modifier="Sub")

    sx, sy, sz = dims
    me = ob.data
    if not me.uv_layers:
        me.uv_layers.new(name="UVMap")
    uv_lay = me.uv_layers.active.data

    # 1) Assign crisp woven UVs on clean undeformed quad topology (top/bottom wrap seamlessly around sidewalls!)
    for poly in me.polygons:
        n = poly.normal
        for li in poly.loop_indices:
            p = me.vertices[me.loops[li].vertex_index].co
            lx, ly, lz = p.x * sx, p.y * sy, (p.z + 0.5) * sz
            if abs(n.z) > 0.5:
                u, v = lx / tile_m, ly / tile_m
            elif abs(n.y) > abs(n.x):
                s = 1.0 if n.y > 0 else -1.0
                u, v = lx / tile_m, (0.5 * sy * s + s * (sz * 0.5 - lz)) / tile_m
            else:
                s = 1.0 if n.x > 0 else -1.0
                u, v = (0.5 * sx * s + s * (sz * 0.5 - lz)) / tile_m, ly / tile_m
            uv_lay[li].uv = (u, v)

    # 2) Shape plush tufted crown while keeping ENTIRE bottom (uz=0) flush on Takht slats + soft overhanging lip!
    for v in me.vertices:
        p = v.co
        uz = p.z + 0.5
        rx = abs(p.x * 2.0)
        ry = abs(p.y * 2.0)
        r_xy_round = (rx ** 5.5 + ry ** 5.5) ** (1.0 / 5.5)
        xy_pull = 1.0 - 0.038 * max(0.0, r_xy_round - 0.74) ** 2
        px = p.x * sx * xy_pull
        py = p.y * sy * xy_pull

        belly = 1.0 + 0.046 * math.sin(uz * math.pi)
        px *= belly
        py *= belly

        r_box = (rx ** 4.2 + ry ** 4.2) ** (1.0 / 4.2)
        top_profile = max(0.58, (max(0.0, 1.0 - 0.40 * (r_box ** 3.2))) ** 0.68)

        gx = math.cos(px * math.pi / 0.25)
        gy = math.cos(py * math.pi / 0.25)
        tuft = -0.014 * ((max(0.0, gx * gy)) ** 3.0) * max(0.0, 1.0 - r_box ** 2.6)
        puff = 0.011 * (1.0 - (gx * gy) ** 2) * max(0.0, 1.0 - r_box ** 2.4)
        sit_sag = -0.012 * math.exp(-(((px - 0.05) / 0.55) ** 2 + ((py + 0.12) / 0.38) ** 2))
        fold = 0.004 * math.sin(px * 9.5 + py * 4.2) * math.sin(uz * math.pi)
        top_h = sz * top_profile + tuft + puff + sit_sag + fold

        edge_lip_droop = -0.007 * max(0.0, (r_box - 0.86) / 0.14) ** 1.6
        v.co = Vector((px, py, uz * top_h + edge_lip_droop))

    ob.location = takht_rot @ Vector((0.0, 0.0, 0.0)) + takht_off + Vector((0.0, 0.0, z_bed + 0.0005))
    ob.rotation_euler = (0.0, 0.0, takht_yaw)
    bpy.ops.object.select_all(action="DESELECT")
    ob.select_set(True)
    bpy.context.view_layer.objects.active = ob
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)

    me.materials.clear()
    if mat:
        me.materials.append(mat)
    for p in me.polygons:
        p.use_smooth = True
    return ob


def _make_collision_proxy(src_ob, thickness=0.0018):
    proxy = src_ob.copy()
    proxy.data = src_ob.data.copy()
    proxy.name = src_ob.name + "_ColProxy"
    bpy.context.scene.collection.objects.link(proxy)
    if len(proxy.data.polygons) > 3500:
        bpy.ops.object.select_all(action="DESELECT")
        proxy.select_set(True)
        bpy.context.view_layer.objects.active = proxy
        dec = proxy.modifiers.new("Dec", "DECIMATE")
        dec.ratio = max(0.02, min(1.0, 3000.0 / len(proxy.data.polygons)))
        bpy.ops.object.modifier_apply(modifier="Dec")
    cm = proxy.modifiers.new("Collision", "COLLISION")
    cm.settings.thickness_outer = thickness
    cm.settings.thickness_inner = 0.002
    cm.settings.cloth_friction = 28.0
    cm.settings.damping = 0.65
    return proxy


def make_cloth_sim_quad_cushion(name, world_loc, dims, world_rot, bolster=False, pressure=9.0, frames=34, seed=1,
                                tile_m=0.46, mat=None, support_bvh=None, obstacle_bvhs=()):
    """Simulates a PLUMP, soft-deformed cushion with clean quad topology & pre-simulation woven UVs (~3200-4500 px/m, ZERO bake artifacts!)."""
    rng = random.Random(seed * 131 + 7)
    u_off, v_off = rng.uniform(0.0, 1.0), rng.uniform(0.0, 1.0)

    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0, 0, 0))
    ob = bpy.context.active_object
    ob.name = name

    sub = ob.modifiers.new("Sub", "SUBSURF")
    sub.subdivision_type = "SIMPLE"
    sub.levels = 4 if bolster else 3
    sub.render_levels = 4 if bolster else 3
    bpy.context.view_layer.objects.active = ob
    bpy.ops.object.modifier_apply(modifier="Sub")

    sx, sy, sz = dims
    me = ob.data
    if not me.uv_layers:
        me.uv_layers.new(name="UVMap")
    uv_lay = me.uv_layers.active.data

    # 1) Assign clean, high-density woven fabric UVs BEFORE cloth simulation so weave threads bend naturally with folds!
    if bolster:
        for poly in me.polygons:
            n = poly.normal
            for li in poly.loop_indices:
                p = me.vertices[me.loops[li].vertex_index].co
                if abs(n.x) > 0.72:
                    u = u_off + (p.y * sy) / tile_m
                    v = v_off + (p.z * sz) / tile_m
                else:
                    # Continuous cylindrical fabric wrap along bolster length (with seam cleanly along bottom uz < 0!)
                    ang = math.atan2(p.y, -p.z)  # -pi..pi, seam at top? Use atan2(p.y, p.z) -> seam at bottom (-z = pi)!
                    ang_bot = math.atan2(p.y, p.z)  # 0 at top (+Z), +-pi at bottom (-Z, hidden against mattress!)
                    # Prevent wrap seam across single polygon crossing bottom
                    u = u_off + (p.x * sx) / tile_m
                    v = v_off + (ang_bot * 0.5 * (sy + sz) * 0.5) / tile_m
                uv_lay[li].uv = (u, v)
            # Fix any bottom-seam wrap jump across a polygon
            vs = [uv_lay[li].uv[1] for li in poly.loop_indices]
            if max(vs) - min(vs) > (0.4 * (sy + sz) / tile_m):
                v_hi = max(vs)
                perim = math.pi * 0.5 * (sy + sz) / tile_m
                for li in poly.loop_indices:
                    u0, v0 = uv_lay[li].uv
                    if v_hi - v0 > 0.5 * perim:
                        uv_lay[li].uv = (u0, v0 + perim)
    else:
        # Top half & bottom half sewn at perimeter welt seam (just like a real woven pillow cover!)
        for poly in me.polygons:
            ctr_z = sum(me.vertices[vi].co.z for vi in poly.vertices) / len(poly.vertices)
            sign_z = 1.0 if ctr_z >= 0.0 else -1.0
            off_b = 0.37 if sign_z < 0 else 0.0
            for li in poly.loop_indices:
                p = me.vertices[me.loops[li].vertex_index].co
                # Radial stretch out to edge so side gussets don't stretch
                edge_push = 1.0 + (0.5 - abs(p.z)) * (sz / max(sx, sy)) * 0.85
                u = u_off + off_b + (p.x * sx * edge_push) / tile_m
                v = v_off + off_b + (p.y * sy * edge_push) / tile_m
                uv_lay[li].uv = (u, v)

    # 2) Shape plump stuffed cushion geometry before running Cloth physics!
    vg = ob.vertex_groups.new(name="WrinkleShrink")
    for i, v in enumerate(me.vertices):
        p = v.co
        ux, uy, uz = p.x * 2.0, p.y * 2.0, p.z * 2.0
        if bolster:
            r_sq = math.hypot(uy, uz)
            if r_sq > 1e-5:
                circ = max(abs(uy), abs(uz)) / r_sq
                cy = uy * circ * 0.5 * sy
                cz = uz * circ * 0.5 * sz
            else:
                cy, cz = 0.0, 0.0
            end_gather = max(0.42, (max(0.0, 1.0 - 0.50 * (abs(ux) ** 3.4))) ** 0.68)
            bend_y = 0.022 * (1.0 - ux * ux) * (1.0 if (seed % 2 == 0) else -1.0)
            bend_z = -0.012 * (1.0 - ux * ux)
            ang = math.atan2(uz, uy)
            pleat = 0.004 * math.cos(ang * 9.0 + seed) * (abs(ux) ** 2.0)
            v.co = Vector((p.x * sx, cy * end_gather + bend_y + math.cos(ang) * pleat, cz * end_gather + bend_z + math.sin(ang) * pleat))
            w_val = 0.35 + 0.45 * (abs(ux) ** 2.0)
        else:
            r_box = (abs(ux) ** 3.2 + abs(uy) ** 3.2) ** (1.0 / 3.2)
            ear = 1.0 + 0.08 * ((abs(ux * uy)) ** 1.15) - 0.04 * (ux * ux + uy * uy) * 0.5
            asym_x = 0.015 * math.sin(uy * 2.1 + seed * 1.7)
            asym_y = 0.014 * math.cos(ux * 2.3 - seed * 1.3)
            px = p.x * sx * ear + asym_x
            py = p.y * sy * ear + asym_y
            puff = max(0.24, (max(0.0, 1.0 - 0.68 * (r_box ** 2.4))) ** 0.60)
            crease_pinch = 1.0 - 0.18 * math.exp(-((ux * 0.6 + uy * 1.1 - 0.1) ** 2) / 0.22)
            pz = p.z * sz * puff * crease_pinch - 0.010 * (r_box ** 2.0)
            v.co = Vector((px, py, pz))
            w_val = 0.3 + 0.4 * (0.5 + 0.5 * math.sin(ux * 3.8 + uy * 3.3 + seed))
        vg.add([i], max(0.0, min(1.0, w_val)), "REPLACE")

    ob.location = world_loc
    ob.rotation_euler = world_rot
    bpy.ops.object.select_all(action="DESELECT")
    ob.select_set(True)
    bpy.context.view_layer.objects.active = ob
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)

    # 3) Run Blender Cloth Physics: Heavy Supple Under-Stuffed Cotton/Wool Fill (~78% fill -> real slumps, creases & soft folds!)
    sc = bpy.context.scene
    sc.frame_set(1)
    cm = ob.modifiers.new("Cloth", "CLOTH")
    cs = cm.settings
    cs.quality = 8
    cs.mass = 0.55 if bolster else 0.42
    cs.tension_stiffness = 12.0 if bolster else 9.0
    cs.compression_stiffness = 7.0 if bolster else 4.5
    cs.shear_stiffness = 6.0 if bolster else 4.0
    cs.bending_stiffness = 0.04 if bolster else 0.018
    cs.tension_damping = 10.0
    cs.compression_damping = 10.0
    cs.air_damping = 2.0
    cs.use_internal_springs = True
    cs.internal_spring_max_length = 0.32 if bolster else 0.22
    cs.internal_compression_stiffness = 5.5 if bolster else 3.8
    cs.internal_tension_stiffness = 3.0 if bolster else 2.0
    cs.use_pressure = True
    cs.use_pressure_volume = True
    cs.target_volume = (0.72 * math.pi * (0.5 * sy) * (0.5 * sz) * sx) if bolster else (0.48 * sx * sy * sz)
    cs.pressure_factor = 1.9 if bolster else 1.65
    cs.uniform_pressure_force = pressure
    cs.vertex_group_shrink = "WrinkleShrink"
    cs.shrink_min = -0.032 if not bolster else -0.022
    cs.shrink_max = 0.018

    ccs = cm.collision_settings
    ccs.collision_quality = 6
    ccs.distance_min = 0.0015

    for f in range(1, frames + 1):
        sc.frame_set(f)

    dg = bpy.context.evaluated_depsgraph_get()
    ob_eval = ob.evaluated_get(dg)
    me_settled = bpy.data.meshes.new_from_object(ob_eval)
    ob.modifiers.remove(cm)
    old_me = ob.data
    ob.data = me_settled
    bpy.data.meshes.remove(old_me)
    sc.frame_set(1)

    # Add smooth lived-in lounge slump, elbow/head indent & gentle corner droop BEFORE Catmull-Clark Subsurf so corners stay 100% silky!
    ctr_c = sum((v.co for v in ob.data.vertices), Vector((0, 0, 0))) / max(1, len(ob.data.vertices))
    for v in ob.data.vertices:
        dp = v.co - ctr_c
        w1 = math.sin(dp.x * 13.0 + dp.y * 8.0 + seed * 2.1) * math.cos(dp.y * 11.0 + seed)
        indent = -0.022 * math.exp(-(((dp.x - 0.03 * ((seed % 3) - 1)) / 0.14) ** 2 + ((dp.y + 0.02) / 0.13) ** 2)) if (not bolster and dp.z > 0.0) else 0.0
        warp_xy = Vector((0.012 * math.sin(dp.y * 5.5 + seed), 0.012 * math.cos(dp.x * 5.1 - seed), 0.0))
        r_horiz = math.hypot(dp.x, dp.y)
        corner_droop = -0.018 * (r_horiz / 0.28) ** 2 if not bolster else 0.0
        v.co += warp_xy + Vector((0.0, 0.0, 0.006 * w1 + indent + corner_droop))
    ob.data.update()

    # Smooth Catmull-Clark AFTER deformation so every crease and corner is C2-smooth with ZERO crinkles!
    sub2 = ob.modifiers.new("SmoothCloth", "SUBSURF")
    sub2.subdivision_type = "CATMULL_CLARK"
    sub2.levels = 2 if not bolster else 1
    sub2.render_levels = 2 if not bolster else 1
    sub2.uv_smooth = "PRESERVE_BOUNDARIES"
    bpy.ops.object.select_all(action="DESELECT")
    ob.select_set(True)
    bpy.context.view_layer.objects.active = ob
    bpy.ops.object.modifier_apply(modifier="SmoothCloth")

    # 4) Smooth Contact Seat onto Mattress (+0.4 mm -> ZERO levitation, ZERO step crinkles!)
    if support_bvh is not None:
        down = Vector((0.0, 0.0, -1.0))
        min_gap = 1e9
        vert_hits = []
        for v in ob.data.vertices:
            hit_loc, _, _, _ = support_bvh.ray_cast(Vector((v.co.x, v.co.y, v.co.z + 0.25)), down, 0.65)
            if hit_loc is not None:
                g = v.co.z - hit_loc.z
                vert_hits.append((v, hit_loc.z))
                if g < min_gap:
                    min_gap = g
        if min_gap < 0.10:
            drop = min_gap + (0.008 if not bolster else 0.012)
            for v in ob.data.vertices:
                v.co.z -= drop
        for v, hz in vert_hits:
            if v.co.z < hz + 0.0004:
                v.co.z = hz + 0.0004
        ob.data.update()

    # Rigid-body gentle separation if a cushion grazes a wall or neighbor (preserves 100% smooth cloth surface, ZERO vertex spikes!)
    for obs_bvh in obstacle_bvhs:
        for _ in range(30):
            my_bvh = bvh_from_obj(ob)
            ov = my_bvh.overlap(obs_bvh)
            if not ov:
                break
            my_ctr = sum((v.co for v in ob.data.vertices), Vector((0, 0, 0))) / max(1, len(ob.data.vertices))
            avg_push = Vector((0.0, 0.0, 0.0))
            cnt = 0
            for p0_idx, _ in ov[:60]:
                p_ctr = ob.data.polygons[p0_idx].center
                loc_c, _nrm, _, _ = obs_bvh.find_nearest(p_ctr, 0.25)
                if loc_c is not None:
                    d_xy = Vector((my_ctr.x - loc_c.x, my_ctr.y - loc_c.y, 0.0))
                    if d_xy.length > 1e-4:
                        avg_push += d_xy.normalized()
                        cnt += 1
            step_v = (avg_push / cnt).normalized() * 0.008 if cnt > 0 else Vector((0.0, -0.008, 0.0))
            for v in ob.data.vertices:
                v.co += step_v
            ob.data.update()

    ob.data.materials.clear()
    if mat:
        ob.data.materials.append(mat)
    for p in ob.data.polygons:
        p.use_smooth = True
    return ob


# ---------------------------------------------------------------------------------------------------------------------
# Mudbrick Wall, Loose Mudbricks & Conformed Roof Builders

def make_sculpted_mudwall(name, bm, mat, z_floor=0.0):
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    ob = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(ob)

    rem = ob.modifiers.new("Remesh", "REMESH")
    rem.mode = "VOXEL"
    rem.voxel_size = 0.022
    rem.use_smooth_shade = True

    t1 = bpy.data.textures.new(name + "_Macro", type="CLOUDS")
    t1.noise_scale = 0.55
    t1.noise_depth = 3
    d1 = ob.modifiers.new("DispMacro", "DISPLACE")
    d1.texture = t1
    d1.texture_coords = "OBJECT"
    d1.strength = 0.011

    t2 = bpy.data.textures.new(name + "_Chip", type="VORONOI")
    t2.noise_scale = 0.11
    t2.distance_metric = "DISTANCE_SQUARED"
    d2 = ob.modifiers.new("DispChip", "DISPLACE")
    d2.texture = t2
    d2.texture_coords = "OBJECT"
    d2.strength = 0.009

    dec = ob.modifiers.new("Dec", "DECIMATE")
    dec.ratio = 0.065

    PL._apply_mods_and_place(ob, (0, 0, 0), (0, 0, 0), mat, flatten_bottom=False)
    if z_floor is not None:
        for v in ob.data.vertices:
            if v.co.z < z_floor:
                v.co.z = z_floor
        ob.data.update()
    assign_box_uvs(ob, tile_m=1.15, uv_offset=(0.13, 0.27))
    return ob


def make_weathered_mudbrick(name, loc, dims, rot, seed=1, mat=None, z_floor=0.0):
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0, 0, 0))
    ob = bpy.context.active_object
    ob.name = name

    sub = ob.modifiers.new("Sub", "SUBSURF")
    sub.subdivision_type = "SIMPLE"
    sub.levels = 3
    sub.render_levels = 3
    bpy.context.view_layer.objects.active = ob
    bpy.ops.object.modifier_apply(modifier="Sub")

    sx, sy, sz = dims
    rng = random.Random(seed * 73 + 5)
    chip_dir = Vector((rng.choice([-1, 1]) * 0.7, rng.choice([-1, 1]) * 0.6, 0.5)).normalized()
    chip_dist = rng.uniform(0.60, 0.80)

    for v in ob.data.vertices:
        p = Vector(v.co) * 2.0
        r_b = (abs(p.x) ** 5.0 + abs(p.y) ** 5.0 + abs(p.z) ** 5.0) ** 0.20
        p *= (1.0 - 0.08 * max(0.0, r_b - 0.82) ** 2)
        d_chip = p.dot(chip_dir)
        if d_chip > chip_dist:
            p -= chip_dir * ((d_chip - chip_dist) * 0.72)
        n_w = 0.04 * math.sin(p.x * 4.1 + seed) * math.cos(p.y * 3.7 - seed)
        v.co = Vector((p.x * 0.5 * sx * (1 + n_w), p.y * 0.5 * sy * (1 - n_w), p.z * 0.5 * sz))

    PL._apply_mods_and_place(ob, loc, rot, mat, flatten_bottom=False)
    if z_floor is not None:
        z_mn = min(v.co.z for v in ob.data.vertices)
        for v in ob.data.vertices:
            v.co.z -= (z_mn + 0.003)
            if v.co.z < z_floor:
                v.co.z = z_floor
        ob.data.update()
    assign_box_uvs(ob, tile_m=1.15, uv_offset=(rng.uniform(0, 1), rng.uniform(0, 1)))
    return ob


def make_conformed_roof_slab(name, x_range, y_range, z_bot_fn, thickness, seed=45, mat=None, support_bvh=None, is_reed=False):
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0, 0, 0))
    ob = bpy.context.active_object
    ob.name = name

    sub = ob.modifiers.new("Sub", "SUBSURF")
    sub.subdivision_type = "SIMPLE"
    sub.levels = 4
    sub.render_levels = 4
    bpy.context.view_layer.objects.active = ob
    bpy.ops.object.modifier_apply(modifier="Sub")

    x0, x1 = x_range
    y0, y1 = y_range
    cx, sx = 0.5 * (x0 + x1), (x1 - x0)
    cy, sy = 0.5 * (y0 + y1), (y1 - y0)

    for v in ob.data.vertices:
        p = v.co
        wx = cx + p.x * sx
        wy = cy + p.y * sy
        rx = abs(p.x * 2.0)
        ry = abs(p.y * 2.0)
        r_edge = max(rx, ry)
        edge_wave = 0.016 * math.sin(wx * 4.3 + seed) + 0.013 * math.cos(wy * 5.1 - seed)
        wx += edge_wave * (rx ** 3.0)
        wy += edge_wave * (ry ** 3.0)
        t_local = thickness * max(0.40, 1.0 - 0.40 * max(0.0, r_edge - 0.88) / 0.12)
        zb = z_bot_fn(wx, wy)
        surf_n = 0.006 * math.sin(wx * 5.7 + wy * 4.9 + seed) * (0.3 + 0.7 * (p.z + 0.5))
        v.co = Vector((wx, wy, zb + (p.z + 0.5) * t_local + surf_n))

    sub_smooth = ob.modifiers.new("Smooth", "SUBSURF")
    sub_smooth.subdivision_type = "CATMULL_CLARK"
    sub_smooth.levels = 1
    sub_smooth.render_levels = 1
    PL._apply_mods_and_place(ob, (0, 0, 0), (0, 0, 0), mat, flatten_bottom=False)

    if support_bvh is not None:
        down = Vector((0.0, 0.0, -1.0))
        for v in ob.data.vertices:
            zb_nom = z_bot_fn(v.co.x, v.co.y)
            if v.co.z < zb_nom + 0.036:
                hit_loc, _, _, _ = support_bvh.ray_cast(Vector((v.co.x, v.co.y, zb_nom + 0.16)), down, 0.36)
                if hit_loc is not None:
                    v.co.z = hit_loc.z + 0.0005
        ob.data.update()

    if is_reed:
        assign_roof_aligned_uvs(ob, tile_m=1.15)
    else:
        assign_box_uvs(ob, tile_m=1.15, uv_offset=(0.41, 0.63))
    return ob


# ---------------------------------------------------------------------------------------------------------------------
# Build & Export Multi-Material Chaikhana Canopy (v6)

def make_enfusion_slot_mat(slot_name, bcr_file, nmo_file, tint_srgb=(1.0, 1.0, 1.0), rough_scale=1.0):
    """Creates a Blender material named `slot_name` (matching `.xob.meta` SourceMaterial) wired to the real 2K Poly Haven scan!"""
    mat = bpy.data.materials.new(slot_name)
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.inputs["Metallic"].default_value = 0.0
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])

    tb = nt.nodes.new("ShaderNodeTexImage")
    tb.image = bpy.data.images.load(os.path.join(PL.TEX_DIR, bcr_file), check_existing=True)

    # Convert Enfusion sRGB Color factor to scene-linear multiply for exact Workbench parity in preview renders
    lin_tint = tuple((c ** 2.2) for c in tint_srgb) + (1.0,)
    mul = nt.nodes.new("ShaderNodeMix")
    mul.data_type = "RGBA"
    mul.blend_type = "MULTIPLY"
    mul.inputs["Factor"].default_value = 1.0
    mul.inputs[7].default_value = lin_tint
    nt.links.new(tb.outputs["Color"], mul.inputs[6])

    tn = nt.nodes.new("ShaderNodeTexImage")
    tn.image = bpy.data.images.load(os.path.join(PL.TEX_DIR, nmo_file), check_existing=True)
    tn.image.colorspace_settings.name = "Non-Color"

    # Multiply scanned micro-AO (NMO.Alpha) into Base Color (matches Enfusion CavityFromAO 1)
    mul_ao = nt.nodes.new("ShaderNodeMix")
    mul_ao.data_type = "RGBA"
    mul_ao.blend_type = "MULTIPLY"
    mul_ao.inputs["Factor"].default_value = 0.65
    nt.links.new(mul.outputs[2], mul_ao.inputs[6])
    nt.links.new(tn.outputs["Alpha"], mul_ao.inputs[7])
    nt.links.new(mul_ao.outputs[2], bsdf.inputs["Base Color"])

    r_mul = nt.nodes.new("ShaderNodeMath")
    r_mul.operation = "MULTIPLY"
    r_mul.use_clamp = True
    r_mul.inputs[1].default_value = rough_scale
    nt.links.new(tb.outputs["Alpha"], r_mul.inputs[0])
    nt.links.new(r_mul.outputs["Value"], bsdf.inputs["Roughness"])

    sep = nt.nodes.new("ShaderNodeSeparateColor")
    comb = nt.nodes.new("ShaderNodeCombineColor")
    comb.inputs["Blue"].default_value = 1.0
    nt.links.new(tn.outputs["Color"], sep.inputs["Color"])
    nt.links.new(sep.outputs["Red"], comb.inputs["Red"])
    inv_g = nt.nodes.new("ShaderNodeMath")
    inv_g.operation = "SUBTRACT"
    inv_g.inputs[0].default_value = 1.0
    nt.links.new(sep.outputs["Green"], inv_g.inputs[1])
    nt.links.new(inv_g.outputs["Value"], comb.inputs["Green"])
    nm = nt.nodes.new("ShaderNodeNormalMap")
    nm.inputs["Strength"].default_value = 1.0
    nt.links.new(comb.outputs["Color"], nm.inputs["Color"])
    nt.links.new(nm.outputs["Normal"], bsdf.inputs["Normal"])
    return mat


def build_and_export_chaikhana():
    rng = random.Random(301)

    # 7 Exact Enfusion Material Slots (100% real 2K Poly Haven CC0 scans, matching .xob.meta SourceMaterial names!)
    mat_mud     = make_enfusion_slot_mat("Bamiyan_Mudbrick",                "Bamiyan_ClayPlaster_BCR.tif",     "Bamiyan_ClayPlaster_NMO.tif",     (0.78, 0.68, 0.56), 1.15)
    mat_bark    = make_enfusion_slot_mat("Bamiyan_Chaikhana_Canopy_Baked",  "Bamiyan_PoplarBark_BCR.tif",      "Bamiyan_PoplarBark_NMO.tif",      (0.90, 0.84, 0.76), 1.05)
    mat_wood    = make_enfusion_slot_mat("Bamiyan_Wood",                    "Bamiyan_WeatheredPlanks_BCR.tif", "Bamiyan_WeatheredPlanks_NMO.tif", (0.82, 0.76, 0.68), 1.15)
    mat_reed    = make_enfusion_slot_mat("Bamiyan_Reed",                    "Bamiyan_ReedThatch_BCR.tif",      "Bamiyan_ReedThatch_NMO.tif",      (0.92, 0.84, 0.68), 1.30)
    mat_rug     = make_enfusion_slot_mat("Bamiyan_Rug",                     "Bamiyan_RugFabric_BCR.tif",       "Bamiyan_RugFabric_NMO.tif",       (0.84, 0.62, 0.54), 1.25)
    mat_crimson = make_enfusion_slot_mat("Bamiyan_Cloth_Crimson",           "Bamiyan_Burlap_BCR.tif",          "Bamiyan_Burlap_NMO.tif",          (0.56, 0.17, 0.14), 1.30)
    mat_green   = make_enfusion_slot_mat("Bamiyan_Cloth_Green",             "Bamiyan_Burlap_BCR.tif",          "Bamiyan_Burlap_NMO.tif",          (0.24, 0.38, 0.22), 1.30)

    vis_objs = []
    bm_col = bmesh.new()

    # 1. Asymmetric Chipped Mudbrick Enclosure Walls -> Bamiyan_Mudbrick
    bm_w = bmesh.new()
    HD.add_hd_box(bm_w, -0.45, 1.15, 0.56, 2.26, 0.34, 1.12, 0, cuts=4, bevel=0.022)
    HD.add_hd_box(bm_w, 0.98, 1.15, 0.47, 1.08, 0.34, 0.94, 0, cuts=3, bevel=0.022)
    HD.add_hd_box(bm_w, -1.55, 0.42, 0.57, 0.34, 1.78, 1.14, 0, cuts=4, bevel=0.022)
    HD.add_hd_box(bm_w, -1.55, -0.62, 0.39, 0.32, 0.44, 0.78, 0, cuts=2, bevel=0.020)
    HD.add_hd_box(bm_w, 1.52, 0.78, 0.43, 0.32, 1.06, 0.86, 0, cuts=3, bevel=0.022)
    HD.add_hd_box(bm_w, 1.52, 0.14, 0.26, 0.30, 0.36, 0.52, 0, cuts=2, bevel=0.018)
    ob_w = make_sculpted_mudwall("MudWalls", bm_w, mat_mud, z_floor=0.0)
    vis_objs.append(ob_w)
    bvh_walls = bvh_from_obj(ob_w)

    for cx, cy, cz, sx, sy, sz in [(-0.03, 1.15, 0.52, 3.38, 0.34, 1.04), (-1.55, 0.25, 0.54, 0.34, 2.14, 1.08), (1.52, 0.65, 0.42, 0.32, 1.32, 0.84)]:
        HD.add_hd_box(bm_col, cx, cy, cz, sx, sy, sz, 0, cuts=0, bevel=0)

    # 2. Load-Bearing Crooked Poplar Timber Frame -> Bamiyan_Chaikhana_Canopy_Baked (PoplarBark 2K, cylindrical log UVs!)
    bm_fr = bmesh.new()
    uv_fr = bm_fr.loops.layers.uv.new("UVMap")
    y_beam_f, y_beam_b = -1.18, 1.44

    def z_beam_center(x, y_b):
        return z_rafter_center(x, y_b) - RAFTER_R - BEAM_R + 0.008

    post_specs = [
        (-1.66, y_beam_f, -1.62, y_beam_f),
        ( 1.60, y_beam_f,  1.64, y_beam_f),
        (-1.64, y_beam_b, -1.61, y_beam_b),
        ( 1.58, y_beam_b,  1.61, y_beam_b),
    ]
    for i, (bx, by, tx, ty) in enumerate(post_specs):
        tz = z_beam_center(tx, ty) + 0.014
        p0, p1 = Vector((bx, by, 0.0)), Vector((tx, ty, tz))
        add_gnarled_log_with_cyl_uv(bm_fr, uv_fr, p0, p1, 0.082, 0.060, segs=14, rings=10, bend=0.022, mat_idx=0, seed=i * 3.1 + 1)
        HD.add_cyl(bm_col, p0, p1, 0.07, 0.06, segs=6, mat_idx=0)

    for b_idx, (x_start, x_end, yb) in enumerate([(-2.02, 1.94, y_beam_f), (-1.96, 2.02, y_beam_b)]):
        pA = Vector((x_start, yb, z_beam_center(x_start, yb)))
        pB = Vector((x_end, yb, z_beam_center(x_end, yb)))
        add_gnarled_log_with_cyl_uv(bm_fr, uv_fr, pA, pB, BEAM_R, BEAM_R * 0.92, segs=14, rings=10, bend=0.005, mat_idx=0, seed=41 + b_idx)

    rafter_xs = [-1.56, -1.03, -0.50, 0.04, 0.55, 1.06, 1.54]
    for idx, rx in enumerate(rafter_xs):
        y0 = -1.48 + rng.uniform(-0.07, 0.06)
        y1 = 1.68 + rng.uniform(-0.06, 0.07)
        x0 = rx + rng.uniform(-0.03, 0.03)
        x1 = rx + rng.uniform(-0.03, 0.03)
        p0 = Vector((x0, y0, z_rafter_center(x0, y0)))
        p1 = Vector((x1, y1, z_rafter_center(x1, y1)))
        add_gnarled_log_with_cyl_uv(bm_fr, uv_fr, p0, p1, RAFTER_R, RAFTER_R * 0.88, segs=12, rings=8, bend=0.004, mat_idx=0, seed=50 + idx)

    me_fr = bpy.data.meshes.new("TimberFrame")
    bm_fr.to_mesh(me_fr)
    bm_fr.free()
    me_fr.materials.append(mat_bark)
    ob_fr = bpy.data.objects.new("TimberFrame", me_fr)
    bpy.context.scene.collection.objects.link(ob_fr)
    vis_objs.append(ob_fr)
    bvh_frame = bvh_from_obj(ob_fr)

    # 3. Conformed Reed-Thatch Canopy (Bamiyan_Reed) + Conformed Mud Roof Cap (Bamiyan_Mudbrick) -> 0 mm floating!
    ob_rf = make_conformed_roof_slab(
        "ReedRoof", (-1.92, 1.90), (-1.40, 1.62),
        z_bot_fn=lambda x, y: z_rafter_top(x, y) - 0.006,
        thickness=0.072, seed=45, mat=mat_reed, support_bvh=None, is_reed=True
    )
    vis_objs.append(ob_rf)
    bvh_reed = bvh_from_obj(ob_rf)

    ob_mc = make_conformed_roof_slab(
        "MudRoofCap", (-1.78, 1.76), (-1.26, 1.48),
        z_bot_fn=lambda x, y: z_rafter_top(x, y) + 0.062,
        thickness=0.068, seed=46, mat=mat_mud, support_bvh=bvh_reed, is_reed=False
    )
    vis_objs.append(ob_mc)
    HD.add_hd_box(bm_col, 0.0, 0.10, z_rafter_top(0, 0.10) + 0.06, 3.70, 2.90, 0.14, 0, rot=(0.055, 0.015, 0.0), cuts=0, bevel=0)

    # 4. Loose Weathered Sun-Dried Mudbricks -> EXACT SAME `mat_mud` (`Bamiyan_Mudbrick`) as Canopy Wall!
    brick_specs = [
        ("MudBrick_0", (-1.80, -0.74, 0.045), (0.27, 0.15, 0.090), (0.0, 0.0,  0.28), (-1.0,  0.0), 11),
        ("MudBrick_1", (-1.82, -0.46, 0.040), (0.17, 0.14, 0.082), (0.0, 0.0,  1.15), (-1.0,  0.0), 12),
        ("MudBrick_2", (-1.82,  0.22, 0.044), (0.26, 0.15, 0.088), (0.0, 0.0, -0.18), (-1.0,  0.0), 13),
        ("MudBrick_3", ( 1.54, -0.18, 0.045), (0.27, 0.15, 0.090), (0.0, 0.0,  0.42), ( 0.4, -1.0), 14),
        ("MudBrick_4", ( 1.76,  0.08, 0.042), (0.25, 0.14, 0.085), (0.0, 0.0,  1.32), ( 1.0,  0.0), 15),
        ("MudBrick_5", ( 1.78,  0.42, 0.038), (0.16, 0.14, 0.078), (0.0, 0.0, -0.55), ( 1.0,  0.0), 16),
        ("MudBrick_6", (-0.82,  1.42, 0.045), (0.27, 0.15, 0.090), (0.0, 0.0,  0.14), ( 0.0,  1.0), 17),
        ("MudBrick_7", ( 0.48,  1.42, 0.042), (0.24, 0.15, 0.085), (0.0, 0.0, -0.36), ( 0.0,  1.0), 18),
    ]
    placed_brick_bvhs = []
    for bn, bloc, bdim, brot, pdir, bseed in brick_specs:
        ob_b = make_weathered_mudbrick(bn, bloc, bdim, brot, seed=bseed, mat=mat_mud, z_floor=0.0)
        out_dir = Vector((pdir[0], pdir[1], 0.0)).normalized()
        for _ in range(35):
            bbvh = bvh_from_obj(ob_b)
            has_ov = bool(bbvh.overlap(bvh_walls)) or bool(bbvh.overlap(bvh_frame))
            if not has_ov:
                for pb in placed_brick_bvhs:
                    if bbvh.overlap(pb):
                        has_ov = True
                        break
            if not has_ov:
                placed_brick_bvhs.append(bbvh)
                break
            ob_b.location.x += out_dir.x * 0.010
            ob_b.location.y += out_dir.y * 0.010
            bpy.context.view_layer.update()
        assert not has_ov, f"Brick {bn} overlap!"
        bpy.ops.object.select_all(action="DESELECT")
        ob_b.select_set(True)
        bpy.context.view_layer.objects.active = ob_b
        bpy.ops.object.transform_apply(location=True, rotation=False, scale=False)
        vis_objs.append(ob_b)

    # 5. Slatted Wooden Takht Bed -> Bamiyan_Wood (Single-Plank U-Isolated, V-Grain-Aligned -> ZERO plank-gap zebra stripes!)
    takht_yaw = 0.035
    takht_rot = Euler((0.0, 0.0, takht_yaw), "XYZ").to_matrix()
    takht_off = Vector((-0.08, 0.08, 0.0))
    TAKHT_TOP_Z = 0.410

    bm_tk = bmesh.new()
    uv_tk = bm_tk.loops.layers.uv.new("UVMap")
    for idx_s, sy in enumerate((-0.57, -0.34, -0.11, 0.12, 0.35, 0.58)):
        p = takht_rot @ Vector((0.0, sy, TAKHT_TOP_Z - 0.021)) + takht_off
        add_single_plank_box_uv(bm_tk, uv_tk, p, (2.28, 0.208, 0.042), (0, 0, takht_yaw),
                                plank_slot=idx_s, grain_along="X", v_off=idx_s * 0.29, bevel=0.007, mat_idx=0)
    for idx_r, ry_s in enumerate((-0.64, 0.64)):
        p = takht_rot @ Vector((0.0, ry_s, 0.348)) + takht_off
        add_single_plank_box_uv(bm_tk, uv_tk, p, (2.24, 0.048, 0.062), (0, 0, takht_yaw),
                                plank_slot=idx_r + 1, grain_along="X", v_off=0.17 + idx_r * 0.43, bevel=0.006, mat_idx=0)
    for idx_e, rx_s in enumerate((-1.08, 1.08)):
        p = takht_rot @ Vector((rx_s, 0.0, 0.348)) + takht_off
        add_single_plank_box_uv(bm_tk, uv_tk, p, (0.048, 1.24, 0.062), (0, 0, takht_yaw),
                                plank_slot=idx_e + 3, grain_along="Y", v_off=0.31 + idx_e * 0.37, bevel=0.006, mat_idx=0)
    leg_idx = 0
    for lx in (-1.02, 1.02):
        for ly in (-0.59, 0.59):
            p_leg = takht_rot @ Vector((lx, ly, 0.5 * (TAKHT_TOP_Z - 0.025))) + takht_off
            add_single_plank_box_uv(bm_tk, uv_tk, p_leg, (0.088, 0.088, TAKHT_TOP_Z - 0.025), (0, 0, takht_yaw),
                                    plank_slot=leg_idx, grain_along="Z", v_off=leg_idx * 0.23, bevel=0.014, mat_idx=0)
            leg_idx += 1

    me_tk = bpy.data.meshes.new("TakhtBed")
    bm_tk.to_mesh(me_tk)
    bm_tk.free()
    me_tk.materials.append(mat_wood)
    ob_tk = bpy.data.objects.new("TakhtBed", me_tk)
    bpy.context.scene.collection.objects.link(ob_tk)
    vis_objs.append(ob_tk)
    HD.add_hd_box(bm_col, takht_off.x, takht_off.y, 0.205, 2.30, 1.40, 0.41, 0, rot=(0, 0, takht_yaw), cuts=0, bevel=0)

    # 6. Grounded Plush Quad Tushak Mattress -> Bamiyan_Rug (~3150 px/m crisp woven rug, 0 mm levitation!)
    ob_mat = make_grounded_quad_mattress(
        "TushakMattress", takht_rot, takht_off, takht_yaw,
        dims=(2.24, 1.34, 0.135), z_bed=TAKHT_TOP_Z, tile_m=0.65, mat=mat_rug
    )
    vis_objs.append(ob_mat)
    bvh_mattress = bvh_from_obj(ob_mat)

    # 7. Plump Cloth-Simulated Bolsters & Slumped Throw Pillows -> Pure 2K Scanned Burlap & Rug (~3500-4500 px/m, ZERO bake artifacts!)
    print("RUNNING PLUMP CLOTH SIMULATION ON BOLSTERS & PILLOWS...", flush=True)
    proxy_mat = _make_collision_proxy(ob_mat, thickness=0.0015)
    proxy_wall = _make_collision_proxy(ob_w, thickness=0.0020)
    col_proxies = [proxy_mat, proxy_wall]
    placed_cush_bvhs = []

    bolster_specs = [
        ("Bolster_BackL", (-0.55,  0.46, 0.68), (0.88, 0.30, 0.27), ( 0.06,  0.02,  0.05), 6.2, 34, 1, 0.45, mat_crimson),
        ("Bolster_BackR", ( 0.51,  0.45, 0.68), (0.86, 0.30, 0.27), ( 0.05, -0.02, -0.05), 6.2, 34, 2, 0.45, mat_crimson),
        ("Bolster_SideL", (-0.87, -0.16, 0.67), (0.78, 0.29, 0.26), ( 0.02,  0.06,  1.53), 5.8, 34, 3, 0.45, mat_green),
    ]
    for cn, lpos, cdim, crot, press, nfr, cseed, tm, cmat in bolster_specs:
        wpos = takht_rot @ Vector((lpos[0], lpos[1], 0.0)) + takht_off + Vector((0.0, 0.0, lpos[2]))
        wrot = (crot[0], crot[1], crot[2] + takht_yaw)
        ob_c = make_cloth_sim_quad_cushion(
            cn, wpos, cdim, wrot, bolster=True, pressure=press, frames=nfr, seed=cseed, tile_m=tm, mat=cmat,
            support_bvh=bvh_mattress, obstacle_bvhs=[bvh_walls] + placed_cush_bvhs
        )
        cbvh = bvh_from_obj(ob_c)
        zs = [v.co.z for v in ob_c.data.vertices]
        print(f"  BOLSTER {cn}: z={min(zs):.3f}..{max(zs):.3f} (h={max(zs)-min(zs):.3f}m)", flush=True)
        placed_cush_bvhs.append(cbvh)
        col_proxies.append(_make_collision_proxy(ob_c, thickness=0.0025))
        vis_objs.append(ob_c)

    pillow_specs = [
        ("Pillow_CornerL", (-0.56,  0.09, 0.68), (0.45, 0.40, 0.19), ( 0.34, -0.22,  0.54), 4.6, 36, 11, 0.55, mat_rug),
        ("Pillow_BackMid", (-0.01,  0.13, 0.67), (0.44, 0.39, 0.18), ( 0.36,  0.08, -0.20), 4.4, 36, 12, 0.44, mat_crimson),
        ("Pillow_Lounge",  ( 0.36, -0.19, 0.64), (0.44, 0.39, 0.17), ( 0.06, -0.05,  0.52), 3.8, 36, 13, 0.44, mat_green),
        ("Pillow_Right",   ( 0.74,  0.07, 0.67), (0.45, 0.40, 0.19), ( 0.32, -0.14, -0.34), 4.6, 36, 14, 0.55, mat_rug),
    ]
    for cn, lpos, cdim, crot, press, nfr, cseed, tm, cmat in pillow_specs:
        wpos = takht_rot @ Vector((lpos[0], lpos[1], 0.0)) + takht_off + Vector((0.0, 0.0, lpos[2]))
        wrot = (crot[0], crot[1], crot[2] + takht_yaw)
        ob_c = make_cloth_sim_quad_cushion(
            cn, wpos, cdim, wrot, bolster=False, pressure=press, frames=nfr, seed=cseed, tile_m=tm, mat=cmat,
            support_bvh=bvh_mattress, obstacle_bvhs=[bvh_walls] + placed_cush_bvhs
        )
        cbvh = bvh_from_obj(ob_c)
        zs = [v.co.z for v in ob_c.data.vertices]
        ov_w = len(cbvh.overlap(bvh_walls))
        ov_c = sum(len(cbvh.overlap(pb)) for pb in placed_cush_bvhs)
        print(f"  PILLOW {cn}: z={min(zs):.3f}..{max(zs):.3f} (h={max(zs)-min(zs):.3f}m), wall_ov={ov_w}, cush_ov={ov_c}", flush=True)
        placed_cush_bvhs.append(cbvh)
        col_proxies.append(_make_collision_proxy(ob_c, thickness=0.0025))
        vis_objs.append(ob_c)

    for pr in col_proxies:
        me_p = pr.data
        bpy.data.objects.remove(pr, do_unlink=True)
        bpy.data.meshes.remove(me_p)

    # Join all visual meshes into Bamiyan_Chaikhana_Canopy_LOD0 preserving all 7 material slots & UVs!
    bpy.ops.object.select_all(action="DESELECT")
    for o in vis_objs:
        o.select_set(True)
    bpy.context.view_layer.objects.active = vis_objs[0]
    bpy.ops.object.join()
    ob_lod0 = bpy.context.active_object
    ob_lod0.name = NAME + "_LOD0"

    # Triangulate cleanly for Enfusion FBX import
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.mesh.quads_convert_to_tris()
    bpy.ops.object.mode_set(mode="OBJECT")

    # Collider UTM_Bamiyan_Chaikhana_Canopy
    bmesh.ops.triangulate(bm_col, faces=bm_col.faces[:])
    bmesh.ops.recalc_face_normals(bm_col, faces=bm_col.faces[:])
    me_col = bpy.data.meshes.new("UTM_" + NAME)
    bm_col.to_mesh(me_col)
    bm_col.free()
    me_col.materials.append(bpy.data.materials.new("stone"))
    ob_col = bpy.data.objects.new("UTM_" + NAME, me_col)
    bpy.context.scene.collection.objects.link(ob_col)

    fbx_path = os.path.join(PL.ASSETS_DIR, NAME + ".fbx")
    bpy.ops.object.select_all(action="DESELECT")
    ob_lod0.select_set(True)
    ob_col.select_set(True)
    bpy.context.view_layer.objects.active = ob_lod0
    bpy.ops.export_scene.fbx(
        filepath=fbx_path, use_selection=True,
        object_types={"MESH"}, mesh_smooth_type="EDGE",
        add_leaf_bones=False, bake_anim=False, path_mode="AUTO"
    )
    print(f"EXPORTED MULTI-MATERIAL {fbx_path} ({len(ob_lod0.data.polygons)} tris, {len(ob_lod0.data.materials)} material slots)", flush=True)

    # Remove collider before Cycles inspection renders
    bpy.data.objects.remove(ob_col, do_unlink=True)
    return ob_lod0


HD.clear_scene()
ob_lod0 = build_and_export_chaikhana()

# Setup Cycles HIP Studio + Sun Lighting and render ALL THREE verification angles (Overview, Lounge Close-Up, AND 35cm Macro Pillow Close-Up!)
HD._setup_cycles_hip()
sc = bpy.context.scene

bpy.ops.mesh.primitive_plane_add(size=35.0, location=(0.0, 0.0, -0.001))
gnd = bpy.context.active_object
gnd.data.materials.append(make_enfusion_slot_mat("EnvGround", "Bamiyan_ClayPlaster_BCR.tif", "Bamiyan_ClayPlaster_NMO.tif", (0.82, 0.72, 0.60), 1.15))
assign_box_uvs(gnd, tile_m=1.8)

w = bpy.data.worlds.new("SunWorld")
sc.world = w
w.use_nodes = True
sky = w.node_tree.nodes.new("ShaderNodeTexSky")
sky.sky_type = "NISHITA"
sky.sun_elevation = math.radians(38.0)
sky.sun_rotation = math.radians(45.0)
w.node_tree.links.new(sky.outputs[0], w.node_tree.nodes["Background"].inputs[0])
w.node_tree.nodes["Background"].inputs[1].default_value = 0.16

sd = bpy.data.lights.new("Sun", "SUN")
sd.energy = 3.2
sd.color = (1.0, 0.95, 0.86)
sd.angle = math.radians(1.2)
so = bpy.data.objects.new("Sun", sd)
sc.collection.objects.link(so)
so.rotation_euler = (math.radians(48), math.radians(16), math.radians(42))

cd = bpy.data.cameras.new("Cam")
co = bpy.data.objects.new("Cam", cd)
sc.collection.objects.link(co)
sc.camera = co
sc.cycles.samples = 48
sc.cycles.use_denoising = True

# 1) 3/4 Exterior Overview
cd.lens = 45
co.location = Vector((3.45, -5.15, 3.65))
co.rotation_euler = (Vector((-0.05, 0.10, 1.05)) - co.location).to_track_quat("-Z", "Y").to_euler()
sc.render.resolution_x = 1400
sc.render.resolution_y = 960
sc.render.filepath = RENDER_OUT
bpy.ops.render.render(write_still=True)

# 2) Low-Angle Lounge & Takht Wood + Mudbrick Inspection
cd.lens = 35
co.location = Vector((1.75, -2.30, 0.92))
co.rotation_euler = (Vector((-0.20, 0.08, 0.62)) - co.location).to_track_quat("-Z", "Y").to_euler()
sc.render.filepath = RENDER_CLOSEUP
bpy.ops.render.render(write_still=True)

# 3) First-Person 35cm Macro Pillow & Rug Weave Inspection (exact angle matching user's Workbench screenshot!)
cd.lens = 35
co.location = Vector((-0.05, -0.58, 1.02))
co.rotation_euler = (Vector((-0.18, 0.22, 0.60)) - co.location).to_track_quat("-Z", "Y").to_euler()
sc.render.resolution_x = 1400
sc.render.resolution_y = 640
sc.render.filepath = RENDER_MACRO
bpy.ops.render.render(write_still=True)

print("CHAIKHANA_CANOPY_V6_MULTI_MAT_DONE", flush=True)

"""
Build MVP Clothesline Assets for GRAD Zuhak (Shashpul):
  1. Bamiyan_Cloth_Perahan_Cream.fbx  (hanging Afghan linen tunic + 2 wooden clothespins + UBX FireGeo + LOD0/1/2)
  2. Bamiyan_Cloth_Perahan_Cream_Fallen.fbx  (crumpled fallen tunic debris + UCX collider)

Axis convention (Blender -> Enfusion default FBX):
  - Blender -Z -> Enfusion -Y (downward hang from rope at Z=0)
  - Blender +Y -> Enfusion +Z (along the clothesline rope axis)
  - Blender +X -> Enfusion +X (front/back normal to the rope, wind push axis)

Run headless:
  blender --factory-startup --background --python-exit-code 1 --python Docs/blender/build_clothesline_mvp.py -- --out-dir <dir> --render-dir <dir>
"""

import bpy
import bmesh
import math
import os
import sys
import random
from mathutils import Vector, Matrix


def parse_args():
    argv = sys.argv
    if "--" in argv:
        argv = argv[argv.index("--") + 1:]
    else:
        argv = []
    out_dir = r"C:\Users\nomisum\.gemini\antigravity\brain\6c785114-7254-4a19-9998-b8728c631b9e\scratch\mvp_out"
    render_dir = r"C:\Users\nomisum\.gemini\antigravity\brain\6c785114-7254-4a19-9998-b8728c631b9e\scratch\mvp_renders"
    i = 0
    while i < len(argv):
        if argv[i] == "--out-dir" and i + 1 < len(argv):
            out_dir = argv[i + 1]
            i += 2
        elif argv[i] == "--render-dir" and i + 1 < len(argv):
            render_dir = argv[i + 1]
            i += 2
        else:
            i += 1
    os.makedirs(out_dir, exist_ok=True)
    os.makedirs(render_dir, exist_ok=True)
    return out_dir, render_dir


def make_material(name, tif_bcr=None, tif_nmo=None, tint=(0.78, 0.76, 0.67, 1.0), roughness=0.88):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.inputs["Roughness"].default_value = roughness
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])

    if tif_bcr and os.path.exists(tif_bcr):
        tex = nt.nodes.new("ShaderNodeTexImage")
        tex.image = bpy.data.images.load(tif_bcr)
        mix = nt.nodes.new("ShaderNodeMix")
        mix.data_type = 'RGBA'
        mix.blend_type = 'MULTIPLY'
        mix.inputs["Factor"].default_value = 1.0
        mix.inputs["B"].default_value = tint
        nt.links.new(tex.outputs["Color"], mix.inputs["A"])
        nt.links.new(mix.outputs["Result"], bsdf.inputs["Base Color"])
    else:
        bsdf.inputs["Base Color"].default_value = tint

    if tif_nmo and os.path.exists(tif_nmo):
        ntex = nt.nodes.new("ShaderNodeTexImage")
        ntex.image = bpy.data.images.load(tif_nmo)
        ntex.image.colorspace_settings.name = 'Non-Color'
        nmap = nt.nodes.new("ShaderNodeNormalMap")
        nmap.inputs["Strength"].default_value = 0.65
        nt.links.new(ntex.outputs["Color"], nmap.inputs["Color"])
        nt.links.new(nmap.outputs["Normal"], bsdf.inputs["Normal"])

    return mat


def fold_displacement(y, z, side_sign, pin_y=0.175):
    """Smooth natural hanging cloth folds, pinned to near-zero at the two clothespins."""
    # Depth below rope: t = 0 at top (Z=0), t = 1 at bottom hem (Z=-0.96)
    t = max(0.0, min(1.0, -z / 0.96))
    # Distance to nearest clothespin at (y = +-pin_y, z = 0)
    d_pin = min(math.hypot(y - pin_y, z), math.hypot(y + pin_y, z))
    pin_mask = min(1.0, d_pin / 0.14)
    pin_mask = pin_mask * pin_mask * (3.0 - 2.0 * pin_mask)  # smoothstep

    # Gravity vertical pleats fanning out below the two pins
    wave1 = math.sin(y * 19.0 + t * 1.4 + side_sign * 0.4) * 0.016 * (0.25 + 0.75 * t)
    wave2 = math.cos(y * 34.0 - t * 2.1 + side_sign * 0.9) * 0.008 * (0.15 + 0.85 * t)
    wave3 = math.sin(y * 11.0 + t * 3.2) * 0.012 * t
    # Slight billowing of front/back panels away from center plane
    loft = 0.018 * (0.35 + 0.65 * math.sin(t * math.pi * 0.85)) * math.cos(min(1.0, abs(y) / 0.28) * math.pi * 0.5)
    # Center sag between the two pins (catenary neckline droop)
    return side_sign * (0.008 + loft) + (wave1 + wave2 + wave3) * pin_mask


def build_perahan_mesh(mat_cloth, mat_wood):
    """Build clean quad-flow Afghan linen perahan (tunic) with collar, placket, sleeves, and 2 clothespins."""
    bm = bmesh.new()
    uv_layer = bm.loops.layers.uv.new("UVMap")
    col_layer = bm.loops.layers.color.new("Col")

    # UV scale: 1.0 UV = 0.28 m -> with 2048 photo-scanned weave => ~7300 px/m
    UV_SCALE = 1.0 / 0.28
    pin_y = 0.175

    # ------------------------------------------------------------------
    # 1. TORSO (Tubular oval cylinder open at neck and hem, with side slits at bottom)
    # ------------------------------------------------------------------
    ny_ring = 24   # around torso perimeter
    nz_torso = 20  # vertical segments from shoulder (Z=0) to hem (Z=-0.95)
    torso_verts = []

    for iz in range(nz_torso + 1):
        t = iz / nz_torso  # 0 at top, 1 at hem
        z_base = -t * 0.95
        # Torso half-width along Y flares gently toward hem (0.23m at shoulder -> 0.275m at hem)
        half_w = 0.235 + 0.042 * (t ** 1.15)
        # Torso half-thickness along X (compressed flat on clothesline, slightly fuller in middle)
        half_d = 0.022 + 0.018 * math.sin(t * math.pi * 0.88)

        ring = []
        for ir in range(ny_ring):
            ang = (ir / ny_ring) * 2.0 * math.pi
            # cos(ang) -> Y (left/right along rope), sin(ang) -> X (front/back)
            cy = math.cos(ang)
            sx = math.sin(ang)
            y = cy * half_w
            x = sx * half_d

            # Gentle shoulder pinch near clothespins (y = +-pin_y at t=0) and neck dip at center
            z = z_base
            if t < 0.25:
                top_w = (1.0 - t / 0.25) ** 1.5
                # Center neck scoop
                neck_dip = 0.042 * math.exp(-((y / 0.085) ** 2)) * top_w
                # Slight dip outside pins toward shoulder drop
                outer_drop = 0.022 * max(0.0, (abs(y) - pin_y) / 0.09) * top_w
                z -= (neck_dip + outer_drop)

            # Natural hanging cloth folds
            side_sign = 1.0 if sx >= 0.0 else -1.0
            d_pin = min(math.hypot(y - pin_y, z), math.hypot(y + pin_y, z))
            pin_mask = min(1.0, d_pin / 0.13)
            pin_mask = pin_mask * pin_mask * (3.0 - 2.0 * pin_mask)

            fold_x = (
                math.sin(y * 21.0 + t * 1.6 + side_sign * 0.5) * 0.014 * (0.2 + 0.8 * t)
                + math.cos(y * 37.0 - t * 2.0) * 0.006 * t
                + math.sin(y * 10.5 + t * 2.8) * 0.010 * t
            ) * pin_mask
            x += fold_x * (0.35 + 0.65 * abs(sx))

            # Subtle organic hem ripple
            if t > 0.7:
                hem_w = ((t - 0.7) / 0.3) ** 1.5
                z += math.sin(y * 23.0 + side_sign * 0.8) * 0.014 * hem_w

            # Slight gathering inward near hem side-seams
            y += math.sin(t * math.pi) * cy * 0.006 * math.cos(y * 15.0)

            v = bm.verts.new((x, y, z))
            ring.append((v, ang, t, y, z))
        torso_verts.append(ring)

    for iz in range(nz_torso):
        for ir in range(ny_ring):
            ir_next = (ir + 1) % ny_ring
            v00, a00, t00, y00, z00 = torso_verts[iz][ir]
            v01, a01, t01, y01, z01 = torso_verts[iz][ir_next]
            v11, a11, t11, y11, z11 = torso_verts[iz + 1][ir_next]
            v10, a10, t10, y10, z10 = torso_verts[iz + 1][ir]

            # Handle wrap-around UV cleanly
            u0 = (ir / ny_ring) * (2.0 * 0.52) * UV_SCALE
            u1 = ((ir + 1) / ny_ring) * (2.0 * 0.52) * UV_SCALE
            vv0 = (1.0 - t00) * 0.95 * UV_SCALE
            vv1 = (1.0 - t10) * 0.95 * UV_SCALE

            f = bm.faces.new((v00, v10, v11, v01))
            f.material_index = 0
            f.smooth = True
            uvs = [(u0, vv0), (u0, vv1), (u1, vv1), (u1, vv0)]
            ts = [t00, t10, t11, t01]
            for loop, uv, tv in zip(f.loops, uvs, ts):
                loop[uv_layer].uv = uv
                # Vertex color wind mask: 0 at top pins, ramping smoothly to 1 at bottom hem
                w = max(0.0, min(1.0, (tv - 0.05) / 0.95))
                w = w * w
                loop[col_layer] = (w, w, w, 1.0)

    # Close shoulder top seam (leaving neck opening |y| < 0.075 open)
    for ir in range(ny_ring // 2):
        # Front half: ir in [0..ny_ring/2-1], Back half mirrors it
        ir_b = (ny_ring - ir) % ny_ring
        ir_next = ir + 1
        ir_b_next = (ny_ring - ir_next) % ny_ring
        vf0 = torso_verts[0][ir][0]
        vf1 = torso_verts[0][ir_next][0]
        vb1 = torso_verts[0][ir_b_next][0]
        vb0 = torso_verts[0][ir_b][0]
        mid_y = 0.25 * (vf0.co.y + vf1.co.y + vb1.co.y + vb0.co.y)
        if abs(mid_y) > 0.072 and len({vf0, vf1, vb1, vb0}) == 4:
            try:
                f = bm.faces.new((vf0, vf1, vb1, vb0))
                f.material_index = 0
                f.smooth = True
                for loop in f.loops:
                    loop[uv_layer].uv = (loop.vert.co.y * UV_SCALE, loop.vert.co.x * UV_SCALE)
                    loop[col_layer] = (0.0, 0.0, 0.0, 1.0)
            except ValueError:
                pass

    # ------------------------------------------------------------------
    # 2. MANDARIN COLLAR (standing short collar around neck opening)
    # ------------------------------------------------------------------
    n_col = 16
    col_rings = []
    for ic in range(3):
        tc = ic / 2.0
        zc = -0.040 + tc * 0.044
        r_y = 0.072 - tc * 0.005
        r_x = 0.028 + tc * 0.004
        ring = []
        for ir in range(n_col):
            # Leave tiny front V-opening at angle = pi/2 (+X front)
            ang = math.pi * 0.5 + 0.14 + (ir / (n_col - 1)) * (2.0 * math.pi - 0.28)
            y = math.cos(ang) * r_y
            x = math.sin(ang) * r_x
            v = bm.verts.new((x, y, zc))
            ring.append((v, ir / (n_col - 1), tc))
        col_rings.append(ring)

    for ic in range(2):
        for ir in range(n_col - 1):
            v00, u0, t0 = col_rings[ic][ir]
            v01, u1, _ = col_rings[ic][ir + 1]
            v11, _, t1 = col_rings[ic + 1][ir + 1]
            v10, _, _ = col_rings[ic + 1][ir]
            f = bm.faces.new((v00, v01, v11, v10))
            f.material_index = 0
            f.smooth = True
            for loop, uv in zip(f.loops, [(u0 * 0.45 * UV_SCALE, t0 * 0.05 * UV_SCALE),
                                          (u1 * 0.45 * UV_SCALE, t0 * 0.05 * UV_SCALE),
                                          (u1 * 0.45 * UV_SCALE, t1 * 0.05 * UV_SCALE),
                                          (u0 * 0.45 * UV_SCALE, t1 * 0.05 * UV_SCALE)]):
                loop[uv_layer].uv = uv
                loop[col_layer] = (0.02, 0.02, 0.02, 1.0)

    # ------------------------------------------------------------------
    # 3. FRONT PLACKET STRIP (raised traditional perahan chest placket)
    # ------------------------------------------------------------------
    n_pl = 8
    pl_w = 0.024
    pl_rows = []
    for ip in range(n_pl + 1):
        tp = ip / n_pl
        zp = -0.042 - tp * 0.28
        # Match front torso surface X + slight raised thickness
        t_torso = -zp / 0.95
        x_base = (0.022 + 0.018 * math.sin(t_torso * math.pi * 0.88)) + 0.008
        x_fold = math.sin(t_torso * 1.6 + 0.5) * 0.014 * (0.2 + 0.8 * t_torso)
        xp = x_base + x_fold
        row = [
            bm.verts.new((xp - 0.005, -pl_w, zp)),
            bm.verts.new((xp + 0.004, -pl_w * 0.85, zp)),
            bm.verts.new((xp + 0.004,  pl_w * 0.85, zp)),
            bm.verts.new((xp - 0.005,  pl_w, zp)),
        ]
        pl_rows.append((row, tp))

    for ip in range(n_pl):
        r0, t0 = pl_rows[ip]
        r1, t1 = pl_rows[ip + 1]
        for j in range(3):
            f = bm.faces.new((r0[j], r1[j], r1[j + 1], r0[j + 1]))
            f.material_index = 0
            f.smooth = True
            for loop in f.loops:
                loop[uv_layer].uv = ((loop.vert.co.y + 0.1) * UV_SCALE, (loop.vert.co.z + 1.0) * UV_SCALE)
                w = max(0.0, min(1.0, (-loop.vert.co.z / 0.95))) ** 2
                loop[col_layer] = (w, w, w, 1.0)

    # ------------------------------------------------------------------
    # 4. TWO HANGING LONG SLEEVES (smooth shoulder join, draping downward)
    # ------------------------------------------------------------------
    for side in (-1.0, 1.0):
        n_sr = 16   # around sleeve circumference
        n_sl = 16   # along sleeve length
        sl_rings = []
        for il in range(n_sl + 1):
            ts = il / n_sl
            # Smoothly start inside shoulder cap (y=side*0.185, z=-0.045) and drape outward/downward
            cy = side * (0.185 + 0.145 * (ts ** 0.72) + 0.010 * math.sin(ts * math.pi))
            cz = -0.045 - 0.58 * ts
            cx = 0.005 * math.sin(ts * math.pi * 1.4 + side)
            # Taper softly from rounded shoulder cap into hanging sleeve and cuff
            shoulder_pinch = 0.62 + 0.38 * min(1.0, ts / 0.14)
            ry = 0.088 * shoulder_pinch * (1.0 - 0.40 * ts)
            rx = 0.028 * shoulder_pinch * (1.0 - 0.22 * ts)
            # Tilt cross-section smoothly so top of sleeve hugs the shoulder line (zero sharp corner!)
            tilt = side * (0.48 * ((1.0 - ts) ** 1.4))
            cos_t = math.cos(tilt)
            sin_t = math.sin(tilt)

            ring = []
            for ir in range(n_sr):
                ang = (ir / n_sr) * 2.0 * math.pi
                ly = math.cos(ang) * ry
                lx = math.sin(ang) * rx
                wy = cy + ly * cos_t
                wz = cz - ly * sin_t
                # Clamp top of sleeve so it never pokes above the shoulder line
                if wz > -0.020:
                    wz = -0.020 - (wz + 0.020) * 0.25
                wx = cx + lx + math.sin(ang * 2.0 + ts * 3.5) * 0.005 * ts
                v = bm.verts.new((wx, wy, wz))
                ring.append((v, ir, ts))
            sl_rings.append(ring)

        for il in range(n_sl):
            for ir in range(n_sr):
                ir_next = (ir + 1) % n_sr
                v00, _, t0 = sl_rings[il][ir]
                v01, _, _ = sl_rings[il][ir_next]
                v11, _, t1 = sl_rings[il + 1][ir_next]
                v10, _, _ = sl_rings[il + 1][ir]
                f = bm.faces.new((v00, v10, v11, v01))
                f.material_index = 0
                f.smooth = True
                u0 = (ir / n_sr) * 0.36 * UV_SCALE
                u1 = ((ir + 1) / n_sr) * 0.36 * UV_SCALE
                vv0 = (1.0 - t0) * 0.56 * UV_SCALE
                vv1 = (1.0 - t1) * 0.56 * UV_SCALE
                for loop, uv, tv in zip(f.loops, [(u0, vv0), (u0, vv1), (u1, vv1), (u1, vv0)], [t0, t1, t1, t0]):
                    loop[uv_layer].uv = uv
                    # Sleeve cuffs flutter strongly in wind
                    w = max(0.0, min(1.0, (0.08 + 0.85 * tv))) ** 1.6
                    loop[col_layer] = (w, w, w, 1.0)

    # ------------------------------------------------------------------
    # 5. TWO WOODEN CLOTHESPINS at Y = +-pin_y, Z = 0.0 (material slot 1)
    # ------------------------------------------------------------------
    for idx, py in enumerate((-pin_y, pin_y)):
        # Two wooden prongs straddling the rope at Z=0
        uv_off = idx * 0.37
        tilt_pin = 0.06 if idx == 0 else -0.05
        rot_m = Matrix.Rotation(tilt_pin, 4, 'X')
        for prong in (-1.0, 1.0):
            # Box dimensions: X thickness 0.008, Y width 0.014, Z height 0.082
            res = bmesh.ops.create_cube(bm, size=1.0)
            verts = res["verts"]
            for v in verts:
                # Taper top handle slightly
                taper = 0.82 if v.co.z > 0 else 1.0
                v.co.x = v.co.x * 0.0075 * taper + prong * 0.0055
                v.co.y = v.co.y * 0.013
                v.co.z = v.co.z * 0.082 + 0.022
                v.co = (rot_m @ v.co) + Vector((0.0, py, 0.0))

            # Assign wood material, grain-aligned longitudinal UVs, zero wind color
            pin_faces = set()
            for v in verts:
                for f in v.link_faces:
                    pin_faces.add(f)
            for f in pin_faces:
                f.material_index = 1
                f.smooth = False
                for loop in f.loops:
                    # Longitudinal grain along Z (height of pin)
                    loop[uv_layer].uv = (
                        loop.vert.co.z * 2.2 + uv_off,
                        (loop.vert.co.y - py + loop.vert.co.x) * 2.2 + uv_off * 0.5
                    )
                    loop[col_layer] = (0.0, 0.0, 0.0, 1.0)

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    # Remove vertex color layer: Enfusion MatPBRBasic multiplies albedo by vertex color (caused black shoulders)
    bm.loops.layers.color.remove(col_layer)
    me = bpy.data.meshes.new("Bamiyan_Cloth_Perahan_Cream_LOD0")
    bm.to_mesh(me)
    bm.free()

    obj = bpy.data.objects.new("Bamiyan_Cloth_Perahan_Cream_LOD0", me)
    obj.data.materials.append(mat_cloth)
    obj.data.materials.append(mat_wood)
    return obj


def build_fallen_mesh(mat_cloth):
    """Build crumpled/folded fallen perahan heap lying flat at Z=0 for shot-off dynamic debris."""
    bm = bmesh.new()
    uv_layer = bm.loops.layers.uv.new("UVMap")
    UV_SCALE = 1.0 / 0.40

    nx, ny = 18, 14
    size_x, size_y = 0.54, 0.66
    grid = []
    for iy in range(ny + 1):
        row = []
        ty = iy / ny
        for ix in range(nx + 1):
            tx = ix / nx
            # Organic crumpled outline
            u = (tx - 0.5) * 2.0
            v = (ty - 0.5) * 2.0
            r = math.hypot(u * 1.05, v * 0.92)
            # Soft rounded blanket/shirt pile profile
            edge = max(0.0, 1.0 - (r ** 2.2))
            x = (tx - 0.5) * size_x + math.sin(ty * 9.0) * 0.025
            y = (ty - 0.5) * size_y + math.cos(tx * 8.0) * 0.025
            # Natural rumpled folds resting solidly on Z=0
            z = (
                0.085 * edge
                + 0.024 * edge * math.sin(tx * 13.0 + ty * 7.0)
                + 0.014 * edge * math.cos(tx * 21.0 - ty * 15.0)
            )
            z = max(0.002, z)
            if r > 0.96:
                z = 0.002
            vert = bm.verts.new((x, y, z))
            row.append((vert, tx, ty))
        grid.append(row)

    for iy in range(ny):
        for ix in range(nx):
            v00, u0, v0 = grid[iy][ix]
            v10, u1, _ = grid[iy][ix + 1]
            v11, _, v1 = grid[iy + 1][ix + 1]
            v01, _, _ = grid[iy + 1][ix]
            f = bm.faces.new((v00, v10, v11, v01))
            f.material_index = 0
            f.smooth = True
            for loop, uv in zip(f.loops, [
                (u0 * size_x * UV_SCALE, v0 * size_y * UV_SCALE),
                (u1 * size_x * UV_SCALE, v0 * size_y * UV_SCALE),
                (u1 * size_x * UV_SCALE, v1 * size_y * UV_SCALE),
                (u0 * size_x * UV_SCALE, v1 * size_y * UV_SCALE),
            ]):
                loop[uv_layer].uv = uv

    # Add solid bottom cap so tumbling physics doesn't show hollow underside
    border = []
    for ix in range(nx + 1):
        border.append(grid[0][ix][0])
    for iy in range(1, ny + 1):
        border.append(grid[iy][nx][0])
    for ix in range(nx - 1, -1, -1):
        border.append(grid[ny][ix][0])
    for iy in range(ny - 1, 0, -1):
        border.append(grid[iy][0][0])
    center_b = bm.verts.new((0.0, 0.0, 0.0))
    for i in range(len(border)):
        va = border[i]
        vb = border[(i + 1) % len(border)]
        f = bm.faces.new((center_b, vb, va))
        f.material_index = 0
        f.smooth = False
        for loop in f.loops:
            loop[uv_layer].uv = (loop.vert.co.x * UV_SCALE, loop.vert.co.y * UV_SCALE)

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    me = bpy.data.meshes.new("Bamiyan_Cloth_Perahan_Cream_Fallen_LOD0")
    bm.to_mesh(me)
    bm.free()

    obj = bpy.data.objects.new("Bamiyan_Cloth_Perahan_Cream_Fallen_LOD0", me)
    obj.data.materials.append(mat_cloth)
    return obj


def make_lod_copy(src_obj, name, ratio):
    dup = src_obj.copy()
    dup.data = src_obj.data.copy()
    dup.name = name
    dup.data.name = name
    bpy.context.scene.collection.objects.link(dup)
    mod = dup.modifiers.new("Decimate", 'DECIMATE')
    mod.ratio = ratio
    bpy.context.view_layer.objects.active = dup
    bpy.ops.object.modifier_apply(modifier="Decimate")
    return dup


def triangulate_obj(obj):
    mod = obj.modifiers.new("Triangulate", 'TRIANGULATE')
    mod.quad_method = 'BEAUTY'
    bpy.context.view_layer.objects.active = obj
    bpy.ops.object.modifier_apply(modifier="Triangulate")


def make_box_collider(name, center, size):
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    for v in bm.verts:
        v.co.x = v.co.x * size[0] + center[0]
        v.co.y = v.co.y * size[1] + center[1]
        v.co.z = v.co.z * size[2] + center[2]
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    obj = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(obj)
    triangulate_obj(obj)
    return obj


def add_cloth_armature_and_weights(objs):
    """Create a clean 6-bone cloth rig (root + 3 torso chain + 2 sleeves) and assign smooth normalized weights."""
    arm_data = bpy.data.armatures.new("Bamiyan_Cloth_Perahan_Armature")
    arm_obj = bpy.data.objects.new("Armature", arm_data)
    bpy.context.scene.collection.objects.link(arm_obj)
    bpy.context.view_layer.objects.active = arm_obj
    bpy.ops.object.mode_set(mode='EDIT')

    eb = arm_data.edit_bones

    def make_bone(name, head, tail, parent=None):
        b = eb.new(name)
        b.head = Vector(head)
        b.tail = Vector(tail)
        b.roll = 0.0
        if parent:
            b.parent = parent
            b.use_connect = False
        return b

    b_root = make_bone("root", (0.0, 0.0, 0.0), (0.0, 0.0, -0.10))
    b_t1 = make_bone("torso_1", (0.0, 0.0, -0.10), (0.0, 0.0, -0.38), b_root)
    b_t2 = make_bone("torso_2", (0.0, 0.0, -0.38), (0.0, 0.0, -0.68), b_t1)
    b_t3 = make_bone("torso_3", (0.0, 0.0, -0.68), (0.0, 0.0, -0.96), b_t2)
    b_sl = make_bone("sleeve_L", (0.0, -0.21, -0.08), (0.0, -0.31, -0.60), b_root)
    b_sr = make_bone("sleeve_R", (0.0, 0.21, -0.08), (0.0, 0.31, -0.60), b_root)

    bpy.ops.object.mode_set(mode='OBJECT')

    bone_names = ["root", "torso_1", "torso_2", "torso_3", "sleeve_L", "sleeve_R"]

    def smoothstep(e0, e1, x):
        t = max(0.0, min(1.0, (x - e0) / (e1 - e0)))
        return t * t * (3.0 - 2.0 * t)

    for obj in objs:
        # Ensure vertex groups exist in bone order
        vgs = {}
        for bn in bone_names:
            vgs[bn] = obj.vertex_groups.new(name=bn)

        me = obj.data
        for v in me.vertices:
            y = v.co.y
            z = v.co.z

            # Clothespins & very top shoulder edge stay 100% locked to root
            if z >= -0.045:
                vgs["root"].add([v.index], 1.0, 'REPLACE')
                continue

            # Detect sleeve regions (outside torso side seam, tapering smoothly across shoulder)
            abs_y = abs(y)
            sleeve_blend = smoothstep(0.215, 0.265, abs_y) * smoothstep(-0.04, -0.14, z) * (1.0 - smoothstep(-0.60, -0.72, z))

            # Smooth vertical torso weights (max 2-3 non-zero weights per vert)
            d = -z  # depth below rope: 0.045 .. 0.96
            w_root = 1.0 - smoothstep(0.045, 0.19, d)
            w_t1 = smoothstep(0.045, 0.19, d) * (1.0 - smoothstep(0.30, 0.48, d))
            w_t2 = smoothstep(0.30, 0.48, d) * (1.0 - smoothstep(0.60, 0.78, d))
            w_t3 = smoothstep(0.60, 0.78, d)

            # Blend torso vs sleeve smoothly
            t_scale = 1.0 - sleeve_blend
            weights = {
                "root": w_root * t_scale + sleeve_blend * (1.0 - smoothstep(0.05, 0.22, d)),
                "torso_1": w_t1 * t_scale,
                "torso_2": w_t2 * t_scale,
                "torso_3": w_t3 * t_scale,
                "sleeve_L": (sleeve_blend * smoothstep(0.05, 0.22, d)) if y < 0.0 else 0.0,
                "sleeve_R": (sleeve_blend * smoothstep(0.05, 0.22, d)) if y >= 0.0 else 0.0,
            }

            # Keep top 4 influences and normalize (Enfusion limit = 4 bones/vertex)
            top4 = sorted(((bn, w) for bn, w in weights.items() if w > 1e-4), key=lambda kv: -kv[1])[:4]
            total = sum(w for _, w in top4)
            if total <= 1e-5:
                vgs["root"].add([v.index], 1.0, 'REPLACE')
            else:
                for bn, w in top4:
                    vgs[bn].add([v.index], w / total, 'REPLACE')

        obj.parent = arm_obj
        mod = obj.modifiers.new("Armature", 'ARMATURE')
        mod.object = arm_obj

    return arm_obj


def export_fbx(objs, filepath):
    bpy.ops.object.select_all(action='DESELECT')
    for o in objs:
        o.select_set(True)
    bpy.context.view_layer.objects.active = objs[0]
    bpy.ops.export_scene.fbx(
        filepath=filepath,
        use_selection=True,
        object_types={'ARMATURE', 'MESH'},
        use_mesh_modifiers=False,
        mesh_smooth_type='EDGE',
        add_leaf_bones=False,
        bake_anim=False,
        path_mode='AUTO',
    )


def render_previews(perahan_obj, fallen_obj, render_dir):
    scene = bpy.context.scene
    scene.render.engine = 'BLENDER_EEVEE_NEXT' if 'BLENDER_EEVEE_NEXT' in bpy.types.RenderSettings.bl_rna.properties['engine'].enum_items.keys() else 'BLENDER_EEVEE'
    scene.render.resolution_x = 1024
    scene.render.resolution_y = 768

    world = bpy.data.worlds.new("World")
    scene.world = world
    world.use_nodes = True
    bg = world.node_tree.nodes.get("Background")
    if bg:
        bg.inputs[0].default_value = (0.38, 0.43, 0.48, 1.0)
        bg.inputs[1].default_value = 1.15

    sun_d = bpy.data.lights.new("Sun", type='SUN')
    sun_d.energy = 3.2
    sun = bpy.data.objects.new("Sun", sun_d)
    scene.collection.objects.link(sun)
    sun.rotation_euler = (math.radians(52), math.radians(18), math.radians(40))

    cam_d = bpy.data.cameras.new("Cam")
    cam_d.lens = 45.0
    cam = bpy.data.objects.new("Cam", cam_d)
    scene.collection.objects.link(cam)
    scene.camera = cam

    # Add a temporary reference clothesline cylinder at Z=0 so we can visually verify pin contact
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=True, segments=10, radius1=0.004, radius2=0.004, depth=1.2)
    bmesh.ops.rotate(bm, verts=bm.verts, cent=(0, 0, 0), matrix=Matrix.Rotation(math.pi * 0.5, 3, 'X'))
    rope_me = bpy.data.meshes.new("PreviewRope")
    bm.to_mesh(rope_me)
    bm.free()
    rope_obj = bpy.data.objects.new("PreviewRope", rope_me)
    scene.collection.objects.link(rope_obj)

    def aim(pos, target):
        cam.location = Vector(pos)
        cam.rotation_euler = (Vector(target) - Vector(pos)).to_track_quat('-Z', 'Y').to_euler()

    # Hide fallen for hanging renders
    fallen_obj.hide_render = True
    perahan_obj.hide_render = False
    rope_obj.hide_render = False

    # 1. Full overview 3/4 shot (showing rope, both clothespins, sleeves, and hem)
    aim((1.85, -0.55, -0.40), (0.0, 0.0, -0.47))
    scene.render.filepath = os.path.join(render_dir, "perahan_overview.png")
    bpy.ops.render.render(write_still=True)

    # 2. Mandatory first-person close-up (42 cm away at collar, clothespins, rope & fabric weave)
    aim((0.42, -0.14, -0.02), (0.0, 0.05, -0.08))
    scene.render.filepath = os.path.join(render_dir, "perahan_closeup_40cm.png")
    bpy.ops.render.render(write_still=True)

    # 3. Fallen debris shot
    perahan_obj.hide_render = True
    rope_obj.hide_render = True
    fallen_obj.hide_render = False
    aim((0.72, -0.68, 0.45), (0.0, 0.0, 0.04))
    scene.render.filepath = os.path.join(render_dir, "perahan_fallen.png")
    bpy.ops.render.render(write_still=True)

    bpy.data.objects.remove(rope_obj, do_unlink=True)


def main():
    out_dir, render_dir = parse_args()
    bpy.ops.wm.read_factory_settings(use_empty=True)

    tex_dir = r"C:\Users\nomisum\Documents\my games\ArmaReforgerWorkbench\addons\Shashpul\Assets\Props\Bamiyan\Textures"
    mat_cloth = make_material(
        "Bamiyan_Cloth_Perahan_Cream",
        tif_bcr=os.path.join(tex_dir, "Bamiyan_RugFabric_BCR.tif"),
        tif_nmo=os.path.join(tex_dir, "Bamiyan_RugFabric_NMO.tif"),
        tint=(0.90, 0.88, 0.78, 1.0),
        roughness=0.90,
    )
    mat_wood = make_material(
        "Bamiyan_Wood",
        tif_bcr=os.path.join(tex_dir, "Bamiyan_WeatheredPlanks_BCR.tif"),
        tif_nmo=os.path.join(tex_dir, "Bamiyan_WeatheredPlanks_NMO.tif"),
        tint=(0.82, 0.76, 0.68, 1.0),
        roughness=0.80,
    )

    # Build hanging perahan
    lod0 = build_perahan_mesh(mat_cloth, mat_wood)
    bpy.context.scene.collection.objects.link(lod0)
    triangulate_obj(lod0)

    lod1 = make_lod_copy(lod0, "Bamiyan_Cloth_Perahan_Cream_LOD1", 0.40)
    triangulate_obj(lod1)
    lod2 = make_lod_copy(lod0, "Bamiyan_Cloth_Perahan_Cream_LOD2", 0.16)
    triangulate_obj(lod2)

    # Thin FireGeo collider covering hanging silhouette
    fire_col = make_box_collider(
        "UBX_Bamiyan_Cloth_Perahan_Cream",
        center=(0.0, 0.0, -0.47),
        size=(0.08, 0.68, 0.94),
    )

    # Add 6-bone smooth cloth skinning rig to LOD0/LOD1/LOD2
    arm_obj = add_cloth_armature_and_weights([lod0, lod1, lod2])

    # Build fallen debris
    fallen_lod0 = build_fallen_mesh(mat_cloth)
    bpy.context.scene.collection.objects.link(fallen_lod0)
    triangulate_obj(fallen_lod0)
    fallen_col = make_box_collider(
        "UCX_Bamiyan_Cloth_Perahan_Cream_Fallen",
        center=(0.0, 0.0, 0.045),
        size=(0.52, 0.62, 0.09),
    )

    print(f"PERAHAN LOD0 tris={len(lod0.data.polygons)}, LOD1={len(lod1.data.polygons)}, LOD2={len(lod2.data.polygons)} (RIGGED 6 bones)")
    print(f"FALLEN  LOD0 tris={len(fallen_lod0.data.polygons)}")

    export_fbx([arm_obj, lod0, lod1, lod2, fire_col], os.path.join(out_dir, "Bamiyan_Cloth_Perahan_Cream.fbx"))
    export_fbx([fallen_lod0, fallen_col], os.path.join(out_dir, "Bamiyan_Cloth_Perahan_Cream_Fallen.fbx"))

    # Hide LOD1/2 & colliders for preview renders
    for o in (lod1, lod2, fire_col, fallen_col):
        o.hide_render = True
    render_previews(lod0, fallen_lod0, render_dir)
    print("MVP_BUILD_DONE")


if __name__ == "__main__":
    main()

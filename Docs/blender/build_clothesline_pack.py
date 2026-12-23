"""
Build the remaining 5 ethnic Afghan/Central Asian clothesline garments for GRAD Zuhak (Shashpul),
inspired by the reference model:
  1. Bamiyan_Cloth_Shawl_Brown   - Heavy draped brown wool patu shawl (4 bones, 2 pins)
  2. Bamiyan_Cloth_Dress_Kuchi   - Crimson/indigo flared Afghan Kuchi dress with 3/4 sleeves (6 bones, 2 pins)
  3. Bamiyan_Cloth_Rug_Red       - Deep red folded geometric woven shawl/kilim (4 bones, 2 pins)
  4. Bamiyan_Cloth_Dupatta_Blue  - Indigo/slate lightweight draped dupatta scarf (4 bones, 1 pin)
  5. Bamiyan_Cloth_Shawl_Striped - Narrow ochre/olive woven wool scarf (4 bones, 1 pin)

Axis convention (Blender -> Enfusion default FBX):
  - Blender -Z -> Enfusion -Y (downward hang from rope at Z=0)
  - Blender +Y -> Enfusion +Z (along the clothesline rope axis)
  - Blender +X -> Enfusion +X (front/back normal to the rope, wind push axis)
"""

import bpy
import bmesh
import math
import os
import sys
from mathutils import Vector, Matrix


OUT_DIR = r"C:\Users\nomisum\.gemini\antigravity\brain\6c785114-7254-4a19-9998-b8728c631b9e\scratch\pack_out"
RENDER_DIR = r"C:\Users\nomisum\.gemini\antigravity\brain\6c785114-7254-4a19-9998-b8728c631b9e\scratch\pack_renders"
TEX_DIR = r"C:\Users\nomisum\Documents\my games\ArmaReforgerWorkbench\addons\Shashpul\Assets\Props\Bamiyan\Textures"


def make_material(name, tif_bcr, tif_nmo, tint, roughness=0.88):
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
        tex.image = bpy.data.images.load(tif_bcr, check_existing=True)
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
        ntex.image = bpy.data.images.load(tif_nmo, check_existing=True)
        ntex.image.colorspace_settings.name = 'Non-Color'
        nmap = nt.nodes.new("ShaderNodeNormalMap")
        nmap.inputs["Strength"].default_value = 0.65
        nt.links.new(ntex.outputs["Color"], nmap.inputs["Color"])
        nt.links.new(nmap.outputs["Normal"], bsdf.inputs["Normal"])
    return mat


def add_clothespins(bm, uv_layer, pin_ys):
    """Add wooden clothespins (material slot 1) straddling the rope at Z=0."""
    for idx, py in enumerate(pin_ys):
        uv_off = idx * 0.37
        tilt_pin = 0.05 if (idx % 2 == 0) else -0.05
        rot_m = Matrix.Rotation(tilt_pin, 4, 'X')
        for prong in (-1.0, 1.0):
            res = bmesh.ops.create_cube(bm, size=1.0)
            verts = res["verts"]
            for v in verts:
                taper = 0.82 if v.co.z > 0 else 1.0
                v.co.x = v.co.x * 0.0075 * taper + prong * 0.0055
                v.co.y = v.co.y * 0.013
                v.co.z = v.co.z * 0.082 + 0.022
                v.co = (rot_m @ v.co) + Vector((0.0, py, 0.0))

            pin_faces = set()
            for v in verts:
                for f in v.link_faces:
                    pin_faces.add(f)
            for f in pin_faces:
                f.material_index = 1
                f.smooth = False
                for loop in f.loops:
                    loop[uv_layer].uv = (
                        loop.vert.co.z * 2.2 + uv_off,
                        (loop.vert.co.y - py + loop.vert.co.x) * 2.2 + uv_off * 0.5
                    )


def build_draped_shawl(name, mat_cloth, mat_wood, width, height, pin_ys,
                       fold_freq=22.0, fold_amp=0.024, asym_hem=0.06, uv_tile_m=0.30,
                       gather_top=False, fringe_depth=0.045):
    """Build a folded/draped shawl, rug, dupatta, or narrow scarf hanging over the rope."""
    bm = bmesh.new()
    uv_layer = bm.loops.layers.uv.new("UVMap")
    UV_SCALE = 1.0 / uv_tile_m

    ny = 24
    nz = 22
    # Front and back draped sheets folded over the rope at Z=0
    for side_idx, side_sign in enumerate((1.0, -1.0)):
        grid = []
        back_len_scale = 0.94 if side_sign < 0 else 1.0
        for iz in range(nz + 1):
            t = iz / nz
            z_base = -t * height * back_len_scale
            # Width profile: either gathered tightly at a single pin (dupatta) or full folded rectangle
            if gather_top:
                w_scale = 0.28 + 0.72 * (t ** 0.55)
            else:
                w_scale = 0.96 + 0.06 * math.sin(t * math.pi * 0.7)
            row = []
            for iy in range(ny + 1):
                u = iy / ny  # 0..1 across width
                y_norm = (u - 0.5) * 2.0  # -1..1
                y = y_norm * (width * 0.5) * w_scale

                # Distance to nearest clothespin for pinch
                d_pin = min(math.hypot(y - py, z_base) for py in pin_ys)
                pin_mask = min(1.0, d_pin / 0.12)
                pin_mask = pin_mask * pin_mask * (3.0 - 2.0 * pin_mask)

                # Deep vertical cloth pleats
                pleat = (
                    math.sin(y * fold_freq + side_sign * 0.6 + t * 1.1) * fold_amp * (0.25 + 0.75 * t)
                    + math.cos(y * (fold_freq * 1.65) - t * 1.5) * (fold_amp * 0.42) * t
                ) * pin_mask
                # Rope wrap thickness at top (Z=0) separating front & back layers
                layer_sep = side_sign * (0.008 + 0.012 * math.sin(t * math.pi * 0.85))
                x = layer_sep + pleat

                # Asymmetric diagonal / scalloped bottom hem (like draped shawl / dupatta)
                z = z_base
                if t > 0.55:
                    hw = ((t - 0.55) / 0.45) ** 1.4
                    if gather_top:
                        # Pointed diamond drape tip at center for dupatta scarf
                        z -= asym_hem * (1.0 - abs(y_norm)) * hw
                    else:
                        z -= asym_hem * (0.5 + 0.5 * y_norm) * hw
                    # Subtle fringe / scalloped hem notches
                    if fringe_depth > 0.0 and iz == nz:
                        z -= fringe_depth * (0.5 + 0.5 * math.sin(iy * 2.3 + side_idx))

                v = bm.verts.new((x, y, z))
                row.append((v, u, t))
            grid.append(row)

        for iz in range(nz):
            for iy in range(ny):
                v00, u0, t0 = grid[iz][iy]
                v01, u1, _ = grid[iz][iy + 1]
                v11, _, t1 = grid[iz + 1][iy + 1]
                v10, _, _ = grid[iz + 1][iy]
                verts_f = (v00, v10, v11, v01) if side_sign > 0 else (v00, v01, v11, v10)
                f = bm.faces.new(verts_f)
                f.material_index = 0
                f.smooth = True
                uvs = [
                    (u0 * width * UV_SCALE, (1.0 - t0) * height * UV_SCALE),
                    (u0 * width * UV_SCALE, (1.0 - t1) * height * UV_SCALE),
                    (u1 * width * UV_SCALE, (1.0 - t1) * height * UV_SCALE),
                    (u1 * width * UV_SCALE, (1.0 - t0) * height * UV_SCALE),
                ] if side_sign > 0 else [
                    (u0 * width * UV_SCALE, (1.0 - t0) * height * UV_SCALE),
                    (u1 * width * UV_SCALE, (1.0 - t0) * height * UV_SCALE),
                    (u1 * width * UV_SCALE, (1.0 - t1) * height * UV_SCALE),
                    (u0 * width * UV_SCALE, (1.0 - t1) * height * UV_SCALE),
                ]
                for loop, uv in zip(f.loops, uvs):
                    loop[uv_layer].uv = uv

        # Store top edge to bridge fold over the rope
        if side_idx == 0:
            front_top = [grid[0][iy][0] for iy in range(ny + 1)]
        else:
            back_top = [grid[0][iy][0] for iy in range(ny + 1)]

    # Bridge top fold cleanly over the rope at Z=0
    for iy in range(ny):
        try:
            f = bm.faces.new((front_top[iy], front_top[iy + 1], back_top[iy + 1], back_top[iy]))
            f.material_index = 0
            f.smooth = True
            for loop in f.loops:
                loop[uv_layer].uv = (loop.vert.co.y * UV_SCALE, loop.vert.co.x * UV_SCALE)
        except ValueError:
            pass

    add_clothespins(bm, uv_layer, pin_ys)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    me = bpy.data.meshes.new(f"{name}_LOD0")
    bm.to_mesh(me)
    bm.free()

    obj = bpy.data.objects.new(f"{name}_LOD0", me)
    obj.data.materials.append(mat_cloth)
    obj.data.materials.append(mat_wood)
    return obj


def build_kuchi_dress(name, mat_cloth, mat_wood):
    """Build traditional Afghan Kuchi dress: fitted bodice, waist gather, wide pleated skirt, 3/4 flared sleeves."""
    bm = bmesh.new()
    uv_layer = bm.loops.layers.uv.new("UVMap")
    UV_SCALE = 1.0 / 0.28
    pin_ys = (-0.16, 0.16)

    ny_ring = 28
    nz = 22
    rings = []
    for iz in range(nz + 1):
        t = iz / nz
        z_base = -t * 0.94
        # Hourglass Kuchi silhouette: shoulders 0.21m -> cinched waist at t=0.35 (0.175m) -> wide pleated skirt (0.35m)
        if t < 0.35:
            tw = t / 0.35
            half_w = 0.215 - 0.040 * math.sin(tw * math.pi * 0.65)
            half_d = 0.024 + 0.012 * math.sin(tw * math.pi)
        else:
            ts = (t - 0.35) / 0.65
            half_w = 0.180 + 0.165 * (ts ** 0.85)
            half_d = 0.028 + 0.030 * (ts ** 0.9)

        ring = []
        for ir in range(ny_ring):
            ang = (ir / ny_ring) * 2.0 * math.pi
            cy = math.cos(ang)
            sx = math.sin(ang)
            y = cy * half_w
            x = sx * half_d

            z = z_base
            if t < 0.22:
                top_w = (1.0 - t / 0.22) ** 1.5
                z -= 0.048 * math.exp(-((y / 0.085) ** 2)) * top_w

            # Rich skirt pleats below waist (t > 0.30)
            if t > 0.28:
                pw = min(1.0, (t - 0.28) / 0.30)
                pleat = math.sin(ang * 7.0 + t * 1.2) * 0.018 * pw
                x += pleat * (0.4 + 0.6 * abs(sx))
                y += math.cos(ang * 7.0) * 0.008 * pw
                if t > 0.72:
                    z += math.sin(ang * 7.0) * 0.016 * ((t - 0.72) / 0.28)

            v = bm.verts.new((x, y, z))
            ring.append((v, t))
        rings.append(ring)

    for iz in range(nz):
        for ir in range(ny_ring):
            ir_n = (ir + 1) % ny_ring
            v00, t0 = rings[iz][ir]
            v01, _ = rings[iz][ir_n]
            v11, t1 = rings[iz + 1][ir_n]
            v10, _ = rings[iz + 1][ir]
            f = bm.faces.new((v00, v10, v11, v01))
            f.material_index = 0
            f.smooth = True
            u0 = (ir / ny_ring) * 1.15 * UV_SCALE
            u1 = ((ir + 1) / ny_ring) * 1.15 * UV_SCALE
            vv0 = (1.0 - t0) * 0.94 * UV_SCALE
            vv1 = (1.0 - t1) * 0.94 * UV_SCALE
            for loop, uv in zip(f.loops, [(u0, vv0), (u0, vv1), (u1, vv1), (u1, vv0)]):
                loop[uv_layer].uv = uv

    # Close shoulder top seam outside neckline
    for ir in range(ny_ring // 2):
        ir_b = (ny_ring - ir) % ny_ring
        ir_n = ir + 1
        ir_bn = (ny_ring - ir_n) % ny_ring
        vf0, vf1 = rings[0][ir][0], rings[0][ir_n][0]
        vb1, vb0 = rings[0][ir_bn][0], rings[0][ir_b][0]
        mid_y = 0.25 * (vf0.co.y + vf1.co.y + vb1.co.y + vb0.co.y)
        if abs(mid_y) > 0.070 and len({vf0, vf1, vb1, vb0}) == 4:
            try:
                f = bm.faces.new((vf0, vf1, vb1, vb0))
                f.material_index = 0
                f.smooth = True
                for loop in f.loops:
                    loop[uv_layer].uv = (loop.vert.co.y * UV_SCALE, loop.vert.co.x * UV_SCALE)
            except ValueError:
                pass

    # 3/4 flared Kuchi sleeves
    for side in (-1.0, 1.0):
        n_sr = 14
        n_sl = 12
        sl_rings = []
        for il in range(n_sl + 1):
            ts = il / n_sl
            cy = side * (0.175 + 0.165 * (ts ** 0.78))
            cz = -0.050 - 0.44 * ts
            cx = 0.004 * math.sin(ts * math.pi * 1.3 + side)
            # Bell-flared 3/4 cuff
            flare = 1.0 + 0.35 * (ts ** 2.0)
            shoulder_pinch = 0.65 + 0.35 * min(1.0, ts / 0.15)
            ry = 0.072 * shoulder_pinch * flare
            rx = 0.026 * shoulder_pinch * flare
            tilt = side * (0.45 * ((1.0 - ts) ** 1.3))
            ct, st = math.cos(tilt), math.sin(tilt)
            ring = []
            for ir in range(n_sr):
                ang = (ir / n_sr) * 2.0 * math.pi
                ly = math.cos(ang) * ry
                lx = math.sin(ang) * rx
                wy = cy + ly * ct
                wz = cz - ly * st
                if wz > -0.020:
                    wz = -0.020 - (wz + 0.020) * 0.25
                wx = cx + lx
                ring.append((bm.verts.new((wx, wy, wz)), ts))
            sl_rings.append(ring)

        for il in range(n_sl):
            for ir in range(n_sr):
                ir_n = (ir + 1) % n_sr
                v00, t0 = sl_rings[il][ir]
                v01, _ = sl_rings[il][ir_n]
                v11, t1 = sl_rings[il + 1][ir_n]
                v10, _ = sl_rings[il + 1][ir]
                f = bm.faces.new((v00, v10, v11, v01))
                f.material_index = 0
                f.smooth = True
                u0 = (ir / n_sr) * 0.34 * UV_SCALE
                u1 = ((ir + 1) / n_sr) * 0.34 * UV_SCALE
                vv0 = (1.0 - t0) * 0.46 * UV_SCALE
                vv1 = (1.0 - t1) * 0.46 * UV_SCALE
                for loop, uv in zip(f.loops, [(u0, vv0), (u0, vv1), (u1, vv1), (u1, vv0)]):
                    loop[uv_layer].uv = uv

    add_clothespins(bm, uv_layer, pin_ys)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    me = bpy.data.meshes.new(f"{name}_LOD0")
    bm.to_mesh(me)
    bm.free()

    obj = bpy.data.objects.new(f"{name}_LOD0", me)
    obj.data.materials.append(mat_cloth)
    obj.data.materials.append(mat_wood)
    return obj


def smoothstep(e0, e1, x):
    t = max(0.0, min(1.0, (x - e0) / (e1 - e0)))
    return t * t * (3.0 - 2.0 * t)


def rig_garment(objs, name, height, has_sleeves=False):
    arm_data = bpy.data.armatures.new(f"{name}_Armature")
    arm_obj = bpy.data.objects.new("Armature", arm_data)
    bpy.context.scene.collection.objects.link(arm_obj)
    bpy.context.view_layer.objects.active = arm_obj
    bpy.ops.object.mode_set(mode='EDIT')
    eb = arm_data.edit_bones

    def make_bone(bname, head, tail, parent=None):
        b = eb.new(bname)
        b.head = Vector(head)
        b.tail = Vector(tail)
        b.roll = 0.0
        if parent:
            b.parent = parent
            b.use_connect = False
        return b

    z1 = -height * 0.11
    z2 = -height * 0.40
    z3 = -height * 0.70
    z4 = -height * 1.00

    b_root = make_bone("root", (0, 0, 0), (0, 0, z1))
    b_t1 = make_bone("torso_1", (0, 0, z1), (0, 0, z2), b_root)
    b_t2 = make_bone("torso_2", (0, 0, z2), (0, 0, z3), b_t1)
    b_t3 = make_bone("torso_3", (0, 0, z3), (0, 0, z4), b_t2)

    bone_names = ["root", "torso_1", "torso_2", "torso_3"]
    if has_sleeves:
        make_bone("sleeve_L", (0, -0.19, -0.07), (0, -0.32, -0.48), b_root)
        make_bone("sleeve_R", (0,  0.19, -0.07), (0,  0.32, -0.48), b_root)
        bone_names.extend(["sleeve_L", "sleeve_R"])

    bpy.ops.object.mode_set(mode='OBJECT')

    for obj in objs:
        vgs = {bn: obj.vertex_groups.new(name=bn) for bn in bone_names}
        for v in obj.data.vertices:
            y, z = v.co.y, v.co.z
            if z >= -0.045:
                vgs["root"].add([v.index], 1.0, 'REPLACE')
                continue

            d = -z
            t = d / height
            w_root = 1.0 - smoothstep(0.05, 0.20, t)
            w_t1 = smoothstep(0.05, 0.20, t) * (1.0 - smoothstep(0.32, 0.50, t))
            w_t2 = smoothstep(0.32, 0.50, t) * (1.0 - smoothstep(0.62, 0.80, t))
            w_t3 = smoothstep(0.62, 0.80, t)

            if has_sleeves:
                sb = smoothstep(0.20, 0.255, abs(y)) * smoothstep(-0.04, -0.13, z) * (1.0 - smoothstep(-0.48, -0.58, z))
                ts = 1.0 - sb
                weights = {
                    "root": w_root * ts + sb * (1.0 - smoothstep(0.05, 0.22, t)),
                    "torso_1": w_t1 * ts,
                    "torso_2": w_t2 * ts,
                    "torso_3": w_t3 * ts,
                    "sleeve_L": (sb * smoothstep(0.05, 0.22, t)) if y < 0 else 0.0,
                    "sleeve_R": (sb * smoothstep(0.05, 0.22, t)) if y >= 0 else 0.0,
                }
            else:
                weights = {"root": w_root, "torso_1": w_t1, "torso_2": w_t2, "torso_3": w_t3}

            top4 = sorted(((bn, w) for bn, w in weights.items() if w > 1e-4), key=lambda kv: -kv[1])[:4]
            tot = sum(w for _, w in top4)
            if tot <= 1e-5:
                vgs["root"].add([v.index], 1.0, 'REPLACE')
            else:
                for bn, w in top4:
                    vgs[bn].add([v.index], w / tot, 'REPLACE')

        obj.parent = arm_obj
        mod = obj.modifiers.new("Armature", 'ARMATURE')
        mod.object = arm_obj

    return arm_obj


def triangulate_obj(obj):
    mod = obj.modifiers.new("Triangulate", 'TRIANGULATE')
    mod.quad_method = 'BEAUTY'
    bpy.context.view_layer.objects.active = obj
    bpy.ops.object.modifier_apply(modifier="Triangulate")


def make_lod(src, name, ratio):
    dup = src.copy()
    dup.data = src.data.copy()
    dup.name = name
    dup.data.name = name
    bpy.context.scene.collection.objects.link(dup)
    mod = dup.modifiers.new("Decimate", 'DECIMATE')
    mod.ratio = ratio
    bpy.context.view_layer.objects.active = dup
    bpy.ops.object.modifier_apply(modifier="Decimate")
    triangulate_obj(dup)
    return dup


def make_box(name, center, size):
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


def export_fbx(objs, path):
    bpy.ops.object.select_all(action='DESELECT')
    for o in objs:
        o.select_set(True)
    bpy.context.view_layer.objects.active = objs[0]
    bpy.ops.export_scene.fbx(
        filepath=path,
        use_selection=True,
        object_types={'ARMATURE', 'MESH'},
        use_mesh_modifiers=False,
        mesh_smooth_type='EDGE',
        add_leaf_bones=False,
        bake_anim=False,
        path_mode='AUTO',
    )


def build_and_export_one(spec, mat_wood):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    name = spec["name"]
    mat_cloth = make_material(
        name,
        os.path.join(TEX_DIR, spec["bcr"]),
        os.path.join(TEX_DIR, spec["nmo"]),
        spec["tint"],
        roughness=spec.get("rough", 0.90),
    )
    mat_w = make_material(
        "Bamiyan_Wood",
        os.path.join(TEX_DIR, "Bamiyan_WeatheredPlanks_BCR.tif"),
        os.path.join(TEX_DIR, "Bamiyan_WeatheredPlanks_NMO.tif"),
        (0.82, 0.76, 0.68, 1.0),
        roughness=0.80,
    )

    if spec["kind"] == "dress":
        lod0 = build_kuchi_dress(name, mat_cloth, mat_w)
    else:
        lod0 = build_draped_shawl(
            name, mat_cloth, mat_w,
            width=spec["w"], height=spec["h"], pin_ys=spec["pins"],
            fold_freq=spec["ffreq"], fold_amp=spec["famp"],
            asym_hem=spec["asym"], uv_tile_m=spec["uv_m"],
            gather_top=spec.get("gather", False),
            fringe_depth=spec.get("fringe", 0.04),
        )
    bpy.context.scene.collection.objects.link(lod0)
    triangulate_obj(lod0)

    lod1 = make_lod(lod0, f"{name}_LOD1", 0.42)
    lod2 = make_lod(lod0, f"{name}_LOD2", 0.18)

    col_w = spec["col_w"]
    col_h = spec["h"]
    fire_col = make_box(f"UBX_{name}", center=(0.0, 0.0, -col_h * 0.5), size=(0.09, col_w, col_h))
    arm = rig_garment([lod0, lod1, lod2], name, col_h, has_sleeves=(spec["kind"] == "dress"))

    out_fbx = os.path.join(OUT_DIR, f"{name}.fbx")
    export_fbx([arm, lod0, lod1, lod2, fire_col], out_fbx)
    print(f"BUILT {name}: LOD0={len(lod0.data.polygons)} LOD1={len(lod1.data.polygons)} LOD2={len(lod2.data.polygons)}")


def render_lineup(specs):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.render.engine = 'BLENDER_EEVEE_NEXT' if 'BLENDER_EEVEE_NEXT' in bpy.types.RenderSettings.bl_rna.properties['engine'].enum_items.keys() else 'BLENDER_EEVEE'
    scene.render.resolution_x = 1400
    scene.render.resolution_y = 768

    world = bpy.data.worlds.new("World")
    scene.world = world
    world.use_nodes = True
    bg = world.node_tree.nodes.get("Background")
    if bg:
        bg.inputs[0].default_value = (0.38, 0.44, 0.50, 1.0)
        bg.inputs[1].default_value = 1.2

    sun_d = bpy.data.lights.new("Sun", type='SUN')
    sun_d.energy = 3.2
    sun = bpy.data.objects.new("Sun", sun_d)
    scene.collection.objects.link(sun)
    sun.rotation_euler = (math.radians(52), math.radians(18), math.radians(38))

    cam_d = bpy.data.cameras.new("Cam")
    cam_d.lens = 45.0
    cam = bpy.data.objects.new("Cam", cam_d)
    scene.collection.objects.link(cam)
    scene.camera = cam

    # Reference rope bar
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=True, segments=10, radius1=0.005, radius2=0.005, depth=4.4)
    bmesh.ops.rotate(bm, verts=bm.verts, cent=(0, 0, 0), matrix=Matrix.Rotation(math.pi * 0.5, 3, 'X'))
    rme = bpy.data.meshes.new("Rope")
    bm.to_mesh(rme)
    bm.free()
    robj = bpy.data.objects.new("Rope", rme)
    scene.collection.objects.link(robj)

    mat_w = make_material(
        "Bamiyan_Wood",
        os.path.join(TEX_DIR, "Bamiyan_WeatheredPlanks_BCR.tif"),
        os.path.join(TEX_DIR, "Bamiyan_WeatheredPlanks_NMO.tif"),
        (0.82, 0.76, 0.68, 1.0),
        roughness=0.80,
    )

    # Place all 5 new garments along Y for a lineup overview + close-up on Dress_Kuchi & Shawl_Brown
    y_cursor = -1.55
    for spec in specs:
        mat_cloth = make_material(
            spec["name"],
            os.path.join(TEX_DIR, spec["bcr"]),
            os.path.join(TEX_DIR, spec["nmo"]),
            spec["tint"],
            roughness=spec.get("rough", 0.90),
        )
        if spec["kind"] == "dress":
            o = build_kuchi_dress(spec["name"], mat_cloth, mat_w)
        else:
            o = build_draped_shawl(
                spec["name"], mat_cloth, mat_w,
                width=spec["w"], height=spec["h"], pin_ys=spec["pins"],
                fold_freq=spec["ffreq"], fold_amp=spec["famp"],
                asym_hem=spec["asym"], uv_tile_m=spec["uv_m"],
                gather_top=spec.get("gather", False),
                fringe_depth=spec.get("fringe", 0.04),
            )
        bpy.context.scene.collection.objects.link(o)
        o.location = (0.0, y_cursor, 0.0)
        y_cursor += 0.76

    def aim(pos, target):
        cam.location = Vector(pos)
        cam.rotation_euler = (Vector(target) - Vector(pos)).to_track_quat('-Z', 'Y').to_euler()

    # 1. Full 5-garment lineup overview
    aim((4.2, -0.05, -0.35), (0.0, -0.05, -0.48))
    scene.render.filepath = os.path.join(RENDER_DIR, "pack_lineup.png")
    bpy.ops.render.render(write_still=True)

    # 2. First-person close-up (45 cm away on Kuchi dress + Brown shawl)
    aim((0.48, -0.82, -0.15), (0.0, -0.80, -0.22))
    scene.render.filepath = os.path.join(RENDER_DIR, "pack_closeup_45cm.png")
    bpy.ops.render.render(write_still=True)


def main():
    os.makedirs(OUT_DIR, exist_ok=True)
    os.makedirs(RENDER_DIR, exist_ok=True)

    specs = [
        dict(
            name="Bamiyan_Cloth_Shawl_Brown", kind="shawl",
            bcr="Bamiyan_Burlap_BCR.tif", nmo="Bamiyan_Burlap_NMO.tif",
            tint=(0.76, 0.62, 0.46, 1.0), rough=0.92,
            w=0.58, h=0.96, col_w=0.58, pins=(-0.19, 0.19),
            ffreq=22.0, famp=0.026, asym=0.08, uv_m=0.22, fringe=0.045,
        ),
        dict(
            name="Bamiyan_Cloth_Dress_Kuchi", kind="dress",
            bcr="Bamiyan_RugFabric_BCR.tif", nmo="Bamiyan_RugFabric_NMO.tif",
            tint=(0.78, 0.22, 0.18, 1.0), rough=0.88,
            w=0.72, h=0.94, col_w=0.68, pins=(-0.16, 0.16),
        ),
        dict(
            name="Bamiyan_Cloth_Rug_Red", kind="shawl",
            bcr="Bamiyan_RugFabric_BCR.tif", nmo="Bamiyan_RugFabric_NMO.tif",
            tint=(0.68, 0.19, 0.17, 1.0), rough=0.92,
            w=0.56, h=0.92, col_w=0.56, pins=(-0.18, 0.18),
            ffreq=16.0, famp=0.018, asym=0.02, uv_m=0.34, fringe=0.040,
        ),
        dict(
            name="Bamiyan_Cloth_Dupatta_Blue", kind="shawl",
            bcr="Bamiyan_RugFabric_BCR.tif", nmo="Bamiyan_RugFabric_NMO.tif",
            tint=(0.24, 0.42, 0.58, 1.0), rough=0.84,
            w=0.42, h=0.98, col_w=0.40, pins=(0.0,),
            ffreq=30.0, famp=0.032, asym=0.14, uv_m=0.26, gather=True, fringe=0.0,
        ),
        dict(
            name="Bamiyan_Cloth_Shawl_Striped", kind="shawl",
            bcr="Bamiyan_RugFabric_BCR.tif", nmo="Bamiyan_RugFabric_NMO.tif",
            tint=(0.56, 0.50, 0.38, 1.0), rough=0.90,
            w=0.34, h=0.78, col_w=0.34, pins=(0.0,),
            ffreq=24.0, famp=0.020, asym=0.03, uv_m=0.24, fringe=0.035,
        ),
    ]

    for s in specs:
        build_and_export_one(s, None)

    render_lineup(specs)
    print("PACK_BUILD_DONE")


if __name__ == "__main__":
    main()

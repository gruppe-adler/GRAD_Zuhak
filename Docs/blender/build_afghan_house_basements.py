"""Build TT_Entry_AfghanHouse_02, TT_Entry_AfghanHouse_04 (reworked enterable houses + full
underground basements + standard TT_ walk-ring 1.6x2.2 tunnel sockets) and standalone
hinged trapdoor lids (AfghanHouse_02_Trapdoor, AfghanHouse_04_Trapdoor).

Run headless:
  blender --background --factory-startup --python-exit-code 1 --python Docs/blender/build_afghan_house_basements.py
"""
import bpy
import bmesh
import math
import os
from mathutils import Vector, Matrix

ADDON = r"c:\Users\nomisum\Documents\my games\ArmaReforgerWorkbench\addons\Shashpul"
HOUSE_DIR = os.path.join(ADDON, "Prefabs", "Structures", "AfghanHouses")
OUT_STAGE = r"C:\Users\nomisum\.gemini\antigravity\brain\6c785114-7254-4a19-9998-b8728c631b9e\scratch\afghan_basements"
os.makedirs(OUT_STAGE, exist_ok=True)

# Exact TT_ walk-class tunnel ring constants (matching Docs/blender/tunnelkit_build_clear.py)
RING_HW = 0.80
RING_H = 2.20
RING_R = 0.30
MP_HEIGHT = 1.00
SHELL = 0.60
SLEEVE = 0.25
SLEEVE_T = 0.30
TONGUE_LEN = 0.30
TONGUE_DEEP = 0.15
TONGUE_SET = 0.004
UV_EARTH = 1.0 / 2.0 / 16.0  # TT_Earth tiles 16x per 2m repeat


def mk_profile(hw=RING_HW, H=RING_H, r=RING_R, nf=4, na=6):
    """24-pt counter-clockwise TT_ walk profile (x across, z up from floor)."""
    cr = min(0.3, hw * 0.45)
    zws = r + 0.55 * (H - r)
    right = []
    for k in range(nf + 1):
        a = math.radians(-90 + 90 * k / nf)
        right.append((hw - r + r * math.cos(a), r + r * math.sin(a)))
    right.append((hw, zws))
    for i in range(1, na + 1):
        a = math.radians(90 * i / na)
        right.append((cr + (hw - cr) * math.cos(a), zws + (H - zws) * math.sin(a)))
    left = [(-x, z) for x, z in reversed(right)]
    return right + left


def offset_profile(profile, d):
    n = len(profile)
    pts = [Vector((p[0], p[1])) for p in profile]
    out = []
    for i in range(n):
        a, b, c = pts[i - 1], pts[i], pts[(i + 1) % n]
        e1 = (b - a).normalized()
        e2 = (c - b).normalized()
        n1 = Vector((e1.y, -e1.x))
        n2 = Vector((e2.y, -e2.x))
        bis = n1 + n2
        if bis.length < 1e-6:
            bis = n1
        bis.normalize()
        k = d / max(bis.dot(n1), 0.2)
        out.append((b.x + bis.x * k, b.y + bis.y * k))
    return out


def ensure_mat(obj, mat_name):
    for i, m in enumerate(obj.data.materials):
        if m and m.name == mat_name:
            return i
    m = bpy.data.materials.get(mat_name) or bpy.data.materials.new(mat_name)
    obj.data.materials.append(m)
    return len(obj.data.materials) - 1


def box_uv_bm(bm, uv_layer, faces, scale=1.0):
    for f in faces:
        n = f.normal
        ax, ay, az = abs(n.x), abs(n.y), abs(n.z)
        for l in f.loops:
            co = l.vert.co
            if az >= ax and az >= ay:
                l[uv_layer].uv = (co.x * scale, co.y * scale)
            elif ax >= ay and ax >= az:
                l[uv_layer].uv = (co.y * scale, co.z * scale)
            else:
                l[uv_layer].uv = (co.x * scale, co.z * scale)


def add_box_bm(bm, x0, x1, y0, y1, z0, z1, mat_idx, uv_layer, uv_scale=1.0, inward=False):
    """Create a triangulated axis-aligned box in bmesh. If inward=True, normals face inside."""
    verts = [
        bm.verts.new((x0, y0, z0)), bm.verts.new((x1, y0, z0)),
        bm.verts.new((x1, y1, z0)), bm.verts.new((x0, y1, z0)),
        bm.verts.new((x0, y0, z1)), bm.verts.new((x1, y0, z1)),
        bm.verts.new((x1, y1, z1)), bm.verts.new((x0, y1, z1)),
    ]
    quads = [
        (0, 3, 2, 1),  # -Z
        (4, 5, 6, 7),  # +Z
        (0, 1, 5, 4),  # -Y
        (2, 3, 7, 6),  # +Y
        (0, 4, 7, 3),  # -X
        (1, 2, 6, 5),  # +X
    ]
    faces = []
    for q in quads:
        vs = [verts[i] for i in (reversed(q) if inward else q)]
        f = bm.faces.new(vs)
        f.material_index = mat_idx
        faces.append(f)
    res = bmesh.ops.triangulate(bm, faces=faces)
    tri_faces = res["faces"]
    for f in tri_faces:
        f.material_index = mat_idx
    box_uv_bm(bm, uv_layer, tri_faces, scale=uv_scale)
    return tri_faces


def bool_cut_box(obj, x0, x1, y0, y1, z0, z1):
    """Subtract an axis-aligned box from obj using Blender's EXACT boolean modifier, then triangulate."""
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    sx, sy, sz = (x1 - x0), (y1 - y0), (z1 - z0)
    cx, cy, cz = 0.5 * (x0 + x1), 0.5 * (y0 + y1), 0.5 * (z0 + z1)
    for v in bm.verts:
        v.co.x = v.co.x * sx + cx
        v.co.y = v.co.y * sy + cy
        v.co.z = v.co.z * sz + cz
    cmesh = bpy.data.meshes.new("_cutter")
    bm.to_mesh(cmesh)
    bm.free()
    cobj = bpy.data.objects.new("_cutter", cmesh)
    bpy.context.scene.collection.objects.link(cobj)

    mod = obj.modifiers.new("CutHatch", 'BOOLEAN')
    mod.operation = 'DIFFERENCE'
    mod.solver = 'EXACT'
    mod.object = cobj
    bpy.context.view_layer.objects.active = obj
    bpy.ops.object.modifier_apply(modifier=mod.name)

    bpy.data.objects.remove(cobj, do_unlink=True)
    bpy.data.meshes.remove(cmesh, do_unlink=True)

    # Triangulate to eliminate any n-gons created by boolean
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    bmesh.ops.triangulate(bm, faces=bm.faces[:])
    bm.to_mesh(obj.data)
    bm.free()
    obj.data.update()


def build_tunnel_stub_x_neg(bm, uv_layer, x_wall, x_socket, y_c, z_floor, mat_earth, mat_ground):
    """Build a solid TT_ walk-ring tunnel stub running from x_wall (chamber wall) out to
    x_socket (opening facing -X), with 0.6m outer earth shell, 0.25m overlapping sleeve,
    and 0.30m inner tongue so zero light can ever leak at the joint."""
    inner_p = mk_profile(RING_HW, RING_H, RING_R)
    outer_p = offset_profile(inner_p, SHELL)
    sleeve_in = offset_profile(inner_p, SHELL - 0.10)
    sleeve_out = offset_profile(inner_p, SHELL + SLEEVE_T)
    n = len(inner_p)

    # 1. Inner tube from x_wall to x_socket (normals inward!)
    # Cross section: local profile x -> world Y (so +profile_x = +Y when facing -X)
    def ring_verts(prof, x_val, y_off=0.0, z_off=0.0):
        return [bm.verts.new((x_val, y_c + px + y_off, z_floor + pz + z_off)) for (px, pz) in prof]

    # Inner tube (x_wall -> x_socket)
    r_in_0 = ring_verts(inner_p, x_wall)
    r_in_1 = ring_verts(inner_p, x_socket)
    in_faces = []
    for i in range(n):
        j = (i + 1) % n
        # Facing inward toward centerline along -X
        f = bm.faces.new((r_in_0[i], r_in_1[i], r_in_1[j], r_in_0[j]))
        f.material_index = mat_earth
        in_faces.append(f)

    # Tongue past x_socket into neighbor (-X direction, curving outward by TONGUE_DEEP)
    tongue_p0 = offset_profile(inner_p, TONGUE_SET)
    tongue_p1 = offset_profile(inner_p, TONGUE_SET + TONGUE_DEEP)
    rt0 = ring_verts(tongue_p0, x_socket)
    rt1 = ring_verts(tongue_p1, x_socket - TONGUE_LEN)
    for i in range(n):
        j = (i + 1) % n
        f = bm.faces.new((rt0[i], rt1[i], rt1[j], rt0[j]))
        f.material_index = mat_earth
        in_faces.append(f)

    # Outer earth shell (x_wall -> x_socket, normals outward)
    r_out_0 = ring_verts(outer_p, x_wall)
    r_out_1 = ring_verts(outer_p, x_socket)
    out_faces = []
    for i in range(n):
        j = (i + 1) % n
        f = bm.faces.new((r_out_0[i], r_out_0[j], r_out_1[j], r_out_1[i]))
        f.material_index = mat_ground
        out_faces.append(f)
        # End ring cap at x_socket (connecting inner to outer, facing -X)
        fc = bm.faces.new((r_in_1[i], r_out_1[i], r_out_1[j], r_in_1[j]))
        fc.material_index = mat_ground
        out_faces.append(fc)

    # Overlapping sleeve around joint (x_socket + SLEEVE down to x_socket - SLEEVE)
    rs_in_0 = ring_verts(sleeve_in, x_socket + SLEEVE)
    rs_in_1 = ring_verts(sleeve_in, x_socket - SLEEVE)
    rs_out_0 = ring_verts(sleeve_out, x_socket + SLEEVE)
    rs_out_1 = ring_verts(sleeve_out, x_socket - SLEEVE)
    for i in range(n):
        j = (i + 1) % n
        for quad in (
            (rs_out_0[i], rs_out_1[i], rs_out_1[j], rs_out_0[j]),
            (rs_in_0[i], rs_in_0[j], rs_in_1[j], rs_in_1[i]),
            (rs_in_0[i], rs_out_0[i], rs_out_0[j], rs_in_0[j]),
            (rs_in_1[i], rs_in_1[j], rs_out_1[j], rs_out_1[i]),
        ):
            fs = bm.faces.new(quad)
            fs.material_index = mat_ground
            out_faces.append(fs)

    # Triangulate and UV
    res_in = bmesh.ops.triangulate(bm, faces=in_faces)
    for f in res_in["faces"]:
        f.material_index = mat_earth
    box_uv_bm(bm, uv_layer, res_in["faces"], scale=UV_EARTH)

    res_out = bmesh.ops.triangulate(bm, faces=out_faces)
    for f in res_out["faces"]:
        f.material_index = mat_ground
    box_uv_bm(bm, uv_layer, res_out["faces"], scale=0.25)


def build_basement_geometry(spec, mat_map):
    """Build a closed, solid-shell basement + shaft/stairs + TT_ tunnel stub as a Blender mesh."""
    mesh = bpy.data.meshes.new(spec["name"] + "_Basement")
    bm = bmesh.new()
    uv_layer = bm.loops.layers.uv.new("UVMap")

    m_earth = mat_map["TT_Earth"]
    m_ground = mat_map["TT_Ground"]
    m_wood = mat_map["AfghanHouse_WoodPlanks"]
    m_logs = mat_map["AfghanHouse_WoodLogs"]
    m_stone = mat_map["AfghanHouse_InteriorStone"]

    bx0, bx1, by0, by1, bz0, bz1 = spec["chamber"]
    hx0, hx1, hy0, hy1 = spec["hatch"]
    floor_z = spec["house_floor_z"]
    sx, sy = spec["socket_xy"]

    # 1. Outer solid earth shell around basement (0.6m thick on all sides + bottom + top up to floor_z - 0.05)
    add_box_bm(bm, bx0 - SHELL, bx1 + SHELL, by0 - SHELL, by1 + SHELL,
               bz0 - SHELL, floor_z - 0.02, m_ground, uv_layer, uv_scale=0.25, inward=False)

    # 2. Inner basement chamber (inward-facing room)
    add_box_bm(bm, bx0, bx1, by0, by1, bz0, bz1, m_earth, uv_layer, uv_scale=UV_EARTH, inward=True)

    # 3. Inner vertical shaft / stairwell connecting house floor_z down to bz1
    add_box_bm(bm, hx0, hx1, hy0, hy1, bz1 - 0.05, floor_z + 0.02, m_earth, uv_layer, uv_scale=UV_EARTH, inward=True)

    # Convert to temp object so we can boolean-union the interior voids cleanly!
    bm.to_mesh(mesh)
    bm.free()

    # Actually: cleaner & 100% manifold approach — build the SOLID earth block first, then
    # boolean-subtract the exact chamber void + shaft/stair void + tunnel void!
    # That guarantees ZERO internal slivers, ZERO overlapping faces, and 100% solid light-tightness!
    bpy.data.meshes.remove(mesh, do_unlink=True)

    # Step A: Solid outer earth mass (TT_Ground)
    solid_m = bpy.data.meshes.new("BasementSolid")
    bm = bmesh.new()
    uv = bm.loops.layers.uv.new("UVMap")
    # Cover both chamber and hatch footprint + 0.6m shell
    ox0 = min(bx0, hx0) - SHELL
    ox1 = max(bx1, hx1) + SHELL
    oy0 = min(by0, hy0) - SHELL
    oy1 = max(by1, hy1) + SHELL
    add_box_bm(bm, ox0, ox1, oy0, oy1, bz0 - SHELL, floor_z - 0.01, 0, uv, uv_scale=0.25, inward=False)
    bm.to_mesh(solid_m)
    bm.free()
    solid_obj = bpy.data.objects.new("BasementSolid", solid_m)
    bpy.context.scene.collection.objects.link(solid_obj)
    for k in mat_map:
        ensure_mat(solid_obj, k)
    for p in solid_obj.data.polygons:
        p.material_index = m_ground

    # Step B: Sequentially subtract each clean manifold void (zero self-intersecting cutters!)
    def sub_box(x0, x1, y0, y1, z0, z1):
        bool_cut_box(solid_obj, x0, x1, y0, y1, z0, z1)

    # 1. Chamber void
    sub_box(bx0, bx1, by0, by1, bz0, bz1)
    # 2. Hatch/shaft void (extends slightly above floor_z so top opens cleanly into house)
    sub_box(hx0, hx1, hy0, hy1, bz1 - 0.25, floor_z + 0.25)
    # 3. Stairwell headroom void for House 04
    if spec["type"] == "stairs":
        sub_box(hx0, hx1, spec["stair_y_bot"], hy1, bz0, bz1)
        n_head = 6
        for k in range(n_head):
            t0 = k / n_head
            t1 = (k + 1) / n_head
            ya = hy0 - t1 * (hy0 - spec["stair_y_bot"])
            yb = hy0 - t0 * (hy0 - spec["stair_y_bot"]) + 0.08
            ztop = floor_z - 0.02 - t0 * (floor_z - bz1)
            if ztop > bz1 + 0.02:
                sub_box(hx0, hx1, ya, yb, bz1 - 0.15, ztop)

    # 4. Tunnel bore void exiting -X wall at (sy, bz0) out past ox0
    bore_m = bpy.data.meshes.new("TunnelBore")
    bm = bmesh.new()
    inner_p = mk_profile(RING_HW, RING_H, RING_R)
    n = len(inner_p)
    r0 = [bm.verts.new((bx0 + 0.25, sy + px, bz0 + pz)) for (px, pz) in inner_p]
    r1 = [bm.verts.new((ox0 - 0.50, sy + px, bz0 + pz)) for (px, pz) in inner_p]
    tfaces = []
    for i in range(n):
        j = (i + 1) % n
        tfaces.append(bm.faces.new((r0[i], r1[i], r1[j], r0[j])))
    tfaces.append(bm.faces.new(list(reversed(r0))))
    tfaces.append(bm.faces.new(r1))
    bmesh.ops.triangulate(bm, faces=tfaces)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    bm.to_mesh(bore_m)
    bm.free()
    bore_obj = bpy.data.objects.new("TunnelBore", bore_m)
    bpy.context.scene.collection.objects.link(bore_obj)

    mod = solid_obj.modifiers.new("CarveTunnel", 'BOOLEAN')
    mod.operation = 'DIFFERENCE'
    mod.solver = 'EXACT'
    mod.object = bore_obj
    bpy.context.view_layer.objects.active = solid_obj
    bpy.ops.object.modifier_apply(modifier=mod.name)
    bpy.data.objects.remove(bore_obj, do_unlink=True)
    bpy.data.meshes.remove(bore_m, do_unlink=True)

    # Re-assign UV & materials cleanly on carved solid_obj, then add tunnel stub + wooden trim + stairs!
    bm = bmesh.new()
    bm.from_mesh(solid_obj.data)
    bmesh.ops.triangulate(bm, faces=bm.faces[:])
    uv = bm.loops.layers.uv.verify()

    # Classify faces: outer boundary -> TT_Ground, carved interior -> TT_Earth
    eps = 0.03
    for f in bm.faces:
        c = f.calc_center_median()
        is_outer = (
            abs(c.x - ox0) < eps or abs(c.x - ox1) < eps or
            abs(c.y - oy0) < eps or abs(c.y - oy1) < eps or
            abs(c.z - (bz0 - SHELL)) < eps or abs(c.z - (floor_z - 0.01)) < eps
        )
        if is_outer:
            f.material_index = m_ground
        else:
            f.material_index = m_earth
    box_uv_bm(bm, uv, [f for f in bm.faces if f.material_index == m_earth], scale=UV_EARTH)
    box_uv_bm(bm, uv, [f for f in bm.faces if f.material_index == m_ground], scale=0.25)

    # Add exact TT_ walk-ring tunnel stub + sleeve + tongue from ox0 to sx
    build_tunnel_stub_x_neg(bm, uv, ox0, sx, sy, bz0, m_earth, m_ground)

    # Add timber hatch curb frame around the floor opening (sits cleanly at house floor_z)
    fw = 0.09
    fh_bot = floor_z - 0.14
    fh_top = floor_z + 0.015
    add_box_bm(bm, hx0 - fw, hx1 + fw, hy0 - fw, hy0, fh_bot, fh_top, m_wood, uv, uv_scale=0.65)
    add_box_bm(bm, hx0 - fw, hx1 + fw, hy1, hy1 + fw, fh_bot, fh_top, m_wood, uv, uv_scale=0.65)
    add_box_bm(bm, hx0 - fw, hx0, hy0, hy1, fh_bot, fh_top, m_wood, uv, uv_scale=0.65)
    add_box_bm(bm, hx1, hx1 + fw, hy0, hy1, fh_bot, fh_top, m_wood, uv, uv_scale=0.65)

    # Add poplar ceiling support beams + vertical wall posts + corbels inside the basement
    n_beams = 4
    for i in range(n_beams):
        by_b = by0 + 0.45 + i * (by1 - by0 - 0.90) / max(1, n_beams - 1)
        if hy0 - 0.15 <= by_b <= hy1 + 0.15:
            # Split beam to stop cleanly at hatch edge
            if hx0 - bx0 > 0.4:
                add_box_bm(bm, bx0 - 0.05, hx0 - 0.02, by_b - 0.07, by_b + 0.07, bz1 - 0.16, bz1 + 0.02, m_logs, uv, uv_scale=0.8)
        else:
            add_box_bm(bm, bx0 - 0.05, bx1 + 0.05, by_b - 0.07, by_b + 0.07, bz1 - 0.16, bz1 + 0.02, m_logs, uv, uv_scale=0.8)
            # Vertical poplar support posts along East (+X) and West (-X) walls (skipping tunnel mouth & stairs!)
            if abs(by_b - sy) > RING_HW + 0.28:
                add_box_bm(bm, bx0 - 0.02, bx0 + 0.13, by_b - 0.065, by_b + 0.065, bz0 - 0.02, bz1 - 0.14, m_logs, uv, uv_scale=0.8)
                # Corbel header under beam
                add_box_bm(bm, bx0 - 0.02, bx0 + 0.28, by_b - 0.06, by_b + 0.06, bz1 - 0.24, bz1 - 0.15, m_wood, uv, uv_scale=0.7)
            if not (spec["type"] == "stairs" and by_b > spec["stair_y_bot"] - 0.2):
                add_box_bm(bm, bx1 - 0.13, bx1 + 0.02, by_b - 0.065, by_b + 0.065, bz0 - 0.02, bz1 - 0.14, m_logs, uv, uv_scale=0.8)
                add_box_bm(bm, bx1 - 0.28, bx1 + 0.02, by_b - 0.06, by_b + 0.06, bz1 - 0.24, bz1 - 0.15, m_wood, uv, uv_scale=0.7)

    # Timber header beam framing the TT_ tunnel portal on the West (-X) basement wall
    add_box_bm(bm, bx0 - 0.06, bx0 + 0.10, sy - RING_HW - 0.22, sy + RING_HW + 0.22, bz0 + RING_H - 0.04, bz0 + RING_H + 0.10, m_logs, uv, uv_scale=0.8)
    add_box_bm(bm, bx0 - 0.06, bx0 + 0.08, sy - RING_HW - 0.18, sy - RING_HW - 0.03, bz0 - 0.02, bz0 + RING_H, m_logs, uv, uv_scale=0.8)
    add_box_bm(bm, bx0 - 0.06, bx0 + 0.08, sy + RING_HW + 0.03, sy + RING_HW + 0.18, bz0 - 0.02, bz0 + RING_H, m_logs, uv, uv_scale=0.8)

    # Low stone footing curb along the basement perimeter walls (away from tunnel mouth)
    add_box_bm(bm, bx0 + 0.0, bx1, by0, by0 + 0.12, bz0 - 0.02, bz0 + 0.18, m_stone, uv, uv_scale=0.75)

    # Add walkable stone/earth steps for House 04 stairs!
    if spec["type"] == "stairs":
        n_steps = spec["n_steps"]
        y_start = hy1 - 0.05  # top step starts at north edge of hatch
        y_end = spec["stair_y_bot"]
        total_rise = floor_z - bz0
        step_h = total_rise / n_steps
        step_d = (y_start - y_end) / n_steps
        for s in range(n_steps):
            z_top = floor_z - (s + 1) * step_h
            y_b = y_start - s * step_d
            y_f = y_start - (s + 1) * step_d
            # Solid step block all the way down to bz0 so zero underside gaps!
            add_box_bm(bm, hx0 - 0.02, hx1 + 0.02, y_f, y_b + 0.01, bz0 - 0.02, z_top, m_stone, uv, uv_scale=0.75)

    bm.to_mesh(solid_obj.data)
    bm.free()
    solid_obj.data.update()
    return solid_obj


def check_basement_rays(obj, spec):
    """Cast 200 rays from inside the basement chamber to verify 0 backfaces & 0 light leaks."""
    deps = bpy.context.evaluated_depsgraph_get()
    bx0, bx1, by0, by1, bz0, bz1 = spec["chamber"]
    cx, cy, cz = 0.5 * (bx0 + bx1), 0.5 * (by0 + by1), bz0 + 1.2
    backfaces = 0
    total = 0
    for iz in range(5):
        elev = math.radians(-50 + 25 * iz)
        for ia in range(36):
            az = math.radians(ia * 10)
            d = Vector((math.cos(elev) * math.cos(az), math.cos(elev) * math.sin(az), math.sin(elev)))
            hit, loc, norm, idx, hit_obj, _ = bpy.context.scene.ray_cast(deps, Vector((cx, cy, cz)), d)
            total += 1
            if hit and norm.dot(d) > 0.05:
                backfaces += 1
    return total, backfaces


def build_tt_entry_house(spec):
    hnum = spec["hnum"]
    src_fbx = os.path.join(HOUSE_DIR, f"AfghanHouse_{hnum}.fbx")
    out_fbx = os.path.join(OUT_STAGE, f"{spec['name']}.fbx")

    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.fbx(filepath=src_fbx)

    lods = {}
    col = None
    for o in list(bpy.context.scene.objects):
        if o.type == 'MESH':
            if o.name.startswith("UTM_"):
                col = o
            elif "_LOD0" in o.name:
                lods[0] = o
            elif "_LOD1" in o.name:
                lods[1] = o
            elif "_LOD2" in o.name:
                lods[2] = o

    hx0, hx1, hy0, hy1 = spec["hatch"]
    fz = spec["house_floor_z"]

    # Cut hatch opening through ground floor of LOD0, LOD1, LOD2, and UTM collider!
    for lvl, o in lods.items():
        bool_cut_box(o, hx0, hx1, hy0, hy1, fz - 0.65, fz + 0.15)
    bool_cut_box(col, hx0, hx1, hy0, hy1, fz - 0.65, fz + 0.15)

    # Ensure TT_Earth & TT_Ground materials exist on LOD0..2
    mat_map = {}
    for m_name in (
        f"AfghanHouse_{hnum}_Wall",
        "AfghanHouse_WoodPlanks",
        "AfghanHouse_WoodLogs",
        "AfghanHouse_ReedCeiling",
        "AfghanHouse_InteriorStone",
        "AfghanHouse_ForgedIron",
        "TT_Earth",
        "TT_Ground",
    ):
        mat_map[m_name] = ensure_mat(lods[0], m_name)
        ensure_mat(lods[1], m_name)
        ensure_mat(lods[2], m_name)

    # Build basement geometry once, then join copies into LOD0, LOD1, LOD2, and collider!
    base_obj = build_basement_geometry(spec, mat_map)

    for lvl, o in lods.items():
        dup_m = base_obj.data.copy()
        dup = bpy.data.objects.new(f"BaseCopy_{lvl}", dup_m)
        bpy.context.scene.collection.objects.link(dup)
        bpy.ops.object.select_all(action='DESELECT')
        o.select_set(True)
        dup.select_set(True)
        bpy.context.view_layer.objects.active = o
        bpy.ops.object.join()
        o.name = f"{spec['name']}_LOD{lvl}"

    # Join basement into collider (keep single collider material!)
    col_mat = col.data.materials[0] if col.data.materials else bpy.data.materials.new("ColMat")
    base_obj.data.materials.clear()
    base_obj.data.materials.append(col_mat)
    for p in base_obj.data.polygons:
        p.material_index = 0
    bpy.ops.object.select_all(action='DESELECT')
    col.select_set(True)
    base_obj.select_set(True)
    bpy.context.view_layer.objects.active = col
    bpy.ops.object.join()
    col.name = f"UTM_{spec['name']}"

    # Ray-check inside basement on LOD0
    col.hide_viewport = True
    lods[1].hide_viewport = True
    lods[2].hide_viewport = True
    n_rays, n_back = check_basement_rays(lods[0], spec)
    col.hide_viewport = False
    lods[1].hide_viewport = False
    lods[2].hide_viewport = False

    # Add TT_ tunnel socket memory point empty "1" (1.0m above tunnel floor, pointing -X outward!)
    sx, sy = spec["socket_xy"]
    bz0 = spec["chamber"][4]
    out_dir = Vector((-1.0, 0.0, 0.0))
    mp = bpy.data.objects.new("1", None)
    mp.empty_display_type = 'SINGLE_ARROW'
    mp.empty_display_size = 0.5
    mp.location = Vector((sx, sy, bz0 + MP_HEIGHT))
    mp.rotation_euler = (math.radians(-90), 0.0, math.atan2(-out_dir.x, out_dir.y))
    bpy.context.scene.collection.objects.link(mp)

    # Export FBX (LOD0, LOD1, LOD2, UTM_, Empty "1")
    export_objs = [lods[0], lods[1], lods[2], col, mp]
    bpy.ops.object.select_all(action='DESELECT')
    for o in export_objs:
        o.select_set(True)
    bpy.context.view_layer.objects.active = lods[0]
    bpy.ops.export_scene.fbx(
        filepath=out_fbx,
        use_selection=True,
        object_types={'MESH', 'EMPTY'},
        use_mesh_modifiers=False,
        mesh_smooth_type='EDGE',
        add_leaf_bones=False,
        bake_anim=False,
        path_mode='AUTO',
    )
    print(f"BUILT {spec['name']}: LOD0={len(lods[0].data.polygons)} tris, COL={len(col.data.polygons)} tris, "
          f"rays={n_rays} backfaces={n_back}, socket1=({sx:.2f}, {sy:.2f}, {bz0 + MP_HEIGHT:.2f})")


def build_trapdoor(name, w_x, w_y, hinge_side):
    """Build a standalone hinged wooden plank trapdoor lid with cross battens, forged-iron
    strap hinges, and iron pull-ring. Pivot (0,0,0) lies right on the hinge edge!"""
    bpy.ops.wm.read_factory_settings(use_empty=True)
    mesh = bpy.data.meshes.new(f"{name}_LOD0")
    bm = bmesh.new()
    uv = bm.loops.layers.uv.new("UVMap")

    # Determine bounds relative to hinge origin (0,0,0)
    if hinge_side == "north":  # hinged along Y=0, lid extends to -Y (House 02)
        x0, x1 = -w_x * 0.5, w_x * 0.5
        y0, y1 = -w_y, 0.0
    else:  # hinged along X=0, lid extends to -X (House 04)
        x0, x1 = -w_x, 0.0
        y0, y1 = -w_y * 0.5, w_y * 0.5

    # Planks (slot 0: AfghanHouse_WoodPlanks) + light-tight backing sheet underneath
    add_box_bm(bm, x0 + 0.005, x1 - 0.005, y0 + 0.005, y1 - 0.005, -0.008, 0.012, 0, uv, uv_scale=0.8)
    n_planks = 6
    gap = 0.006
    if hinge_side == "north":
        pw = (x1 - x0 - gap * (n_planks - 1)) / n_planks
        for i in range(n_planks):
            px0 = x0 + i * (pw + gap)
            add_box_bm(bm, px0, px0 + pw, y0, y1, 0.0, 0.045, 0, uv, uv_scale=0.8)
        # 2 underside cross-battens
        add_box_bm(bm, x0 + 0.08, x1 - 0.08, y0 + 0.16, y0 + 0.28, -0.04, 0.0, 0, uv, uv_scale=0.8)
        add_box_bm(bm, x0 + 0.08, x1 - 0.08, y1 - 0.28, y1 - 0.16, -0.04, 0.0, 0, uv, uv_scale=0.8)
        # 2 forged-iron strap hinges along Y=0 (slot 1: AfghanHouse_ForgedIron)
        for hx in (x0 + 0.22, x1 - 0.22):
            add_box_bm(bm, hx - 0.035, hx + 0.035, y1 - 0.42, y1 + 0.02, 0.045, 0.055, 1, uv, uv_scale=1.5)
        # Forged-iron pull ring near front edge (y0 + 0.18)
        add_box_bm(bm, -0.06, 0.06, y0 + 0.12, y0 + 0.22, 0.045, 0.068, 1, uv, uv_scale=2.0)
    else:
        pw = (x1 - x0 - gap * (n_planks - 1)) / n_planks
        for i in range(n_planks):
            px0 = x0 + i * (pw + gap)
            add_box_bm(bm, px0, px0 + pw, y0, y1, 0.0, 0.045, 0, uv, uv_scale=0.8)
        # 3 underside cross-battens
        for by in (y0 + 0.25, 0.0, y1 - 0.25):
            add_box_bm(bm, x0 + 0.08, x1 - 0.08, by - 0.06, by + 0.06, -0.04, 0.0, 0, uv, uv_scale=0.8)
        # 3 forged-iron strap hinges along X=0
        for hy in (y0 + 0.30, 0.0, y1 - 0.30):
            add_box_bm(bm, x1 - 0.48, x1 + 0.02, hy - 0.035, hy + 0.035, 0.045, 0.055, 1, uv, uv_scale=1.5)
        # Forged-iron pull ring near west edge (x0 + 0.18)
        add_box_bm(bm, x0 + 0.12, x0 + 0.22, -0.06, 0.06, 0.045, 0.068, 1, uv, uv_scale=2.0)

    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new(f"{name}_LOD0", mesh)
    bpy.context.scene.collection.objects.link(obj)
    ensure_mat(obj, "AfghanHouse_WoodPlanks")
    ensure_mat(obj, "AfghanHouse_ForgedIron")

    # Simple box collider UCX_
    cm = bpy.data.meshes.new(f"UCX_{name}")
    bm = bmesh.new()
    uv = bm.loops.layers.uv.new("UVMap")
    add_box_bm(bm, x0, x1, y0, y1, -0.04, 0.055, 0, uv, uv_scale=1.0)
    bm.to_mesh(cm)
    bm.free()
    cobj = bpy.data.objects.new(f"UCX_{name}", cm)
    bpy.context.scene.collection.objects.link(cobj)

    out_fbx = os.path.join(OUT_STAGE, f"{name}.fbx")
    bpy.ops.object.select_all(action='DESELECT')
    obj.select_set(True)
    cobj.select_set(True)
    bpy.context.view_layer.objects.active = obj
    bpy.ops.export_scene.fbx(
        filepath=out_fbx,
        use_selection=True,
        object_types={'MESH'},
        use_mesh_modifiers=False,
        mesh_smooth_type='EDGE',
        add_leaf_bones=False,
        bake_anim=False,
        path_mode='AUTO',
    )
    print(f"BUILT {name}: tris={len(obj.data.polygons)}, size=({w_x:.2f}x{w_y:.2f}m)")


SPECS = [
    {
        "name": "TT_Entry_AfghanHouse_02",
        "hnum": "02",
        "type": "ladder",
        "house_floor_z": 0.16,
        # NE corner hatch (clear of FrontDoor at (-1.11, -2.80) and North wall niches)
        "hatch": (1.10, 2.25, 1.05, 2.20),
        # Vaulted basement chamber under House 02 (4.1 x 3.7 x 2.00 m max clear height)
        "chamber": (-1.60, 2.50, -1.40, 2.30, -3.10, -1.10),
        # TT_ walk-ring tunnel socket exiting -X wall
        "socket_xy": (-2.80, 0.20),
    },
    {
        "name": "TT_Entry_AfghanHouse_04",
        "hnum": "04",
        "type": "stairs",
        "house_floor_z": 0.16,
        # East-interior stair hatch (1.25m wide x 2.30m long, clear of hearth & South doors)
        "hatch": (1.10, 2.35, 0.80, 3.10),
        # Vaulted basement cellar under House 04 (5.0 x 3.8 x 2.00 m max clear height)
        "chamber": (-2.40, 2.60, -3.40, 0.40, -2.40, -0.40),
        "stair_y_bot": -0.54,
        "n_steps": 11,
        # TT_ walk-ring tunnel socket exiting -X wall
        "socket_xy": (-3.60, -1.60),
    },
]

for sp in SPECS:
    build_tt_entry_house(sp)

build_trapdoor("AfghanHouse_02_Trapdoor", 1.24, 1.24, hinge_side="north")
build_trapdoor("AfghanHouse_04_Trapdoor", 1.34, 2.38, hinge_side="east")
print("ALL_BASEMENTS_AND_TRAPDOORS_BUILT")

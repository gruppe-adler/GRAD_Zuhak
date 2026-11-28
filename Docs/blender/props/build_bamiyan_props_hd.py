"""High-detail photorealistic builder for 19 Bamiyan props, buildings, wellhead entrance, and roadside trash.
Features:
- Organic fractured stone/boulder sculpting (add_rock), gnarled curved poplar logs (add_gnarled_log),
  hollow planked wooden trays (add_open_tray), cinched hay bundles, pinched burlap sacks, dented cans,
  and dense 20-35 piece 3D debris piles.
- Cycles HIP GPU texture baking (1024/2048px BCR + NMO) for compact/medium props (<= 2.5m), baking
  triplanar 2K Poly Haven PBR + real Cycles Ambient Occlusion + Pointiness edge wear + ground dirt/dust.
- 2K tiled multi-material PBR for large architectural props (> 3m) to preserve ~1000 px/m texel density.

Run headless in Blender 4.5:
  blender.exe --factory-startup -b --python Docs/blender/props/build_bamiyan_props_hd.py
"""
import os, sys, math, hashlib, random
import numpy as np
import bpy, bmesh
from mathutils import Vector, Matrix, Euler

HERE = os.path.dirname(os.path.abspath(__file__))
ADDON = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
W2_DIR = os.path.join(ADDON, "Docs", "blender", "caves", "wave2")
sys.path.insert(0, W2_DIR)
import W2_helpers as WH

ASSETS_DIR = os.path.join(ADDON, "Assets", "Props", "Bamiyan")
DATA_DIR = os.path.join(ASSETS_DIR, "Data")
TEX_DIR = os.path.join(ASSETS_DIR, "Textures")
BAKED_TEX_DIR = os.path.join(TEX_DIR, "Baked")
CAVE_TEX_DIR = os.path.join(ADDON, "Assets", "Tunnels", "Cave", "Textures")
PREFABS_PROPS = os.path.join(ADDON, "Prefabs", "Props", "Bamiyan")
PREFABS_TRASH = os.path.join(PREFABS_PROPS, "Trash")
PREFABS_TT = os.path.join(ADDON, "Prefabs", "Tunnels", "TT")
CONFIGS = ("PC", "XBOX_ONE", "XBOX_SERIES", "PS4", "PS5", "HEADLESS", "Xbox")


def guid(key):
    return hashlib.md5(("SP_BAMIYAN_PROP_" + key).encode()).hexdigest()[:16].upper()


def meta_text(guid_, path, cls):
    lines = ["MetaFileClass {", ' Name "{%s}%s"' % (guid_, path), " Configurations {"]
    for c in CONFIGS:
        lines.append("  %s %s {" % (cls, c if c == "PC" else c + " : PC"))
        lines.append("  }")
    lines += [" }", "}", ""]
    return "\n".join(lines)


def tex_ref(rel_dir, fname):
    import re
    mp = os.path.join(ADDON, rel_dir, fname + ".meta")
    if os.path.exists(mp):
        m = re.search(r'Name "(\{[0-9A-F]{16}\}[^"]+)"', open(mp, encoding="utf-8").read())
        if m:
            return m.group(1)
    return "%s/%s" % (rel_dir.replace("\\", "/"), fname)


def ensure_hd_materials():
    os.makedirs(DATA_DIR, exist_ok=True)
    os.makedirs(BAKED_TEX_DIR, exist_ok=True)
    clay_bcr = tex_ref("Assets/Props/Bamiyan/Textures", "Bamiyan_ClayPlaster_BCR.edds")
    clay_nmo = tex_ref("Assets/Props/Bamiyan/Textures", "Bamiyan_ClayPlaster_NMO.edds")
    rust_bcr = tex_ref("Assets/Props/Bamiyan/Textures", "Bamiyan_RustMetal_BCR.edds")
    rust_nmo = tex_ref("Assets/Props/Bamiyan/Textures", "Bamiyan_RustMetal_NMO.edds")
    rug_bcr = tex_ref("Assets/Props/Bamiyan/Textures", "Bamiyan_RugFabric_BCR.edds")
    rug_nmo = tex_ref("Assets/Props/Bamiyan/Textures", "Bamiyan_RugFabric_NMO.edds")
    reed_bcr = tex_ref("Assets/Props/Bamiyan/Textures", "Bamiyan_ReedThatch_BCR.edds")
    reed_nmo = tex_ref("Assets/Props/Bamiyan/Textures", "Bamiyan_ReedThatch_NMO.edds")
    burlap_bcr = tex_ref("Assets/Props/Bamiyan/Textures", "Bamiyan_Burlap_BCR.edds")
    burlap_nmo = tex_ref("Assets/Props/Bamiyan/Textures", "Bamiyan_Burlap_NMO.edds")
    plank_bcr = tex_ref("Assets/Props/Bamiyan/Textures", "Bamiyan_WeatheredPlanks_BCR.edds")
    plank_nmo = tex_ref("Assets/Props/Bamiyan/Textures", "Bamiyan_WeatheredPlanks_NMO.edds")
    rcoarse_bcr = tex_ref("Assets/Props/Bamiyan/Textures", "Bamiyan_RustCoarse_BCR.edds")
    rcoarse_nmo = tex_ref("Assets/Props/Bamiyan/Textures", "Bamiyan_RustCoarse_NMO.edds")
    rub_bcr = tex_ref("Assets/Props/Bamiyan/Textures", "Bamiyan_Rubber_BCR.edds")
    rub_nmo = tex_ref("Assets/Props/Bamiyan/Textures", "Bamiyan_Rubber_NMO.edds")
    ash_bcr = tex_ref("Assets/Props/Bamiyan/Textures", "Bamiyan_AshGround_BCR.edds")
    ash_nmo = tex_ref("Assets/Props/Bamiyan/Textures", "Bamiyan_AshGround_NMO.edds")

    mats = {
        "Bamiyan_Mudbrick": f'MatPBRBasic {{\n Color 0.78 0.68 0.56 1\n RoughnessScale 1.15\n BCRMap "{clay_bcr}"\n NMOMap "{clay_nmo}"\n}}\n',
        "Bamiyan_Whitewash": 'MatPBRBasic {\n Color 0.96 0.94 0.89 1\n RoughnessScale 1.1\n BCRMap "{713F0274F6A785CC}Assets/Tunnels/Cave/Textures/Cave_Sandstone_BCR.edds"\n NMOMap "{49E7B9E62FD0D752}Assets/Tunnels/Cave/Textures/Cave_Sandstone_NMO.edds"\n}\n',
        "Bamiyan_Sandstone": 'MatPBRBasic {\n Color 0.78 0.66 0.52 1\n RoughnessScale 1.1\n BCRMap "{713F0274F6A785CC}Assets/Tunnels/Cave/Textures/Cave_Sandstone_BCR.edds"\n NMOMap "{49E7B9E62FD0D752}Assets/Tunnels/Cave/Textures/Cave_Sandstone_NMO.edds"\n}\n',
        "Bamiyan_Wood": f'MatPBRBasic {{\n Color 0.82 0.76 0.68 1\n RoughnessScale 1.15\n BCRMap "{plank_bcr}"\n NMOMap "{plank_nmo}"\n}}\n',
        "Bamiyan_Cloth_Green": f'MatPBRBasic {{\n Color 0.16 0.38 0.20 1\n RoughnessScale 1.35\n Cull none\n BCRMap "{burlap_bcr}"\n NMOMap "{burlap_nmo}"\n}}\n',
        "Bamiyan_Cloth_Crimson": f'MatPBRBasic {{\n Color 0.52 0.16 0.14 1\n RoughnessScale 1.35\n Cull none\n BCRMap "{burlap_bcr}"\n NMOMap "{burlap_nmo}"\n}}\n',
        "Bamiyan_Rug": f'MatPBRBasic {{\n Color 0.82 0.62 0.56 1\n RoughnessScale 1.3\n Cull none\n BCRMap "{rug_bcr}"\n NMOMap "{rug_nmo}"\n}}\n',
        "Bamiyan_Reed": f'MatPBRBasic {{\n Color 0.92 0.84 0.68 1\n RoughnessScale 1.3\n Cull none\n BCRMap "{reed_bcr}"\n NMOMap "{reed_nmo}"\n}}\n',
        "Bamiyan_Metal": f'MatPBRBasic {{\n Color 0.45 0.43 0.40 1\n MetalnessScale 0.65\n RoughnessScale 0.9\n BCRMap "{rust_bcr}"\n NMOMap "{rust_nmo}"\n}}\n',
        "Bamiyan_Rust": f'MatPBRBasic {{\n Color 0.88 0.80 0.74 1\n MetalnessScale 0.40\n RoughnessScale 1.1\n Cull none\n BCRMap "{rcoarse_bcr}"\n NMOMap "{rcoarse_nmo}"\n}}\n',
        "Bamiyan_Rubber": f'MatPBRBasic {{\n Color 0.25 0.25 0.25 1\n RoughnessScale 1.25\n BCRMap "{rub_bcr}"\n NMOMap "{rub_nmo}"\n}}\n',
        "Bamiyan_Plastic_Blue": f'MatPBRBasic {{\n Color 0.16 0.34 0.56 1\n RoughnessScale 0.85\n BCRMap "{rust_bcr}"\n NMOMap "{rust_nmo}"\n}}\n',
        "Bamiyan_Cardboard": f'MatPBRBasic {{\n Color 0.82 0.72 0.56 1\n RoughnessScale 1.3\n BCRMap "{burlap_bcr}"\n NMOMap "{burlap_nmo}"\n}}\n',
        "Bamiyan_Ash": f'MatPBRBasic {{\n Color 0.22 0.20 0.19 1\n RoughnessScale 1.5\n BCRMap "{ash_bcr}"\n NMOMap "{ash_nmo}"\n}}\n',
        "Bamiyan_Straw": f'MatPBRBasic {{\n Color 0.96 0.86 0.64 1\n RoughnessScale 1.3\n BCRMap "{reed_bcr}"\n NMOMap "{reed_nmo}"\n}}\n',
    }
    for mname, content in mats.items():
        ep = os.path.join(DATA_DIR, mname + ".emat")
        mp = ep + ".meta"
        with open(ep, "w", newline="\n", encoding="utf-8") as f:
            f.write(content)
        if not os.path.exists(mp):
            with open(mp, "w", newline="\n", encoding="utf-8") as f:
                f.write(meta_text(guid("emat." + mname), "Assets/Props/Bamiyan/Data/%s.emat" % mname, "EMATResourceClass"))


# ---------------------------------------------------------------------------------------------------------------------
# High-Detail Organic BMesh Helpers

def clear_scene():
    bpy.ops.object.select_all(action="SELECT")
    bpy.ops.object.delete(use_global=False)
    for col in (bpy.data.meshes, bpy.data.materials, bpy.data.images):
        for item in list(col):
            col.remove(item)


def get_mat_idx(me, mat_name):
    for i, m in enumerate(me.materials):
        if m and m.name == mat_name:
            return i
    m = bpy.data.materials.new(mat_name)
    me.materials.append(m)
    return len(me.materials) - 1


def displace_verts_fbm(verts, amp=0.02, freq=2.5, seed=0.0):
    if not verts or amp <= 0.0:
        return
    co = np.array([[v.co.x, v.co.y, v.co.z] for v in verts], dtype=np.float32)
    dx = WH.fbm(co[:, 0] * freq + seed, co[:, 1] * freq, co[:, 2] * freq, octaves=3) * amp
    dy = WH.fbm(co[:, 0] * freq, co[:, 1] * freq + seed + 13.7, co[:, 2] * freq, octaves=3) * amp
    dz = WH.fbm(co[:, 0] * freq, co[:, 1] * freq, co[:, 2] * freq + seed + 29.1, octaves=3) * amp * 0.7
    for k, v in enumerate(verts):
        v.co.x += float(dx[k])
        v.co.y += float(dy[k])
        v.co.z += float(dz[k])


def add_rock(bm, cx, cy, cz, rx, ry, rz, mat_idx=0, rot=(0.0, 0.0, 0.0), detail=2, angular=0.35, flat_z=0.78, seed=0.0):
    """Sculpts a fractured, angular Afghan sandstone boulder or flat field slab (never a pillowy cube)."""
    res = bmesh.ops.create_icosphere(bm, subdivisions=detail, radius=1.0)
    verts = res["verts"]
    co = np.array([[v.co.x, v.co.y, v.co.z] for v in verts], dtype=np.float32)
    n1 = WH.fbm(co[:, 0] * 1.9 + seed, co[:, 1] * 1.9 + seed * 0.3, co[:, 2] * 1.9, octaves=3)
    n2 = np.abs(WH.fbm(co[:, 0] * 4.2 + seed + 7.1, co[:, 1] * 4.2, co[:, 2] * 4.2 + seed, octaves=2))
    # Angular faceted fracture + slight bedding-plane flattening
    scale_mod = 1.0 + n1 * angular - n2 * (angular * 0.55)
    xf = Matrix.Translation((cx, cy, cz)) @ Euler(rot, "XYZ").to_matrix().to_4x4()
    for k, v in enumerate(verts):
        p = v.co * float(scale_mod[k])
        p.x *= rx
        p.y *= ry
        p.z *= rz
        if abs(p.z) > rz * flat_z:
            p.z = math.copysign(rz * flat_z + (abs(p.z) - rz * flat_z) * 0.25, p.z)
        v.co = xf @ p
    faces = list({f for v in verts for f in v.link_faces})
    for f in faces:
        f.material_index = mat_idx
    return verts, faces


def add_gnarled_log(bm, p0, p1, r0, r1=None, segs=12, rings=8, bend=0.04, knot=0.012, mat_idx=0, cap=True, seed=0.0):
    """Builds a curved, knotty, organically tapered Afghan poplar pole/log."""
    if r1 is None:
        r1 = r0
    v0, v1 = Vector(p0), Vector(p1)
    dv = v1 - v0
    length = dv.length
    if length < 1e-5:
        return [], []
    z_axis = dv.normalized()
    up = Vector((0, 0, 1)) if abs(z_axis.z) < 0.9 else Vector((1, 0, 0))
    x_axis = z_axis.cross(up).normalized()
    y_axis = z_axis.cross(x_axis).normalized()
    rng = random.Random(int(seed * 1000) + 17)
    ph1, ph2 = rng.uniform(0, 6.28), rng.uniform(0, 6.28)
    ring_verts = []
    for ri in range(rings + 1):
        t = ri / rings
        r_base = r0 + (r1 - r0) * t
        # Natural bow + gentle S-curve
        bow = math.sin(t * math.pi) * bend * length
        center = v0.lerp(v1, t) + x_axis * (bow * math.cos(ph1)) + y_axis * (bow * math.sin(ph1) * 0.6)
        row = []
        for k in range(segs):
            a = 2.0 * math.pi * k / segs
            rk = r_base * (1.0 + knot * math.sin(t * 14.0 + a * 2.0 + ph2) / max(r_base, 0.02))
            pos = center + (x_axis * math.cos(a) + y_axis * math.sin(a)) * rk
            row.append(bm.verts.new(pos))
        ring_verts.append(row)
    for ri in range(rings):
        for k in range(segs):
            k2 = (k + 1) % segs
            bm.faces.new((ring_verts[ri][k], ring_verts[ri][k2], ring_verts[ri + 1][k2], ring_verts[ri + 1][k])).material_index = mat_idx
    if cap:
        bm.faces.new(list(reversed(ring_verts[0]))).material_index = mat_idx
        bm.faces.new(ring_verts[-1]).material_index = mat_idx
    return [v for row in ring_verts for v in row], []


def add_cloth_ribbon(bm, p_top, width, length, segs_u=6, segs_v=14, wind=(0.35, 0.12), mat_idx=0, seed=0.0):
    """Multi-wave draped/fluttering cloth banner or tattered prayer strip."""
    grid = []
    p0 = Vector(p_top)
    for i in range(segs_u + 1):
        u = i / segs_u
        row = []
        for j in range(segs_v + 1):
            v = j / segs_v
            # Tattered tapering + wind flutter
            wave = 0.06 * math.sin(u * 5.2 + v * 3.0 + seed) * (0.25 + u)
            pos = Vector((
                p0.x + u * width + wind[0] * (u ** 1.3),
                p0.y + wave + wind[1] * (u ** 1.3),
                p0.z - v * length * (1.0 - 0.18 * u) + 0.05 * math.sin(u * 3.0 + seed)
            ))
            row.append(bm.verts.new(pos))
        grid.append(row)
    for i in range(segs_u):
        for j in range(segs_v):
            bm.faces.new((grid[i][j], grid[i + 1][j], grid[i + 1][j + 1], grid[i][j + 1])).material_index = mat_idx


def add_hd_box(bm, cx, cy, cz, sx, sy, sz, mat_idx=0, rot=(0.0, 0.0, 0.0), cuts=2, bevel=0.02, disp=0.0, freq=2.5, seed=0.0):
    mat = Matrix.Translation((cx, cy, cz)) @ Euler(rot, "XYZ").to_matrix().to_4x4() @ Matrix.Diagonal((sx, sy, sz, 1.0))
    res = bmesh.ops.create_cube(bm, size=1.0, matrix=mat)
    verts = res["verts"]
    edges = list({e for v in verts for e in v.link_edges})
    if bevel > 0.0:
        b = bmesh.ops.bevel(bm, geom=edges, offset=bevel, segments=2, affect="EDGES", clamp_overlap=True)
        verts = list({v for f in b["faces"] for v in f.verts} | {v for v in verts if v.is_valid})
    if cuts > 0:
        edges2 = list({e for v in verts if v.is_valid for e in v.link_edges})
        sub = bmesh.ops.subdivide_edges(bm, edges=edges2, cuts=cuts, use_grid_fill=True)
        verts = list({g for g in sub["geom"] if isinstance(g, bmesh.types.BMVert) and g.is_valid} | {v for v in verts if v.is_valid})
    faces = list({f for v in verts for f in v.link_faces})
    for f in faces:
        f.material_index = mat_idx
    if disp > 0.0:
        displace_verts_fbm(verts, amp=disp, freq=freq, seed=seed)
    return verts, faces


def add_open_tray(bm, cx, cy, cz, sx, sy, sz, wall_t=0.032, mat_idx=0, rot=(0.0, 0.0, 0.0), flare=0.08, seed=0.0):
    """Builds a real hollow open-topped wooden tray/box from individual bottom slats & flared plank sides."""
    xf = Matrix.Translation((cx, cy, cz)) @ Euler(rot, "XYZ").to_matrix().to_4x4()
    # Bottom slats (4 planks with slight gaps)
    n_slats = 4
    slat_w = (sy - 0.02) / n_slats
    for i in range(n_slats):
        ly = -sy * 0.5 + slat_w * (i + 0.5) + 0.01
        v_list, _ = add_hd_box(bm, 0.0, ly, -sz * 0.5 + wall_t * 0.5, sx, slat_w * 0.90, wall_t, mat_idx, cuts=2, bevel=0.004, disp=0.003, seed=seed + i)
        for v in v_list:
            v.co = xf @ v.co
    # Flared side planks (2 along X, 2 along Y)
    for sgn in (-1.0, 1.0):
        v_list, _ = add_hd_box(bm, 0.0, sgn * (sy * 0.5 + flare * 0.4), 0.0, sx + flare * 0.5, wall_t, sz, mat_idx,
                               rot=(sgn * 0.16, 0.0, 0.0), cuts=2, bevel=0.005, disp=0.004, seed=seed + 10 + sgn)
        for v in v_list:
            v.co = xf @ v.co
        v_list2, _ = add_hd_box(bm, sgn * (sx * 0.5 + flare * 0.4), 0.0, 0.0, wall_t, sy + flare * 0.6, sz, mat_idx,
                                rot=(0.0, -sgn * 0.16, 0.0), cuts=2, bevel=0.005, disp=0.004, seed=seed + 20 + sgn)
        for v in v_list2:
            v.co = xf @ v.co


def add_cyl(bm, p0, p1, r0, r1=None, segs=16, mat_idx=0, cap=True, disp=0.0, seed=0.0):
    if r1 is None:
        r1 = r0
    v0, v1 = Vector(p0), Vector(p1)
    dv = v1 - v0
    length = dv.length
    if length < 1e-5:
        return [], []
    mid = (v0 + v1) * 0.5
    q = dv.normalized().to_track_quat("Z", "Y").to_matrix().to_4x4()
    mat = Matrix.Translation(mid) @ q
    res = bmesh.ops.create_cone(bm, cap_ends=cap, cap_tris=False, segments=segs, radius1=r0, radius2=r1, depth=length, matrix=mat)
    verts = res["verts"]
    faces = list({f for v in verts for f in v.link_faces})
    for f in faces:
        f.material_index = mat_idx
    if disp > 0.0:
        displace_verts_fbm(verts, amp=disp, freq=4.0, seed=seed)
    return verts, faces


def add_ring_wall_hd(bm, cx, cy, z0, z1, r_in, r_out, segs=48, z_segs=6, mat_idx=0, disp=0.0, seed=0.0, skip_portal=False):
    ri, ro = [], []
    for zi in range(z_segs + 1):
        z = z0 + (z1 - z0) * (zi / z_segs)
        r_i_row, r_o_row = [], []
        for k in range(segs):
            a = 2.0 * math.pi * k / segs
            ca, sa = math.cos(a), math.sin(a)
            r_i_row.append(bm.verts.new((cx + r_in * ca, cy + r_in * sa, z)))
            r_o_row.append(bm.verts.new((cx + r_out * ca, cy + r_out * sa, z)))
        ri.append(r_i_row)
        ro.append(r_o_row)
    all_v = [v for row in ri + ro for v in row]
    if disp > 0.0:
        displace_verts_fbm(all_v, amp=disp, freq=3.0, seed=seed)
    for zi in range(z_segs):
        for k in range(segs):
            k2 = (k + 1) % segs
            if skip_portal:
                mid = (ri[zi][k].co + ri[zi + 1][k2].co) * 0.5
                if mid.y < -0.4 and abs(mid.x) < 0.74 and mid.z < -3.90:
                    continue
            bm.faces.new((ri[zi][k], ri[zi + 1][k], ri[zi + 1][k2], ri[zi][k2])).material_index = mat_idx
            bm.faces.new((ro[zi][k2], ro[zi + 1][k2], ro[zi + 1][k], ro[zi][k])).material_index = mat_idx
    for k in range(segs):
        k2 = (k + 1) % segs
        bm.faces.new((ri[-1][k], ro[-1][k], ro[-1][k2], ri[-1][k2])).material_index = mat_idx
        bm.faces.new((ro[0][k], ri[0][k], ri[0][k2], ro[0][k2])).material_index = mat_idx


def add_hd_mound(bm, cx, cy, rx, ry, h, mat_idx, seed=1.0, z_base=-0.12):
    res = bmesh.ops.create_uvsphere(
        bm, u_segments=32, v_segments=14, radius=1.0,
        matrix=Matrix.Translation((cx, cy, z_base)) @ Matrix.Diagonal((rx, ry, h, 1.0))
    )
    verts = res["verts"]
    for v in verts:
        if v.co.z < z_base - 0.03:
            v.co.z = z_base - 0.03
        for f in v.link_faces:
            f.material_index = mat_idx
    displace_verts_fbm([v for v in verts if v.co.z > z_base], amp=min(h * 0.35, 0.09), freq=2.4, seed=seed)


def add_hd_tire(bm, cx, cy, cz, r_maj=0.35, r_min=0.11, rot=(0.0, 0.0, 0.0), mat_idx=0, seed=0.0):
    segs, rsegs = 36, 18
    xf = Matrix.Translation((cx, cy, cz)) @ Euler(rot, "XYZ").to_matrix().to_4x4()
    rings = []
    for i in range(segs):
        a = 2.0 * math.pi * i / segs
        ca, sa = math.cos(a), math.sin(a)
        tread = 0.012 * math.sin(i * 6.0)
        sag = 1.0 - 0.08 * max(0.0, -sa) if abs(rot[0]) > 0.8 else 1.0
        ring = []
        for j in range(rsegs):
            b = 2.0 * math.pi * j / rsegs
            rr = r_maj * sag + (r_min + (tread if abs(math.cos(b)) > 0.55 else 0.0)) * math.cos(b)
            p = xf @ Vector((rr * ca, rr * sa, r_min * math.sin(b)))
            ring.append(bm.verts.new(p))
        rings.append(ring)
    for i in range(segs):
        i2 = (i + 1) % segs
        for j in range(rsegs):
            j2 = (j + 1) % rsegs
            bm.faces.new((rings[i][j], rings[i2][j], rings[i2][j2], rings[i][j2])).material_index = mat_idx


def add_lathe(bm, cx, cy, profile_rz, segs=24, mat_idx=0, disp=0.0, seed=0.0, cap_ends=True):
    rings = []
    for r, z in profile_rz:
        ring = []
        for k in range(segs):
            a = 2.0 * math.pi * k / segs
            ring.append(bm.verts.new((cx + r * math.cos(a), cy + r * math.sin(a), z)))
        rings.append(ring)
    all_v = [v for row in rings for v in row]
    if disp > 0.0:
        displace_verts_fbm(all_v, amp=disp, freq=4.5, seed=seed)
    new_faces = []
    for zi in range(len(rings) - 1):
        for k in range(segs):
            k2 = (k + 1) % segs
            f = bm.faces.new((rings[zi][k], rings[zi][k2], rings[zi + 1][k2], rings[zi + 1][k]))
            f.material_index = mat_idx
            new_faces.append(f)
    if cap_ends and len(rings) >= 2:
        # Cap start ring and end ring so every lathe vessel is a 100% watertight solid (zero see-through interiors!)
        vc0 = bm.verts.new((cx, cy, profile_rz[0][1]))
        vc1 = bm.verts.new((cx, cy, profile_rz[-1][1]))
        for k in range(segs):
            k2 = (k + 1) % segs
            f0 = bm.faces.new((rings[0][k2], rings[0][k], vc0))
            f0.material_index = mat_idx
            new_faces.append(f0)
            f1 = bm.faces.new((rings[-1][k], rings[-1][k2], vc1))
            f1.material_index = mat_idx
            new_faces.append(f1)
    bmesh.ops.recalc_face_normals(bm, faces=new_faces)


def add_helical_rope(bm, p0, p1, r_drum, r_rope, turns=10, mat_idx=0):
    pts = []
    n_pts = turns * 12
    v0, v1 = Vector(p0), Vector(p1)
    for i in range(n_pts + 1):
        t = i / n_pts
        ang = t * turns * 2.0 * math.pi
        p = v0.lerp(v1, t)
        pts.append(p + Vector((0.0, r_drum * math.cos(ang), r_drum * math.sin(ang))))
    for i in range(len(pts) - 1):
        add_cyl(bm, pts[i], pts[i + 1], r_rope, r_rope, segs=6, mat_idx=mat_idx, cap=False)


def add_tin_can(bm, cx, cy, cz, r=0.045, h=0.11, rot=(0.0, 0.0, 0.0), mat_idx=0, seed=0.0):
    xf = Matrix.Translation((cx, cy, cz)) @ Euler(rot, "XYZ").to_matrix().to_4x4()
    prof = [(0.005, -h * 0.5), (r, -h * 0.5), (r * 1.05, -h * 0.45), (r, -h * 0.15), (r * 1.03, 0.0),
            (r, h * 0.15), (r * 1.05, h * 0.45), (r, h * 0.5), (r * 0.85, h * 0.48), (0.005, h * 0.46)]
    rings = []
    segs = 14
    for rz, z in prof:
        ring = []
        for k in range(segs):
            a = 2.0 * math.pi * k / segs
            dent = 1.0 - 0.22 * max(0.0, math.sin(a * 2.0 + seed)) * (1.0 - abs(z / (h * 0.5)) * 0.7)
            ring.append(bm.verts.new(xf @ Vector((rz * dent * math.cos(a), rz * dent * math.sin(a), z))))
        rings.append(ring)
    for zi in range(len(rings) - 1):
        for k in range(segs):
            k2 = (k + 1) % segs
            bm.faces.new((rings[zi][k], rings[zi][k2], rings[zi + 1][k2], rings[zi + 1][k])).material_index = mat_idx


def add_burlap_sack_hd(bm, cx, cy, cz, rx, ry, rz, mat_idx, rope_mat, rot=(0.0, 0.0, 0.0), seed=0.0):
    """Organic slumped sack with wrinkled cloth folds and cinched rope neck."""
    xf = Matrix.Translation((cx, cy, cz)) @ Euler(rot, "XYZ").to_matrix().to_4x4()
    res = bmesh.ops.create_icosphere(bm, subdivisions=3, radius=1.0)
    verts = res["verts"]
    co = np.array([[v.co.x, v.co.y, v.co.z] for v in verts], dtype=np.float32)
    n = WH.fbm(co[:, 0] * 3.5 + seed, co[:, 1] * 3.5, co[:, 2] * 3.5, octaves=3)
    for k, v in enumerate(verts):
        p = v.co
        # Flatten bottom slightly, pinch one end for tied sack neck
        if p.z < -0.5:
            p.z = -0.5 + (p.z + 0.5) * 0.3
        cinch = 1.0 - 0.55 * math.exp(-((p.x - 0.72) ** 2) / 0.025)
        wrinkle = 0.06 * math.sin(math.atan2(p.y, p.z) * 7.0 + p.x * 4.0) * max(0.0, p.x - 0.2)
        q = Vector((p.x * rx * (1.0 + n[k] * 0.12),
                    p.y * ry * cinch * (1.0 + wrinkle + n[k] * 0.14),
                    p.z * rz * cinch * (1.0 + wrinkle + n[k] * 0.14)))
        v.co = xf @ q
    for v in verts:
        for f in v.link_faces:
            f.material_index = mat_idx
    # Rope tie around pinched neck
    add_hd_tire(bm, *(xf @ Vector((rx * 0.72, 0.0, 0.0))), r_maj=ry * 0.45, r_min=0.015, rot=(rot[0], rot[1] + 1.57, rot[2]), mat_idx=rope_mat)


def add_hay_bundle_hd(bm, cx, cy, cz, sx, sy, sz, mat_idx, rope_mat, rot=(0.0, 0.0, 0.0), seed=0.0):
    """Organic bulging hay/straw bundle with recessed twine cinch grooves."""
    xf = Matrix.Translation((cx, cy, cz)) @ Euler(rot, "XYZ").to_matrix().to_4x4()
    res = bmesh.ops.create_icosphere(bm, subdivisions=3, radius=1.0)
    verts = res["verts"]
    co = np.array([[v.co.x, v.co.y, v.co.z] for v in verts], dtype=np.float32)
    n = WH.fbm(co[:, 0] * 4.5 + seed, co[:, 1] * 4.5, co[:, 2] * 4.5, octaves=3)
    for k, v in enumerate(verts):
        p = v.co
        # Superellipsoid-like rounded bale with two twine cinch grooves at x = +-0.45
        cinch = 1.0 - 0.16 * (math.exp(-((p.x - 0.45) ** 2) / 0.012) + math.exp(-((p.x + 0.45) ** 2) / 0.012))
        q = Vector((p.x * sx * 0.5 * (1.0 + n[k] * 0.09),
                    p.y * sy * 0.5 * cinch * (1.0 + n[k] * 0.11),
                    p.z * sz * 0.5 * cinch * (1.0 + n[k] * 0.11)))
        if q.z < -sz * 0.44:
            q.z = -sz * 0.44
        v.co = xf @ q
    for v in verts:
        for f in v.link_faces:
            f.material_index = mat_idx
    for bx in (-sx * 0.225, sx * 0.225):
        add_hd_tire(bm, *(xf @ Vector((bx, 0.0, 0.0))), r_maj=max(sy, sz) * 0.38, r_min=0.010, rot=(rot[0], rot[1] + 1.57, rot[2]), mat_idx=rope_mat)


def assign_box_uv(me, scale=0.55):
    uv = me.uv_layers.get("UVMap") or me.uv_layers.new(name="UVMap")
    uvd = uv.data
    verts = me.vertices
    for poly in me.polygons:
        n = poly.normal
        ax, ay, az = abs(n.x), abs(n.y), abs(n.z)
        for li in poly.loop_indices:
            co = verts[me.loops[li].vertex_index].co
            if az >= ax and az >= ay:
                uvd[li].uv = (co.x * scale, co.y * scale)
            elif ax >= ay:
                uvd[li].uv = (co.y * scale, co.z * scale)
            else:
                uvd[li].uv = (co.x * scale, co.z * scale)


# ---------------------------------------------------------------------------------------------------------------------
# Cycles HIP GPU PBR Texture Baker (Triplanar 2K Poly Haven + AO + Pointiness Edge Wear + Dirt/Dust)

_MAT_TEX_MAP = {
    "Bamiyan_Mudbrick": ("Bamiyan_ClayPlaster", (0.78, 0.68, 0.56), 0.85, 0.0),
    "Bamiyan_Whitewash": ("Cave_Sandstone", (1.12, 1.09, 1.04), 0.85, 0.0),
    "Bamiyan_Sandstone": ("Cave_Sandstone", (0.80, 0.68, 0.54), 0.85, 0.0),
    "Bamiyan_Wood": ("Bamiyan_WeatheredPlanks", (0.84, 0.78, 0.70), 0.85, 0.0),
    "Bamiyan_Cloth_Green": ("Bamiyan_Burlap", (0.16, 0.38, 0.20), 0.90, 0.0),
    "Bamiyan_Cloth_Crimson": ("Bamiyan_Burlap", (0.52, 0.16, 0.14), 0.90, 0.0),
    "Bamiyan_Rug": ("Bamiyan_RugFabric", (0.82, 0.62, 0.56), 0.90, 0.0),
    "Bamiyan_Reed": ("Bamiyan_ReedThatch", (0.94, 0.86, 0.68), 0.88, 0.0),
    "Bamiyan_Metal": ("Bamiyan_RustMetal", (0.45, 0.43, 0.40), 0.55, 0.65),
    "Bamiyan_Rust": ("Bamiyan_RustCoarse", (0.88, 0.80, 0.74), 0.70, 0.35),
    "Bamiyan_Rubber": ("Bamiyan_Rubber", (0.20, 0.20, 0.21), 0.88, 0.0),
    "Bamiyan_Plastic_Blue": ("Bamiyan_RustMetal", (0.16, 0.36, 0.60), 0.50, 0.0),
    "Bamiyan_Cardboard": ("Bamiyan_Burlap", (0.82, 0.72, 0.56), 0.90, 0.0),
    "Bamiyan_Ash": ("Bamiyan_AshGround", (0.22, 0.20, 0.19), 0.95, 0.0),
    "Bamiyan_Straw": ("Bamiyan_ReedThatch", (0.96, 0.86, 0.64), 0.88, 0.0),
}


def _setup_cycles_hip():
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    prefs = bpy.context.preferences.addons["cycles"].preferences
    prefs.compute_device_type = "HIP"
    prefs.refresh_devices()
    has_gpu = False
    for d in prefs.devices:
        d.use = (d.type == "HIP")
        if d.use:
            has_gpu = True
    scene.cycles.device = "GPU" if has_gpu else "CPU"
    scene.cycles.samples = 16
    scene.cycles.use_denoising = False


def _build_triplanar_bake_mat(mat, mname, bake_target_img, tex_scale=1.2, ao_dist=0.35, use_ground_dirt=True):
    base, tint, rough, metal = _MAT_TEX_MAP.get(mname, ("Bamiyan_ClayPlaster", (0.8, 0.7, 0.6), 0.85, 0.0))
    tdir = CAVE_TEX_DIR if base == "Cave_Sandstone" else TEX_DIR
    bcr_path = os.path.join(tdir, base + "_BCR.tif")
    nmo_path = os.path.join(tdir, base + "_NMO.tif")

    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.inputs["Metallic"].default_value = metal
    bsdf.inputs["Roughness"].default_value = rough
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])

    # Triplanar (box-projected) object coordinates scaled cleanly to object size
    tex_coord = nt.nodes.new("ShaderNodeTexCoord")
    mapping = nt.nodes.new("ShaderNodeMapping")
    mapping.inputs["Scale"].default_value = (tex_scale, tex_scale, tex_scale)
    nt.links.new(tex_coord.outputs["Object"], mapping.inputs["Vector"])

    geom = nt.nodes.new("ShaderNodeNewGeometry")

    # Specialized procedural high-detail surface shaders for food & hammered metal
    if mname == "Food_Melon":
        wave = nt.nodes.new("ShaderNodeTexWave")
        wave.wave_type = "BANDS"
        wave.inputs["Scale"].default_value = 7.5
        wave.inputs["Distortion"].default_value = 3.2
        wave.inputs["Detail"].default_value = 4.0
        nt.links.new(tex_coord.outputs["Object"], wave.inputs["Vector"])
        ramp = nt.nodes.new("ShaderNodeValToRGB")
        ramp.color_ramp.elements[0].position = 0.28
        ramp.color_ramp.elements[0].color = (0.04, 0.16, 0.03, 1.0)
        ramp.color_ramp.elements[1].position = 0.72
        ramp.color_ramp.elements[1].color = (0.28, 0.46, 0.14, 1.0)
        nt.links.new(wave.outputs["Fac"], ramp.inputs["Fac"])
        base_col_out = ramp.outputs["Color"]
    elif mname == "Food_Naan":
        n_crust = nt.nodes.new("ShaderNodeTexNoise")
        n_crust.inputs["Scale"].default_value = 24.0
        n_crust.inputs["Detail"].default_value = 10.0
        n_crust.inputs["Roughness"].default_value = 0.65
        nt.links.new(tex_coord.outputs["Object"], n_crust.inputs["Vector"])
        ramp = nt.nodes.new("ShaderNodeValToRGB")
        ramp.color_ramp.elements[0].position = 0.30
        ramp.color_ramp.elements[0].color = (0.28, 0.14, 0.04, 1.0)  # blistered toasted spots
        e_mid = ramp.color_ramp.elements.new(0.55)
        e_mid.color = (0.72, 0.48, 0.20, 1.0)                        # golden baked crust
        ramp.color_ramp.elements[2].position = 0.80
        ramp.color_ramp.elements[2].color = (0.88, 0.68, 0.38, 1.0)
        nt.links.new(n_crust.outputs["Fac"], ramp.inputs["Fac"])
        base_col_out = ramp.outputs["Color"]
    elif mname == "Food_Rice":
        vor = nt.nodes.new("ShaderNodeTexVoronoi")
        vor.inputs["Scale"].default_value = 110.0
        nt.links.new(tex_coord.outputs["Object"], vor.inputs["Vector"])
        ramp = nt.nodes.new("ShaderNodeValToRGB")
        ramp.color_ramp.elements[0].position = 0.15
        ramp.color_ramp.elements[0].color = (0.62, 0.38, 0.12, 1.0)  # saffron/caramelized grain
        ramp.color_ramp.elements[1].position = 0.75
        ramp.color_ramp.elements[1].color = (0.94, 0.84, 0.56, 1.0)  # basmati rice
        nt.links.new(vor.outputs["Distance"], ramp.inputs["Fac"])
        base_col_out = ramp.outputs["Color"]
    else:
        img_bcr = bpy.data.images.load(bcr_path, check_existing=True)
        tex_bcr = nt.nodes.new("ShaderNodeTexImage")
        tex_bcr.image = img_bcr
        tex_bcr.projection = "BOX"
        tex_bcr.projection_blend = 0.35
        nt.links.new(mapping.outputs["Vector"], tex_bcr.inputs["Vector"])

        tint_mix = nt.nodes.new("ShaderNodeMix")
        tint_mix.data_type = "RGBA"
        tint_mix.blend_type = "MULTIPLY"
        tint_mix.inputs["Factor"].default_value = 1.0
        tint_mix.inputs[7].default_value = (tint[0], tint[1], tint[2], 1.0)
        nt.links.new(tex_bcr.outputs["Color"], tint_mix.inputs[6])
        base_col_out = tint_mix.outputs[2]

    # Cycles Ambient Occlusion crevice darkening
    ao = nt.nodes.new("ShaderNodeAmbientOcclusion")
    ao.samples = 8
    ao.inputs["Distance"].default_value = ao_dist
    nt.links.new(base_col_out, ao.inputs["Color"])

    ao_ramp = nt.nodes.new("ShaderNodeValToRGB")
    ao_ramp.color_ramp.elements[0].position = 0.10
    ao_ramp.color_ramp.elements[0].color = (0.50, 0.46, 0.42, 1.0)
    ao_ramp.color_ramp.elements[1].position = 0.88
    ao_ramp.color_ramp.elements[1].color = (1.0, 1.0, 1.0, 1.0)
    nt.links.new(ao.outputs["AO"], ao_ramp.inputs["Fac"])

    ao_mult = nt.nodes.new("ShaderNodeMix")
    ao_mult.data_type = "RGBA"
    ao_mult.blend_type = "MULTIPLY"
    ao_mult.inputs["Factor"].default_value = 0.72
    nt.links.new(base_col_out, ao_mult.inputs[6])
    nt.links.new(ao_ramp.outputs["Color"], ao_mult.inputs[7])

    # Geometry Pointiness edge wear
    pt_ramp = nt.nodes.new("ShaderNodeValToRGB")
    pt_ramp.color_ramp.elements[0].position = 0.52
    pt_ramp.color_ramp.elements[0].color = (0.0, 0.0, 0.0, 1.0)
    pt_ramp.color_ramp.elements[1].position = 0.64
    pt_ramp.color_ramp.elements[1].color = (0.24, 0.21, 0.18, 1.0)
    nt.links.new(geom.outputs["Pointiness"], pt_ramp.inputs["Fac"])

    edge_add = nt.nodes.new("ShaderNodeMix")
    edge_add.data_type = "RGBA"
    edge_add.blend_type = "SCREEN"
    edge_add.inputs["Factor"].default_value = 0.30
    nt.links.new(ao_mult.outputs[2], edge_add.inputs[6])
    nt.links.new(pt_ramp.outputs["Color"], edge_add.inputs[7])

    col_after_dirt = edge_add.outputs[2]
    if use_ground_dirt and not mname.startswith("Food_"):
        sep_xyz = nt.nodes.new("ShaderNodeSeparateXYZ")
        nt.links.new(geom.outputs["Position"], sep_xyz.inputs["Vector"])
        z_ramp = nt.nodes.new("ShaderNodeValToRGB")
        z_ramp.color_ramp.elements[0].position = 0.0
        z_ramp.color_ramp.elements[0].color = (0.22, 0.22, 0.22, 1.0)
        z_ramp.color_ramp.elements[1].position = 0.18
        z_ramp.color_ramp.elements[1].color = (0.0, 0.0, 0.0, 1.0)
        nt.links.new(sep_xyz.outputs["Z"], z_ramp.inputs["Fac"])

        dirt_mix = nt.nodes.new("ShaderNodeMix")
        dirt_mix.data_type = "RGBA"
        dirt_mix.blend_type = "MIX"
        dirt_mix.inputs[7].default_value = (0.44, 0.36, 0.28, 1.0)
        nt.links.new(z_ramp.outputs["Color"], dirt_mix.inputs["Factor"])
        nt.links.new(edge_add.outputs[2], dirt_mix.inputs[6])
        col_after_dirt = dirt_mix.outputs[2]

    # Multi-scale 3D grunge/weathering variation
    grunge = nt.nodes.new("ShaderNodeTexNoise")
    grunge.inputs["Scale"].default_value = 4.2 * tex_scale
    grunge.inputs["Detail"].default_value = 8.0
    grunge.inputs["Roughness"].default_value = 0.65
    nt.links.new(geom.outputs["Position"], grunge.inputs["Vector"])
    g_ramp = nt.nodes.new("ShaderNodeValToRGB")
    g_ramp.color_ramp.elements[0].position = 0.28
    g_ramp.color_ramp.elements[0].color = (0.80, 0.77, 0.73, 1.0)
    g_ramp.color_ramp.elements[1].position = 0.72
    g_ramp.color_ramp.elements[1].color = (1.10, 1.08, 1.05, 1.0)
    nt.links.new(grunge.outputs["Fac"], g_ramp.inputs["Fac"])

    g_mult = nt.nodes.new("ShaderNodeMix")
    g_mult.data_type = "RGBA"
    g_mult.blend_type = "MULTIPLY"
    g_mult.inputs["Factor"].default_value = 0.50 if mname.startswith("Food_") else 0.65
    nt.links.new(col_after_dirt, g_mult.inputs[6])
    nt.links.new(g_ramp.outputs["Color"], g_mult.inputs[7])
    nt.links.new(g_mult.outputs[2], bsdf.inputs["Base Color"])

    # Normal map from 2K NMO (reconstruct Blue=1.0 since Enfusion NMO stores Metalness in B!)
    if mname == "Food_Rice":
        bump = nt.nodes.new("ShaderNodeBump")
        bump.inputs["Strength"].default_value = 0.45
        bump.inputs["Distance"].default_value = 0.004
        nt.links.new(vor.outputs["Distance"], bump.inputs["Height"])
        nt.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])
    elif os.path.exists(nmo_path):
        img_nmo = bpy.data.images.load(nmo_path, check_existing=True)
        img_nmo.colorspace_settings.name = "Non-Color"
        tex_nmo = nt.nodes.new("ShaderNodeTexImage")
        tex_nmo.image = img_nmo
        tex_nmo.projection = "BOX"
        tex_nmo.projection_blend = 0.35
        nt.links.new(mapping.outputs["Vector"], tex_nmo.inputs["Vector"])
        sep_n = nt.nodes.new("ShaderNodeSeparateColor")
        comb_n = nt.nodes.new("ShaderNodeCombineColor")
        comb_n.inputs["Blue"].default_value = 1.0
        nt.links.new(tex_nmo.outputs["Color"], sep_n.inputs["Color"])
        nt.links.new(sep_n.outputs["Red"], comb_n.inputs["Red"])
        nt.links.new(sep_n.outputs["Green"], comb_n.inputs["Green"])
        nmap = nt.nodes.new("ShaderNodeNormalMap")
        nmap.inputs["Strength"].default_value = 1.15
        nt.links.new(comb_n.outputs["Color"], nmap.inputs["Color"])
        nt.links.new(nmap.outputs["Normal"], bsdf.inputs["Normal"])

    # Bake target node (active & selected)
    bake_node = nt.nodes.new("ShaderNodeTexImage")
    bake_node.image = bake_target_img
    nt.nodes.active = bake_node
    bake_node.select = True
    return bake_node


def bake_prop_pbr(ob, name, res=2048):
    """Unwraps object to clean 0..1 UV atlas, bakes Cycles BCR + NMO (with real Roughness), saves TIFs & .emat."""
    _setup_cycles_hip()
    me = ob.data
    bpy.context.view_layer.objects.active = ob
    bpy.ops.object.select_all(action="DESELECT")
    ob.select_set(True)

    # Auto-scale triplanar texture density & AO distance based on prop bounding box
    max_dim = max(ob.dimensions.x, ob.dimensions.y, ob.dimensions.z, 0.25)
    tex_scale = max(1.1, min(6.0, 2.4 / max_dim))
    ao_dist = min(0.35, max(0.08, max_dim * 0.22))
    use_ground_dirt = (max_dim >= 0.75) and not name.startswith("Bamiyan_Food_")

    # Clean 0..1 UV atlas via Smart UV Project (tighter angle limit + clean margin -> zero seams)
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.uv.smart_project(angle_limit=math.radians(55.0), island_margin=0.008, scale_to_bounds=True)
    bpy.ops.object.mode_set(mode="OBJECT")

    bcr_img = bpy.data.images.new(name + "_BCR", width=res, height=res, alpha=True)
    nrm_img = bpy.data.images.new(name + "_NRM", width=res, height=res, alpha=False)
    rgh_img = bpy.data.images.new(name + "_RGH", width=res, height=res, alpha=False)
    nrm_img.colorspace_settings.name = "Non-Color"
    rgh_img.colorspace_settings.name = "Non-Color"

    bake_nodes = []
    for mat in me.materials:
        if mat:
            bake_nodes.append(_build_triplanar_bake_mat(mat, mat.name, bcr_img, tex_scale=tex_scale, ao_dist=ao_dist, use_ground_dirt=use_ground_dirt))

    # 1) Bake Diffuse Color only
    bpy.context.scene.cycles.bake_type = "DIFFUSE"
    bpy.context.scene.render.bake.use_pass_direct = False
    bpy.context.scene.render.bake.use_pass_indirect = False
    bpy.context.scene.render.bake.use_pass_color = True
    bpy.context.scene.render.bake.margin = 8
    bpy.ops.object.bake(type="DIFFUSE")

    # 2) Bake Tangent Space Normal
    for bn in bake_nodes:
        bn.image = nrm_img
    bpy.context.scene.cycles.bake_type = "NORMAL"
    bpy.context.scene.render.bake.normal_space = "TANGENT"
    bpy.ops.object.bake(type="NORMAL")

    # 3) Bake Roughness
    for bn in bake_nodes:
        bn.image = rgh_img
    bpy.context.scene.cycles.bake_type = "ROUGHNESS"
    bpy.ops.object.bake(type="ROUGHNESS")

    # Exact Enfusion MatPBRBasic packing:
    #   BCR: RGB = BaseColor, A = Roughness
    #   NMO: R = Normal.X, G = 1.0 - Normal.Y (DirectX), B = Metalness, A = AO (1.0)
    bcr_px = np.array(bcr_img.pixels[:], dtype=np.float32).reshape(res, res, 4)
    px = np.array(nrm_img.pixels[:], dtype=np.float32).reshape(res, res, 4)
    rgh = np.array(rgh_img.pixels[:], dtype=np.float32).reshape(res, res, 4)[:, :, 0]
    bcr_px[:, :, 3] = np.clip(rgh, 0.18, 0.98)
    bcr_img.pixels.foreach_set(bcr_px.ravel())
    bcr_path = os.path.join(BAKED_TEX_DIR, name + "_BCR.tif")
    bcr_img.filepath_raw = bcr_path
    bcr_img.file_format = "TIFF"
    bcr_img.save()

    px[:, :, 1] = 1.0 - px[:, :, 1]
    px[:, :, 2] = 0.0
    px[:, :, 3] = 1.0
    nmo_img = bpy.data.images.new(name + "_NMO", width=res, height=res, alpha=True)
    nmo_img.colorspace_settings.name = "Non-Color"
    nmo_img.pixels.foreach_set(px.ravel())
    nmo_path = os.path.join(BAKED_TEX_DIR, name + "_NMO.tif")
    nmo_img.filepath_raw = nmo_path
    nmo_img.file_format = "TIFF"
    nmo_img.save()

    # Replace material slots with single baked material pointing to <name>_Baked.emat
    emat_name = name + "_Baked"
    bcr_ref = tex_ref("Assets/Props/Bamiyan/Textures/Baked", name + "_BCR.edds")
    nmo_ref = tex_ref("Assets/Props/Bamiyan/Textures/Baked", name + "_NMO.edds")
    emat_content = f'MatPBRBasic {{\n Color 1 1 1 1\n MetalnessScale 1.0\n RoughnessScale 1.0\n BCRMap "{bcr_ref}"\n NMOMap "{nmo_ref}"\n}}\n'
    ep = os.path.join(DATA_DIR, emat_name + ".emat")
    with open(ep, "w", newline="\n", encoding="utf-8") as f:
        f.write(emat_content)
    if not os.path.exists(ep + ".meta"):
        with open(ep + ".meta", "w", newline="\n", encoding="utf-8") as f:
            f.write(meta_text(guid("emat." + emat_name), "Assets/Props/Bamiyan/Data/%s.emat" % emat_name, "EMATResourceClass"))

    me.materials.clear()
    me.materials.append(bpy.data.materials.new(emat_name))
    for poly in me.polygons:
        poly.material_index = 0
    print(f"BAKED {res}px PBR for {name}")


# ---------------------------------------------------------------------------------------------------------------------
# 5 Hero Props / Buildings (High Detail, Organic Sculpted Geometry)

def build_wellhead(name, deep_shaft=False):
    rng = random.Random(101)
    bm_vis, bm_col = bmesh.new(), bmesh.new()
    me = bpy.data.meshes.new(name + "_LOD0")
    m_mud = get_mat_idx(me, "Bamiyan_Mudbrick")
    m_sand = get_mat_idx(me, "Bamiyan_Sandstone")
    m_wood = get_mat_idx(me, "Bamiyan_Wood")
    m_metal = get_mat_idx(me, "Bamiyan_Metal")
    m_straw = get_mat_idx(me, "Bamiyan_Straw")

    r_in, r_out = 1.05, 1.48
    z_bot = -6.0 if deep_shaft else -0.60
    add_ring_wall_hd(bm_vis, 0.0, 0.0, z_bot, 0.44, r_in, r_out, segs=48, z_segs=(18 if deep_shaft else 6), mat_idx=m_mud, disp=0.032, seed=1.1, skip_portal=deep_shaft)
    add_ring_wall_hd(bm_col, 0.0, 0.0, z_bot, 0.62, r_in, r_out, segs=24, z_segs=(12 if deep_shaft else 2), mat_idx=0, skip_portal=deep_shaft)

    # 22 irregular hand-laid sandstone coping boulders + chinking stones
    n_blocks = 22
    for k in range(n_blocks):
        a = 2.0 * math.pi * k / n_blocks + rng.uniform(-0.04, 0.04)
        r_mid = (r_in + r_out) * 0.5 + rng.uniform(-0.03, 0.03)
        add_rock(bm_vis, r_mid * math.cos(a), r_mid * math.sin(a), 0.50 + rng.uniform(-0.02, 0.02),
                 0.26, 0.20, 0.11, m_sand, rot=(rng.uniform(-0.06, 0.06), rng.uniform(-0.06, 0.06), a),
                 detail=2, angular=0.32, flat_z=0.65, seed=k * 3.1)

    # High-detail excavated spoil berm + scattered cobbles
    segs = 48
    r_rings = [1.42, 1.65, 1.98, 2.30, 2.65, 2.95]
    z_rings = [0.24, 0.19, 0.09, -0.08, -0.28, -0.58]
    rings = []
    for ri, (rr, zz) in enumerate(zip(r_rings, z_rings)):
        ring = []
        for k in range(segs):
            a = 2.0 * math.pi * k / segs
            wob = 1.0 + 0.15 * math.sin(a * 3 + ri * 0.6) + 0.08 * math.cos(a * 5 - 0.5)
            ring.append(bm_vis.verts.new((rr * wob * math.cos(a), rr * wob * math.sin(a), zz)))
        rings.append(ring)
    displace_verts_fbm([v for r in rings for v in r], amp=0.05, freq=1.8, seed=7.7)
    for ri in range(len(r_rings) - 1):
        for k in range(segs):
            k2 = (k + 1) % segs
            bm_vis.faces.new((rings[ri][k], rings[ri + 1][k], rings[ri + 1][k2], rings[ri][k2])).material_index = m_mud
    for k in range(18):
        a = rng.uniform(0, 6.28)
        rr = rng.uniform(1.55, 2.20)
        z_berm = 0.22 - (rr - 1.42) * 0.30
        add_rock(bm_vis, rr * math.cos(a), rr * math.sin(a), z_berm - 0.02, rng.uniform(0.08, 0.16), rng.uniform(0.07, 0.14), 0.07,
                 m_sand, rot=(rng.uniform(-0.2, 0.2), rng.uniform(-0.2, 0.2), a), detail=1, angular=0.4, seed=k * 5.2)

    # Gnarled poplar A-frame winch + rope lashings + helical rope + slatted bucket
    for sx in (-1.25, 1.25):
        add_gnarled_log(bm_vis, (sx, -0.78, 0.40), (sx * 0.85, 0.0, 2.06), 0.085, 0.058, segs=12, rings=8, bend=0.03, mat_idx=m_wood, seed=sx)
        add_gnarled_log(bm_vis, (sx, 0.78, 0.40), (sx * 0.85, 0.0, 2.06), 0.085, 0.058, segs=12, rings=8, bend=0.03, mat_idx=m_wood, seed=sx + 5)
        add_cyl(bm_col, (sx, -0.78, 0.42), (sx * 0.85, 0.0, 2.06), 0.08, 0.07, segs=6, mat_idx=0)
        add_cyl(bm_col, (sx, 0.78, 0.42), (sx * 0.85, 0.0, 2.06), 0.08, 0.07, segs=6, mat_idx=0)
        add_helical_rope(bm_vis, (sx * 0.86, -0.06, 1.94), (sx * 0.86, 0.06, 2.04), 0.08, 0.012, turns=4, mat_idx=m_straw)
    add_gnarled_log(bm_vis, (-1.28, 0.0, 1.98), (1.28, 0.0, 1.98), 0.068, 0.064, segs=12, rings=8, bend=0.015, mat_idx=m_wood, seed=9.1)
    add_cyl(bm_vis, (-0.58, 0.0, 1.98), (0.58, 0.0, 1.98), 0.135, 0.135, segs=18, mat_idx=m_wood)
    add_helical_rope(bm_vis, (-0.42, 0.0, 1.98), (0.42, 0.0, 1.98), 0.142, 0.018, turns=10, mat_idx=m_straw)
    add_cyl(bm_vis, (1.25, 0.0, 1.98), (1.44, 0.0, 1.98), 0.025, 0.025, segs=10, mat_idx=m_metal)
    add_cyl(bm_vis, (1.44, 0.0, 1.98), (1.44, 0.0, 1.70), 0.022, 0.022, segs=10, mat_idx=m_metal)
    add_cyl(bm_vis, (1.44, 0.0, 1.70), (1.62, 0.0, 1.70), 0.026, 0.026, segs=10, mat_idx=m_wood)
    if deep_shaft:
        # Snapped, frayed dangling rope (no bucket) for tunnel entrance
        add_gnarled_log(bm_vis, (0.0, 0.0, 1.98), (0.04, -0.05, 1.16), 0.018, 0.016, segs=8, rings=8, bend=0.05, knot=0.003, mat_idx=m_straw, seed=77)
        for fi, (fx, fy) in enumerate([(-0.04, -0.03), (0.05, 0.02), (0.0, 0.05)]):
            add_gnarled_log(bm_vis, (0.04, -0.05, 1.17), (0.04 + fx, -0.05 + fy, 1.04), 0.009, 0.003, segs=6, rings=3, bend=0.02, knot=0.001, mat_idx=m_straw, seed=78 + fi)
    else:
        add_cyl(bm_vis, (0.0, 0.0, 1.98), (0.0, 0.0, 1.02), 0.018, 0.018, segs=8, mat_idx=m_straw)
        add_lathe(bm_vis, 0.0, 0.0, [(0.01, 0.70), (0.12, 0.70), (0.15, 1.02), (0.13, 1.02), (0.105, 0.72), (0.01, 0.72)], segs=18, mat_idx=m_wood)
        add_ring_wall_hd(bm_vis, 0.0, 0.0, 0.75, 0.78, 0.125, 0.135, segs=18, z_segs=1, mat_idx=m_metal)
        add_ring_wall_hd(bm_vis, 0.0, 0.0, 0.94, 0.97, 0.144, 0.154, segs=18, z_segs=1, mat_idx=m_metal)

    if deep_shaft:
        # Bottom chamber floor (-6.0m) + TT_ standard tunnel corridor stub along -Y (y=-1.05..-4.20) + Empty socket "1"
        TT_INNER = [(-0.7, 0.0), (0.7, 0.0), (0.74, 0.8), (0.7, 1.4), (0.56, 1.78), (0.32, 2.02), (0.0, 2.1),
                    (-0.32, 2.02), (-0.56, 1.78), (-0.7, 1.4), (-0.74, 0.8)]
        TT_OUTER = [(-1.30, -0.60), (1.30, -0.60), (1.34, 0.8), (1.30, 1.55), (1.05, 2.15), (0.55, 2.55), (0.0, 2.70),
                    (-0.55, 2.55), (-1.05, 2.15), (-1.30, 1.55), (-1.34, 0.8)]
        TT_SLEEVE_A = [(-1.20, -0.50), (1.20, -0.50), (1.24, 0.8), (1.20, 1.48), (0.96, 2.06), (0.48, 2.45), (0.0, 2.60),
                       (-0.48, 2.45), (-0.96, 2.06), (-1.20, 1.48), (-1.24, 0.8)]
        TT_SLEEVE_B = [(-1.60, -0.90), (1.60, -0.90), (1.64, 0.8), (1.60, 1.70), (1.25, 2.42), (0.70, 2.85), (0.0, 3.00),
                       (-0.70, 2.85), (-1.25, 2.42), (-1.60, 1.70), (-1.64, 0.8)]

        def sweep_tt_ring(bm_t, y_vals, prof_in, prof_out, z_off=-6.0, mat_in=m_mud, mat_out=m_mud):
            n_p = len(prof_in)
            in_rings, out_rings = [], []
            for yv in y_vals:
                in_rings.append([bm_t.verts.new((px, yv, pz + z_off)) for px, pz in prof_in])
                out_rings.append([bm_t.verts.new((px, yv, pz + z_off)) for px, pz in prof_out])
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

        # Chamber floor slab at z = -6.0
        add_hd_box(bm_vis, 0.0, 0.0, -6.25, 2.95, 2.95, 0.50, m_mud, cuts=2, bevel=0.02, disp=0.015, seed=711)
        add_hd_box(bm_col, 0.0, 0.0, -6.25, 2.95, 2.95, 0.50, 0, cuts=0, bevel=0)
        # Tunnel corridor stub from shaft wall (y=-0.95) to TT socket opening (y=-4.20)
        sweep_tt_ring(bm_vis, [-0.95, -1.80, -2.80, -3.60, -4.20], TT_INNER, TT_OUTER, z_off=-6.0, mat_in=m_mud, mat_out=m_mud)
        sweep_tt_ring(bm_col, [-0.95, -4.20], TT_INNER, TT_OUTER, z_off=-6.0, mat_in=0, mat_out=0)
        # Overlapping TT sleeve at y = -4.20 +- 0.25
        sweep_tt_ring(bm_vis, [-3.95, -4.45], TT_SLEEVE_A, TT_SLEEVE_B, z_off=-6.0, mat_in=m_mud, mat_out=m_mud)
        # Timber portal frame inside opening (y = -4.05..-4.19)
        for sx in (-0.68, 0.68):
            add_hd_box(bm_vis, sx, -4.12, -5.05, 0.12, 0.14, 1.90, m_wood, cuts=1, bevel=0.008)
        add_hd_box(bm_vis, 0.0, -4.12, -4.02, 1.48, 0.14, 0.12, m_wood, cuts=1, bevel=0.008)

        # Full-depth wooden ladder from bottom chamber floor (-6.0m) up to wellhead rim (+0.65m)
        for lx in (-0.26, 0.26):
            add_gnarled_log(bm_vis, (lx, 0.88, -6.0), (lx, 0.88, 0.65), 0.036, 0.034, segs=8, rings=10, bend=0.008, mat_idx=m_wood, seed=lx)
            add_cyl(bm_col, (lx, 0.88, -6.0), (lx, 0.88, 0.65), 0.04, 0.04, segs=6, mat_idx=0)
        z_rung = -5.70
        while z_rung <= 0.50:
            add_cyl(bm_vis, (-0.26, 0.88, z_rung), (0.26, 0.88, z_rung), 0.025, 0.025, segs=8, mat_idx=m_wood)
            add_cyl(bm_col, (-0.26, 0.88, z_rung), (0.26, 0.88, z_rung), 0.03, 0.03, segs=6, mat_idx=0)
            z_rung += 0.34
    return bm_vis, bm_col, me


def build_ziyarat(name):
    rng = random.Random(201)
    bm_vis, bm_col = bmesh.new(), bmesh.new()
    me = bpy.data.meshes.new(name + "_LOD0")
    m_white = get_mat_idx(me, "Bamiyan_Whitewash")
    m_sand = get_mat_idx(me, "Bamiyan_Sandstone")
    m_wood = get_mat_idx(me, "Bamiyan_Wood")
    m_ash = get_mat_idx(me, "Bamiyan_Ash")
    m_green = get_mat_idx(me, "Bamiyan_Cloth_Green")
    m_red = get_mat_idx(me, "Bamiyan_Cloth_Crimson")

    # Irregular dry-stone plinth platform (fractured river boulders)
    for k in range(28):
        ang = 2.0 * math.pi * k / 28.0
        rr = 1.05 + rng.uniform(-0.08, 0.08)
        add_rock(bm_vis, rr * math.cos(ang), rr * math.sin(ang), 0.14 + rng.uniform(-0.03, 0.04),
                 rng.uniform(0.24, 0.36), rng.uniform(0.20, 0.30), rng.uniform(0.14, 0.22),
                 m_sand, rot=(rng.uniform(-0.1, 0.1), rng.uniform(-0.1, 0.1), ang), detail=2, angular=0.35, flat_z=0.65, seed=k * 2.3)
    add_hd_mound(bm_vis, 0.0, 0.0, 1.35, 1.35, 0.26, m_sand, seed=202, z_base=0.10)
    add_hd_box(bm_col, 0.0, 0.0, 0.05, 2.30, 2.30, 0.65, 0, cuts=0, bevel=0.0)

    # Battered (tapered) hand-plastered mudbrick shrine body (wider at base, tapering inward)
    segs_w = 24
    z_levels = [(0.22, 0.98), (0.65, 0.94), (1.15, 0.89), (1.68, 0.85), (1.92, 0.84)]
    rings = []
    for zi, (zz, half_w) in enumerate(z_levels):
        ring = []
        for k in range(segs_w):
            # Superellipse square-ish profile with rounded hand-plastered corners
            a = 2.0 * math.pi * k / segs_w
            ca, sa = math.cos(a), math.sin(a)
            p = 4.5
            r_sq = (abs(ca) ** p + abs(sa) ** p) ** (-1.0 / p)
            ring.append(bm_vis.verts.new((half_w * r_sq * ca, half_w * r_sq * sa, zz)))
        rings.append(ring)
    displace_verts_fbm([v for r in rings for v in r], amp=0.025, freq=2.8, seed=11.5)
    for zi in range(len(rings) - 1):
        for k in range(segs_w):
            k2 = (k + 1) % segs_w
            bm_vis.faces.new((rings[zi][k], rings[zi][k2], rings[zi + 1][k2], rings[zi + 1][k])).material_index = m_white
    # Solid bottom & roof cap on battered shrine body so corners have zero gaps
    bm_vis.faces.new(rings[0]).material_index = m_white
    bm_vis.faces.new(list(reversed(rings[-1]))).material_index = m_white
    # Recessed pointed-arch candle niche + soot interior + clay lamp + mounted ibex horns
    for sx in (-0.28, 0.28):
        add_hd_box(bm_vis, sx, -0.90, 0.98, 0.14, 0.14, 0.56, m_white, cuts=2, bevel=0.025, disp=0.012, seed=14 + sx)
    add_hd_box(bm_vis, 0.0, -0.90, 1.32, 0.70, 0.14, 0.16, m_white, cuts=2, bevel=0.025, disp=0.012, seed=15)
    add_hd_box(bm_vis, 0.0, -0.84, 1.00, 0.42, 0.08, 0.48, m_ash, cuts=2, bevel=0.015, disp=0.008, seed=16)
    add_lathe(bm_vis, 0.0, -0.91, [(0.01, 0.72), (0.06, 0.72), (0.07, 0.79), (0.03, 0.81)], segs=12, mat_idx=m_sand)
    # Curved ibex/ram horns mounted above niche
    for sgn in (-1.0, 1.0):
        add_gnarled_log(bm_vis, (sgn * 0.05, -0.96, 1.48), (sgn * 0.34, -1.04, 1.72), 0.030, 0.010, segs=8, rings=6, bend=0.18, mat_idx=m_sand, seed=18 + sgn)
    add_hd_box(bm_col, 0.0, 0.0, 1.12, 1.85, 1.85, 1.55, 0, cuts=0, bevel=0.0)

    # Stepped drum (wider r_out=0.86 to overlap roof corners) + pointed Afghan mud dome + metal tugh finial
    add_ring_wall_hd(bm_vis, 0.0, 0.0, 1.84, 2.04, 0.55, 0.86, segs=28, z_segs=2, mat_idx=m_white, disp=0.018, seed=20.0)
    add_lathe(bm_vis, 0.0, 0.0, [
        (0.76, 2.02), (0.74, 2.22), (0.62, 2.45), (0.42, 2.66), (0.18, 2.82), (0.02, 2.90)
    ], segs=28, mat_idx=m_white, disp=0.022, seed=21.0)
    add_gnarled_log(bm_vis, (0.0, 0.0, 2.84), (0.02, 0.01, 3.30), 0.03, 0.012, segs=8, rings=4, bend=0.01, mat_idx=m_wood, seed=22)
    add_lathe(bm_vis, 0.02, 0.01, [(0.01, 3.26), (0.055, 3.34), (0.01, 3.44)], segs=10, mat_idx=m_sand)
    bmesh.ops.create_uvsphere(bm_col, u_segments=12, v_segments=8, radius=0.84,
                              matrix=Matrix.Translation((0.0, 0.0, 2.22)) @ Matrix.Diagonal((1.0, 1.0, 0.85, 1.0)))

    # 6 gnarled alam/tugh poles with metal finials + multi-wave tattered cloth banners & tied strips
    poles = [
        (-1.22, -0.82, 3.35, 0.05, -0.04, m_green),
        (-1.40, -0.35, 2.95, -0.04, 0.03, m_red),
        (1.26, -0.68, 3.55, -0.03, -0.05, m_green),
        (1.44, -0.18, 3.15, 0.04, 0.04, m_red),
        (-1.10, 0.72, 3.20, -0.05, 0.02, m_red),
        (1.15, 0.65, 3.40, 0.03, -0.04, m_green),
    ]
    for idx, (px, py, ph, tx, ty, fmat) in enumerate(poles):
        top = Vector((px + tx * ph, py + ty * ph, ph))
        add_gnarled_log(bm_vis, (px, py, -0.15), top, 0.038, 0.018, segs=10, rings=8, bend=0.025, mat_idx=m_wood, seed=idx + 30)
        add_lathe(bm_vis, top.x, top.y, [(0.01, top.z - 0.02), (0.045, top.z + 0.06), (0.01, top.z + 0.16)], segs=8, mat_idx=m_sand)
        add_cyl(bm_col, (px, py, -0.2), top, 0.04, 0.03, segs=6, mat_idx=0)
        add_cloth_ribbon(bm_vis, top - Vector((0.02, 0.0, 0.0)), 0.54, 0.95, segs_u=6, segs_v=12, wind=(0.18, 0.08), mat_idx=fmat, seed=idx * 2.1)
        add_cloth_ribbon(bm_vis, top - Vector((0.02, 0.0, 0.85)), 0.26, 0.35, segs_u=4, segs_v=6, wind=(0.12, -0.05), mat_idx=m_red if fmat == m_green else m_green, seed=idx * 3.7)
    return bm_vis, bm_col, me


def rig_and_animate_cloth(ob_vis, cloth_mat_prefixes, name, mode="clothesline"):
    """Automatically rigs connected cloth islands with 3-bone chains and bakes a seamless 4s (96f) wind loop."""
    me = ob_vis.data
    bm = bmesh.new()
    bm.from_mesh(me)
    bm.verts.ensure_lookup_table()
    bm.faces.ensure_lookup_table()

    cloth_mat_idxs = {
        i for i, m in enumerate(me.materials)
        if m and any(m.name.startswith(p) for p in cloth_mat_prefixes)
    }
    if not cloth_mat_idxs:
        bm.free()
        return None

    # Find connected cloth face islands
    visited = set()
    islands = []
    for f in bm.faces:
        if f.material_index not in cloth_mat_idxs or f.index in visited:
            continue
        stack = [f]
        comp_verts = set()
        while stack:
            cur = stack.pop()
            if cur.index in visited:
                continue
            visited.add(cur.index)
            for v in cur.verts:
                comp_verts.add(v.index)
                for nf in v.link_faces:
                    if nf.material_index in cloth_mat_idxs and nf.index not in visited:
                        stack.append(nf)
        if len(comp_verts) >= 6:
            islands.append(sorted(comp_verts))

    if not islands:
        bm.free()
        return None

    # Create Armature
    arm_data = bpy.data.armatures.new("Arm_" + name)
    arm_obj = bpy.data.objects.new("Arm_" + name, arm_data)
    bpy.context.scene.collection.objects.link(arm_obj)
    bpy.context.view_layer.objects.active = arm_obj
    bpy.ops.object.mode_set(mode="EDIT")

    eb = arm_data.edit_bones
    root = eb.new("Root")
    root.head = (0.0, 0.0, 0.0)
    root.tail = (0.0, 0.0, 0.25)

    assigned_cloth = set()
    island_chains = []
    for idx, v_idxs in enumerate(islands):
        assigned_cloth.update(v_idxs)
        pts = [me.vertices[vi].co for vi in v_idxs]
        if mode == "ziyarat_flags":
            # Pole is at min X; flag extends along +X
            p_anchor = min(pts, key=lambda p: p.x)
            p_tip = max(pts, key=lambda p: p.x)
            span = max((p_tip - p_anchor).length, 0.15)
            d_vec = (p_tip - p_anchor).normalized()
            p0 = Vector((p_anchor.x, p_anchor.y, sum(p.z for p in pts) / len(pts)))
        else:
            # Clothesline: top is max Z, hangs down -Z
            z_max = max(p.z for p in pts)
            z_min = min(p.z for p in pts)
            span = max(z_max - z_min, 0.20)
            cx = sum(p.x for p in pts) / len(pts)
            cy = sum(p.y for p in pts) / len(pts)
            p0 = Vector((cx, cy, z_max))
            d_vec = Vector((0.0, 0.0, -1.0))

        chain = []
        parent = root
        for seg in range(3):
            b = eb.new(f"Cloth_{idx}_{seg}")
            b.parent = parent
            b.head = p0 + d_vec * (span * (seg / 3.0))
            b.tail = p0 + d_vec * (span * ((seg + 1) / 3.0))
            b.use_connect = (seg > 0)
            chain.append((b.name, seg))
            parent = b
        island_chains.append((idx, v_idxs, p0, d_vec, span, chain))

    bpy.ops.object.mode_set(mode="OBJECT")
    bm.free()

    # Assign vertex groups & weights
    vg_root = ob_vis.vertex_groups.new(name="Root")
    non_cloth = [v.index for v in me.vertices if v.index not in assigned_cloth]
    if non_cloth:
        vg_root.add(non_cloth, 1.0, "REPLACE")

    for idx, v_idxs, p0, d_vec, span, chain in island_chains:
        vgs = [ob_vis.vertex_groups.new(name=bname) for bname, _ in chain]
        for vi in v_idxs:
            t = max(0.0, min(1.0, (me.vertices[vi].co - p0).dot(d_vec) / span))
            if t < 0.08:
                vg_root.add([vi], 1.0, "REPLACE")
            elif t < 0.45:
                w1 = (t - 0.08) / 0.37
                vgs[0].add([vi], 1.0 - w1 * 0.5, "REPLACE")
                vgs[1].add([vi], w1 * 0.5, "REPLACE")
            elif t < 0.78:
                w2 = (t - 0.45) / 0.33
                vgs[1].add([vi], 1.0 - w2, "REPLACE")
                vgs[2].add([vi], w2, "REPLACE")
            else:
                vgs[2].add([vi], 1.0, "REPLACE")

    ob_vis.parent = arm_obj
    mod = ob_vis.modifiers.new(name="Armature", type="ARMATURE")
    mod.object = arm_obj

    # Keyframe seamless 4-second loop (96 frames @ 24fps)
    scene = bpy.context.scene
    scene.render.fps = 24
    scene.frame_start = 1
    scene.frame_end = 96
    arm_obj.animation_data_create()
    act = bpy.data.actions.new("WindLoop_" + name)
    arm_obj.animation_data.action = act

    for idx, v_idxs, p0, d_vec, span, chain in island_chains:
        freq = 2 if span < 0.7 else 1  # lighter/smaller cloth flutters faster
        amp_base = 0.22 if mode == "ziyarat_flags" else (0.18 if span < 0.7 else 0.10)
        phase = idx * 0.95
        for bname, seg in chain:
            pb = arm_obj.pose.bones[bname]
            pb.rotation_mode = "XYZ"
            seg_amp = amp_base * (0.45 + 0.45 * seg)
            seg_phase = phase - seg * 0.85
            for f in range(1, 98, 6):
                t_ang = 2.0 * math.pi * ((f - 1) / 96.0) * freq + seg_phase
                pb.rotation_euler = (
                    seg_amp * math.sin(t_ang),
                    seg_amp * 0.55 * math.cos(t_ang * 1.0 + 0.7),
                    seg_amp * 0.45 * math.sin(t_ang + 1.4),
                )
                pb.keyframe_insert(data_path="rotation_euler", frame=f)

    return arm_obj


def build_chaikhana(name):
    rng = random.Random(301)
    bm_vis, bm_col = bmesh.new(), bmesh.new()
    me = bpy.data.meshes.new(name + "_LOD0")
    m_mud = get_mat_idx(me, "Bamiyan_Mudbrick")
    m_sand = get_mat_idx(me, "Bamiyan_Sandstone")
    m_wood = get_mat_idx(me, "Bamiyan_Wood")
    m_reed = get_mat_idx(me, "Bamiyan_Reed")
    m_rug = get_mat_idx(me, "Bamiyan_Rug")
    m_metal = get_mat_idx(me, "Bamiyan_Metal")

    # Eroded mudbrick low walls + stone foundation boulders
    add_hd_box(bm_vis, 0.0, 1.15, 0.35, 3.50, 0.36, 1.18, m_mud, cuts=4, bevel=0.045, disp=0.032, seed=31.0)
    add_hd_box(bm_vis, -1.62, 0.0, 0.35, 0.36, 2.48, 1.18, m_mud, cuts=4, bevel=0.045, disp=0.032, seed=32.0)
    add_hd_box(bm_vis, 1.62, 0.0, 0.35, 0.36, 2.48, 1.18, m_mud, cuts=4, bevel=0.045, disp=0.032, seed=33.0)
    for k in range(14):
        add_rock(bm_vis, rng.uniform(-1.7, 1.7), 1.15 + rng.uniform(-0.14, 0.14), 0.02, 0.22, 0.18, 0.10, m_sand, detail=1, angular=0.35, seed=k)
    for cx, cy, sx, sy in [(0.0, 1.15, 3.50, 0.36), (-1.62, 0.0, 0.36, 2.50), (1.62, 0.0, 0.36, 2.50)]:
        add_hd_box(bm_col, cx, cy, 0.35, sx, sy, 1.20, 0, cuts=0, bevel=0.0)

    # Gnarled poplar posts & crooked roof beams with protruding pole ends
    posts = [(-1.60, -1.10, 2.25), (1.60, -1.10, 2.28), (-1.60, 1.15, 2.42), (1.60, 1.15, 2.45)]
    for i, (px, py, ph) in enumerate(posts):
        add_gnarled_log(bm_vis, (px, py, -0.2), (px, py, ph), 0.082, 0.056, segs=12, rings=8, bend=0.028, mat_idx=m_wood, seed=i * 2.1)
        add_cyl(bm_col, (px, py, -0.2), (px, py, ph), 0.07, 0.06, segs=6, mat_idx=0)
    add_gnarled_log(bm_vis, (-1.95, -1.10, 2.22), (1.95, -1.10, 2.24), 0.062, 0.052, segs=10, rings=8, bend=0.018, mat_idx=m_wood, seed=41)
    add_gnarled_log(bm_vis, (-1.95, 1.15, 2.38), (1.95, 1.15, 2.40), 0.062, 0.052, segs=10, rings=8, bend=0.018, mat_idx=m_wood, seed=42)
    for rx in (-1.58, -1.05, -0.52, 0.0, 0.52, 1.05, 1.58):
        add_gnarled_log(bm_vis, (rx, -1.36, 2.25), (rx, 1.38, 2.43), 0.040, 0.032, segs=8, rings=6, bend=0.022, mat_idx=m_wood, seed=rx * 3.0)
    # Layered sagging reed-thatch canopy + compacted mud roof cap
    add_hd_box(bm_vis, 0.0, 0.02, 2.39, 3.74, 2.76, 0.07, m_reed, rot=(-0.06, 0.0, 0.0), cuts=5, bevel=0.02, disp=0.035, seed=45)
    add_hd_box(bm_vis, 0.0, 0.04, 2.45, 3.55, 2.55, 0.06, m_mud, rot=(-0.06, 0.0, 0.0), cuts=4, bevel=0.025, disp=0.024, seed=46)
    add_hd_box(bm_col, 0.0, 0.02, 2.38, 3.65, 2.65, 0.08, 0, rot=(-0.06, 0.0, 0.0), cuts=0, bevel=0.0)

    # Slatted wooden takht bed + kilim rug + tushak cushions + tall Afghan charcoal samovar & cups
    for sy in (-0.60, -0.35, -0.10, 0.15, 0.40, 0.65):
        add_hd_box(bm_vis, 0.0, sy, 0.40, 2.42, 0.21, 0.04, m_wood, cuts=2, bevel=0.008, disp=0.004, seed=sy * 10)
    add_hd_box(bm_col, 0.0, 0.08, 0.20, 2.45, 1.65, 0.44, 0, cuts=0, bevel=0.0)
    for lx in (-1.10, 1.10):
        for ly in (-0.65, 0.80):
            add_gnarled_log(bm_vis, (lx, ly, -0.02), (lx, ly, 0.40), 0.05, 0.042, segs=8, rings=4, bend=0.01, mat_idx=m_wood, seed=lx + ly)
    add_hd_box(bm_vis, 0.0, 0.05, 0.445, 2.15, 1.40, 0.035, m_rug, cuts=5, bevel=0.012, disp=0.014, seed=52)
    add_gnarled_log(bm_vis, (-0.75, 0.55, 0.55), (0.75, 0.55, 0.55), 0.11, 0.11, segs=14, rings=8, bend=0.015, mat_idx=m_rug, seed=53)
    add_gnarled_log(bm_vis, (-0.90, -0.45, 0.54), (-0.90, 0.40, 0.54), 0.095, 0.095, segs=12, rings=6, bend=0.012, mat_idx=m_rug, seed=54)
    # Tall ornate Afghan samovar (pedestal + urn + chimney pipe)
    add_lathe(bm_vis, 0.55, -0.22, [
        (0.01, 0.46), (0.09, 0.46), (0.05, 0.54), (0.12, 0.64), (0.13, 0.78),
        (0.07, 0.88), (0.09, 0.92), (0.04, 0.94), (0.035, 1.12), (0.01, 1.12)
    ], segs=18, mat_idx=m_metal)
    add_cyl(bm_vis, (0.15, -0.32, 0.46), (0.15, -0.32, 0.48), 0.18, 0.20, segs=18, mat_idx=m_metal)
    for cx, cy in [(0.10, -0.35), (0.21, -0.28), (0.05, -0.24)]:
        add_lathe(bm_vis, cx, cy, [(0.01, 0.48), (0.03, 0.48), (0.045, 0.54), (0.04, 0.54), (0.025, 0.49)], segs=12, mat_idx=m_mud)
    return bm_vis, bm_col, me


def build_tandoor(name):
    rng = random.Random(304)
    bm_vis, bm_col = bmesh.new(), bmesh.new()
    me = bpy.data.meshes.new(name + "_LOD0")
    m_mud = get_mat_idx(me, "Bamiyan_Mudbrick")
    m_sand = get_mat_idx(me, "Bamiyan_Sandstone")
    m_wood = get_mat_idx(me, "Bamiyan_Wood")
    m_ash = get_mat_idx(me, "Bamiyan_Ash")

    # Rounded hand-plastered mudbrick L-hearth
    add_hd_box(bm_vis, 0.0, 0.82, 0.42, 2.55, 0.36, 1.38, m_mud, cuts=3, bevel=0.025, disp=0.024, seed=61)
    add_hd_box(bm_vis, -1.12, 0.0, 0.42, 0.36, 1.88, 1.38, m_mud, cuts=3, bevel=0.025, disp=0.024, seed=62)
    add_hd_box(bm_vis, 0.0, 0.14, 0.14, 2.20, 1.32, 0.68, m_mud, cuts=3, bevel=0.025, disp=0.020, seed=63)
    for k in range(10):
        add_rock(bm_vis, rng.uniform(-1.1, 1.1), rng.uniform(-0.6, 0.9), -0.02, 0.20, 0.16, 0.10, m_sand, detail=1, angular=0.35, seed=k + 70)
    for cx, cy, cz, sx, sy, sz in [(0, 0.85, 0.45, 2.65, 0.34, 1.45), (-1.16, 0, 0.45, 0.34, 1.95, 1.45), (0, 0.15, 0.15, 2.25, 1.35, 0.70)]:
        add_hd_box(bm_col, cx, cy, cz, sx, sy, sz, 0, cuts=0, bevel=0.0)

    # Beehive clay tandoor with rolled lip + soot-blackened throat + recessed firebox & ash spill
    add_lathe(bm_vis, -0.22, 0.05, [
        (0.54, 0.46), (0.52, 0.72), (0.44, 0.98), (0.35, 1.14), (0.28, 1.16), (0.22, 1.10), (0.26, 0.55), (0.02, 0.52)
    ], segs=32, mat_idx=m_mud, disp=0.018, seed=64)
    add_hd_mound(bm_vis, -0.22, 0.05, 0.23, 0.23, 0.09, m_ash, seed=65, z_base=0.52)
    # Stone-arched ash draft opening + ground ash spill + charred sticks + rafida bread pad
    for sx in (-0.18, 0.18):
        add_rock(bm_vis, -0.22 + sx, -0.52, 0.14, 0.08, 0.08, 0.13, m_sand, detail=1, angular=0.3, seed=66 + sx)
    add_hd_box(bm_vis, -0.22, -0.50, 0.16, 0.26, 0.10, 0.22, m_ash, cuts=2, bevel=0.02, disp=0.008, seed=66)
    add_hd_mound(bm_vis, -0.22, -0.68, 0.32, 0.24, 0.05, m_ash, seed=67, z_base=-0.02)
    add_gnarled_log(bm_vis, (-0.28, -0.82, 0.04), (-0.18, -0.52, 0.14), 0.032, 0.022, segs=8, rings=4, bend=0.02, mat_idx=m_ash, seed=67)
    add_gnarled_log(bm_vis, (-0.12, -0.78, 0.04), (-0.22, -0.50, 0.12), 0.028, 0.018, segs=8, rings=4, bend=0.02, mat_idx=m_wood, seed=68)
    # Rafida bread pad + iron naan hook leaning against bench
    add_burlap_sack_hd(bm_vis, 0.62, -0.22, 0.52, 0.18, 0.15, 0.05, m_sand, m_wood, rot=(0.0, 0.12, 0.4), seed=69)
    add_cyl(bm_vis, (0.85, -0.56, 0.02), (0.76, -0.44, 0.62), 0.010, 0.010, 6, m_ash)
    add_cyl(bm_col, (-0.22, 0.05, 0.48), (-0.22, 0.05, 1.16), 0.52, 0.40, segs=12, mat_idx=0)

    for row, count in [(0, 4), (1, 3), (2, 2)]:
        for i in range(count):
            lx = -1.62 - (i - (count - 1) * 0.5) * 0.14
            lz = 0.07 + row * 0.11
            add_gnarled_log(bm_vis, (lx, -0.45, lz), (lx + rng.uniform(-0.03, 0.03), 0.38, lz), 0.062, 0.052, segs=10, rings=5, bend=0.02, mat_idx=m_wood, seed=i + row * 5)

    for jx, jy, sc in [(1.28, -0.35, 1.0), (1.54, -0.14, 0.82)]:
        prof = [(0.01, 0.0), (0.09 * sc, 0.0), (0.15 * sc, 0.20 * sc), (0.14 * sc, 0.34 * sc), (0.06 * sc, 0.44 * sc), (0.075 * sc, 0.50 * sc), (0.055 * sc, 0.50 * sc)]
        add_lathe(bm_vis, jx, jy, prof, segs=20, mat_idx=m_sand, disp=0.004, seed=jx)
    return bm_vis, bm_col, me


# ---------------------------------------------------------------------------------------------------------------------
# 10 High-Detail Roadside Trash Objects (Dense 3D Debris)

def trash_mixed_01(name):
    rng = random.Random(401)
    bm_vis, bm_col = bmesh.new(), bmesh.new()
    me = bpy.data.meshes.new(name + "_LOD0")
    m_mud, m_card, m_blue, m_rust, m_wood, m_sand = (
        get_mat_idx(me, k) for k in ("Bamiyan_Mudbrick", "Bamiyan_Cardboard", "Bamiyan_Plastic_Blue", "Bamiyan_Rust", "Bamiyan_Wood", "Bamiyan_Sandstone")
    )
    add_hd_mound(bm_vis, 0.0, 0.0, 1.25, 1.02, 0.34, m_mud, seed=401)
    add_hd_mound(bm_col, 0.0, 0.0, 1.20, 0.95, 0.34, 0, seed=401)
    # Open crushed cardboard box + plastic jerrycan + burlap sack + broken planks + 10 cans + 12 stones
    add_open_tray(bm_vis, -0.32, 0.12, 0.26, 0.52, 0.38, 0.24, 0.016, m_card, rot=(0.18, -0.22, 0.4), flare=0.04, seed=41)
    add_hd_box(bm_vis, 0.28, -0.16, 0.22, 0.42, 0.30, 0.20, m_blue, rot=(-0.22, 0.32, -0.5), cuts=3, bevel=0.035, disp=0.028, seed=42)
    add_burlap_sack_hd(bm_vis, 0.05, 0.36, 0.24, 0.30, 0.20, 0.12, m_card, m_wood, rot=(0.1, -0.15, 0.9), seed=43)
    for i in range(4):
        add_hd_box(bm_vis, rng.uniform(-0.5, 0.5), rng.uniform(-0.5, 0.5), rng.uniform(0.12, 0.28),
                   rng.uniform(0.55, 0.95), 0.11, 0.032, m_wood, rot=(rng.uniform(-0.2, 0.2), rng.uniform(-0.2, 0.2), rng.uniform(0, 3.14)), cuts=2, bevel=0.005, disp=0.008, seed=44 + i)
    for i in range(9):
        add_tin_can(bm_vis, rng.uniform(-0.75, 0.75), rng.uniform(-0.60, 0.60), rng.uniform(0.08, 0.28),
                    r=rng.uniform(0.038, 0.055), h=rng.uniform(0.09, 0.14),
                    rot=(rng.uniform(0, 3.14), rng.uniform(0, 3.14), rng.uniform(0, 3.14)),
                    mat_idx=rng.choice([m_rust, m_blue]), seed=50 + i)
    for i in range(12):
        add_rock(bm_vis, rng.uniform(-0.9, 0.9), rng.uniform(-0.75, 0.75), rng.uniform(0.02, 0.16),
                 rng.uniform(0.06, 0.14), rng.uniform(0.05, 0.12), rng.uniform(0.04, 0.09), m_sand, detail=1, angular=0.4, seed=70 + i)
    return bm_vis, bm_col, me


def trash_rubble_02(name):
    rng = random.Random(402)
    bm_vis, bm_col = bmesh.new(), bmesh.new()
    me = bpy.data.meshes.new(name + "_LOD0")
    m_mud, m_sand, m_rust, m_wood = (get_mat_idx(me, k) for k in ("Bamiyan_Mudbrick", "Bamiyan_Sandstone", "Bamiyan_Rust", "Bamiyan_Wood"))
    add_hd_mound(bm_vis, 0.0, 0.0, 1.35, 1.15, 0.42, m_mud, seed=402)
    add_hd_mound(bm_col, 0.0, 0.0, 1.30, 1.05, 0.42, 0, seed=402)
    for k in range(32):
        px, py = rng.uniform(-0.95, 0.95), rng.uniform(-0.75, 0.75)
        pz = max(0.04, 0.38 * (1.0 - (px * px + py * py) / 1.4)) + rng.uniform(-0.04, 0.06)
        add_rock(bm_vis, px, py, pz, rng.uniform(0.09, 0.24), rng.uniform(0.08, 0.20), rng.uniform(0.06, 0.15),
                 rng.choice([m_mud, m_sand]), rot=(rng.uniform(0, 3.14), rng.uniform(0, 3.14), rng.uniform(0, 3.14)),
                 detail=2 if k < 14 else 1, angular=0.42, flat_z=0.7, seed=k * 4.1)
    for k in range(3):
        add_gnarled_log(bm_vis, (rng.uniform(-0.7, 0.1), rng.uniform(-0.5, 0.5), 0.14),
                        (rng.uniform(0.1, 0.8), rng.uniform(-0.5, 0.5), 0.38), 0.032, 0.022, segs=8, rings=5, bend=0.04, mat_idx=m_wood, seed=k)
    add_hd_box(bm_vis, 0.28, 0.10, 0.34, 0.85, 0.52, 0.022, m_rust, rot=(0.35, -0.25, 0.6), cuts=4, bevel=0.005, disp=0.03, seed=49)
    return bm_vis, bm_col, me


def trash_burned_03(name):
    rng = random.Random(403)
    bm_vis, bm_col = bmesh.new(), bmesh.new()
    me = bpy.data.meshes.new(name + "_LOD0")
    m_ash, m_rust, m_rub = (get_mat_idx(me, k) for k in ("Bamiyan_Ash", "Bamiyan_Rust", "Bamiyan_Rubber"))
    add_hd_mound(bm_vis, 0.0, 0.0, 1.25, 1.12, 0.26, m_ash, seed=403)
    add_hd_mound(bm_col, 0.0, 0.0, 1.15, 1.05, 0.26, 0, seed=403)
    for i in range(9):
        a = i * 0.70 + rng.uniform(-0.2, 0.2)
        add_gnarled_log(bm_vis, (math.cos(a) * 0.15, math.sin(a) * 0.15, 0.10),
                        (math.cos(a) * rng.uniform(0.55, 0.85), math.sin(a) * rng.uniform(0.55, 0.85), rng.uniform(0.16, 0.28)),
                        0.05, 0.025, segs=8, rings=5, bend=0.04, mat_idx=m_ash, seed=i)
    for i in range(6):
        add_tin_can(bm_vis, rng.uniform(-0.6, 0.6), rng.uniform(-0.5, 0.5), rng.uniform(0.10, 0.22),
                    r=rng.uniform(0.04, 0.08), h=rng.uniform(0.10, 0.22), rot=(rng.uniform(0, 3.14), rng.uniform(0, 3.14), 0), mat_idx=m_rust, seed=80 + i)
    add_hd_tire(bm_vis, 0.28, -0.20, 0.18, 0.30, 0.09, rot=(0.45, -0.3, 0.2), mat_idx=m_rub)
    return bm_vis, bm_col, me


def trash_tires_01(name):
    rng = random.Random(404)
    bm_vis, bm_col = bmesh.new(), bmesh.new()
    me = bpy.data.meshes.new(name + "_LOD0")
    m_rub, m_mud, m_sand = get_mat_idx(me, "Bamiyan_Rubber"), get_mat_idx(me, "Bamiyan_Mudbrick"), get_mat_idx(me, "Bamiyan_Sandstone")
    add_hd_mound(bm_vis, 0.0, 0.0, 0.95, 0.85, 0.14, m_mud, seed=404)
    add_hd_tire(bm_vis, -0.15, 0.0, 0.11, 0.36, 0.11, rot=(0.05, 0.08, 0.0), mat_idx=m_rub)
    add_hd_tire(bm_vis, 0.05, 0.10, 0.32, 0.35, 0.11, rot=(-0.10, 0.12, 0.4), mat_idx=m_rub)
    add_hd_tire(bm_vis, 0.42, -0.18, 0.32, 0.35, 0.11, rot=(1.15, 0.20, -0.4), mat_idx=m_rub)
    for k in range(8):
        add_rock(bm_vis, rng.uniform(-0.6, 0.6), rng.uniform(-0.5, 0.5), 0.04, 0.09, 0.07, 0.05, m_sand, detail=1, seed=k)
    add_hd_box(bm_col, 0.05, 0.0, 0.28, 1.25, 1.05, 0.56, 0, cuts=0, bevel=0.0)
    return bm_vis, bm_col, me


def trash_fuel_drum(name):
    bm_vis, bm_col = bmesh.new(), bmesh.new()
    me = bpy.data.meshes.new(name + "_LOD0")
    m_rust = get_mat_idx(me, "Bamiyan_Rust")
    prof = [(0.01, -0.44), (0.28, -0.44), (0.28, -0.18), (0.305, -0.15), (0.28, -0.12),
            (0.28, 0.12), (0.305, 0.15), (0.28, 0.18), (0.28, 0.44), (0.01, 0.44)]
    rings = []
    segs = 36
    xf = Matrix.Translation((0.0, 0.0, 0.26)) @ Euler((0.0, 1.57, 0.0), "XYZ").to_matrix().to_4x4()
    for r, z in prof:
        ring = []
        for k in range(segs):
            a = 2.0 * math.pi * k / segs
            p = xf @ Vector((r * math.cos(a), r * math.sin(a), z))
            if p.z > 0.32 and abs(p.x) < 0.28:
                p.z -= 0.13 * math.cos(p.x * 5.5)
            ring.append(bm_vis.verts.new(p))
        rings.append(ring)
    displace_verts_fbm([v for r in rings for v in r], amp=0.012, freq=6.0, seed=77)
    for zi in range(len(rings) - 1):
        for k in range(segs):
            k2 = (k + 1) % segs
            bm_vis.faces.new((rings[zi][k], rings[zi][k2], rings[zi + 1][k2], rings[zi + 1][k])).material_index = m_rust
    add_cyl(bm_col, (-0.44, 0.0, 0.27), (0.44, 0.0, 0.27), 0.29, 0.29, segs=12, mat_idx=0)
    return bm_vis, bm_col, me


def trash_jerrycans(name):
    bm_vis, bm_col = bmesh.new(), bmesh.new()
    me = bpy.data.meshes.new(name + "_LOD0")
    m_rust, m_blue, m_mud = get_mat_idx(me, "Bamiyan_Rust"), get_mat_idx(me, "Bamiyan_Plastic_Blue"), get_mat_idx(me, "Bamiyan_Mudbrick")
    add_hd_mound(bm_vis, 0.0, 0.0, 0.55, 0.48, 0.08, m_mud, seed=70)
    for cx, cy, cz, rot, m in [(-0.16, 0.0, 0.22, (0.05, 0.08, 0.25), m_rust), (0.18, 0.08, 0.11, (1.45, -0.05, -0.6), m_blue)]:
        # Body + handle cutout + spout
        add_hd_box(bm_vis, cx, cy, cz, 0.17, 0.32, 0.42, m, rot=rot, cuts=3, bevel=0.025, disp=0.008, seed=cx * 10)
        xf = Matrix.Translation((cx, cy, cz)) @ Euler(rot, "XYZ").to_matrix().to_4x4()
        p_sp0 = xf @ Vector((0.0, 0.11, 0.21))
        p_sp1 = xf @ Vector((0.0, 0.13, 0.27))
        add_cyl(bm_vis, p_sp0, p_sp1, 0.024, 0.022, 10, m)
        p_h0 = xf @ Vector((0.0, -0.10, 0.22))
        p_h1 = xf @ Vector((0.0, 0.04, 0.22))
        add_cyl(bm_vis, p_h0, p_h1, 0.018, 0.018, 8, m)
    add_hd_box(bm_col, 0.0, 0.02, 0.22, 0.72, 0.62, 0.44, 0, cuts=0, bevel=0.0)
    return bm_vis, bm_col, me


def trash_burlap_sacks(name):
    bm_vis, bm_col = bmesh.new(), bmesh.new()
    me = bpy.data.meshes.new(name + "_LOD0")
    m_card, m_mud, m_wood = get_mat_idx(me, "Bamiyan_Cardboard"), get_mat_idx(me, "Bamiyan_Mudbrick"), get_mat_idx(me, "Bamiyan_Wood")
    add_hd_mound(bm_vis, 0.0, 0.0, 0.92, 0.75, 0.12, m_mud, seed=407)
    for idx, (sx, sy, sz, rz) in enumerate([(-0.20, 0.05, 0.15, 0.2), (0.22, -0.08, 0.14, -0.5), (0.02, 0.08, 0.32, 0.9)]):
        add_burlap_sack_hd(bm_vis, sx, sy, sz, 0.38, 0.24, 0.14, m_card, m_wood, rot=(0.05, -0.04, rz), seed=idx * 6.0)
    add_hd_box(bm_col, 0.0, 0.0, 0.22, 1.0, 0.85, 0.44, 0, cuts=0, bevel=0.0)
    return bm_vis, bm_col, me


def trash_corrugated_sheet(name):
    rng = random.Random(408)
    bm_vis, bm_col = bmesh.new(), bmesh.new()
    me = bpy.data.meshes.new(name + "_LOD0")
    m_rust, m_wood, m_sand = get_mat_idx(me, "Bamiyan_Rust"), get_mat_idx(me, "Bamiyan_Wood"), get_mat_idx(me, "Bamiyan_Sandstone")
    nx, ny = 40, 14
    w, l = 1.65, 0.95
    grid = []
    for i in range(nx):
        row = []
        x = -w * 0.5 + w * i / (nx - 1)
        for j in range(ny):
            y = -l * 0.5 + l * j / (ny - 1) + 0.04 * math.sin(x * 7.0) * (1.0 if j in (0, ny - 1) else 0.0)
            z = 0.08 + 0.030 * math.sin(i * 1.35) + 0.05 * (y * y) + 0.04 * math.sin(x * 2.5)
            row.append(bm_vis.verts.new((x, y, z)))
        grid.append(row)
    for i in range(nx - 1):
        for j in range(ny - 1):
            bm_vis.faces.new((grid[i][j], grid[i + 1][j], grid[i + 1][j + 1], grid[i][j + 1])).material_index = m_rust
    displace_verts_fbm([v for row in grid for v in row], amp=0.024, freq=2.4, seed=408)
    add_gnarled_log(bm_vis, (-0.75, 0.18, 0.04), (0.35, 0.36, 0.05), 0.045, 0.038, segs=8, rings=5, bend=0.02, mat_idx=m_wood, seed=81)
    add_gnarled_log(bm_vis, (-0.25, -0.35, 0.04), (0.65, -0.10, 0.05), 0.040, 0.035, segs=8, rings=5, bend=0.02, mat_idx=m_wood, seed=82)
    for k in range(6):
        add_rock(bm_vis, rng.uniform(-0.6, 0.6), rng.uniform(-0.4, 0.4), 0.11, 0.08, 0.07, 0.05, m_sand, detail=1, seed=k)
    add_hd_box(bm_col, 0.0, 0.0, 0.08, 1.65, 1.0, 0.18, 0, cuts=0, bevel=0.0)
    return bm_vis, bm_col, me


def trash_broken_cart(name):
    bm_vis, bm_col = bmesh.new(), bmesh.new()
    me = bpy.data.meshes.new(name + "_LOD0")
    m_wood, m_rust = get_mat_idx(me, "Bamiyan_Wood"), get_mat_idx(me, "Bamiyan_Rust")
    tilt = (0.14, -0.14, 0.35)
    add_open_tray(bm_vis, 0.0, 0.0, 0.46, 1.42, 0.92, 0.30, 0.038, m_wood, rot=tilt, flare=0.0, seed=91)
    add_gnarled_log(bm_vis, (-0.70, -0.35, 0.24), (-1.45, -0.38, 0.08), 0.036, 0.028, segs=10, rings=6, bend=0.02, mat_idx=m_wood, seed=94)
    add_gnarled_log(bm_vis, (-0.70, 0.35, 0.34), (-1.45, 0.32, 0.18), 0.036, 0.028, segs=10, rings=6, bend=0.02, mat_idx=m_wood, seed=95)
    add_hd_tire(bm_vis, 0.15, 0.58, 0.40, 0.38, 0.042, rot=(1.57, 0.0, 0.35), mat_idx=m_rust)
    add_cyl(bm_vis, (0.15, 0.50, 0.40), (0.15, 0.66, 0.40), 0.075, 0.075, 12, m_wood)
    for k in range(8):
        a = k * math.pi / 4.0
        add_cyl(bm_vis, (0.15, 0.58, 0.40), (0.15 + 0.36 * math.cos(a), 0.58, 0.40 + 0.36 * math.sin(a)), 0.020, 0.018, segs=8, mat_idx=m_wood)
    add_hd_box(bm_col, -0.15, 0.05, 0.38, 2.0, 1.25, 0.76, 0, cuts=0, bevel=0.0)
    return bm_vis, bm_col, me


def trash_cardboard_cans(name):
    rng = random.Random(410)
    bm_vis, bm_col = bmesh.new(), bmesh.new()
    me = bpy.data.meshes.new(name + "_LOD0")
    m_card, m_rust, m_blue = (get_mat_idx(me, k) for k in ("Bamiyan_Cardboard", "Bamiyan_Rust", "Bamiyan_Plastic_Blue"))
    add_open_tray(bm_vis, -0.15, 0.05, 0.14, 0.45, 0.35, 0.24, 0.012, m_card, rot=(0.06, 0.12, 0.4), flare=0.04, seed=101)
    add_hd_box(bm_vis, 0.22, -0.12, 0.04, 0.48, 0.38, 0.05, m_card, rot=(0.0, 0.0, -0.3), cuts=3, bevel=0.008, disp=0.016, seed=102)
    for k in range(8):
        add_tin_can(bm_vis, rng.uniform(-0.4, 0.4), rng.uniform(-0.35, 0.35), rng.uniform(0.05, 0.12),
                    r=rng.uniform(0.032, 0.048), h=rng.uniform(0.08, 0.13), rot=(1.45, rng.uniform(0, 3.14), rng.uniform(0, 3.14)),
                    mat_idx=rng.choice([m_rust, m_blue]), seed=103 + k)
    add_lathe(bm_vis, 0.35, 0.18, [(0.01, 0.0), (0.10, 0.0), (0.13, 0.24), (0.12, 0.24), (0.09, 0.015), (0.01, 0.015)], segs=18, mat_idx=m_blue)
    add_hd_box(bm_col, 0.0, 0.0, 0.14, 0.95, 0.80, 0.28, 0, cuts=0, bevel=0.0)
    return bm_vis, bm_col, me


# ---------------------------------------------------------------------------------------------------------------------
# 4 Additional Bamiyan Props

def build_cairn(name):
    rng = random.Random(411)
    bm_vis, bm_col = bmesh.new(), bmesh.new()
    me = bpy.data.meshes.new(name + "_LOD0")
    m_sand, m_wood, m_cloth = (get_mat_idx(me, k) for k in ("Bamiyan_Sandstone", "Bamiyan_Wood", "Bamiyan_Cloth_Crimson"))
    # 16 stacked irregular flat fractured field stones (never cubes!)
    for k, (z, r) in enumerate([
        (0.06, 0.46), (0.07, 0.34), (0.18, 0.38), (0.20, 0.28),
        (0.30, 0.34), (0.40, 0.30), (0.50, 0.26), (0.60, 0.22),
        (0.69, 0.18), (0.78, 0.15), (0.86, 0.12), (0.93, 0.09)
    ]):
        ox = rng.uniform(-0.14, 0.14) if k < 4 else rng.uniform(-0.04, 0.04)
        oy = rng.uniform(-0.14, 0.14) if k < 4 else rng.uniform(-0.04, 0.04)
        add_rock(bm_vis, ox, oy, z, r * rng.uniform(0.95, 1.25), r * rng.uniform(0.80, 1.05), rng.uniform(0.06, 0.10),
                 m_sand, rot=(rng.uniform(-0.08, 0.08), rng.uniform(-0.08, 0.08), rng.uniform(0, 3.14)),
                 detail=2, angular=0.38, flat_z=0.55, seed=k * 3.7)
    add_gnarled_log(bm_vis, (0.0, 0.0, 0.4), (0.08, -0.05, 1.88), 0.026, 0.012, segs=8, rings=6, bend=0.03, mat_idx=m_wood, seed=111)
    add_cloth_ribbon(bm_vis, (0.08, -0.05, 1.85), 0.38, 0.42, segs_u=5, segs_v=8, wind=(0.12, 0.05), mat_idx=m_cloth, seed=112)
    add_cloth_ribbon(bm_vis, (0.06, -0.04, 1.50), 0.28, 0.30, segs_u=4, segs_v=6, wind=(0.10, -0.04), mat_idx=m_cloth, seed=113)
    add_cyl(bm_col, (0.0, 0.0, 0.0), (0.0, 0.0, 1.1), 0.48, 0.20, segs=10, mat_idx=0)
    return bm_vis, bm_col, me


def build_grain_stack(name):
    bm_vis, bm_col = bmesh.new(), bmesh.new()
    me = bpy.data.meshes.new(name + "_LOD0")
    m_mud, m_straw = get_mat_idx(me, "Bamiyan_Mudbrick"), get_mat_idx(me, "Bamiyan_Straw")
    add_hd_mound(bm_vis, 0.0, 0.0, 1.65, 1.65, 0.25, m_mud, seed=412)
    add_lathe(bm_vis, 0.0, 0.0, [(1.35, 0.15), (1.28, 0.65), (1.05, 1.25), (0.65, 1.80), (0.20, 2.25), (0.02, 2.32)], segs=32, mat_idx=m_straw, disp=0.055, seed=412)
    add_lathe(bm_vis, 0.0, 0.0, [(0.68, 1.78), (0.42, 2.08), (0.20, 2.27), (0.02, 2.35)], segs=24, mat_idx=m_mud, disp=0.025, seed=413)
    add_cyl(bm_col, (0.0, 0.0, 0.0), (0.0, 0.0, 2.32), 1.35, 0.20, segs=12, mat_idx=0)
    return bm_vis, bm_col, me


def build_log_bridge(name):
    rng = random.Random(413)
    bm_vis, bm_col = bmesh.new(), bmesh.new()
    me = bpy.data.meshes.new(name + "_LOD0")
    m_wood, m_mud, m_sand = get_mat_idx(me, "Bamiyan_Wood"), get_mat_idx(me, "Bamiyan_Mudbrick"), get_mat_idx(me, "Bamiyan_Sandstone")
    # 7 exposed gnarled poplar logs side by side (clearly visible!)
    for i, lx in enumerate((-0.78, -0.52, -0.26, 0.0, 0.26, 0.52, 0.78)):
        add_gnarled_log(bm_vis, (lx, -2.35, 0.06), (lx + rng.uniform(-0.02, 0.02), 2.35, 0.06),
                        0.115, 0.100, segs=12, rings=10, bend=0.015, knot=0.014, mat_idx=m_wood, seed=i * 3.1)
    # Cross-tie beams + rope lashings + stone abutments + brushwood twigs + uneven packed dirt/gravel
    for cy in (-2.05, 2.05):
        add_gnarled_log(bm_vis, (-1.05, cy, -0.06), (1.05, cy, -0.06), 0.10, 0.09, segs=10, rings=6, bend=0.01, mat_idx=m_wood, seed=cy)
        for lx in (-0.78, 0.78):
            add_helical_rope(bm_vis, (lx - 0.08, cy, 0.0), (lx + 0.08, cy, 0.0), 0.12, 0.012, turns=4, mat_idx=m_mud)
        for k in range(7):
            add_rock(bm_vis, -0.90 + k * 0.30, cy, -0.10, 0.24, 0.26, 0.16, m_sand, detail=2, angular=0.38, seed=cy + k)
    for k in range(14):
        add_gnarled_log(bm_vis, (-0.72, rng.uniform(-1.8, 1.8), 0.12), (0.72, rng.uniform(-1.8, 1.8), 0.12), 0.018, 0.012, segs=6, rings=4, bend=0.03, mat_idx=m_wood, seed=k + 90)
    add_hd_mound(bm_vis, 0.0, 0.0, 0.68, 1.85, 0.08, m_mud, seed=413, z_base=0.11)
    add_hd_box(bm_col, 0.0, 0.0, 0.05, 1.80, 4.70, 0.28, 0, cuts=0, bevel=0.0)
    return bm_vis, bm_col, me


def build_terrace_wall(name):
    rng = random.Random(414)
    bm_vis, bm_col = bmesh.new(), bmesh.new()
    me = bpy.data.meshes.new(name + "_LOD0")
    m_sand = get_mat_idx(me, "Bamiyan_Sandstone")
    # ~55 irregular fractured boulders & chinking stones (NO LEGO bricks!)
    for row in range(4):
        z = -0.06 + row * 0.24
        x = -1.85 + (0.14 if row % 2 else 0.0)
        while x < 1.85:
            rx = rng.uniform(0.18, 0.32)
            ry = rng.uniform(0.18, 0.25) - row * 0.015
            rz = rng.uniform(0.11, 0.16)
            add_rock(bm_vis, x, rng.uniform(-0.04, 0.04), z + rng.uniform(-0.02, 0.02),
                     rx, ry, rz, m_sand, rot=(rng.uniform(-0.08, 0.08), rng.uniform(-0.08, 0.08), rng.uniform(-0.2, 0.2)),
                     detail=2, angular=0.40, flat_z=0.68, seed=row * 30 + x * 10)
            x += rx * 1.65
    add_hd_box(bm_col, 0.0, 0.0, 0.35, 4.10, 0.50, 1.15, 0, cuts=0, bevel=0.0)
    return bm_vis, bm_col, me


# ---------------------------------------------------------------------------------------------------------------------
# Export All 19 (with Cycles HIP GPU PBR Baking for compact/medium props <= 2.5m)

if __name__ == "__main__":
    ensure_hd_materials()
    os.makedirs(PREFABS_PROPS, exist_ok=True)
    os.makedirs(PREFABS_TRASH, exist_ok=True)
    os.makedirs(PREFABS_TT, exist_ok=True)

    # (name, builder_fn, kwargs, prefab_dir, prefab_sub, is_underground, bake_res)
    # bake_res > 0 -> bakes unique Cycles PBR (BCR + NMO with AO/Pointiness/Dirt)
    # bake_res == 0 -> keeps 2K tiled multi-material PBR (best for 3-5m architectural assets)
    ITEMS = [
        ("Bamiyan_Karez_Wellhead", build_wellhead, {"deep_shaft": False}, PREFABS_PROPS, "Props/Bamiyan/", False, 0),
        ("TT_Bamiyan_Karez_Wellhead_Entrance", build_wellhead, {"deep_shaft": True}, PREFABS_TT, "Tunnels/TT/", True, 0),
        ("Bamiyan_Ziyarat", build_ziyarat, {}, PREFABS_PROPS, "Props/Bamiyan/", False, 0),
        ("Bamiyan_Chaikhana_Canopy", build_chaikhana, {}, PREFABS_PROPS, "Props/Bamiyan/", False, 0),
        ("Bamiyan_Tandoor_Oven", build_tandoor, {}, PREFABS_PROPS, "Props/Bamiyan/", False, 2048),
        ("Bamiyan_TrashPile_Mixed_01", trash_mixed_01, {}, PREFABS_TRASH, "Props/Bamiyan/Trash/", False, 1024),
        ("Bamiyan_TrashPile_Rubble_02", trash_rubble_02, {}, PREFABS_TRASH, "Props/Bamiyan/Trash/", False, 1024),
        ("Bamiyan_TrashPile_Burned_03", trash_burned_03, {}, PREFABS_TRASH, "Props/Bamiyan/Trash/", False, 1024),
        ("Bamiyan_Trash_Tires_01", trash_tires_01, {}, PREFABS_TRASH, "Props/Bamiyan/Trash/", False, 1024),
        ("Bamiyan_Trash_FuelDrum_Crushed", trash_fuel_drum, {}, PREFABS_TRASH, "Props/Bamiyan/Trash/", False, 1024),
        ("Bamiyan_Trash_Jerrycans_Old", trash_jerrycans, {}, PREFABS_TRASH, "Props/Bamiyan/Trash/", False, 1024),
        ("Bamiyan_Trash_BurlapSacks", trash_burlap_sacks, {}, PREFABS_TRASH, "Props/Bamiyan/Trash/", False, 1024),
        ("Bamiyan_Trash_CorrugatedSheet", trash_corrugated_sheet, {}, PREFABS_TRASH, "Props/Bamiyan/Trash/", False, 1024),
        ("Bamiyan_Trash_BrokenCart", trash_broken_cart, {}, PREFABS_TRASH, "Props/Bamiyan/Trash/", False, 1024),
        ("Bamiyan_Trash_CardboardAndCans", trash_cardboard_cans, {}, PREFABS_TRASH, "Props/Bamiyan/Trash/", False, 1024),
        ("Bamiyan_Cairn_Marker", build_cairn, {}, PREFABS_PROPS, "Props/Bamiyan/", False, 1024),
        ("Bamiyan_GrainStack_Mud", build_grain_stack, {}, PREFABS_PROPS, "Props/Bamiyan/", False, 1024),
        ("Bamiyan_LogBridge_Small", build_log_bridge, {}, PREFABS_PROPS, "Props/Bamiyan/", False, 0),
        ("Bamiyan_Terrace_DryWall", build_terrace_wall, {}, PREFABS_PROPS, "Props/Bamiyan/", False, 0),
    ]

    for name, fn, kwargs, pdir, psub, is_underground, bake_res in ITEMS:
        clear_scene()
        bm_vis, bm_col, me_vis = fn(name, **kwargs)
        bmesh.ops.triangulate(bm_vis, faces=bm_vis.faces[:])
        bmesh.ops.recalc_face_normals(bm_vis, faces=bm_vis.faces[:])
        for e in bm_vis.edges:
            if len(e.link_faces) == 2:
                e.smooth = e.calc_face_angle(0.0) < math.radians(42.0)
        bm_vis.to_mesh(me_vis)
        bm_vis.free()
        for p in me_vis.polygons:
            p.use_smooth = True
        assign_box_uv(me_vis, scale=0.55)

        ob_vis = bpy.data.objects.new(name + "_LOD0", me_vis)
        bpy.context.scene.collection.objects.link(ob_vis)

        if bake_res > 0:
            bake_prop_pbr(ob_vis, name, res=bake_res)

        arm_obj = None
        if name == "Bamiyan_Ziyarat":
            arm_obj = rig_and_animate_cloth(ob_vis, ("Bamiyan_Cloth_",), name, mode="ziyarat_flags")

        bmesh.ops.triangulate(bm_col, faces=bm_col.faces[:])
        bmesh.ops.recalc_face_normals(bm_col, faces=bm_col.faces[:])
        me_col = bpy.data.meshes.new("UTM_" + name)
        bm_col.to_mesh(me_col)
        bm_col.free()
        me_col.materials.append(bpy.data.materials.new("stone"))
        ob_col = bpy.data.objects.new("UTM_" + name, me_col)
        bpy.context.scene.collection.objects.link(ob_col)

        fbx_path = os.path.join(ASSETS_DIR, name + ".fbx")
        bpy.ops.object.select_all(action="DESELECT")
        ob_vis.select_set(True)
        ob_col.select_set(True)
        if arm_obj is not None:
            arm_obj.select_set(True)
        if is_underground:
            # Export TT_ socket Empty "1" at bottom tunnel opening (0.0, -4.20, -5.00), +Y pointing outward (-Y)
            sock_e = bpy.data.objects.new("1", None)
            sock_e.empty_display_type = "SINGLE_ARROW"
            sock_e.empty_display_size = 0.6
            sock_e.location = (0.0, -4.20, -5.00)
            sock_e.rotation_euler = (math.radians(-90.0), 0.0, math.pi)
            bpy.context.scene.collection.objects.link(sock_e)
            sock_e.select_set(True)
        bpy.context.view_layer.objects.active = ob_vis
        obj_types = {"MESH"}
        if is_underground:
            obj_types.add("EMPTY")
        if arm_obj is not None:
            obj_types.add("ARMATURE")
        bpy.ops.export_scene.fbx(
            filepath=fbx_path, use_selection=True, object_types=obj_types,
            mesh_smooth_type="EDGE", add_leaf_bones=False, bake_anim=(arm_obj is not None), path_mode="AUTO"
        )

        et_path = os.path.join(pdir, name + ".et")
        xob_ref = "Assets/Props/Bamiyan/%s.xob" % name
        if is_underground:
            et = f"""Building {{
 ID "{guid(name + '.id')}"
 UndergroundStructure 1
 components {{
  MeshObject "{{{guid(name + '.mesh')}}}" {{
   Object "{xob_ref}"
  }}
  RigidBody "{{{guid(name + '.body')}}}" {{
   LayerPreset "BuildingFireView"
   SimState Collision
   ModelGeometry 1
  }}
  LadderComponent "{{{guid(name + '.ladder')}}}" {{
  }}
  SP_TunnelExposureComponent "{{{guid(name + '.expo')}}}" {{
   m_bEntrance 1
   m_bKeepRendered 1
   m_bExposureControl 0
  }}
 }}
 {{
  GameEnvironmentProbeEntity : "{{565470F7BA530E0D}}Prefabs/Structures/Core/ProbeHouse_Base.et" {{
   ID "{guid(name + '.p1')}"
   coords 0 -1.5 0
   LVReflectionBrightness -5
   ReflectionColor 1 1 1 1
   LVDiffuseBrightness -5
   DiffuseColor 1 1 1 1
   {{
    ProbeVolume : "{{CD5BB05FBEEBAE01}}Prefabs/Structures/Core/ProbeVolume_Base.et" {{
     ID "{guid(name + '.pv1')}"
     Box BoundingVolume "{{{guid(name + '.bv1')}}}" {{
      Size 3.0 3.0 3.0
     }}
    }}
   }}
  }}
  GameEnvironmentProbeEntity : "{{565470F7BA530E0D}}Prefabs/Structures/Core/ProbeHouse_Base.et" {{
   ID "{guid(name + '.p2')}"
   coords 0 -4.2 0
   LVReflectionBrightness -11
   ReflectionColor 1 1 1 1
   LVDiffuseBrightness -11
   DiffuseColor 1 1 1 1
   {{
    ProbeVolume : "{{CD5BB05FBEEBAE01}}Prefabs/Structures/Core/ProbeVolume_Base.et" {{
     ID "{guid(name + '.pv2')}"
     Box BoundingVolume "{{{guid(name + '.bv2')}}}" {{
      Size 3.0 3.0 3.0
     }}
    }}
   }}
  }}
  GameEnvironmentProbeEntity : "{{565470F7BA530E0D}}Prefabs/Structures/Core/ProbeHouse_Base.et" {{
   ID "{guid(name + '.p3')}"
   coords 0 -4.9 -2.2
   LVReflectionBrightness -16
   ReflectionColor 1 1 1 1
   LVDiffuseBrightness -16
   DiffuseColor 1 1 1 1
   VisiblePercentBlack 90
   VisiblePercentWhite 55
   {{
    ProbeVolume : "{{CD5BB05FBEEBAE01}}Prefabs/Structures/Core/ProbeVolume_Base.et" {{
     ID "{guid(name + '.pv3')}"
     Box BoundingVolume "{{{guid(name + '.bv3')}}}" {{
      Size 3.2 2.8 5.2
     }}
    }}
   }}
  }}
 }}
}}
"""
        else:
            et = f"""GenericEntity {{
 ID "{guid(name + '.id')}"
 components {{
  MeshObject "{{{guid(name + '.mesh')}}}" {{
   Object "{xob_ref}"
  }}
  RigidBody "{{{guid(name + '.body')}}}" {{
   LayerPreset "BuildingFireView"
   SimState Collision
   ModelGeometry 1
  }}
 }}
}}
"""
        with open(et_path, "w", newline="\n", encoding="utf-8") as f:
            f.write(et)
        if not os.path.exists(et_path + ".meta"):
            with open(et_path + ".meta", "w", newline="\n", encoding="utf-8") as f:
                f.write(meta_text(guid(name + ".et"), "Prefabs/%s%s.et" % (psub, name), "EntityTemplateResourceClass"))

        print(f"BUILT HD {name}: LOD0={len(me_vis.polygons)} tris, UTM={len(me_col.polygons)} tris")

    print("ALL_HD_PROPS_DONE")

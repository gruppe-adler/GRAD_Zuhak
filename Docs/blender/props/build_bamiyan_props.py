"""Builds 4 Bamiyan props / small buildings + optional Wellhead Cave Entrance:
  1. Bamiyan_Karez_Wellhead            (Assets/Props/Bamiyan + Prefabs/Props/Bamiyan)
  2. TT_Bamiyan_Karez_Wellhead_Entrance (Assets/Props/Bamiyan + Prefabs/Tunnels/TT, 6m shaft + ladder rungs)
  3. Bamiyan_Ziyarat                   (Assets/Props/Bamiyan + Prefabs/Props/Bamiyan)
  4. Bamiyan_Chaikhana_Canopy          (Assets/Props/Bamiyan + Prefabs/Props/Bamiyan)
  5. Bamiyan_Tandoor_Oven              (Assets/Props/Bamiyan + Prefabs/Props/Bamiyan)

Run headless in Blender 4.5:
  blender.exe --factory-startup -b --python Docs/blender/props/build_bamiyan_props.py
"""
import os, sys, math, hashlib, random
import bpy, bmesh
from mathutils import Vector, Matrix, Euler

HERE = os.path.dirname(os.path.abspath(__file__))
ADDON = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
ASSETS_DIR = os.path.join(ADDON, "Assets", "Props", "Bamiyan")
DATA_DIR = os.path.join(ASSETS_DIR, "Data")
PREFABS_PROPS = os.path.join(ADDON, "Prefabs", "Props", "Bamiyan")
PREFABS_TT = os.path.join(ADDON, "Prefabs", "Tunnels", "Entries")  # underground prefabs moved here in the 2026-12-20 rename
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


# ---------------------------------------------------------------------------------------------------------------------
# Shared Materials (using already-imported .edds GUIDs in the project)

MATERIALS = {
    "Bamiyan_Mudbrick": """MatPBRBasic {
 Color 0.72 0.62 0.50 1
 RoughnessScale 1.2
 BCRMap "{A0A88751471D1A32}Assets/Structures/Castle3/Textures/lehm_albedo.edds"
 NMOMap "{C9CF2A465DF478F5}Assets/Structures/Castle3/Textures/lehm_normal.edds"
}
""",
    "Bamiyan_Whitewash": """MatPBRBasic {
 Color 0.92 0.90 0.85 1
 RoughnessScale 1.15
 BCRMap "{E85546DBC6EAC3BB}Assets/Structures/Castle3/Textures/lehm3_albedo.edds"
 NMOMap "{8132EBCCDC03A17C}Assets/Structures/Castle3/Textures/lehm3_normal.edds"
}
""",
    "Bamiyan_Sandstone": """MatPBRBasic {
 Color 0.76 0.64 0.50 1
 RoughnessScale 1.1
 BCRMap "{713F0274F6A785CC}Assets/Tunnels/Cave/Textures/Cave_Sandstone_BCR.edds"
 NMOMap "{49E7B9E62FD0D752}Assets/Tunnels/Cave/Textures/Cave_Sandstone_NMO.edds"
}
""",
    "Bamiyan_Wood": """MatPBRBasic {
 Color 0.34 0.27 0.20 1
 RoughnessScale 2.2
 DielectricReflectance 0.02
 BCRMap "{647D2367A4B91B22}Assets/_SharedData/Wood/ST_WoodPlanks_03_BCR.edds"
}
""",
    "Bamiyan_Cloth_Green": """MatPBRBasic {
 Color 0.14 0.34 0.18 1
 RoughnessScale 1.4
 Cull none
}
""",
    "Bamiyan_Cloth_Crimson": """MatPBRBasic {
 Color 0.42 0.13 0.12 1
 RoughnessScale 1.4
 Cull none
}
""",
    "Bamiyan_Reed": """MatPBRBasic {
 Color 0.64 0.54 0.36 1
 RoughnessScale 1.5
 Cull none
 BCRMap "{A0A88751471D1A32}Assets/Structures/Castle3/Textures/lehm_albedo.edds"
}
""",
    "Bamiyan_Metal": """MatPBRBasic {
 Color 0.18 0.17 0.16 1
 MetalnessScale 0.7
 RoughnessScale 0.8
}
""",
}


def ensure_materials():
    os.makedirs(DATA_DIR, exist_ok=True)
    refs = {}
    for mname, content in MATERIALS.items():
        ep = os.path.join(DATA_DIR, mname + ".emat")
        mp = ep + ".meta"
        with open(ep, "w", newline="\n", encoding="utf-8") as f:
            f.write(content)
        if not os.path.exists(mp):
            with open(mp, "w", newline="\n", encoding="utf-8") as f:
                f.write(meta_text(guid("emat." + mname), "Assets/Props/Bamiyan/Data/%s.emat" % mname, "EMATResourceClass"))
        refs[mname] = "{%s}Assets/Props/Bamiyan/Data/%s.emat" % (guid("emat." + mname), mname)
    return refs


# ---------------------------------------------------------------------------------------------------------------------
# BMesh helpers

def clear_scene():
    bpy.ops.object.select_all(action="SELECT")
    bpy.ops.object.delete(use_global=False)
    for col in (bpy.data.meshes, bpy.data.materials):
        for item in list(col):
            col.remove(item)


def get_mat_idx(me, mat_name):
    for i, m in enumerate(me.materials):
        if m and m.name == mat_name:
            return i
    m = bpy.data.materials.new(mat_name)
    me.materials.append(m)
    return len(me.materials) - 1


def add_box(bm, cx, cy, cz, sx, sy, sz, mat_idx=0, rot=(0.0, 0.0, 0.0), jitter=0.0, rng=None):
    mat = Matrix.Translation((cx, cy, cz)) @ Euler(rot, "XYZ").to_matrix().to_4x4() @ Matrix.Diagonal((sx, sy, sz, 1.0))
    res = bmesh.ops.create_cube(bm, size=1.0, matrix=mat)
    verts = res["verts"]
    faces = list({f for v in verts for f in v.link_faces})
    for f in faces:
        f.material_index = mat_idx
    if jitter > 0.0 and rng is not None:
        for v in verts:
            v.co += Vector((rng.uniform(-jitter, jitter), rng.uniform(-jitter, jitter), rng.uniform(-jitter * 0.5, jitter * 0.5)))
    return verts, faces


def add_cyl(bm, p0, p1, r0, r1=None, segs=10, mat_idx=0, cap=True):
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
    return verts, faces


def add_ring_wall(bm, cx, cy, z0, z1, r_in, r_out, segs=32, mat_idx=0, wobble=0.0, rng=None):
    ri0, ri1, ro0, ro1 = [], [], [], []
    for k in range(segs):
        a = 2.0 * math.pi * k / segs
        ca, sa = math.cos(a), math.sin(a)
        dw = rng.uniform(-wobble, wobble) if (wobble > 0 and rng) else 0.0
        ri0.append(bm.verts.new((cx + (r_in + dw * 0.3) * ca, cy + (r_in + dw * 0.3) * sa, z0)))
        ri1.append(bm.verts.new((cx + (r_in + dw * 0.3) * ca, cy + (r_in + dw * 0.3) * sa, z1)))
        ro0.append(bm.verts.new((cx + (r_out + dw) * ca, cy + (r_out + dw) * sa, z0)))
        ro1.append(bm.verts.new((cx + (r_out + dw) * ca, cy + (r_out + dw) * sa, z1)))
    for k in range(segs):
        k2 = (k + 1) % segs
        for quad in [
            (ri0[k], ri1[k], ri1[k2], ri0[k2]),   # inner wall (normals inward)
            (ro0[k2], ro1[k2], ro1[k], ro0[k]),   # outer wall (normals outward)
            (ri1[k], ro1[k], ro1[k2], ri1[k2]),   # top
            (ro0[k], ri0[k], ri0[k2], ro0[k2]),   # bottom
        ]:
            f = bm.faces.new(quad)
            f.material_index = mat_idx


def assign_box_uv(me, scale=0.45):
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
# 5 Asset Builders

def build_wellhead(name, deep_shaft=False):
    rng = random.Random(301)
    bm_vis = bmesh.new()
    bm_col = bmesh.new()
    me_vis = bpy.data.meshes.new(name + "_LOD0")

    m_mud = get_mat_idx(me_vis, "Bamiyan_Mudbrick")
    m_sand = get_mat_idx(me_vis, "Bamiyan_Sandstone")
    m_wood = get_mat_idx(me_vis, "Bamiyan_Wood")
    m_metal = get_mat_idx(me_vis, "Bamiyan_Metal")

    r_in, r_out = 1.05, 1.48
    z_bot = -6.0 if deep_shaft else -0.60

    # Stone/earth shaft curb + deep lining (for optional entrance)
    add_ring_wall(bm_vis, 0.0, 0.0, z_bot, 0.45, r_in, r_out, segs=32, mat_idx=m_mud, wobble=0.03, rng=rng)
    add_ring_wall(bm_col, 0.0, 0.0, z_bot, 0.62, r_in, r_out, segs=24, mat_idx=0)

    # 16 bevelled sandstone coping blocks on the top rim
    n_blocks = 16
    for k in range(n_blocks):
        a = 2.0 * math.pi * k / n_blocks
        r_mid = (r_in + r_out) * 0.5
        arc_l = 2.0 * math.pi * r_mid / n_blocks * 0.94
        add_box(bm_vis, r_mid * math.cos(a), r_mid * math.sin(a), 0.54,
                0.48, arc_l, 0.18, mat_idx=m_sand, rot=(0.0, 0.0, a), jitter=0.015, rng=rng)

    # Excavated spoil berm skirt around the wellhead (hides terrain holes)
    segs = 32
    r_rings = [1.40, 1.95, 2.65]
    z_rings = [0.22, 0.05, -0.55]
    rings = []
    for ri, (rr, zz) in enumerate(zip(r_rings, z_rings)):
        ring = []
        for k in range(segs):
            a = 2.0 * math.pi * k / segs
            wob = 1.0 + 0.14 * math.sin(a * 3 + ri) + 0.08 * math.cos(a * 5 - 0.5)
            ring.append(bm_vis.verts.new((rr * wob * math.cos(a), rr * wob * math.sin(a), zz + rng.uniform(-0.04, 0.04))))
        rings.append(ring)
    for ri in range(len(r_rings) - 1):
        for k in range(segs):
            k2 = (k + 1) % segs
            f = bm_vis.faces.new((rings[ri][k], rings[ri + 1][k], rings[ri + 1][k2], rings[ri][k2]))
            f.material_index = m_mud

    # Wooden A-frame winch over the well
    for sx in (-1.25, 1.25):
        add_cyl(bm_vis, (sx, -0.75, 0.45), (sx * 0.85, 0.0, 2.05), 0.075, 0.06, segs=8, mat_idx=m_wood)
        add_cyl(bm_vis, (sx, 0.75, 0.45), (sx * 0.85, 0.0, 2.05), 0.075, 0.06, segs=8, mat_idx=m_wood)
        add_cyl(bm_col, (sx, -0.75, 0.45), (sx * 0.85, 0.0, 2.05), 0.08, 0.07, segs=6, mat_idx=0)
        add_cyl(bm_col, (sx, 0.75, 0.45), (sx * 0.85, 0.0, 2.05), 0.08, 0.07, segs=6, mat_idx=0)
    # Top crossbeam + winch roller + crank + hanging rope & bucket
    add_cyl(bm_vis, (-1.25, 0.0, 1.98), (1.25, 0.0, 1.98), 0.065, 0.065, segs=8, mat_idx=m_wood)
    add_cyl(bm_vis, (-0.55, 0.0, 1.98), (0.55, 0.0, 1.98), 0.13, 0.13, segs=12, mat_idx=m_wood)
    add_cyl(bm_vis, (1.25, 0.0, 1.98), (1.42, 0.0, 1.98), 0.025, 0.025, segs=6, mat_idx=m_metal)
    add_cyl(bm_vis, (1.42, 0.0, 1.98), (1.42, 0.0, 1.72), 0.022, 0.022, segs=6, mat_idx=m_metal)
    add_cyl(bm_vis, (1.42, 0.0, 1.72), (1.58, 0.0, 1.72), 0.025, 0.025, segs=6, mat_idx=m_wood)
    add_cyl(bm_vis, (0.0, 0.0, 1.98), (0.0, 0.0, 1.05), 0.018, 0.018, segs=6, mat_idx=m_mud)
    add_cyl(bm_vis, (0.0, 0.0, 0.72), (0.0, 0.0, 1.02), 0.13, 0.16, segs=12, mat_idx=m_wood)

    # Optional entrance: wooden ladder mounted on the north (+Y) inner wall down the 6 m shaft
    if deep_shaft:
        for lx in (-0.26, 0.26):
            add_cyl(bm_vis, (lx, 0.92, -5.9), (lx, 0.92, 0.65), 0.035, 0.035, segs=6, mat_idx=m_wood)
            add_cyl(bm_col, (lx, 0.92, -5.9), (lx, 0.92, 0.65), 0.04, 0.04, segs=6, mat_idx=0)
        z_rung = -5.6
        while z_rung <= 0.45:
            add_cyl(bm_vis, (-0.26, 0.92, z_rung), (0.26, 0.92, z_rung), 0.025, 0.025, segs=6, mat_idx=m_wood)
            add_cyl(bm_col, (-0.26, 0.92, z_rung), (0.26, 0.92, z_rung), 0.03, 0.03, segs=6, mat_idx=0)
            z_rung += 0.34

    return bm_vis, bm_col, me_vis


def build_ziyarat(name):
    rng = random.Random(302)
    bm_vis = bmesh.new()
    bm_col = bmesh.new()
    me_vis = bpy.data.meshes.new(name + "_LOD0")

    m_white = get_mat_idx(me_vis, "Bamiyan_Whitewash")
    m_sand = get_mat_idx(me_vis, "Bamiyan_Sandstone")
    m_wood = get_mat_idx(me_vis, "Bamiyan_Wood")
    m_green = get_mat_idx(me_vis, "Bamiyan_Cloth_Green")
    m_red = get_mat_idx(me_vis, "Bamiyan_Cloth_Crimson")

    # Stone plinth base (embedded -0.35 m)
    add_box(bm_vis, 0.0, 0.0, 0.0, 2.30, 2.30, 0.70, mat_idx=m_sand, jitter=0.02, rng=rng)
    add_box(bm_col, 0.0, 0.0, 0.0, 2.30, 2.30, 0.70, mat_idx=0)

    # Whitewashed mudbrick shrine body (with recessed front candle niche)
    add_box(bm_vis, 0.0, 0.15, 1.12, 1.85, 1.55, 1.55, mat_idx=m_white, jitter=0.018, rng=rng)
    add_box(bm_vis, -0.62, -0.76, 1.12, 0.60, 0.32, 1.55, mat_idx=m_white, jitter=0.015, rng=rng)
    add_box(bm_vis, 0.62, -0.76, 1.12, 0.60, 0.32, 1.55, mat_idx=m_white, jitter=0.015, rng=rng)
    add_box(bm_vis, 0.0, -0.76, 0.55, 0.68, 0.32, 0.42, mat_idx=m_white, jitter=0.015, rng=rng)
    add_box(bm_vis, 0.0, -0.76, 1.65, 0.68, 0.32, 0.48, mat_idx=m_white, jitter=0.015, rng=rng)
    add_box(bm_col, 0.0, 0.0, 1.12, 1.85, 1.85, 1.55, mat_idx=0)

    # Low mud dome on top
    res = bmesh.ops.create_uvsphere(bm_vis, u_segments=20, v_segments=12, radius=0.86,
                                    matrix=Matrix.Translation((0.0, 0.0, 1.88)) @ Matrix.Diagonal((1.0, 1.0, 0.78, 1.0)))
    for v in res["verts"]:
        for f in v.link_faces:
            f.material_index = m_white
    bmesh.ops.create_uvsphere(bm_col, u_segments=12, v_segments=8, radius=0.86,
                              matrix=Matrix.Translation((0.0, 0.0, 1.88)) @ Matrix.Diagonal((1.0, 1.0, 0.78, 1.0)))

    # 4 tall wooden alam poles with colorful cloth flags
    poles = [
        (-1.25, -0.85, 3.35, 0.05, -0.04, m_green),
        (-1.45, -0.40, 2.95, -0.04, 0.03, m_red),
        (1.30, -0.70, 3.60, -0.03, -0.05, m_green),
        (1.48, -0.20, 3.15, 0.04, 0.04, m_red),
    ]
    for px, py, ph, tx, ty, fmat in poles:
        top = (px + tx * ph, py + ty * ph, ph)
        add_cyl(bm_vis, (px, py, -0.2), top, 0.035, 0.02, segs=7, mat_idx=m_wood)
        add_cyl(bm_col, (px, py, -0.2), top, 0.04, 0.03, segs=6, mat_idx=0)
        # Triangular/tattered cloth flag
        v0 = bm_vis.verts.new(top)
        v1 = bm_vis.verts.new((top[0] + 0.48, top[1] + 0.12, top[2] - 0.55))
        v2 = bm_vis.verts.new((px + tx * (ph - 1.05), py + ty * (ph - 1.05), ph - 1.05))
        f = bm_vis.faces.new((v0, v1, v2))
        f.material_index = fmat

    return bm_vis, bm_col, me_vis


def build_chaikhana(name):
    rng = random.Random(303)
    bm_vis = bmesh.new()
    bm_col = bmesh.new()
    me_vis = bpy.data.meshes.new(name + "_LOD0")

    m_mud = get_mat_idx(me_vis, "Bamiyan_Mudbrick")
    m_wood = get_mat_idx(me_vis, "Bamiyan_Wood")
    m_reed = get_mat_idx(me_vis, "Bamiyan_Reed")
    m_rug = get_mat_idx(me_vis, "Bamiyan_Cloth_Crimson")
    m_metal = get_mat_idx(me_vis, "Bamiyan_Metal")

    # U-shaped low rammed-earth walls (open toward -Y road)
    add_box(bm_vis, 0.0, 1.15, 0.35, 3.50, 0.36, 1.20, mat_idx=m_mud, jitter=0.02, rng=rng)
    add_box(bm_vis, -1.62, 0.0, 0.35, 0.36, 2.50, 1.20, mat_idx=m_mud, jitter=0.02, rng=rng)
    add_box(bm_vis, 1.62, 0.0, 0.35, 0.36, 2.50, 1.20, mat_idx=m_mud, jitter=0.02, rng=rng)
    add_box(bm_col, 0.0, 1.15, 0.35, 3.50, 0.36, 1.20, mat_idx=0)
    add_box(bm_col, -1.62, 0.0, 0.35, 0.36, 2.50, 1.20, mat_idx=0)
    add_box(bm_col, 1.62, 0.0, 0.35, 0.36, 2.50, 1.20, mat_idx=0)

    # 4 crooked poplar corner posts + roof beams + reed-mat canopy
    posts = [(-1.60, -1.10, 2.25), (1.60, -1.10, 2.28), (-1.60, 1.15, 2.42), (1.60, 1.15, 2.45)]
    for px, py, ph in posts:
        add_cyl(bm_vis, (px, py, -0.2), (px + rng.uniform(-0.04, 0.04), py + rng.uniform(-0.04, 0.04), ph), 0.07, 0.055, segs=8, mat_idx=m_wood)
        add_cyl(bm_col, (px, py, -0.2), (px, py, ph), 0.07, 0.06, segs=6, mat_idx=0)
    add_cyl(bm_vis, (-1.80, -1.10, 2.22), (1.80, -1.10, 2.24), 0.055, 0.055, segs=7, mat_idx=m_wood)
    add_cyl(bm_vis, (-1.80, 1.15, 2.38), (1.80, 1.15, 2.40), 0.055, 0.055, segs=7, mat_idx=m_wood)
    for rx in (-1.55, -0.52, 0.52, 1.55):
        add_cyl(bm_vis, (rx, -1.25, 2.26), (rx, 1.28, 2.42), 0.04, 0.04, segs=6, mat_idx=m_wood)

    # Sloped reed-mat roof canopy
    add_box(bm_vis, 0.0, 0.02, 2.38, 3.65, 2.65, 0.06, mat_idx=m_reed, rot=(-0.06, 0.0, 0.0))
    add_box(bm_col, 0.0, 0.02, 2.38, 3.65, 2.65, 0.08, mat_idx=0, rot=(-0.06, 0.0, 0.0))

    # Raised wooden takht seating platform + faded rug + teapot
    add_box(bm_vis, 0.0, 0.08, 0.40, 2.45, 1.65, 0.08, mat_idx=m_wood)
    add_box(bm_col, 0.0, 0.08, 0.20, 2.45, 1.65, 0.44, mat_idx=0)
    for lx in (-1.10, 1.10):
        for ly in (-0.65, 0.80):
            add_box(bm_vis, lx, ly, 0.18, 0.09, 0.09, 0.40, mat_idx=m_wood)
    add_box(bm_vis, 0.0, 0.08, 0.455, 2.15, 1.40, 0.03, mat_idx=m_rug)
    add_cyl(bm_vis, (0.45, -0.25, 0.47), (0.45, -0.25, 0.65), 0.10, 0.07, segs=10, mat_idx=m_metal)

    return bm_vis, bm_col, me_vis


def build_tandoor(name):
    rng = random.Random(304)
    bm_vis = bmesh.new()
    bm_col = bmesh.new()
    me_vis = bpy.data.meshes.new(name + "_LOD0")

    m_mud = get_mat_idx(me_vis, "Bamiyan_Mudbrick")
    m_sand = get_mat_idx(me_vis, "Bamiyan_Sandstone")
    m_wood = get_mat_idx(me_vis, "Bamiyan_Wood")

    # L-shaped mudbrick windbreak wall + low oven bench
    add_box(bm_vis, 0.0, 0.85, 0.45, 2.65, 0.34, 1.45, mat_idx=m_mud, jitter=0.02, rng=rng)
    add_box(bm_vis, -1.16, 0.0, 0.45, 0.34, 1.95, 1.45, mat_idx=m_mud, jitter=0.02, rng=rng)
    add_box(bm_vis, 0.0, 0.15, 0.15, 2.25, 1.35, 0.70, mat_idx=m_mud, jitter=0.015, rng=rng)
    add_box(bm_col, 0.0, 0.85, 0.45, 2.65, 0.34, 1.45, mat_idx=0)
    add_box(bm_col, -1.16, 0.0, 0.45, 0.34, 1.95, 1.45, mat_idx=0)
    add_box(bm_col, 0.0, 0.15, 0.15, 2.25, 1.35, 0.70, mat_idx=0)

    # Domed tandoor clay oven with top opening
    add_ring_wall(bm_vis, -0.22, 0.05, 0.48, 1.12, 0.24, 0.48, segs=20, mat_idx=m_mud, wobble=0.015, rng=rng)
    add_cyl(bm_col, (-0.22, 0.05, 0.48), (-0.22, 0.05, 1.12), 0.48, 0.40, segs=12, mat_idx=0)

    # Firewood pile on the left
    for row, count in [(0, 4), (1, 3), (2, 2)]:
        for i in range(count):
            lx = -1.65 - (i - (count - 1) * 0.5) * 0.14
            lz = 0.07 + row * 0.11
            add_cyl(bm_vis, (lx, -0.45, lz), (lx + rng.uniform(-0.02, 0.02), 0.35, lz), 0.06, 0.055, segs=7, mat_idx=m_wood)

    # 2 terracotta water jugs on the right
    for jx, jy, jr in [(1.28, -0.35, 0.14), (1.52, -0.15, 0.11)]:
        add_cyl(bm_vis, (jx, jy, 0.0), (jx, jy, 0.32), jr * 0.7, jr, segs=10, mat_idx=m_sand)
        add_cyl(bm_vis, (jx, jy, 0.32), (jx, jy, 0.48), jr, jr * 0.45, segs=10, mat_idx=m_sand)

    return bm_vis, bm_col, me_vis


# ---------------------------------------------------------------------------------------------------------------------
# Export Pipeline

BUILDERS = [
    ("Bamiyan_Karez_Wellhead", build_wellhead, {"deep_shaft": False}, ASSETS_DIR, PREFABS_PROPS, False),
    ("TT_Bamiyan_Karez_Wellhead_Entrance", build_wellhead, {"deep_shaft": True}, ASSETS_DIR, PREFABS_TT, True),
    ("Bamiyan_Ziyarat", build_ziyarat, {}, ASSETS_DIR, PREFABS_PROPS, False),
    ("Bamiyan_Chaikhana_Canopy", build_chaikhana, {}, ASSETS_DIR, PREFABS_PROPS, False),
    ("Bamiyan_Tandoor_Oven", build_tandoor, {}, ASSETS_DIR, PREFABS_PROPS, False),
]

emat_refs = ensure_materials()
os.makedirs(PREFABS_PROPS, exist_ok=True)
os.makedirs(PREFABS_TT, exist_ok=True)

for name, fn, kwargs, out_asset_dir, out_prefab_dir, is_underground in BUILDERS:
    clear_scene()
    bm_vis, bm_col, me_vis = fn(name, **kwargs)
    bmesh.ops.triangulate(bm_vis, faces=bm_vis.faces[:])
    bmesh.ops.recalc_face_normals(bm_vis, faces=bm_vis.faces[:])
    bm_vis.to_mesh(me_vis)
    bm_vis.free()

    for p in me_vis.polygons:
        p.use_smooth = False
    assign_box_uv(me_vis, scale=0.45)

    ob_vis = bpy.data.objects.new(name + "_LOD0", me_vis)
    bpy.context.scene.collection.objects.link(ob_vis)

    bmesh.ops.triangulate(bm_col, faces=bm_col.faces[:])
    bmesh.ops.recalc_face_normals(bm_col, faces=bm_col.faces[:])
    me_col = bpy.data.meshes.new("UTM_" + name)
    bm_col.to_mesh(me_col)
    bm_col.free()
    m_col = bpy.data.materials.new("stone")
    me_col.materials.append(m_col)
    ob_col = bpy.data.objects.new("UTM_" + name, me_col)
    bpy.context.scene.collection.objects.link(ob_col)

    fbx_path = os.path.join(out_asset_dir, name + ".fbx")
    ob_vis.select_set(True)
    ob_col.select_set(True)
    bpy.context.view_layer.objects.active = ob_vis
    bpy.ops.export_scene.fbx(
        filepath=fbx_path,
        use_selection=True,
        object_types={"MESH"},
        mesh_smooth_type="EDGE",
        add_leaf_bones=False,
        bake_anim=False,
        path_mode="AUTO",
    )

    # Write prefab (.et + .et.meta)
    xob_meta = os.path.join(out_asset_dir, name + ".xob.meta")
    xob_ref = "Assets/Props/Bamiyan/%s.xob" % name
    # 2026-12-20 prefab rename: underground prefabs moved to Prefabs/Tunnels/Entries/ and dropped the TT_ prefix
    pname = name[3:] if (is_underground and name.startswith("TT_")) else name
    et_path = os.path.join(out_prefab_dir, pname + ".et")
    prefab_rel = ("Prefabs/Tunnels/Entries/%s.et" % pname) if is_underground else ("Prefabs/Props/Bamiyan/%s.et" % name)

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
  SP_TunnelExposureComponent "{{{guid(name + '.expo')}}}" {{
   m_bKeepRendered 1
   m_bExposureControl 0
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
            f.write(meta_text(guid(name + ".et"), prefab_rel, "EntityTemplateResourceClass"))

    print(f"BUILT {name}: LOD0={len(me_vis.polygons)} tris, UTM={len(me_col.polygons)} tris")

print("ALL_BAMIYAN_PROPS_DONE")

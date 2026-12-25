"""Photogrammetry-grade Traditional Afghan Pulley Wells Builder (3-Iteration Craft Pipeline)
Builds TWO distinct traditional Bamiyan/Afghan pulley wells using high-density displaced organic
geometry + multi-material 2K photo-scanned PBR slots (>= 1500 px/m):

1. Bamiyan_Well_Pulley_01.fbx - Circular river-stone & hand-packed mud-mortar courtyard pulley well
   * Displaced organic clay-mortar core + 3 tiers of irregular multi-sized river stones + chinking stones
   * Irregular cobblestone splash apron with damp stone center + carved stone water trough
   * Gnarled, knot-displaced forked poplar Y-posts + crossbeam + iron straps & shackle
   * Open 6-spoke wooden pulley wheel + braided hemp rope coiled onto side cleat peg

2. Bamiyan_Well_Pulley_02.fbx - Square mudbrick & timber-roofed windlass crank well
   * Actual 3D staggered sun-baked mudbrick courses + inner shaft brickwork
   * Broken-edged 3D peeling clay-plaster patches revealing bricks underneath
   * Rough-hewn lapped timber rim cap beams + irregular flat-stone perimeter splash plinth
   * Braced poplar A-frame posts + knee braces + iron-banded split-log windlass barrel
   * 12+ tight hemp rope coils + forged iron S-shaped hand crank
   * Sloped poplar-rafter & protruding reed-stick + mud-packed thatch gable shade roof

Run headless:
  blender --background --factory-startup --python-exit-code 1 --python Docs/blender/build_afghan_wells_photogram.py
"""
import os
import math
import random
import time
import shutil
import bpy
import bmesh
from mathutils import Vector, Matrix, noise

ADDON = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
ASSETS_DIR = os.path.join(ADDON, "Assets", "Props", "Bamiyan")
TEX_DIR = os.path.join(ASSETS_DIR, "Textures")
SCRATCH = os.path.join(os.path.expanduser("~"), ".gemini", "antigravity", "brain", "6c785114-7254-4a19-9998-b8728c631b9e", "scratch")
ITER_TAG = os.environ.get("WELL_ITER", "iter1")
OUT_RENDERS = os.path.join(SCRATCH, f"afghan_wells_{ITER_TAG}")
os.makedirs(OUT_RENDERS, exist_ok=True)


def fbm3(p, octaves=3, lacunarity=2.1, gain=0.5):
    """Deterministic 3D fractal noise for photogrammetry-style organic surface irregularity."""
    amp = 1.0
    freq = 1.0
    total = 0.0
    norm = 0.0
    for _ in range(octaves):
        total += noise.noise(p * freq) * amp
        norm += amp
        amp *= gain
        freq *= lacunarity
    return total / max(norm, 1e-6)


def set_triplanar_uvs(uv_layer, faces, scale=1.0, offset=(0.0, 0.0)):
    """Real-world metric tri-planar UVs with guaranteed up-to-date face normals (zero stretching!)."""
    ox, oy = offset
    for f in faces:
        f.normal_update()
        n = f.normal
        ax, ay, az = abs(n.x), abs(n.y), abs(n.z)
        for loop in f.loops:
            co = loop.vert.co
            if az >= ax and az >= ay:
                u, v = co.x * scale + ox, co.y * scale + oy
            elif ax >= ay and ax >= az:
                u, v = co.y * scale + ox, co.z * scale + oy
            else:
                u, v = co.x * scale + ox, co.z * scale + oy
            loop[uv_layer].uv = (u, v)


def add_gnarled_log(bm, uv_layer, p0, p1, r0, r1, segs, rings, mat_idx,
                    bow=0.0, bow_dir=Vector((1, 0, 0)), bark_amp=0.006, rng=None, uv_scale=0.85,
                    knot_z=None, split_groove=False):
    """Organic photogrammetry-style rough-hewn poplar log with knots, crook, bark ridges, and longitudinal UVs."""
    p0 = Vector(p0); p1 = Vector(p1)
    axis = p1 - p0
    length = axis.length
    if length < 1e-5:
        return []
    z_dir = axis.normalized()
    ref = Vector((0, 0, 1)) if abs(z_dir.z) < 0.9 else Vector((1, 0, 0))
    x_dir = z_dir.cross(ref).normalized()
    y_dir = z_dir.cross(x_dir).normalized()

    u_off = rng.uniform(0.0, 1.0) if rng else 0.0
    v_off = rng.uniform(0.0, 1.0) if rng else 0.0
    seed_v = Vector((rng.uniform(-50, 50), rng.uniform(-50, 50), rng.uniform(-50, 50))) if rng else Vector((0, 0, 0))

    ring_verts = []
    for ri in range(rings + 1):
        t = ri / float(rings)
        # Natural organic crook (primary bow + subtle S-curve)
        center = (
            p0.lerp(p1, t)
            + bow_dir * (bow * math.sin(math.pi * t))
            + y_dir * (bow * 0.25 * math.sin(2.0 * math.pi * t))
        )
        r_base = r0 + (r1 - r0) * t
        ring = []
        for si in range(segs):
            ang = 2.0 * math.pi * si / segs
            # Longitudinal bark flutes + 3D fbm organic bump
            n_pt = Vector((math.cos(ang) * 1.4, math.sin(ang) * 1.4, t * length * 1.8)) + seed_v
            rad = r_base + fbm3(n_pt, octaves=3) * bark_amp
            # Optional wood-split drying crack along one side
            if split_groove and abs(ang - 0.6) < 0.14 and 0.1 < t < 0.9:
                rad -= r_base * 0.14
            # Optional knot bulge
            if knot_z is not None:
                for kz, ka in knot_z:
                    dk = math.hypot((t - kz) * length * 4.5, (ang - ka) * 1.5)
                    if dk < 0.45:
                        rad += (1.0 - dk / 0.45) * r_base * 0.22
            pt = center + (x_dir * math.cos(ang) + y_dir * math.sin(ang)) * rad
            # Slightly uneven adze-cut end bevel
            if ri == 0 or ri == rings:
                pt += z_dir * (fbm3(n_pt * 2.0, octaves=2) * 0.008)
            ring.append(bm.verts.new(pt))
        ring_verts.append(ring)

    new_faces = []
    for ri in range(rings):
        t0 = (ri / float(rings)) * length * uv_scale + v_off
        t1 = ((ri + 1) / float(rings)) * length * uv_scale + v_off
        rA, rB = ring_verts[ri], ring_verts[ri + 1]
        for si in range(segs):
            sn = (si + 1) % segs
            f = bm.faces.new((rA[si], rA[sn], rB[sn], rB[si]))
            f.material_index = mat_idx
            f.smooth = True
            u0 = (si / float(segs)) * (2.0 * math.pi * r0 * uv_scale) + u_off
            u1 = ((si + 1) / float(segs)) * (2.0 * math.pi * r0 * uv_scale) + u_off
            f.loops[0][uv_layer].uv = (u0, t0)
            f.loops[1][uv_layer].uv = (u1, t0)
            f.loops[2][uv_layer].uv = (u1, t1)
            f.loops[3][uv_layer].uv = (u0, t1)
            new_faces.append(f)

    f0 = bm.faces.new(list(reversed(ring_verts[0]))); f0.material_index = mat_idx; new_faces.append(f0)
    f1 = bm.faces.new(ring_verts[-1]); f1.material_index = mat_idx; new_faces.append(f1)
    set_triplanar_uvs(uv_layer, [f0, f1], scale=uv_scale * 1.4, offset=(u_off, v_off))
    return new_faces


def add_sculpted_stone(bm, uv_layer, center, rx, ry, rz, rot_mat, mat_idx, rng, subdiv=2, uv_scale=1.15, flat_top=False):
    """Organic photogrammetry-sculpted river boulder / cobble with multi-octave erosion & natural flat faces."""
    ret = bmesh.ops.create_icosphere(bm, subdivisions=subdiv, radius=1.0)
    verts = ret["verts"]
    vset = set(verts)
    seed_v = Vector((rng.uniform(-40, 40), rng.uniform(-40, 40), rng.uniform(-40, 40)))
    for v in verts:
        p = v.co.copy()
        n1 = fbm3(p * 1.45 + seed_v, octaves=3)
        # Natural river-worn slight faceting + flattening
        pz = p.z
        if flat_top and pz > 0.45:
            pz = 0.45 + (pz - 0.45) * 0.35
        elif abs(pz) > 0.65:
            pz = math.copysign(0.65 + (abs(pz) - 0.65) * 0.55, pz)
        disp = 1.0 + n1 * 0.24
        local = Vector((p.x * rx * disp, p.y * ry * disp, pz * rz * (1.0 + n1 * 0.16)))
        v.co = center + (rot_mat @ local)

    faces = [f for f in bm.faces if all(v in vset for v in f.verts)]
    for f in faces:
        f.material_index = mat_idx
        f.smooth = True
    set_triplanar_uvs(uv_layer, faces, scale=uv_scale, offset=(rng.uniform(0, 1), rng.uniform(0, 1)))
    return faces


def add_weathered_brick(bm, uv_layer, center, sx, sy, sz, rot_mat, mat_idx, rng, uv_scale=1.2):
    """Chipped, sun-baked Afghan mudbrick with subdivided chamfered/eroded edges (never a sharp CG cube!)."""
    ret = bmesh.ops.create_cube(bm, size=1.0)
    verts = ret["verts"]
    vset = set(verts)
    edges = [e for e in bm.edges if e.verts[0] in vset and e.verts[1] in vset]
    ret_bev = bmesh.ops.bevel(bm, geom=edges, offset=0.14, segments=1, affect='EDGES', clamp_overlap=True)
    brick_v = set(ret_bev["verts"])
    sv = Vector((rng.uniform(-40, 40), rng.uniform(-40, 40), rng.uniform(-40, 40)))
    for v in brick_v:
        p = v.co.copy()
        n = fbm3(p * 2.5 + sv, octaves=2)
        local = Vector((
            p.x * sx * (1.0 + n * 0.08),
            p.y * sy * (1.0 + n * 0.08),
            p.z * sz * (1.0 + n * 0.10),
        ))
        v.co = center + (rot_mat @ local)
    faces = [f for f in bm.faces if all(v in brick_v for v in f.verts)]
    for f in faces:
        f.material_index = mat_idx
        f.smooth = False
    set_triplanar_uvs(uv_layer, faces, scale=uv_scale, offset=(rng.uniform(0, 1), rng.uniform(0, 1)))
    return faces


def add_tube(bm, uv_layer, pts, radius, segs, mat_idx, uv_scale=2.5, close_ends=True, twist_amp=0.0):
    """Sweep a circular or twisted-strand rope/iron tube along a 3D polyline."""
    rings = []
    cum_len = [0.0]
    for i in range(1, len(pts)):
        cum_len.append(cum_len[-1] + (pts[i] - pts[i - 1]).length)
    prev_x = None
    for i, p in enumerate(pts):
        tang = (pts[1] - pts[0]).normalized() if i == 0 else ((pts[-1] - pts[-2]).normalized() if i == len(pts) - 1 else (pts[i + 1] - pts[i - 1]).normalized())
        if prev_x is None:
            ref = Vector((0, 0, 1)) if abs(tang.z) < 0.9 else Vector((1, 0, 0))
            x_dir = tang.cross(ref).normalized()
        else:
            x_dir = prev_x - tang * prev_x.dot(tang)
            if x_dir.length < 1e-4:
                ref = Vector((0, 0, 1)) if abs(tang.z) < 0.9 else Vector((1, 0, 0))
                x_dir = tang.cross(ref).normalized()
            else:
                x_dir.normalize()
        y_dir = tang.cross(x_dir).normalized()
        prev_x = x_dir
        r_cur = radius[i] if isinstance(radius, (list, tuple)) else radius
        ring = []
        for si in range(segs):
            ang = 2.0 * math.pi * si / segs
            # Multi-strand rope twist profile (3 helical lobes along length!)
            r_mod = r_cur * (1.0 + twist_amp * math.sin(3.0 * ang + cum_len[i] * 55.0)) if twist_amp > 0.0 else r_cur
            pt = p + (x_dir * math.cos(ang) + y_dir * math.sin(ang)) * r_mod
            ring.append(bm.verts.new(pt))
        rings.append(ring)

    new_faces = []
    for i in range(len(rings) - 1):
        v0, v1 = cum_len[i] * uv_scale, cum_len[i + 1] * uv_scale
        rA, rB = rings[i], rings[i + 1]
        for si in range(segs):
            sn = (si + 1) % segs
            f = bm.faces.new((rA[si], rA[sn], rB[sn], rB[si]))
            f.material_index = mat_idx
            f.smooth = True
            f.loops[0][uv_layer].uv = (si / float(segs), v0)
            f.loops[1][uv_layer].uv = ((si + 1) / float(segs), v0)
            f.loops[2][uv_layer].uv = ((si + 1) / float(segs), v1)
            f.loops[3][uv_layer].uv = (si / float(segs), v1)
            new_faces.append(f)
    if close_ends:
        f0 = bm.faces.new(list(reversed(rings[0]))); f0.material_index = mat_idx; new_faces.append(f0)
        f1 = bm.faces.new(rings[-1]); f1.material_index = mat_idx; new_faces.append(f1)
        set_triplanar_uvs(uv_layer, [f0, f1], scale=uv_scale)
    return new_faces


def make_ubx_box(name, x0, x1, y0, y1, z0, z1):
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    sx, sy, sz = x1 - x0, y1 - y0, z1 - z0
    cx, cy, cz = 0.5 * (x0 + x1), 0.5 * (y0 + y1), 0.5 * (z0 + z1)
    for v in bm.verts:
        v.co = Vector((v.co.x * sx + cx, v.co.y * sy + cy, v.co.z * sz + cz))
    bmesh.ops.triangulate(bm, faces=bm.faces[:])
    m = bpy.data.meshes.new(name)
    bm.to_mesh(m); bm.free()
    o = bpy.data.objects.new(name, m)
    bpy.context.scene.collection.objects.link(o)
    return o


def build_lods_and_export(stem, lod0_obj, colliders, out_fbx):
    lods = [lod0_obj]
    for idx, ratio in ((1, 0.45), (2, 0.20)):
        dup = lod0_obj.copy()
        dup.data = lod0_obj.data.copy()
        dup.name = f"{stem}_LOD{idx}"
        bpy.context.scene.collection.objects.link(dup)
        mod = dup.modifiers.new("Decimate", 'DECIMATE')
        mod.ratio = ratio
        bpy.context.view_layer.objects.active = dup
        bpy.ops.object.modifier_apply(modifier=mod.name)
        lods.append(dup)

    tmp_fbx = os.path.join(SCRATCH, f"{stem}_{ITER_TAG}.fbx")
    bpy.ops.export_scene.fbx(
        filepath=tmp_fbx,
        use_selection=False,
        apply_scale_options='FBX_SCALE_ALL',
        axis_forward='-Z',
        axis_up='Y',
        mesh_smooth_type='FACE',
        bake_anim=False,
    )
    for _ in range(5):
        try:
            shutil.copyfile(tmp_fbx, out_fbx)
            break
        except OSError:
            time.sleep(0.4)
    print(f"BUILT {stem} [{ITER_TAG}]: LOD0={len(lod0_obj.data.polygons)} LOD1={len(lods[1].data.polygons)} LOD2={len(lods[2].data.polygons)}")


# ==================================================================================================
# WELL 01: Photogrammetry River-Stone & Hand-Packed Mud-Mortar Courtyard Pulley Well
# ==================================================================================================
def build_well_pulley_01():
    stem = "Bamiyan_Well_Pulley_01"
    rng = random.Random(9011)
    bpy.ops.wm.read_factory_settings(use_empty=True)

    mat_names = [
        "Well_RiverStone",    # 0 -> AfghanHouse_InteriorStone
        "Well_ClayMortar",    # 1 -> Bamiyan_Mudbrick
        "Well_PoplarTimber",  # 2 -> Bamiyan_PoplarBark
        "Well_PulleyWood",    # 3 -> Bamiyan_Wood
        "Well_ForgedIron",    # 4 -> AfghanHouse_ForgedIron
        "Well_HempRope",      # 5 -> Bamiyan_Clothesline_Rope
        "Well_CarvedStone",   # 6 -> Bamiyan_Sandstone
        "Well_WaterDark",     # 7 -> Bamiyan_Well_Water
    ]
    mesh = bpy.data.meshes.new(f"{stem}_LOD0")
    for mn in mat_names:
        mesh.materials.append(bpy.data.materials.new(mn))
    obj = bpy.data.objects.new(f"{stem}_LOD0", mesh)
    bpy.context.scene.collection.objects.link(obj)

    bm = bmesh.new()
    uv = bm.loops.layers.uv.new("UVMap")

    # 1. Irregular organically displaced mud-and-gravel splash apron bed (NOT a flat disc!)
    apron_segs = 36
    apron_rings = [0.42, 0.65, 0.88, 1.08, 1.18]
    ap_grid = []
    for ri, r_nom in enumerate(apron_rings):
        ring = []
        for si in range(apron_segs):
            a = 2.0 * math.pi * si / apron_segs
            r = r_nom + fbm3(Vector((math.cos(a) * 1.8, math.sin(a) * 1.8, ri * 0.7)), 3) * (0.055 if ri >= 3 else 0.02)
            z = (0.058 if ri < 4 else 0.0) + fbm3(Vector((math.cos(a) * 2.5, math.sin(a) * 2.5, 1.2)), 3) * (0.014 if ri < 4 else 0.0)
            ring.append(bm.verts.new((math.cos(a) * r, math.sin(a) * r, max(0.0, z))))
        ap_grid.append(ring)
    ap_faces = []
    for ri in range(len(ap_grid) - 1):
        for si in range(apron_segs):
            sn = (si + 1) % apron_segs
            f = bm.faces.new((ap_grid[ri][si], ap_grid[ri][sn], ap_grid[ri + 1][sn], ap_grid[ri + 1][si]))
            f.material_index = 1; f.smooth = True; ap_faces.append(f)
    set_triplanar_uvs(uv, ap_faces, scale=0.85)

    # Cobblestone apron paving: outer border ring of 24 irregular flat stones + inner scattered flat cobbles
    for i in range(24):
        a = 2.0 * math.pi * i / 24 + rng.uniform(-0.04, 0.04)
        rr = 1.04 + rng.uniform(-0.04, 0.04)
        pos = Vector((math.cos(a) * rr, math.sin(a) * rr, 0.036 + rng.uniform(-0.008, 0.008)))
        rm = Matrix.Rotation(a + rng.uniform(-0.25, 0.25), 3, 'Z')
        add_sculpted_stone(bm, uv, pos, rng.uniform(0.10, 0.145), rng.uniform(0.09, 0.13), rng.uniform(0.038, 0.052), rm, 0, rng, subdiv=2, flat_top=True)
    for i in range(18):
        a = 2.0 * math.pi * i / 18 + rng.uniform(-0.08, 0.08)
        rr = 0.78 + rng.uniform(-0.05, 0.05)
        pos = Vector((math.cos(a) * rr, math.sin(a) * rr, 0.034 + rng.uniform(-0.006, 0.006)))
        rm = Matrix.Rotation(a + rng.uniform(-0.4, 0.4), 3, 'Z')
        add_sculpted_stone(bm, uv, pos, rng.uniform(0.085, 0.125), rng.uniform(0.075, 0.11), rng.uniform(0.034, 0.046), rm, 0, rng, subdiv=2, flat_top=True)

    # 2. Heavily displaced organic hand-packed clay-mortar well core (40 segs x 12 vertical rings!)
    segs = 40
    z_out_levels = [0.02 + (0.78 * k / 11.0) for k in range(12)]
    z_in_levels = [-1.70, -0.90, -0.25, 0.04, 0.28, 0.54, 0.80]
    outer_rings = []
    for zi, z in enumerate(z_out_levels):
        ring = []
        # Slight natural barrel taper (wider at base 0.65m, slightly narrower 0.61m at top)
        r_base = 0.655 - 0.042 * (zi / 11.0)
        for s in range(segs):
            a = 2.0 * math.pi * s / segs
            n_val = fbm3(Vector((math.cos(a) * 2.2, math.sin(a) * 2.2, z * 3.2)), octaves=3)
            r = r_base + n_val * 0.038
            ring.append(bm.verts.new((math.cos(a) * r, math.sin(a) * r, z)))
        outer_rings.append(ring)

    inner_rings = []
    for zi, z in enumerate(z_in_levels):
        ring = []
        for s in range(segs):
            a = 2.0 * math.pi * s / segs
            n_val = fbm3(Vector((math.cos(a) * 2.6, math.sin(a) * 2.6, z * 2.4 + 9.0)), octaves=3)
            r = 0.39 + n_val * 0.024
            ring.append(bm.verts.new((math.cos(a) * r, math.sin(a) * r, z)))
        inner_rings.append(ring)

    core_faces = []
    for i in range(len(outer_rings) - 1):
        rA, rB = outer_rings[i], outer_rings[i + 1]
        for s in range(segs):
            sn = (s + 1) % segs
            f = bm.faces.new((rA[s], rA[sn], rB[sn], rB[s]))
            f.material_index = 1; f.smooth = True; core_faces.append(f)
    for i in range(len(inner_rings) - 1):
        rA, rB = inner_rings[i], inner_rings[i + 1]
        for s in range(segs):
            sn = (s + 1) % segs
            f = bm.faces.new((rA[sn], rA[s], rB[s], rB[sn]))
            f.material_index = 0 if i >= 2 else 1; f.smooth = True; core_faces.append(f)
    for s in range(segs):
        sn = (s + 1) % segs
        f = bm.faces.new((outer_rings[-1][s], outer_rings[-1][sn], inner_rings[-1][sn], inner_rings[-1][s]))
        f.material_index = 1; core_faces.append(f)
    set_triplanar_uvs(uv, core_faces, scale=0.95)

    # Dark water disc deep in shaft
    w_ring = [bm.verts.new((math.cos(2 * math.pi * s / 20) * 0.42, math.sin(2 * math.pi * s / 20) * 0.42, -1.55)) for s in range(20)]
    fw = bm.faces.new(w_ring); fw.material_index = 7
    set_triplanar_uvs(uv, [fw], scale=1.0)

    # 3. 3-tier photogrammetry river-stone masonry packed DENSELY into the displaced mud-mortar curb!
    # Base anchor boulders (15 large tightly-fitted stones)
    for i in range(15):
        a = 2.0 * math.pi * i / 15 + rng.uniform(-0.04, 0.04)
        pos = Vector((math.cos(a) * 0.625, math.sin(a) * 0.625, 0.105 + rng.uniform(-0.012, 0.012)))
        rm = Matrix.Rotation(a + rng.uniform(-0.12, 0.12), 3, 'Z') @ Matrix.Rotation(rng.uniform(-0.12, 0.12), 3, 'Y')
        add_sculpted_stone(bm, uv, pos, rng.uniform(0.095, 0.125), rng.uniform(0.140, 0.180), rng.uniform(0.068, 0.086), rm, 0, rng, subdiv=2)

    # 8 tightly stacked courses of irregular multi-sized river stones right up under the capstones!
    for course in range(8):
        z_c = 0.20 + course * 0.078
        r_course = 0.630 - course * 0.005
        a = rng.uniform(0.0, 0.35)
        a_end = a + 2.0 * math.pi - 0.14
        while a < a_end:
            w_stone = rng.uniform(0.095, 0.148)
            h_stone = rng.uniform(0.044, 0.058)
            d_stone = rng.uniform(0.080, 0.112)
            pos = Vector((math.cos(a) * r_course, math.sin(a) * r_course, z_c + rng.uniform(-0.010, 0.010)))
            rm = Matrix.Rotation(a, 3, 'Z') @ Matrix.Rotation(rng.uniform(-0.12, 0.12), 3, 'X')
            add_sculpted_stone(bm, uv, pos, d_stone, w_stone, h_stone, rm, 0, rng, subdiv=2)
            # Small chinking wedge stone tucked into mortar joint
            if rng.random() < 0.45:
                ac = a + (w_stone / r_course) * 0.78
                pos_c = Vector((math.cos(ac) * (r_course + 0.018), math.sin(ac) * (r_course + 0.018), z_c + rng.uniform(-0.025, 0.025)))
                add_sculpted_stone(bm, uv, pos_c, 0.044, 0.056, 0.026, Matrix.Rotation(ac, 3, 'Z'), 0, rng, subdiv=1)
            a += (w_stone * 1.46) / r_course + rng.uniform(0.01, 0.035)

    # Inner upper shaft stone lining (2 visible courses inside the mouth so looking down looks genuinely stone-lined!)
    for ic in range(2):
        zi = 0.56 + ic * 0.13
        for i in range(12):
            a = 2.0 * math.pi * i / 12 + ic * 0.26
            pos = Vector((math.cos(a) * 0.40, math.sin(a) * 0.40, zi + rng.uniform(-0.01, 0.01)))
            add_sculpted_stone(bm, uv, pos, 0.055, 0.105, 0.058, Matrix.Rotation(a, 3, 'Z'), 0, rng, subdiv=1)

    # Top ring of 14 broad irregular river-slab capstones overhanging slightly (Z = 0.80..0.85m)
    for i in range(14):
        a = 2.0 * math.pi * i / 14 + rng.uniform(-0.025, 0.025)
        pos = Vector((math.cos(a) * 0.515, math.sin(a) * 0.515, 0.808 + rng.uniform(-0.006, 0.006)))
        rm = Matrix.Rotation(a + rng.uniform(-0.06, 0.06), 3, 'Z')
        add_sculpted_stone(bm, uv, pos, rng.uniform(0.150, 0.172), rng.uniform(0.130, 0.155), rng.uniform(0.048, 0.058), rm, 0, rng, subdiv=2, flat_top=True)

    # 4. Gnarled poplar timber posts (forked/notched tops!) + crossbeam + iron binding straps + tie-off peg
    add_gnarled_log(bm, uv, (-0.79, 0.01, 0.01), (-0.76, -0.01, 2.22), 0.068, 0.052, 14, 14, 2,
                    bow=0.038, bow_dir=Vector((0.7, 0.7, 0)), bark_amp=0.009, rng=rng,
                    knot_z=[(0.35, 1.2), (0.72, 4.1)], split_groove=True)
    # Small forked branch stub at top of left post cradling the crossbeam!
    add_gnarled_log(bm, uv, (-0.76, -0.01, 1.92), (-0.78, -0.07, 2.18), 0.036, 0.026, 10, 5, 2, bark_amp=0.006, rng=rng)

    add_gnarled_log(bm, uv, (0.79, -0.01, 0.01), (0.76, 0.02, 2.20), 0.066, 0.050, 14, 14, 2,
                    bow=-0.032, bow_dir=Vector((0.8, -0.6, 0)), bark_amp=0.009, rng=rng,
                    knot_z=[(0.28, 2.6), (0.64, 5.2)], split_groove=True)
    add_gnarled_log(bm, uv, (0.76, 0.01, 1.92), (0.78, 0.07, 2.17), 0.034, 0.025, 10, 5, 2, bark_amp=0.006, rng=rng)

    # Crossbeam cradled in the forked tops at Z = 2.02m
    add_gnarled_log(bm, uv, (-1.02, 0.0, 2.03), (1.02, 0.0, 2.01), 0.052, 0.047, 14, 14, 2,
                    bow=0.018, bow_dir=Vector((0, 0.3, 0.95)), bark_amp=0.008, rng=rng,
                    knot_z=[(0.22, 0.5), (0.78, 3.3)], split_groove=True)

    # Forged iron bolt pins + binding straps at both post/beam joints
    for sx in (-0.765, 0.765):
        add_gnarled_log(bm, uv, (sx, -0.08, 2.02), (sx, 0.08, 2.02), 0.012, 0.012, 8, 1, 4, bark_amp=0.0, rng=rng)
    # Side tie-off wooden cleat peg on right post
    add_gnarled_log(bm, uv, (0.74, -0.05, 1.05), (0.88, 0.04, 1.25), 0.020, 0.016, 10, 4, 3, bark_amp=0.003, rng=rng)

    # 5. Forged iron mounting collar, hanging link, U-bracket & open 6-spoke wooden pulley wheel
    add_gnarled_log(bm, uv, (-0.028, 0.0, 2.02), (0.028, 0.0, 2.02), 0.059, 0.059, 14, 1, 4, bark_amp=0.001, rng=rng)
    shackle_pts = [Vector((0.0, math.cos(a) * 0.032, 1.91 + math.sin(a) * 0.046)) for a in [2 * math.pi * i / 16 for i in range(17)]]
    add_tube(bm, uv, shackle_pts, 0.009, 8, 4, uv_scale=2.0, close_ends=False)
    u_pts = [Vector((0, -0.050, 1.63)), Vector((0, -0.050, 1.84)), Vector((0, -0.028, 1.87)),
             Vector((0,  0.028, 1.87)), Vector((0,  0.050, 1.84)), Vector((0,  0.050, 1.63))]
    add_tube(bm, uv, u_pts, 0.012, 8, 4, uv_scale=2.0)
    add_gnarled_log(bm, uv, (0.0, -0.068, 1.66), (0.0, 0.068, 1.66), 0.014, 0.014, 10, 1, 4, bark_amp=0.0, rng=rng)

    wheel_c = Vector((0.0, 0.0, 1.66))
    for dy in (-0.025, 0.025):
        rim_pts = [wheel_c + Vector((math.cos(2 * math.pi * i / 28) * 0.160, dy, math.sin(2 * math.pi * i / 28) * 0.160)) for i in range(29)]
        add_tube(bm, uv, rim_pts, 0.018, 8, 3, uv_scale=1.5, close_ends=False)
    groove_pts = [wheel_c + Vector((math.cos(2 * math.pi * i / 28) * 0.136, 0.0, math.sin(2 * math.pi * i / 28) * 0.136)) for i in range(29)]
    add_tube(bm, uv, groove_pts, 0.015, 8, 3, uv_scale=1.5, close_ends=False)
    add_gnarled_log(bm, uv, (0.0, -0.038, 1.66), (0.0, 0.038, 1.66), 0.044, 0.044, 12, 1, 3, bark_amp=0.001, rng=rng)
    for k in range(6):
        a = k * math.pi / 3.0
        add_gnarled_log(bm, uv, wheel_c, wheel_c + Vector((math.cos(a) * 0.145, 0.0, math.sin(a) * 0.145)), 0.013, 0.011, 8, 2, 3, bark_amp=0.001, rng=rng)

    # 6. Multi-strand twisted braided hemp rope (twist_amp=0.14 gives genuine 3D rope strands!)
    rope_pts = [Vector((-0.146, 0.0, -1.55)), Vector((-0.146, 0.0, 0.35)), Vector((-0.146, 0.0, 1.66))]
    for k in range(1, 11):
        a = math.pi - (k / 10.0) * (math.pi * 0.72)
        rope_pts.append(wheel_c + Vector((math.cos(a) * 0.146, 0.0, math.sin(a) * 0.146)))
    rope_pts.extend([Vector((0.46, 0.0, 1.44)), Vector((0.77, 0.0, 1.18))])
    add_tube(bm, uv, rope_pts, 0.012, 9, 5, uv_scale=4.5, twist_amp=0.14)

    for w_i in range(5):
        zw = 1.10 + w_i * 0.023
        wrap_pts = [Vector((0.77 + math.cos(2 * math.pi * s / 16) * 0.070, math.sin(2 * math.pi * s / 16) * 0.070, zw + s * 0.0012)) for s in range(17)]
        add_tube(bm, uv, wrap_pts, 0.012, 8, 5, uv_scale=4.5, close_ends=False, twist_amp=0.14)
    tail_pts = [Vector((0.70, 0.02, 1.10)), Vector((0.68, 0.03, 0.92)), Vector((0.67, 0.01, 0.74))]
    add_tube(bm, uv, tail_pts, 0.011, 8, 5, uv_scale=4.5, twist_amp=0.14)

    # 7. Hand-carved organic stone water trough resting on front-right cobblestone apron
    tc = Vector((0.56, -0.68, 0.065))
    t_rot = Matrix.Rotation(math.radians(-28.0), 4, 'Z')
    t_outer = [(-0.28, -0.17), (0.28, -0.17), (0.31, -0.10), (0.31, 0.10), (0.28, 0.17), (-0.28, 0.17), (-0.31, 0.10), (-0.31, -0.10)]
    t_inner = [(-0.20, -0.11), (0.20, -0.11), (0.22, -0.06), (0.22, 0.06), (0.20, 0.11), (-0.20, 0.11), (-0.22, 0.06), (-0.22, -0.06)]
    r_bot = [bm.verts.new(tc + (t_rot @ Vector((x * 0.86, y * 0.86, 0.0)))) for (x, y) in t_outer]
    r_mid = [bm.verts.new(tc + (t_rot @ Vector((x * 1.03, y * 1.03, 0.095 + rng.uniform(-0.006, 0.006))))) for (x, y) in t_outer]
    r_top = [bm.verts.new(tc + (t_rot @ Vector((x, y, 0.175 + rng.uniform(-0.006, 0.006))))) for (x, y) in t_outer]
    r_rim = [bm.verts.new(tc + (t_rot @ Vector((x, y, 0.172 + rng.uniform(-0.005, 0.005))))) for (x, y) in t_inner]
    r_cav = [bm.verts.new(tc + (t_rot @ Vector((x * 0.88, y * 0.88, 0.065)))) for (x, y) in t_inner]
    t_faces = []
    nt = len(t_outer)
    for i in range(nt):
        ni = (i + 1) % nt
        t_faces.append(bm.faces.new((r_bot[i], r_bot[ni], r_mid[ni], r_mid[i])))
        t_faces.append(bm.faces.new((r_mid[i], r_mid[ni], r_top[ni], r_top[i])))
        t_faces.append(bm.faces.new((r_top[i], r_top[ni], r_rim[ni], r_rim[i])))
        t_faces.append(bm.faces.new((r_rim[i], r_rim[ni], r_cav[ni], r_cav[i])))
    t_faces.append(bm.faces.new(list(reversed(r_bot))))
    t_faces.append(bm.faces.new(r_cav))
    for f in t_faces: f.material_index = 6; f.smooth = True
    set_triplanar_uvs(uv, t_faces, scale=1.1)
    tw_verts = [bm.verts.new(tc + (t_rot @ Vector((x * 0.94, y * 0.94, 0.140)))) for (x, y) in t_inner]
    ftw = bm.faces.new(tw_verts); ftw.material_index = 7
    set_triplanar_uvs(uv, [ftw], scale=1.0)

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    bmesh.ops.triangulate(bm, faces=bm.faces[:])
    bm.to_mesh(mesh); bm.free()
    mesh.update()

    cols = [
        make_ubx_box(f"UBX_{stem}_Curb", -0.66, 0.66, -0.66, 0.66, 0.0, 0.85),
        make_ubx_box(f"UBX_{stem}_PostL", -0.86, -0.68, -0.09, 0.09, 0.0, 2.22),
        make_ubx_box(f"UBX_{stem}_PostR",  0.68,  0.86, -0.09, 0.09, 0.0, 2.22),
        make_ubx_box(f"UBX_{stem}_Beam",  -1.02,  1.02, -0.08, 0.08, 1.94, 2.10),
    ]
    build_lods_and_export(stem, obj, cols, os.path.join(ASSETS_DIR, f"{stem}.fbx"))


# ==================================================================================================
# WELL 02: Photogrammetry Mudbrick & Timber-Roofed Windlass Crank Well (Bamiyan_Well_Pulley_02)
# ==================================================================================================
def build_well_pulley_02():
    stem = "Bamiyan_Well_Pulley_02"
    rng = random.Random(5527)
    bpy.ops.wm.read_factory_settings(use_empty=True)

    mat_names = [
        "Well_MudbrickWall",  # 0 -> AfghanHouse_InteriorBrick (exposed weathered mudbrick courses!)
        "Well_ClayPlaster",   # 1 -> Bamiyan_Mudbrick (broken 3D clay-plaster patches + inner mortar!)
        "Well_PlinthStone",   # 2 -> AfghanHouse_InteriorStone (irregular perimeter flat stones!)
        "Well_PoplarTimber",  # 3 -> Bamiyan_PoplarBark (braced posts, rafters, rim cap beams!)
        "Well_DrumWood",      # 4 -> AfghanHouse_WoodPlanks (split-log windlass drum!)
        "Well_ForgedIron",    # 5 -> AfghanHouse_ForgedIron (S-crank, axle, drum end-bands!)
        "Well_HempRope",      # 6 -> Bamiyan_Clothesline_Rope (12+ rope coils on drum + vertical drop!)
        "Well_ReedThatch",    # 7 -> Bamiyan_Reed (protruding reed bundles + gable thatch roof!)
        "Well_WaterDark",     # 8 -> Bamiyan_Well_Water (deep dark water surface inside shaft!)
    ]
    mesh = bpy.data.meshes.new(f"{stem}_LOD0")
    for mn in mat_names:
        mesh.materials.append(bpy.data.materials.new(mn))
    obj = bpy.data.objects.new(f"{stem}_LOD0", mesh)
    bpy.context.scene.collection.objects.link(obj)

    bm = bmesh.new()
    uv = bm.loops.layers.uv.new("UVMap")

    # 1. Dense irregular flat-stone splash plinth wrapping completely around all 4 sides + corners!
    for side in range(4):
        rot_s = Matrix.Rotation(side * math.pi * 0.5, 3, 'Z')
        for k in range(6):
            u = -0.86 + k * 0.34 + rng.uniform(-0.035, 0.035)
            v = -0.84 + rng.uniform(-0.045, 0.045)
            pos = rot_s @ Vector((u, v, 0.042 + rng.uniform(-0.008, 0.008)))
            rm = rot_s @ Matrix.Rotation(rng.uniform(-0.20, 0.20), 3, 'Z')
            add_sculpted_stone(bm, uv, pos, rng.uniform(0.15, 0.20), rng.uniform(0.13, 0.18), rng.uniform(0.044, 0.062), rm, 2, rng, subdiv=2, flat_top=True)

    # 2. Inner square well core + deep dark brick-lined shaft (outer 0.64m half-width, inner 0.44m half-width, Z=-1.75..0.76m)
    def add_square_ring(z, half_w, jitter=0.0):
        pts = [(-half_w, -half_w), (half_w, -half_w), (half_w, half_w), (-half_w, half_w)]
        ring = []
        for i in range(4):
            pA, pB = Vector((pts[i][0], pts[i][1], z)), Vector((pts[(i + 1) % 4][0], pts[(i + 1) % 4][1], z))
            for sub in range(4):
                p = pA.lerp(pB, sub / 4.0)
                if jitter > 0.0:
                    p.x += fbm3(p * 3.1, 2) * jitter
                    p.y += fbm3(p * 3.1 + Vector((7, 7, 7)), 2) * jitter
                ring.append(bm.verts.new(p))
        return ring

    in_rings = [add_square_ring(z, 0.44, 0.012) for z in (-1.70, -0.80, 0.0, 0.38, 0.76)]
    out_rings = [add_square_ring(z, 0.635, 0.014) for z in (0.0, 0.25, 0.50, 0.76)]
    core_f = []
    n_sq = len(in_rings[0])
    for i in range(len(in_rings) - 1):
        for s in range(n_sq):
            sn = (s + 1) % n_sq
            f = bm.faces.new((in_rings[i][sn], in_rings[i][s], in_rings[i + 1][s], in_rings[i + 1][sn]))
            f.material_index = 0 if i >= 2 else 1; core_f.append(f)
    for i in range(len(out_rings) - 1):
        for s in range(n_sq):
            sn = (s + 1) % n_sq
            f = bm.faces.new((out_rings[i][s], out_rings[i][sn], out_rings[i + 1][sn], out_rings[i + 1][s]))
            f.material_index = 1; core_f.append(f)
    for s in range(n_sq):
        sn = (s + 1) % n_sq
        f = bm.faces.new((out_rings[-1][s], out_rings[-1][sn], in_rings[-1][sn], in_rings[-1][s]))
        f.material_index = 1; core_f.append(f)
    set_triplanar_uvs(uv, core_f, scale=0.95)

    # Dark water surface deep inside square shaft
    wf_v = [bm.verts.new((x, y, -1.55)) for (x, y) in ((-0.45, -0.45), (0.45, -0.45), (0.45, 0.45), (-0.45, 0.45))]
    fw = bm.faces.new(wf_v); fw.material_index = 8
    set_triplanar_uvs(uv, [fw], scale=1.0)

    # 3. Actual 3D staggered sun-baked mudbrick courses flush at corners & tucked snug under timber cap beams!
    for side in range(4):
        rot_s = Matrix.Rotation(side * math.pi * 0.5, 3, 'Z')
        for course in range(8):
            zc = 0.055 + course * 0.095
            stagger = 0.102 if (course % 2 == 1) else 0.0
            for bi in range(7):
                u = -0.60 + bi * 0.205 + stagger
                bw = 0.192 * rng.uniform(0.95, 1.03)
                # Clamp brick flush with the 0.65m square corner (zero protruding Lego teeth!)
                u_left = max(-0.650, u - bw * 0.5)
                u_right = min(0.650, u + bw * 0.5)
                if (u_right - u_left) < 0.07:
                    continue
                u_mid = 0.5 * (u_left + u_right)
                bw_clamped = u_right - u_left
                pos = rot_s @ Vector((u_mid, -0.635 + rng.uniform(-0.005, 0.007), zc + rng.uniform(-0.004, 0.004)))
                rm = rot_s @ Matrix.Rotation(rng.uniform(-0.03, 0.03), 3, 'Z') @ Matrix.Rotation(rng.uniform(-0.02, 0.02), 3, 'X')
                add_weathered_brick(bm, uv, pos, bw_clamped, 0.072, 0.078 * rng.uniform(0.93, 1.05), rm, 0, rng)

    # 4. Smoothly contoured organic 3D peeling clay-plaster patches (ZERO blocky stair-steps!)
    #    Each patch is a smooth radially-perturbed organic pillowed sheet pressed over the mudbricks!
    for side in range(4):
        rot_s = Matrix.Rotation(side * math.pi * 0.5, 3, 'Z')
        # 2 organic plaster patches per wall (left-lower & right-lower corners, leaving upper-center bricks exposed!)
        patch_specs = [
            (-0.44 + rng.uniform(-0.06, 0.06), 0.24 + rng.uniform(-0.04, 0.05), 0.26, 0.26),
            ( 0.44 + rng.uniform(-0.06, 0.06), 0.28 + rng.uniform(-0.05, 0.06), 0.28, 0.30),
        ]
        for (cu, cz, ru, rz) in patch_specs:
            # Build smooth radial organic disc (2 rings: outer tapered edge + inner full-thickness center)
            n_rad = 18
            sv = Vector((rng.uniform(-30, 30), rng.uniform(-30, 30), side * 4.1))
            c_vert = bm.verts.new(rot_s @ Vector((max(-0.62, min(0.62, cu)), -0.680, max(0.04, min(0.72, cz)))))
            mid_ring = []
            out_ring = []
            for ri in range(n_rad):
                a = 2.0 * math.pi * ri / n_rad
                r_jit = 1.0 + fbm3(Vector((math.cos(a) * 1.8, math.sin(a) * 1.8, 0.0)) + sv, 3) * 0.35
                um = max(-0.655, min(0.655, cu + math.cos(a) * ru * 0.62 * r_jit))
                zm = max(0.015, min(0.745, cz + math.sin(a) * rz * 0.62 * r_jit))
                uo = max(-0.665, min(0.665, cu + math.cos(a) * ru * r_jit))
                zo = max(0.010, min(0.755, cz + math.sin(a) * rz * r_jit))
                tm = -0.678 - fbm3(Vector((um * 4, zm * 4, side)), 2) * 0.010
                to = -0.642  # outer edge tapers smoothly flush into the brick wall!
                mid_ring.append(bm.verts.new(rot_s @ Vector((um, tm, zm))))
                out_ring.append(bm.verts.new(rot_s @ Vector((uo, to, zo))))
            pf = []
            for ri in range(n_rad):
                rn = (ri + 1) % n_rad
                pf.append(bm.faces.new((c_vert, mid_ring[ri], mid_ring[rn])))
                pf.append(bm.faces.new((mid_ring[ri], out_ring[ri], out_ring[rn], mid_ring[rn])))
            for f in pf:
                f.material_index = 1
                f.smooth = True
            set_triplanar_uvs(uv, pf, scale=0.85)

    # 5. Four rough-hewn lapped timber cap beams framing the square well mouth (Z = 0.76..0.85m)
    # Front/back beams (-Y, +Y) spanning full width X=-0.72..+0.72
    for sy in (-0.57, 0.57):
        add_gnarled_log(bm, uv, (-0.73, sy, 0.805), (0.73, sy, 0.805), 0.056, 0.054, 10, 10, 3,
                        bow=0.008, bow_dir=Vector((0, 0, 1)), bark_amp=0.006, rng=rng, split_groove=True)
    # Left/right beams (-X, +X) spanning Y=-0.72..+0.72 slightly lapped
    for sx in (-0.57, 0.57):
        add_gnarled_log(bm, uv, (sx, -0.71, 0.815), (sx, 0.71, 0.815), 0.052, 0.050, 10, 10, 3,
                        bow=0.008, bow_dir=Vector((0, 0, 1)), bark_amp=0.006, rng=rng, split_groove=True)

    # 6. Two sturdy braced poplar vertical posts (X = +-0.58m, Z = 0.76..2.32m) + 4 angled knee braces
    for sx in (-0.58, 0.58):
        add_gnarled_log(bm, uv, (sx, 0.0, 0.74), (sx, 0.0, 2.30), 0.064, 0.056, 14, 14, 3,
                        bow=0.018 * (1 if sx > 0 else -1), bow_dir=Vector((1, 0.3, 0)), bark_amp=0.008, rng=rng,
                        knot_z=[(0.4, 1.5), (0.75, 4.2)], split_groove=True)
        # Front & back knee braces supporting the gable eaves
        for sy in (-1.0, 1.0):
            add_gnarled_log(bm, uv, (sx, sy * 0.03, 1.68), (sx, sy * 0.44, 2.02), 0.036, 0.032, 10, 6, 3, bark_amp=0.004, rng=rng)
        # Horizontal tie beam across top of each post (along Y) supporting roof eaves
        add_gnarled_log(bm, uv, (sx, -0.68, 2.04), (sx, 0.68, 2.04), 0.044, 0.042, 10, 8, 3, bark_amp=0.005, rng=rng)

    # 7. Thick split-log wooden windlass drum (Z = 1.48m, X = -0.50..+0.50m, R = 0.135m) + iron end bands + axle + S-crank!
    add_gnarled_log(bm, uv, (-0.50, 0.0, 1.48), (0.50, 0.0, 1.48), 0.138, 0.135, 18, 10, 4,
                    bark_amp=0.007, rng=rng, split_groove=True)
    # Iron end-binding bands on both ends of drum
    for sx in (-0.47, 0.47):
        add_gnarled_log(bm, uv, (sx - 0.022, 0.0, 1.48), (sx + 0.022, 0.0, 1.48), 0.143, 0.143, 18, 1, 5, bark_amp=0.001, rng=rng)
    # Central iron axle rod passing through both posts
    add_gnarled_log(bm, uv, (-0.68, 0.0, 1.48), (0.72, 0.0, 1.48), 0.018, 0.018, 10, 2, 5, bark_amp=0.0, rng=rng)
    # Iron bearing collars bolted onto both posts
    for sx in (-0.64, 0.64):
        add_gnarled_log(bm, uv, (sx - 0.015, 0.0, 1.48), (sx + 0.015, 0.0, 1.48), 0.042, 0.042, 12, 1, 5, bark_amp=0.0, rng=rng)

    # Forged iron S-shaped hand crank on the right side (+X) + weathered wooden grip sleeve
    crank_pts = [
        Vector((0.71, 0.0, 1.48)),
        Vector((0.76, 0.0, 1.48)),
        Vector((0.78, -0.04, 1.38)),
        Vector((0.79, -0.10, 1.24)),
        Vector((0.80, -0.14, 1.15)),
        Vector((0.84, -0.15, 1.13)),
        Vector((1.03, -0.15, 1.13)),
    ]
    add_tube(bm, uv, crank_pts, 0.017, 10, 5, uv_scale=2.0)
    add_gnarled_log(bm, uv, (0.85, -0.15, 1.13), (1.02, -0.15, 1.13), 0.024, 0.023, 10, 3, 4, bark_amp=0.002, rng=rng)

    # 8. 13 thicker organic coils of braided hemp rope wound around the windlass barrel + vertical drop into shaft!
    coil_pts = []
    n_coils = 13
    for ci in range(n_coils * 14 + 1):
        t = ci / 14.0
        ang = t * 2.0 * math.pi
        xc = -0.23 + (t / float(n_coils)) * 0.46
        r_coil = 0.153 + 0.004 * math.sin(ang * 2.0 + ci * 0.3)
        coil_pts.append(Vector((xc, math.cos(ang) * r_coil, 1.48 + math.sin(ang) * r_coil)))
    add_tube(bm, uv, coil_pts, 0.017, 9, 6, uv_scale=4.5, twist_amp=0.16)
    drop_pts = [Vector((0.23, 0.150, 1.48)), Vector((0.20, 0.11, 0.70)), Vector((0.18, 0.06, -1.55))]
    add_tube(bm, uv, drop_pts, 0.014, 9, 6, uv_scale=4.5, twist_amp=0.16)

    # 9. Sloped poplar-rafter & dense protruding reed-stick + mud-packed thatch gable shade roof (Z = 2.02..2.54m)
    add_gnarled_log(bm, uv, (-0.90, 0.0, 2.48), (0.90, 0.0, 2.48), 0.048, 0.045, 12, 10, 3, bark_amp=0.006, rng=rng)
    for sy in (-0.64, 0.64):
        add_gnarled_log(bm, uv, (-0.90, sy, 2.04), (0.90, sy, 2.04), 0.042, 0.040, 10, 10, 3, bark_amp=0.005, rng=rng)

    for sgn in (-1.0, 1.0):
        for ri in range(7):
            rx = -0.78 + ri * 0.26 + rng.uniform(-0.015, 0.015)
            p_top = Vector((rx, 0.0, 2.50))
            p_bot = Vector((rx, sgn * 0.84, 1.93))
            add_gnarled_log(bm, uv, p_top, p_bot, 0.028, 0.024, 8, 5, 3, bark_amp=0.004, rng=rng)
        # 2 horizontal wooden lath battens per slope supporting the reed layer
        for lt in (0.32, 0.68):
            add_gnarled_log(bm, uv, (-0.86, sgn * (0.82 * lt), 2.51 - 0.56 * lt), (0.86, sgn * (0.82 * lt), 2.51 - 0.56 * lt), 0.018, 0.017, 8, 6, 3, bark_amp=0.003, rng=rng)
        # 30 uneven protruding reed-stick bundles sticking out past the eaves!
        for si in range(30):
            sx = -0.86 + si * 0.059 + rng.uniform(-0.018, 0.018)
            overhang = rng.uniform(0.84, 0.98)
            p_top = Vector((sx, sgn * 0.03, 2.54 + rng.uniform(-0.012, 0.012)))
            p_bot = Vector((sx + rng.uniform(-0.025, 0.025), sgn * overhang, 1.92 - (overhang - 0.82) * 0.68))
            add_gnarled_log(bm, uv, p_top, p_bot, 0.013, 0.009, 6, 3, 7, bark_amp=0.003, rng=rng)

        # Organically displaced mud-and-straw packed thatch blanket (ALL solidified faces get Well_ReedThatch + UVs!)
        nx_r, ny_r = 16, 9
        r_grid = []
        for iy in range(ny_r + 1):
            ty = iy / float(ny_r)
            row = []
            for ix in range(nx_r + 1):
                tx = ix / float(nx_r)
                x = -0.89 + tx * 1.78
                y = sgn * (0.0 + ty * 0.85)
                z = 2.56 - ty * 0.59 + fbm3(Vector((x * 3.0, y * 3.0, sgn * 3.0)), octaves=3) * 0.032
                row.append(bm.verts.new((x, y, z)))
            r_grid.append(row)
        rf = []
        for iy in range(ny_r):
            for ix in range(nx_r):
                if sgn > 0:
                    f = bm.faces.new((r_grid[iy][ix], r_grid[iy][ix + 1], r_grid[iy + 1][ix + 1], r_grid[iy + 1][ix]))
                else:
                    f = bm.faces.new((r_grid[iy][ix + 1], r_grid[iy][ix], r_grid[iy + 1][ix], r_grid[iy + 1][ix + 1]))
                f.material_index = 7; f.smooth = True; rf.append(f)
        bm.normal_update()
        prev_faces = set(bm.faces)
        bmesh.ops.solidify(bm, geom=rf, thickness=0.048)
        new_sol_faces = [f for f in bm.faces if f not in prev_faces]
        all_rf = list(set(rf + new_sol_faces))
        for f in all_rf:
            f.material_index = 7
            f.smooth = True
        set_triplanar_uvs(uv, all_rf, scale=0.95)

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    bmesh.ops.triangulate(bm, faces=bm.faces[:])
    bm.to_mesh(mesh); bm.free()
    mesh.update()

    cols = [
        make_ubx_box(f"UBX_{stem}_Curb", -0.68, 0.68, -0.68, 0.68, 0.0, 0.86),
        make_ubx_box(f"UBX_{stem}_PostL", -0.66, -0.50, -0.09, 0.09, 0.74, 2.30),
        make_ubx_box(f"UBX_{stem}_PostR",  0.50,  0.66, -0.09, 0.09, 0.74, 2.30),
        make_ubx_box(f"UBX_{stem}_Roof",  -0.90,  0.90, -0.86, 0.86, 1.92, 2.58),
    ]
    build_lods_and_export(stem, obj, cols, os.path.join(ASSETS_DIR, f"{stem}.fbx"))


def render_pbr_audit():
    """Render overview + 40cm first-person close-up of BOTH wells with real BCR + NMO normal maps!"""
    tex_bcr = {
        "Well_RiverStone":   os.path.join(ADDON, r"Prefabs\Structures\AfghanHouses\_Layers\HouseLayer_RubbleStone_BCR.tif"),
        "Well_PlinthStone":  os.path.join(ADDON, r"Prefabs\Structures\AfghanHouses\_Layers\HouseLayer_RubbleStone_BCR.tif"),
        "Well_MudbrickWall": os.path.join(ADDON, r"Prefabs\Structures\AfghanHouses\_Layers\HouseLayer_Mudbrick_BCR.tif"),
        "Well_ClayMortar":   os.path.join(TEX_DIR, "Bamiyan_ClayPlaster_BCR.tif"),
        "Well_ClayPlaster":  os.path.join(TEX_DIR, "Bamiyan_ClayPlaster_BCR.tif"),
        "Well_PoplarTimber": os.path.join(TEX_DIR, "Bamiyan_PoplarBark_BCR.tif"),
        "Well_PulleyWood":   os.path.join(TEX_DIR, "Bamiyan_WeatheredPlanks_BCR.tif"),
        "Well_DrumWood":     os.path.join(ADDON, r"Prefabs\Structures\AfghanHouses\_Layers\HouseLayer_WeatheredPlanks_BCR.tif"),
        "Well_ForgedIron":   os.path.join(TEX_DIR, "Bamiyan_RustMetal_BCR.tif"),
        "Well_HempRope":     os.path.join(TEX_DIR, "Bamiyan_Burlap_BCR.tif"),
        "Well_CarvedStone":  os.path.join(ADDON, r"Assets\Tunnels\Cave\Textures\Cave_Sandstone_BCR.tif"),
        "Well_ReedThatch":   os.path.join(TEX_DIR, "Bamiyan_ReedThatch_BCR.tif"),
    }
    tex_nmo = {k: v.replace("_BCR.tif", "_NMO.tif") for k, v in tex_bcr.items()}

    shots = [
        ("Bamiyan_Well_Pulley_01", "overview", (2.6, -2.6, 1.85), (0.0, 0.0, 0.95)),
        ("Bamiyan_Well_Pulley_01", "closeup",  (0.75, -1.05, 0.92), (0.05, -0.45, 0.55)),
        ("Bamiyan_Well_Pulley_02", "overview", (2.7, -2.7, 1.95), (0.0, 0.0, 1.15)),
        ("Bamiyan_Well_Pulley_02", "closeup",  (0.75, -1.25, 0.95), (0.10, -0.45, 0.65)),
    ]

    for stem, tag, cpos, ctgt in shots:
        bpy.ops.wm.read_factory_settings(use_empty=True)
        bpy.ops.import_scene.fbx(filepath=os.path.join(ASSETS_DIR, f"{stem}.fbx"))
        lod0 = [o for o in bpy.data.objects if o.type == 'MESH' and o.name.endswith("_LOD0")][0]
        for o in list(bpy.data.objects):
            if o.type == 'MESH' and o != lod0:
                bpy.data.objects.remove(o, do_unlink=True)

        bpy.ops.mesh.primitive_plane_add(size=14.0, location=(0, 0, 0))
        gnd = bpy.context.active_object
        gmat = bpy.data.materials.new("Ground"); gmat.use_nodes = True
        gmat.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (0.42, 0.35, 0.26, 1.0)
        gmat.node_tree.nodes["Principled BSDF"].inputs["Roughness"].default_value = 0.95
        gnd.data.materials.append(gmat)

        for m in lod0.data.materials:
            m.use_nodes = True
            nt = m.node_tree
            bsdf = nt.nodes["Principled BSDF"]
            mname = m.name.split(".")[0]
            if mname == "Well_WaterDark":
                bsdf.inputs["Base Color"].default_value = (0.03, 0.05, 0.04, 1.0)
                bsdf.inputs["Roughness"].default_value = 0.06
            elif mname in tex_bcr and os.path.exists(tex_bcr[mname]):
                tb = nt.nodes.new("ShaderNodeTexImage")
                tb.image = bpy.data.images.load(tex_bcr[mname])
                nt.links.new(tb.outputs['Color'], bsdf.inputs['Base Color'])
                bsdf.inputs["Roughness"].default_value = 0.88
                if "Iron" in mname:
                    bsdf.inputs["Metallic"].default_value = 0.65
                    bsdf.inputs["Roughness"].default_value = 0.58
                # Hook up real NMO DirectX normal map (flip G -> OpenGL for Blender!)
                np_path = tex_nmo[mname]
                if os.path.exists(np_path):
                    tn = nt.nodes.new("ShaderNodeTexImage")
                    tn.image = bpy.data.images.load(np_path)
                    tn.image.colorspace_settings.name = 'Non-Color'
                    sep = nt.nodes.new("ShaderNodeSeparateColor")
                    inv = nt.nodes.new("ShaderNodeMath"); inv.operation = 'SUBTRACT'; inv.inputs[0].default_value = 1.0
                    comb = nt.nodes.new("ShaderNodeCombineColor"); comb.inputs['Blue'].default_value = 1.0
                    nmap = nt.nodes.new("ShaderNodeNormalMap"); nmap.inputs['Strength'].default_value = 1.15
                    nt.links.new(tn.outputs['Color'], sep.inputs['Color'])
                    nt.links.new(sep.outputs['Red'], comb.inputs['Red'])
                    nt.links.new(sep.outputs['Green'], inv.inputs[1])
                    nt.links.new(inv.outputs['Value'], comb.inputs['Green'])
                    nt.links.new(comb.outputs['Color'], nmap.inputs['Color'])
                    nt.links.new(nmap.outputs['Normal'], bsdf.inputs['Normal'])

        sun_data = bpy.data.lights.new("Sun", 'SUN'); sun_data.energy = 4.0
        sun = bpy.data.objects.new("Sun", sun_data); bpy.context.collection.objects.link(sun)
        sun.rotation_euler = (math.radians(46), math.radians(20), math.radians(-42))

        scene = bpy.context.scene
        scene.world = bpy.data.worlds.new("W"); scene.world.use_nodes = True
        scene.world.node_tree.nodes["Background"].inputs[0].default_value = (0.68, 0.76, 0.88, 1.0)
        scene.world.node_tree.nodes["Background"].inputs[1].default_value = 0.72

        cam_data = bpy.data.cameras.new("Cam"); cam_data.lens = 42
        cam = bpy.data.objects.new("Cam", cam_data); bpy.context.collection.objects.link(cam)
        cam.location = Vector(cpos)
        cam.rotation_euler = (Vector(ctgt) - cam.location).to_track_quat('-Z', 'Y').to_euler()
        scene.camera = cam

        scene.render.engine = 'BLENDER_EEVEE'
        scene.render.resolution_x = 1024; scene.render.resolution_y = 768
        scene.render.image_settings.file_format = 'PNG'
        scene.render.filepath = os.path.join(OUT_RENDERS, f"{stem}_{tag}.png")
        bpy.ops.render.render(write_still=True)
    print(f"PHOTOGRAM_WELLS_{ITER_TAG}_DONE")


if __name__ == "__main__":
    build_well_pulley_01()
    build_well_pulley_02()
    render_pbr_audit()

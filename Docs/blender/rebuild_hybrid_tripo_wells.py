"""100% Clean, Manifold, Multi-Material 2K Tileable PBR Afghan Traditional Wells Rebuild:
Replaces Tripo's shattered-UV / non-manifold lower curbs with fully rebuilt, manifold, sculpted 3D masonry
inspired by our Tripo & Nano Banana references — using proven full-resolution 2K photo-scanned tileable PBR
materials (>= 1800 px/m first-person texel density), seamless single-mesh Y-forked poplar trunks (zero
ledge seam, blunt saw-cut ends), organic sculpted Afghan reed-mud thatch roof, and modular prefab water
(zero baked water in meshes).

Run headless:
  blender --background --factory-startup --python-exit-code 1 --python Docs/blender/rebuild_hybrid_tripo_wells.py
"""
import os
import math
import random
import time
import shutil
import bpy
import bmesh
from mathutils import Vector, Matrix, Euler, noise

ADDON = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
ASSETS_DIR = os.path.join(ADDON, "Assets", "Props", "Bamiyan")
TEX_DIR = os.path.join(ASSETS_DIR, "Textures")
SCRATCH = os.path.join(os.path.expanduser("~"), ".gemini", "antigravity", "brain", "6c785114-7254-4a19-9998-b8728c631b9e", "scratch")
OUT_RENDERS = os.path.join(SCRATCH, "hybrid_wells_renders")
os.makedirs(OUT_RENDERS, exist_ok=True)


def fbm3(p, octaves=3):
    amp, freq, tot, norm = 1.0, 1.0, 0.0, 0.0
    for _ in range(octaves):
        tot += noise.noise(p * freq) * amp
        norm += amp; amp *= 0.5; freq *= 2.1
    return tot / max(norm, 1e-6)


def set_triplanar_uvs(uv_layer, faces, scale=1.2, offset=(0.0, 0.0), rot=0.0):
    ox, oy = offset
    cr, sr = math.cos(rot), math.sin(rot)
    for f in faces:
        f.normal_update()
        n = f.normal
        ax, ay, az = abs(n.x), abs(n.y), abs(n.z)
        for lp in f.loops:
            co = lp.vert.co
            if az >= ax and az >= ay: u, v = co.x * scale, co.y * scale
            elif ax >= ay and ax >= az: u, v = co.y * scale, co.z * scale
            else: u, v = co.x * scale, co.z * scale
            ru = u * cr - v * sr + ox
            rv = u * sr + v * cr + oy
            lp[uv_layer].uv = (ru, rv)


def add_sculpted_rock(bm, uv_layer, center, size_xyz, rot_euler, mat_idx, rng,
                      cuts=2, noise_amp=0.14, flat_top=0.0, uv_scale=1.35):
    """Create a watertight, organically fractured/weathered 3D fieldstone, capstone, cobble, or mudbrick."""
    sx, sy, sz = size_xyz
    sub = bmesh.new()
    bmesh.ops.create_cube(sub, size=1.0)
    bmesh.ops.subdivide_edges(sub, edges=sub.edges[:], cuts=cuts, use_grid_fill=True)
    seed_v = Vector((rng.uniform(-80, 80), rng.uniform(-80, 80), rng.uniform(-80, 80)))
    rot_m = Euler(rot_euler, 'XYZ').to_matrix()
    c_vec = Vector(center)
    for v in sub.verts:
        p = v.co.copy()
        # Slightly round cube corners organically toward natural dressed/river stone
        r_len = p.length
        if r_len > 1e-4:
            p = p.lerp(p.normalized() * 0.56, 0.34)
        # Flatten top/bottom when used as flat coping slab or flagstone
        if flat_top > 0.0 and p.z > 0.25:
            p.z = 0.25 + (p.z - 0.25) * (1.0 - flat_top * 0.65)
        n_val = fbm3(p * 2.4 + seed_v, 3)
        p += p.normalized() * (n_val * noise_amp) if r_len > 1e-4 else Vector((0, 0, 0))
        v.co = c_vec + (rot_m @ Vector((p.x * sx, p.y * sy, p.z * sz)))

    # Copy into main bm
    vmap = {}
    for v in sub.verts:
        vmap[v] = bm.verts.new(v.co)
    new_faces = []
    for f in sub.faces:
        nf = bm.faces.new([vmap[v] for v in f.verts])
        nf.material_index = mat_idx
        nf.smooth = True
        new_faces.append(nf)
    sub.free()
    set_triplanar_uvs(uv_layer, new_faces, scale=uv_scale,
                      offset=(rng.uniform(0.0, 1.0), rng.uniform(0.0, 1.0)),
                      rot=rng.uniform(0.0, math.tau))
    return new_faces


def add_cylinder_shell(bm, uv_layer, r_in, r_out, z0, z1, segs, rings, mat_in, mat_out,
                       noise_amp=0.012, rng=None, uv_scale=1.2):
    """Watertight hollow masonry cylinder (used for lined shaft wall & mortar core)."""
    seed_v = Vector((rng.uniform(-40, 40), rng.uniform(-40, 40), rng.uniform(-40, 40))) if rng else Vector()
    in_rings, out_rings = [], []
    for ri in range(rings + 1):
        t = ri / float(rings)
        z = z0 + (z1 - z0) * t
        ir, or_ = [], []
        for si in range(segs):
            a = math.tau * si / segs
            ca, sa = math.cos(a), math.sin(a)
            ni = fbm3(Vector((ca * 2.2, sa * 2.2, z * 3.0)) + seed_v, 3) * noise_amp
            no = fbm3(Vector((ca * 2.4, sa * 2.4, z * 3.0)) - seed_v, 3) * noise_amp
            ir.append(bm.verts.new((ca * (r_in + ni), sa * (r_in + ni), z)))
            or_.append(bm.verts.new((ca * (r_out + no), sa * (r_out + no), z)))
        in_rings.append(ir); out_rings.append(or_)

    in_f, out_f = [], []
    for ri in range(rings):
        v0 = (z0 + (z1 - z0) * (ri / float(rings))) * uv_scale
        v1 = (z0 + (z1 - z0) * ((ri + 1) / float(rings))) * uv_scale
        for si in range(segs):
            sn = (si + 1) % segs
            # Outer wall (outward normal)
            fo = bm.faces.new((out_rings[ri][si], out_rings[ri][sn], out_rings[ri + 1][sn], out_rings[ri + 1][si]))
            fo.material_index = mat_out; fo.smooth = True
            u0 = (si / float(segs)) * (math.tau * r_out * uv_scale)
            u1 = ((si + 1) / float(segs)) * (math.tau * r_out * uv_scale)
            fo.loops[0][uv_layer].uv = (u0, v0); fo.loops[1][uv_layer].uv = (u1, v0)
            fo.loops[2][uv_layer].uv = (u1, v1); fo.loops[3][uv_layer].uv = (u0, v1)
            out_f.append(fo)
            # Inner shaft wall (inward normal toward well center)
            fi = bm.faces.new((in_rings[ri][sn], in_rings[ri][si], in_rings[ri + 1][si], in_rings[ri + 1][sn]))
            fi.material_index = mat_in; fi.smooth = True
            ui0 = (si / float(segs)) * (math.tau * r_in * uv_scale)
            ui1 = ((si + 1) / float(segs)) * (math.tau * r_in * uv_scale)
            fi.loops[0][uv_layer].uv = (ui1, v0); fi.loops[1][uv_layer].uv = (ui0, v0)
            fi.loops[2][uv_layer].uv = (ui0, v1); fi.loops[3][uv_layer].uv = (ui1, v1)
            in_f.append(fi)
    # Cap top & bottom rings watertight
    cap_f = []
    for si in range(segs):
        sn = (si + 1) % segs
        ft = bm.faces.new((out_rings[-1][si], out_rings[-1][sn], in_rings[-1][sn], in_rings[-1][si]))
        ft.material_index = mat_out; ft.smooth = True; cap_f.append(ft)
        fb = bm.faces.new((in_rings[0][si], in_rings[0][sn], out_rings[0][sn], out_rings[0][si]))
        fb.material_index = mat_out; fb.smooth = True; cap_f.append(fb)
    set_triplanar_uvs(uv_layer, cap_f, scale=uv_scale)
    return in_f + out_f + cap_f


def add_gnarled_log(bm, uv_layer, p0, p1, r0, r1, segs, rings, mat_idx,
                    bow=0.0, bow_dir=Vector((1, 0, 0)), bark_amp=0.008, rng=None, uv_scale=0.85,
                    knot_z=None, split_groove=False, s_bend=0.0, base_flare=0.0,
                    hewn_flats=0.0, chop_end0=0.0, chop_end1=0.0, groove_ang=0.6,
                    worn_center=0.0, oval=(1.0, 1.0)):
    p0 = Vector(p0); p1 = Vector(p1)
    axis = p1 - p0
    length = axis.length
    if length < 1e-5: return []
    z_dir = axis.normalized()
    ref = Vector((0, 0, 1)) if abs(z_dir.z) < 0.9 else Vector((1, 0, 0))
    x_dir = z_dir.cross(ref).normalized()
    y_dir = z_dir.cross(x_dir).normalized()
    u_off = rng.uniform(0.0, 1.0) if rng else 0.0
    v_off = rng.uniform(0.0, 1.0) if rng else 0.0
    seed_v = Vector((rng.uniform(-50, 50), rng.uniform(-50, 50), rng.uniform(-50, 50))) if rng else Vector((0, 0, 0))
    s_dir = z_dir.cross(bow_dir)
    s_dir = y_dir if s_dir.length < 1e-4 else s_dir.normalized()

    ring_verts = []
    for ri in range(rings + 1):
        t = ri / float(rings)
        wobble_x = fbm3(Vector((t * length * 1.1, 0.0, 0.0)) + seed_v, 2) * bark_amp * 1.4
        wobble_y = fbm3(Vector((0.0, t * length * 1.1, 0.0)) + seed_v, 2) * bark_amp * 1.4
        center = (p0.lerp(p1, t)
                  + bow_dir * (bow * math.sin(math.pi * t))
                  + s_dir * (s_bend * math.sin(2.0 * math.pi * t))
                  + x_dir * wobble_x + y_dir * wobble_y)
        r_base = r0 + (r1 - r0) * t
        if base_flare > 0.0 and t < 0.22:
            ft = 1.0 - (t / 0.22)
            r_base *= (1.0 + base_flare * (ft * ft))
        if worn_center > 0.0 and 0.22 < t < 0.78:
            wt = math.sin(math.pi * (t - 0.22) / 0.56)
            r_base *= (1.0 - worn_center * wt)
        # Subtle blunt axe-bevel at ends (NEVER pointy spears!)
        end_taper = 1.0
        if chop_end0 > 0.0 and t < 0.05:
            end_taper = 1.0 - min(chop_end0, 0.16) * (1.0 - t / 0.05)
        if chop_end1 > 0.0 and t > 0.95:
            end_taper = 1.0 - min(chop_end1, 0.16) * ((t - 0.95) / 0.05)

        ring = []
        for si in range(segs):
            ang = math.tau * si / segs
            n_pt = Vector((math.cos(ang) * 1.5, math.sin(ang) * 1.5, t * length * 1.6)) + seed_v
            rad = r_base * end_taper + fbm3(n_pt, 3) * bark_amp
            if hewn_flats > 0.0:
                n_sides = 4 if hewn_flats > 0.5 else 8
                flat_mod = abs(math.cos(ang * n_sides * 0.5))
                rad *= (1.0 - (hewn_flats * 0.14) * (1.0 - flat_mod))
            if split_groove:
                da = abs(((ang - groove_ang + math.pi) % math.tau) - math.pi)
                if da < 0.15 and 0.06 < t < 0.94:
                    rad -= r_base * 0.20 * (1.0 - da / 0.15)
            if knot_z is not None:
                for kz, ka in knot_z:
                    da_k = ((ang - ka + math.pi) % math.tau) - math.pi
                    dk = math.hypot((t - kz) * length * 3.8, da_k * 1.4)
                    if dk < 0.48:
                        rad += (1.0 - dk / 0.48) * r_base * 0.28
            z_off = 0.0
            if chop_end0 > 0.0 and ri == 0:
                z_off = math.cos(ang + 0.5) * r_base * 0.28
            elif chop_end1 > 0.0 and ri == rings:
                z_off = math.cos(ang - 0.4) * r_base * 0.28
            pt = center + (x_dir * (math.cos(ang) * oval[0]) + y_dir * (math.sin(ang) * oval[1])) * rad + z_dir * z_off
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
            f.material_index = mat_idx; f.smooth = True
            u0 = (si / float(segs)) * (math.tau * r0 * uv_scale) + u_off
            u1 = ((si + 1) / float(segs)) * (math.tau * r0 * uv_scale) + u_off
            f.loops[0][uv_layer].uv = (u0, t0); f.loops[1][uv_layer].uv = (u1, t0)
            f.loops[2][uv_layer].uv = (u1, t1); f.loops[3][uv_layer].uv = (u0, t1)
            new_faces.append(f)
    f0 = bm.faces.new(list(reversed(ring_verts[0]))); f0.material_index = mat_idx; new_faces.append(f0)
    f1 = bm.faces.new(ring_verts[-1]); f1.material_index = mat_idx; new_faces.append(f1)
    set_triplanar_uvs(uv_layer, [f0, f1], scale=uv_scale * 1.4, offset=(u_off, v_off))
    return new_faces


def add_seamless_forked_trunk(bm, uv_layer, base_xy, z0, z_split, z_top_a, z_top_b,
                              r_base, r_mid, r_prong_top, mat_idx, rng,
                              bow_x=0.04, bow_y=0.025, s_bend=0.018, uv_scale=0.85,
                              knot_z=None, groove_ang=0.9):
    """Build ONE SINGLE CONTINUOUS WATERTIGHT Y-FORKED POPLAR TRUNK!
    Lower trunk (16 verts) smoothly flares into an oval tree crotch at z_split,
    then splits seamlessly via a true topological saddle bridge into two 10-vert
    blunt-cut Y-fork prongs (zero shelf ledge, zero separate cylinder seams!)."""
    bx, by = base_xy
    u_off, v_off = rng.uniform(0.0, 1.0), rng.uniform(0.0, 1.0)
    seed_v = Vector((rng.uniform(-50, 50), rng.uniform(-50, 50), rng.uniform(-50, 50)))
    segs = 16
    rings = 16

    def trunk_center(t):
        z = z0 + (z_split - z0) * t
        cx = bx + bow_x * math.sin(math.pi * t) + s_bend * math.sin(2.0 * math.pi * t)
        cy = by + bow_y * math.sin(math.pi * t)
        return Vector((cx, cy, z))

    ring_verts = []
    for ri in range(rings + 1):
        t = ri / float(rings)
        c = trunk_center(t)
        r_b = r_base + (r_mid - r_base) * t
        if t < 0.20:
            ft = 1.0 - t / 0.20
            r_b *= (1.0 + 0.24 * ft * ft)
        # Smooth organic oval widening into the Y-fork crotch in top 28% before split!
        crotch_t = max(0.0, (t - 0.70) / 0.30)
        crotch_smooth = crotch_t * crotch_t * (3.0 - 2.0 * crotch_t)
        ox = 1.0 + 0.08 * crotch_smooth
        oy = 1.0 + 0.72 * crotch_smooth
        # Slight pinch at X=+-r along the Y=0 waist right at split so the two prongs visually begin separating!
        ring = []
        for si in range(segs):
            # si=0 at +X, si=4 at +Y, si=8 at -X, si=12 at -Y
            ang = math.tau * si / segs
            ca, sa = math.cos(ang), math.sin(ang)
            n_pt = Vector((ca * 1.5, sa * 1.5, (c.z - z0) * 1.6)) + seed_v
            rad = r_b + fbm3(n_pt, 3) * 0.009
            da = abs(((ang - groove_ang + math.pi) % math.tau) - math.pi)
            if da < 0.15 and 0.06 < t < 0.85:
                rad -= r_b * 0.19 * (1.0 - da / 0.15)
            if knot_z is not None:
                for kz, ka in knot_z:
                    da_k = ((ang - ka + math.pi) % math.tau) - math.pi
                    dk = math.hypot((t - kz) * (z_split - z0) * 3.8, da_k * 1.4)
                    if dk < 0.45:
                        rad += (1.0 - dk / 0.45) * r_b * 0.32
            px = ca * rad * ox * (1.0 - 0.16 * crotch_smooth * (ca * ca))
            py = sa * rad * oy
            ring.append(bm.verts.new((c.x + px, c.y + py, c.z)))
        ring_verts.append(ring)

    # Trunk side quads
    for ri in range(rings):
        t0 = ((z_split - z0) * ri / float(rings)) * uv_scale + v_off
        t1 = ((z_split - z0) * (ri + 1) / float(rings)) * uv_scale + v_off
        rA, rB = ring_verts[ri], ring_verts[ri + 1]
        for si in range(segs):
            sn = (si + 1) % segs
            f = bm.faces.new((rA[si], rA[sn], rB[sn], rB[si]))
            f.material_index = mat_idx; f.smooth = True
            u0 = (si / float(segs)) * (math.tau * r_base * uv_scale) + u_off
            u1 = ((si + 1) / float(segs)) * (math.tau * r_base * uv_scale) + u_off
            f.loops[0][uv_layer].uv = (u0, t0); f.loops[1][uv_layer].uv = (u1, t0)
            f.loops[2][uv_layer].uv = (u1, t1); f.loops[3][uv_layer].uv = (u0, t1)
    f_bot = bm.faces.new(list(reversed(ring_verts[0]))); f_bot.material_index = mat_idx
    set_triplanar_uvs(uv_layer, [f_bot], scale=uv_scale * 1.4, offset=(u_off, v_off))

    # Topological saddle bridge across the split ring (splits 16-vert ring cleanly into two 10-vert prong rings!)
    split_r = ring_verts[-1]
    c_sp = trunk_center(1.0)
    # Interior bridge vertex at crotch center (slightly raised into a rounded tree saddle)
    v_mid = bm.verts.new((c_sp.x, c_sp.y, z_split + 0.025))
    # Prong A (+Y side): verts 0,1,2,3,4,5,6,7,8 + v_mid (10 verts CCW around +Y branch!)
    ring_a0 = [split_r[0], split_r[1], split_r[2], split_r[3], split_r[4], split_r[5], split_r[6], split_r[7], split_r[8], v_mid]
    # Prong B (-Y side): verts 8,9,10,11,12,13,14,15,0 + v_mid (10 verts CCW around -Y branch!)
    ring_b0 = [split_r[8], split_r[9], split_r[10], split_r[11], split_r[12], split_r[13], split_r[14], split_r[15], split_r[0], v_mid]

    def sweep_prong(start_ring, y_sgn, z_end, x_drift):
        n_p = len(start_ring)
        p_rings = [start_ring]
        p_steps = 8
        # Compute starting centroid & target trajectory
        c0 = sum((v.co for v in start_ring), Vector()) / float(n_p)
        c_end = Vector((c_sp.x + x_drift, c_sp.y + y_sgn * 0.105, z_end))
        p_len = (c_end - c0).length
        for pi in range(1, p_steps + 1):
            tp = pi / float(p_steps)
            # Smooth outward S-curve cradling the crossbeam!
            cp = c0.lerp(c_end, tp) + Vector((0.0, y_sgn * 0.018 * math.sin(math.pi * tp), 0.0))
            rp = (r_mid * 0.80) * (1.0 - tp) + r_prong_top * tp
            # Blunt saw/axe-cut slight chamfer ONLY on very last ring (NO sharp stake!)
            if pi == p_steps:
                rp *= 0.90
            new_r = []
            for k in range(n_p):
                # Preserve exact angular order of start_ring around c0 so zero twist!
                d0 = start_ring[k].co - c0
                ang = math.atan2(d0.y, d0.x)
                n_pt = Vector((math.cos(ang) * 1.5, math.sin(ang) * 1.5, cp.z * 2.0)) + seed_v
                rk = rp + fbm3(n_pt, 3) * 0.006
                # Smooth morph from start_ring irregular oval to round branch over first 3 steps
                circ_p = Vector((cp.x + math.cos(ang) * rk, cp.y + math.sin(ang) * rk, cp.z))
                if pi == p_steps:
                    circ_p.z += math.cos(ang + y_sgn * 0.6) * rp * 0.25
                if pi < 3:
                    w_m = pi / 3.0
                    extrap = start_ring[k].co + (cp - c0)
                    pt = extrap.lerp(circ_p, w_m)
                else:
                    pt = circ_p
                new_r.append(bm.verts.new(pt))
            p_rings.append(new_r)

        v_base_uv = (z_split - z0) * uv_scale + v_off
        for pi in range(p_steps):
            t0 = v_base_uv + (p_len * pi / float(p_steps)) * uv_scale
            t1 = v_base_uv + (p_len * (pi + 1) / float(p_steps)) * uv_scale
            rA, rB = p_rings[pi], p_rings[pi + 1]
            for k in range(n_p):
                kn = (k + 1) % n_p
                f = bm.faces.new((rA[k], rA[kn], rB[kn], rB[k]))
                f.material_index = mat_idx; f.smooth = True
                u0 = (k / float(n_p)) * (math.tau * r_prong_top * uv_scale) + u_off
                u1 = ((k + 1) / float(n_p)) * (math.tau * r_prong_top * uv_scale) + u_off
                f.loops[0][uv_layer].uv = (u0, t0); f.loops[1][uv_layer].uv = (u1, t0)
                f.loops[2][uv_layer].uv = (u1, t1); f.loops[3][uv_layer].uv = (u0, t1)
        f_top = bm.faces.new(p_rings[-1]); f_top.material_index = mat_idx
        set_triplanar_uvs(uv_layer, [f_top], scale=uv_scale * 1.4, offset=(u_off, v_off))

    sweep_prong(ring_a0,  1.0, z_top_a, rng.uniform(-0.015, 0.015))
    sweep_prong(ring_b0, -1.0, z_top_b, rng.uniform(-0.015, 0.015))

    def sample_trunk(z):
        """Return exact (center_x, center_y, avg_radius) of this curved trunk at height z."""
        t = max(0.0, min(1.0, (z - z0) / max(z_split - z0, 1e-4)))
        c = trunk_center(t)
        r_b = r_base + (r_mid - r_base) * t
        if t < 0.20:
            ft = 1.0 - t / 0.20
            r_b *= (1.0 + 0.24 * ft * ft)
        return c.x, c.y, r_b

    return sample_trunk


def add_tube(bm, uv_layer, pts, radius, segs, mat_idx, uv_scale=2.5, close_ends=True, twist_amp=0.0, closed_loop=False):
    if closed_loop and len(pts) > 2 and (pts[0] - pts[-1]).length < 1e-4:
        pts = pts[:-1]
    n_pts = len(pts)
    rings = []
    cum_len = [0.0]
    for i in range(1, n_pts):
        cum_len.append(cum_len[-1] + (pts[i] - pts[i - 1]).length)
    total_len = cum_len[-1] + ((pts[0] - pts[-1]).length if closed_loop else 0.0)
    prev_x = None
    for i, p in enumerate(pts):
        if closed_loop:
            tang = (pts[(i + 1) % n_pts] - pts[(i - 1) % n_pts]).normalized()
        else:
            tang = (pts[1] - pts[0]).normalized() if i == 0 else ((pts[-1] - pts[-2]).normalized() if i == n_pts - 1 else (pts[i + 1] - pts[i - 1]).normalized())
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
            ang = math.tau * si / segs
            # Realistic 3-strand laid rope relief (3 smooth lobes spiraling along rope length!)
            r_mod = r_cur * (1.0 + twist_amp * math.cos(3.0 * ang - cum_len[i] * 78.0)) if twist_amp > 0.0 else r_cur
            ring.append(bm.verts.new(p + (x_dir * math.cos(ang) + y_dir * math.sin(ang)) * r_mod))
        rings.append(ring)

    new_faces = []
    n_spans = n_pts if closed_loop else (n_pts - 1)
    for i in range(n_spans):
        inext = (i + 1) % n_pts
        v0 = cum_len[i] * uv_scale
        v1 = (total_len if (closed_loop and i == n_pts - 1) else cum_len[inext]) * uv_scale
        rA, rB = rings[i], rings[inext]
        for si in range(segs):
            sn = (si + 1) % segs
            f = bm.faces.new((rA[si], rA[sn], rB[sn], rB[si]))
            f.material_index = mat_idx; f.smooth = True
            f.loops[0][uv_layer].uv = (si / float(segs), v0); f.loops[1][uv_layer].uv = ((si + 1) / float(segs), v0)
            f.loops[2][uv_layer].uv = ((si + 1) / float(segs), v1); f.loops[3][uv_layer].uv = (si / float(segs), v1)
            new_faces.append(f)
    if close_ends and not closed_loop:
        f0 = bm.faces.new(list(reversed(rings[0]))); f0.material_index = mat_idx; new_faces.append(f0)
        f1 = bm.faces.new(rings[-1]); f1.material_index = mat_idx; new_faces.append(f1)
        set_triplanar_uvs(uv_layer, [f0, f1], scale=uv_scale)
    return new_faces


def add_lashing_wrap(bm, uv_layer, center, axis_a, axis_b, radius, mat_idx, turns=3, rope_r=0.0095):
    """Smooth, closed-loop crisscrossed rustic 3-strand hemp rope lashing around a timber joint."""
    c = Vector(center)
    a = Vector(axis_a).normalized()
    b = Vector(axis_b).normalized()
    n = a.cross(b)
    n = Vector((0, 1, 0)) if n.length < 1e-4 else n.normalized()
    for diag in (1.0, -1.0):
        u_dir = (a + diag * b).normalized()
        v_dir = n
        w_dir = u_dir.cross(v_dir).normalized()
        for ti in range(turns):
            off = (ti - (turns - 1) * 0.5) * (rope_r * 1.92)
            pts = []
            for s in range(28):
                ang = math.tau * s / 28.0
                pts.append(c + w_dir * off + (u_dir * math.cos(ang) + v_dir * math.sin(ang)) * (radius + (ti % 2) * 0.003))
            add_tube(bm, uv_layer, pts, rope_r, 9, mat_idx, uv_scale=6.0, close_ends=False, twist_amp=0.14, closed_loop=True)


def make_ubx(name, x0, x1, y0, y1, z0, z1):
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


def finalize_and_export(stem, mat_names, bm, cols):
    bmesh.ops.remove_doubles(bm, verts=bm.verts[:], dist=0.001)
    bmesh.ops.dissolve_degenerate(bm, dist=0.001, edges=bm.edges[:])
    wire_e = [e for e in bm.edges if len(e.link_faces) == 0]
    if wire_e: bmesh.ops.delete(bm, geom=wire_e, context='EDGES')
    loose_v = [v for v in bm.verts if len(v.link_edges) == 0]
    if loose_v: bmesh.ops.delete(bm, geom=loose_v, context='VERTS')
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    bmesh.ops.triangulate(bm, faces=bm.faces[:])

    nm = sum(1 for e in bm.edges if not e.is_manifold)
    me = bpy.data.meshes.new(f"{stem}_LOD0")
    bm.to_mesh(me); bm.free()
    for mn in mat_names:
        me.materials.append(bpy.data.materials.new(mn))
    me.update()
    obj = bpy.data.objects.new(f"{stem}_LOD0", me)
    bpy.context.scene.collection.objects.link(obj)
    bpy.context.view_layer.objects.active = obj
    obj.select_set(True)

    # Clean UV- & material-delimited decimation if above 18k tris
    if len(obj.data.polygons) > 18500:
        md = obj.modifiers.new("Dec0", 'DECIMATE')
        md.ratio = 17500.0 / len(obj.data.polygons)
        md.delimit = {'UV', 'MATERIAL'}
        bpy.ops.object.modifier_apply(modifier=md.name)

    lods = [obj]
    for idx, r in ((1, 0.45), (2, 0.22)):
        dup = obj.copy()
        dup.data = obj.data.copy()
        dup.name = f"{stem}_LOD{idx}"
        bpy.context.scene.collection.objects.link(dup)
        bpy.context.view_layer.objects.active = dup
        md = dup.modifiers.new("Dec", 'DECIMATE')
        md.ratio = r
        md.delimit = {'UV', 'MATERIAL'}
        bpy.ops.object.modifier_apply(modifier=md.name)
        lods.append(dup)

    tmp_fbx = os.path.join(SCRATCH, f"{stem}_clean.fbx")
    dst_fbx = os.path.join(ASSETS_DIR, f"{stem}.fbx")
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
            shutil.copyfile(tmp_fbx, dst_fbx)
            break
        except OSError:
            time.sleep(0.4)
    print(f"CLEAN {stem}: LOD0={len(obj.data.polygons)} LOD1={len(lods[1].data.polygons)} LOD2={len(lods[2].data.polygons)} nm={nm} mats={[m.name for m in obj.data.materials]}")


# ==================================================================================================
# WELL 01: Sculpted River-Stone Masonry Curb + Cobblestone Apron + Stone Trough + Seamless Y-Forked Frame
# ==================================================================================================
def rebuild_well_01():
    stem = "Bamiyan_Well_Pulley_01"
    rng = random.Random(3011)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bm = bmesh.new()
    uv = bm.loops.layers.uv.new("UVMap")

    # Material indices:
    # 0: Well_FieldStone   (Bamiyan_Sandstone)
    # 1: Well_ShaftStone   (AfghanHouse_InteriorStone)
    # 2: Well_MortarMud    (Bamiyan_Mudbrick)
    # 3: Well_PoplarTimber (Bamiyan_PoplarLog)
    # 4: Well_PulleyWood   (Bamiyan_Wood)
    # 5: Well_ForgedIron   (AfghanHouse_ForgedIron)
    # 6: Well_HempRope     (Bamiyan_Clothesline_Rope)
    mat_names = [
        "Well_FieldStone", "Well_ShaftStone", "Well_MortarMud",
        "Well_PoplarTimber", "Well_PulleyWood", "Well_ForgedIron", "Well_HempRope",
    ]

    # 1. Deep lined inner stone shaft (Z = -0.15..0.64m, r_in = 0.43m) + recessed mud-mortar backing cylinder (r_out = 0.62m)
    add_cylinder_shell(bm, uv, r_in=0.43, r_out=0.62, z0=-0.15, z1=0.64, segs=24, rings=8,
                       mat_in=1, mat_out=2, noise_amp=0.014, rng=rng, uv_scale=1.25)

    # 2. Four tight running-bond staggered courses of individually sculpted 3D Afghan river/fieldstones around the curb!
    courses = [
        (0.085, 0.175, 13, 0.635),
        (0.235, 0.165, 13, 0.625),
        (0.385, 0.165, 14, 0.618),
        (0.530, 0.165, 14, 0.612),
    ]
    for ci, (zc, h_st, n_st, r_mid) in enumerate(courses):
        # Exact half-stone running bond stagger per course!
        ang_off = (ci % 2) * (math.pi / n_st) + rng.uniform(-0.04, 0.04)
        for si in range(n_st):
            a = ang_off + math.tau * si / n_st + rng.uniform(-0.025, 0.025)
            arc_w = (math.tau * r_mid / n_st) * rng.uniform(0.96, 1.10)
            depth = rng.uniform(0.24, 0.29)
            h_cur = h_st * rng.uniform(0.92, 1.10)
            r_cur = r_mid + rng.uniform(-0.018, 0.022)
            add_sculpted_rock(bm, uv,
                              (math.cos(a) * r_cur, math.sin(a) * r_cur, zc + rng.uniform(-0.010, 0.010)),
                              (depth, arc_w, h_cur),
                              (rng.uniform(-0.05, 0.05), rng.uniform(-0.05, 0.05), a + rng.uniform(-0.04, 0.04)),
                              0, rng, cuts=2, noise_amp=0.14, uv_scale=1.35)

    # Wide flat beveled coping capstones crowning the well rim tightly above course 4 (Z = 0.62..0.72m)
    n_cap = 11
    for si in range(n_cap):
        a = math.tau * si / n_cap + rng.uniform(-0.02, 0.02)
        arc_w = (math.tau * 0.58 / n_cap) * rng.uniform(0.98, 1.10)
        add_sculpted_rock(bm, uv,
                          (math.cos(a) * 0.565, math.sin(a) * 0.565, 0.660 + rng.uniform(-0.008, 0.008)),
                          (0.33, arc_w, rng.uniform(0.105, 0.125)),
                          (rng.uniform(-0.03, 0.03), rng.uniform(-0.03, 0.03), a),
                          0, rng, cuts=2, noise_amp=0.10, flat_top=0.85, uv_scale=1.35)

    # 3. Sloped packed-earth splash apron collar + 18 embedded flat river flagstone cobbles
    add_cylinder_shell(bm, uv, r_in=0.60, r_out=1.08, z0=-0.04, z1=0.055, segs=22, rings=2,
                       mat_in=2, mat_out=2, noise_amp=0.025, rng=rng, uv_scale=1.15)
    for si in range(18):
        a = math.tau * si / 18.0 + rng.uniform(-0.08, 0.08)
        r_cob = rng.uniform(0.82, 1.04)
        add_sculpted_rock(bm, uv,
                          (math.cos(a) * r_cob, math.sin(a) * r_cob, 0.035 + rng.uniform(-0.01, 0.015)),
                          (rng.uniform(0.26, 0.38), rng.uniform(0.24, 0.36), rng.uniform(0.08, 0.12)),
                          (rng.uniform(-0.08, 0.08), rng.uniform(-0.08, 0.08), a + rng.uniform(-0.5, 0.5)),
                          0, rng, cuts=2, noise_amp=0.12, flat_top=0.80, uv_scale=1.3)

    # 4. Hand-carved hollowed stone watering trough nestled beside the left side of the curb!
    tx, ty = -0.88, 0.12
    # Trough base & 4 sculpted sandstone walls forming an open basin (Z = 0.0..0.34m)
    add_sculpted_rock(bm, uv, (tx, ty, 0.08), (0.42, 0.72, 0.16), (0.0, 0.0, 0.18), 0, rng, cuts=2, noise_amp=0.09, flat_top=0.8)
    for dy_w in (-0.31, 0.31):
        p = Matrix.Rotation(0.18, 3, 'Z') @ Vector((0.0, dy_w, 0.0))
        add_sculpted_rock(bm, uv, (tx + p.x, ty + p.y, 0.22), (0.42, 0.11, 0.24), (0, 0, 0.18), 0, rng, cuts=2, noise_amp=0.10, flat_top=0.7)
    for dx_w in (-0.17, 0.17):
        p = Matrix.Rotation(0.18, 3, 'Z') @ Vector((dx_w, 0.0, 0.0))
        add_sculpted_rock(bm, uv, (tx + p.x, ty + p.y, 0.22), (0.11, 0.68, 0.24), (0, 0, 0.18), 0, rng, cuts=2, noise_amp=0.10, flat_top=0.7)

    # 5. Two SEAMLESS single-mesh Y-forked poplar trunks braced into the stone curb at +-post_x!
    post_x = 0.65
    # Heavy stone wedge blocks bracing both post bases
    for sx in (-post_x, post_x):
        for sy in (-0.11, 0.11):
            add_sculpted_rock(bm, uv, (sx + (0.05 if sx > 0 else -0.05), sy, 0.14),
                              (0.24, 0.20, 0.24), (rng.uniform(-0.1, 0.1), rng.uniform(-0.1, 0.1), rng.uniform(0, 3)),
                              0, rng, cuts=2, noise_amp=0.14, uv_scale=1.35)

    sample_post_l = add_seamless_forked_trunk(bm, uv, (-post_x, 0.0), z0=-0.02, z_split=1.78, z_top_a=2.24, z_top_b=2.20,
                              r_base=0.078, r_mid=0.058, r_prong_top=0.036, mat_idx=3, rng=rng,
                              bow_x=0.038, bow_y=0.020, s_bend=0.016,
                              knot_z=[(0.30, 1.1), (0.58, 3.7)], groove_ang=0.8)
    sample_post_r = add_seamless_forked_trunk(bm, uv, (post_x, 0.0), z0=-0.02, z_split=1.77, z_top_a=2.21, z_top_b=2.25,
                              r_base=0.076, r_mid=0.056, r_prong_top=0.035, mat_idx=3, rng=rng,
                              bow_x=-0.034, bow_y=-0.018, s_bend=-0.015,
                              knot_z=[(0.26, 2.4), (0.62, 5.0)], groove_ang=2.3)

    # 6. Crooked, hand-cut poplar crossbeam seated FIRMLY down inside both Y-fork crotch saddles (Z = 1.91m)!
    beam_half = post_x + 0.27
    add_gnarled_log(bm, uv, (-beam_half, 0.0, 1.915), (beam_half, 0.0, 1.905), 0.060, 0.052, 16, 16, 3,
                    bow=0.020, bow_dir=Vector((0, 0.25, 0.96)), s_bend=0.010, bark_amp=0.009, rng=rng,
                    knot_z=[(0.28, 1.8), (0.76, 4.4)], split_groove=True, groove_ang=1.4,
                    chop_end0=0.12, chop_end1=0.14, oval=(1.04, 0.96))
    # Rustic hemp rope lashings binding the crossbeam snugly into both Y-fork crotches
    add_lashing_wrap(bm, uv, (-post_x + 0.008, 0.0, 1.91), Vector((1, 0, 0)), Vector((0, 0, 1)), 0.074, 6, turns=3, rope_r=0.0095)
    add_lashing_wrap(bm, uv, ( post_x - 0.008, 0.0, 1.91), Vector((1, 0, 0)), Vector((0, 0, 1)), 0.072, 6, turns=3, rope_r=0.0095)

    # Hand-whittled wooden tie-off cleat peg mortised cleanly through EXACT bowed centerline of right post at Z = 1.07m
    # (sits right BELOW the rope coils as a physical stopper peg — ZERO peg-clipping-through-coils!)
    px_peg, py_peg, r_peg_post = sample_post_r(1.07)
    add_gnarled_log(bm, uv, (px_peg - 0.065, py_peg - 0.01, 1.045), (px_peg + 0.135, py_peg + 0.01, 1.135),
                    0.020, 0.016, 12, 6, 4, bow=0.005, bark_amp=0.0025, rng=rng, chop_end0=0.10, chop_end1=0.12)
    # Forged iron washer/collar ring around peg exit on outer side of post for authentic village joinery
    add_gnarled_log(bm, uv, (px_peg + r_peg_post * 0.85, py_peg, 1.095), (px_peg + r_peg_post * 1.12, py_peg, 1.108),
                    0.025, 0.025, 12, 1, 5, bark_amp=0.0005, rng=rng)

    # 7. Forged iron collar -> shackle ring -> U-bracket -> axle -> 6-spoke wooden pulley wheel!
    add_gnarled_log(bm, uv, (-0.030, 0.0, 1.91), (0.030, 0.0, 1.91), 0.062, 0.062, 14, 1, 5, bark_amp=0.001, rng=rng)
    shackle_pts = [Vector((0.0, math.cos(a) * 0.032, 1.805 + math.sin(a) * 0.052)) for a in [math.tau * i / 20 for i in range(20)]]
    add_tube(bm, uv, shackle_pts, 0.009, 10, 5, uv_scale=2.0, close_ends=False, closed_loop=True)
    u_pts = [Vector((0, -0.050, 1.52)), Vector((0, -0.050, 1.735)), Vector((0, -0.026, 1.765)),
             Vector((0,  0.026, 1.765)), Vector((0,  0.050, 1.735)), Vector((0,  0.050, 1.52))]
    add_tube(bm, uv, u_pts, 0.012, 10, 5, uv_scale=2.0)
    add_gnarled_log(bm, uv, (0.0, -0.068, 1.55), (0.0, 0.068, 1.55), 0.014, 0.014, 12, 1, 5, bark_amp=0.0, rng=rng)

    wheel_c = Vector((0.0, 0.0, 1.55))
    for dy in (-0.025, 0.025):
        rim_pts = [wheel_c + Vector((math.cos(math.tau * i / 32) * 0.160, dy, math.sin(math.tau * i / 32) * 0.160)) for i in range(32)]
        add_tube(bm, uv, rim_pts, 0.018, 10, 4, uv_scale=1.5, close_ends=False, closed_loop=True)
    groove_pts = [wheel_c + Vector((math.cos(math.tau * i / 32) * 0.136, 0.0, math.sin(math.tau * i / 32) * 0.136)) for i in range(32)]
    add_tube(bm, uv, groove_pts, 0.015, 10, 4, uv_scale=1.5, close_ends=False, closed_loop=True)
    add_gnarled_log(bm, uv, (0.0, -0.038, 1.55), (0.0, 0.038, 1.55), 0.044, 0.044, 14, 1, 4, bark_amp=0.001, rng=rng)
    for k in range(6):
        a = k * math.pi / 3.0
        add_gnarled_log(bm, uv, wheel_c, wheel_c + Vector((math.cos(a) * 0.145, 0.0, math.sin(a) * 0.145)), 0.013, 0.011, 8, 2, 4, bark_amp=0.001, rng=rng)

    # 8. ONE SINGLE UNBROKEN, HIGH-RES 3-STRAND HEMP ROPE:
    # Deep well shaft (-0.08m) -> pulley groove -> smooth tangent -> 5.25 tight helical turns hugging EXACT post curve right above peg -> under-peg lock -> gravity tail + knot!
    r_rope = 0.0125
    rope_pts = [Vector((-0.146, 0.0, -0.08)), Vector((-0.146, 0.0, 0.78)), Vector((-0.146, 0.0, 1.55))]
    for k in range(1, 16):
        a = math.pi - (k / 15.0) * (math.pi * 0.78)
        rope_pts.append(wheel_c + Vector((math.cos(a) * 0.146, 0.0, math.sin(a) * 0.146)))
    p_tan = rope_pts[-1]

    # Top of helical coil sits at Z = 1.248m, descending cleanly to Z = 1.112m right atop the wooden peg stopper!
    z_coil_top = 1.248
    n_turns = 5.36  # exits directly on the +X face right over the wooden peg shoulder!
    dz_turn = r_rope * 2.02  # tightly stacked coils touching each other
    ang_start = math.pi * 0.72
    cx0, cy0, r0_p = sample_post_r(z_coil_top)
    r_wrap0 = r0_p + r_rope * 0.96
    p_entry = Vector((cx0 + math.cos(ang_start) * r_wrap0, cy0 + math.sin(ang_start) * r_wrap0, z_coil_top))
    for s_i in range(1, 7):
        ts = s_i / 7.0
        rope_pts.append(p_tan.lerp(p_entry, ts) - Vector((0, 0, 0.008 * math.sin(math.pi * ts))))

    # 5.36 continuous smooth helical wraps (36 steps per full revolution!) hugging exact post center & radius!
    steps_per_turn = 36
    total_h_steps = int(n_turns * steps_per_turn)
    for hi in range(total_h_steps + 1):
        frac = hi / float(steps_per_turn)
        ang = ang_start - frac * math.tau
        z_cur = z_coil_top - frac * dz_turn
        cx_c, cy_c, r_p = sample_post_r(z_cur)
        r_hug = r_p + r_rope * 0.98 + 0.0012 * math.sin(ang * 3.0 + hi * 0.2)
        rope_pts.append(Vector((cx_c + math.cos(ang) * r_hug, cy_c + math.sin(ang) * r_hug, z_cur)))

    # Smooth natural drape over the wooden peg shoulder -> graceful gravity hanging tail!
    p_last = rope_pts[-1]
    z_t = p_last.z
    rope_pts.extend([
        Vector((px_peg + 0.082, py_peg - 0.005, z_t + 0.008)),
        Vector((px_peg + 0.096, py_peg - 0.022, z_t - 0.006)),
        Vector((px_peg + 0.100, py_peg - 0.032, z_t - 0.038)),
        Vector((px_peg + 0.094, py_peg - 0.030, z_t - 0.095)),
        Vector((px_peg + 0.084, py_peg - 0.026, z_t - 0.190)),
        Vector((px_peg + 0.078, py_peg - 0.022, z_t - 0.305)),
        Vector((px_peg + 0.080, py_peg - 0.018, z_t - 0.405)),
    ])
    add_tube(bm, uv, rope_pts, r_rope, 12, 6, uv_scale=6.5, close_ends=True, twist_amp=0.16)
    # Small stopper overhand knot bulge at bottom of rope tail
    p_end = rope_pts[-1]
    knot_pts = [p_end + Vector((math.cos(math.tau * s / 16) * 0.013, math.sin(math.tau * s / 16) * 0.013, 0.012 + 0.006 * math.sin(math.tau * s / 8))) for s in range(16)]
    add_tube(bm, uv, knot_pts, 0.010, 9, 6, uv_scale=6.5, close_ends=False, twist_amp=0.14, closed_loop=True)

    cols = [
        make_ubx(f"UBX_{stem}_Curb", -0.74, 0.74, -0.74, 0.74, 0.0, 0.74),
        make_ubx(f"UBX_{stem}_PostL", -post_x - 0.08, -post_x + 0.08, -0.09, 0.09, 0.0, 2.24),
        make_ubx(f"UBX_{stem}_PostR",  post_x - 0.08,  post_x + 0.08, -0.09, 0.09, 0.0, 2.24),
        make_ubx(f"UBX_{stem}_Beam",  -beam_half, beam_half, -0.07, 0.07, 1.92, 2.08),
    ]
    finalize_and_export(stem, mat_names, bm, cols)


# ==================================================================================================
# WELL 02: Sculpted Square Mudbrick & Peeling-Plaster Curb + Hand-Hewn Windlass + Organic Afghan Thatch Roof
# ==================================================================================================
def rebuild_well_02():
    stem = "Bamiyan_Well_Pulley_02"
    rng = random.Random(4022)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bm = bmesh.new()
    uv = bm.loops.layers.uv.new("UVMap")

    # Material indices:
    # 0: Well_Mudbrick     (AfghanHouse_InteriorBrick)
    # 1: Well_ClayPlaster  (AfghanHouse_InteriorClay)
    # 2: Well_FieldStone   (Bamiyan_Sandstone)
    # 3: Well_PoplarTimber (Bamiyan_PoplarLog)
    # 4: Well_DrumWood     (AfghanHouse_WoodPlanks)
    # 5: Well_ForgedIron   (AfghanHouse_ForgedIron)
    # 6: Well_HempRope     (Bamiyan_Clothesline_Rope)
    # 7: Well_ReedThatch   (Bamiyan_AfghanThatch)
    mat_names = [
        "Well_Mudbrick", "Well_ClayPlaster", "Well_FieldStone",
        "Well_PoplarTimber", "Well_DrumWood", "Well_ForgedIron",
        "Well_HempRope", "Well_ReedThatch",
    ]

    # 1. Square mudbrick well curb (inner open shaft +-0.46m going down to Z=-0.15m; outer wall +-0.72m, Z=-0.04..0.78m)
    cap_x, cap_y = 0.62, 0.62
    in_h, out_h = 0.46, 0.72
    # Build 4 thick sculpted mudbrick walls (watertight subdivided walls with organic hand-laid surface!)
    wall_defs = [
        ((0.0,  0.59, 0.31), (1.46, 0.27, 0.92)),
        ((0.0, -0.59, 0.31), (1.46, 0.27, 0.92)),
        (( 0.59, 0.0, 0.31), (0.27, 1.44, 0.92)),
        ((-0.59, 0.0, 0.31), (0.27, 1.44, 0.92)),
    ]
    for w_c, w_sz in wall_defs:
        add_sculpted_rock(bm, uv, w_c, w_sz, (0, 0, 0), 0, rng, cuts=3, noise_amp=0.045, flat_top=0.85, uv_scale=1.15)

    # 2. Individual weathered mudbricks stepping gently out along corners & broken edges (seated cleanly flush!)
    for ci_z in (0.14, 0.28, 0.42, 0.56, 0.69):
        for sx in (-1.0, 1.0):
            for sy in (-1.0, 1.0):
                long_x = (int(ci_z * 10) % 2 == 0)
                bx = sx * (out_h - (0.12 if long_x else 0.08))
                by = sy * (out_h - (0.08 if long_x else 0.12))
                bsz = (0.28, 0.15, 0.112) if long_x else (0.15, 0.28, 0.112)
                add_sculpted_rock(bm, uv, (bx, by, ci_z + rng.uniform(-0.006, 0.006)), bsz,
                                  (rng.uniform(-0.025, 0.025), rng.uniform(-0.025, 0.025), rng.uniform(-0.025, 0.025)),
                                  0, rng, cuts=2, noise_amp=0.065, flat_top=0.82, uv_scale=1.25)

    # 3. Organic, irregularly eroded kahgel clay-plaster skin wrapping the 4 exterior walls (feathered naturally INTO the brick — NO boxy Band-Aid rectangles!)
    def add_eroded_plaster_face(face_normal, tangent_u, face_pos, width, z0, z1, seed_off):
        nu, nz = 18, 12
        grid_f, grid_b = [], []
        n_vec = Vector(face_normal)
        t_vec = Vector(tangent_u)
        c_vec = Vector(face_pos)
        for iz in range(nz + 1):
            tz = iz / float(nz)
            z = z0 + (z1 - z0) * tz
            rf, rb = [], []
            for iu in range(nu + 1):
                tu = iu / float(nu)
                u = (tu - 0.5) * width
                p_wall = c_vec + t_vec * u + Vector((0, 0, z))
                # Organic erosion mask: plaster survives in irregular wavy islands & recedes cleanly behind brick elsewhere!
                nv = fbm3(Vector((u * 2.1 + seed_off, z * 2.6 - seed_off, seed_off * 0.7)), 3)
                # Edge taper so plaster never terminates as a sharp vertical/horizontal straight rectangle!
                edge_u = min(tu, 1.0 - tu) * 4.5
                edge_z = min(tz, 1.0 - tz) * 4.5
                mask = nv + 0.14 - max(0.0, 1.0 - min(edge_u, edge_z)) * 0.42
                # Positive mask -> proud 2.4 cm organic hand-troweled plaster; negative -> recedes 1.8 cm inside brick!
                depth = max(-0.022, min(0.024, mask * 0.095))
                if depth > 0.0:
                    depth += fbm3(p_wall * 6.5, 2) * 0.005
                rf.append(bm.verts.new(p_wall + n_vec * depth))
                rb.append(bm.verts.new(p_wall - n_vec * 0.030))
            grid_f.append(rf); grid_b.append(rb)
        pf = []
        for iz in range(nz):
            for iu in range(nu):
                f = bm.faces.new((grid_f[iz][iu], grid_f[iz][iu + 1], grid_f[iz + 1][iu + 1], grid_f[iz + 1][iu]))
                f.material_index = 1; f.smooth = True; pf.append(f)
                fb = bm.faces.new((grid_b[iz][iu + 1], grid_b[iz][iu], grid_b[iz + 1][iu], grid_b[iz + 1][iu + 1]))
                fb.material_index = 1; fb.smooth = True; pf.append(fb)
        # Close perimeter cleanly
        for iu in range(nu):
            pf.append(bm.faces.new((grid_b[0][iu], grid_b[0][iu + 1], grid_f[0][iu + 1], grid_f[0][iu])))
            pf.append(bm.faces.new((grid_f[nz][iu], grid_f[nz][iu + 1], grid_b[nz][iu + 1], grid_b[nz][iu])))
        for iz in range(nz):
            pf.append(bm.faces.new((grid_f[iz][0], grid_b[iz][0], grid_b[iz + 1][0], grid_f[iz + 1][0])))
            pf.append(bm.faces.new((grid_b[iz][nu], grid_f[iz][nu], grid_f[iz + 1][nu], grid_b[iz + 1][nu])))
        for f in pf: f.material_index = 1; f.smooth = True
        set_triplanar_uvs(uv, pf, scale=1.15, offset=(rng.uniform(0, 1), rng.uniform(0, 1)))

    add_eroded_plaster_face((0, -1, 0), ( 1, 0, 0), (0, -0.72, 0), 1.24, 0.06, 0.74, 1.3)
    add_eroded_plaster_face((0,  1, 0), (-1, 0, 0), (0,  0.72, 0), 1.24, 0.06, 0.74, 5.7)
    add_eroded_plaster_face(( 1, 0, 0), (0,  1, 0), ( 0.72, 0, 0), 1.24, 0.06, 0.74, 9.2)
    add_eroded_plaster_face((-1, 0, 0), (0, -1, 0), (-0.72, 0, 0), 1.24, 0.06, 0.74, 13.8)

    # 4. Flat sandstone foundation & splash flagstones around the mudbrick curb base (protects adobe from water splash!)
    for side in range(4):
        for fi in range(4):
            u_pos = -0.64 + fi * 0.42 + rng.uniform(-0.06, 0.06)
            if side == 0:   fx, fy = u_pos, -0.86 + rng.uniform(-0.04, 0.04)
            elif side == 1: fx, fy = u_pos,  0.86 + rng.uniform(-0.04, 0.04)
            elif side == 2: fx, fy = -0.86 + rng.uniform(-0.04, 0.04), u_pos
            else:           fx, fy =  0.86 + rng.uniform(-0.04, 0.04), u_pos
            add_sculpted_rock(bm, uv, (fx, fy, 0.04 + rng.uniform(-0.01, 0.015)),
                              (rng.uniform(0.30, 0.42), rng.uniform(0.24, 0.34), rng.uniform(0.085, 0.125)),
                              (rng.uniform(-0.06, 0.06), rng.uniform(-0.06, 0.06), rng.uniform(-0.35, 0.35)),
                              2, rng, cuts=2, noise_amp=0.12, flat_top=0.82, uv_scale=1.35)

    # 5. Four rough-hewn, adzed poplar rim cap timbers seated flush on top of the mudbrick curb (Z = 0.79m) + wooden corner pegs!
    for sy in (-cap_y, cap_y):
        add_gnarled_log(bm, uv, (-cap_x - 0.16, sy, 0.795), (cap_x + 0.16, sy, 0.795), 0.062, 0.056, 12, 12, 3,
                        bow=0.014, bow_dir=Vector((0, 0.4, 0.9)), bark_amp=0.008, rng=rng,
                        hewn_flats=0.85, split_groove=True, groove_ang=0.4, chop_end0=0.12, chop_end1=0.12, oval=(1.08, 0.90))
    for sx in (-cap_x, cap_x):
        add_gnarled_log(bm, uv, (sx, -cap_y - 0.14, 0.810), (sx, cap_y + 0.14, 0.810), 0.058, 0.054, 12, 12, 3,
                        bow=0.014, bow_dir=Vector((0.4, 0, 0.9)), bark_amp=0.008, rng=rng,
                        hewn_flats=0.85, split_groove=True, groove_ang=1.7, chop_end0=0.12, chop_end1=0.12, oval=(0.90, 1.08))
    for sx in (-cap_x, cap_x):
        for sy in (-cap_y, cap_y):
            add_gnarled_log(bm, uv, (sx, sy, 0.75), (sx, sy, 0.89), 0.015, 0.014, 8, 2, 4, bark_amp=0.002, rng=rng, chop_end1=0.10)

    # 6. Two sturdy, crooked, knotted poplar vertical posts planted solidly through cap beams into mudbrick curb (Z = 0.56..2.36m)
    post_x = cap_x
    for idx_s, sx in enumerate((-post_x, post_x)):
        sgn_x = 1.0 if sx > 0 else -1.0
        add_gnarled_log(bm, uv, (sx, 0.0, 0.56), (sx, 0.0, 2.38), 0.076, 0.056, 16, 16, 3,
                        bow=0.028 * sgn_x, bow_dir=Vector((0.85, 0.52 * sgn_x, 0)), s_bend=0.015 * sgn_x,
                        bark_amp=0.010, rng=rng, base_flare=0.18,
                        knot_z=[(0.36, 1.4 + idx_s), (0.72, 4.1)], split_groove=True, groove_ang=0.9 + idx_s * 1.4, oval=(1.05, 0.95))
        for sy in (-1.0, 1.0):
            add_gnarled_log(bm, uv, (sx, sy * 0.03, 1.68), (sx, sy * 0.46, 2.05), 0.040, 0.034, 10, 7, 3,
                            bow=0.012, bow_dir=Vector((0, sy, 0.3)), bark_amp=0.006, rng=rng, chop_end0=0.10, chop_end1=0.10)
        add_gnarled_log(bm, uv, (sx, -cap_y - 0.14, 2.06), (sx, cap_y + 0.14, 2.06), 0.048, 0.044, 12, 10, 3,
                        bow=0.012, bow_dir=Vector((0, 0, 1)), bark_amp=0.007, rng=rng, chop_end0=0.12, chop_end1=0.12)
        add_lashing_wrap(bm, uv, (sx, 0.0, 2.06), Vector((0, 1, 0)), Vector((0, 0, 1)), 0.068, 6, turns=3, rope_r=0.009)

    # 7. Hand-adzed windlass drum + iron end hoops + continuous axle + bearing collars + forged S-crank!
    drum_half = post_x - 0.08
    add_gnarled_log(bm, uv, (-drum_half, 0.0, 1.50), (drum_half, 0.0, 1.50), 0.142, 0.138, 20, 14, 4,
                    bark_amp=0.009, rng=rng, hewn_flats=0.45, split_groove=True, groove_ang=0.5, worn_center=0.06)
    for sx in (-drum_half + 0.03, drum_half - 0.03):
        add_gnarled_log(bm, uv, (sx - 0.022, 0.0, 1.50), (sx + 0.022, 0.0, 1.50), 0.144, 0.144, 18, 1, 5, bark_amp=0.001, rng=rng)
    add_gnarled_log(bm, uv, (-post_x - 0.13, 0.0, 1.50), (post_x + 0.20, 0.0, 1.50), 0.021, 0.021, 10, 2, 5, bark_amp=0.0, rng=rng)
    for sx in (-post_x - 0.080, -post_x + 0.045, post_x - 0.045, post_x + 0.088):
        add_gnarled_log(bm, uv, (sx - 0.014, 0.0, 1.50), (sx + 0.014, 0.0, 1.50), 0.042, 0.042, 12, 1, 5, bark_amp=0.0, rng=rng)

    cx0 = post_x + 0.15
    crank_pts = [
        Vector((post_x - 0.02, 0.0, 1.50)),
        Vector((cx0 + 0.04, 0.0, 1.50)),
        Vector((cx0 + 0.06, -0.04, 1.40)),
        Vector((cx0 + 0.07, -0.10, 1.26)),
        Vector((cx0 + 0.08, -0.14, 1.17)),
        Vector((cx0 + 0.12, -0.15, 1.15)),
        Vector((cx0 + 0.30, -0.15, 1.15)),
    ]
    add_tube(bm, uv, crank_pts, 0.017, 10, 5, uv_scale=2.0)
    add_gnarled_log(bm, uv, (cx0 + 0.13, -0.15, 1.15), (cx0 + 0.29, -0.15, 1.15), 0.024, 0.023, 10, 3, 4, bark_amp=0.002, rng=rng)

    # 8. ONE SINGLE UNBROKEN HIGH-RES 3-STRAND HELICAL DRUM ROPE hugging exact worn drum profile -> smooth tangent drop down into shaft!
    coil_pts = []
    n_coils = 13
    steps_t = 28
    r_w_rope = 0.0145
    for ci in range(n_coils * steps_t + 1):
        t_turn = ci / float(steps_t)
        ang = t_turn * math.tau
        tx = t_turn / float(n_coils)
        xc = -0.22 + tx * 0.44
        # Match worn concave drum center radius closely so coils hug drum wood with zero gap!
        t_drum = (xc + drum_half) / (2.0 * drum_half)
        r_drum_loc = 0.142 + (0.138 - 0.142) * t_drum
        if 0.22 < t_drum < 0.78:
            r_drum_loc *= (1.0 - 0.06 * math.sin(math.pi * (t_drum - 0.22) / 0.56))
        r_coil = r_drum_loc + r_w_rope * 0.90 + 0.002 * math.sin(ang * 2.0 + ci * 0.25)
        coil_pts.append(Vector((xc, math.cos(ang) * r_coil, 1.50 + math.sin(ang) * r_coil)))
    # Smooth tangential exit from last coil straight down into shaft (-0.08m)
    p_ex = coil_pts[-1]
    coil_pts.extend([
        Vector((p_ex.x, p_ex.y, 1.32)),
        Vector((p_ex.x - 0.02, p_ex.y * 0.75, 0.72)),
        Vector((p_ex.x - 0.04, p_ex.y * 0.45, -0.08)),
    ])
    add_tube(bm, uv, coil_pts, r_w_rope, 10, 6, uv_scale=6.5, close_ends=True, twist_amp=0.16)

    # 9. Organic sculpted Afghan reed-and-mud gable roof (zero clipping, scalloped eaves, ridge bolster, wind-weighting poles!)
    roof_hx = post_x + 0.34
    roof_hy = cap_y + 0.30
    add_gnarled_log(bm, uv, (-roof_hx - 0.08, 0.0, 2.50), (roof_hx + 0.08, 0.0, 2.50), 0.054, 0.046, 14, 12, 3,
                    bow=0.020, bow_dir=Vector((0, 0.35, 0.94)), bark_amp=0.009, rng=rng, split_groove=True, chop_end0=0.14, chop_end1=0.14)
    for sy in (-cap_y - 0.08, cap_y + 0.08):
        add_gnarled_log(bm, uv, (-roof_hx - 0.05, sy, 2.05), (roof_hx + 0.05, sy, 2.05), 0.046, 0.040, 12, 10, 3,
                        bow=0.016, bow_dir=Vector((0, 0.3, 0.95)), bark_amp=0.007, rng=rng, chop_end0=0.12, chop_end1=0.12)

    for sgn in (-1.0, 1.0):
        for ri in range(7):
            rx = -roof_hx + 0.10 + ri * ((2.0 * roof_hx - 0.20) / 6.0) + rng.uniform(-0.030, 0.030)
            over_r = roof_hy + rng.uniform(-0.02, 0.08)
            r_rad = rng.uniform(0.023, 0.032)
            add_gnarled_log(bm, uv, (rx, 0.0, 2.52), (rx + rng.uniform(-0.025, 0.025), sgn * over_r, 1.93 - (over_r - roof_hy) * 0.62),
                            r_rad, r_rad * 0.80, 9, 6, 3,
                            bow=rng.uniform(-0.018, 0.018), bow_dir=Vector((1, 0, 0.45)), bark_amp=0.006, rng=rng, chop_end1=0.12)
        for lt in (0.18, 0.36, 0.54, 0.72, 0.88):
            ext_l, ext_r = rng.uniform(-0.02, 0.08), rng.uniform(-0.02, 0.08)
            add_gnarled_log(bm, uv, (-roof_hx - ext_l, sgn * (roof_hy * lt), 2.535 - 0.59 * lt + rng.uniform(-0.010, 0.010)),
                            (roof_hx + ext_r, sgn * (roof_hy * lt), 2.535 - 0.59 * lt + rng.uniform(-0.010, 0.010)),
                            rng.uniform(0.013, 0.019), rng.uniform(0.011, 0.017), 7, 7, 3,
                            bow=rng.uniform(-0.015, 0.015), bow_dir=Vector((0, 0.3, 1)), bark_amp=0.004, rng=rng, chop_end0=0.10, chop_end1=0.10)

        for ci in range(14):
            cx_cl = -roof_hx + 0.05 + (ci / 13.0) * (2.0 * roof_hx - 0.10) + rng.uniform(-0.04, 0.04)
            for _ in range(rng.randint(3, 5)):
                sx = cx_cl + rng.uniform(-0.04, 0.04)
                y_start = rng.uniform(0.08, 0.48) * roof_hy
                z_start = 2.555 - (y_start / roof_hy) * 0.60 + rng.uniform(-0.015, 0.022)
                overhang = roof_hy + rng.uniform(-0.01, 0.16)
                splay_x = rng.uniform(-0.06, 0.06)
                droop = rng.uniform(0.01, 0.05)
                rad0 = rng.uniform(0.009, 0.015)
                add_gnarled_log(bm, uv, (sx, sgn * y_start, z_start),
                                (sx + splay_x, sgn * overhang, 1.94 - (overhang - roof_hy) * 0.68 - droop),
                                rad0, rad0 * rng.uniform(0.50, 0.80), 5, 3, 7,
                                bow=rng.uniform(-0.016, 0.016), bow_dir=Vector((0.6, 0, -0.8)), bark_amp=0.003, rng=rng)

        nx_r, ny_r = 24, 13
        top_grid, bot_grid = [], []
        for iy in range(ny_r + 1):
            ty = iy / float(ny_r)
            row_t, row_b = [], []
            for ix in range(nx_r + 1):
                tx = ix / float(nx_r)
                x0 = -roof_hx + tx * (2.0 * roof_hx)
                gable_wobble = fbm3(Vector((tx * 2.0, ty * 5.5, sgn * 4.1)), 3) * 0.085
                edge_x_w = max(0.0, 1.0 - min(tx, 1.0 - tx) * 4.5)
                x = x0 + gable_wobble * edge_x_w
                eave_scallop = fbm3(Vector((x0 * 3.8, sgn * 7.3, 1.9)), 3) * 0.12 + math.sin(x0 * 11.5 + sgn * 1.2) * 0.028
                y = sgn * (ty * (roof_hy + eave_scallop * (ty * ty)))
                sag = -0.018 * math.sin(math.pi * ty) * (0.5 + 0.5 * math.cos(x0 * 7.5))
                lump = fbm3(Vector((x * 2.6, y * 2.6, sgn * 2.7)), 3) * 0.044 + fbm3(Vector((x * 8.2, y * 8.2, sgn * 6.3)), 2) * 0.015
                eave_droop = -0.018 * (ty ** 3)
                z_base = 2.625 - ty * 0.585 + sag + eave_droop
                thick = 0.052 + 0.036 * math.sin(math.pi * min(ty * 1.05, 1.0)) + fbm3(Vector((x * 4.5, y * 4.5, sgn * 9.1)), 2) * 0.024
                if ty > 0.85: thick *= max(0.32, 1.0 - (ty - 0.85) * 4.2)
                if tx < 0.06 or tx > 0.94: thick *= 0.55
                row_t.append(bm.verts.new((x, y, z_base + lump + thick * 0.55)))
                row_b.append(bm.verts.new((x, y, z_base + lump * 0.35 - thick * 0.45)))
            top_grid.append(row_t); bot_grid.append(row_b)

        def add_tq(v0, v1, v2, v3, u0, u1, w0, w1):
            f = bm.faces.new((v0, v1, v2, v3))
            f.material_index = 7; f.smooth = True
            f.loops[0][uv].uv = (u0, w0); f.loops[1][uv].uv = (u1, w0)
            f.loops[2][uv].uv = (u1, w1); f.loops[3][uv].uv = (u0, w1)

        for iy in range(ny_r):
            w0, w1 = (iy / float(ny_r)) * 1.45, ((iy + 1) / float(ny_r)) * 1.45
            for ix in range(nx_r):
                u0, u1 = (ix / float(nx_r)) * 2.1, ((ix + 1) / float(nx_r)) * 2.1
                if sgn > 0:
                    add_tq(top_grid[iy][ix], top_grid[iy][ix + 1], top_grid[iy + 1][ix + 1], top_grid[iy + 1][ix], u0, u1, w0, w1)
                    add_tq(bot_grid[iy][ix + 1], bot_grid[iy][ix], bot_grid[iy + 1][ix], bot_grid[iy + 1][ix + 1], u1, u0, w0, w1)
                else:
                    add_tq(top_grid[iy][ix + 1], top_grid[iy][ix], top_grid[iy + 1][ix], top_grid[iy + 1][ix + 1], u1, u0, w0, w1)
                    add_tq(bot_grid[iy][ix], bot_grid[iy][ix + 1], bot_grid[iy + 1][ix + 1], bot_grid[iy + 1][ix], u0, u1, w0, w1)
        for ix in range(nx_r):
            u0, u1 = (ix / float(nx_r)) * 2.1, ((ix + 1) / float(nx_r)) * 2.1
            if sgn > 0:
                add_tq(top_grid[ny_r][ix], top_grid[ny_r][ix + 1], bot_grid[ny_r][ix + 1], bot_grid[ny_r][ix], u0, u1, 0.0, 0.12)
                add_tq(bot_grid[0][ix], bot_grid[0][ix + 1], top_grid[0][ix + 1], top_grid[0][ix], u0, u1, 0.0, 0.12)
            else:
                add_tq(top_grid[ny_r][ix + 1], top_grid[ny_r][ix], bot_grid[ny_r][ix], bot_grid[ny_r][ix + 1], u1, u0, 0.0, 0.12)
                add_tq(bot_grid[0][ix + 1], bot_grid[0][ix], top_grid[0][ix], top_grid[0][ix + 1], u1, u0, 0.0, 0.12)
        for iy in range(ny_r):
            w0, w1 = (iy / float(ny_r)) * 1.45, ((iy + 1) / float(ny_r)) * 1.45
            if sgn > 0:
                add_tq(bot_grid[iy][0], top_grid[iy][0], top_grid[iy + 1][0], bot_grid[iy + 1][0], 0.0, 0.12, w0, w1)
                add_tq(top_grid[iy][nx_r], bot_grid[iy][nx_r], bot_grid[iy + 1][nx_r], top_grid[iy + 1][nx_r], 0.0, 0.12, w0, w1)
            else:
                add_tq(top_grid[iy][0], bot_grid[iy][0], bot_grid[iy + 1][0], top_grid[iy + 1][0], 0.0, 0.12, w0, w1)
                add_tq(bot_grid[iy][nx_r], top_grid[iy][nx_r], top_grid[iy + 1][nx_r], bot_grid[iy + 1][nx_r], 0.0, 0.12, w0, w1)

        add_gnarled_log(bm, uv, (-roof_hx + 0.04, sgn * (roof_hy * 0.62), 2.31),
                        (roof_hx - 0.04, sgn * (roof_hy * 0.66), 2.27),
                        0.028, 0.023, 9, 8, 3, bow=0.018, bow_dir=Vector((0, 0.3, 1)), bark_amp=0.006, rng=rng, chop_end0=0.12, chop_end1=0.12)

    add_gnarled_log(bm, uv, (-roof_hx - 0.03, 0.0, 2.655), (roof_hx + 0.03, 0.0, 2.650), 0.088, 0.082, 12, 16, 7,
                    bow=0.020, bow_dir=Vector((0, 0.25, 0.96)), bark_amp=0.018, rng=rng,
                    chop_end0=0.15, chop_end1=0.15, oval=(1.45, 0.65), uv_scale=0.9)

    cols = [
        make_ubx(f"UBX_{stem}_Curb", -0.76, 0.76, -0.76, 0.76, 0.0, 0.86),
        make_ubx(f"UBX_{stem}_PostL", -post_x - 0.08, -post_x + 0.08, -0.09, 0.09, 0.72, 2.38),
        make_ubx(f"UBX_{stem}_PostR",  post_x - 0.08,  post_x + 0.08, -0.09, 0.09, 0.72, 2.38),
        make_ubx(f"UBX_{stem}_Roof",  -roof_hx, roof_hx, -roof_hy, roof_hy, 1.93, 2.68),
    ]
    finalize_and_export(stem, mat_names, bm, cols)


def render_verification():
    tex_bcr = {
        "Well_FieldStone":   os.path.join(ADDON, r"Assets\Tunnels\Cave\Textures\Cave_Sandstone_BCR.tif"),
        "Well_ShaftStone":   os.path.join(ADDON, r"Prefabs\Structures\AfghanHouses\_Layers\HouseLayer_RubbleStone_BCR.tif"),
        "Well_MortarMud":    os.path.join(ADDON, r"Prefabs\Structures\DirtWall_01\_Layers\DirtWallLayer_Mud_BCR.tif"),
        "Well_Mudbrick":     os.path.join(ADDON, r"Prefabs\Structures\AfghanHouses\_Layers\HouseLayer_MudBrick_BCR.tif"),
        "Well_ClayPlaster":  os.path.join(ADDON, r"Prefabs\Structures\AfghanHouses\_Layers\HouseLayer_ClayPlaster_BCR.tif"),
        "Well_PoplarTimber": os.path.join(TEX_DIR, "Bamiyan_PoplarLog_BCR.tif"),
        "Well_PulleyWood":   os.path.join(TEX_DIR, "Bamiyan_WeatheredPlanks_BCR.tif"),
        "Well_DrumWood":     os.path.join(ADDON, r"Prefabs\Structures\AfghanHouses\_Layers\HouseLayer_WeatheredPlanks_BCR.tif"),
        "Well_ForgedIron":   os.path.join(TEX_DIR, "Bamiyan_RustMetal_BCR.tif"),
        "Well_HempRope":     os.path.join(os.path.expanduser("~"), ".gemini", "antigravity", "brain", "6c785114-7254-4a19-9998-b8728c631b9e", "hemp_rope_albedo_seamless_1798193327548.jpg"),
        "Well_ReedThatch":   os.path.join(TEX_DIR, "Bamiyan_AfghanThatch_BCR.tif"),
    }
    tex_nmo = {k: v.replace("_BCR.tif", "_NMO.tif") for k, v in tex_bcr.items()}

    shots = [
        ("Bamiyan_Well_Pulley_01", "overview",    (2.6, -2.6, 1.85), (0.0, 0.0, 1.00)),
        ("Bamiyan_Well_Pulley_01", "joints",      (0.95, -1.35, 1.85), (-0.15, 0.0, 1.80)),
        ("Bamiyan_Well_Pulley_01", "macro_cleat", (0.78, -0.42, 1.15), (0.62, -0.02, 1.15)),
        ("Bamiyan_Well_Pulley_01", "masonry",     (-1.35, -1.45, 0.95), (-0.20, 0.0, 0.35)),
        ("Bamiyan_Well_Pulley_02", "overview",    (2.8, -2.8, 1.95), (0.0, 0.0, 1.15)),
        ("Bamiyan_Well_Pulley_02", "macro_drum",  (0.65, -0.82, 1.52), (0.12, 0.0, 1.48)),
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
        gmat.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (0.45, 0.37, 0.27, 1.0)
        gnd.data.materials.append(gmat)

        for m in lod0.data.materials:
            m.use_nodes = True
            nt = m.node_tree; bsdf = nt.nodes["Principled BSDF"]
            mn = m.name.split(".")[0]
            if mn in tex_bcr and os.path.exists(tex_bcr[mn]):
                tb = nt.nodes.new("ShaderNodeTexImage"); tb.image = bpy.data.images.load(tex_bcr[mn])
                nt.links.new(tb.outputs['Color'], bsdf.inputs['Base Color'])
                bsdf.inputs["Roughness"].default_value = 0.88
                if "Iron" in mn:
                    bsdf.inputs["Metallic"].default_value = 0.65; bsdf.inputs["Roughness"].default_value = 0.55
                if os.path.exists(tex_nmo[mn]):
                    tn = nt.nodes.new("ShaderNodeTexImage"); tn.image = bpy.data.images.load(tex_nmo[mn])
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

        sun_data = bpy.data.lights.new("Sun", 'SUN'); sun_data.energy = 4.2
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
    print("CLEAN_WELLS_DONE")


if __name__ == "__main__":
    rebuild_well_01()
    rebuild_well_02()
    render_verification()

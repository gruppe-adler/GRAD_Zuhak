"""Phase 0c prototype of the modular cave plan (Docs/CaveModular_Plan.md is not written yet; the plan is in the session notes):
three hero stalactites that hang from a *boss* (a rough calcite patch spreading over the ceiling) and a bare test ceiling slab,
all in ONE MatPBRMulti material (layers from the Hall_Lake emat, a tiny shared mask, no baked normal map).

  blender --factory-startup -b --python-exit-code 1 --python cave_formation_proto.py -- <out folder>

Writes into <out folder> (outside the addon, then copy in with cave_formation_install.py):
  TT_Form_Stalactite_{A,B,C}.fbx   LOD0..LOD2 + UTM_ collider, origin on the ceiling plane, body hangs down -Z, boss spreads over z in [-0.1, 0.15]
  TT_FormTest_Slab.fbx             irregular bare ceiling, slopes of 0 / ~12 / ~25 degrees, with the heights the formations need
  TT_Form_Mask.tif                 256 x 16 RGB mask: u = zone of the formation (tip, body, root, boss), constant along v
  formtest.json                    where each formation hangs (x, y, z on the slab) for the prefab writer

Design rules (the session's plan):
  - no corners, no rectangles: the boss outline, the body section and the slab outline are all noise-modulated
  - UV1: boss planar (continues the ceiling's box projection scale), body mirrored around the axis (no seam at any texture scale)
  - UV2: only used for the mask; mask depends on the zone (u) only, never on the angle, so there is no angular edge
  - relief is geometry (a 2 m stalactite is about 5k triangles at LOD0), no normal map baked
"""
import json, math, os, sys
import bpy
import numpy as np
from mathutils import Vector, noise as mnoise

out = sys.argv[sys.argv.index('--') + 1]
os.makedirs(out, exist_ok=True)
UV_M = 1 / 2.2 / 16            # UV per metre, the same as the cave shells (UV_EARTH)
MASK_W, MASK_H = 256, 16

bpy.ops.wm.read_factory_settings(use_empty=True)


def fbm(x, y, z, seed, octaves=3):
    s, a, f = 0.0, 1.0, 1.0
    for o in range(octaves):
        s += a * mnoise.noise(Vector((x * f + seed * 7.13 + o * 3.1, y * f + seed * 3.77, z * f + seed * 1.31)))
        a *= 0.5
        f *= 2.0
    return s / 1.75


def smooth(a, b, x):
    t = min(max((x - a) / (b - a), 0.0), 1.0)
    return t * t * (3 - 2 * t)


# ------------------------------------------------------------------------------------------------ stalactite
def profile(v, n_body, n_boss):
    """(rho, z, zone) from the rim over the boss and down the body to the tip. zone in [0,1] is the mask coordinate:
    tip 0.03-0.25, body 0.25-0.70, root 0.70-0.80, visible boss 0.80-0.97, buried rim 0.97-1."""
    L, r0, Rb, Tb = v['L'], v['r0'], v['Rb'], v['Tb']
    Rv = Rb * 0.80                      # the boss touches the ceiling plane tangentially at this radius
    fl, hf = v['flare'], v['flare_h']
    rho_f = r0 + fl                     # radius where the body's flare meets the boss
    pts = []
    # boss, buried rim -> root
    for i in range(n_boss):
        t = i / (n_boss - 1)            # 0 rim ... 1 root
        rho = Rb + (rho_f - Rb) * t
        if rho > Rv:
            u = (rho - Rv) / (Rb - Rv)
            z = v.get('rim', 0.45) * u ** 1.6
            zone = 1.0 - 0.03 * u - 0.0
        else:
            u = (rho - rho_f) / (Rv - rho_f)             # 0 at the root, 1 at the touch circle
            z = -Tb * 0.5 * (1 + math.cos(math.pi * u))
            zone = 0.80 + 0.17 * u
        pts.append((rho, z, zone))
    # body, root -> tip. spacing denser at the root and tip
    for i in range(1, n_body + 1):
        s = (i / n_body)
        sd = L * (s ** 1.0)
        body = r0 * max(1.0 - sd / L, 0.0) ** v['taper'] + v['r_tip'] * (1 - s)
        flare = fl * math.exp(-sd / hf)
        rho = max(body + flare, 0.004)
        if s > 0.985:
            rho *= math.sqrt(max((1.0 - s) / 0.015, 0.0))
        zone = 0.70 - 0.45 * s if s < 1.0 else 0.25
        if s < 0.12:
            zone = 0.70 + (0.80 - 0.70) * (1 - s / 0.12)    # the flare belongs to the root zone
        elif s > 0.8:
            zone = 0.45 - 0.42 * (s - 0.8) / 0.2
        pts.append((rho, -Tb - sd, zone))
    return pts


def build_stalactite(v, S, n_body, n_boss, seed):
    pts = profile(v, n_body, n_boss)
    K = len(pts)
    rho = np.array([p[0] for p in pts])
    zz = np.array([p[1] for p in pts])
    zone = np.array([p[2] for p in pts])
    # arc length along the profile from the root, for v
    seg = np.hypot(np.diff(rho), np.diff(zz))
    arc = np.concatenate([[0.0], np.cumsum(seg)])
    root_idx = n_boss - 1
    arc -= arc[root_idx]
    th = np.linspace(0.0, 2 * math.pi, S + 1)
    rng = np.random.default_rng(seed)
    ph = rng.uniform(0, 100, 6)
    bend = v['bend']
    bphi = rng.uniform(0, 2 * math.pi)
    verts = np.zeros((K, S + 1, 3))
    uv1b = np.zeros((K, S + 1, 2))
    uv1t = np.zeros((K, S + 1, 2))
    uv2 = np.zeros((K, S + 1, 2))
    for k in range(K):
        s_body = max(-(zz[k] + v['Tb']), 0.0)
        in_boss = k <= root_idx
        for j, t in enumerate(th):
            c, sn = math.cos(t), math.sin(t)
            if in_boss:
                # irregular outline: the boss radius varies strongly with the angle, the root ring not at all
                w = smooth(rho[root_idx], v['Rb'], rho[k]) if v['Rb'] > rho[root_idx] else 0.0
                m = 1.0 + w * (0.34 * fbm(c * 1.1, sn * 1.1, 0.0, ph[0], 3) + 0.12 * fbm(c * 3.0, sn * 3.0, 1.0, ph[1], 2))
                r = rho[k] * m
                x, y = r * c, r * sn
                wt = smooth(rho[root_idx], v['Rb'] * 0.80, rho[k])
                z = zz[k] + 0.012 * fbm(c * 5, sn * 5, rho[k] * 6, ph[2], 2) * w + wt * (v['gx'] * x + v['gy'] * y)
            else:
                f = s_body / v['L']
                # a section that is not round: low-frequency lobes, vertical flutes, growth rings
                m = 1.0 + 0.17 * fbm(c * 1.3, sn * 1.3, s_body * 1.5, ph[3], 3)
                m += 0.075 * math.sin(6 * t + 3 * fbm(c, sn, s_body * 0.6, ph[4], 2) + ph[5]) * (1 - 0.6 * f)
                m += 0.045 * fbm(c * 2, sn * 2, s_body * 7.0, ph[2], 2)           # ridges, ~15 cm wavelength
                r = rho[k] * m
                ax = bend * (f ** 1.5) * v['L']
                x, y = r * c + ax * math.cos(bphi), r * sn + ax * math.sin(bphi)
                z = zz[k]
            verts[k, j] = (x, y, z)
            # UV1: boss planar (continues the ceiling's projection), body mirrored around the axis (u folds at angle 0 and pi, so no slit)
            uv1b[k, j] = (x * UV_M, y * UV_M)
            half = min(t, 2 * math.pi - t)
            uv1t[k, j] = (half * max(rho[k], 0.02) * UV_M + 0.31, arc[k] * UV_M + 0.17)
            uv2[k, j] = (zone[k] * (1 - 0.02) + 0.02, t / (2 * math.pi) * 0.8 + 0.1)
    uv1 = (uv1b, uv1t)
    return verts, uv1, uv2, root_idx


def mesh_from_grid(name, verts, uv1, uv2, root_idx=None, cap_top=True):
    """grid rows k (top to bottom) x columns j (0..S, column S repeats column 0). Positions are welded (smooth normals across the slit),
    UVs are per face corner. uv1 is one array or (boss, body); strips above root_idx use the boss scheme."""
    K, S1, _ = verts.shape
    S = S1 - 1
    two = isinstance(uv1, tuple)
    vid = np.zeros((K, S1), dtype=np.int64)
    co = []
    for k in range(K):
        for j in range(S):
            vid[k, j] = len(co)
            co.append(tuple(verts[k, j]))
        vid[k, S] = vid[k, 0]
    tris, cu1, cu2 = [], [], []

    def corner(k, j, ub):
        cu1.append(tuple(ub[k, j]))
        cu2.append(tuple(uv2[k, j]))

    for k in range(K - 1):
        ub = (uv1[0] if k < root_idx else uv1[1]) if two else uv1
        for j in range(S):
            a, b, c_, d = (k, j), (k, j + 1), (k + 1, j + 1), (k + 1, j)
            for tri in ((a, c_, b), (a, d, c_)):          # outward / downward facing
                tris.append(tuple(int(vid[q]) for q in tri))
                for q in tri:
                    corner(q[0], q[1], ub)
    if cap_top:
        ctr = len(co)
        co.append((0.0, 0.0, float(np.max(verts[0, :, 2]))))
        ub = uv1[0] if two else uv1
        for j in range(S):
            tris.append((ctr, int(vid[0, j]), int(vid[0, j + 1])))
            cu1 += [(0.0, 0.0), tuple(ub[0, j]), tuple(ub[0, j + 1])]
            cu2 += [(0.02, 0.5), tuple(uv2[0, j]), tuple(uv2[0, j + 1])]
    me = bpy.data.meshes.new(name)
    me.from_pydata(co, [], tris)
    me.update()
    for nm, uvs in (('UVMap', cu1), ('UVMask', cu2)):
        layer = me.uv_layers.new(name=nm)
        layer.data.foreach_set('uv', np.array(uvs, dtype=np.float32).reshape(-1))
    return me


def finish(me, mat):
    me.materials.append(mat)
    for p in me.polygons:
        p.use_smooth = True
    me.validate()
    me.update()


def stalactite_object(name, v, lod, seed, mat):
    S, nb, nbs = {0: (32, 70, 22), 1: (16, 32, 12), 2: (9, 10, 6)}[lod]
    nb = max(6, int(nb * v['L'] / 2.0))
    verts, uv1, uv2, root = build_stalactite(v, S, nb, nbs, seed)
    me = mesh_from_grid('%s_LOD%d' % (name, lod), verts, uv1, uv2, root_idx=root)
    finish(me, mat)
    ob = bpy.data.objects.new('%s_LOD%d' % (name, lod), me)
    bpy.context.scene.collection.objects.link(ob)
    return ob


def collider_object(name, v, seed):
    """a plain 8-sided lathe of the body only (the boss is far above head height and needs none)"""
    L, r0 = v['L'], v['r0']
    rings = 7
    verts = np.zeros((rings, 9, 3))
    for k in range(rings):
        f = k / (rings - 1)
        r = max((r0 + v['flare'] * math.exp(-f * L / v['flare_h'])) * (1 - f) ** 0.9, 0.003)
        for j in range(9):
            t = 2 * math.pi * j / 8
            verts[k, j] = (r * math.cos(t), r * math.sin(t), -v['Tb'] - f * L)
    uv = np.zeros((rings, 9, 2))
    me = mesh_from_grid('UTM_' + name, verts, uv, uv, root_idx=None, cap_top=True)
    ob = bpy.data.objects.new('UTM_' + name, me)
    bpy.context.scene.collection.objects.link(ob)
    return ob


# ------------------------------------------------------------------------------------------------ slab
def slab_height(x, y):
    """the bare ceiling: calm undulation, a flat third, a gentle third and a steep third along x"""
    return 0.04 * fbm(x * 0.8, y * 0.8, 0.0, 9.1, 3) + 1.10 * smooth(0.0, 3.6, x)


def slab_object(name, mat):
    NR, NS = 36, 96
    R0 = 3.4
    pts, uvA, uvB, tris = [], [], [], []
    def R_of(t):
        return R0 * (1.0 + 0.22 * fbm(math.cos(t) * 1.2, math.sin(t) * 1.2, 0.5, 3.3, 3))
    for i in range(NR + 1):
        for j in range(NS):
            t = 2 * math.pi * j / NS
            rr = R_of(t) * i / NR
            x, y = rr * math.cos(t), rr * math.sin(t)
            pts.append((x, y, slab_height(x, y)))
            uvA.append((x * UV_M, y * UV_M))
            uvB.append((0.002 + 0.006 * (x + 4.5) / 9.0, (y + 4.5) / 9.0))
    nb = len(pts)
    # top surface 0.7 m above, same grid
    for i in range(NR + 1):
        for j in range(NS):
            x, y, z = pts[i * NS + j]
            pts.append((x, y, z + 0.7))
            uvA.append((x * UV_M, y * UV_M))
            uvB.append(uvB[i * NS + j])
    for i in range(NR):
        for j in range(NS):
            a = i * NS + j
            b = i * NS + (j + 1) % NS
            c_ = (i + 1) * NS + (j + 1) % NS
            d = (i + 1) * NS + j
            tris.append((a, c_, b))
            tris.append((a, d, c_))       # bottom: faces down
            tris.append((nb + a, nb + b, nb + c_))
            tris.append((nb + a, nb + c_, nb + d))
    for j in range(NS):                  # rim wall
        a = NR * NS + j
        b = NR * NS + (j + 1) % NS
        tris.append((a, b, nb + b))
        tris.append((a, nb + b, nb + a))
    me = bpy.data.meshes.new(name)
    me.from_pydata(pts, [], tris)
    me.update()
    for nm, uvs in (('UVMap', uvA), ('UVMask', uvB)):
        layer = me.uv_layers.new(name=nm)
        arr = np.array(uvs, dtype=np.float32)
        loops = np.array([l.vertex_index for l in me.loops])
        layer.data.foreach_set('uv', arr[loops].reshape(-1))
    finish(me, mat)
    ob = bpy.data.objects.new(name + '_LOD0', me)
    bpy.context.scene.collection.objects.link(ob)
    return ob


def slab_collider(name):
    NR, NS = 8, 24
    pts, tris = [], []
    for i in range(NR + 1):
        for j in range(NS):
            t = 2 * math.pi * j / NS
            rr = 3.4 * (1.0 + 0.22 * fbm(math.cos(t) * 1.2, math.sin(t) * 1.2, 0.5, 3.3, 3)) * i / NR
            x, y = rr * math.cos(t), rr * math.sin(t)
            pts.append((x, y, slab_height(x, y)))
    nb = len(pts)
    for i in range(NR + 1):
        for j in range(NS):
            x, y, z = pts[i * NS + j]
            pts.append((x, y, z + 0.7))
    for i in range(NR):
        for j in range(NS):
            a, b, c_, d = i * NS + j, i * NS + (j + 1) % NS, (i + 1) * NS + (j + 1) % NS, (i + 1) * NS + j
            tris += [(a, c_, b), (a, d, c_), (nb + a, nb + b, nb + c_), (nb + a, nb + c_, nb + d)]
    for j in range(NS):
        a, b = NR * NS + j, NR * NS + (j + 1) % NS
        tris += [(a, b, nb + b), (a, nb + b, nb + a)]
    me = bpy.data.meshes.new('UTM_' + name)
    me.from_pydata(pts, [], tris)
    me.update()
    ob = bpy.data.objects.new('UTM_' + name, me)
    bpy.context.scene.collection.objects.link(ob)
    return ob


# ------------------------------------------------------------------------------------------------ mask
def write_mask(path):
    from_u = np.linspace(0.0, 1.0, MASK_W)
    R = np.zeros(MASK_W)
    G = np.zeros(MASK_W)
    B = np.zeros(MASK_W)
    for i, u in enumerate(from_u):
        if u < 0.015:
            continue                                    # the slab: pure rock
        if u < 0.25:                                    # tip: warm dripstone
            f = (u - 0.015) / 0.235
            G[i] = 0.95 - 0.55 * f
            R[i] = 0.25 + 0.55 * f
        elif u < 0.70:                                  # body: flowstone, a little dripstone
            f = (u - 0.25) / 0.45
            R[i] = 0.80 + 0.10 * f
            G[i] = 0.40 - 0.25 * f
        elif u < 0.80:                                  # root
            f = (u - 0.70) / 0.10
            R[i] = 0.90 - 0.10 * f
            G[i] = 0.15 - 0.08 * f
        else:                                           # boss: fades to bare rock towards the rim (where it meets the ceiling)
            f = (u - 0.80) / 0.20
            R[i] = 0.80 * (1 - smooth(0.15, 0.85, f))
            G[i] = 0.07 * (1 - f)
    img = np.zeros((MASK_H, MASK_W, 3), dtype=np.uint8)
    img[:, :, 0] = np.round(R * 255)
    img[:, :, 1] = np.round(G * 255)
    img[:, :, 2] = np.round(B * 255)
    json.dump({'path': path, 'shape': list(img.shape), 'rgb': img[0].tolist()}, open(path + '.json', 'w'))


# ------------------------------------------------------------------------------------------------ run
def export(objs, path):
    bpy.context.view_layer.update()
    for o in bpy.context.view_layer.objects:
        o.select_set(False)
    for o in objs:
        o.select_set(True)
    bpy.context.view_layer.objects.active = objs[0]
    bpy.ops.export_scene.fbx(filepath=path, use_selection=True, object_types={'MESH'}, use_mesh_modifiers=True,
                             mesh_smooth_type='EDGE', add_leaf_bones=False, bake_anim=False, path_mode='AUTO')


mat = bpy.data.materials.new('TT_Form')
mat.use_nodes = True
VARIANTS = {
    'A': dict(L=1.55, r0=0.13, Rb=0.72, Tb=0.10, flare=0.09, flare_h=0.16, taper=1.00, r_tip=0.018, bend=0.025, at=(-1.8, 0.3)),
    'B': dict(L=2.35, r0=0.21, Rb=1.00, Tb=0.12, flare=0.12, flare_h=0.22, taper=0.90, r_tip=0.022, bend=0.018, at=(0.6, -0.6)),
    'C': dict(L=0.75, r0=0.10, Rb=0.52, Tb=0.08, flare=0.07, flare_h=0.12, taper=1.15, r_tip=0.014, bend=0.030, at=(2.3, 0.9)),
}


def fit_plane(x, y, R):
    """least-squares plane of the slab ceiling on the disc of radius R: (gx, gy, z at the centre)"""
    ang = np.linspace(0, 2 * math.pi, 24, endpoint=False)
    P = np.array([(R * math.cos(t), R * math.sin(t), slab_height(x + R * math.cos(t), y + R * math.sin(t))) for t in ang])
    A_ = np.c_[P[:, 0], P[:, 1], np.ones(len(P))]
    gx, gy, z0 = np.linalg.lstsq(A_, P[:, 2], rcond=None)[0]
    return float(gx), float(gy), float(z0)


for key, v in VARIANTS.items():
    v['gx'], v['gy'], v['z0'] = fit_plane(v['at'][0], v['at'][1], v['Rb'] * 0.8)
    g = math.hypot(v['gx'], v['gy'])
    v['tilt'] = math.degrees(math.atan(g))
    # the root ring is horizontal; on the downhill side the ceiling falls by rho_f*g, so the ring must hang lower than that or the collar is buried
    v['Tb'] = max(v['Tb'], 1.2 * (v['r0'] + v['flare']) * g + 0.05)
info = {}
for key, v in VARIANTS.items():
    name = 'TT_Form_Stalactite_' + key
    for o in list(bpy.data.objects):
        bpy.data.objects.remove(o, do_unlink=True)
    objs = [stalactite_object(name, v, lod, seed=ord(key) * 17, mat=mat) for lod in (0, 1, 2)]
    objs.append(collider_object(name, v, ord(key) * 17))
    tri0 = len(objs[0].data.polygons)
    export(objs, os.path.join(out, name + '.fbx'))
    info[name] = dict(tris=[len(o.data.polygons) for o in objs], L=v['L'], Rb=v['Rb'], Tb=v['Tb'])
    print('built', name, info[name]['tris'], flush=True)

for o in list(bpy.data.objects):
    bpy.data.objects.remove(o, do_unlink=True)
slab = slab_object('TT_FormTest_Slab', mat)
col = slab_collider('TT_FormTest_Slab')
export([slab, col], os.path.join(out, 'TT_FormTest_Slab.fbx'))
info['slab'] = dict(tris=[len(slab.data.polygons), len(col.data.polygons)])
hang = []
for key, v in VARIANTS.items():
    hang.append(dict(variant=key, x=v['at'][0], y=v['at'][1], z=v['z0'], tilt_deg=round(v['tilt'], 1), Tb=round(v['Tb'], 3),
                     gx=round(v['gx'], 4), gy=round(v['gy'], 4)))
info['hang'] = hang
write_mask(os.path.join(out, 'TT_Form_Mask.tif'))
json.dump(info, open(os.path.join(out, 'formtest.json'), 'w'), indent=1)
print('DONE', json.dumps(info), flush=True)

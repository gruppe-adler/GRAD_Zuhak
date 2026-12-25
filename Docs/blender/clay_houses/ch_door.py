"""Rough plank doors for the clay compounds: leaf A (narrow planks, brace, patch), leaf B (wide planks, three ledges), one pole frame.
  blender --factory-startup -b --python-exit-code 1 --python ch_door.py -- [render dir]
Leaf: hinge line = origin, leaf along +X, front (outside) +Y, as DirtWall_01_Door_Wood. Frame: origin = middle of the opening on the floor.
Every piece is a swept ring, so its atlas patch is a plain rectangle: the detail (checks, split ends, adze marks, wear) is a height field
drawn per patch. Uses only the scanned DirtWallLayer_Wood; UV set 1 metres / 0.8 with the grain along V, UV set 2 the atlas.
Out: Documents/Shashpul_clay_houses/build/ClayCompound_Door_*.fbx + _NMO.tif + _MASK.tif (R bleached, G damp and rotten, B hand-worn)"""
import bpy, math, os, sys
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); ADDON = os.path.abspath(os.path.join(HERE, '..', '..', '..'))
OUT = os.path.join(os.path.expanduser('~'), 'Documents', 'Shashpul_clay_houses', 'build'); RES = 2048
ARG = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []


def noise(rs, h, w, cy, cx):
    """smooth noise -1..1, cy x cx cells"""
    g = rs.uniform(-1, 1, (int(cy) + 3, int(cx) + 3)); y, x = np.linspace(0, cy, h), np.linspace(0, cx, w); iy, ix = y.astype(int), x.astype(int)
    fy, fx = y - iy, x - ix; fy, fx = (fy * fy * (3 - 2 * fy))[:, None], (fx * fx * (3 - 2 * fx))[None]
    return (g[iy][:, ix] * (1 - fx) + g[iy][:, ix + 1] * fx) * (1 - fy) + (g[iy + 1][:, ix] * (1 - fx) + g[iy + 1][:, ix + 1] * fx) * fy


class Model:
    def __init__(s, name, seed): s.name, s.rs, s.p = name, np.random.RandomState(seed), []

    def piece(s, a, b, wide, w, t, segs=8, bow=0.004, ragged=(0.0, 0.0), rnd=0.0, kind='plank'):
        """swept piece from a to b; wide = direction of its width; rnd 1 = round pole; ragged = how uneven the ends are (m)"""
        s.p.append(dict(a=np.array(a, float), b=np.array(b, float), wide=np.array(wide, float), w=w, t=t, segs=segs, bow=bow, ragged=ragged, rnd=rnd, kind=kind, seed=s.rs.randint(1 << 30)))

    def rings(s, q, lod):
        """ring points (segs+1, n, 3), perimeter positions (n+1)"""
        rs = np.random.RandomState(q['seed']); d = q['b'] - q['a']; L = np.linalg.norm(d); d = d / L; X = q['wide'] - d * (q['wide'] @ d); X /= np.linalg.norm(X); Y = np.cross(d, X)
        w, t = q['w'] / 2, q['t'] / 2; c = min(0.006, t * 0.5)
        if q['rnd']: k = {0: 10, 1: 7, 2: 5}[lod]; an = np.arange(k) * 2 * math.pi / k + 0.3; lob = rs.uniform(-.1, .1, 2); r = 1 + lob[0] * np.cos(2 * an) + lob[1] * np.cos(3 * an); sec = np.stack([np.cos(an) * w * r, np.sin(an) * t * r], 1)
        elif lod == 2: sec = np.array([[-w, -t], [w, -t], [w, t], [-w, t]])
        else: sec = np.array([[-w + c, -t], [w - c, -t], [w, -t + c], [w, t - c], [w - c, t], [-w + c, t], [-w, t - c], [-w, -t + c]])
        n = {0: q['segs'], 1: max(2, q['segs'] // 3), 2: 1}[lod]; T = np.linspace(0, 1, n + 1); ph = rs.uniform(0, 6.28, 4); P = np.zeros((n + 1, len(sec), 3)); f = lambda k, m: np.sin(m * T + ph[k]) - ((1 - T) * np.sin(ph[k]) + T * np.sin(m + ph[k]))
        widen = 1 + (0.035 * np.sin(5 * T + ph[2]) if lod < 2 else 0 * T); end = rs.uniform(-1, 1, (2, len(sec)))
        for i in range(n + 1):
            P[i] = q['a'] + d * L * T[i] + X * f(0, 4.4)[i] * q['bow'] + Y * f(1, 3.6)[i] * q['bow'] + sec[:, :1] * widen[i] * X + sec[:, 1:] * Y
        for e, i, sg in ((0, 0, 1), (1, n, -1)):              # uneven ends; same on front and back edge so that the end face stays flat enough
            P[i] += d * (sg * q['ragged'][e] * (0.5 + 0.5 * np.sin(sec[:, 0] / max(w, 1e-3) * 2.2 + ph[3 - e]) + 0.15 * end[e]))[:, None]
        per = np.concatenate([[0], np.cumsum(np.linalg.norm(np.roll(sec, -1, 0) - sec, axis=1))]); return P, per, L, T, sec

    def pack(s):
        """one rectangle per piece: width = its girth, height = its length, ends beside it"""
        R = []
        for i, q in enumerate(s.p): _, per, L, _, _ = s.rings(q, 0); R.append([i, per[-1], L + 2 * (q['t'] + 0.012) + 0.012])
        R.sort(key=lambda r: -r[2]); sc = 1.0
        for sc in np.arange(1400, 200, -12):                  # largest pixels per metre that fits, shelf packing
            x, y, hh, ok, pos = 6, 6, 0, True, {}
            for i, w, h in R:
                w_, h_ = int(w * sc) + 9, int(h * sc) + 9
                if x + w_ > RES: x, y, hh = 6, y + hh, 0
                if x + w_ > RES or y + h_ > RES: ok = False; break
                pos[i] = (x, y); x += w_; hh = max(hh, h_)
            if ok: break
        assert ok; s.sc, s.pos = float(sc), pos; print(s.name, 'atlas', sc, 'px/m,', len(R), 'pieces')

    def paint(s):
        H, A, M = np.zeros((RES, RES), np.float32), np.ones((RES, RES), np.float32), np.zeros((RES, RES, 3), np.float32); own = np.zeros((RES, RES), bool)
        for i, q in enumerate(s.p):
            _, per, L, _, _ = s.rings(q, 0); rs = np.random.RandomState(q['seed'] ^ 77); x, y = s.pos[i]; w, h = int(per[-1] * s.sc) + 1, int(L * s.sc) + 1; g = per[-1]
            v, u = np.mgrid[0:h, 0:w]; vm, um = v / s.sc, u / s.sc; e = np.minimum(vm, L - vm)
            wob = noise(rs, h, w, L * 5 + 1, 3) * 0.005
            hh = 0.0005 * noise(rs, h, w, L * 7 + 1, g * 130) + 0.00025 * noise(rs, h, w, L * 26 + 1, g * 420) + 0.0011 * noise(rs, h, w, L * 9 + 1, g * 14) # fibres and hand-hewn facets
            ao = np.ones((h, w), np.float32)
            for _ in range(int(3 + g * L * 34)):               # drying checks: long, along the grain, most of them from the ends
                cu, ln = rs.uniform(0, g), rs.uniform(0.05, 0.42) * min(1, L); cv = rs.choice([0, L]) if rs.rand() < 0.55 else rs.uniform(0, L); wd = rs.uniform(0.0006, 0.0020)
                k = np.clip(1 - np.abs(vm - cv) / ln, 0, 1) ** 0.6; c = np.exp(-((um - cu - wob) / (wd * (0.35 + k))) ** 2) * k; hh -= 0.0032 * c; ao = np.minimum(ao, 1 - 0.75 * c)
            for _ in range(rs.poisson(1.4 * L)):               # knots
                cu, cv, r = rs.uniform(0, g), rs.uniform(0.05, L - 0.05), rs.uniform(0.006, 0.014); rr = np.hypot(um - cu, (vm - cv) * 0.75) / r; hh += 0.0009 * np.exp(-(rr - 1.1) ** 2 * 5) - 0.0010 * np.exp(-rr ** 2 * 3); ao = np.minimum(ao, 1 - 0.35 * np.exp(-rr ** 2 * 2))
            for _ in range(int(2 + 5 * g * L)):                # chipped edges and dents
                cu, cv, a_, b_ = rs.choice(per[1:-1]) if rs.rand() < 0.7 else rs.uniform(0, g), rs.uniform(0, L), rs.uniform(0.004, 0.011), rs.uniform(0.012, 0.05); hh -= 0.0022 * np.exp(-((um - cu) / a_) ** 2 - ((vm - cv) / b_) ** 4)
            za, zb = q['a'][2], q['b'][2]; z = za + (zb - za) * vm / L; n1, n2 = noise(rs, h, w, L * 4 + 1, g * 9), noise(rs, h, w, L * 14 + 1, g * 45)
            hh -= 0.0016 * np.clip(1 - e / 0.05, 0, 1) * (0.5 + 0.5 * n2)
            bl = np.clip(0.42 + 0.30 * n1 + 0.22 * n2 + rs.uniform(-.22, .22) + 0.2 * np.clip((z - 0.5) / 1.4, 0, 1), 0, 1); wet = np.clip((0.34 + 0.13 * n1 + 0.06 * n2 - z) / 0.24, 0, 1)
            hand = np.exp(-((z - 1.12) / 0.17) ** 2) * (1.0 if q['kind'] in ('latch', 'edge') else 0.0) * np.clip(0.8 + 0.4 * n2, 0, 1)
            hh -= 0.0012 * wet * (0.5 + 0.5 * n2); ao = ao * (1 - 0.18 * wet)
            H[y:y + h, x:x + w] = hh; A[y:y + h, x:x + w] = ao; M[y:y + h, x:x + w] = np.stack([bl * (1 - wet), wet * 0.9, hand], 2); own[y:y + h, x:x + w] = True
            ce = int((q['t'] + 0.006) * s.sc); y2 = y + h + 3            # the two sawn ends: rings and a radial check
            for k in range(2):
                hz = int((q['t'] + 0.004) * s.sc) + 1; wz = min(w, int(q['w'] * s.sc) + 1); yy, xx = np.mgrid[0:hz, 0:wz] / s.sc; y3 = y2 + k * (hz + 3)
                if y3 + hz >= RES: continue
                r = np.hypot(xx - q['w'] * rs.uniform(.2, .8), yy + rs.uniform(0, .02)); H[y3:y3 + hz, x:x + wz] = 0.0005 * np.sin(r * 1500) + 0.0008 * noise(rs, hz, wz, 5, 12); A[y3:y3 + hz, x:x + wz] = 0.8; M[y3:y3 + hz, x:x + wz] = (0.25, 0.45 if q['a'][2] < 0.2 and k == 0 else 0.1, 0); own[y3:y3 + hz, x:x + wz] = True
        for _ in range(4):                                     # bleed over the gaps
            for ax, sh in ((0, 1), (0, -1), (1, 1), (1, -1)):
                o2 = np.roll(own, sh, ax) & ~own
                for a in (H, A, M): a[o2] = np.roll(a, sh, ax)[o2]
                own |= o2
        gy, gx = np.gradient(H * s.sc); k = 1.0; nx, ny = -gx * k, -gy * k; q_ = np.sqrt(nx * nx + ny * ny + 1); nx, ny = nx / q_, ny / q_   # rows run up: v up
        nmo = np.stack([0.5 + 0.5 * nx, 0.5 - 0.5 * ny, np.zeros_like(nx), A], 2); print(s.name, 'tilt mean', round(float(np.degrees(np.arccos(1 / q_))[own].mean()), 1))
        return nmo, M

    def mesh(s, lod, mat):
        V, F, U, W = [], [], [], []
        for i, q in enumerate(s.p):
            if lod == 2 and q['kind'] == 'peg': continue
            P, per, L, T, sec = s.rings(q, lod); _, per0, _, _, _ = s.rings(q, 0); per = per * per0[-1] / per[-1]; n = len(sec); base = len(V); V += [p for r in P for p in r]; x, y = s.pos[i]; rs = np.random.RandomState(q['seed'] ^ 5); o = rs.uniform(0, 5, 2)
            at = lambda u, v: ((x + u * s.sc + 0.5) / RES, (y + v * s.sc + 0.5) / RES); wd = lambda u, v: ((u + o[0]) / 0.8, (v + o[1]) / 0.8)
            for j in range(len(P) - 1):
                for k in range(n):
                    a, b, c, d = (j, k), (j, k + 1), (j + 1, k + 1), (j + 1, k)
                    for tri in ((a, b, c), (a, c, d)):
                        F.append([base + J * n + K % n for J, K in tri]); uv = [(per[K], T[J] * L) for J, K in tri]; U.append([wd(*u) for u in uv]); W.append([at(*u) for u in uv])
            h = int(L * s.sc) + 1; hz = int((q['t'] + 0.004) * s.sc) + 1
            for e, J in ((0, 0), (1, len(P) - 1)):
                loc = sec + [q['w'] / 2, q['t'] / 2 + 0.002]; oy = (h + 3 + e * (hz + 3)) / s.sc
                for k in range(1, n - 1):
                    I = (0, k + 1, k) if e == 0 else (0, k, k + 1); F.append([base + J * n + z for z in I]); U.append([wd(loc[z][0], loc[z][1]) for z in I]); W.append([at(loc[z][0], oy + loc[z][1]) for z in I])
        nm = '%s_LOD%d' % (s.name, lod); me = bpy.data.meshes.new(nm); me.from_pydata([tuple(v) for v in V], [], F); me.materials.append(mat)
        for l, a in (('Float2', U), ('Atlas', W)): u = me.uv_layers.new(name=l); u.data.foreach_set('uv', np.array(a, np.float32).ravel())
        me.shade_smooth(); me.set_sharp_from_angle(angle=math.radians(50)); ob = bpy.data.objects.new(nm, me); bpy.context.scene.collection.objects.link(ob); return ob

    def finish(s, boxes):
        s.pack(); nmo, M = s.paint(); save(nmo, os.path.join(OUT, s.name + '_NMO.tif'), True); save(M, os.path.join(OUT, s.name + '_MASK.tif'), False)
        mat = bpy.data.materials.get(s.name) or bpy.data.materials.new(s.name); obs = [s.mesh(l, mat) for l in range(3)]; cm = bpy.data.materials.get('col') or bpy.data.materials.new('col')
        for i, (lo, hi) in enumerate(boxes):
            v = [(x, y, z) for x in (lo[0], hi[0]) for y in (lo[1], hi[1]) for z in (lo[2], hi[2])]; f = [(0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3)]
            me = bpy.data.meshes.new('c'); me.from_pydata(v, [], [t for a, b, c, d in f for t in ((a, b, c), (a, c, d))]); me.materials.append(cm); o = bpy.data.objects.new('UBX_%s_%02d' % (s.name, i), me); bpy.context.scene.collection.objects.link(o); obs.append(o)
        for o in bpy.context.scene.objects: o.select_set(o in obs)
        bpy.context.view_layer.objects.active = obs[0]
        bpy.ops.export_scene.fbx(filepath=os.path.join(OUT, s.name + '.fbx'), use_selection=True, object_types={'MESH'}, mesh_smooth_type='EDGE', add_leaf_bones=False, bake_anim=False, path_mode='AUTO')
        print('DOOR', s.name, 'tris', [len(o.data.polygons) for o in obs[:3]], 'boxes', len(boxes), 'size', [round(float(x), 3) for x in obs[0].dimensions]); return obs


def save(arr, path, alpha):
    h, w = arr.shape[:2]; q = np.ones((h, w, 4), np.float32); q[..., :arr.shape[2]] = np.round(np.clip(arr, 0, 1) * 255) / 255; sc = bpy.context.scene
    im = bpy.data.images.new('s', w, h, alpha=alpha); im.colorspace_settings.name = 'Non-Color'
    if alpha: im.alpha_mode = 'CHANNEL_PACKED'
    im.pixels.foreach_set(q.ravel()); sc.view_settings.view_transform = 'Standard'; s = sc.render.image_settings; s.file_format = 'TIFF'; s.color_mode = 'RGBA' if alpha else 'RGB'; s.color_depth = '8'; s.tiff_codec = 'LZW'; im.save_render(path, scene=sc); bpy.data.images.remove(im)


bpy.ops.wm.read_factory_settings(use_empty=True); os.makedirs(OUT, exist_ok=True)
W, TOP, X, Z = 0.945, 2.015, (1, 0, 0), (0, 0, 1)          # leaf: 1.5 cm play in the 0.96 m frame


def leaf(name, seed, widths, ledges, brace, patch):
    m = Model(name, seed); rs = m.rs; x = 0.030; k = (W - 0.030) / sum(widths); D = 0.030
    m.piece((0.012, 0, -0.012), (0.012, 0, TOP + 0.025), X, 0.050, 0.050, segs=8, bow=0.002, rnd=1)      # the post it turns on
    for i, w in enumerate(widths):
        w *= k; lean = rs.uniform(-.002, .002); last = i == len(widths) - 1; lap = -0.0045 if i % 2 else 0.0045; y0, y1 = lap + rs.uniform(-.001, .001, 2); wl = w + (0.012 if not last and i else 0.006)      # planks lap over each other: no sun through the joints
        m.piece((x + w / 2 + lean, y0, 0.018 + rs.uniform(0, .012)), (x + w / 2 - lean, y1, TOP - rs.uniform(0, .012)), X, wl, D * rs.uniform(.85, 1.05), segs=10, bow=0.0022, ragged=(rs.uniform(.008, .03), rs.uniform(.002, .012)), kind='edge' if last else 'plank'); x += w
    for z, h in ledges: m.piece((0.0, -0.030, z + rs.uniform(-.012, .012)), (W - rs.uniform(.03, .07), -0.030, z + rs.uniform(-.012, .012)), Z, h, 0.030, segs=6, bow=0.004, ragged=(0, .012))
    if brace: (za, zb) = brace; m.piece((0.07, -0.031, za), (W - 0.09, -0.031, zb), Z, 0.085, 0.028, segs=6, bow=0.004)
    if patch: px, pz, pw, ph = patch; m.piece((px, 0.026, pz), (px + 0.02, 0.027, pz + ph), X, pw, 0.020, segs=4, bow=0.003, ragged=(.01, .015))
    m.piece((W - 0.26, 0.034, 1.115), (W - 0.03, 0.034, 1.125), Z, 0.045, 0.026, segs=4, bow=0.002, kind='latch')              # wooden slide bolt outside
    for px in (W - 0.215, W - 0.105): m.piece((px, 0.036, 1.055), (px + 0.004, 0.036, 1.185), X, 0.032, 0.044, segs=2, bow=0, kind='latch')
    m.piece((W - 0.10, -0.045, 0.99), (W - 0.095, -0.045, 1.24), X, 0.034, 0.040, segs=5, bow=0.004, rnd=1, kind='latch')      # a stick as handle inside
    for z, h in ledges:                                         # wooden pegs instead of nails
        for f in np.linspace(0.09, 0.92, len(widths)): m.piece((W * f + rs.uniform(-.01, .01), -0.052, z + rs.uniform(-.012, .012)), (W * f, 0.022, z), X, 0.015, 0.015, segs=1, bow=0, rnd=1, kind='peg')
    return m, m.finish([((0, -0.045, 0.015), (W, 0.02, TOP))])


A = leaf('ClayCompound_Door_A', 31, [1, 1.25, .85, 1.1, .95, 1.2], [(0.27, .10), (1.72, .095)], (0.36, 1.62), (0.52, 0.16, 0.17, 0.44))
B = leaf('ClayCompound_Door_B', 77, [1.3, .9, 1.5, 1.15], [(0.22, .11), (1.02, .09), (1.80, .10)], None, None)
f = Model('ClayCompound_DoorFrame', 12)
for s in (-1, 1): f.piece((s * 0.533, 0, -0.12), (s * 0.535, 0, 2.12), X, 0.105, 0.125, segs=9, bow=0.003, rnd=0, kind='edge')
f.piece((-0.72, 0.0, 2.085), (0.70, 0.0, 2.095), Z, 0.10, 0.15, segs=7, bow=0.005, ragged=(.02, .02)); f.piece((-0.60, 0, 0.0), (0.60, 0, -0.004), Z, 0.032, 0.15, segs=5, bow=0.002)
f.piece((-0.482, -0.052, 0.02), (-0.482, -0.052, 2.03), X, 0.012, 0.02, segs=2, bow=0); f.piece((0.4685, -0.062, 0.016), (0.4685, -0.062, 2.04), X, 0.035, 0.028, segs=6, bow=0.002)   # stop strip
f.piece((-0.482, -0.064, 2.012), (0.482, -0.064, 2.016), Z, 0.085, 0.028, segs=6, bow=0.003); f.piece((-0.482, -0.064, 0.026), (0.482, -0.064, 0.022), Z, 0.062, 0.028, segs=5, bow=0.002)      # and along the head and the sill, or the sun draws a line on the wall behind
C = f, f.finish([((-0.585, -0.062, -0.1), (-0.48, 0.062, 2.12)), ((0.48, -0.062, -0.1), (0.585, 0.062, 2.12)), ((-0.6, -0.075, 2.04), (0.6, 0.075, 2.14))])

if ARG:                                                        # ---- pictures with the shipped layers
    sys.path.insert(0, HERE); from ch_layers import DOOR_LAYERS
    sc = bpy.context.scene; sc.render.engine = 'CYCLES'; sc.cycles.samples = 24; sc.cycles.use_denoising = True; sc.render.resolution_x, sc.render.resolution_y = 900, 1100; sc.view_settings.view_transform = 'AgX'
    sc.render.image_settings.file_format = 'PNG'; sc.render.image_settings.color_mode = 'RGB'
    for m, obs in (A, B, C):
        mt = obs[0].data.materials[0]; mt.use_nodes = True; nt = mt.node_tree; nt.nodes.clear(); N = nt.nodes.new; Lk = nt.links.new; bs = N('ShaderNodeBsdfPrincipled'); Lk(bs.outputs[0], N('ShaderNodeOutputMaterial').inputs[0]); bs.inputs['Roughness'].default_value = .85

        def tex(p, cs, uv, t=1.0):
            x = N('ShaderNodeTexImage'); x.image = bpy.data.images.load(p, check_existing=True); x.image.colorspace_settings.name = cs; x.image.alpha_mode = 'CHANNEL_PACKED'; u = N('ShaderNodeUVMap'); u.uv_map = uv; mp = N('ShaderNodeMapping'); mp.inputs['Scale'].default_value = (t, t, 1); Lk(u.outputs[0], mp.inputs[0]); Lk(mp.outputs[0], x.inputs[0]); return x

        def nrm(t, uv, k):                                     # DirectX green
            c = N('ShaderNodeRGBCurve'); c.mapping.curves[1].points[0].location = (0, 1); c.mapping.curves[1].points[1].location = (1, 0); c.mapping.curves[2].points[0].location = (0, 1); Lk(t.outputs[0], c.inputs[1]); n = N('ShaderNodeNormalMap'); n.uv_map = uv; n.inputs[0].default_value = k; Lk(c.outputs[0], n.inputs[1]); return n
        g = tex(os.path.join(OUT, m.name + '_NMO.tif'), 'Non-Color', 'Atlas'); mk = N('ShaderNodeSeparateColor'); Lk(tex(os.path.join(OUT, m.name + '_MASK.tif'), 'Non-Color', 'Atlas').outputs[0], mk.inputs[0]); cur = None
        for i, ly in enumerate(DOOR_LAYERS):
            x = N('ShaderNodeMix'); x.data_type = 'RGBA'; x.blend_type = 'MULTIPLY'; x.inputs[0].default_value = 1; Lk(tex(os.path.join(ADDON, ly['tif'] + '_BCR.tif'), 'sRGB', 'Float2', ly['tile']).outputs[0], x.inputs[6]); x.inputs[7].default_value = (*ly['color'], 1); o = x.outputs[2]
            if cur: y = N('ShaderNodeMix'); y.data_type = 'RGBA'; Lk(mk.outputs[i - 1], y.inputs[0]); Lk(cur, y.inputs[6]); Lk(o, y.inputs[7]); o = y.outputs[2]
            cur = o
        ao = N('ShaderNodeMix'); ao.data_type = 'RGBA'; ao.blend_type = 'MULTIPLY'; ao.inputs[0].default_value = .8; Lk(cur, ao.inputs[6]); Lk(g.outputs[1], ao.inputs[7]); Lk(ao.outputs[2], bs.inputs['Base Color'])
        n1, n2 = nrm(tex(os.path.join(ADDON, DOOR_LAYERS[0]['tif'] + '_NMO.tif'), 'Non-Color', 'Float2'), 'Float2', .8), nrm(g, 'Atlas', 1); ad = N('ShaderNodeVectorMath'); Lk(n1.outputs[0], ad.inputs[0]); Lk(n2.outputs[0], ad.inputs[1]); nn = N('ShaderNodeVectorMath'); nn.operation = 'NORMALIZE'; Lk(ad.outputs[0], nn.inputs[0]); Lk(nn.outputs[0], bs.inputs['Normal'])
    for o in sc.objects: o.hide_render = not o.name.endswith('LOD0')
    wd = bpy.data.worlds.new('w'); sc.world = wd; wd.use_nodes = True; bg = next(n for n in wd.node_tree.nodes if n.type == 'BACKGROUND'); bg.inputs[0].default_value = (.62, .72, .85, 1); bg.inputs[1].default_value = .55
    sun = bpy.data.objects.new('s', bpy.data.lights.new('s', 'SUN')); sun.data.energy = 3.2; sun.data.angle = .01; sun.rotation_euler = (math.radians(50), 0, math.radians(150)); sc.collection.objects.link(sun); cam = bpy.data.objects.new('c', bpy.data.cameras.new('c')); cam.data.lens = 35; cam.data.clip_start = .01; sc.collection.objects.link(cam); sc.camera = cam
    pl = bpy.data.meshes.new('g'); pl.from_pydata([(-9, -9, -.02), (9, -9, -.02), (9, 9, -.02), (-9, 9, -.02)], [], [(0, 1, 2, 3)]); sc.collection.objects.link(bpy.data.objects.new('g', pl))
    from mathutils import Vector
    fr = C[1][0]; inst = {}
    for i, (m, obs) in enumerate((A, B)): obs[0].location = (i * 1.7 - 0.4725, 0, 0.0); fr2 = fr if i == 0 else bpy.data.objects.new('f2', fr.data); fr2.location = (i * 1.7, 0, 0); (i and sc.collection.objects.link(fr2))
    for nm, eye, at in (('front', (.85, 3.6, 1.35), (.85, 0, 1.05)), ('back', (.85, -3.6, 1.5), (.85, 0, 1.05)), ('close', (.75, .42, 1.25), (.28, 0, 1.1)), ('foot', (.35, .55, .45), (.12, 0, .2)), ('closeback', (1.25, -.5, 1.2), (1.5, 0, 1.05))):
        cam.location = eye; cam.rotation_euler = (Vector(at) - Vector(eye)).to_track_quat('-Z', 'Y').to_euler(); sun.rotation_euler[2] = math.radians(150 if eye[1] > 0 else -30); sc.render.filepath = os.path.join(ARG[0], 'door_%s.png' % nm); bpy.ops.render.render(write_still=True)

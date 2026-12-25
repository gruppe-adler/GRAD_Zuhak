"""Pictures of the ready-made compounds from the built models on a slope made for them (plain colours), and a walk over every stair and roof edge.
  blender --factory-startup -b --python-exit-code 1 --python th_compounds_view.py -- 1,2 [over,low]"""
import bpy, math, os, sys
import numpy as np
from mathutils import Vector, Matrix
os.environ['CH_SET'] = 'terrace'; sys.dont_write_bytecode = True; sys.stdout.reconfigure(line_buffering=True); HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import th_compounds as C
from th_layout import HOUSES, EXTRA
A = sys.argv[sys.argv.index('--') + 1:]; SHOTS = A[1].split(',') if len(A) > 1 else ['over', 'low']; S = os.path.join(os.path.expanduser('~'), 'Documents', 'Shashpul_terrace_houses'); R, T = C.R, C.T
bpy.ops.wm.read_factory_settings(use_empty=True); sc = bpy.context.scene; ME, MATS = {}, {}


def mat(n, c):
    if n not in MATS: m = bpy.data.materials.new(n); m.use_nodes = True; b = next(q for q in m.node_tree.nodes if q.type == 'BSDF_PRINCIPLED'); b.inputs['Base Color'].default_value = (*c, 1); b.inputs['Roughness'].default_value = 0.95; MATS[n] = m
    return MATS[n]


def model(k):
    if k in ME: return ME[k]
    n = 'TerraceHouse_' + k; bpy.ops.import_scene.fbx(filepath=os.path.join(S, 'build', n, n + ('_engine' if k in HOUSES else '') + '.fbx')); q = next(o for o in bpy.data.objects if o.name.startswith(n + '_LOD1')); me = q.data; me.transform(q.matrix_world); tint = (EXTRA.get(k) or HOUSES.get(k))['tint']
    for i, m in enumerate(me.materials): me.materials[i] = mat('wood', (.17, .12, .08)) if m and ('Wood' in m.name or 'Mat' in m.name) else mat('slab', (.30, .27, .23)) if m and 'Slab' in m.name else mat('clay' + k, tuple(a * b for a, b in zip((.42, .31, .205), tint)))
    ME[k] = me
    [bpy.data.objects.remove(o) for o in list(bpy.data.objects)]; return me


IDS = [int(a) for a in A[0].split(',')]
for k in {k for m in IDS for k, *_ in C.solve(C.COMPOUNDS[m][2], C.COMPOUNDS[m][1])[0]}: [model(q) for q in ([k[0] + '_Closed', 'Base_' + k[0]] if k.split('_')[0] in C.W else [k])]      # all models before anything is placed
for m in IDS:
    name, seed, groups = C.COMPOUNDS[m]; out, err, info = C.solve(groups, seed); assert not err, err; obs = []
    for k, x, z, y, a in out:
        for kk in ([k[0] + '_Closed', 'Base_' + k[0]] if k.split('_')[0] in C.W else [k]):
            o = bpy.data.objects.new(kk, model(kk)); o.matrix_world = Matrix.Translation((x, y, z)) @ Matrix.Rotation(-math.radians(a), 4, 'Z'); sc.collection.objects.link(o); obs.append(o)
    # the slope: level before and beside each row, 28 degrees between; under a house it stays below the stable floor
    P = [((gx, gy, gz), math.radians(ga), t) for (gx, gz, gy, ga, _), t in zip(groups, info)]
    def ground(X, Y):
        best = None
        for (gx, gy, gz), a, t in P:
            u, v = (X - gx) * math.cos(a) - (Y - gy) * math.sin(a), (X - gx) * math.sin(a) + (Y - gy) * math.cos(a); x0, x1 = min(q[2] for q in t), max(q[3] for q in t); d = max(x0 - u, u - x1, 0)
            pts = []
            for i, (z, y, a0, a1) in enumerate(t):
                y0 = t[i - 1][1] + T if i else y - 9
                pts += [(y0, z), (y, z)]
                if not (i + 1 < len(t) and t[i + 1][1] > y + T + 1): pts += [(y + T, z + R)]
                else: pts += [(y + T, z + R)]
            h = float(np.interp(v, *zip(*sorted(pts)))) + (max(0, v - t[-1][1] - T) * 0.45 if v > t[-1][1] + T else 0) + (min(0, v - pts[0][0]) * 0.28); w = 1 / (d + 0.6) ** 2
            inside = any(a0 - .1 < u < a1 + .1 and y - .1 < v < y + T + .1 for z, y, a0, a1 in t); low = min([z - 0.9 for z, y, a0, a1 in t if a0 - .1 < u < a1 + .1 and y - .05 < v < y + T + .05] or [99])
            q = (w, h + gz, low + gz); best = (best or []) + [q]
        h = sum(w * h for w, h, _ in best) / sum(w for w, *_ in best); return min(h - 0.03, min(l for *_, l in best))
    xs = [p[0] for o in obs for p in [(o.matrix_world @ Vector(c)) for c in o.bound_box]]; ys = [p[1] for o in obs for p in [(o.matrix_world @ Vector(c)) for c in o.bound_box]]; X0, X1, Y0, Y1 = min(xs), max(xs), min(ys), max(ys)
    gxs, gys = np.arange(X0 - 34, X1 + 34, 0.5), np.arange(Y0 - 30, Y1 + 24, 0.5); vs = [(x, y, ground(x, y)) for y in gys for x in gxs]; nx = len(gxs); g = bpy.data.meshes.new('g'); g.from_pydata(vs, [], [(j * nx + i, j * nx + i + 1, (j + 1) * nx + i + 1, (j + 1) * nx + i) for j in range(len(gys) - 1) for i in range(nx - 1)]); g.materials.append(mat('ground', (.30, .235, .165))); go = bpy.data.objects.new('g', g); sc.collection.objects.link(go); obs.append(go)
    sc.render.engine = 'CYCLES'; sc.cycles.samples = 24; sc.cycles.use_denoising = True; sc.render.resolution_x, sc.render.resolution_y = 1280, 760; sc.view_settings.view_transform = 'AgX'
    p = bpy.context.preferences.addons['cycles'].preferences; p.compute_device_type = 'HIP'; p.get_devices(); [setattr(d, 'use', d.type == 'HIP') for d in p.devices]; sc.cycles.device = 'GPU'
    if not sc.world:
        w = bpy.data.worlds.new('w'); sc.world = w; w.use_nodes = True; b = next(q for q in w.node_tree.nodes if q.type == 'BACKGROUND'); b.inputs[0].default_value = (.5, .62, .85, 1); b.inputs[1].default_value = 0.55
        s = bpy.data.objects.new('s', bpy.data.lights.new('s', 'SUN')); sc.collection.objects.link(s); s.data.energy = 4; s.rotation_euler = Vector((0.55, 0.62, -0.62)).to_track_quat('-Z', 'Y').to_euler()
    bpy.context.view_layer.update(); dg = bpy.context.evaluated_depsgraph_get(); top = lambda x, y, z: sc.ray_cast(dg, Vector((x, y, z)), Vector((0, 0, -1)))
    # walk: up the middle of every stair, then on to what it leads to; the biggest step and the deepest hole
    bad = 0
    for k, x, z, y, a in out:
        path = C.WALK.get(k)
        if not path: continue
        c, s_ = math.cos(math.radians(a)), math.sin(math.radians(a)); last, big, where = None, 0, None
        for (u0, v0), (u1, v1) in zip(path, path[1:]):
            n = max(2, int(math.hypot(u1 - u0, v1 - v0) / 0.1))
            for i in range(n):
                u, v = u0 + (u1 - u0) * i / n, v0 + (v1 - v0) * i / n; X, Y = x + u * c + v * s_, y - u * s_ + v * c; h = top(X, Y, (z + 1.2 if last is None else last + 1.2))
                f = h[1].z if h[0] else -99
                if last is not None and abs(f - last) > big: big = abs(f - last); where = (round(u, 1), round(v, 1), round(last - z, 2), round(f - z, 2), h[4].name if h[0] else None)
                last = f
        if big > 0.45: bad += 1; print('  STEP', m, k, 'at', (x, z, y), '%.2f m' % big, where)
        if abs(last - z - R) > 0.35: bad += 1; print('  END', m, k, 'at', (x, z, y), 'ends %.2f m off' % (last - z - R))
    print('COMPOUND', m, name, len(out), 'pieces', '%.0f x %.0f m' % (X1 - X0, Y1 - Y0), 'walk problems', bad)
    zt = max(o.matrix_world.translation.z for o in obs) + 3; L = max(X1 - X0, 26); mid = Vector(((X0 + X1) / 2, (Y0 + Y1) / 2 - 1, zt * 0.42))
    for nm, e, f in (('over', Vector((X0 - L * 0.28, Y0 - L * 0.62, zt + L * 0.16)), 56), ('low', Vector((X1 - L * 0.12, Y0 - L * 0.40, 1.75)), 78)):
        if nm not in SHOTS: continue
        if nm == 'low': e.z = ground(e.x, e.y) + 1.75
        cam = bpy.data.objects.new('c', bpy.data.cameras.new('c')); sc.collection.objects.link(cam); cam.location = e; cam.rotation_euler = (mid - e).to_track_quat('-Z', 'Y').to_euler(); cam.data.angle = math.radians(f); sc.camera = cam; sc.render.filepath = os.path.join(S, 'pics', 'K%d_%s_v1.png' % (m, nm)); bpy.ops.render.render(write_still=True)
    for o in obs: bpy.data.objects.remove(o)

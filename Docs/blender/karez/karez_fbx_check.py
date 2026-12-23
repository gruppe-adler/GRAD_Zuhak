"""Ray check of EXPORTED karez FBX (karez_check.py rebuilds the geometry instead): from eye points inside, counts rays that escape
(holes), first hits on a back face (folded or inside-out) and first hits on TT_Ground (terrain material: takes sky light = glows).
blender --factory-startup -b --python-exit-code 1 --python Docs/blender/karez/karez_fbx_check.py -- <a.fbx> [b.fbx ...]"""
import bpy, collections, math, os, random, sys
from mathutils import Vector
from mathutils.bvhtree import BVHTree
total = 0
for f in sys.argv[sys.argv.index('--') + 1:]:
    for o in list(bpy.data.objects):
        bpy.data.objects.remove(o)
    bpy.ops.import_scene.fbx(filepath=f)
    bpy.context.view_layer.update()
    random.seed(5)
    n = os.path.basename(f)[:-4]
    em = {o.name.split('.')[0]: o.matrix_world.translation.copy() for o in bpy.data.objects if o.type == 'EMPTY'}
    tan = {}
    op, eyes, up = [], [], None
    if n.startswith('K_Curve'):
        s = 1 if em['2'].x > 0 else -1
        a = math.radians(30)
        op = [(em['1'], Vector((0, -1, 0))), (em['2'], Vector((s * math.sin(a), math.cos(a), 0)))]
        eyes = [Vector((s * 7.64 * (1 - math.cos(t)), 7.64 * math.sin(t), h)) for t in (0.07, 0.15, 0.26, 0.37, 0.45) for h in (0.25, 0.8, 1.2)]
    elif n == 'K_Outlet':
        op = [(em['1'], Vector((0, 1, 0))), (Vector((0, -0.05, 0.8)), Vector((0, -1, 0)))]
        eyes = [Vector((0, y, h)) for y in (0.5, 1, 2, 3, 4, 5.5, 7, 8.5, 10) for h in (0.35, 0.8, 1.2)]
    elif n.startswith('Karez_'):
        hs = {'Karez_ShaftSeg_2': (0, 2), 'Karez_ShaftSeg_4': (0, 4), 'Karez_ShaftCollar': (-3.3, 0.0), 'Karez_ShaftCollar_25': (-2.5, 0.0), 'Karez_ShaftCollar_17': (-1.7, 0.0)}[n]
        op = [(Vector((0, 0, hs[0])), Vector((0, 0, -1))), (Vector((0, 0, hs[1])), Vector((0, 0, 1)))]
        eyes = [Vector((0, 0, hs[0] + (hs[1] - hs[0]) * t)) for t in (0.05, 0.25, 0.5, 0.75, 0.95)]
    else:
        L = em['2'].y
        op = [(em['1'], Vector((0, -1, 0))), (em['2'], Vector((0, 1, 0)))]
        eyes = [Vector((0, L * t, h)) for t in (0.12, 0.25, 0.4, 0.5, 0.6, 0.75, 0.88) for h in (0.25, 0.8, 1.2)]
        if '3' in em:
            s = 1 if em['3'].x > 0 else -1
            op.append((em['3'], Vector((s, 0, 0))))
            eyes += [Vector((s * x, em['3'].y, h)) for x in (0.8, 1.2, 1.6, 2.0) for h in (0.3, 0.8, 1.1)]
        if n == 'K_Shaft':
            op.append((Vector((0, 2, 2.5)), Vector((0, 0, 1))))
            eyes += [Vector((0, 2, h)) for h in (1.6, 2.0, 2.4)]
    for o in [o for o in bpy.data.objects if o.type == 'MESH' and ('LOD0' in o.name or o.name.startswith('UTM'))]:
        me = o.data
        vs = [o.matrix_world @ v.co for v in me.vertices]
        ps = [p for p in me.polygons if not me.materials[p.material_index].name.startswith('TT_Water')]
        t = BVHTree.FromPolygons(vs, [list(p.vertices) for p in ps])
        holes, back, ground, rays = [], collections.Counter(), collections.Counter(), 0
        for e in eyes:
            for _ in range(1000):
                d = Vector((random.gauss(0, 1), random.gauss(0, 1), random.gauss(0, 1))).normalized()
                rays += 1
                loc, nor, i, _x = t.ray_cast(e, d, 30)
                if loc is None:
                    ok = False
                    for pt, ax in op:
                        k = d.dot(ax)
                        if k > 1e-4 and (pt - e).dot(ax) > 0:
                            q = e + d * ((pt - e).dot(ax) / k) - pt
                            if (abs(ax.z) > 0.5 and math.hypot(q.x, q.y) < 0.75) or (abs(ax.z) < 0.5 and abs(q.dot(Vector((ax.y, -ax.x, 0)))) < 0.85 and abs(q.z) < 1.1):
                                ok = True
                    if not ok:
                        holes.append((tuple(round(c, 2) for c in e), tuple(round(c, 2) for c in d)))
                else:
                    if nor.dot(d) > 0:
                        back[i] += 1
                    if me.materials[ps[i].material_index].name.startswith('TT_Ground'):
                        ground[i] += 1
        bad = len(holes) + sum(back.values()) + (sum(ground.values()) if 'LOD0' in o.name else 0)
        total += bad
        print('CHECK %s: %d rays, holes %d, back-face hits %d (%d faces), TT_Ground seen %d' % (o.name, rays, len(holes), sum(back.values()), len(back), sum(ground.values())), holes[:2])
        for i, c in (back if back else ground).most_common(4):
            print('   ', c, 'at', tuple(round(x, 2) for x in o.matrix_world @ ps[i].center), 'cm2', round(ps[i].area * 1e4, 1))
print('CHECK problems', total)

"""Ray check of karez pieces from inside the gallery: rays that leave the model (holes; except out of the two openings) and
rays that first hit a back face (inside-out or a sliver of outer skin). Also: walk clearance for a crouching player.
blender --factory-startup -b --python-exit-code 1 --python Docs/blender/karez/karez_check.py"""
import bpy, math, os, random
from mathutils import Vector
from mathutils.bvhtree import BVHTree

HERE = os.path.dirname(os.path.abspath(__file__))
KZ_NORUN = True
exec(compile(open(os.path.join(HERE, 'karez_build.py'), encoding='utf-8').read(), 'karez_build.py', 'exec'))

random.seed(7)
bad_total = 0
for make in k_set():
    piece = make()
    path = list(piece.path)
    var = list(piece.var)
    sockets = [(s[0].copy(), s[1].copy()) for s in piece.sockets]
    objs = k_finish(piece)
    lod = objs[0]
    me = lod.data
    verts = [v.co.copy() for v in me.vertices]
    polys = [list(p.vertices) for p in me.polygons if me.materials[p.material_index].name not in ('TT_WaterSurface', 'TT_WaterFlow')]
    tree = BVHTree.FromPolygons(verts, polys)
    dist = arc_lengths(path)
    holes = back = rays = 0
    tight = 0
    for i, (pos, tan) in enumerate(path):
        if dist[i] < 0.3 or dist[i] > dist[-1] - 0.3:
            continue
        p0, right = frame_at(pos, tan)
        c = p0 + right * var[i][2]
        for h in (0.25, 0.8, 1.3):
            o = c + Z * h
            for _ in range(60):
                d = Vector((random.gauss(0, 1), random.gauss(0, 1), random.gauss(0, 1))).normalized()
                rays += 1
                hit = tree.ray_cast(o, d, 50.0)
                if hit[0] is None:
                    # leaving through an opening is fine: the ray passes within the ring of a socket
                    ok = False
                    for sp, sd in sockets:
                        t = (sp - o).dot(sd) / max(d.dot(sd), 1e-6) if d.dot(sd) > 0.05 else -1
                        if t > 0:
                            q = o + d * t - sp
                            if abs(q.dot(right if abs(sd.dot(right)) < 0.5 else tan)) < 0.9 and -0.2 < q.z < 1.8:
                                ok = True
                    if not ok:
                        holes += 1
                elif hit[1].dot(d) > 0:
                    back += 1
        # crown: at least 1.40 m clear over the floor's middle, and 0.45 m clear to each wall from the line at 0.6 m
        hit = tree.ray_cast(c + Z * 0.05, Z, 3.0)
        if hit[0] is None or hit[0].z - c.z < 1.40:
            tight += 1
        for dd in (right, -right):
            hit = tree.ray_cast(c + Z * 0.6, dd, 2.0)
            if hit[0] is not None and (hit[0] - (c + Z * 0.6)).length < 0.45:
                tight += 1
    print('CHECK %s: %d rays, holes %d, back faces %d, low crown %d' % (piece.name, rays, holes, back, tight), flush=True)
    bad_total += holes + back + tight
    for o in objs:
        data = o.data
        bpy.data.objects.remove(o)
        if data and data.users == 0:
            bpy.data.meshes.remove(data)
print('CHECK total problems', bad_total, flush=True)

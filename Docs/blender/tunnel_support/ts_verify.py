"""Geometry checks of the support kit (headless): blender --factory-startup -b --python ts_verify.py
  * every solid is closed
  * Blocked: no ray along the tunnel gets through the standing ring
  * Crouch, Prone: the headroom left across the way through, of the visual mesh and of the colliders
  * frames: clear width / height left, and how far they poke out of the ring into the earth"""
import bpy, bmesh, os, importlib.util
from mathutils import Vector
from mathutils.bvhtree import BVHTree

HERE = os.path.dirname(os.path.abspath(__file__))
spec = importlib.util.spec_from_file_location('ts_lib', os.path.join(HERE, 'ts_lib.py'))
lib = importlib.util.module_from_spec(spec)
spec.loader.exec_module(lib)

Y = Vector((0, 1, 0))


def tree(m):
    return BVHTree.FromPolygons(m.v, m.f)


def hull_tree(m):
    verts, faces = [], []
    for kind, pts in m.hulls:
        bm = bmesh.new()
        res = bmesh.ops.convex_hull(bm, input=[bm.verts.new(p) for p in pts])
        bm.verts.index_update()
        base = len(verts)
        verts += [v.co.copy() for v in bm.verts]
        faces += [[base + v.index for v in f.verts] for f in bm.faces]
        bm.free()
    return BVHTree.FromPolygons(verts, faces)


def passes(t, x, z):
    return t.ray_cast(Vector((x, -4, z)), Y, 8.0)[0] is None


def grid(x0, x1, z0, z1, step=0.02):
    nx, nz = int((x1 - x0) / step) + 1, int((z1 - z0) / step) + 1
    return [(x0 + i * step, z0 + k * step) for i in range(nx) for k in range(nz)]


def largest_rect(free, step):
    """Largest free upright rectangle that stands on the lowest row: [(width, height)] best by width for heights in 10 cm steps"""
    xs = sorted({x for x, z in free})
    zs = sorted({z for x, z in free})
    out = {}
    for h in (0.4, 0.5, 0.6, 0.7, 0.8, 0.9, 1.0, 1.2, 1.4):
        run = best = 0
        for x in xs:
            col = all(free[(x, z)] for z in zs if z <= zs[0] + h - 0.06)
            run = run + 1 if col else 0
            best = max(best, run)
        out[h] = round(best * step, 2)
    return out


ring = [(x, z) for x, z in grid(-0.8, 0.8, 0.02, 2.2) if abs(x) < lib.ring_half_width(z) - 0.005]

blocked = lib.collapse_model('Blocked')
t, h = tree(blocked), hull_tree(blocked)
print('BLOCKED: rays through the ring: visual %d / %d, colliders %d' % (sum(passes(t, *p) for p in ring), len(ring), sum(passes(h, *p) for p in ring)))

Z = Vector((0, 0, 1))


def headroom(trees, x):
    """Lowest thing over the floor anywhere along the way at this x (a ray up every 5 cm, from 6 cm above the litter)"""
    low = 9.0
    for k in range(-36, 37):
        for tr in trees:
            hit = tr.ray_cast(Vector((x, k * 0.05, 0.06)), Z, 3.0)[0]
            if hit:
                low = min(low, hit.z)
    return low


crouch, prone = lib.collapse_model('Crouch'), lib.collapse_model('Prone')
for kind, m_ in (('CROUCH', crouch), ('PRONE', prone)):
    for name, tr in (('visual', tree(m_)), ('colliders', hull_tree(m_))):
        row = ' '.join('%+.1f:%.2f' % (x / 10, headroom([tr], x / 10)) for x in range(-6, 6))
        print('%s %s headroom by x: %s' % (kind, name, row))

for v in 'ABC':
    f = lib.frame_model(v)
    tr = hull_tree(f)
    free = {(x, z): passes(tr, x, z) for x, z in grid(-0.78, 0.78, 0.06, 2.3)}
    for z in (0.3, 1.0, 1.6):
        zk = min((k[1] for k in free), key=lambda q: abs(q - z))
        row = [x for (x, zz), ok in free.items() if zz == zk and ok]
        mid = [x for x in row if abs(x) < 0.76]
        print('FRAME %s collider clear width at z %.1f: %.2f m' % (v, z, (max(mid) - min(mid)) if mid else 0))
    col = [z for (x, z), ok in free.items() if abs(x) < 0.011 and not ok and z > 1.0]
    print('FRAME %s collider clear height at centre: %.2f m' % (v, min(col)))
    proud = max(abs(p.x) - lib.ring_half_width(min(max(p.z, 0.3), 2.19)) for p in f.v if 0.3 < p.z < 2.19)
    print('FRAME %s reaches %.2f m past the ring into the earth' % (v, proud))

for name, m in (('frame_A', lib.frame_model('A')), ('crouch', crouch), ('prone', prone), ('blocked', blocked), ('lamp', lib.lamp_model())):
    bm = bmesh.new()
    vs = [bm.verts.new(p) for p in m.v]
    dup = 0
    for f in m.f:
        try:
            bm.faces.new([vs[i] for i in f])
        except ValueError:
            dup += 1
    open_edges = sum(1 for e in bm.edges if e.is_boundary)
    multi = sum(1 for e in bm.edges if len(e.link_faces) > 2)
    print('MESH %s: %d tris, open edges %d, edges with >2 faces %d, refused faces %d' % (name, m.tris(), open_edges, multi, dup))
    bm.free()

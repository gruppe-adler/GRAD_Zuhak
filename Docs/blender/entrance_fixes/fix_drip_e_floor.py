"""Take the mound out of the floor of the passages to openings 3 and 5 of TT_Room_Drip_E (visual and collider).
blender --factory-startup -b -P fix.py -- <in.fbx> <out.fbx>"""
import bpy, bmesh, sys, math
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree

src, out = sys.argv[sys.argv.index('--') + 1:][:2]
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.fbx(filepath=src)
bpy.context.view_layer.update()
meshes = [o for o in bpy.context.scene.objects if o.type == 'MESH']
col = next(o for o in meshes if o.name.startswith('UTM_'))
tree = BVHTree.FromPolygons([col.matrix_world @ v.co for v in col.data.vertices], [list(p.vertices) for p in col.data.polygons])

# socket x, outward sign along x, y, floor height (room axes)
OPEN = {'3': (14.5313, 1, -22.0, -1.1), '5': (-13.3168, -1, 8.0, 0.4)}
S0, S1, STEP = 0.2, 6.2, 0.1       # depth into the room from the socket
U_IN, U_OUT = 1.5, 2.2             # half widths: full effect, no effect
UP, DOWN = Vector((0, 0, 1)), Vector((0, 0, -1))


def smooth(x):
    x = min(1.0, max(0.0, x))
    return x * x * (3 - 2 * x)


US = (-0.6, -0.3, 0.0, 0.3, 0.6)     # across: the floor is also tilted sideways


def profile(sx, sgn, sy, fz):
    ss = np.arange(S0, S1 + 1e-6, STEP)
    floor, ceil = np.zeros((len(US), len(ss))), []
    for j, s in enumerate(ss):
        x = sx - sgn * s
        cs = []
        for i, u in enumerate(US):
            h = tree.ray_cast(Vector((x, sy + u, fz + 1.4)), DOWN, 2.0)
            floor[i, j] = h[0].z - fz if h[0] is not None else 0.0
            c = tree.ray_cast(Vector((x, sy + u, fz + floor[i, j] + 0.08)), UP, 3.5)
            if abs(u) < 0.4 and c[0] is not None:
                cs.append(c[0].z - fz)
        ceil.append(min(cs) if cs else 2.0)
    mid = floor[len(US) // 2]
    base = mid[0] + (mid[-1] - mid[0]) * (ss - S0) / (S1 - S0)
    sink = np.array([0.05 * smooth((s - S0) / 0.8) * smooth((S1 - s) / 0.8) for s in ss])   # a little extra headroom
    drop = np.maximum(floor - base + sink, 0.0)
    drop[:, 1:-1] = (drop[:, :-2] + 2 * drop[:, 1:-1] + drop[:, 2:]) / 4
    drop[:, 0] = drop[:, -1] = 0.0
    ceil = np.maximum(np.array(ceil), mid + 0.6)
    ceil[1:-1] = (ceil[:-2] + 2 * ceil[1:-1] + ceil[2:]) / 4
    return ss, floor, ceil, drop


profiles = {k: profile(*v) for k, v in OPEN.items()}
for k, (ss, floor, ceil, drop) in profiles.items():
    print('PROFILE', k, 'largest drop %.2f m' % drop.max())


def at(table, ss, s, u):
    column = [float(np.interp(s, ss, row)) for row in table]
    return float(np.interp(u, US, column))


HEADROOM = 2.15


def moved_to(p):
    for k, (sx, sgn, sy, fz) in OPEN.items():
        s, u, h = (sx - p.x) * sgn, p.y - sy, p.z - fz
        if not (S0 < s < S1 and abs(u) < U_OUT and -0.35 < h < 3.0):
            continue
        ss, floor, ceil, drop = profiles[k]
        f, c, d = at(floor, ss, s, u), float(np.interp(s, ss, ceil)), at(drop, ss, s, u)
        mid = at(floor, ss, s, 0.0)
        low = mid + 0.3                                    # everything up to here goes down whole (rubble stays rubble)
        top = max(low + 0.45, mid + 0.75 * (c - mid))      # the walls between stretch
        down = max(0.0, min(1.0, (top - h) / (top - low)))
        # where it is still low afterwards, the ceiling goes up a little as well
        clear = c - (at(floor, ss, s, 0.0) - at(drop, ss, s, 0.0))
        need = min(max(HEADROOM - clear, 0.0), 0.38) * smooth((s - 0.4) / 0.6) * smooth((S1 - 0.2 - s) / 0.6)
        up = 0.0
        if h > top:
            up = smooth((h - top) / max(c - top, 0.2)) * smooth((c + 0.55 - h) / 0.45)
        side = smooth((U_OUT - abs(u)) / (U_OUT - U_IN))
        new = h + (up * need - down * d) * side
        if new < h:
            new = max(new, min(h, -0.12))                  # never down through the underside of the shell
        if abs(new - h) < 1e-5:
            return None
        return Vector((p.x, p.y, fz + new))
    return None


for ob in meshes:
    me, M = ob.data, ob.matrix_world
    Mi = M.inverted()
    old = [M @ v.co for v in me.vertices]
    new = {}
    for i, p in enumerate(old):
        q = moved_to(p)
        if q is not None:
            new[i] = q
    # tiling UVs follow the stretch (the mask's own UV layer stays)
    uv = me.uv_layers.get('UVMap') if not ob.name.startswith('UTM_') else None
    fixed = 0
    if uv:
        changes, loops = {}, {}
        for poly in me.polygons:
            vs = list(poly.vertices)
            if not any(v in new for v in vs):
                continue
            L = list(poly.loop_indices)
            p0 = old[vs[0]]
            E = np.array([[*(old[v] - p0)] for v in vs[1:]]).T
            U = np.array([[*(uv.data[l].uv - uv.data[L[0]].uv)] for l in L[1:]]).T
            J = U @ np.linalg.pinv(E, rcond=1e-2)
            good = np.abs(J).max() < 0.08                   # slivers give no usable direction
            area = poly.area
            for v, l in zip(vs, L):
                if v in new:
                    key = (v, round(uv.data[l].uv[0], 4), round(uv.data[l].uv[1], 4))
                    loops.setdefault(key, set()).add(l)
                    if good:
                        changes.setdefault(key, []).append((area, J @ np.array([*(new[v] - old[v])])))
            fixed += 1
        # loops of the same point and UV that belong to faces already visited share the change
        for key, ls in loops.items():
            if key in changes:
                total = sum(a for a, _ in changes[key])
                duv = sum(a * d for a, d in changes[key]) / max(total, 1e-9)
                for l in ls:
                    uv.data[l].uv = (key[1] + duv[0], key[2] + duv[1])
    for i, q in new.items():
        me.vertices[i].co = Mi @ q
    me.update()
    print('MOVED', ob.name, len(new), 'vertices, uv faces', fixed, 'tris', len(me.polygons))

for o in bpy.context.view_layer.objects:
    o.select_set(o.type in ('MESH', 'EMPTY'))
bpy.context.view_layer.objects.active = next(o for o in meshes if o.name.endswith('_LOD0'))
bpy.ops.export_scene.fbx(filepath=out, use_selection=True, object_types={'MESH', 'EMPTY'}, use_mesh_modifiers=True,
                         mesh_smooth_type='EDGE', add_leaf_bones=False, bake_anim=False, path_mode='AUTO')
print('SAVED', out)

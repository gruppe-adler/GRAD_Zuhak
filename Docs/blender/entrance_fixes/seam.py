"""Texture jump on what is actually SEEN across a joint: piece B is put on piece A's opening, rays from the passage axis
hit the wall 3 mm either side of the joint plane, and the UVs at the two hits are compared (x16 tiling, in repeats).
    blender --factory-startup -b --python seam.py -- [fbx_dir_override] ...
Pairs below.  A directory given on the command line is searched first for each model's FBX (to test staged builds)."""
import bpy, os, sys, math, glob
from mathutils import Vector, Matrix
from mathutils.geometry import barycentric_transform

HERE = os.path.dirname(os.path.abspath(__file__))
ADDON = os.path.normpath(os.path.join(HERE, '..', '..', '..'))
OVERRIDE = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []


def path_of(name):
    for d in OVERRIDE:
        p = os.path.join(d, name + '.fbx')
        if os.path.exists(p):
            return p
    for sub in ('TT', 'Cave'):
        p = os.path.join(ADDON, 'Assets', 'Tunnels', sub, name + '.fbx')
        if os.path.exists(p):
            return p
    raise FileNotFoundError(name)


def load(name, M=Matrix()):
    before = set(bpy.data.objects)
    bpy.ops.import_scene.fbx(filepath=path_of(name))
    bpy.context.view_layer.update()
    new = [o for o in bpy.data.objects if o not in before]
    for o in new:
        if o.parent is None:
            o.matrix_world = M @ o.matrix_world
    bpy.context.view_layer.update()
    mesh = next(o for o in new if o.type == 'MESH' and o.name.split('.')[0].endswith('_LOD0'))
    socks = {o.name.split('.')[0]: o.matrix_world.translation.copy() for o in new if o.type == 'EMPTY'}
    outs = {o.name.split('.')[0]: Vector([round(x) for x in o.matrix_world.to_3x3().normalized().col[2]]) for o in new if o.type == 'EMPTY'}
    return mesh, socks, outs


def hit_uv(o, origin, d):
    Mi = o.matrix_world.inverted()
    ok, loc, nor, i = o.ray_cast(Mi @ origin, (Mi.to_3x3() @ d).normalized())
    if not ok:
        return None
    me = o.data
    p = me.polygons[i]
    uv = me.uv_layers[0].data
    li = list(p.loop_indices)
    tri = [me.vertices[me.loops[l].vertex_index].co for l in li[:3]]
    uvs = [Vector((uv[l].uv.x, uv[l].uv.y, 0)) for l in li[:3]]
    at = barycentric_transform(loc, *tri, *uvs)
    return Vector((at.x * 16, at.y * 16)), me.materials[p.material_index].name.split('.')[0], (o.matrix_world @ loc - origin).length


PAIRS = [('TT_Straight_4', '2', 'TT_Straight_4', '1'), ('TT_P_Entry_Horizontal', '1', 'TT_P_Straight_4', '1'),
         ('TT_P_Straight_4', '2', 'TT_P_Straight_4', '1'), ('TT_C_Entry_Horizontal', '1', 'TT_C_Straight_4', '1'),
         ('TT_Entry_Horizontal', '1', 'TT_Straight_4', '1'), ('TT_Entry_Incline', '1', 'TT_Straight_4', '1'),
         ('TT_Adapter_Cave', '1', 'TT_Straight_4', '2'), ('TT_Brk_Breakthrough', '1', 'TT_Straight_4', '2'),
         ('TT_Brk_Cutting', '1', 'TT_Straight_4', '2'), ('TT_Brk_Cutting', '2', 'TT_Straight_4', '1'),
         ('TT_Brk_Hole', '1', 'TT_Straight_4', '2'), ('TT_Brk_Breakthrough', '1', 'TT_Brk_Cutting', '2')]
HEIGHT = {'TT_P_': (0.475, 0.45), 'TT_C_': (0.8, 0.8)}

for a, sa, b, sb in PAIRS:
    if os.environ.get('SEAM_ONLY') and os.environ['SEAM_ONLY'] not in a:
        continue
    bpy.ops.wm.read_factory_settings(use_empty=True)
    A, As, Ao = load(a)
    at, out = As[sa], Ao[sa]
    bpy.ops.wm.read_factory_settings(use_empty=True)
    _, Bs, Bo = load(b)
    pb, out_b = Bs[sb], Bo[sb]
    bpy.ops.wm.read_factory_settings(use_empty=True)
    A, _, _ = load(a)
    turn = math.atan2(-out.y, -out.x) - math.atan2(out_b.y, out_b.x)
    B, _, _ = load(b, Matrix.Translation(at) @ Matrix.Rotation(turn, 4, 'Z') @ Matrix.Translation(-pb))
    mp, up = next((v for k, v in HEIGHT.items() if a.startswith(k)), (1.0, 1.05))
    mid = at - Vector((0, 0, mp)) + Vector((0, 0, up))
    lat = out.cross(Vector((0, 0, 1)))
    jumps, mats = [], {}
    for deg in range(0, 360, 3):
        r = lat * math.cos(math.radians(deg)) + Vector((0, 0, math.sin(math.radians(deg))))
        ha, hb = hit_uv(A, mid - out * 0.003, r), hit_uv(B, mid + out * 0.003, r)
        if not ha or not hb:
            continue
        mats[(ha[1], hb[1])] = mats.get((ha[1], hb[1]), 0) + 1
        d = [((ha[0][k] - hb[0][k]) + 0.5) % 1.0 - 0.5 for k in range(2)]
        jumps.append(max(abs(d[0]), abs(d[1])))
        if os.environ.get('SEAM_DEBUG') and jumps[-1] > 0.1:
            print('DBG', a, deg, 'A', tuple(round(x, 3) for x in ha[0]), 'B', tuple(round(x, 3) for x in hb[0]), 'dist', round(ha[2], 3), round(hb[2], 3))
    jumps.sort()
    n = len(jumps)
    print('SEAM %-24s#%s + %-18s#%s : rays %d, jump median %.3f, 90%% %.3f, worst %.3f repeats, over 0.1: %d  | slots %s' %
          (a, sa, b, sb, n, jumps[n // 2], jumps[int(n * 0.9)], jumps[-1], sum(1 for x in jumps if x > 0.1), mats), flush=True)

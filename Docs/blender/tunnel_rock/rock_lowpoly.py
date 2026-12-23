"""The rock crawl pieces with their relief baked into a normal map (2026-12-23; replaces the export of rock_build.py).
  blender --factory-startup -b --python-exit-code 1 --python rock_lowpoly.py -- <out folder OUTSIDE the addon> P_Straight_4 [Trans_S_P ...]
Bed and blocks lie on the same place of the atlas at every level of detail, so the map comes from comparing the full rock and
the low one texel by texel, as in tunnel_support/ts_lowpoly.py. Joints, openings, collider and the installed layer mask stay.
The small stones on the floor are gone from the mesh (loose stones are Rock_Debris children of the prefab); the few that stick
in the walls stay. Out: <piece>.fbx, <piece>_nmo.npy (R nx, G 1 - ny, B 0, A cavity), <piece>.json"""
import json, math, os, sys, time
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
CODE = open(os.path.join(HERE, 'rock_build.py'), encoding='utf-8').read()


def swap(old, new, count=1):
    global CODE
    assert CODE.count(old) == count, (CODE.count(old), old)
    CODE = CODE.replace(old, new)


SHARP, STONE = 40.0, 0.0                    # degrees between faces that stay a hard edge; smallest stone built (m)
swap('math.radians(40)', 'math.radians(SHARP)')
swap('rnd.uniform(0.55, 1.0) * (1 - pale), pale, not i % keep_every)', 'rnd.uniform(0.55, 1.0) * (1 - pale), pale, False)')
swap('rnd.uniform(0.45, 0.95), 0.0, not i % keep_every)', 'rnd.uniform(0.45, 0.95), 0.0, size > STONE)')
exec(CODE.split("if __name__ == '__main__':")[0], globals())
TS = open(os.path.join(HERE, '..', 'tunnel_support', 'ts_lowpoly.py'), encoding='utf-8').read()
PX = 2048
exec(TS[TS.index('def raster('):TS.index('def high_maps(')], globals())

args = sys.argv[sys.argv.index('--') + 1:]
OUT = os.path.abspath(args[0])
assert not OUT.lower().startswith(ADDON.lower()), 'stage outside the addon'
os.makedirs(OUT, exist_ok=True)
HIGH_RES = 1.6
# rock grid (share of the full one), smallest stone, earth edge by the rock, hard-edge angle
LEVELS = [(0.42, 0.0105, 0.085, 70.0), (0.27, 0.016, 0.13, 70.0), (0.17, 0.021, 0.2, 80.0), (0.10, 0.024, 0.4, 80.0)]


def surface(me, slots, layout):
    """Position, normal, tangent and sign over the atlas, of the faces in these slots, as the engine sees them"""
    me.calc_tangents()
    n = len(me.loops)

    def get(src, key, k):
        a = np.zeros(n * k, np.float32)
        src.foreach_get(key, a)
        return a.reshape(-1, k)
    nor, tan, sgn = get(me.loops, 'normal', 3), get(me.loops, 'tangent', 3), get(me.loops, 'bitangent_sign', 1)
    uv = get(me.uv_layers[0].data, 'uv', 2).astype(np.float64)
    vi = np.zeros(n, np.int32)
    me.loops.foreach_get('vertex_index', vi)
    co = np.zeros(len(me.vertices) * 3, np.float32)
    me.vertices.foreach_get('co', co)
    co = co.reshape(-1, 3)
    corner = np.array([p.loop_start for p in me.polygons if p.material_index in slots])[:, None] + np.arange(3)
    (x, y), (w, h) = layout['at']['chips'], (0.6 + 2 * PAD, 0.6 + 2 * PAD)       # the stones share this patch: no map there
    mid = uv[corner].mean(1) * layout['size']
    corner = corner[~((mid[:, 0] > x) & (mid[:, 0] < x + w) & (mid[:, 1] > y) & (mid[:, 1] < y + h))]
    return raster(uv[corner], np.concatenate([co[vi[corner]], nor[corner], tan[corner], sgn[corner]], 2))


def bake(high_me, low_me, layout, report):
    hi, ha = surface(high_me, (2, 3), layout)
    lo, la = surface(low_me, (2, 3), layout)
    both = ha & la
    n, t, s = unit(lo[..., 3:6]), lo[..., 6:9], np.sign(lo[..., 9:10])
    t = unit(t - n * (t * n).sum(-1, keepdims=True))
    b = np.cross(n, t) * s
    hn = unit(hi[..., 3:6])
    ts = np.stack([(hn * t).sum(-1), (hn * b).sum(-1), (hn * n).sum(-1)], -1)
    report['covered'] = round(float(both.sum() / max(1, la.sum())), 4)
    report['facing_away'] = round(float((ts[..., 2] < 0.05)[both].mean()), 5)
    ts[..., 2] = np.maximum(ts[..., 2], 0.2)
    ts = unit(ts)
    depth = ((hi[..., :3] - lo[..., :3]) * n).sum(-1)
    # cavity from the full rock itself: how far a texel lies under its surroundings
    ao = np.ones((PX, PX))
    level = lambda r: ((hi[..., :3] - np.stack([blur(hi[..., k], both, r) for k in range(3)], -1)) * hn).sum(-1)
    for r, gain in ((4, 55.0), (12, 22.0)):
        ao *= np.clip(1.0 + np.minimum(0.0, level(r) + 0.0005) * gain, 0.35, 1.0)
    ao = np.clip(ao, 0.2, 1.0)
    out = np.stack([ts[..., 0] * 0.5 + 0.5, 0.5 - ts[..., 1] * 0.5, np.zeros_like(ao), ao], -1)
    out[~both] = (0.5, 0.5, 0.0, 1.0)
    done = both.copy()
    for _ in range(4):
        for ax, st in ((0, 1), (0, -1), (1, 1), (1, -1)):
            take = ~done & np.roll(done, st, ax)
            out[take] = np.roll(out, st, ax)[take]
            done |= take
    ang = np.degrees(np.arccos(np.clip(ts[..., 2][both], -1, 1)))
    report.update(tilt_mean=round(float(ang.mean()), 2), tilt_95=round(float(np.percentile(ang, 95)), 1), ao_mean=round(float(ao[both].mean()), 3),
                  depth_mm_95=round(float(np.percentile(np.abs(depth[both]), 95) * 1000), 1), px_per_m=round(PX / layout['size']))
    return out


def with_rock(me, m, layout, etree):
    """Adds bed and blocks to the earth mesh as slots 2 and 3, shaded into the earth where they meet it"""
    counts = []
    for group, material in ((0, 'TT_Rock'), (1, 'TT_Rock2')):
        extra = rock_mesh(m, layout, 'rock', group)
        counts.append(join(me, extra, material))
        bpy.data.meshes.remove(extra)
    blend_normals(me, etree, (2, 3))
    return counts


def build(name):
    global SHARP, STONE
    t0 = time.time()
    report = {'model': name}
    for o in list(bpy.data.objects):
        bpy.data.objects.remove(o)
    for me in list(bpy.data.meshes):
        bpy.data.meshes.remove(me)
    base, make = PIECES[name]
    old = json.load(open(os.path.join(STAGE, 'manifest.json')))[name]
    piece = make()
    piece.name = base                       # the shell is exactly the standard piece's
    path = piece.path if hasattr(piece, 'path') else path_straight(TRANS_LEN, step=0.1)
    piece.name = name
    objs = finish(piece, Vector((0, 0, 0)), None)
    lod, utm = objs[0], objs[1]
    shell_me = lod.data.copy()
    shell = Shell(path, shell_me)
    lods, tris, slots = [lod], [], []
    layout = pack(rock_model(name, shell, 1.0))           # of the former LOD0: its layer mask is kept
    assert abs(layout['size'] - old['atlas']) < 1e-6, 'the installed layer mask no longer fits'
    for i, (res, STONE, edge, SHARP) in enumerate(LEVELS):
        if i:
            ob = bpy.data.objects.new('%s_LOD%d' % (name, i), shell_me.copy())
            ob.data.name = ob.name
            bpy.context.scene.collection.objects.link(ob)
            lods.append(ob)
        me = lods[i].data
        m = rock_model(name, shell, res)
        etree = bank_earth(me, rock_tree(m), shell, edge)
        with_rock(me, m, layout, etree)
        count = [sum(p.material_index == j for p in me.polygons) for j in range(len(me.materials))]
        assert min(count) > 0 and max(count) < 65000, (name, i, count)
        tris.append(len(me.polygons))
        slots.append(count)
        if i == 0:
            report['clear'] = clearance(name, shell, rock_model(name, shell, res, solid_only=True))
            STONE, SHARP = 9.0, 40.0
            full = shell_me.copy()
            high = rock_model(name, shell, HIGH_RES)
            with_rock(full, high, layout, etree)      # shaded into the same earth as the low one
            report['high'] = len(full.polygons)
            np.save(os.path.join(OUT, name + '_nmo.npy'), (np.clip(bake(full, me, layout, report), 0, 1) * 255 + 0.5).astype(np.uint8))
            bpy.data.meshes.remove(full)
    low = rock_model(name, shell, COL_RES, solid_only=True)             # the collider as rock_build.py makes it
    extra = rock_mesh(low, {'size': 100.0, 'at': {k: (0, 0) for k in low.strips}}, 'rockcol')
    join(utm.data, extra)
    bpy.data.meshes.remove(extra)
    assert len(utm.data.polygons) == old['collider_tris'], (len(utm.data.polygons), old['collider_tris'])
    every = lods + objs[1:]
    bpy.ops.object.select_all(action='DESELECT')
    for o in every:
        o.select_set(True)
    bpy.context.view_layer.objects.active = lods[0]
    bpy.ops.export_scene.fbx(filepath=os.path.join(OUT, name + '.fbx'), use_selection=True, object_types={'MESH', 'EMPTY'},
                             use_mesh_modifiers=True, mesh_smooth_type='EDGE', add_leaf_bones=False, bake_anim=False, path_mode='AUTO')
    # where loose stones may lie: along the foot of the walls, out of the crawl space (engine axes: x, y up, z)
    report.update(before=old['tris'], lods=tris, slots=slots, atlas=layout['size'], materials=[x.name for x in lods[0].data.materials],
                  collider=len(utm.data.polygons), seconds=round(time.time() - t0))
    json.dump(report, open(os.path.join(OUT, name + '.json'), 'w'), indent=1)
    print('DONE', json.dumps(report), flush=True)


for key in args[1:]:
    build('TT_%s_Rock' % key)

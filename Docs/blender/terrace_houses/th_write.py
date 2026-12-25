"""Engine files of the terrace houses, written into <staging>/engine (same tree as the addon). Text blocks and GUID rule come from ../clay_houses/ch_write.py.
  python th_write.py            stage only
  python th_write.py install textures | materials | models | prefabs  [part of a file name]      one step into the addon, in this order; wait for the .edds in between
Prefabs per house X (origin: front left corner on the stable floor, front = -Z, next house at +X width, next row at +Z 6.4 and +Y 3.4):
  TerraceHouse_X              lowest row: stable doors hang, the stable gets some daylight, back wall whole (model ..._X_Closed); stands on TerraceHouse_Base_X, 7.4 m of wall down into the slope
  TerraceHouse_X_Upper        with a row in front: stable openings bricked up, stable dark
  ..._NoBase, _Upper_NoBase   the same without the foundation: over a house whose tunnel leads into the slope
  ..._Tunnel, _Upper_Tunnel   with the way into the tunnels (model TerraceHouse_X)"""
import json, math, os, re, shutil, sys
os.environ['CH_SET'] = 'terrace'; HERE = os.path.dirname(os.path.abspath(__file__)); sys.dont_write_bytecode = True; sys.path[:0] = [HERE, os.path.join(HERE, '..', 'clay_houses')]
import ch_write as W
from ch_layout import *
from ch_layers import layers
from th_layout import WIDTH, T
ADDON, CL = W.ADDON, W.BASE; ST = os.path.join(os.path.expanduser('~'), 'Documents', STAGE); EN = W.EN = os.path.join(ST, 'engine'); KIT = os.path.join(os.path.expanduser('~'), 'Documents', 'Shashpul_clay_houses', 'build')
BASE = 'Prefabs/Structures/TerraceHouses/'; gid, ref, num, put, meta = W.gid, W.ref, W.num, W.put, W.meta; DIRT, WOODG = W.DIRT, W.WOODG; STONEG = W.STONEG


def body(x, ex='', under=1):
    return 'Building {\n ID "%s"\n%s components {\n  MeshObject "{%s}" {\n   Object "%s"\n  }\n  RigidBody "{%s}" {\n   LayerPreset "BuildingFireView"\n   SimState Collision\n   ModelGeometry 1\n  }\n  Hierarchy "{%s}" {\n  }\n%s }\n' % (gid(x + 'id'), ' UndergroundStructure 1\n' if under else '', gid(x + 'mo'), ref(x), gid(x + 'rb'), gid(x + 'hi'), ex)


def child(cls, p, i, x, z, y, a=0, s=1, pitch=0): return '  %s : "%s" {\n   ID "%s"\n   coords %s\n%s%s  }\n' % (cls, p, gid(i), num(x, z, y), '   angles %g %s 0\n' % (pitch, num(a % 360)) if a % 360 or pitch else '', '   scale %g\n' % s if s != 1 else '')


def surface(d, t, i, slot):
    b = os.path.join(ST, 'build', PREFIX + i); [W.texture(os.path.join(b, t + '_%s.tif' % k), d + t + '_' + k, k) for k in ('MASK', 'NMO')]
    s = W.multi(i, slot, d, t)
    if slot == 'Cellar': s = s.replace(' DiffuseIBL 0 0 0 1\n SpecularIBL 0 0 0 1\n Ambient 0 0 0 1\n', '')      # a stable has a gate: how dark it is, the probes say
    put(d + t + '.emat', s); meta(d + t + '.emat', 'EMATResourceClass'); return t, ref(d + t + '.emat')


def probes(n, i, upper):
    r = [v for v in HOUSES[i]['rooms'].values() if v[6] == 'flat'][0]; s = '  GameEnvironmentProbeEntity : "{565470F7BA530E0D}Prefabs/Structures/Core/ProbeHouse_Base.et" {\n   ID "%s"\n   coords %s\n   Priority 3\n  }\n' % (gid(n + 'house'), num((r[0] + r[1]) / 2, 1.5 + ZO, (r[2] + r[3]) / 2))
    # -7 to -10 with the exposure limits of ProbeHouse_Base, as the vanilla church crypt (-8): W.probe() turns them round (90 / 55) below -12, and the picture jumped between bright and black
    return s + W.dark_group(n, ''.join(W.probe(n + v, (*bx[:4], bx[4] + ZO, bx[5] + ZO), dk if v == 'stair0' else ((-10 if v != 'stair1' else -8) if upper else (-7 if v != 'stair1' else -8)), 6 + k) for k, (v, bx, dk) in enumerate(W.dark_boxes(i))))


def stage():
    shutil.rmtree(EN, ignore_errors=True); d = BASE + 'Data/'; cd = CL + 'Data/'; s = W.SIMPLE['ClayCompound_Slab']; put(cd + 'ClayCompound_Slab.emat', W.basic(s['tif'], s['color'], STONEG)); meta(cd + 'ClayCompound_Slab.emat', 'EMATResourceClass'); s = W.SIMPLE['ClayCompound_Rope']; put(cd + 'ClayCompound_Rope.emat', 'MatPBRBasic {\n SurfaceProperties "%s"\n Color %g %g %g 1\n BCRMap "%s"\n NMOMap "%s"\n MetalnessScale 0\n}' % (WOODG, *s['color'], *s['maps'])); meta(cd + 'ClayCompound_Rope.emat', 'EMATResourceClass'); tp, vp = CL + 'ClayCompound_TunnelPlug.et', CL + 'ClayCompound_VentPlug'; done = []
    W.xob_meta(vp + '.xob', 'ClayCompound_VentPlug', [('ClayCompound_Brick', ref(cd + 'ClayCompound_Brick.emat'))], [('UBX_ClayCompound_VentPlug', [DIRT])], 0, False); shutil.copyfile(os.path.join(KIT, 'ClayCompound_VentPlug.fbx'), os.path.join(EN, vp + '.fbx')); put(vp + '.et', body(vp + '.xob') + '}'); meta(vp + '.et', 'EntityTemplateResourceClass')
    for i in EXTRA:
        n = PREFIX + i; b = os.path.join(ST, 'build', n)
        if not os.path.exists(os.path.join(b, n + '_Outside_NMO.tif')): print('not baked yet:', i); continue
        pole, slab = bool(EXTRA[i].get('poles')), bool(EXTRA[i].get('slabs')); W.xob_meta(BASE + n + '.xob', n, [surface(d, n + '_Outside', i, 'Outside')] + [(m, ref(cd + m + '.emat')) for m in ('ClayCompound_Wood', 'ClayCompound_WoodEnd') if pole] + [('ClayCompound_Rope', ref(cd + 'ClayCompound_Rope.emat'))] * ('ropes' in EXTRA[i]) + [('ClayCompound_Slab', ref(cd + 'ClayCompound_Slab.emat'))] * slab, [('UTM_%s_Clay' % n, [DIRT])] + [('UTM_%s_Wood' % n, [WOODG])] * pole + [('UTM_%s_Slab' % n, [STONEG])] * slab, 0, False); shutil.copyfile(os.path.join(b, n + '.fbx'), os.path.join(EN, BASE + n + '.fbx')); put(BASE + n + '.et', body(BASE + n + '.xob', under=0) + '}'); meta(BASE + n + '.et', 'EntityTemplateResourceClass'); done.append(i)
    kit = json.load(open(os.path.join(HERE, 'kitchens.json'))) if os.path.exists(os.path.join(HERE, 'kitchens.json')) else {}
    life = json.load(open(os.path.join(HERE, 'life.json'))) if os.path.exists(os.path.join(HERE, 'life.json')) else {}
    for i, H in HOUSES.items():
        n = PREFIX + i; b = os.path.join(ST, 'build', n); closed = 'closed' in H; K = i[0]
        if not os.path.exists(os.path.join(b, n + '_Cellar_MASK.tif')): print('not baked yet:', i); continue
        rep = json.load(open(os.path.join(b, 'report.json'))); x = BASE + n + '.xob'; assigns = [surface(d, n + '_' + sl, i, sl) for sl in ('Outside', 'Inside', 'Cellar')] + [('TT_Ground', W.EXIST['TT_Ground'])] + [(m, ref(cd + m + '.emat')) for m in ('ClayCompound_Wood', 'ClayCompound_Mat', 'ClayCompound_WoodEnd', 'PRT_ClayCompound_Door', 'PRT_ClayCompound_Window')]
        if closed: assigns = [q for q in assigns if q[0] != 'TT_Ground']
        W.xob_meta(x, n, assigns, [('UTM_%s_Clay' % n, [DIRT] * (3 if closed else 4)), ('UTM_%s_Wood' % n, [WOODG])], rep['box_volumes'], True); shutil.copyfile(os.path.join(b, n + '_engine.fbx'), os.path.join(EN, x[:-4] + '.fbx')); done.append(i)
        for up in (0, 1):
            m = PREFIX + K + ('_Upper' if up else '') + ('' if closed else '_Tunnel'); kids = ''
            for q, (ox, oy, dd, w, h, z, k) in enumerate(H['openings']):
                low = z < -1; ang = math.degrees(math.atan2(dd[0], dd[1]))
                if k == 'door' and not (low and up): kids += child('GenericEntity', ref(CL + 'ClayCompound_DoorSet_%s.et' % 'BA'[q % 2]), m + 'door%d' % q, ox + dd[0] * 0.15, z + ZO, oy + dd[1] * 0.15, ang)
                elif low and up and k in ('door', 'gate'): kids += child('Building', ref(tp), m + 'brick%d' % q, ox, z + ZO, oy, ang)
                elif low and up and k == 'win': kids += child('Building', ref(vp + '.et'), m + 'brick%d' % q, ox, z + ZO - 0.1, oy, ang)
            kids += probes(m, i, up) + ''.join(child('GenericEntity', p, m + 'kitchen%d' % q, x_, z_ + ZO, y_, yw, sc) for q, (p, x_, y_, z_, yw, sc, nm) in enumerate(kit.get(K, []))) + ''.join(child('GenericEntity', p, m + 'life%d' % q, x_, z_ + ZO, y_, yw, sc, pt) for q, (p, x_, y_, z_, yw, pt, sc, wh) in enumerate(life.get(K, [])) if closed and wh != ('low' if up else 'up'))
            exp = '  GZ_TunnelExposureComponent "{%s}" {\n   m_bEntrance 1\n   m_bKeepRendered 1\n   m_bExposureControl 0\n  }\n' % gid(m + 'exp'); bo = body(x, exp).replace(gid(x + 'id'), gid(m + 'id')); foot = child('Building', ref(BASE + PREFIX + 'Base_%s.et' % K), m + 'base', 0, 0, 0)
            if closed: put(BASE + m + '_NoBase.et', bo + ' {\n' + kids + ' }\n}'); meta(BASE + m + '_NoBase.et', 'EntityTemplateResourceClass'); put(BASE + m + '.et', 'Building : "%s" {\n ID "%s"\n {\n%s }\n}' % (ref(BASE + m + '_NoBase.et'), gid(m + 'id'), foot))
            else: put(BASE + m + '.et', bo + ' {\n' + kids + foot + ' }\n}')
            meta(BASE + m + '.et', 'EntityTemplateResourceClass')
    # a small village as in the concept: shows how the pieces go together
    if len(done) == len(HOUSES) + len(EXTRA):
        L = [(k + ('_Upper' if r else ''), x_, r, 0.0) for k, x_, r in (('A', 0, 0), ('F', 12, 0), ('H', 24, 0), ('D', 0, 1), ('C', 12, 1), ('B', 20, 1), ('G', 0, 2), ('E', 12, 2))]; s = ''.join(child('Building', ref(BASE + PREFIX + k + '.et'), 'village%d' % q, x_, r * ZO, r * T) for q, (k, x_, r, _) in enumerate(L))
        for q, (k, x_, z_, y_, a) in enumerate((('Lane', 10, 0, -T, 0), ('LaneRest', 10, ZO, 0, 0), ('LaneGutter', 10, 2 * ZO, T, 0), ('FrontCorner', 1.0, 0, 0, 0), ('FrontWide', 16.9, 0, 0, 0), ('FrontR', 29.0, 0, 0, 0), ('Kerb', 0.02, 2 * ZO, 4.5, 0), ('Kerb', 31.7, 2 * ZO, 4.5, 0), ('Kerb', 0.02, 3 * ZO, T + 4.5, 0), ('Kerb', 31.7, 3 * ZO, T + 4.5, 0))): s += child('Building', ref(BASE + PREFIX + k + '.et'), 'villagep%d' % q, x_, z_, y_, a)
        put(BASE + 'TerraceVillage_Sample.et', 'GenericEntity {\n ID "%s"\n components {\n  Hierarchy "{%s}" {\n  }\n }\n {\n%s }\n}' % (gid('villageid'), gid('villagehi'), s)); meta(BASE + 'TerraceVillage_Sample.et', 'EntityTemplateResourceClass')
        import th_compounds as K                                 # six ready-made compounds, each with all eight houses
        for nr, (title, seed, groups) in K.COMPOUNDS.items():
            out, err, _ = K.solve(groups, seed); assert not err, (nr, err); n = 'TerraceCompound_%d_%s' % (nr, title)
            put(BASE + n + '.et', 'GenericEntity {\n ID "%s"\n components {\n  Hierarchy "{%s}" {\n  }\n }\n {\n%s }\n}' % (gid(n + 'id'), gid(n + 'hi'), ''.join(child('Building', ref(BASE + PREFIX + k + '.et'), n + 'p%d' % q, x_, z_, y_, a) for q, (k, x_, z_, y_, a) in enumerate(out)))); meta(BASE + n + '.et', 'EntityTemplateResourceClass')
    fs = [os.path.relpath(os.path.join(a, f), EN).replace('\\', '/') for a, _, c in os.walk(EN) for f in c]; ids = [re.search(r'Name "\{(\w+)', open(os.path.join(EN, f)).read()).group(1) for f in fs if f.endswith('.meta')]
    assert len(set(ids)) == len(ids); print('staged', done, len(fs), 'files,', round(sum(os.path.getsize(os.path.join(EN, f)) for f in fs) / 1e6), 'MB')


if len(sys.argv) > 2 and sys.argv[1] == 'install':
    fs = [os.path.relpath(os.path.join(a, f), EN).replace('\\', '/') for a, _, c in os.walk(EN) for f in c]
    for f in sorted([f for f in fs if W.STEP[sys.argv[2]](f) and (len(sys.argv) < 4 or sys.argv[3] in f)], key=lambda f: (not f.endswith('.meta'), f)):
        t = os.path.join(ADDON, f); os.makedirs(os.path.dirname(t), exist_ok=True); shutil.copyfile(os.path.join(EN, f), t); print(f)
else: stage()

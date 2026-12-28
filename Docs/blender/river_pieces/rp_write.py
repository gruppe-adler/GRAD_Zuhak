"""Engine files of the river pieces (rp_build.py, rp_layout.py): .xob.meta, prefabs, FBX. No new layer textures: wood, end grain and rope are the clay compounds'. The water mill
(mill_build.py + ../clay_houses/ch_bake.py) is the only one with a mask and a relief map of its own.
  python rp_write.py                                 stage only, into ~/Documents/Shashpul_river_pieces/engine
  python rp_write.py install sounds|textures|materials|models|prefabs     one step into the addon, in this order; materials once the .edds files are there, prefabs once the .xob files are there"""
import json, os, re, shutil, sys
HERE = os.path.dirname(os.path.abspath(__file__)); sys.dont_write_bytecode = True; sys.path[:0] = [HERE, os.path.join(HERE, '..', 'clay_houses')]
import ch_write as C
from rp_layout import STONES, pieces
ST = os.path.join(os.path.expanduser('~'), 'Documents', 'Shashpul_river_pieces'); C.EN = os.path.join(ST, 'engine'); BASE = 'Prefabs/Structures/Irrigation/River/'; WOOD = C.WOODG
FIXED = {BASE + 'GZ_PoleBridge_01.et': '6C2D0A1B5E7F0101'}      # named by GZ_DitchMarginGeneratorEntity.c
own = C.gid; C.gid = lambda s: FIXED.get(s) or own('river:' + s)


def emat(m): return re.search(r'Name "([^"]+)"', open(os.path.join(C.ADDON, 'Prefabs/Structures/ClayCompounds/Data', m + '.emat.meta'), encoding='utf-8').read()).group(1)


def fxref(n): return re.search(r'Name "([^"]+)"', open(os.path.join(C.ADDON, 'Prefabs/Particles/Water', n + '.et.meta'), encoding='utf-8').read()).group(1)      # written by Docs/particles/water_fx.py


def child(cls, ref, id_, x, y, z, ang, scale=None, hier=True):
    s = '  %s : "%s" {\n   ID "%s"\n' % (cls, ref, C.gid(id_))
    if hier: s += '   components {\n    Hierarchy "{%s}" {\n    }\n   }\n' % C.gid(id_ + 'h')
    return s + '   coords %s\n   angles %s\n%s  }\n' % (C.num(x, z, y), C.num(*ang), '   scale %.3f\n' % scale if scale else '')


def mill():
    m = 'ClayCompound_WaterMill'; src = os.path.join(os.path.expanduser('~'), 'Documents', 'Shashpul_clay_houses', 'build', m); n, d = 'GZ_WaterMill_01', BASE + 'Data/'; x = BASE + n + '.xob'
    if not os.path.exists(os.path.join(src, m + '_Outside_MASK.tif')): print('mill not baked yet'); return
    for k in ('MASK', 'NMO'): C.texture(os.path.join(src, m + '_Outside_%s.tif' % k), d + n + '_' + k, k)
    C.put(d + n + '.emat', C.multi('WaterMill', 'Outside', d, n)); C.meta(d + n + '.emat', 'EMATResourceClass')
    C.xob_meta(x, m, [(m + '_Outside', C.ref(d + n + '.emat'))] + [(q, emat(q)) for q in ('ClayCompound_Wood', 'ClayCompound_WoodEnd', 'ClayCompound_Slab', 'ClayCompound_Rope')], [('UTM_%s_Clay' % m, [C.DIRT]), ('UTM_%s_Wood' % m, [WOOD])], 0, False); shutil.copyfile(os.path.join(src, m + '.fbx'), os.path.join(C.EN, BASE + n + '.fbx'))
    body = lambda w, kids: 'Building {\n ID "%s"\n components {\n  MeshObject "{%s}" {\n   Object "%s"\n  }\n  RigidBody "{%s}" {\n   LayerPreset "BuildingFireView"\n   SimState Collision\n   ModelGeometry 1\n  }\n  Hierarchy "{%s}" {\n  }\n }\n {\n%s }\n}' % (*(C.gid(w + q) if q != 'x' else C.ref(x) for q in ('id', 'mesh', 'x', 'body', 'hier')), kids)
    rep = json.load(open(os.path.join(src, 'report.json'))); f, at = rep['chute']['foot'], rep['shoe_at']; extra(n + '_Rotor', rep['rotor']['slots']); extra(n + '_Shoe', rep['shoe']['slots']); snd = sound()
    turn = 'GZ_MillRotorComponent "{%s}" {\n%s    }' % (C.gid(n + 'turn'), '     m_sSoundProject "%s"\n' % snd if snd else ''); fx = lambda k, at, pitch=0: child('ParticleEffectEntity', fxref(k), n + k, *at, (pitch, 0, 0), hier=False)
    shake = 'GZ_MillShakerComponent "{%s}" {\n%s    }' % (C.gid(n + 'shake'), '     m_sSoundProject "%s"\n' % snd if snd else ''); kids = static(n + '_Shoe', at, shake) + static(n + '_Rotor', (1.8, -0.30, 0), turn) + fx('GZ_Mill_Wheel', (1.8, f[1] + 0.12, f[2] + 0.02)) + fx('GZ_Mill_Outlet', (1.8, -0.10, -1.33)) + child('GenericEntity', '{F70A3289977E44EA}Prefabs/Sounds/Sources/SoundSource_WaterFall_Medium.et', n + 'sound', 1.8, -0.4, -0.9, (0, 0, 0))
    for w, k in ((n, kids), (n + '_Dry', static(n + '_Rotor', (1.8, -0.30, 0), key='dry') + static(n + '_Shoe', at, key='dry'))): C.put(BASE + w + '.et', body(w, k)); C.meta(BASE + w + '.et', 'EntityTemplateResourceClass')


def sound():
    """the clacking of the clapper (rp_sound.py)"""
    d = 'Sounds/Structures/WaterMill/'; src = os.path.join(ST, 'sound_src')
    if not os.path.exists(os.path.join(src, 'GZ_MillClapper.acp')): print('no sound yet'); return ''
    a = open(os.path.join(src, 'GZ_MillClapper.acp'), encoding='utf-8').read(); like = open(os.path.join(C.ADDON, 'Sounds/Structures/LatrineFlap/Samples/GZ_LatrineFlap_Open.wav.meta'), encoding='utf-8').read()
    for f in sorted(os.listdir(src)):
        if f.endswith('.wav'): w = d + 'Samples/' + f; C.put(w + '.meta', re.sub(r'Name "[^"]+"', 'Name "%s"' % C.ref(w), like, count=1)); shutil.copyfile(os.path.join(src, f), os.path.join(C.EN, w)); a = a.replace('@%s@' % f, C.ref(w))
    assert '@' not in a; C.put(d + 'GZ_MillClapper.acp', a); C.meta(d + 'GZ_MillClapper.acp', 'AudioProjectResourceClass'); return C.ref(d + 'GZ_MillClapper.acp')


def extra(m, slots=('ClayCompound_Wood', 'ClayCompound_WoodEnd', 'ClayCompound_Slab')):
    """a model of rp_extra.py: no collider"""
    fbx = os.path.join(ST, 'build', m + '.fbx')
    C.xob_meta(BASE + m + '.xob', m, [(q, emat(q)) for q in slots], [], 0, False); shutil.copyfile(fbx, os.path.join(C.EN, BASE + m + '.fbx'))


def static(m, at, more='', key=''):
    """a model as child, without a prefab of its own"""
    g = lambda q: C.gid(m + key + q); return '  GenericEntity {\n   ID "%s"\n   components {\n    MeshObject "{%s}" {\n     Object "%s"\n    }\n    Hierarchy "{%s}" {\n    }\n%s   }\n   coords %s\n  }\n' % (g('kid'), g('mesh'), C.ref(BASE + m + '.xob'), g('hier'), '    %s\n' % more if more else '', C.num(at[0], at[2], at[1]))


def stage():
    shutil.rmtree(C.EN, ignore_errors=True)
    for n, p in pieces().items():
        fbx = os.path.join(ST, 'build', n + '.fbx'); x = BASE + n + '.xob'; mesh = os.path.exists(fbx); comps = ''
        if mesh:
            rep = json.load(open(fbx[:-4] + '.json')); C.xob_meta(x, n, [(m, emat(m)) for m in rep['slots']], [(c, [WOOD]) for c in rep['colliders']], 0, False); shutil.copyfile(fbx, os.path.join(C.EN, BASE + n + '.fbx'))
            comps = '  MeshObject "{%s}" {\n   Object "%s"\n  }\n  RigidBody "{%s}" {\n   LayerPreset "BuildingFireView"\n   SimState Collision\n   ModelGeometry 1\n  }\n' % (C.gid(n + 'mesh'), C.ref(x), C.gid(n + 'body'))
        kids = ''
        for i, (m, sx, sy, top, size, yaw, pt, ro) in enumerate(p.get('stones', [])): L, H, ref, _ = STONES[m]; s = size / L; kids += child('GenericEntity', ref, '%sstone%d' % (n, i), sx, sy, top - H * s, (pt, yaw, ro), s)
        for i, (ref, ex, ey, ez) in enumerate(p.get('effects', [])): kids += child('ParticleEffectEntity', ref, '%sfx%d' % (n, i), ex, ey, ez, (0, 0, 0))
        t = 'GenericEntity {\n ID "%s"\n components {\n%s  Hierarchy "{%s}" {\n  }\n }\n%s}' % (C.gid(n + 'id'), comps, C.gid(n + 'hier'), ' {\n' + kids + ' }\n' if kids else ''); C.put(BASE + n + '.et', t); C.meta(BASE + n + '.et', 'EntityTemplateResourceClass')
    mill()
    fs = files(); ids = [re.search(r'Name "\{(\w+)', open(os.path.join(C.EN, f), encoding='utf-8').read()).group(1) for f in fs if f.endswith('.meta')]; assert len(set(ids)) == len(ids); print('staged', len(fs), 'files')


files = lambda: [os.path.relpath(os.path.join(a, f), C.EN).replace('\\', '/') for a, _, c in os.walk(C.EN) for f in c]
if sys.argv[1:2] == ['install']:
    pick = {'sounds': lambda f: f.startswith('Sounds/'), 'textures': lambda f: '.edds.meta' in f or f.endswith('.tif'), 'materials': lambda f: f.endswith(('.xob.meta', '.emat', '.emat.meta')), 'models': lambda f: f.endswith('.fbx'), 'prefabs': lambda f: f.endswith(('.et', '.et.meta'))}[sys.argv[2]]
    for f in sorted(filter(pick, files()), key=lambda f: (not f.endswith('.meta'), f)): t = os.path.join(C.ADDON, f); os.makedirs(os.path.dirname(t), exist_ok=True); shutil.copyfile(os.path.join(C.EN, f), t); print(f)
else: stage()

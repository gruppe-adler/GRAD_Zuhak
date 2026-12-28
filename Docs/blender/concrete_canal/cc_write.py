"""Engine files of the concrete canal (cc_masks.py, cc_build.py): textures' metas, material, .xob.meta, prefabs, FBX.
  python cc_write.py                                               stage only, into ~/Documents/Shashpul_concrete_canal/engine
  python cc_write.py install textures|materials|models|prefabs     one step into the addon, in this order; materials once the .edds files are there, prefabs once the .xob files are there"""
import json, os, re, shutil, sys
HERE = os.path.dirname(os.path.abspath(__file__)); sys.dont_write_bytecode = True; sys.path[:0] = [HERE, os.path.join(HERE, '..', 'clay_houses')]
import ch_write as C
from cc_profile import PIECES, CORNERS, SPECIAL
ST = os.path.join(os.path.expanduser('~'), 'Documents', 'Shashpul_concrete_canal'); B = os.path.join(ST, 'build'); C.EN = os.path.join(ST, 'engine'); BASE = 'Prefabs/Structures/Irrigation/ConcreteCanal/'; D = BASE + 'Data/'; N = 'GZ_ConcreteCanal'; GEN = 'Prefabs/WEGenerators/Water/GZ_ConcreteCanalGenerator.et'
CONC = '{1A05231C3FD1627A}Common/Materials/Game/concrete.gamemat'; own = C.gid; C.gid = lambda s: own('concretecanal:' + s); MO = 'Prefabs/Structures/Mosque_01/_Layers/MosqueV5Layer_'
# UV set 1 is in metres; tile = metres one picture covers. All scans give at least 1024 pixels per metre
LAYERS = [dict(bcr=MO + 'Concrete_BCR', nmo=MO + 'Concrete_NMO', tile=1.7, color=(0.88, 0.90, 0.92), rel=0.6),              # the cast face, weathered grey
          dict(bcr=MO + 'ConcreteDark_BCR', nmo=MO + 'Concrete_NMO', tile=1.7, color=(0.60, 0.61, 0.50), rel=0.6),                    # wet and stained
          dict(bcr=MO + 'Concrete_BCR', nmo=MO + 'Concrete_NMO', tile=0.8, color=(1.0, 0.97, 0.90), rel=1),                         # broken: the stones in the concrete show
          dict(bcr='Prefabs/Rocks/Cliffs/_Layers/CliffLayer_SandCream_BCR', nmo='Prefabs/Rocks/Cliffs/_Layers/CliffLayer_Sand_NMO', tile=1.9, color=(0.70, 0.62, 0.52), rel=1)]      # silt and dust


def material():
    s = 'MatPBRMulti {\n SurfaceProperties "%s"\n UVSrcGlobalMaps "UV set 2"\n UVSrcGlobNormal "UV set 2"\n MaskMap "%s"\n GlobalNMOMap "%s"\n GlobalLayerGlobalAO 0.7\n DirtOpacity 0\n' % (CONC, C.ref(D + N + '_MASK.edds'), C.ref(D + N + '_NMO.edds'))
    for k, l in enumerate(LAYERS, 1):
        if k > 1: s += ' Enabled_%d 1\n' % k
        s += ' Color_%d %s 1\n BCR_%d "%s"\n NMO_%d "%s"\n UVTransform_%d MatUVTransform "{%s}" {\n  TilingU %.4f\n  TilingV %.4f\n }\n DetNormal_%d %g\n Roughness_%d 1\n Metalness_%d 0\n' % (k, ' '.join('%g' % c for c in l['color']), k, C.guid_of(l['bcr']), k, C.guid_of(l['nmo']), k, C.gid('uv%d' % k), 1 / l['tile'], 1 / l['tile'], k, l['rel'], k, k)
    return s + '}'


def stage():
    shutil.rmtree(C.EN, ignore_errors=True)
    for k in ('MASK', 'NMO'): C.texture(os.path.join(B, '%s_%s.tif' % (N, k)), D + '%s_%s' % (N, k), k)
    C.put(D + N + '.emat', material()); C.meta(D + N + '.emat', 'EMATResourceClass')
    for n in [*PIECES, *CORNERS, *SPECIAL, N + '_Foot']:
        x = BASE + n + '.xob'; C.xob_meta(x, n, [(N, C.ref(D + N + '.emat'))], [('UTM_%s_Concrete' % n, [CONC])], 0, False); shutil.copyfile(os.path.join(B, n + '.fbx'), os.path.join(C.EN, BASE + n + '.fbx'))
        C.put(BASE + n + '.et', 'GenericEntity {\n ID "%s"\n components {\n  MeshObject "{%s}" {\n   Object "%s"\n  }\n  RigidBody "{%s}" {\n   LayerPreset "BuildingFireView"\n   SimState Collision\n   ModelGeometry 1\n  }\n  Hierarchy "{%s}" {\n  }\n }\n}' % (C.gid(n + 'id'), C.gid(n + 'mesh'), C.ref(x), C.gid(n + 'body'), C.gid(n + 'hier'))); C.meta(BASE + n + '.et', 'EntityTemplateResourceClass')
    C.put(GEN, 'GZ_ConcreteCanalGeneratorEntity {\n ID "%s"\n coords 0 0 0\n}' % C.gid('generator')); C.meta(GEN, 'EntityTemplateResourceClass')
    fs = files(); ids = [re.search(r'Name "\{(\w+)', open(os.path.join(C.EN, f), encoding='utf-8').read()).group(1) for f in fs if f.endswith('.meta')]; assert len(set(ids)) == len(ids); print('staged', len(fs), 'files; generator', C.ref(GEN))
    for n in [*PIECES, *CORNERS, *SPECIAL, N + '_Foot']: print('"%s"' % C.ref(BASE + n + '.et'))


files = lambda: [os.path.relpath(os.path.join(a, f), C.EN).replace('\\', '/') for a, _, c in os.walk(C.EN) for f in c]
if sys.argv[1:2] == ['install']:
    pick = {'textures': lambda f: '.edds.meta' in f or f.endswith('.tif'), 'materials': lambda f: f.endswith(('.xob.meta', '.emat', '.emat.meta')), 'models': lambda f: f.endswith('.fbx'), 'prefabs': lambda f: f.endswith(('.et', '.et.meta'))}[sys.argv[2]]
    for f in sorted(filter(pick, files()), key=lambda f: (not f.endswith('.meta'), f)): t = os.path.join(C.ADDON, f); os.makedirs(os.path.dirname(t), exist_ok=True); shutil.copyfile(os.path.join(C.EN, f), t); print(f)
elif __name__ == '__main__': stage()

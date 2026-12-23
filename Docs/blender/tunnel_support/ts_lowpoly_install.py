"""Puts the models of ts_lowpoly.py into the addon. Run the steps in this order, with the Workbench open:
  python ts_lowpoly_install.py <build folder> backup      copies of everything the other steps touch, beside the build folder
  python ts_lowpoly_install.py <build folder> textures    normal maps and their metas; wait until the .edds are there
  python ts_lowpoly_install.py <build folder> materials   one GlobalNMOMap line in each wood emat, nothing else changes
  python ts_lowpoly_install.py <build folder> models      the FBX
Metas, GUIDs, slots, colliders and prefabs stay as they are."""
import glob, json, os, re, shutil, sys

import ts_install as I

BUILD, STEP = sys.argv[1], sys.argv[2]
INFO = {os.path.basename(p)[:-5]: json.load(open(p)) for p in sorted(glob.glob(os.path.join(BUILD, 'TT_Sup_*.json')))}
TEX, DATA = os.path.join(I.ASSETS, 'Textures'), os.path.join(I.ASSETS, 'Data')


def wood(info):
    return [m for m in info['materials'] if m.endswith(('_WoodA', '_WoodB'))]


def stem(info):
    return 'TT_Sup_%s_NMO' % info['mask']


def read(p):
    return open(p, encoding='utf-8').read()


def backup():
    out = os.path.join(os.path.dirname(os.path.abspath(BUILD)), 'installed_before')
    assert not os.path.exists(out), 'there is a backup already: ' + out
    os.makedirs(out)
    for name, info in INFO.items():
        for p in [os.path.join(I.ASSETS, name + e) for e in ('.fbx', '.xob', '.xob.meta')] + [os.path.join(DATA, m + '.emat') for m in wood(info)]:
            shutil.copy2(p, out)
    print(len(os.listdir(out)), 'files in', out)


def textures():
    for info in INFO.values():
        rel = '%s/Textures/%s.edds' % (I.ASSET_REL, stem(info))
        I.write(os.path.join(TEX, stem(info) + '.edds.meta'), I.meta(rel, 'TIFFResourceClass', I.texture_confs('TextureNType')), keep=True)
        shutil.copy2(os.path.join(BUILD, info['model'] + '_NMO.tif'), os.path.join(TEX, stem(info) + '.tif'))
        print('texture', stem(info))


def materials():
    for info in INFO.values():
        assert os.path.exists(os.path.join(TEX, stem(info) + '.edds')), 'no .edds yet: ' + stem(info)
    for info in INFO.values():
        for m in wood(info):
            p = os.path.join(DATA, m + '.emat')
            text = re.sub(r' GlobalNMOMap "[^"]*"\n', '', read(p))
            new, n = re.subn(r'( MaskMap "[^"]*"\n)', lambda k: k.group(1) + ' GlobalNMOMap "%s"\n' % I.own(stem(info)), text)
            assert n == 1, p
            I.write(p, new)
            print('emat', m)


def models():
    """The Workbench names one MeshParam per model, whatever its LODs: the metas need no change, only a check"""
    for name, info in INFO.items():
        text = read(os.path.join(I.ASSETS, name + '.xob.meta'))
        assert re.findall(r'SourceMaterial "([^"]+)"', text) == info['materials'], (name, 'slots differ')
        assert set(re.findall(r'GeometryParam (\S+) \{', text)) == {c for c, _ in info['colliders']}, (name, 'colliders differ')
    for name, info in INFO.items():
        shutil.copy2(os.path.join(BUILD, name + '.fbx'), os.path.join(I.ASSETS, name + '.fbx'))
        print('model', name, info['lods'])


{'backup': backup, 'textures': textures, 'materials': materials, 'models': models}[STEP]()

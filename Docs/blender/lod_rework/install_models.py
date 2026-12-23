"""Puts rebuilt models into the addon: rock crawl pieces (tunnel_rock/rock_lowpoly.py) and reduced props (reduce_model.py).
  python install_models.py <staging> backup      copies of everything the other steps touch, in <staging>/installed_before
  python install_models.py <staging> props       FBX only, their textures and materials stay
  python install_models.py <staging> textures    rock normal maps and metas; then wait for the .edds (Workbench open)
  python install_models.py <staging> materials   one GlobalNMOMap line in each rock emat, nothing else changes
  python install_models.py <staging> rock        the rock FBX, last
Metas of the models, GUIDs, slots, colliders and prefabs stay as they are."""
import glob, json, os, re, shutil, sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'tunnel_support'))
import ts_install as I

STAGING, STEP = sys.argv[1], sys.argv[2]
# not installed: deleted models, and the two gate walls whose ends no longer meet the next wall exactly
SKIP = {'Bamiyan_CookingPot_StoneFire', 'Bamiyan_GrainStack_Mud', 'Bamiyan_Haystack_01', 'Bamiyan_Haystack_02', 'DirtWall_01_Gate', 'DirtWall_01_GateWide'}
TT = os.path.join(I.ADDON, 'Assets', 'Tunnels', 'TT')


def infos(kind):
    return [(p[:-5] + '.fbx', json.load(open(p))) for p in sorted(glob.glob(os.path.join(STAGING, kind, 'build', '*.json')))]


PROPS = [(src, os.path.join(I.ADDON, *i['fbx'].split('/')), i) for src, i in infos('props') if i['model'] not in SKIP]
ROCK = [(src, os.path.join(TT, i['model'] + '.fbx'), i) for src, i in infos('rock')]


def read(p):
    return open(p, encoding='utf-8').read()


def emats(dst):
    found = re.findall(r'AssignedMaterial "\{[0-9A-F]+\}([^"]*/TT_Rock_[^"]+\.emat)"', read(dst[:-4] + '.xob.meta'))
    assert len(found) == 2, (dst, found)
    return [os.path.join(I.ADDON, *f.split('/')) for f in found]


def nmo(info):
    return 'Assets/Tunnels/TT/Textures/%s_NMO.edds' % info['model']


def check(jobs):
    for src, dst, info in jobs:
        text = read(dst[:-4] + '.xob.meta')
        prop = 'fbx' in info
        assert set(re.findall(r'SourceMaterial "([^"]+)"', text)) == {re.sub(r'\.\d+$', '', s) for s in (info['slots'] if prop else info['materials'])}, (info['model'], 'slots differ')      # the Workbench drops .001
        if prop:
            assert set(re.findall(r'GeometryParam (\S+) \{', text)) == set(info['colliders']), (info['model'], 'colliders differ')
        assert os.path.getmtime(dst) < os.path.getmtime(src), (info['model'], 'the installed FBX is newer than the rebuilt one')


def backup():
    check(PROPS + ROCK)
    out = os.path.join(STAGING, 'installed_before')
    files = [dst[:-4] + e for _, dst, _ in PROPS + ROCK for e in ('.fbx', '.xob', '.xob.meta')] + [e for _, dst, _ in ROCK for e in emats(dst)]
    for p in files:
        to = os.path.join(out, os.path.relpath(p, I.ADDON))
        assert not os.path.exists(to), 'there is a backup already: ' + to
        os.makedirs(os.path.dirname(to), exist_ok=True)
        shutil.copy2(p, to)
    print(len(files), 'files in', out)


def copy(jobs):
    check(jobs)
    for src, dst, info in jobs:
        assert os.path.exists(os.path.join(STAGING, 'installed_before', os.path.relpath(dst, I.ADDON))), 'no backup: ' + dst
    for src, dst, info in jobs:
        shutil.copyfile(src, dst)
        print('model', info['model'], info['lods'])


def textures():
    for src, dst, info in ROCK:
        path = os.path.join(I.ADDON, *nmo(info).split('/'))
        I.write(path + '.meta', I.meta(nmo(info), 'TIFFResourceClass', I.texture_confs('TextureNType')), keep=True)
        shutil.copyfile(src[:-4] + '_NMO.tif', path[:-5] + '.tif')
        print('texture', nmo(info))


def materials():
    for _, _, info in ROCK:
        assert os.path.exists(os.path.join(I.ADDON, *nmo(info).split('/'))), 'no .edds yet: ' + nmo(info)
    for _, dst, info in ROCK:
        for p in emats(dst):
            text = re.sub(r' GlobalNMOMap "[^"]*"\n', '', read(p))
            new, n = re.subn(r'( MaskMap "[^"]*"\n)', lambda k: k.group(1) + ' GlobalNMOMap "%s"\n' % I.ref(nmo(info)), text)
            assert n == 1, p
            I.write(p, new)
            print('emat', os.path.basename(p))


{'backup': backup, 'props': lambda: copy(PROPS), 'textures': textures, 'materials': materials, 'rock': lambda: copy(ROCK)}[STEP]()

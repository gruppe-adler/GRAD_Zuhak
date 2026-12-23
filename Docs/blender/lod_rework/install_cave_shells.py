"""Puts baked cave shells (cave_shell_prep.py + ../caves/cave_shell_bake.py) into the addon in place of the installed ones.
  python install_cave_shells.py <caves staging> <step> Sump [Cleft ...]
Steps, in this order, with the Workbench open:
  backup      FBX, .xob and .xob.meta into <caves staging>/installed_before
  textures    <model>_NMO.tif, <model>_MASK.tif and their metas; then wait for the .edds
  materials   an own <model>.emat per shell (TT_Cave_Shell.emat plus baked maps), then the .xob.meta: same GUID and slots, only the
              assigned material changes
  models      the FBX, one after the other, each waiting for its .xob (a batch made the Workbench fail with "Unable to save")
The Workbench does not import while the game runs in play mode or while the world loads: run "models" again for the shells that timed out.
TT_Cave_Shell.emat stays: links, islands and other models use it."""
import os, re, shutil, sys, time

HERE = os.path.dirname(os.path.abspath(__file__))
STAGING, STEP, MODELS = sys.argv[1], sys.argv[2], ['TT_Cave_Shell_' + k for k in sys.argv[3:]]
assert MODELS, 'name the shells'
os.environ['ET6_BAKED'] = os.path.join(STAGING, 'bake')
os.environ['ET6_SHELLS'] = os.environ['ET6_DRESS'] = ''
sys.argv = ['cave_et6_install.py', '.', '-', 'list']
sys.path.insert(0, os.path.join(HERE, '..', 'caves'))
import cave_et6_install as C      # its texture metas, material text and GUID rule

MOD, BEFORE = C.MOD, os.path.join(STAGING, 'installed_before')
SHARED = re.search(r'Name "([^"]+)"', open(os.path.join(MOD, 'TT_Cave_Shell.emat.meta'), encoding='utf-8').read()).group(1)


def write(path, text):
    with open(path, 'w', encoding='utf-8', newline='\n') as f:
        f.write(text)


def backup(m):
    os.makedirs(BEFORE, exist_ok=True)
    for e in ('.fbx', '.xob', '.xob.meta'):
        assert not os.path.exists(os.path.join(BEFORE, m + e)), 'there is a backup already: ' + m
        shutil.copy2(os.path.join(MOD, m + e), BEFORE)


def textures(m):
    for suffix, text in zip(('_NMO', '_MASK'), C.texture_metas(m)):
        if not os.path.exists(os.path.join(MOD, m + suffix + '.edds.meta')):
            write(os.path.join(MOD, m + suffix + '.edds.meta'), text)
        shutil.copyfile(os.path.join(STAGING, 'bake', m, m + suffix + '.tif'), os.path.join(MOD, m + suffix + '.tif'))


def materials(m):
    for suffix in ('_NMO', '_MASK'):
        assert os.path.exists(os.path.join(MOD, m + suffix + '.edds')), 'no .edds yet: ' + m + suffix
    assert os.path.exists(os.path.join(BEFORE, m + '.xob.meta')), 'no backup: ' + m
    emat, meta = C.baked_emat(m)
    if not os.path.exists(os.path.join(MOD, m + '.emat.meta')):
        write(os.path.join(MOD, m + '.emat.meta'), meta)
    write(os.path.join(MOD, m + '.emat'), emat)
    own = re.search(r'Name "([^"]+)"', open(os.path.join(MOD, m + '.emat.meta'), encoding='utf-8').read()).group(1)
    path = os.path.join(MOD, m + '.xob.meta')
    text = open(path, encoding='utf-8').read()
    new, n = re.subn(r'(AssignedMaterial ")%s"' % re.escape(SHARED), lambda k: k.group(1) + own + '"', text)
    others = set(re.findall(r'AssignedMaterial "([^"]+)"', new)) - {own}
    assert n and all('TT_Wood.emat' in o for o in others), (m, n, others)      # NuttyPutty has a wood slot that keeps its material
    write(path, new)
    print(m, n, 'slots')


def models(m):
    assert ('%s%s.emat"' % (C.REL, m)) in open(os.path.join(MOD, m + '.xob.meta'), encoding='utf-8').read(), 'materials first: ' + m
    shutil.copyfile(os.path.join(STAGING, 'bake', m, m + '.fbx'), os.path.join(MOD, m + '.fbx'))
    t = time.time()
    xob = os.path.join(MOD, m + '.xob')
    while not (os.path.exists(xob) and os.path.getmtime(xob) >= os.path.getmtime(xob[:-4] + '.fbx')):
        assert time.time() - t < 60, 'the Workbench did not build ' + m
        time.sleep(1)
    time.sleep(3)
    print(m, 'built', os.path.getsize(xob) // 1024, 'KB')


for model in MODELS:
    {'backup': backup, 'textures': textures, 'materials': materials, 'models': models}[STEP](model)
print(STEP, 'done', len(MODELS))

"""cave_bake_apply.py - puts a baked, reduced cave model (mouthpiece or link) over the installed one: own NMO + mask + emat, same xob GUID.

  python -I cave_bake_apply.py <baked root> <model> <backup folder outside the addon> tex    textures + metas (FIRST with Workbench running: rebuild, wait for the .edds)
  python -I cave_bake_apply.py <baked root> <model> <backup folder> mat                      <model>.emat + meta (then rebuild it twice)
  python -I cave_bake_apply.py <baked root> <model> <backup folder> model                    xob.meta material assigns, then the FBX (LAST; rebuild the xob)

<baked root>\\<model>\\ holds cave_shell_bake.py's output (and, for tube pieces, cave_tube_uv.py's fbx over it plus <model>_uv.json). Everything that gets replaced is copied to the backup folder first (once). The material slots of the
xob.meta stay (removing one opens a modal dialog in Workbench); only the assigned emat changes."""
import hashlib, json, os, re, shutil, sys

HERE = os.path.dirname(os.path.abspath(__file__))
ADDON = os.path.abspath(os.path.join(HERE, '..', '..', '..'))
MOD = os.path.join(ADDON, 'Assets', 'Tunnels', 'Cave', 'Modular')
REL = 'Assets/Tunnels/Cave/Modular/'
baked, model, backup, stage = sys.argv[1:5]
src = os.path.join(baked, model)


def guid(key):
    return hashlib.md5(('SP_BAKE_' + key).encode()).hexdigest()[:16].upper()


def read(p):
    return open(p, encoding='utf-8').read().replace('\r\n', '\n')


def save(path):
    """keep the first version of a file that gets replaced"""
    if os.path.exists(path):
        os.makedirs(backup, exist_ok=True)
        to = os.path.join(backup, os.path.basename(path))
        if not os.path.exists(to):
            shutil.copy2(path, to)


def put(path, text):
    save(path)
    with open(path, 'w', encoding='utf-8', newline='\n') as f:
        f.write(text)
    print('write', os.path.basename(path))


def res(name, key):
    """{GUID}path of a resource: the one its meta already has, else a new one from the name"""
    meta = os.path.join(MOD, name + '.meta')
    if os.path.exists(meta):
        return re.search(r'Name "(\{[0-9A-F]{16}\}[^"]*)"', read(meta)).group(1)
    return '{%s}%s%s' % (guid(key), REL, name)


if stage == 'tex':
    conf = {'PC': 'A968DA7F9A1E3A3E', 'XBOX_ONE': '7F6A4D372443A88D', 'XBOX_SERIES': '065D289C7FF8B20D', 'PS4': '29DF4A6CBBABE916',
            'PS5': 'DED3C8CA8494EA99', 'HEADLESS': 'AFD658E4D0EB5FBC'}
    nmo = ['MetaFileClass {', ' Name "%s"' % res(model + '_NMO.edds', model + '.nmo'), ' Configurations {']
    for c, g in conf.items():
        nmo += ['  TIFFResourceClass %s : "{%s}Configs/System/ResourceTypes/%s/TextureNType.conf" {' % (c, g, c), '  }']
    nmo += ['  TIFFResourceClass Xbox : PC {', '  }', ' }', '}']
    mask = re.sub(r' Name "[^"]*"', ' Name "%s"' % res(model + '_MASK.edds', model + '.mask'), read(os.path.join(MOD, 'TT_Shell_MASK.edds.meta')), count=1)
    for suf, meta in (('_NMO', '\n'.join(nmo)), ('_MASK', mask)):
        put(os.path.join(MOD, model + suf + '.edds.meta'), meta)
        save(os.path.join(MOD, model + suf + '.tif'))
        shutil.copy2(os.path.join(src, model + suf + '.tif'), os.path.join(MOD, model + suf + '.tif'))
        print('copy ', model + suf + '.tif')
elif stage == 'mat':
    new = ' MaskMap "%s"\n GlobalNMOMap "%s"\n GlobalLayerGlobalAO %s\n' % (
        res(model + '_MASK.edds', model + '.mask'), res(model + '_NMO.edds', model + '.nmo'), os.environ.get('CAVE_GLOBAL_AO', '0.6'))
    emat, n = re.subn(r' MaskMap "[^"]*"\n', lambda m: new, read(os.path.join(MOD, 'TT_Cave_Shell.emat')), count=1)
    assert n == 1
    uvj = os.path.join(src, model + '_uv.json')                   # cave_tube_uv.py's sleeve wrap: whole tiling numbers per layer, or the wrap shows a seam
    if os.path.exists(uvj):
        for k, t in json.load(open(uvj))['tiles'].items():
            i = k.split('_')[1]
            emat, n = re.subn(r'(UVTransform_%s MatUVTransform "\{[0-9A-F]+\}" \{\n  TilingU )[0-9.]+(\n  TilingV )[0-9.]+' % i, lambda m: m.group(1) + str(t) + m.group(2) + str(t), emat)
            assert n == 1, k
        print('tiles per turn', json.load(open(uvj))['tiles'])
    emat_res = res(model + '.emat', model + '.emat')
    meta = re.sub(r' Name "[^"]*"', ' Name "%s"' % emat_res, read(os.path.join(MOD, 'TT_Cave_Shell.emat.meta')), count=1)
    put(os.path.join(MOD, model + '.emat.meta'), meta)
    put(os.path.join(MOD, model + '.emat'), emat)
elif stage == 'model':
    p = os.path.join(MOD, model + '.xob.meta')
    emat_res = res(model + '.emat', model + '.emat')
    assert os.path.exists(os.path.join(MOD, model + '.emat')), 'run the mat stage first'
    text, n = re.subn(r'AssignedMaterial "[^"]*"', 'AssignedMaterial "%s"' % emat_res, read(p))
    assert n > 0
    put(p, text)
    fbx = os.path.join(MOD, model + '.fbx')
    save(fbx)
    shutil.copy2(os.path.join(src, model + '.fbx'), fbx)
    print('copy ', model + '.fbx', '(%d material slots)' % n)
else:
    sys.exit('tex, mat or model')

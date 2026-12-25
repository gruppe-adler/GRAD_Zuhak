"""Installs a result of cave_reduce.py into the addon, in the order the running Workbench needs (textures and metas first, then the
emat, the FBX last). Originals are copied to <backup folder> first (outside the addon).
  python -I cave_reduce_install.py <result folder> <model name> <backup folder> [--dry]
Does: <model>_NMO.tif + a new NMO .edds.meta (TextureNType, new GUID) next to the MASK; <model>_MASK.tif replaced (its meta and GUID stay);
the emat gets GlobalNMOMap and GlobalLayerGlobalAO; the FBX is replaced (xob.meta stays: the slot names are the same)."""
import hashlib, os, re, shutil, sys, time

HERE = os.path.dirname(os.path.abspath(__file__))
ADDON = os.path.abspath(os.path.join(HERE, '..', '..', '..'))
CAVE = os.path.join(ADDON, 'Assets', 'Tunnels', 'Cave')
res, name, backup = sys.argv[1:4]
dry = '--dry' in sys.argv
src = os.path.join(res, name)
bk = os.path.join(backup, name)
GLOBAL_AO = os.environ.get('CAVE_GLOBAL_AO', '0.6')

emat = os.path.join(CAVE, 'Data', name + '.emat')
nmo_res = 'Assets/Tunnels/Cave/%s_NMO.edds' % name
guid = hashlib.md5(('GZ_CAVE_NMO_' + name).encode()).hexdigest()[:16].upper()
CONF = {'PC': 'A968DA7F9A1E3A3E', 'XBOX_ONE': '7F6A4D372443A88D', 'XBOX_SERIES': '065D289C7FF8B20D', 'PS4': '29DF4A6CBBABE916',
        'PS5': 'DED3C8CA8494EA99', 'HEADLESS': 'AFD658E4D0EB5FBC'}
meta = ['MetaFileClass {', ' Name "{%s}%s"' % (guid, nmo_res), ' Configurations {']
for c in ('PC', 'XBOX_ONE', 'XBOX_SERIES', 'PS4', 'PS5', 'HEADLESS'):
    meta.append('  TIFFResourceClass %s : "{%s}Configs/System/ResourceTypes/%s/TextureNType.conf" {' % (c, CONF[c], c))
    meta.append('  }')
meta += ['  TIFFResourceClass Xbox : PC {', '  }', ' }', '}']
meta = '\n'.join(meta)

txt = open(emat, encoding='utf-8').read()
if 'GlobalNMOMap' in txt:
    new_txt = re.sub(r' GlobalNMOMap "[^"]*"\n', ' GlobalNMOMap "{%s}%s"\n' % (guid, nmo_res), txt)
else:
    new_txt = re.sub(r'( MaskMap "[^"]*"\n)', r'\1 UVSrcGlobNormal "UV set 2"\n GlobalNMOMap "{%s}%s"\n GlobalLayerGlobalAO %s\n' % (guid, nmo_res, GLOBAL_AO), txt, count=1)
assert new_txt != txt, 'emat unchanged: no MaskMap line?'

steps = [
    ('copy', os.path.join(src, name + '_NMO.tif'), os.path.join(CAVE, name + '_NMO.tif')),
    ('write', meta, os.path.join(CAVE, name + '_NMO.edds.meta')),
    ('copy', os.path.join(src, name + '_MASK.tif'), os.path.join(CAVE, name + '_MASK.tif')),
    ('wait_edds', os.path.join(CAVE, name + '_NMO.edds'), None),
    ('write', new_txt, emat),
    ('copy', os.path.join(src, name + '.fbx'), os.path.join(CAVE, name + '.fbx')),
]
os.makedirs(bk, exist_ok=True)
for f in (name + '.fbx', name + '_MASK.tif', name + '_MASK.edds', name + '.xob', 'Data/' + name + '.emat'):
    p = os.path.join(CAVE, f)
    if os.path.exists(p):
        d = os.path.join(bk, f.replace('/', '__') + '.bak')
        print('backup', f, '->', d)
        if not dry and not os.path.exists(d):
            shutil.copy2(p, d)
for kind, a, b in steps:
    if kind == 'copy':
        print('copy', os.path.basename(a), '->', b)
        if not dry:
            shutil.copy2(a, b)
    elif kind == 'write':
        print('write', b)
        if not dry:
            open(b, 'w', encoding='utf-8', newline='\n').write(a)
    else:
        print('wait for', a, '(a running Workbench builds it; without one it appears when Workbench next starts)')
        if not dry:
            for _ in range(180):
                if os.path.exists(a) and os.path.getmtime(a) > time.time() - 600:
                    break
                time.sleep(2)
            else:
                print('  NOT built after 6 minutes: continuing anyway, check the Workbench log for "Failed to load"')
print('done' + (' (dry run)' if dry else ''))

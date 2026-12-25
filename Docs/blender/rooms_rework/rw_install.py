"""Install a reworked room (rw_room.py staging) into the addon (plain Python, no Blender).
  python Docs/blender/rooms_rework/rw_install.py <staging dir> <phase> [room ...]
phases, in this order (a running Workbench imports new files by itself: textures first, wait for their .edds, then the
material and the meta, the FBX last; then wb_resources 'rebuild' on each file):
  tex     Assets/Tunnels/TT/Data/<room>_NMO.tif + _MASK.tif (+ .edds.meta): the baked global normal / AO and the layer mask
  emat    Assets/Tunnels/TT/Data/<room>.emat (+ .meta): MatPBRMulti, earth + fresh earth (R) + floor grit (G) + soot (B)
  meta    Assets/Tunnels/TT/<room>.xob.meta: only the TT_Earth MaterialAssign is pointed at the room's emat, the rest is kept
  fbx     Assets/Tunnels/TT/<room>.fbx
Every file that is replaced is copied first to <staging dir>/install_backup/<time>/ (outside the addon). The prefab, its
probe, lamp and TT_Pow child are not touched. GUIDs of new files come from the path (md5), so a rerun keeps them.
  restore <time>: puts the backed-up files of that run back"""
import hashlib, os, re, shutil, sys, time

HERE = os.path.dirname(os.path.abspath(__file__))
ADDON = os.path.abspath(os.path.join(HERE, '..', '..', '..'))
REL_TT = 'Assets/Tunnels/TT'
REL_DATA = 'Assets/Tunnels/TT/Data'
exec(compile(open(os.path.join(HERE, 'rw_layers.py'), encoding='utf-8').read(), 'rw_layers.py', 'exec'))
PLATFORMS = ('XBOX_ONE', 'XBOX_SERIES', 'PS4', 'PS5', 'HEADLESS')
TEX_CONF = {'NMO': 'TextureNType', 'MASK': 'TextureMask'}
TEX_CONF_GUIDS = {
    'TextureNType': {'PC': 'A968DA7F9A1E3A3E', 'XBOX_ONE': '7F6A4D372443A88D', 'XBOX_SERIES': '065D289C7FF8B20D', 'PS4': '29DF4A6CBBABE916',
                     'PS5': 'DED3C8CA8494EA99', 'HEADLESS': 'AFD658E4D0EB5FBC'},
    'TextureMask': {'PC': '2231C67ACC4BB0AC', 'XBOX_ONE': '3B78A666261DD8B4', 'XBOX_SERIES': '9A79E1F659B378E7', 'PS4': '5CB64ED6EEBDE368',
                    'PS5': '64796311C22F7B3C', 'HEADLESS': '0B025DFAF55852CD'}}
STAMP = time.strftime('%Y%m%d_%H%M%S')


def guid(key):
    return hashlib.md5(('rooms_rework:' + key).encode()).hexdigest()[:16].upper()


def addon_path(rel):
    return os.path.join(ADDON, rel.replace('/', os.sep))


def backup(stage, path):
    if not os.path.exists(path):
        return
    dst = os.path.join(stage, 'install_backup', STAMP, os.path.relpath(path, ADDON))
    os.makedirs(os.path.dirname(dst), exist_ok=True)
    shutil.copy2(path, dst)
    print('backed up', path, '->', dst)


def write(stage, path, text, keep=False):
    if keep and os.path.exists(path):
        print('kept', path)
        return
    backup(stage, path)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, 'w', encoding='utf-8', newline='\n') as f:
        f.write(text)
    print('wrote', path)


def tex_rel(room, kind):
    return '%s/%s_%s.edds' % (REL_DATA, room, kind)


def tex_meta(room, kind):
    rel = tex_rel(room, kind)
    conf = TEX_CONF[kind]
    L = ['MetaFileClass {', ' Name "{%s}%s"' % (guid(rel), rel), ' Configurations {']
    for p in ('PC',) + PLATFORMS:
        L += ['  TIFFResourceClass %s : "{%s}Configs/System/ResourceTypes/%s/%s.conf" {' % (p, TEX_CONF_GUIDS[conf][p], p, conf), '  }']
    L += ['  TIFFResourceClass Xbox : PC {', '  }']
    return '\n'.join(L + [' }', '}']) + '\n'


def emat_rel(room):
    return '%s/%s.emat' % (REL_DATA, room)


def emat_meta(room):
    rel = emat_rel(room)
    L = ['MetaFileClass {', ' Name "{%s}%s"' % (guid(rel), rel), ' Configurations {', '  EMATResourceClass PC {', '  }']
    for p in PLATFORMS + ('Xbox',):
        L += ['  EMATResourceClass %s : PC {' % p, '  }']
    return '\n'.join(L + [' }', '}']) + '\n'


def emat_text(room):
    """MatPBRMulti after the engine-approved cave shells (TT_Cave_Link_*.emat), with TT_Earth's own switches (no IBL, no fog,
    Cull none) so the room sits with the tunnels"""
    layers = LAYERS.get(room, LAYERS['default'])
    L = ['MatPBRMulti {', ' DielectricReflectance 0.05', ' DiffuseIBL 0 0 0 1', ' SpecularIBL 0 0 0 1', ' Ambient 0 0 0 1',
         ' Cull none', ' DisableFog 1', ' UVSrcGlobalMaps "UV set 2"', ' UVSrcGlobNormal "UV set 2"',
         ' MaskMap "{%s}%s"' % (guid(tex_rel(room, 'MASK')), tex_rel(room, 'MASK')),
         ' GlobalNMOMap "{%s}%s"' % (guid(tex_rel(room, 'NMO')), tex_rel(room, 'NMO')),
         ' GlobalLayerGlobalAO 0.7', ' DirtOpacity 0']
    for i, ly in enumerate(layers, 1):
        if i > 1:
            L.append(' Enabled_%d 1' % i)
        L += [' Color_%d %g %g %g 1' % ((i,) + tuple(ly['color'])), ' BCR_%d "%s"' % (i, ly['bcr'])]
        if ly.get('nmo'):
            L.append(' NMO_%d "%s"' % (i, ly['nmo']))
        L += [' UVTransform_%d MatUVTransform "{%s}" {' % (i, guid(room + 'uv%d' % i)), '  TilingU %d' % ly['tiling'],
              '  TilingV %d' % ly['tiling'], ' }', ' Roughness_%d %g' % (i, ly['rough']), ' Metalness_%d 0' % i]
    return '\n'.join(L + ['}']) + '\n'


def phase_tex(stage, room):
    for kind in ('NMO', 'MASK'):
        src = os.path.join(stage, '%s_%s.tif' % (room, kind))
        assert os.path.exists(src), src
        dst = addon_path(tex_rel(room, kind))[:-5] + '.tif'
        write(stage, dst[:-4] + '.edds.meta', tex_meta(room, kind), keep=True)
        backup(stage, dst)
        shutil.copy2(src, dst)
        print('copied', dst)


def phase_emat(stage, room):
    path = addon_path(emat_rel(room))
    write(stage, path + '.meta', emat_meta(room), keep=True)
    write(stage, path, emat_text(room))


def phase_meta(stage, room):
    path = addon_path('%s/%s.xob.meta' % (REL_TT, room))
    text = open(path, encoding='utf-8').read()
    own = '"{%s}%s"' % (guid(emat_rel(room)), emat_rel(room))
    pat = re.compile(r'(SourceMaterial "TT_Earth"\s*\n\s*AssignedMaterial )"[^"]*"')
    assert len(pat.findall(text)) == 1, 'expected one TT_Earth assign in ' + path
    new = pat.sub(lambda m: m.group(1) + own, text)
    if new == text:
        print('meta already points at', own)
        return
    write(stage, path, new)


def phase_fbx(stage, room):
    dst = addon_path('%s/%s.fbx' % (REL_TT, room))
    backup(stage, dst)
    shutil.copy2(os.path.join(stage, room + '.fbx'), dst)
    print('copied', dst)


def phase_restore(stage, stamp):
    root = os.path.join(stage, 'install_backup', stamp)
    for dp, _, fs in os.walk(root):
        for f in fs:
            src = os.path.join(dp, f)
            dst = os.path.join(ADDON, os.path.relpath(src, root))
            shutil.copy2(src, dst)
            print('restored', dst)


def main():
    stage, phase = sys.argv[1], sys.argv[2]
    if phase == 'restore':
        return phase_restore(stage, sys.argv[3])
    rooms = sys.argv[3:] or sorted(f[:-4] for f in os.listdir(stage) if f.endswith('.fbx'))
    for room in rooms:
        {'tex': phase_tex, 'emat': phase_emat, 'meta': phase_meta, 'fbx': phase_fbx}[phase](stage, room)


if __name__ == '__main__':
    main()

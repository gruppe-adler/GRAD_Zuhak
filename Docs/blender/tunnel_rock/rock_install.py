"""Copies the built rock crawl pieces from staging/ into the addon.
  python rock_install.py            metas, masks, materials, models, prefabs (run rock_build.py first)
  python rock_install.py build      asks the running Workbench to build them, in that order
Existing .meta files keep their GUIDs."""
import hashlib, json, os, re, shutil, socket, struct, sys, time

HERE = os.path.dirname(os.path.abspath(__file__))
ADDON = os.path.normpath(os.path.join(HERE, '..', '..', '..'))
STAGE = os.path.join(HERE, 'staging')
ASSET_REL = 'Assets/Tunnels/TT'
PREFAB_REL = 'Prefabs/Tunnels/TT'
PLATFORMS = ['PC', 'XBOX_ONE', 'XBOX_SERIES', 'PS4', 'PS5', 'HEADLESS']
MASK_CONFS = ['2231C67ACC4BB0AC', '3B78A666261DD8B4', '9A79E1F659B378E7', '5CB64ED6EEBDE368', '64796311C22F7B3C', '0B025DFAF55852CD']
exec(open(os.path.join(HERE, 'rock_layers.py'), encoding='utf-8').read())
SOIL = ('{0F4E177CBD0F9B82}Assets/_SharedData/Soil/ST_Soil_01_1m_BCR.edds',
        '{3796ACEE6478C91C}Assets/_SharedData/Soil/ST_Soil_01_1m_NMO.edds')
DIRT = '{C3691F2D8FE0234F}Common/Materials/Game/dirt.gamemat'
STONE = '{D745FD8FC67DB26A}Common/Materials/Game/stone.gamemat'


def guid(key):
    return hashlib.md5(('GZ_TT_ROCK_' + key).encode()).hexdigest()[:16].upper()


def full(rel):
    return os.path.join(ADDON, *rel.split('/'))


def read(rel):
    return open(full(rel), encoding='utf-8').read()


def write(rel, text, keep=False):
    path = full(rel)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    if keep and os.path.exists(path):
        return
    with open(path, 'w', newline='\n', encoding='utf-8') as f:
        f.write(text)


def ref(rel):
    """{GUID}path: from the resource's meta if there is one, else the GUID this script gives it"""
    if os.path.exists(full(rel) + '.meta'):
        m = re.search(r'Name "(\{[0-9A-F]{16}\}[^"]+)"', read(rel + '.meta'))
        if m:
            return m.group(1)
    return '{%s}%s' % (guid(rel), rel)


def meta(rel, cls, confs=None):
    out = ['MetaFileClass {', ' Name "{%s}%s"' % (guid(rel), rel), ' Configurations {']
    for i, p in enumerate(PLATFORMS):
        if confs:
            out += ['  %s %s : "%s" {' % (cls, p, confs[p]), '  }']
        else:
            out += ['  %s %s%s {' % (cls, p, '' if i == 0 else ' : PC'), '  }']
    out += ['  %s Xbox : PC {' % cls, '  }', ' }', '}', '']
    return '\n'.join(out)


def manifest():
    return json.load(open(os.path.join(STAGE, 'manifest.json')))


def mask(name):
    rel = '%s/Textures/%s_MASK' % (ASSET_REL, name)
    confs = {p: '{%s}Configs/System/ResourceTypes/%s/TextureMask.conf' % (i, p) for p, i in zip(PLATFORMS, MASK_CONFS)}
    write(rel + '.edds.meta', meta(rel + '.edds', 'PNGResourceClass', confs), keep=True)
    os.makedirs(os.path.dirname(full(rel)), exist_ok=True)
    shutil.copy2(os.path.join(STAGE, 'masks', name + '_MASK.png'), full(rel + '.png'))
    return ref(rel + '.edds')


def emat_names(name):
    """Two materials with the same content: one slot each for the bed and for the blocks, each under 65k triangles"""
    stem = 'TT_Rock_' + name[3:].replace('_Rock', '')
    return [stem, stem + '_B']


def emats(name, atlas, mask_ref):
    for stem in emat_names(name):
        lines = ['MatPBRMulti {', ' DiffuseIBL 0 0 0 1', ' SpecularIBL 0 0 0 1', ' Ambient 0 0 0 1', ' DisableFog 1',     # as TT_Earth
                 ' MaskMap "%s"' % mask_ref]
        for i, (key, repeat, tint) in enumerate(ROCK_LAYERS, 1):
            src = LAYER_SOURCES[key]
            bcr, nmo = SOIL if src.startswith('van:') else (ref(src + '_BCR.edds'), ref(src + '_NMO.edds'))
            if i > 1:
                lines.append(' Enabled_%d 1' % i)
            lines += [' BCR_%d "%s"' % (i, bcr), ' NMO_%d "%s"' % (i, nmo), ' Color_%d %g %g %g 1' % ((i,) + tuple(tint)),
                      ' UVTransform_%d MatUVTransform "{%s}" {' % (i, guid('%s.uv%d' % (stem, i))),
                      '  TilingU %.3f' % (atlas / repeat), '  TilingV %.3f' % (atlas / repeat), ' }']
        rel = '%s/Data/%s.emat' % (ASSET_REL, stem)
        write(rel, '\n'.join(lines + ['}', '']))
        write(rel + '.meta', meta(rel, 'EMATResourceClass'), keep=True)


def xob_meta(name, info):
    """The base piece's meta with this model's name, materials, meshes and collider"""
    text = read('%s/%s.xob.meta' % (ASSET_REL, info['base']))
    rel = '%s/%s.xob' % (ASSET_REL, name)
    own = ref(rel)
    text = re.sub(r'Name "[^"]+"', 'Name "%s"' % own, text, count=1)
    base_assigns = dict(zip(re.findall(r'SourceMaterial "([^"]+)"', text), re.findall(r'AssignedMaterial "([^"]+)"', text)))
    rock = emat_names(name)
    assigns = [('TT_Earth', base_assigns['TT_Earth']), ('TT_Ground', base_assigns['TT_Ground']),
               ('TT_Rock', ref('%s/Data/%s.emat' % (ASSET_REL, rock[0]))), ('TT_Rock2', ref('%s/Data/%s.emat' % (ASSET_REL, rock[1])))]
    block = ['   MaterialAssigns {']
    for source, assigned in assigns:
        block += ['    MaterialAssignClass "{%s}" {' % guid(name + '.slot.' + source), '     SourceMaterial "%s"' % source,
                  '     AssignedMaterial "%s"' % assigned, '    }']
    block += ['   }', '   MeshParams {']
    for i in range(len(info['tris'])):
        block += ['    MeshParam %s_LOD%d {' % (name, i), '    }']
    block += ['   }', '   GeometryParams {', '    GeometryParam UTM_%s {' % name, '     SurfaceProperties {',
              '      "%s"' % DIRT, '      "%s"' % DIRT, '      "%s"' % STONE, '     }', '     Mass 0', '     Margin 0', '    }', '   }', '']
    start, end = text.index('   MaterialAssigns {'), text.index('   Common TXOCommonClass')
    text = text[:start] + '\n'.join(block) + text[end:]
    return re.sub(r'(TXOCommonClass ")\{[0-9A-F]{16}\}(")', lambda m, n=iter(range(99)): '%s{%s}%s' % (m.group(1), guid('%s.common%d' % (name, next(n))), m.group(2)), text)


def prefab(name, info):
    text = read('%s/%s.et' % (PREFAB_REL, info['base']))
    old = re.search(r'Object "(\{[0-9A-F]{16}\}[^"]+\.xob)"', text).group(1)
    text = text.replace(old, ref('%s/%s.xob' % (ASSET_REL, name)))
    count = iter(range(99))
    text = re.sub(r'^(\s*ID )"[0-9A-F]{16}"', lambda m: '%s"%s"' % (m.group(1), guid('%s.id%d' % (name, next(count)))), text, flags=re.M)
    rel = '%s/%s.et' % (PREFAB_REL, name)
    write(rel, text)
    write(rel + '.meta', meta(rel, 'EntityTemplateResourceClass'), keep=True)


def install():
    for name, info in manifest().items():
        emats(name, info['atlas'], mask(name))
        write('%s/%s.xob.meta' % (ASSET_REL, name), xob_meta(name, info))      # meta first: the FBX triggers the import
        shutil.copy2(os.path.join(STAGE, name + '.fbx'), full('%s/%s.fbx' % (ASSET_REL, name)))
        prefab(name, info)
        print('installed', name, info['tris'], 'tris')


def build():
    src = open(os.path.join(ADDON, 'Docs', 'blender', 'red_city_castle', 'rebuild_wb.py')).read()
    scope = {'socket': socket, 'struct': struct, 'json': json, 'os': os, 'sys': sys, 'time': time}
    exec(src[src.index('def pascal'):src.index('def files')], scope)
    call = scope['call']

    def run(source, built=None):
        path = full(source)
        call('EMCP_WB_Resources', action='rebuild', path=source)
        if not built:
            print(source, 'asked')
            return True
        out = full(built)
        fresh = lambda: os.path.exists(out) and os.path.getmtime(out) >= os.path.getmtime(path) - 1
        end = time.time() + 90
        while time.time() < end and not fresh():
            time.sleep(1)
        print(source, 'ok' if fresh() else 'NOT BUILT', flush=True)
        return fresh()

    names = list(manifest())
    for name in names:
        run('%s/Textures/%s_MASK.png' % (ASSET_REL, name), '%s/Textures/%s_MASK.edds' % (ASSET_REL, name))
    for name in names:
        for stem in emat_names(name):
            run('%s/Data/%s.emat' % (ASSET_REL, stem))
    for name in names:
        run('%s/%s.fbx' % (ASSET_REL, name), '%s/%s.xob' % (ASSET_REL, name))
    for name in names:
        run('%s/%s.et' % (PREFAB_REL, name))


if __name__ == '__main__':
    build() if sys.argv[1:] == ['build'] else install()

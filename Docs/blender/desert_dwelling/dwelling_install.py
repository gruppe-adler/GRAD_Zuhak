"""Copies the cleaned desert dwelling into the addon. Writes only under Assets/Desert/Dwelling and
Prefabs/Desert/Dwelling. Same meta / emat pattern as tunnel_support/ts_install.py (GUIDs: md5 of a fixed key,
the Workbench keeps the metas it already has).

  python dwelling_install.py textures   staging/textures/*.tif -> Assets/.../Textures/*.edds (+ metas), one emat per BCR/NMO pair
  python dwelling_install.py models      staging/DW_*.fbx -> Assets/.../Models/ (+ .xob.meta with material assigns)

Run dwelling_clean.py / dwelling_build.py (and dwelling_tiling.py for the tiling sets) first. The Workbench
makes the .edds and .xob from the .edds.meta / FBX when the resource database rebuilds - same as ts_install,
no wb_resources call from here. Models' material slots are taken from staging/manifest.json ('slots' per part,
written by dwelling_build.py; falls back to the single 'DW_Atlas' slot of the cleaned Tripo parts).
"""
import hashlib, json, os, re, shutil, sys

ADDON = r"C:\Users\nomisum\Documents\my games\ArmaReforgerWorkbench\addons\Shashpul"
STAGE = os.path.join(ADDON, 'Docs', 'blender', 'desert_dwelling', 'staging')
ASSET_REL = 'Assets/Desert/Dwelling'
PREFAB_REL = 'Prefabs/Desert/Dwelling'
ASSETS = os.path.join(ADDON, *ASSET_REL.split('/'))
PREFABS = os.path.join(ADDON, *PREFAB_REL.split('/'))
PLATFORMS = ['PC', 'XBOX_ONE', 'XBOX_SERIES', 'PS4', 'PS5', 'HEADLESS']


def guid(key):
    return hashlib.md5(('GZ_DW_' + key).encode()).hexdigest()[:16].upper()


def write(path, text, keep=False):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    if keep and os.path.exists(path):
        return
    with open(path, 'w', newline='\n', encoding='utf-8') as f:
        f.write(text)


def ref(rel):
    """{GUID}path of a resource: from its meta if the Workbench has one, else the GUID this script gives it"""
    meta = os.path.join(ADDON, *rel.split('/')) + '.meta'
    if os.path.exists(meta):
        m = re.search(r'Name "(\{[0-9A-F]{16}\}[^\"]+)"', open(meta, encoding='utf-8').read())
        if m:
            return m.group(1)
    return '{%s}%s' % (guid(rel), rel)


def meta(rel, cls, confs=None):
    out = ['MetaFileClass {', ' Name "%s"' % ('{%s}%s' % (guid(rel), rel)), ' Configurations {']
    for i, p in enumerate(PLATFORMS):
        if confs:
            out += ['  %s %s : "%s" {' % (cls, p, confs[p]), '  }']
        else:
            out += ['  %s %s%s {' % (cls, p, '' if i == 0 else ' : PC'), '  }']
    out += ['  %s Xbox : PC {' % cls, '  }', ' }', '}', '']
    return '\n'.join(out)


def texture_confs(kind):
    ids = {'TextureColorMap': ['EAB5DE3219F9CBA8', '91D862F89991BFBE', '5FEAED1642ECE679', '12273E1A0928F0C4', '531A0D167B1ABD97', 'BEAF5CD0C438676E'],
           'TextureNType': ['A968DA7F9A1E3A3E', '7F6A4D372443A88D', '065D289C7FF8B20D', '29DF4A6CBBABE916', 'DED3C8CA8494EA99', 'AFD658E4D0EB5FBC']}[kind]
    return {p: '{%s}Configs/System/ResourceTypes/%s/%s.conf' % (i, p, kind) for p, i in zip(PLATFORMS, ids)}


def textures():
    src = os.path.join(STAGE, 'textures')
    tex = os.path.join(ASSETS, 'Textures')
    os.makedirs(tex, exist_ok=True)
    for f in sorted(os.listdir(src)) if os.path.isdir(src) else []:
        if not f.endswith(('.tif', '.png')):
            continue
        stem = f[:-4]
        rel = '%s/Textures/%s.edds' % (ASSET_REL, stem)
        write(os.path.join(tex, stem + '.edds.meta'),
              meta(rel, 'TIFFResourceClass', texture_confs('TextureNType' if stem.endswith('_NMO') else 'TextureColorMap')), keep=True)
        shutil.copy2(os.path.join(src, f), os.path.join(tex, f))
        print('texture', stem)
    write(os.path.join(tex, 'LICENSE.txt'),
          'DW_Atlas: Tripo AI export (the user\'s download), re-packed to BCR / NMO by Docs/blender/desert_dwelling/dwelling_clean.py.\n'
          'DW_Rock026 / DW_Ground087 / DW_Ground098: ambientCG (https://ambientcg.com), CC0 1.0, '
          're-packed by Docs/blender/desert_dwelling/dwelling_tiling.py.\n')
    materials()


def materials():
    """One emat per BCR/NMO pair for the dwelling parts and tiling sets (both like TT_Earth:
    no IBL contribution, fog off - the dwelling sits inside / at the mouth of a cave)."""
    for name in sorted(set(f[:-8] for f in os.listdir(os.path.join(ASSETS, 'Textures'))
                           if f.endswith(('_BCR.tif', '_NMO.tif')))) if os.path.isdir(os.path.join(ASSETS, 'Textures')) else []:
        tiling = 1
        if name != 'DW_Atlas':          # the tiling sets: about 1.5 m per repeat (2K rock / ground)
            tiling = 1.5
        lines = ['MatPBRBasic {', ' DiffuseIBL 0 0 0 1', ' SpecularIBL 0 0 0 1', ' Ambient 0 0 0 1',
                 ' Color 0.9 0.85 0.78 1', ' MetalnessScale 0', ' DielectricReflectance 0.05', ' DisableFog 1']
        if name == 'DW_Atlas':
            lines.append(' Cull none')
        lines += [' BCRMap "%s"' % ref('%s/Textures/%s_BCR.edds' % (ASSET_REL, name)),
                  ' NMOMap "%s"' % ref('%s/Textures/%s_NMO.edds' % (ASSET_REL, name))]
        if tiling != 1:
            lines += [' GlobalMapsUVTransform MatUVTransform "{%s}" {' % guid(name + '.uv'),
                      '  TilingU %.3f' % (1.0 / tiling), '  TilingV %.3f' % (1.0 / tiling), ' }']
        write(os.path.join(ASSETS, 'Data', name + '.emat'), '\n'.join(lines + ['}', '']))
        write(os.path.join(ASSETS, 'Data', name + '.emat.meta'),
              meta('%s/Data/%s.emat' % (ASSET_REL, name), 'EMATResourceClass'), keep=True)
        print('emat', name)


def models():
    src = STAGE
    models = os.path.join(ASSETS, 'Models')
    os.makedirs(models, exist_ok=True)
    manifest = json.load(open(os.path.join(src, 'manifest.json'))) if os.path.exists(os.path.join(src, 'manifest.json')) else {}
    for f in sorted(os.listdir(src)) if os.path.isdir(src) else []:
        if not f.endswith('.fbx'):
            continue
        name = f[:-4]
        rel = '%s/Models/%s.xob' % (ASSET_REL, name)
        slots = manifest.get(name, {}).get('slots', ['DW_Atlas'])   # dwelling_build parts carry their own slot names
        assigns = []
        for slot in slots:
            assigns += ['    MaterialAssignClass "{%s}" {' % guid(name + '.slot.' + slot),
                        '     SourceMaterial "%s"' % slot,
                        '     AssignedMaterial "%s"' % ref('%s/Data/%s.emat' % (ASSET_REL, slot)), '    }']
        o = ['MetaFileClass {', ' Name "%s"' % ('{%s}%s' % (guid(rel), rel)), ' Configurations {', '  FBXResourceClass PC {',
             '   ExportSceneHierarchy 1', '   MaterialAssigns {'] + assigns + [
             '   }', '   MeshParams {', '    MeshParam %s_LOD0 {' % name, '    }', '   }',
             '   Common TXOCommonClass "{%s}" : "{0877E7C4BB2B2C9A}Configs/System/ResourceTypes/PC/MeshObjectCommon.conf" {' % guid(name + '.c0'),
             '   }', '  }']
        commons = {'XBOX_ONE': '9D5B6207F7628CE2', 'XBOX_SERIES': 'DD9F02115C764647', 'PS4': '53EC476BC921D99A', 'PS5': 'F62AA8E7B8EA9D26',
                   'HEADLESS': '3A5B3356978039E8'}
        for p, g in commons.items():
            o += ['  FBXResourceClass %s : PC {' % p,
                  '   Common TXOCommonClass "{%s}" : "{%s}Configs/System/ResourceTypes/%s/MeshObjectCommon.conf" {' % (guid(name + p), g, p),
                  '   }', '  }']
        o += ['  FBXResourceClass Xbox : PC {', '   Common TXOCommonClass "{%s}" {' % guid(name + 'Xbox'), '   }', '  }', ' }', '}', '']
        write(os.path.join(models, name + '.xob.meta'), '\n'.join(o), keep=True)
        shutil.copy2(os.path.join(src, f), os.path.join(models, name + '.fbx'))
        print('model', name, manifest.get(name, {}))
    print('prefab hint: make Prefabs/Desert/Dwelling/<Part>.et per part (Object = Assets/Desert/Dwelling/Models/<Part>.xob),')
    print('             then compose Desert_Dwelling.et from them in the Workbench')


if __name__ == '__main__':
    what = sys.argv[1] if len(sys.argv) > 1 else ''
    {'textures': textures, 'models': models}.get(what, lambda: print('usage: dwelling_install.py textures|models'))()

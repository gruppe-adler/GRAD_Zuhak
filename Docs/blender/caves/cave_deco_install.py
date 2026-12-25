"""Installs the cave decoration set (output of cave_deco_build.py) into the addon.

  python -I cave_deco_install.py <deco build folder> [--dry]

Order for a running Workbench: xob.meta first, then the FBX files, then the prefabs. Writes
  Assets/Tunnels/Cave/Deco/TT_Deco_*.fbx + .xob.meta          material slot TT_Island = the island material, collider surface Rock_Hard
  Prefabs/Tunnels/Caves/Deco/Deco_Base.et                     MeshObject with the LOD factors: the ONE place to tune LOD switching
  Prefabs/Tunnels/Caves/Deco/Deco_<Kind>_<S|M|L>.et           children of Deco_Base; a RigidBody only where the model has a collider
  Scripts/WorkbenchGame/GZ/GZ_CaveDecoAssets.c                the table the placement script reads (generated, do not edit)
GUIDs are derived from names, so a rerun writes the same ones. Existing prefabs are overwritten except Deco_Base.et (hand tuning survives).
"""
import hashlib, json, os, re, shutil, sys

HERE = os.path.dirname(os.path.abspath(__file__))
ADDON = os.path.abspath(os.path.join(HERE, '..', '..', '..'))
REL = 'Assets/Tunnels/Cave/Deco/'
PREL = 'Prefabs/Tunnels/Caves/Deco/'
ISL = os.path.join(ADDON, 'Assets', 'Tunnels', 'Cave', 'Islands')
ROCK = '{78A2340C9A594A54}Prefabs/Rocks/_Shared/Rock_Hard.gamemat'
LODFACTORS = '6 5 4'          # higher = switches to the next LOD sooner, according to the wiki (Level Of Detail, "LOD Factors"); not checked in the engine
build = sys.argv[1]
dry = '--dry' in sys.argv


def guid(key):
    return hashlib.md5(('SP_DECO_' + key).encode()).hexdigest()[:16].upper()


def read(p):
    return open(p, encoding='utf-8').read().replace('\r\n', '\n')


def put(path, text):
    print('write', os.path.relpath(path, ADDON))
    if not dry:
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, 'w', encoding='utf-8', newline='\n') as f:
            f.write(text)


rep = json.load(open(os.path.join(build, 'deco.json')))
emat = re.search(r'Name "([^"]*)"', read(os.path.join(ISL, 'TT_Cave_Island.emat.meta'))).group(1)
tpl = read(os.path.join(ISL, 'TT_Island_I1.xob.meta'))
et_meta = read(os.path.join(ADDON, 'Prefabs', 'Tunnels', 'Caves', 'Islands', 'Island_I1.et.meta'))


def model_res(n):
    return '{%s}%s%s.xob' % (guid(n + '.xob'), REL, n)


def et_res(n):
    return '{%s}%s%s.et' % (guid(n + '.et'), PREL, n)


# 0. the baked kinds: own atlas textures and material
baked = sorted({n.split('_')[2] for n in rep if os.path.exists(os.path.join(build, 'TT_Deco_%s_NMO.tif' % n.split('_')[2]))})
kind_emat = {}
conf = {'PC': 'A968DA7F9A1E3A3E', 'XBOX_ONE': '7F6A4D372443A88D', 'XBOX_SERIES': '065D289C7FF8B20D', 'PS4': '29DF4A6CBBABE916',
        'PS5': 'DED3C8CA8494EA99', 'HEADLESS': 'AFD658E4D0EB5FBC'}
mask_tpl = read(os.path.join(ADDON, 'Assets', 'Tunnels', 'Cave', 'Modular', 'TT_Shell_MASK.edds.meta'))
for k in baked:
    nmo_res = '{%s}%sTT_Deco_%s_NMO.edds' % (guid(k + '.nmo'), REL, k)
    mask_res = '{%s}%sTT_Deco_%s_MASK.edds' % (guid(k + '.mask'), REL, k)
    lines = ['MetaFileClass {', ' Name "%s"' % nmo_res, ' Configurations {']
    for c, g in conf.items():
        lines += ['  TIFFResourceClass %s : "{%s}Configs/System/ResourceTypes/%s/TextureNType.conf" {' % (c, g, c), '  }']
    lines += ['  TIFFResourceClass Xbox : PC {', '  }', ' }', '}']
    put(os.path.join(ADDON, REL, 'TT_Deco_%s_NMO.edds.meta' % k), '\n'.join(lines))
    put(os.path.join(ADDON, REL, 'TT_Deco_%s_MASK.edds.meta' % k), re.sub(r' Name "[^"]*"', ' Name "%s"' % mask_res, mask_tpl, count=1))
    for suf in ('_NMO.tif', '_MASK.tif'):
        print('copy  TT_Deco_%s%s' % (k, suf))
        if not dry:
            shutil.copy2(os.path.join(build, 'TT_Deco_%s%s' % (k, suf)), os.path.join(ADDON, REL, 'TT_Deco_%s%s' % (k, suf)))
    if '--textures' in sys.argv:       # first pass: maps only, so Workbench has the .edds before any material names it
        continue
    new = ' UVSrcGlobNormal "UV set 2"\n MaskMap "%s"\n GlobalNMOMap "%s"\n GlobalLayerGlobalAO 0.6\n' % (mask_res, nmo_res)
    text, cnt = re.subn(r' MaskMap "[^"]*"\n', lambda m: new, read(os.path.join(ISL, 'TT_Cave_Island.emat')), count=1)
    assert cnt == 1
    kind_emat[k] = '{%s}%sTT_Deco_%s.emat' % (guid(k + '.emat'), REL, k)
    put(os.path.join(ADDON, REL, 'TT_Deco_%s.emat.meta' % k), re.sub(r' Name "[^"]*"', ' Name "%s"' % kind_emat[k], read(os.path.join(ISL, 'TT_Cave_Island.emat.meta')), count=1))
    put(os.path.join(ADDON, REL, 'TT_Deco_%s.emat' % k), text)

if '--textures' in sys.argv:
    sys.exit(0)

# 1. xob.meta
for n, r in rep.items():
    t = re.sub(r' Name "[^"]*"', ' Name "%s"' % model_res(n), tpl, count=1)
    a, b = t.index('   MaterialAssigns {'), t.index('   MeshParams {')
    t = t[:a] + ('   MaterialAssigns {\n    MaterialAssignClass "{%s}" {\n     SourceMaterial "TT_Island"\n     AssignedMaterial "%s"\n    }\n   }\n'
                 % (guid(n + '.ma'), kind_emat.get(n.split('_')[2], emat))) + t[b:]
    t = t.replace('TT_Island_I1', n)
    if r['collider']:
        t, k = re.subn(r'SurfaceProperties \{.*?\n     \}', 'SurfaceProperties {\n      "%s"\n     }' % ROCK, t, count=1, flags=re.S)
        assert k == 1
    else:
        t, k = re.subn(r'   GeometryParams \{.*?\n   \}\n', '', t, count=1, flags=re.S)
        assert k == 1
    count = [0]

    def tid(m):
        count[0] += 1
        return '%s "{%s}"' % (m.group(1), guid('%s.tx%d' % (n, count[0])))
    t = re.sub(r'(TXOCommonClass) "\{[0-9A-F]{16}\}"', tid, t)
    put(os.path.join(ADDON, REL, n + '.xob.meta'), t)

# 2. FBX
for n in rep:
    dst = os.path.join(ADDON, REL, n + '.fbx')
    print('copy ', os.path.relpath(dst, ADDON))
    if not dry:
        shutil.copy2(os.path.join(build, n + '.fbx'), dst)

# 3. prefabs
MESH = guid('base.mesh')
base = os.path.join(ADDON, PREL, 'Deco_Base.et')
if not os.path.exists(base):
    put(base, 'GenericEntity {\n ID "%s"\n components {\n  MeshObject "{%s}" {\n   LODFactors {\n    %s\n   }\n  }\n }\n}\n' % (guid('base.id'), MESH, LODFACTORS))
    put(base + '.meta', re.sub(r' Name "[^"]*"', ' Name "%s"' % et_res('Deco_Base'), et_meta, count=1))
table = []
for n, r in rep.items():
    short = n.replace('TT_', '')                                     # Deco_Stalactite_S
    body = ('GenericEntity : "%s" {\n ID "%s"\n components {\n  MeshObject "{%s}" {\n   Object "%s"\n  }\n'
            % (et_res('Deco_Base'), guid(n + '.id'), MESH, model_res(n)))
    if r['collider']:
        body += '  RigidBody "{%s}" {\n   LayerPreset "BuildingFireView"\n   SimState Collision\n   ModelGeometry 1\n  }\n' % guid(n + '.body')
    body += ' }\n}\n'
    put(os.path.join(ADDON, PREL, short + '.et'), body)
    put(os.path.join(ADDON, PREL, short + '.et.meta'), re.sub(r' Name "[^"]*"', ' Name "%s"' % et_res(short), et_meta, count=1))
    _, kind, size = short.split('_')
    lo, hi = r['min'], r['max']
    radius = max(abs(lo[0]), abs(hi[0]), abs(lo[1]), abs(hi[1]))
    height = max(hi[2], -lo[2])                                      # how far it stands up or hangs down
    table.append('\t\tAdd(list, "%s", "%s", "%s", %.2f, %.2f, %s);' % (kind.rstrip('BCDE'), size, et_res(short), radius, height, 'true' if r['collider'] else 'false'))

# 4. the table for the placement script
put(os.path.join(ADDON, 'Scripts', 'WorkbenchGame', 'GZ', 'GZ_CaveDecoAssets.c'),
    '//! GENERATED by Docs/blender/caves/cave_deco_install.py - do not edit.\nclass GZ_CaveDecoAsset\n{\n\tstring m_sKind;\n\tstring m_sSize;\n'
    '\tResourceName m_sPrefab;\n\tfloat m_fRadius;\t//!< widest reach from the pivot in m\n\tfloat m_fHeight;\t//!< how far it stands up or hangs down in m\n'
    '\tbool m_bSolid;\n}\n\nclass GZ_CaveDecoAssets\n{\n'
    '\tprotected static void Add(notnull array<ref GZ_CaveDecoAsset> list, string kind, string size, ResourceName prefab, float radius, float height, bool solid)\n'
    '\t{\n\t\tGZ_CaveDecoAsset a = new GZ_CaveDecoAsset();\n\t\ta.m_sKind = kind;\n\t\ta.m_sSize = size;\n\t\ta.m_sPrefab = prefab;\n\t\ta.m_fRadius = radius;\n'
    '\t\ta.m_fHeight = height;\n\t\ta.m_bSolid = solid;\n\t\tlist.Insert(a);\n\t}\n\n'
    '\tstatic void Fill(notnull array<ref GZ_CaveDecoAsset> list)\n\t{\n' + '\n'.join(table) + '\n\t}\n}\n')
print('done: %d models, %d prefabs + Deco_Base' % (len(rep), len(rep)))

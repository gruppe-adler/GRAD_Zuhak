"""Puts the built tunnel ends into an install folder with the addon's layout: textures + metas, materials, .xob.meta, FBX, prefabs with the loose things as children.
  python te_install.py <stage folder of te_build.py> <install folder outside the addon>
IDs come from the names (same name = same ID), so a second run keeps every reference."""
import glob, hashlib, json, os, re, shutil, sys
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from te_layers import LAYERS
A = os.path.abspath(os.path.join(HERE, '..', '..', '..'))
STAGE, OUT = sys.argv[1:3]
assert not os.path.abspath(OUT).lower().startswith(A.lower())
shutil.rmtree(OUT, ignore_errors=True)
gid = lambda s: hashlib.md5(('tunnel_ends:' + s).encode()).hexdigest()[:16].upper()
rd = lambda p: open(os.path.join(A, p), encoding='utf-8').read()
DATA, TT = 'Assets/Tunnels/TT/Data/', 'Assets/Tunnels/TT/'
used = {}


def own(path): return '{%s}%s' % (gid(path), path)


def ref(path):
    """ID of something that is in the addon already"""
    if path not in used:
        used[path] = re.search(r'Name "(\{\w{16}\}[^"]+)"', rd(path + '.meta'))[1]
        assert used[path][18:] == path, path
    return used[path]


def put(path, text):
    p = os.path.join(OUT, path)
    os.makedirs(os.path.dirname(p), exist_ok=True)
    open(p, 'w', encoding='utf-8', newline='\n').write(text)


def meta(path, template):
    put(path + '.meta', re.sub(r'Name "[^"]+"', 'Name "%s"' % own(path), rd(template), count=1))


num = lambda x: ('%.3f' % x).rstrip('0').rstrip('.') if abs(x) > 5e-4 else '0'
T = 'TT_Plug_StorageNiche'
SIZE = {'S': ('Standing/', ''), 'C': ('Crouch/', 'C_'), 'P': ('Prone/', 'P_')}
for f in sorted(glob.glob(os.path.join(STAGE, 'TT_*', '*.json'))):
    i = json.load(open(f))
    n, src = i['name'], os.path.dirname(f)
    if i['kind'] == 'HardRock':          # none on the ledges of the rock face, they look stuck on
        i['props'] = [q for q in i['props'] if q['pos'][2] < 0.12 * {'S': 2.2, 'C': 1.64, 'P': 0.965}[i['cls']]]
    os.makedirs(os.path.join(OUT, DATA), exist_ok=True)
    for k in ('NMO', 'MASK'):
        shutil.copy(os.path.join(src, '%s_%s.tif' % (n, k)), os.path.join(OUT, DATA))
        meta(DATA + '%s_%s.edds' % (n, k), DATA + '%s_%s.edds.meta' % (T, k))
    # material
    e = 'MatPBRMulti {\n DielectricReflectance 0.05\n DiffuseIBL 0 0 0 1\n SpecularIBL 0 0 0 1\n Ambient 0 0 0 1\n Cull none\n DisableFog 1\n UVSrcGlobalMaps "UV set 2"\n UVSrcGlobNormal "UV set 2"\n'
    e += ' MaskMap "%s"\n GlobalNMOMap "%s"\n GlobalLayerGlobalAO 0.7\n DirtOpacity 0\n' % (own(DATA + n + '_MASK.edds'), own(DATA + n + '_NMO.edds'))
    for k, (base, col, tile) in enumerate(LAYERS[i['kind']], 1):
        e += (' Enabled_%d 1\n' % k if k > 1 else '') + ' Color_%d %s 1\n BCR_%d "%s"\n NMO_%d "%s"\n' % (k, ' '.join('%g' % min(c, 1) for c in col), k, ref(base + '_BCR.edds'), k, ref(base + '_NMO.edds'))
        e += ' UVTransform_%d MatUVTransform "{%s}" {\n  TilingU %d\n  TilingV %d\n }\n Roughness_%d 1\n Metalness_%d 0\n' % (k, gid(n + 'uv%d' % k), tile, tile, k, k)
    put(DATA + n + '.emat', e + '}\n')
    meta(DATA + n + '.emat', DATA + T + '.emat.meta')
    # model
    m = rd(TT + T + '.xob.meta')
    m = re.sub(r'    MaterialAssignClass "\{\w+\}" \{\n     SourceMaterial "TT_Niche_Wood"\n[^\n]+\n    \}\n', '', m)
    m = m.replace('      "{EA270CE454C419FD}Common/Materials/Game/wood.gamemat"\n', '')
    m = m.replace(re.search(r'\{\w{16}\}' + re.escape(DATA + T + '.emat'), m)[0], own(DATA + n + '.emat'))
    m = re.sub(r'Name "[^"]+"', 'Name "%s"' % own(TT + n + '.xob'), m, count=1).replace(T, n)
    assert 'Niche' not in m
    put(TT + n + '.xob.meta', m)
    shutil.copy(os.path.join(src, n + '.fbx'), os.path.join(OUT, TT))
    # prefab
    folder, pre = SIZE[i['cls']]
    p = 'Prefabs/Tunnels/Pieces/%s%s.et' % (folder, n[3:])
    x0, x1, z0, z1, y1 = i['outer']
    sx, sy, sz = x1 - x0, z1 - z0, y1 + 0.5
    t = 'Building {\n ID "%s"\n UndergroundStructure 1\n components {\n  MeshObject "{%s}" {\n   Object "%s"\n  }\n' % (gid(p + 'id'), gid(p + 'mesh'), own(TT + n + '.xob'))
    t += '  RigidBody "{%s}" {\n   LayerPreset "BuildingFireView"\n   SimState Collision\n   ModelGeometry 1\n  }\n' % gid(p + 'rb')
    t += '  GZ_TunnelExposureComponent "{%s}" {\n   m_bKeepRendered 1\n   m_bExposureControl 0\n  }\n }\n {\n' % gid(p + 'exp')
    t += '  GameEnvironmentProbeEntity : "%s" {\n   ID "%s"\n   coords %s %s %s\n   {\n    ProbeVolume : "{CD5BB05FBEEBAE01}Prefabs/Structures/Core/ProbeVolume_Base.et" {\n     ID "59806F8B0DB219DC"\n     Box BoundingVolume "{51673E186F02600B}" {\n      Size %s %s %s\n     }\n    }\n   }\n  }\n' % (
        ref('Prefabs/Tunnels/Probes/TunnelProbe.et'), gid(p + 'probe'), num((x0 + x1) / 2), num((z0 + z1) / 2), num((y1 - 0.5) / 2), num(sx), num(sy), num(sz))
    for k, q in enumerate(i['props']):
        x, y, z = q['pos']
        t += '  GenericEntity : "%s" {\n   ID "%s"\n   components {\n    Hierarchy "{%s}" {\n    }\n   }\n   coords %s %s %s\n   angles %s %s %s\n%s  }\n' % (
            ref(q['prefab']), gid(p + 'e%d' % k), gid(p + 'h%d' % k), num(x), num(z), num(y), num(q['pitch']), num(q['yaw']), num(q['roll']), '   scale %s\n' % num(q['scale']) if q['scale'] != 1 else '')
    put(p, t + ' }\n}\n')
    meta(p, 'Prefabs/Tunnels/Pieces/Standing/Plug_StorageNiche.et.meta')
    print('INSTALL SET', p, len(i['props']), 'children')
ids = [re.search(r'Name "\{(\w+)\}', open(g, encoding='utf-8').read())[1] for g in glob.glob(OUT + '/**/*.meta', recursive=True)]
assert len(ids) == len(set(ids)), 'two files with one ID'
print(len(ids), 'IDs, no doubles')

"""Install staged karez pieces into the addon (plain Python, no Blender).

  python Docs/blender/karez/karez_install.py <staging dir> <phase> [names...]
phases, in this order (a running Workbench imports new files by itself: textures first, wait for their .edds, then the
materials and metas, the FBX last):
  tex      <piece>_NMO.tif + <piece>_MASK.tif (+ .edds.meta): the baked global normal / AO and the layer mask
  emat     Assets/Tunnels/Karez/Data/<piece>.emat (+ .meta): MatPBRMulti, earth + StoneTan (R) + Sand (G) + Scree (B)
  meta     <piece>.xob.meta (MaterialAssigns, collider surfaces) for every staged FBX
  fbx      the FBX themselves (an existing one is backed up as .fbx.bak first)
  prefab   Prefabs/Tunnels/Karez/<piece>.et (+ .meta): Building + UndergroundStructure, like C_Straight_4.et
GUIDs come from the path (md5), so a rerun keeps them. Existing metas are kept unless KZ_FORCE_META=1
Loose stones are never part of a model (user rule 2026-12-23): they are debris prefabs, children of the piece's prefab"""
import hashlib, json, math, os, random, re, shutil, sys

ADDON = r"C:\Users\nomisum\Documents\my games\ArmaReforgerWorkbench\addons\Shashpul"
ASSETS = os.path.join(ADDON, 'Assets', 'Tunnels', 'Karez')
PREFABS = os.path.join(ADDON, 'Prefabs', 'Tunnels', 'Karez')
REL_ASSETS = 'Assets/Tunnels/Karez'
REL_PREFABS = 'Prefabs/Tunnels/Karez'

EARTH = '{C0BEF3FC2CDDDC10}Assets/Tunnels/TT/Data/TT_Earth.emat'
GROUND = '{21C9EDC5B7985B58}Assets/Tunnels/TT/Data/TT_Ground.emat'
DIRT = '{C3691F2D8FE0234F}Common/Materials/Game/dirt.gamemat'
PROBE = '{352949EEDBDE3131}Prefabs/Tunnels/Probes/TunnelProbe.et'
PROBE_VOL = '{CD5BB05FBEEBAE01}Prefabs/Structures/Core/ProbeVolume_Base.et'
EXPOSURE = '{5E9FA8DD8A24837A}'


def guid(key):
    return hashlib.md5(('karez:' + key).encode()).hexdigest()[:16].upper()


# our own copy of UndergroundWater.emat (2026-12-23): that one has DisableInteriorProbes 1, so the water in the dark gallery mirrored
# the daylight outside. The original stays as it is (other water uses it)
FLOW_NAME, BED_NAME, MOUTH_NAME = 'TT_Karez_Flow', 'TT_OutletBed', 'K_Outlet'
# the colour layer, ON TOP of the flow layer since 2026-12-23 (below it, it never showed: MatRiver writes opaque pixels). Own material:
# the caves' TT_Cave_Water stays as it is
WATER_NAME = 'TT_Karez_Water'
WATER = '{%s}Assets/Tunnels/Karez/Data/TT_Karez_Water.emat' % guid('Assets/Tunnels/Karez/Data/TT_Karez_Water.emat')
FLOW = '{%s}Assets/Tunnels/Karez/Data/TT_Karez_Flow.emat' % guid('Assets/Tunnels/Karez/Data/TT_Karez_Flow.emat')
BED = '{%s}Assets/Tunnels/Karez/Data/TT_OutletBed.emat' % guid('Assets/Tunnels/Karez/Data/TT_OutletBed.emat')
# spoil heap: one MatTerrainObject slot, no baked maps, no probes
NO_MAPS = ('Karez_ShaftHead',)



PLATFORMS = ('XBOX_ONE', 'XBOX_SERIES', 'PS4', 'PS5', 'HEADLESS', 'Xbox')
COMMON = {'PC': '{0877E7C4BB2B2C9A}Configs/System/ResourceTypes/PC/MeshObjectCommon.conf',
          'XBOX_ONE': '{9D5B6207F7628CE2}Configs/System/ResourceTypes/XBOX_ONE/MeshObjectCommon.conf',
          'XBOX_SERIES': '{DD9F02115C764647}Configs/System/ResourceTypes/XBOX_SERIES/MeshObjectCommon.conf',
          'PS4': '{53EC476BC921D99A}Configs/System/ResourceTypes/PS4/MeshObjectCommon.conf',
          'PS5': '{F62AA8E7B8EA9D26}Configs/System/ResourceTypes/PS5/MeshObjectCommon.conf',
          'HEADLESS': '{3A5B3356978039E8}Configs/System/ResourceTypes/HEADLESS/MeshObjectCommon.conf'}


def write(path, text, keep=False):
    if keep and os.path.exists(path) and os.environ.get('KZ_FORCE_META') != '1':
        print('kept', path)
        return
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, 'w', encoding='utf-8', newline='\n') as f:
        f.write(text)
    print('wrote', path)


def simple_meta(rel, cls):
    lines = ['MetaFileClass {', ' Name "{%s}%s"' % (guid(rel), rel), ' Configurations {', '  %s PC {' % cls, '  }']
    for p in PLATFORMS:
        lines += ['  %s %s : PC {' % (cls, p), '  }']
    return '\n'.join(lines + [' }', '}']) + '\n'


TEX_CONF = {'NMO': 'TextureNType', 'MASK': 'TextureMask'}
TEX_CONF_GUIDS = {
    'TextureNType': {'PC': 'A968DA7F9A1E3A3E', 'XBOX_ONE': '7F6A4D372443A88D', 'XBOX_SERIES': '065D289C7FF8B20D', 'PS4': '29DF4A6CBBABE916',
                     'PS5': 'DED3C8CA8494EA99', 'HEADLESS': 'AFD658E4D0EB5FBC'},
    'TextureMask': {'PC': '2231C67ACC4BB0AC', 'XBOX_ONE': '3B78A666261DD8B4', 'XBOX_SERIES': '9A79E1F659B378E7', 'PS4': '5CB64ED6EEBDE368',
                    'PS5': '64796311C22F7B3C', 'HEADLESS': '0B025DFAF55852CD'}}


def tex_rel(name, kind):
    return '%s/%s_%s.edds' % (REL_ASSETS, name, kind)


def tex_meta(name, kind):
    rel = tex_rel(name, kind)
    conf = TEX_CONF[kind]
    L = ['MetaFileClass {', ' Name "{%s}%s"' % (guid(rel), rel), ' Configurations {']
    for p in ('PC',) + PLATFORMS:
        g = TEX_CONF_GUIDS[conf].get(p)
        if p == 'Xbox' or not g:
            L += ['  TIFFResourceClass %s : PC {' % p, '  }']
        else:
            L += ['  TIFFResourceClass %s : "{%s}Configs/System/ResourceTypes/%s/%s.conf" {' % (p, g, p, conf), '  }']
    return '\n'.join(L + [' }', '}']) + '\n'


def phase_tex(stage, names):
    os.makedirs(ASSETS, exist_ok=True)
    for n in names:
        if n in NO_MAPS:
            continue
        for kind in ('NMO', 'MASK'):
            src = os.path.join(stage, '%s_%s.tif' % (n, kind))
            dst = os.path.join(ASSETS, '%s_%s.tif' % (n, kind))
            write(dst[:-4] + '.edds.meta', tex_meta(n, kind), keep=True)
            shutil.copy2(src, dst)
            print('copied', dst)


# the layers (karez_detail.LAYERS): edds GUIDs, tiling on UV set 1, colour, roughness
LAYER_EMAT = [
    ('{4633A465D4B012AE}Assets/Tunnels/TT/Support/Textures/TT_Sup_Wall_BCR.edds',
     '{6FBB352C15E3D3B9}Assets/Tunnels/TT/Support/Textures/TT_Sup_Wall_NMO.edds', 24, (0.8, 0.68, 0.54), 1.0),
    ('{88C99B64B7A637E7}Prefabs/Rocks/Cliffs/_Layers/CliffLayer_StoneTan_BCR.edds',
     '{B01120F66ED16579}Prefabs/Rocks/Cliffs/_Layers/CliffLayer_StoneTan_NMO.edds', 22, (0.42, 0.33, 0.23), 1.0),
    ('{400909965D675648}Prefabs/Rocks/Cliffs/_Layers/CliffLayer_Sand_BCR.edds',
     '{78D1B204841004D6}Prefabs/Rocks/Cliffs/_Layers/CliffLayer_Sand_NMO.edds', 34, (0.33, 0.32, 0.30), 0.55),
    ('{6278EAA54D460434}Prefabs/Rocks/Cliffs/_Layers/CliffLayer_Scree_BCR.edds',
     '{5AA05137943156AA}Prefabs/Rocks/Cliffs/_Layers/CliffLayer_Scree_NMO.edds', 40, (0.68, 0.92, 1.0), 0.9),
]


# K_Outlet's first metres are the cliff's own rock: layer 2 the wall's base layer, layer 4 the scree over it, colours, scale and mix as in
# Cliff_Karez*.emat round the opening (there 1 m = 0.0226 UV; here 1/32)
_L = 'Prefabs/Rocks/Cliffs/_Layers/CliffLayer_'
STONE_NMO, SCREE_NMO = '{EBE739B7BC72B910}' + _L + 'CliffBlocks_NMO.edds', '{5AA05137943156AA}' + _L + 'Scree_NMO.edds'
SCREE_MASK = '{47E8C0172511A55C}' + _L + 'Scree_DETAIL_MASK.edds'
_CREAM = ('{0BA2EF8E42163077}' + _L + 'CliffBlocksCream_BCR.edds', '{CD36E21BA524C7F7}' + _L + 'ScreeCream_BCR.edds')


def _rock(stone, scree, col1, col2):
    return ((stone, STONE_NMO, 5.4, col1, 1.0), (scree, SCREE_NMO, 12.2, col2, 1.0))


OUTLET_STONE = {
    'K_Outlet': _rock('{49532B080CE6C6FD}' + _L + 'CliffBlocks_BCR.edds', '{6278EAA54D460434}' + _L + 'Scree_BCR.edds', (0.72, 0.58, 0.60), (0.38, 0.30, 0.31)),
    'K_Outlet_Sandstone': _rock(*_CREAM, (0.385, 0.225, 0.172), (0.385, 0.225, 0.172)),
    'K_Outlet_SandstoneGrey': _rock(*_CREAM, (0.205, 0.138, 0.115), (0.205, 0.138, 0.115))}


# the sand of the cave mouth (karez_bed.py), one material per colour: at the foot of the walls the cliff's own scree, else painted ground
SAND = 'K_Outlet_Bed'
SAND_DARK = 0.65         # the walls are shaded by their AO (0.22), a terrain material has none
SAND_OF = {n: SAND + n[len('K_Outlet'):] for n in OUTLET_STONE}


def emat_rel(name):
    return '%s/Data/%s.emat' % (REL_ASSETS, name)


# K_Outlet behind y 3: the same maps, the other pieces' layers and no daylight
DEEP_NAME = 'K_Outlet_Deep'


def emat_text(name):
    if name == FLOW_NAME:
        src = open(os.path.join(ADDON, 'Terrains', 'Common', 'Water', 'River', 'UndergroundWater.emat'), encoding='utf-8').read()
        assert ' DisableInteriorProbes 1' in src
        return src.replace(' DisableInteriorProbes 1', ' DisableInteriorProbes 0')
    if name == WATER_NAME:                     # thin, slightly murky; the noise normals catch the torch. UV: u over 0.45 m, v 2 m along the stream
        return '''MatPBRBasic {
 DielectricReflectance 0.06
 Color 0.05 0.065 0.05 1
 DiffuseIBL 0 0 0 1
 SpecularIBL 0 0 0 1
 Ambient 0 0 0 1
 ZWrite 0
 Sort translucent
 SortBias 1
 Cull none
 CastShadow 0
 AddWetness 1
 DisableFog 1
 BlendMode AlphaBlend
 AlphaMul 0.5
 RoughnessScale 0.12
 MetalnessScale 0
 NormalPower 0.35
 NMOMap "{3D30E1118D3FA6AE}Assets/_SharedData/Noises/ST_PerlinNoise_02_NMO.edds"
 GlobalMapsUVTransform MatUVTransform "{%s}" {
  TilingU 1.5
  TilingV 3
 }
}
''' % guid('karezwater.uv')
    if name == BED_NAME:                       # the cave mouth's floor: the painted terrain (vertex colour 0), its own gravel only in the channel (1)
        bcr, nmo, tiling, col, _ = LAYER_EMAT[3]
        return '''MatTerrainObject : "{003244BB00581E06}Common/Materials/default_MatTerrainObj_TerrShadows.emat" {
 Color %g %g %g 1
 MetalnessScale 0
 BCRMap "%s"
 NMOMap "%s"
 GlobalMapsUVTransform MatUVTransform "{%s}" {
  TilingU %d
  TilingV %d
 }
 ClutterThresholdAngle 0
 UseOnTerrainHeightmapShadows 0
 MaterialBlendUseVertexColor R
 MaterialBlendUseTerrainDistance 0
}
''' % (col + (bcr, nmo, guid('outletbed.uv'), tiling, tiling))
    if name in SAND_OF.values():
        bcr, nmo, _, col, _ = OUTLET_STONE[next(k for k, v in SAND_OF.items() if v == name)][1]
        return '''MatTerrainObject : "{003244BB00581E06}Common/Materials/default_MatTerrainObj_TerrShadows.emat" {
 Color %g %g %g 1
 MetalnessScale 0
 BCRMap "%s"
 NMOMap "%s"
 GlobalMapsUVTransform MatUVTransform "{%s}" {
  TilingU 16
  TilingV 16
 }
 ClutterThresholdAngle 0
 UseOnTerrainHeightmapShadows 0
 MaterialBlendUseVertexColor R
 MaterialBlendUseTerrainDistance 0
}
''' % (tuple(round(c * SAND_DARK, 4) for c in col) + (bcr, nmo, guid(name + '.uv')))
    if name == 'Karez_ShaftHead':
        return '''MatTerrainObject : "{003244BB00581E06}Common/Materials/default_MatTerrainObj_TerrShadows.emat" {
 Color 0.8 0.68 0.54 1
 BCRMap "{4633A465D4B012AE}Assets/Tunnels/TT/Support/Textures/TT_Sup_Wall_BCR.edds"
 NMOMap "{6FBB352C15E3D3B9}Assets/Tunnels/TT/Support/Textures/TT_Sup_Wall_NMO.edds"
 GlobalMapsUVTransform MatUVTransform {
  TilingU 24
  TilingV 24
 }
 ClutterThresholdAngle 20
 UseOnTerrainHeightmapShadows 0
 MaterialBlendUseVertexColor R
 MaterialBlendUseTerrainDistance 0
}
'''
    mouth = name in OUTLET_STONE
    model = MOUTH_NAME if mouth or name == DEEP_NAME else name
    # the outlet's front has none of the light lines, so that it is lit by the same settings as Cliff_Karez*.emat (user 2026-12-23: the
    # rim was 3-4 times as bright as the rock beside it although maps, colours and AO agree)
    light = [] if mouth else [' DielectricReflectance 0.045', ' DiffuseIBL 0 0 0 1', ' SpecularIBL 0 0 0 1', ' Ambient 0 0 0 1',
                              ' Cull none', ' DisableFog 1']
    L = ['MatPBRMulti {'] + light + [' UVSrcGlobalMaps "UV set 2"', ' UVSrcGlobNormal "UV set 2"',
         ' MaskMap "{%s}%s"' % (guid(tex_rel(model, 'MASK')), tex_rel(model, 'MASK')),
         ' GlobalNMOMap "{%s}%s"' % (guid(tex_rel(model, 'NMO')), tex_rel(model, 'NMO')),
         ' GlobalLayerGlobalAO %g' % ({'K_Outlet': 0.6}.get(name, 1.2) if mouth else 0.8), ' DirtOpacity 0']
    layers = [LAYER_EMAT[0], OUTLET_STONE[name][0], LAYER_EMAT[2], OUTLET_STONE[name][1]] if mouth else LAYER_EMAT
    for i, (bcr, nmo, tiling, col, rough) in enumerate(layers, 1):
        if i > 1:
            L.append(' Enabled_%d 1' % i)
        L += [' Color_%d %g %g %g 1' % ((i,) + col), ' BCR_%d "%s"' % (i, bcr), ' NMO_%d "%s"' % (i, nmo),
              ' UVTransform_%d MatUVTransform "{%s}" {' % (i, guid(name + 'uv%d' % i)), '  TilingU %g' % tiling, '  TilingV %g' % tiling, ' }',
              ' Roughness_%d %g' % (i, rough), ' Metalness_%d 0' % i]
    if mouth:
        L += [' DetNormal_2 0.5', ' Mask_4 "%s"' % SCREE_MASK, ' MaskSharpness_4 0.75', ' DetNormal_4 1.25']
    return '\n'.join(L + ['}']) + '\n'


def phase_emat(names):
    for n in list(names) + ([c for c in OUTLET_STONE if c != 'K_Outlet'] if 'K_Outlet' in names else []) + ([DEEP_NAME] + list(SAND_OF.values()) if 'K_Outlet' in names else []) + [FLOW_NAME, WATER_NAME, BED_NAME]:
        path = os.path.join(ADDON, emat_rel(n).replace('/', os.sep))
        write(path + '.meta', simple_meta(emat_rel(n), 'EMATResourceClass'), keep=True)
        write(path, emat_text(n))


def xob_meta(name):
    rel = '%s/%s.xob' % (REL_ASSETS, name)
    own = '{%s}%s' % (guid(emat_rel(name)), emat_rel(name))
    assigns = [('TT_Earth', own), ('TT_Ground', GROUND), ('TT_KarezBed', own), ('TT_WaterSurface', WATER), ('TT_WaterFlow', FLOW)]
    if name == 'K_Outlet':
        assigns += [('TT_OutletBed', BED), ('TT_EarthDeep', '{%s}%s' % (guid(emat_rel(DEEP_NAME)), emat_rel(DEEP_NAME)))]
    if name in NO_MAPS:
        assigns = assigns[:1]
    if name == SAND:
        assigns = [('TT_OutletSand', own)]
    L = ['MetaFileClass {', ' Name "{%s}%s"' % (guid(rel), rel), ' Configurations {', '  FBXResourceClass PC {',
         '   ExportSceneHierarchy 1', '   MaterialAssigns {']
    for src, dst in assigns:
        L += ['    MaterialAssignClass "{%s}" {' % guid(rel + src), '     SourceMaterial "%s"' % src,
              '     AssignedMaterial "%s"' % dst, '    }']
    L += ['   }', '   MeshParams {', '    MeshParam %s {' % name, '    }', '   }']
    if name != SAND:                           # the sand has no collider: K_Outlet's own streambed is walked on
        L += ['   GeometryParams {', '    GeometryParam UTM_%s {' % name, '     SurfaceProperties {'] + ['      "%s"' % DIRT] * 3
        L += ['     }', '     Mass 0', '     Margin 0', '    }', '   }']
    L += ['   Common TXOCommonClass "{%s}" : "%s" {' % (guid(rel + 'PC'), COMMON['PC']), '   }',
          '   ApplicationVendor "Blender Foundation"', '   ApplicationName "Blender (stable FBX IO)"',
          '   ApplicationVersion "4.5.14 LTS"', '  }']
    for p in PLATFORMS:
        L.append('  FBXResourceClass %s : PC {' % p)
        if p in COMMON:
            L += ['   Common TXOCommonClass "{%s}" : "%s" {' % (guid(rel + p), COMMON[p]), '   }']
        else:
            L += ['   Common TXOCommonClass "{%s}" {' % guid(rel + p), '   }']
        L.append('  }')
    return '\n'.join(L + [' }', '}']) + '\n'


def phase_meta(names):
    for n in names:
        write(os.path.join(ASSETS, n + '.xob.meta'), xob_meta(n), keep=True)


def phase_fbx(stage, names):
    os.makedirs(ASSETS, exist_ok=True)
    for n in names:
        dst = os.path.join(ASSETS, n + '.fbx')
        if os.path.exists(dst):
            if not os.path.exists(dst + '.bak'):
                shutil.copy2(dst, dst + '.bak')
        shutil.copy2(os.path.join(stage, n + '.fbx'), dst)
        print('copied', dst)


# probe boxes per piece [(centre, size)]. NONE may reach the ground surface: a probe volume darkens the terrain inside it (user
# 2026-12-23). So they end 0.35 m over the crown (2.0) and just outside the walls; the shaft's own ones are 1.5 m wide and there is none
# on the shaft's collar and head. The straights overlap their neighbours by 0.4 m
GALLERY = lambda w: ('0 0.75 2', '%g 2.5 4.8' % w)
PROBES = {'K_Straight_4': [GALLERY(2.6)],
          'K_Curve_30_L': [GALLERY(4.2)],
          'K_Curve_30_R': [GALLERY(4.2)],
          'Trans_K_C': [('0 0.85 1.5', '3.0 2.7 3.8')],
          # side passage 2.3 m out + 0.4 m into the next piece; symmetric, so it covers either side however the engine mirrors x
          'K_Side_C_R': [GALLERY(2.6), ('0 0.9 2', '5.4 2.8 2.6')],
          'K_Side_C_L': [GALLERY(2.6), ('0 0.9 2', '5.4 2.8 2.6')],
          'K_Shaft': [GALLERY(2.6), ('0 2.25 2', '1.5 0.7 1.5')],
          'Karez_ShaftSeg_2': [('0 1.0 0', '1.5 2.2 1.5')],
          'Karez_ShaftSeg_4': [('0 2.0 0', '1.5 4.2 1.5')],
          'Karez_ShaftCollar': [], 'Karez_ShaftCollar_25': [], 'Karez_ShaftCollar_17': [], 'Karez_ShaftHead': []}
# the outlet: brightness steps from daylight to dark, as in C_Entry_Cliff.et; all inside the rock (y > 0)
MOUTH_PROBES = [(0.85, 1.5, -2), (1.65, 1.7, -5), (2.65, 1.9, -9), (7.0, 8.4, -14)]       # the last one to 0.4 m past the socket (y 10.8)
HOUSE_PROBE = '{565470F7BA530E0D}Prefabs/Structures/Core/ProbeHouse_Base.et'
CLIFF_OF = {'K_Outlet': 'Cliff_Karez', 'K_Outlet_Sandstone': 'Cliff_Karez_Sandstone', 'K_Outlet_SandstoneGrey': 'Cliff_Karez_SandstoneGrey'}

# debris prefabs: (name, longest side m, height m). Rock_DesertMonolith_* have 15k triangles near (LODs behind) for the big ones,
# the Rock_Debris_* 420 for the rest
BIG = [('Rock_DesertMonolith_' + c, 1.0, h) for c, h in zip('ABCDEFG', (0.48, 0.63, 0.49, 0.56, 0.62, 0.68, 0.68))]
SMALL = [('Rock_Debris_DesertMonolith_A', 0.14, 0.08), ('Rock_Debris_DesertMonolith_C', 0.15, 0.06), ('Rock_Debris_DesertMonolith_B', 0.14, 0.09),
         ('Rock_Debris_DesertSlab', 0.14, 0.03), ('Rock_Debris_DesertStone', 0.16, 0.06), ('Rock_Debris_WeatheredStoneChunk', 0.16, 0.09)]


def prefab_ref(rel):
    with open(os.path.join(ADDON, (rel + '.meta').replace('/', os.sep)), encoding='utf-8') as f:
        return re.search(r'Name "(\{[0-9A-F]{16}\}[^"]+)"', f.read()).group(1)


def child(key, ref, at, yaw, scale=1.0):
    return '''  GenericEntity : "%s" {
   ID "%s"
   components {
    Hierarchy "{%s}" {
    }
   }
   coords %.3f %.3f %.3f
   angles 0 %.2f 0
%s  }
''' % ((ref, guid(key + 'id'), guid(key + 'h')) + tuple(at) + (yaw, '' if scale == 1.0 else '   scale %.3f\n' % scale))


def stone(key, i, size, at, yaw, slope=0.0, colour=''):
    """A debris rock at the Blender point `at`, a quarter sunk, deeper on a slope so that its low side does not float"""
    name, native, height = BIG[i % len(BIG)] if size > 0.7 else SMALL[i % len(SMALL)]
    k = size / native
    sink = 0.22 * height * k + 0.35 * size * slope
    return child('%s.stone%d' % (key, i), prefab_ref('Prefabs/Rocks/Debris/%s%s.et' % (name, colour)), (at[0], at[2] - sink, at[1]), yaw, k)


def head_stones(name):
    path = os.path.join(STAGE, 'Karez_ShaftHead_stones.json')
    out = ''
    for i, st in enumerate(json.load(open(path))):
        n = st['normal']
        out += stone(name, i, st['size'], st['at'], st['yaw'], math.hypot(n[0], n[1]) / max(n[2], 0.3), '_Sandstone')
    return out


def bed_z(x, y):
    """The floor of the cave mouth at (x, y): karez_build.streambed without its small noise (its edges dip under the rock),
    with the flatter edge of karez_bed.py"""
    s = lambda v: (lambda c: c * c * (3 - 2 * c))(max(0.0, min(1.0, v)))
    half = 0.78 if y > -0.4 else 0.78 + 0.85 * s((-0.4 - y) / 2.4) if y > -3.2 else 1.63 - 0.95 * s((-3.2 - y) / 2.0)
    t = min(1.0, next((k / 200 for k in range(201) if half * (0.45 * k / 200 + 0.55 * (k / 200) ** 3) >= abs(x)), 1.0))
    flat = s((y + 2.4) / 0.9)
    return 0.045 * y + 0.008 - 0.22 * (s((t - 0.8) / 0.2) * (1 - flat) + s((t - 0.94) / 0.06) * flat)


def outlet_stones(name):
    """Along the water in the cave mouth and in front of it; the way in (0.9 m wide, beside the channel) stays free"""
    rnd = random.Random(23)
    with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'outlet_rim.json')) as f:
        wall = json.load(f)['wall']                 # [y, rock left, rock right] beside the floor
    colour = name[len('K_Outlet'):]
    out, placed, i = '', [], 0
    while i < 17:
        y = rnd.uniform(-6.6, -0.9)
        half = 0.78 + 0.85 * min(1.0, max(0.0, (-0.4 - y) / 2.4))
        far = y < -3.6
        size = rnd.uniform(0.28, 0.6) if far and rnd.random() < 0.4 else rnd.uniform(0.10, 0.26)
        side = rnd.choice((-1, 1))
        x = side * (half + rnd.uniform(-0.12, 0.05) if not far else rnd.uniform(0.75, 2.0) + size * 0.4)
        if y > -4:                              # on the floor at the foot of the rock, not in it (they hung on the wall, 2026-12-23)
            rock = min(w[1 if side < 0 else 2] for w in wall if abs(w[0] - y) < 0.5 * size + 0.1)
            x = side * max(0.45, min(abs(x), rock - 0.45 * size))
        if any(math.hypot(x - a, y - b) < (size + s_) * 0.5 for a, b, s_ in placed):
            continue
        placed.append((x, y, size))
        out += stone(name, i, size, (x, y, bed_z(x, y) if y > -4 else 0.045 * y), rnd.uniform(0, 360), 0.05, colour)
        i += 1
    return out


def outlet_children(name):
    with open(os.environ['KZ_CLIFF_JSON'], encoding='utf-8') as f:
        info = json.load(f)
    a, (tx, ty, tz) = math.radians(info['room_yaw_deg']), info['room_t']
    ca, sa = math.cos(a), math.sin(a)
    out = child(name + '.cliff', prefab_ref('Prefabs/Rocks/Cliffs/%s.et' % CLIFF_OF[name]), (-(ca * tx + sa * ty), -tz, sa * tx - ca * ty), info['room_yaw_deg'])
    return out + sand(name) + outlet_stones(name)


def sand(name):
    rel = '%s/%s.xob' % (REL_ASSETS, SAND)
    own = emat_rel(SAND_OF[name])
    mats = '''    Materials {
     MaterialAssignClass "{%s}" {
      SourceMaterial "TT_OutletSand"
      AssignedMaterial "{%s}%s"
     }
    }
''' % (guid(name + 'sandmat'), guid(own), own) if name != 'K_Outlet' else ''
    return '''  GenericEntity {
   ID "%s"
   components {
    MeshObject "{%s}" {
     Object "{%s}%s"
%s    }
    Hierarchy "{%s}" {
    }
   }
   coords 0 0 0
  }
''' % (guid(name + 'sandid'), guid(name + 'sandmesh'), guid(rel), rel, mats, guid(name + 'sandh'))


def probe(key, at, size):
    return '''  GameEnvironmentProbeEntity : "%s" {
   ID "%s"
   coords %s
   {
    ProbeVolume : "%s" {
     ID "%s"
     Box BoundingVolume "{%s}" {
      Size %s
     }
    }
   }
  }
''' % (PROBE, guid(key + 'probe'), at, PROBE_VOL, guid(key + 'vol'), guid(key + 'box'), size)


def mouth_probe(key, y, depth, lv):
    return '''  GameEnvironmentProbeEntity : "%s" {
   ID "%s"
   coords 0 0.85 %g
   LVReflectionBrightness %d
   ReflectionColor 1 1 1 1
   LVDiffuseBrightness %d
   DiffuseColor 1 1 1 1
   {
    ProbeVolume : "%s" {
     ID "%s"
     Box BoundingVolume "{%s}" {
      Size 3.2 3.1 %g
     }
     BoxLerp 0.40
    }
   }
  }
''' % (HOUSE_PROBE, guid(key + 'probe'), y, lv, lv, PROBE_VOL, guid(key + 'vol'), guid(key + 'box'), depth)


def prefab(name):
    model = 'K_Outlet' if name in CLIFF_OF else name
    rel_xob = '%s/%s.xob' % (REL_ASSETS, model)
    rel = '%s/%s.et' % (REL_PREFABS, name)
    if name in CLIFF_OF:
        kids = ''.join(mouth_probe('%s.m%d' % (rel, i), *m) for i, m in enumerate(MOUTH_PROBES)) + outlet_children(name)
    else:
        kids = ''.join(probe(rel + ('' if i == 0 else str(i)), at, size) for i, (at, size) in enumerate(PROBES[name]))
        if name == 'Karez_ShaftHead':
            kids += head_stones(name)
    kids = ' {\n%s }\n' % kids if kids else ''
    if name in ('Karez_ShaftHead',):                   # stands in the open: an ordinary entity, not an underground building
        return '''GenericEntity {
 ID "%s"
 components {
  MeshObject "{%s}" {
   Object "{%s}%s"
  }
  RigidBody "{%s}" {
   LayerPreset "BuildingFireView"
   SimState Collision
   ModelGeometry 1
  }
  Hierarchy "{%s}" {
  }
 }
%s}
''' % (guid(rel + 'id'), guid(rel + 'mesh'), guid(rel_xob), rel_xob, guid(rel + 'rb'), guid(rel + 'hier'), kids)
    mats = ''
    if name in OUTLET_STONE and name != 'K_Outlet':     # the gallery's rock in the cliff's colour
        mats = '   Materials {\n' + ''.join('''    MaterialAssignClass "{%s}" {
     SourceMaterial "%s"
     AssignedMaterial "{%s}%s"
    }
''' % (guid(rel + s), s, guid(emat_rel(name)), emat_rel(name)) for s in ('TT_Earth', 'TT_KarezBed')) + '   }\n'
    return '''Building {
 ID "%s"
 UndergroundStructure 1
 components {
  MeshObject "{%s}" {
   Object "{%s}%s"
%s  }
  RigidBody "{%s}" {
   LayerPreset "BuildingFireView"
   SimState Collision
   ModelGeometry 1
  }
  GZ_TunnelExposureComponent "%s" {
%s   m_bKeepRendered 1
   m_bExposureControl 0
  }
 }
%s}
''' % (guid(rel + 'id'), guid(rel + 'mesh'), guid(rel_xob), rel_xob, mats, guid(rel + 'rb'), '{%s}' % guid(rel + 'exp'),
       '   m_bEntrance 1\n' if name in CLIFF_OF else '', kids)


def phase_prefab(names):
    if 'K_Outlet' in names:
        names = [n for n in names if n not in CLIFF_OF] + list(CLIFF_OF)
    for n in names:
        rel = '%s/%s.et' % (REL_PREFABS, n)
        path = os.path.join(PREFABS, n + '.et')
        write(path + '.meta', simple_meta(rel, 'EntityTemplateResourceClass'), keep=True)
        write(path, prefab(n))


def main():
    global STAGE
    stage, phase = sys.argv[1], sys.argv[2]
    STAGE = stage
    names = sys.argv[3:] or sorted(f[:-4] for f in os.listdir(stage) if f.endswith('.fbx'))
    if phase == 'tex':
        phase_tex(stage, names)
    elif phase == 'emat':
        phase_emat(names)
    elif phase == 'meta':
        phase_meta(names)
    elif phase == 'fbx':
        phase_fbx(stage, names)
    elif phase == 'prefab':
        phase_prefab(names)
    else:
        raise SystemExit('unknown phase ' + phase)


if __name__ == '__main__':
    main()

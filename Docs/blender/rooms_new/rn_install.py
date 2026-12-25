r"""Install of the new rooms and their props (2026-12-21). WRITTEN, NOT RUN: the user has to approve the pictures first.
Modelled on Docs/blender/caves/cave_et6_install.py: nothing is overwritten, nothing is committed, every GUID comes from a name (md5).

  python -I rn_install.py <staging root> list
  python -I rn_install.py <staging root> tex    [--dry]     baked NMO + MASK of the rooms and their metas (FIRST, with Workbench running: wait for the .edds)
  python -I rn_install.py <staging root> meta   [--dry]     emats, emat metas, .xob.meta of every model (wait until Workbench shows the .edds, then run this)
  python -I rn_install.py <staging root> fbx    [--dry]     the FBX files (LAST, Workbench idle)
  python -I rn_install.py <staging root> prefab [--dry]     prefabs under Prefabs/Tunnels/Rooms/ (+ Props/) and their metas

<staging root> = C:\Users\nomisum\Documents\Shashpul_rooms_new  (alcove\, dwelling\, props\<name>\).
After the fbx stage: wb_resources `rebuild` (never `register`: modal dialog), check console.log for 'Failed to load' / 'Wrong GUID',
then compile nothing (no script changes); rebuild BOTH tunnel catalogs so the two rooms appear in the tools.
"""
import hashlib, json, math, os, re, sys, shutil, filecmp, time

HERE = os.path.dirname(os.path.abspath(__file__))
ADDON = os.path.abspath(os.path.join(HERE, '..', '..', '..'))
ROOT = sys.argv[1]
stage = sys.argv[2]
dry = '--dry' in sys.argv
A_ROOMS = os.path.join(ADDON, 'Assets', 'Tunnels', 'Rooms')
A_PROPS = os.path.join(A_ROOMS, 'Props')
P_ROOMS = os.path.join(ADDON, 'Prefabs', 'Tunnels', 'Rooms')
P_PROPS = os.path.join(P_ROOMS, 'Props')
REL_ROOMS, REL_PROPS = 'Assets/Tunnels/Rooms/', 'Assets/Tunnels/Rooms/Props/'
PREL_ROOMS, PREL_PROPS = 'Prefabs/Tunnels/Rooms/', 'Prefabs/Tunnels/Rooms/Props/'
CL = os.path.join(ADDON, 'Prefabs', 'Rocks', 'Cliffs', '_Layers')
MOD = os.path.join(ADDON, 'Assets', 'Tunnels', 'Cave', 'Modular')

exec(open(os.path.join(HERE, 'rn_layers.py'), encoding='utf-8').read())      # EMATS, LAYERS (tan sandstone, same file the build uses)
ROOMS = {'alcove': 'TT_Room_Alcove', 'dwelling': 'TT_Room_CliffDwelling'}
if os.environ.get('RN_ROOMS'):                         # e.g. RN_ROOMS=dwelling: install only these rooms (props always)
    ROOMS = {k: v for k, v in ROOMS.items() if k in os.environ['RN_ROOMS'].split(',')}
PROPS = ['Room_BunkLog', 'Room_PitCover', 'Room_LatrinePit', 'Room_FireRing', 'Room_StovePipe', 'Room_FrontScreen'] + (['Room_TarpWindowA', 'Room_TarpWindowB'] if os.environ.get('RN_DWELL') == 'v1' else [])
if 'RN_PROPS' in os.environ:
    _want_props = {p for p in os.environ['RN_PROPS'].split(',') if p}
    PROPS = [p for p in PROPS if p in _want_props]
GAMEMAT = {'dirt': '{C3691F2D8FE0234F}Common/Materials/Game/dirt.gamemat', 'wood': '{EA270CE454C419FD}Common/Materials/Game/wood.gamemat',
           'stone': '{D745FD8FC67DB26A}Common/Materials/Game/stone.gamemat', 'metal': '{CE9253778DD8FBDE}Common/Materials/Game/metal.gamemat',
           'plastic': '{5EAA7FB0A83F90CF}Common/Materials/Game/plastic.gamemat'}
ROCK_HARD = '{78A2340C9A594A54}Prefabs/Rocks/_Shared/Rock_Hard.gamemat'          # what the cliff emats use
PROP_GAMEMAT = {'Room_BunkLog': 'wood', 'Room_PitCover': 'wood', 'Room_LatrinePit': 'dirt', 'Room_FireRing': 'stone', 'Room_StovePipe': 'metal', 'Room_TarpWindowA': 'plastic', 'Room_TarpWindowB': 'plastic', 'Room_FrontScreen': 'plastic'}
TT_EARTH_OLD_GROUND = '{21C9EDC5B7985B58}Assets/Tunnels/TT/Data/TT_Ground.emat'     # the underground shell's unseen outer faces


def guid(key):
    return hashlib.md5(('SP_RN_' + key).encode()).hexdigest()[:16].upper()


# RN_UPDATE=1 (2026-12-22): reinstall over an existing install. Staged binaries (.fbx, .tif) that differ replace the installed ones
# (the old file goes to <RN_OUT>/install_backup/, outside the addon). Existing text files (metas, emats, prefabs) are kept, so their
# GUIDs stay; only a path matched by the regex RN_UPDATE_PUT is rewritten. Without RN_UPDATE nothing is overwritten (as before).
UPDATE = os.environ.get('RN_UPDATE', '0') == '1'
UPDATE_PUT = os.environ.get('RN_UPDATE_PUT', '')
BACKUP = os.path.join(os.environ.get('RN_OUT', r"C:\Users\nomisum\Documents\Shashpul_rooms_new"), 'install_backup', time.strftime('%Y%m%d_%H%M%S'))


def _backup(path):
    dst = os.path.join(BACKUP, os.path.relpath(path, ADDON))
    if not dry:
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        shutil.copy2(path, dst)


def put(path, text):
    if os.path.exists(path):
        if not UPDATE:
            sys.exit('exists already, not overwriting: ' + path)
        with open(path, encoding='utf-8') as f:
            same = f.read() == text
        rel = os.path.relpath(path, ADDON).replace(os.sep, '/')
        if same or not (UPDATE_PUT and re.search(UPDATE_PUT, rel)):
            print('keep ', rel, '(same)' if same else '(exists)')
            return
        print('REWRITE', rel)
        _backup(path)
    else:
        print('write', os.path.relpath(path, ADDON))
    if not dry:
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, 'w', encoding='utf-8', newline='\n') as f:
            f.write(text)


def copy(src, dst):
    if not os.path.exists(src):
        sys.exit('staged file missing: ' + src)
    if os.path.exists(dst):
        if not UPDATE:
            sys.exit('exists already, not overwriting: ' + dst)
        if filecmp.cmp(src, dst, shallow=False):
            print('keep ', os.path.relpath(dst, ADDON), '(same)')
            return
        print('REPLACE', os.path.relpath(dst, ADDON))
        _backup(dst)
    else:
        print('copy ', os.path.relpath(dst, ADDON))
    if not dry:
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        shutil.copy2(src, dst)


def res_of(path_no_ext_with_edds):
    """'{GUID}relative/path.edds' of an installed texture, read from its .meta"""
    meta = os.path.join(ADDON, path_no_ext_with_edds.replace('/', os.sep) + '.meta')
    m = re.search(r'Name "\{([0-9A-F]{16})\}([^"]+)"', open(meta, encoding='utf-8').read())
    return '{%s}%s' % (m.group(1), m.group(2))


def layer(name, kind):
    return res_of('Prefabs/Rocks/Cliffs/_Layers/CliffLayer_%s_%s.edds' % (name, kind))


def report(key):
    p = os.path.join(ROOT, key[0], key[1] + '_report.json') if isinstance(key, tuple) else key
    return json.load(open(p))


# ---------------------------------------------------------------------------------------------------------------------
# materials

def multi_emat(model, slot, spec, underground=None):
    """MatPBRMulti = the tan sandstone cliff material (rn_layers.py) with this room's baked MaskMap / GlobalNMOMap (UV set 2) and a DIRT layer for
    the soot (flat VFX map R = 0.5 and sharpness 1 so that mask = DirtOpacity x DirtMaskMap, see the memory note on the dirt layer; same files as
    CitadelTower_01_Wall.emat uses for it)"""
    under, colour, dirt_op = spec
    t = ['MatPBRMulti {']
    if under:
        t += [' DielectricReflectance 0.045', ' DiffuseIBL 0 0 0 1', ' SpecularIBL 0 0 0 1', ' Ambient 0 0 0 1', ' DisableFog 1']
    t += [' Color %s 1' % ' '.join('%g' % c for c in colour), ' SurfaceProperties "%s"' % ROCK_HARD,
          ' UVSrcGlobalMaps "UV set 2"', ' UVSrcGlobNormal "UV set 2"',
          ' MaskMap "{%s}%s%s_MASK.edds"' % (guid(model + '.mask'), REL_ROOMS, model),
          ' GlobalNMOMap "{%s}%s%s_NMO.edds"' % (guid(model + '.nmo'), REL_ROOMS, model),
          ' NormalPower 1.25', ' GlobalLayerGlobalAO 1.2', ' CavityFromAO 0.2',
          ' VFXMap "%s"' % res_of('Prefabs/Structures/CitadelTower_01/CitadelTower_01_Flat_VFX.edds'),
          ' DirtOpacity %g' % dirt_op, ' DirtLayerSharpness 1', ' DirtColor 0.05 0.024 0.017 1', ' DirtRoughness 0.95',
          ' DirtBCRMap "%s"' % res_of('Prefabs/Structures/CitadelTower_01/CitadelTower_01_Dirt_BCR.edds'),
          ' DirtMaskMap "{%s}%s%s_DIRT.edds"' % (guid(model + '.dirt'), REL_ROOMS, model),
          ' DirtUVTransform MatUVTransform {', '  TilingU 1', '  TilingV 1', ' }']
    for i, (bcr, nmo, det, tiling, detn, sharp, rot) in enumerate(LAYERS, 1):
        if i > 1:
            t.append(' Enabled_%d 1' % i)
        t += [' BCR_%d "%s"' % (i, layer(bcr, 'BCR')), ' NMO_%d "%s"' % (i, layer(nmo, 'NMO')), ' DetNormal_%d %g' % (i, detn)]
        if sharp is not None:
            t.append(' MaskSharpness_%d %g' % (i, sharp))
        if det:
            t.append(' Mask_%d "%s"' % (i, layer(det, 'DETAIL_MASK')))
        t += [' UVTransform_%d MatUVTransform {' % i, '  TilingU %g' % tiling, '  TilingV %g' % tiling]
        if rot:
            t.append('  Rotation %d' % rot)
        t.append(' }')
    t.append('}')
    return '\n'.join(t) + '\n'


def basic_emat(bcr_res, nmo_res, colour, rough_note=''):
    return ('MatPBRBasic {\n DielectricReflectance 0.05\n Color %s 1\n MetalnessScale 0\n BCRMap "%s"\n NMOMap "%s"\n}\n'
            % (' '.join('%g' % c for c in colour), bcr_res, nmo_res))


BAMIYAN = 'Assets/Props/Bamiyan/Textures/Bamiyan_%s_%s.edds'
TIMBER = 'Assets/Tunnels/TT/Support/Textures/TT_Sup_Timber_%s.edds'
PLASTIC = 'Assets/Tunnels/Rooms/Props/Textures/RoomProp_Plastic_%s.edds'     # packed from ambientCG Plastic010 by rn_pack_plastic.py
FILM = 'Assets/Tunnels/Rooms/Props/Textures/RoomProp_Plastic%s_BCR.edds'
PROP_EMATS = {      # name -> (BCR, NMO, colour)
    'Room_Log': (BAMIYAN % ('PoplarBark', 'BCR'), BAMIYAN % ('PoplarBark', 'NMO'), (0.72, 0.62, 0.52)),
    'Room_Plank': (TIMBER % 'BCR', TIMBER % 'NMO', (0.78, 0.66, 0.52)),
    'Room_PlankB': (TIMBER % 'BCR', TIMBER % 'NMO', (0.66, 0.55, 0.43)),
    'Room_FireStone': (None, None, (0.55, 0.5, 0.46)),          # CliffLayer_StoneDark
    'Room_PitEarth': ('Assets/Tunnels/TT/Support/Textures/TT_Sup_Wall_BCR.edds', 'Assets/Tunnels/TT/Support/Textures/TT_Sup_Wall_NMO.edds', (0.48, 0.40, 0.32)),
    'Room_StovePipeMetal': ('Assets/Props/Bamiyan/Textures/Bamiyan_RustCoarse_%s.edds' % 'BCR', 'Assets/Props/Bamiyan/Textures/Bamiyan_RustCoarse_%s.edds' % 'NMO', (0.5, 0.46, 0.44)),
    # one BCR per film: colour and dust (SurfaceImperfections017) baked in by rn_pack_plastic.py, so the emat Color is white
    'Room_TarpBlue': (FILM % 'Blue', PLASTIC % 'NMO', (1.0, 1.0, 1.0)),
    'Room_TarpGrey': (FILM % 'Grey', PLASTIC % 'NMO', (1.0, 1.0, 1.0)),
    'Room_TarpClear': (FILM % 'Clear', PLASTIC % 'NMO', (1.0, 1.0, 1.0)),
}


def res_or_planned(path):
    """the plastic textures are not installed before the tex stage: their GUID is the planned one (same rule as in the tex stage)"""
    if os.path.exists(os.path.join(ADDON, path.replace('/', os.sep) + '.meta')):
        return res_of(path)
    m = re.search(r'(RoomProp_Plastic(?:Blue|Grey|Clear)?_(?:BCR|NMO)|RoomProp_PlasticFilm_A)\.edds$', path)
    if not m:
        sys.exit('texture meta missing: ' + path)
    return '{%s}%s' % (guid(m.group(1)), path)


# 2026-12-22 film test (user: 'a material that is shine through'): the films as MatPBRBasicGlass like the vanilla plastic
# diffusers (LampFluorescent_02_cover, TapeRecorder_01_TransparentPlastic, Greenhouse_01_Glass): alpha blend, Cull none (the
# screen has no back side then), backscatter for the daylight coming through. Opacity: RoomProp_PlasticFilm_A (dust = more
# opaque) x AlphaMul. RN_FILM_GLASS=0 = the opaque MatPBRBasic films as before.
FILM_GLASS = {'Room_TarpClear': (0.75, 0.8), 'Room_TarpGrey': (1.35, 0.6), 'Room_TarpBlue': (1.45, 0.8)}     # AlphaMul, Backscatterig


def glass_emat(bcr_res, nmo_res, op_res, alpha_mul, backscatter):
    return ('MatPBRBasicGlass {\n Cull none\n Sort translucent\n SurfaceProperties "%s"\n AlphaMul %g\n BlendMode AlphaBlend\n'
            ' RoughnessScale 1\n MetalnessScale 0\n DielectricReflectance 0.05\n BCRMap "%s"\n OpacityMap "%s"\n NMOMap "%s"\n'
            ' ManualCascadesShadows 1\n FresnelPower 3\n FresnelBias 0.05\n Backscatterig %g\n}\n'
            % (GAMEMAT['plastic'], alpha_mul, bcr_res, op_res, nmo_res, backscatter))


# 2026-12-22 bunk micro detail (user: 'more micro detail on the planks and wood ... all bump mapped in the end but modelled first'):
# rn_props.py models the grain, checks, knots, chipped edges and bark fissures and bakes them to Room_BunkLog_NMO.tif on UV set 2.
# Like the vanilla TentBig_02_window_farbic.emat: tiling scan on UV set 1, the model's own NMO as DetailNormalMap on UV set 2.
# Own materials so the other props keep Room_Log / Room_Plank; mapped only in Room_BunkLog.xob.meta (FBX slot names unchanged).
DETAIL = {'Room_BunkLog_Log': ('Room_Log', 'Room_BunkLog', 1.35), 'Room_BunkLog_Plank': ('Room_Plank', 'Room_BunkLog', 1.4),
          'Room_PitCover_Plank': ('Room_Plank', 'Room_PitCover', 1.35), 'Room_PitCover_PlankB': ('Room_PlankB', 'Room_PitCover', 1.35),
          'Room_LatrinePit_Earth': ('Room_PitEarth', 'Room_LatrinePit', 1.2)}   # emat -> (base emat, model, RoughnessScale)
PROP_ASSIGN = {'Room_BunkLog': {'Room_Log': 'Room_BunkLog_Log', 'Room_Plank': 'Room_BunkLog_Plank'},
               'Room_PitCover': {'Room_Plank': 'Room_PitCover_Plank', 'Room_PlankB': 'Room_PitCover_PlankB'},
               'Room_LatrinePit': {'Room_PitEarth': 'Room_LatrinePit_Earth'}}                           # model -> {FBX slot: emat}


def detail_res(model):
    return '{%s}%sTextures/%s_NMO.edds' % (guid(model + '.detail_nmo'), REL_PROPS, model)


def detail_emat_text(name):
    base, model, rough = DETAIL[name]
    b, n, c = PROP_EMATS[base]
    return ('MatPBRBasic {\n DielectricReflectance 0.05\n Color %s 1\n RoughnessScale %g\n MetalnessScale 0\n BCRMap "%s"\n NMOMap "%s"\n'
            ' DetailNormalPower 1.3\n DetailNormalMap "%s"\n UVSrcDetailNormalMap "UV set 2"\n}\n'
            % (' '.join('%g' % x for x in c), rough, res_or_planned(b), res_or_planned(n), detail_res(model)))


def prop_emat_text(name):
    if name in DETAIL:
        return detail_emat_text(name)
    if name in FILM_GLASS and os.environ.get('RN_FILM_GLASS', '1') == '1':
        b, n, c = PROP_EMATS[name]
        return glass_emat(res_or_planned(b), res_or_planned(n), res_or_planned(REL_PROPS + 'Textures/RoomProp_PlasticFilm_A.edds'), *FILM_GLASS[name])
    if name == 'Room_FireStone':
        return basic_emat(layer('StoneDark', 'BCR'), layer('StoneDark', 'NMO'), PROP_EMATS[name][2])
    b, n, c = PROP_EMATS[name]
    return basic_emat(res_or_planned(b), res_or_planned(n), c)


def emat_meta(rel):
    t = open(os.path.join(MOD, 'TT_Cave_Shell.emat.meta'), encoding='utf-8').read().replace('\r\n', '\n')
    return re.sub(r' Name "[^"]*"', ' Name "{%s}%s"' % (guid(rel), rel), t, count=1)


def emat_res(rel):
    return '{%s}%s' % (guid(rel), rel)


def texture_metas(model):
    conf = {'PC': 'A968DA7F9A1E3A3E', 'XBOX_ONE': '7F6A4D372443A88D', 'XBOX_SERIES': '065D289C7FF8B20D', 'PS4': '29DF4A6CBBABE916',
            'PS5': 'DED3C8CA8494EA99', 'HEADLESS': 'AFD658E4D0EB5FBC'}
    nmo = ['MetaFileClass {', ' Name "{%s}%s%s_NMO.edds"' % (guid(model + '.nmo'), REL_ROOMS, model), ' Configurations {']
    for c in ('PC', 'XBOX_ONE', 'XBOX_SERIES', 'PS4', 'PS5', 'HEADLESS'):
        nmo += ['  TIFFResourceClass %s : "{%s}Configs/System/ResourceTypes/%s/TextureNType.conf" {' % (c, conf[c], c), '  }']
    nmo += ['  TIFFResourceClass Xbox : PC {', '  }', ' }', '}']
    mask = open(os.path.join(MOD, 'TT_Shell_MASK.edds.meta'), encoding='utf-8').read().replace('\r\n', '\n')
    mask = re.sub(r' Name "[^"]*"', ' Name "{%s}%s%s_MASK.edds"' % (guid(model + '.mask'), REL_ROOMS, model), mask, count=1)
    dirt = re.sub(r' Name "[^"]*"', ' Name "{%s}%s%s_DIRT.edds"' % (guid(model + '.dirt'), REL_ROOMS, model), mask, count=1)    # TextureMask, like Citadel's DirtMASK
    return '\n'.join(nmo), mask, dirt


def xob_meta(model, slots, base_dir, rel, utm_slots, gamemats):
    """from TT_Room_Aid.xob.meta: new name, slot assigns, mesh and collider names"""
    t = open(os.path.join(ADDON, 'Assets', 'Tunnels', 'TT', 'TT_Room_Aid.xob.meta'), encoding='utf-8').read().replace('\r\n', '\n')
    t = re.sub(r' Name "[^"]*"', ' Name "{%s}%s%s.xob"' % (guid(model + '.xob'), rel, model), t, count=1)
    a, b = t.index('   MaterialAssigns {'), t.index('   MeshParams {')
    block = '   MaterialAssigns {\n'
    for slot, res_ in slots:
        block += '    MaterialAssignClass "{%s}" {\n     SourceMaterial "%s"\n     AssignedMaterial "%s"\n    }\n' % (guid(model + '.ma.' + slot), slot, res_)
    block += '   }\n'
    t = t[:a] + block + t[b:]
    sp = '\n'.join('      "%s"' % gamemats for _ in range(utm_slots))
    t = re.sub(r'SurfaceProperties \{.*?\n     \}', 'SurfaceProperties {\n%s\n     }' % sp, t, count=1, flags=re.S)
    t = t.replace('TT_Room_Aid', model)
    k = [0]

    def tid(m):
        k[0] += 1
        return '%s "{%s}"' % (m.group(1), guid('%s.tx%d' % (model, k[0])))
    return re.sub(r'(TXOCommonClass) "\{[0-9A-F]{16}\}"', tid, t)


def et_meta(name, rel):
    t = open(os.path.join(P_ROOMS, 'Room_Aid.et.meta'), encoding='utf-8').read().replace('\r\n', '\n')
    return re.sub(r' Name "[^"]*"', ' Name "{%s}%s"' % (guid(name + '.et'), rel), t, count=1)


# ---------------------------------------------------------------------------------------------------------------------
# prefabs

def probe_block(name, lo, hi):
    """dark probe box: model bounds plus 1.8 m round (as the installed rooms: 1.8 m past every opening), Blender (x, y, z) -> engine (x, z, y)"""
    cx, cy, cz = [(lo[i] + hi[i]) / 2 for i in range(3)]
    sx, sy, sz = hi[0] - lo[0] + 3.6, hi[1] - lo[1] + 3.6, hi[2] - lo[2] + 0.8
    return ('  GameEnvironmentProbeEntity : "{565470F7BA530E0D}Prefabs/Structures/Core/ProbeHouse_Base.et" {\n   ID "%s"\n   coords %.3f %.3f %.3f\n'
            '   LVReflectionBrightness -16\n   ReflectionColor 1 1 1 1\n   LVDiffuseBrightness -16\n   DiffuseColor 1 1 1 1\n   VisiblePercentBlack 90\n   VisiblePercentWhite 55\n'
            '   {\n    ProbeVolume : "{CD5BB05FBEEBAE01}Prefabs/Structures/Core/ProbeVolume_Base.et" {\n     ID "%s"\n     Box BoundingVolume "{%s}" {\n      Size %.2f %.2f %.2f\n'
            '     }\n    }\n   }\n  }\n') % (guid(name + '.probe'), cx, cz, cy, guid(name + '.vol'), guid(name + '.box'), sx, sz, sy)


def prop_child(room, pr, idx):
    name = pr['model']
    x, y, z = pr['pos']
    floor = pr.get('floor_ref')
    ez = (floor if floor is not None else 0.0) + z
    return ('  GenericEntity : "{%s}%s%s.et" {\n   ID "%s"\n   components {\n    Hierarchy "{%s}" {\n    }\n   }\n   coords %.3f %.3f %.3f\n   angles 0 %.2f 0\n  }\n'
            % (guid(name + '.et'), PREL_PROPS, name, guid('%s.child%d' % (room, idx)), guid('%s.child%d.h' % (room, idx)), x, ez, y, -pr['yaw']))


def room_et(key, model, rep):
    open_side = key == 'dwelling'
    mesh = ('  MeshObject "{%s}" {\n   Object "{%s}%s%s.xob"\n  }\n  RigidBody "{%s}" {\n   LayerPreset "BuildingFireView"\n   SimState Collision\n   ModelGeometry 1\n  }\n'
            % (guid(model + '.et.mesh'), guid(model + '.xob'), REL_ROOMS, model, guid(model + '.et.rb')))
    expo = ('  GZ_TunnelExposureComponent "{%s}" {\n%s   m_bKeepRendered 1\n   m_bExposureControl 0\n  }\n'
            % (guid(model + '.et.exp'), '   m_bEntrance 1\n' if open_side else ''))
    out = 'Building {\n ID "%s"\n UndergroundStructure 1\n components {\n%s%s }\n {\n' % (guid(model + '.et.id'), mesh, expo)
    if not open_side:
        out += probe_block(model, rep['bbox_lo'], rep['bbox_hi'])       # open-sided dwelling: no probe, no volume, no portal
    for i, pr in enumerate(rep['props']):
        out += prop_child(model, pr, i)
    out += cliff_child(model, rep)
    return out + ' }\n}\n'


# 2026-12-22: the dwelling sits in a carved ridge cliff (Docs/blender/cliffs/prep_dwelling_cliff.py + integrate_meshy_cliffs.py,
# installed by install_dwelling_cliff.py). RN_DWELL_CLIFF_JSON = that staging's Dwelling.json; RN_DWELL_CLIFF_COLOUR picks the
# cliff prefab ('_Sandstone' = the tan sandstone, '' = red, '_SandstoneGrey').
def cliff_child(model, rep):
    js = os.environ.get('RN_DWELL_CLIFF_JSON', '')
    if not (rep.get('cliff') or {}).get('mode') or not js:
        return ''
    info = json.load(open(js))
    rel = 'Prefabs/Rocks/Cliffs/Cliff_Dwelling%s.et' % os.environ.get('RN_DWELL_CLIFF_COLOUR', '_Sandstone')
    if not os.path.exists(os.path.join(ADDON, rel.replace('/', os.sep) + '.meta')):
        sys.exit('cliff prefab not installed: ' + rel)
    a = math.radians(info['room_yaw_deg'])          # cliff = R(a) room + t  ->  room = R(-a) (cliff - t)
    tx, ty, tz = info['room_t']
    ca, sa = math.cos(a), math.sin(a)
    x, y = -(ca * tx + sa * ty), -(-sa * tx + ca * ty)
    return ('  GenericEntity : "%s" {\n   ID "%s"\n   components {\n    Hierarchy "{%s}" {\n    }\n   }\n   coords %.3f %.3f %.3f\n   angles 0 %.3f 0\n  }\n'
            % (res_of_et(rel), guid(model + '.cliff'), guid(model + '.cliff.h'), x, -tz, y, info['room_yaw_deg']))


def res_of_et(rel):
    t = open(os.path.join(ADDON, rel.replace('/', os.sep) + '.meta'), encoding='utf-8').read()
    return re.search(r'Name "(\{[0-9A-F]{16}\}[^"]+)"', t).group(1)


def prop_et(name, rep):
    return ('GenericEntity {\n ID "%s"\n components {\n  MeshObject "{%s}" {\n   Object "{%s}%s%s.xob"\n  }\n'
            '  RigidBody "{%s}" {\n   LayerPreset "BuildingFireView"\n   SimState Collision\n   ModelGeometry 1\n  }\n }\n}\n'
            % (guid(name + '.et.id'), guid(name + '.et.mesh'), guid(name + '.xob'), REL_PROPS, name, guid(name + '.et.rb')))


# ---------------------------------------------------------------------------------------------------------------------

def load_room_report(key):
    return json.load(open(os.path.join(ROOT, key, ROOMS[key] + '_report.json')))


def slots_of_room(key, model):
    out = []
    for slot, spec in EMATS[model].items():
        nm = '%s_%s' % (model, slot)
        out.append((nm, TT_EARTH_OLD_GROUND if spec is None else emat_res(REL_ROOMS + nm + '.emat')))
    return out


if stage == 'list':
    for k, m in ROOMS.items():
        p = os.path.join(ROOT, k, m + '.fbx')
        print('%-24s fbx %-5s nmo %-5s mask %-5s' % (m, os.path.exists(p), os.path.exists(os.path.join(ROOT, k, m + '_NMO.tif')), os.path.exists(os.path.join(ROOT, k, m + '_MASK.tif'))))
    for p in PROPS:
        print('%-24s fbx %s' % (p, os.path.exists(os.path.join(ROOT, 'props', p, p + '.fbx'))))
elif stage == 'tex':
    for k, m in ROOMS.items():
        n_meta, m_meta, d_meta = texture_metas(m)
        for suf, meta_ in (('_NMO', n_meta), ('_MASK', m_meta), ('_DIRT', d_meta)):
            put(os.path.join(A_ROOMS, m + suf + '.edds.meta'), meta_)
            copy(os.path.join(ROOT, k, m + suf + '.tif'), os.path.join(A_ROOMS, m + suf + '.tif'))
    if any(p in PROPS for p in ('Room_TarpWindowA', 'Room_TarpWindowB', 'Room_FrontScreen')):
        for nm, kind in (('RoomProp_Plastic_BCR', 'BCR'), ('RoomProp_Plastic_NMO', 'NMO'), ('RoomProp_PlasticBlue_BCR', 'BCR'), ('RoomProp_PlasticGrey_BCR', 'BCR'),
                         ('RoomProp_PlasticClear_BCR', 'BCR'), ('RoomProp_PlasticFilm_A', 'A')):          # the tarp plastic: shared NMO, one BCR per film (+ the plain one), film opacity
            if kind == 'A':
                base = open(os.path.join(MOD, 'TT_Shell_MASK.edds.meta'), encoding='utf-8').read().replace('\r\n', '\n')     # TextureMask
            else:
                base = open(os.path.join(ADDON, 'Assets', 'Tunnels', 'TT', 'Support', 'Textures', 'TT_Sup_Timber_%s.edds.meta' % kind), encoding='utf-8').read().replace('\r\n', '\n')
            put(os.path.join(A_PROPS, 'Textures', nm + '.edds.meta'), re.sub(r' Name "[^"]*"', ' Name "{%s}%sTextures/%s.edds"' % (guid(nm), REL_PROPS, nm), base, count=1))
            copy(os.path.join(ROOT, 'props', '_tex', nm + '.tif'), os.path.join(A_PROPS, 'Textures', nm + '.tif'))
    for p in PROPS:                                 # modelled detail baked per prop (only the bunk so far): a normal map like the rooms' NMO
        src = os.path.join(ROOT, 'props', p, p + '_NMO.tif')
        if not os.path.exists(src):
            continue
        meta_ = texture_metas(p)[0].replace('{%s}%s%s_NMO.edds' % (guid(p + '.nmo'), REL_ROOMS, p), detail_res(p))
        put(os.path.join(A_PROPS, 'Textures', p + '_NMO.edds.meta'), meta_)
        copy(src, os.path.join(A_PROPS, 'Textures', p + '_NMO.tif'))
elif stage == 'meta':
    for k, m in ROOMS.items():
        for slot, spec in EMATS[m].items():
            if spec is None:
                continue
            nm = '%s_%s' % (m, slot)
            rel = REL_ROOMS + nm + '.emat'
            put(os.path.join(A_ROOMS, nm + '.emat'), multi_emat(m, slot, spec))
            put(os.path.join(A_ROOMS, nm + '.emat.meta'), emat_meta(rel))
        put(os.path.join(A_ROOMS, m + '.xob.meta'), xob_meta(m, slots_of_room(k, m), A_ROOMS, REL_ROOMS, 2, GAMEMAT['dirt']))
    prop_slots = {'Room_BunkLog': ['Room_Log', 'Room_Plank'], 'Room_PitCover': ['Room_Plank', 'Room_PlankB'], 'Room_LatrinePit': ['Room_PitEarth'], 'Room_FireRing': ['Room_FireStone'],
                  'Room_StovePipe': ['Room_StovePipeMetal'], 'Room_TarpWindowA': ['Room_TarpBlue', 'Room_Plank'], 'Room_TarpWindowB': ['Room_TarpGrey', 'Room_Plank'], 'Room_FrontScreen': ['Room_TarpGrey', 'Room_TarpBlue', 'Room_Plank', 'Room_Log', 'Room_TarpClear']}
    if PROPS:
        for nm in list(PROP_EMATS) + [d for d in DETAIL if os.path.exists(os.path.join(ROOT, 'props', DETAIL[d][1], DETAIL[d][1] + '_NMO.tif'))]:
            rel = REL_PROPS + nm + '.emat'
            put(os.path.join(A_PROPS, nm + '.emat'), prop_emat_text(nm))
            put(os.path.join(A_PROPS, nm + '.emat.meta'), emat_meta(rel))
    for p in PROPS:
        asg = {k: v for k, v in PROP_ASSIGN.get(p, {}).items() if v in DETAIL and os.path.exists(os.path.join(ROOT, 'props', DETAIL[v][1], DETAIL[v][1] + '_NMO.tif'))}
        slots = [(s, emat_res(REL_PROPS + asg.get(s, s) + '.emat')) for s in prop_slots[p]]
        put(os.path.join(A_PROPS, p + '.xob.meta'), xob_meta(p, slots, A_PROPS, REL_PROPS, 1, GAMEMAT[PROP_GAMEMAT[p]]))
elif stage == 'fbx':
    for k, m in ROOMS.items():
        if not os.path.exists(os.path.join(A_ROOMS, m + '.xob.meta')) and not dry:
            sys.exit('xob.meta missing for ' + m)
        copy(os.path.join(ROOT, k, m + '.fbx'), os.path.join(A_ROOMS, m + '.fbx'))
    for p in PROPS:
        copy(os.path.join(ROOT, 'props', p, p + '.fbx'), os.path.join(A_PROPS, p + '.fbx'))
elif stage == 'prefab':
    for p in PROPS:
        put(os.path.join(P_PROPS, p + '.et'), prop_et(p, None))
        put(os.path.join(P_PROPS, p + '.et.meta'), et_meta(p, PREL_PROPS + p + '.et'))
    for k, m in ROOMS.items():
        rep = load_room_report(k)
        short = m.replace('TT_', '')
        put(os.path.join(P_ROOMS, short + '.et'), room_et(k, m, rep))
        put(os.path.join(P_ROOMS, short + '.et.meta'), et_meta(short, PREL_ROOMS + short + '.et'))
else:
    sys.exit('list, tex, meta, fbx or prefab')

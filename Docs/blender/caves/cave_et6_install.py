r"""Install of the multi-level shells (Tiers, Gallery, Shelves, Undercut) and of dressing layers (formations as their own model), 2026-12-21.
Same rules as cave_et5_install.py (nothing overwritten, nothing committed), but with the paths after the prefab rename (Prefabs/Tunnels/Caves/...), Building +
UndergroundStructure + exposure component and a probe box on every shell prefab (as cave_probe_install.py makes them).

  python -I cave_et6_install.py <build root> <scan.json> list
  python -I cave_et6_install.py <build root> <scan.json> tex  [--dry]                baked NMO + mask textures and their metas (FIRST with Workbench running: wait for the .edds)
  python -I cave_et6_install.py <build root> <scan.json> meta [--dry] [--emat day]   .xob.meta of every model (copied from TT_Cave_Shell_Cascade.xob.meta, GUIDs from names)
  python -I cave_et6_install.py <build root> <scan.json> fbx  [--dry]                the FBX (LAST: after the metas, Workbench idle)
  python -I cave_et6_install.py <build root> <scan.json> prefab [--dry]              shell prefabs, dressing parts (Prefabs/Tunnels/Caves/Parts) and <Shell>_Dressed prefabs

<build root> = the folder with <model>\<model>.fbx + shell_build.json (cave_shell_build.py / cave_piece_build.py output). <scan.json> from cave_fbx_scan.py (key <model>.fbx).
A dressed prefab is the shell prefab plus one child (the dressing part at the shell origin, Hierarchy component). Dressing parts have a MeshObject and a RigidBody
(collider = UTM_ mesh of the dressing: stalagmites, columns and boulders only)."""
import hashlib, json, os, re, sys

HERE = os.path.dirname(os.path.abspath(__file__))
ADDON = os.path.abspath(os.path.join(HERE, '..', '..', '..'))
MOD = os.path.join(ADDON, 'Assets', 'Tunnels', 'Cave', 'Modular')
PSHELL = os.path.join(ADDON, 'Prefabs', 'Tunnels', 'Caves', 'Shells')
PPARTS = os.path.join(ADDON, 'Prefabs', 'Tunnels', 'Caves', 'Parts')
REL = 'Assets/Tunnels/Cave/Modular/'
build, scanf, stage = sys.argv[1], sys.argv[2], sys.argv[3]
dry = '--dry' in sys.argv
EMAT = sys.argv[sys.argv.index('--emat') + 1] if '--emat' in sys.argv else 'cave'
scan = json.load(open(scanf)) if os.path.exists(scanf) else {}
SHELLS = [m for m in os.environ.get('ET6_SHELLS', 'TT_Cave_Shell_Tiers,TT_Cave_Shell_Shelves,TT_Cave_Shell_Undercut,TT_Cave_Shell_Gallery').split(',') if m]
DRESS = [m for m in os.environ.get('ET6_DRESS', 'TT_Cave_Shell_Cascade_Dressing').split(',') if m]      # <shell model>_Dressing
INSET_XZ, INSET_Y = 0.6, 0.2
MODELS = SHELLS + DRESS
BAKED = os.environ.get('ET6_BAKED', '')       # <baked root>\\<model>\\ (cave_shell_bake.py): that shell gets the baked FBX, its own emat, NMO and mask
GLOBAL_AO = os.environ.get('ET6_GLOBAL_AO', '0.6')


def is_baked(model):
    return bool(BAKED) and os.path.exists(os.path.join(BAKED, model, model + '.fbx'))


def texture_metas(model):
    nmo = ['MetaFileClass {', ' Name "{%s}%s%s_NMO.edds"' % (guid(model + '.nmo'), REL, model), ' Configurations {']
    conf = {'PC': 'A968DA7F9A1E3A3E', 'XBOX_ONE': '7F6A4D372443A88D', 'XBOX_SERIES': '065D289C7FF8B20D', 'PS4': '29DF4A6CBBABE916',
            'PS5': 'DED3C8CA8494EA99', 'HEADLESS': 'AFD658E4D0EB5FBC'}
    for c in ('PC', 'XBOX_ONE', 'XBOX_SERIES', 'PS4', 'PS5', 'HEADLESS'):
        nmo += ['  TIFFResourceClass %s : "{%s}Configs/System/ResourceTypes/%s/TextureNType.conf" {' % (c, conf[c], c), '  }']
    nmo += ['  TIFFResourceClass Xbox : PC {', '  }', ' }', '}']
    mask = open(os.path.join(MOD, 'TT_Shell_MASK.edds.meta'), encoding='utf-8').read().replace('\r\n', '\n')
    mask = re.sub(r' Name "[^"]*"', ' Name "{%s}%s%s_MASK.edds"' % (guid(model + '.mask'), REL, model), mask, count=1)
    return '\n'.join(nmo), mask


def put_textures(model):
    nmo_meta, mask_meta = texture_metas(model)
    for suf, meta_ in (('_NMO', nmo_meta), ('_MASK', mask_meta)):
        put(os.path.join(MOD, model + suf + '.edds.meta'), meta_)
        copy(os.path.join(BAKED, model, model + suf + '.tif'), os.path.join(MOD, model + suf + '.tif'))


def baked_emat(model):
    t = open(os.path.join(MOD, 'TT_Cave_Shell.emat'), encoding='utf-8').read().replace('\r\n', '\n')
    new = ' UVSrcGlobNormal "UV set 2"\n MaskMap "{%s}%s%s_MASK.edds"\n GlobalNMOMap "{%s}%s%s_NMO.edds"\n GlobalLayerGlobalAO %s\n' % (
        guid(model + '.mask'), REL, model, guid(model + '.nmo'), REL, model, GLOBAL_AO)
    t, n = re.subn(r' MaskMap "[^"]*"\n', lambda m: new, t, count=1)
    assert n == 1 and 'GlobalNMOMap' in t
    meta = open(os.path.join(MOD, 'TT_Cave_Shell.emat.meta'), encoding='utf-8').read().replace('\r\n', '\n')
    meta = re.sub(r' Name "[^"]*"', ' Name "{%s}%s%s.emat"' % (guid(model + '.emat'), REL, model), meta, count=1)
    return t, meta


def guid(key):
    return hashlib.md5(('SP_ET6_' + key).encode()).hexdigest()[:16].upper()


def put(path, text):
    print('write', os.path.relpath(path, ADDON))
    if os.path.exists(path):
        sys.exit('exists already, not overwriting: ' + path)
    if not dry:
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, 'w', encoding='utf-8', newline='\n') as f:
            f.write(text)


def copy(src, dst):
    print('copy ', os.path.relpath(dst, ADDON))
    if os.path.exists(dst):
        sys.exit('exists already, not overwriting: ' + dst)
    if not dry:
        import shutil
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        shutil.copy2(src, dst)


def fbx_path(model):
    return os.path.join(BAKED if is_baked(model) else build, model, model + '.fbx')


def build_json(model):
    return json.load(open(os.path.join(build, model, 'shell_build.json' if model in SHELLS else 'piece_build.json')))


def emat_res():
    name = 'TT_Cave_Shell.emat' if EMAT == 'cave' else 'TT_Cave_Shell_Day.emat'
    meta = open(os.path.join(MOD, name + '.meta'), encoding='utf-8').read()
    return '{%s}%s%s' % (re.search(r'Name "\{([0-9A-F]{16})\}', meta).group(1), REL, name)


def xob_guid(model):
    """the GUID of an installed model, else the one this script gives it"""
    p = os.path.join(MOD, model + '.xob.meta')
    if os.path.exists(p):
        return re.search(r'Name "\{([0-9A-F]{16})\}', open(p, encoding='utf-8').read()).group(1)
    return guid(model + '.xob')


def xob_meta(model):
    rep = build_json(model)
    t = open(os.path.join(MOD, 'TT_Cave_Shell_Cascade.xob.meta'), encoding='utf-8').read()
    t = re.sub(r' Name "[^"]*"', ' Name "{%s}%s%s.xob"' % (guid(model + '.xob'), REL, model), t, count=1)
    a, b = t.index('   MaterialAssigns {'), t.index('   MeshParams {')
    block = '   MaterialAssigns {\n'
    lod0 = rep['slot_tris']['LOD0']
    slots = rep.get('slots_in_fbx') or list(lod0.keys())
    for s_ in slots:
        if lod0.get(s_, 0) <= 0:
            continue      # zero-tri slots have no faces in the FBX; assigning one triggers the Workbench 'Deleted materials' modal
        res_ = '{%s}%s%s.emat' % (guid(model + '.emat'), REL, model) if is_baked(model) else emat_res()
        block += '    MaterialAssignClass "{%s}" {\n     SourceMaterial "%s"\n     AssignedMaterial "%s"\n    }\n' % (guid(model + '.ma.' + s_), s_, res_)
    block += '   }\n'
    t = t[:a] + block + t[b:]
    t = t.replace('TT_Cave_Shell_Cascade', model)
    k = [0]

    def tid(m):
        k[0] += 1
        return '%s "{%s}"' % (m.group(1), guid('%s.tx%d' % (model, k[0])))
    return re.sub(r'(TXOCommonClass) "\{[0-9A-F]{16}\}"', tid, t)


def et_meta(name, rel):
    t = open(os.path.join(PSHELL, 'Cave_Shell_Cascade.et.meta'), encoding='utf-8').read()
    return re.sub(r' Name "[^"]*"', ' Name "{%s}%s"' % (guid(name + '.et'), rel), t, count=1)


def probe_block(name, aabb):
    lo, hi = aabb
    cx, cy, cz = [(lo[i] + hi[i]) / 2 for i in range(3)]
    sx, sy, sz = hi[0] - lo[0] - 2 * INSET_XZ, hi[1] - lo[1] - 2 * INSET_XZ, hi[2] - lo[2] - 2 * INSET_Y
    return (' {\n  GameEnvironmentProbeEntity : "{565470F7BA530E0D}Prefabs/Structures/Core/ProbeHouse_Base.et" {\n   ID "%s"\n   coords %.3f %.3f %.3f\n'
            '   LVReflectionBrightness -16\n   ReflectionColor 1 1 1 1\n   LVDiffuseBrightness -16\n   DiffuseColor 1 1 1 1\n   VisiblePercentBlack 90\n   VisiblePercentWhite 55\n'
            '   {\n    ProbeVolume : "{CD5BB05FBEEBAE01}Prefabs/Structures/Core/ProbeVolume_Base.et" {\n     ID "%s"\n     Box BoundingVolume "{%s}" {\n      Size %.2f %.2f %.2f\n'
            '     }\n    }\n   }\n  }\n }\n') % (guid(name + '.probe'), cx, cz, cy, guid(name + '.vol'), guid(name + '.box'), sx, sz, sy)


def shell_et(model):
    short = model[3:]
    info = scan.get(model + '.fbx')
    if not info or 'aabb' not in info:
        sys.exit('no scan for ' + model)
    return ('Building {\n ID "%s"\n UndergroundStructure 1\n components {\n  MeshObject "{%s}" {\n   Object "{%s}%s%s.xob"\n  }\n'
            '  RigidBody "{%s}" {\n   LayerPreset "BuildingFireView"\n   SimState Collision\n   ModelGeometry 1\n  }\n'
            '  GZ_TunnelExposureComponent "{%s}" {\n   m_bKeepRendered 1\n   m_bExposureControl 0\n  }\n }\n' % (
                guid(model + '.et.id'), guid(model + '.et.mesh'), guid(model + '.xob'), REL, model, guid(model + '.et.rb'), guid(model + '.et.exp'))
            + probe_block(short, info['aabb']) + '}\n')


def part_et(model):
    # dressing part: mesh + rigid body (collider UTM_<model>); no probe, no building flags: it lives inside the shell's volume
    return ('GenericEntity {\n ID "%s"\n components {\n  MeshObject "{%s}" {\n   Object "{%s}%s%s.xob"\n  }\n'
            '  RigidBody "{%s}" {\n   LayerPreset "BuildingFireView"\n   SimState Collision\n   ModelGeometry 1\n  }\n }\n}\n'
            % (guid(model + '.et.id'), guid(model + '.et.mesh'), xob_guid(model), REL, model, guid(model + '.et.rb')))


def dressed_et(shell_model, part_model):
    """the installed shell prefab text + one child: the dressing part at the origin"""
    short = shell_model[3:]
    src = open(os.path.join(PSHELL, short + '.et'), encoding='utf-8').read().replace('\r\n', '\n')
    part_rel = 'Prefabs/Tunnels/Caves/Parts/%s.et' % part_model[3:]
    pg = re.search(r'Name "\{([0-9A-F]{16})\}', open(os.path.join(PPARTS, part_model[3:] + '.et.meta'), encoding='utf-8').read()).group(1) if os.path.exists(
        os.path.join(PPARTS, part_model[3:] + '.et.meta')) else guid(part_model[3:] + '.et')
    child = (' GenericEntity : "{%s}%s" {\n  ID "%s"\n  components {\n   Hierarchy "{%s}" {\n   }\n  }\n  coords 0 0 0\n }\n'
             % (pg, part_rel, guid(short + '.dressed.child'), guid(short + '.dressed.hier')))
    assert src.rstrip().endswith('}')
    body = src.rstrip()[:-1]
    # the new entity id of the root must differ from the shell prefab it copies
    body = re.sub(r'^(Building \{\n ID ")[0-9A-F]{16}(")', lambda m: m.group(1) + guid(short + '.dressed.id') + m.group(2), body, count=1)
    return body + child + '}\n'


if stage == 'list':
    for m in MODELS:
        ok = os.path.exists(fbx_path(m))
        try:
            r = build_json(m)
            print('%-34s staged %-5s limit65k %-5s tris %s scan %s' % (m, ok, r.get('slot_limit_65000_ok'), r.get('tris'), (m + '.fbx') in scan))
        except FileNotFoundError:
            print('%-34s staged %s (no build json yet)' % (m, ok))
elif stage == 'tex':
    for m in MODELS:
        if is_baked(m):
            put_textures(m)
elif stage == 'meta':
    for m in MODELS:
        if not os.path.exists(fbx_path(m)) and not dry:
            sys.exit('staged FBX missing for ' + m)
        if is_baked(m):
            if not os.path.exists(os.path.join(MOD, m + '_NMO.tif')):      # else: installed by the tex stage
                put_textures(m)
            emat_, emat_meta_ = baked_emat(m)
            put(os.path.join(MOD, m + '.emat.meta'), emat_meta_)
            put(os.path.join(MOD, m + '.emat'), emat_)
        put(os.path.join(MOD, m + '.xob.meta'), xob_meta(m))
    print('emat used:', emat_res())
elif stage == 'fbx':
    for m in MODELS:
        if not os.path.exists(os.path.join(MOD, m + '.xob.meta')) and not dry:
            sys.exit('xob.meta missing for ' + m)
        copy(fbx_path(m), os.path.join(MOD, m + '.fbx'))
elif stage == 'prefab':
    for m in SHELLS:
        put(os.path.join(PSHELL, m[3:] + '.et'), shell_et(m))
        put(os.path.join(PSHELL, m[3:] + '.et.meta'), et_meta(m[3:], 'Prefabs/Tunnels/Caves/Shells/%s.et' % m[3:]))
    for d in DRESS:
        put(os.path.join(PPARTS, d[3:] + '.et'), part_et(d))
        put(os.path.join(PPARTS, d[3:] + '.et.meta'), et_meta(d[3:], 'Prefabs/Tunnels/Caves/Parts/%s.et' % d[3:]))
    for d in DRESS:
        shell = d[:-len('_Dressing')]
        put(os.path.join(PSHELL, shell[3:] + '_Dressed.et'), dressed_et(shell, d))
        put(os.path.join(PSHELL, shell[3:] + '_Dressed.et.meta'), et_meta(shell[3:] + '_Dressed', 'Prefabs/Tunnels/Caves/Shells/%s_Dressed.et' % shell[3:]))
else:
    sys.exit('list, tex, meta, fbx or prefab')

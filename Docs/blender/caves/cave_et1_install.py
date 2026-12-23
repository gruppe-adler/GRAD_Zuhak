"""Engine test 1 install (modular cave): Bubble shell + links 07 Porch / 09 Skylight + plugs Apron / Blister + the test prefab TT_CaveTest1.et.

  python -I cave_et1_install.py <engine_test1 staging folder> meta [--dry]     the five .xob.meta   (materials, collider surface, GUIDs from names)
  python -I cave_et1_install.py <engine_test1 staging folder> fbx  [--dry]     the five FBX (LAST; run after the metas are in and Workbench is idle)
  python -I cave_et1_install.py <engine_test1 staging folder> prefab [--dry]   five asset prefabs + TT_CaveTest1.et (needs the xobs built: the prefab refers to the xob GUIDs only)

Staging folder (outside the addon): shell\\TT_Cave_Shell_Bubble.fbx + shell_build.json, pieces\\<model>\\<model>.fbx + piece_build.json, placements.json (from cave_et1_placements.py).
New files only, nothing is overwritten. Materials: the existing Assets/Tunnels/Cave/Modular/TT_Cave_Shell_Day.emat (same four layers + mask as TT_Cave_Shell.emat, with ambient, so the test
is visible in daylight); `--emat cave` assigns TT_Cave_Shell.emat (ambient 0, fog off, needs lamps). No new texture is added (layers and mask are the installed Cave_* ones).
Prefab children: Enfusion coords = Blender (x, z, y); Enfusion angleY = - Blender yaw."""
import hashlib, json, os, re, sys

HERE = os.path.dirname(os.path.abspath(__file__))
ADDON = os.path.abspath(os.path.join(HERE, '..', '..', '..'))
CAVE = os.path.join(ADDON, 'Assets', 'Tunnels', 'Cave')
MOD = os.path.join(CAVE, 'Modular')
PREF = os.path.join(ADDON, 'Prefabs', 'Tunnels', 'TT')
stg, stage = sys.argv[1], sys.argv[2]
dry = '--dry' in sys.argv
EMAT = 'cave' if '--emat' in sys.argv and sys.argv[sys.argv.index('--emat') + 1] == 'cave' else 'day'
REL = 'Assets/Tunnels/Cave/Modular/'
MODELS = ['TT_Cave_Shell_Bubble', 'TT_Cave_Link_07_Porch', 'TT_Cave_Link_09_Skylight', 'TT_Cave_Plug_Apron', 'TT_Cave_Plug_Blister']
GUID_EMAT = {'cave': '4E25D1F0333DF7F6', 'day': None}


def guid(key):
    return hashlib.md5(('SP_ET1_' + key).encode()).hexdigest()[:16].upper()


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


def emat_res():
    name = 'TT_Cave_Shell.emat' if EMAT == 'cave' else 'TT_Cave_Shell_Day.emat'
    meta = open(os.path.join(MOD, name + '.meta'), encoding='utf-8').read()
    g = re.search(r'Name "\{([0-9A-F]{16})\}', meta).group(1)
    return '{%s}%s%s' % (g, REL, name)


def build_json(model):
    p = os.path.join(stg, 'shell', 'shell_build.json') if model.startswith('TT_Cave_Shell') else os.path.join(stg, 'pieces', model, 'piece_build.json')
    return json.load(open(p))


def fbx_path(model):
    return os.path.join(stg, 'shell', model + '.fbx') if model.startswith('TT_Cave_Shell') else os.path.join(stg, 'pieces', model, model + '.fbx')


def xob_meta(model):
    rep = build_json(model)
    t = open(os.path.join(MOD, 'TT_Cave_Shell_Hall_Lake.xob.meta'), encoding='utf-8').read()
    t = re.sub(r' Name "[^"]*"', ' Name "{%s}%s%s.xob"' % (guid(model + '.xob'), REL, model), t, count=1)
    a, b = t.index('   MaterialAssigns {'), t.index('   MeshParams {')
    block = '   MaterialAssigns {\n'
    em = emat_res()
    for s_ in rep['slots_in_fbx']:
        block += '    MaterialAssignClass "{%s}" {\n     SourceMaterial "%s"\n     AssignedMaterial "%s"\n    }\n' % (guid(model + '.ma.' + s_), s_, em)
    block += '   }\n'
    t = t[:a] + block + t[b:]
    t = t.replace('TT_Cave_Shell_Hall_Lake', model)
    k = [0]

    def tid(m):
        k[0] += 1
        return '%s "{%s}"' % (m.group(1), guid('%s.tx%d' % (model, k[0])))
    return re.sub(r'(TXOCommonClass) "\{[0-9A-F]{16}\}"', tid, t)


def et_meta(name):
    t = open(os.path.join(PREF, 'TT_Island_I1.et.meta'), encoding='utf-8').read()
    return re.sub(r' Name "[^"]*"', ' Name "{%s}Prefabs/Tunnels/TT/%s.et"' % (guid(name + '.et'), name), t, count=1)


def asset_et(model):
    return ('GenericEntity {\n ID "%s"\n components {\n  MeshObject "{%s}" {\n   Object "{%s}%s%s.xob"\n  }\n  RigidBody "{%s}" {\n   LayerPreset "BuildingFireView"\n   SimState Collision\n   ModelGeometry 1\n  }\n }\n}\n'
            % (guid(model + '.et.id'), guid(model + '.et.mesh'), guid(model + '.xob'), REL, model, guid(model + '.et.rb')))


if stage == 'meta':
    for m in MODELS:
        put(os.path.join(MOD, m + '.xob.meta'), xob_meta(m))
    print('emat used:', emat_res())
elif stage == 'fbx':
    for m in MODELS:
        if not os.path.exists(os.path.join(MOD, m + '.xob.meta')) and not dry:
            sys.exit('xob.meta missing for ' + m)
        copy(fbx_path(m), os.path.join(MOD, m + '.fbx'))
elif stage == 'prefab':
    for m in MODELS:
        put(os.path.join(PREF, m + '.et'), asset_et(m))
        put(os.path.join(PREF, m + '.et.meta'), et_meta(m))
    pl = json.load(open(os.path.join(stg, 'placements.json')))
    kids = []
    for i, c in enumerate(pl['children']):
        yaw = (-c['yaw'] + 180.0) % 360.0 - 180.0
        kids.append('  GenericEntity : "{%s}Prefabs/Tunnels/TT/%s.et" {\n   ID "%s"\n   components {\n    Hierarchy "{%s}" {\n    }\n   }\n   coords %.3f %.3f %.3f\n   angleY %.2f\n  }'
                    % (guid(c['model'] + '.et'), c['model'], guid('test1.child.%d' % i), guid('test1.hier.%d' % i), c['x'], c['z'], c['y'], yaw))
    et = 'GenericEntity {\n ID "%s"\n {\n%s\n }\n}\n' % (guid('test1.root'), '\n'.join(kids))
    put(os.path.join(PREF, 'TT_CaveTest1.et'), et)
    put(os.path.join(PREF, 'TT_CaveTest1.et.meta'), et_meta('TT_CaveTest1'))
else:
    sys.exit('meta, fbx or prefab')

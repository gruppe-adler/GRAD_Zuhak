r"""Engine test 5 install (modular cave): the 9 wave-2 vertical shell models (Crack, FaultSlot, Cascade, Collapse, Switchback, NuttyPutty, Breakdown, Hole, Breakthrough).
Same rules as cave_et1_install.py (nothing overwritten, nothing committed); TT_Cave_Shell_Hall_Lake is NOT handled here (it is already installed: FBX replace via cave_et4_install.py).

  python -I cave_et5_install.py <scratch root> meta [--dry]    the 9 .xob.meta (materials, collider surface, GUIDs from names)
  python -I cave_et5_install.py <scratch root> fbx [--dry]     the 9 FBX (LAST; run after the metas are in and Workbench is idle)
  python -I cave_et5_install.py <scratch root> prefab [--dry]  the 9 asset prefabs + .et.meta (needs the .xobs built)

Staging: <scratch root>\engine_test4\shell2\<model>\<model>.fbx + shell_build.json (from cave_shell_build.py).
<scratch root> is the shashpul_scratch folder. Materials: TT_Cave_Shell.emat (production, ambient 0, needs lamps);
`--emat day` uses TT_Cave_Shell_Day.emat for daylight viewing. No new textures.
After the prefab step: press 'Reload cave catalog' in the GZ tool settings so the kit sees the new rooms."""
import hashlib, json, os, re, sys

HERE = os.path.dirname(os.path.abspath(__file__))
ADDON = os.path.abspath(os.path.join(HERE, '..', '..', '..'))
MOD = os.path.join(ADDON, 'Assets', 'Tunnels', 'Cave', 'Modular')
PREF = os.path.join(ADDON, 'Prefabs', 'Tunnels', 'TT')
stg, stage = sys.argv[1], sys.argv[2]
dry = '--dry' in sys.argv
EMAT = sys.argv[sys.argv.index('--emat') + 1] if '--emat' in sys.argv else 'cave'
REL = 'Assets/Tunnels/Cave/Modular/'
GUID_EMAT = {'cave': '4E25D1F0333DF7F6', 'day': '07714F5D02C0F3DD'}
MODELS = ['TT_Cave_Shell_Crack', 'TT_Cave_Shell_FaultSlot', 'TT_Cave_Shell_Cascade', 'TT_Cave_Shell_Collapse',
          'TT_Cave_Shell_Switchback', 'TT_Cave_Shell_NuttyPutty', 'TT_Cave_Shell_Breakdown',
          'TT_Cave_Shell_Hole', 'TT_Cave_Shell_Breakthrough']


def guid(key):
    return hashlib.md5(('SP_ET5_' + key).encode()).hexdigest()[:16].upper()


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
    return json.load(open(os.path.join(stg, 'engine_test4', 'shell2', model, 'shell_build.json')))


def fbx_path(model):
    return os.path.join(stg, 'engine_test4', 'shell2', model, model + '.fbx')


def xob_meta(model):
    rep = build_json(model)
    t = open(os.path.join(MOD, 'TT_Cave_Shell_Hall_Lake.xob.meta'), encoding='utf-8').read()
    t = re.sub(r' Name "[^"]*"', ' Name "{%s}%s%s.xob"' % (guid(model + '.xob'), REL, model), t, count=1)
    a, b = t.index('   MaterialAssigns {'), t.index('   MeshParams {')
    block = '   MaterialAssigns {\n'
    em = emat_res()
    lod0 = rep['slot_tris']['LOD0']
    for s_ in rep['slots_in_fbx']:
        if lod0.get(s_, 0) <= 0:
            continue      # zero-tri slots (e.g. TT_Wood) have no faces in the FBX; assigning would trigger the workbench 'Deleted materials' modal
        block += '    MaterialAssignClass "{%s}" {\n     SourceMaterial "%s"\n     AssignedMaterial "%s"\n    }\n' % (guid(model + '.ma.' + s_), s_, em)
    block += '   }\n'
    t = t[:a] + block + t[b:]
    t = t.replace('TT_Cave_Shell_Hall_Lake', model)      # MeshParam <model>, GeometryParam UTM_<model>: the shell FBX has both
    k = [0]

    def tid(m):
        k[0] += 1
        return '%s "{%s}"' % (m.group(1), guid('%s.tx%d' % (model, k[0])))
    return re.sub(r'(TXOCommonClass) "\{[0-9A-F]{16}\}"', tid, t)


def et_meta(name):
    t = open(os.path.join(PREF, 'TT_Island_I1.et.meta'), encoding='utf-8').read()
    return re.sub(r' Name "[^"]*"', ' Name "{%s}Prefabs/Tunnels/TT/%s.et"' % (guid(name + '.et'), name), t, count=1)


def asset_et(model):
    # shell rooms: MeshObject + RigidBody like the other shells (the FBX carries the UTM_<model> collider)
    return ('GenericEntity {\n ID "%s"\n components {\n  MeshObject "{%s}" {\n   Object "{%s}%s%s.xob"\n  }\n  RigidBody "{%s}" {\n   LayerPreset "BuildingFireView"\n   SimState Collision\n   ModelGeometry 1\n  }\n }\n}\n'
            % (guid(model + '.et.id'), guid(model + '.et.mesh'), guid(model + '.xob'), REL, model, guid(model + '.et.rb')))


if stage == 'list':
    for m in MODELS:
        ok = os.path.exists(fbx_path(m))
        try:
            r = build_json(m)
            lim = r.get('slot_limit_65000_ok')
            print('%-30s staged %-5s limit65k %-5s tris %s' % (m, ok, lim, r.get('tris')))
        except FileNotFoundError:
            print('%-30s staged %s (no shell_build.json yet)' % (m, ok))
elif stage == 'meta':
    for m in MODELS:
        if not os.path.exists(fbx_path(m)) and not dry:
            sys.exit('staged FBX missing for ' + m)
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
else:
    sys.exit('list, meta, fbx or prefab')

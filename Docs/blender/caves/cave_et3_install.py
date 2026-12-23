r"""Engine test 3 install (modular cave): the 20 bent link variants (10 pieces x _Left / _Right) + asset prefabs + TT_CaveTest3_Gallery.et (left row and right row, unconnected).
Same order and rules as cave_et2_install.py (engine tests 1 and 2 are installed; this only ADDS the 20 models, nothing is overwritten, a second run stops at the first existing file).

  python -I cave_et3_install.py <engine_test3 staging folder> list                 what is staged and what each step would write
  python -I cave_et3_install.py <engine_test3 staging folder> meta   [--dry]       the .xob.meta of every model      (step 1, Workbench idle)
  python -I cave_et3_install.py <engine_test3 staging folder> fbx    [--dry]       the FBX of every model, LAST of the model files (Workbench imports them; wait for every .xob)
  python -I cave_et3_install.py <engine_test3 staging folder> prefab [--dry]       asset prefabs + TT_CaveTest3_Gallery.et (needs the .xob built)
  add  --to <folder outside the addon>   to write the same files into <folder>\Assets\... / <folder>\Prefabs\... instead of the addon (the staged install tree).
Staging folder (outside the addon): pieces\<model>\<model>.fbx + piece_build.json (model = TT_Cave_Link_NN_Name_Left / _Right, the names the catalog (cave_catalog_export.py) expects).
After the prefab step: run cave_catalog_export.py again (the _Left / _Right link lines then get their prefab) and press 'Reload cave catalog' in the GZ tool settings.
Every slot uses the installed TT_Cave_Shell_Day.emat; the MaterialAssigns list only slots that have triangles in LOD0."""
import hashlib, json, os, re, shutil, sys

HERE = os.path.dirname(os.path.abspath(__file__))
ADDON = os.path.abspath(os.path.join(HERE, '..', '..', '..'))
MOD = os.path.join(ADDON, 'Assets', 'Tunnels', 'Cave', 'Modular')
PREF = os.path.join(ADDON, 'Prefabs', 'Tunnels', 'TT')
stg, stage = sys.argv[1], sys.argv[2]
dry = '--dry' in sys.argv
TO = os.path.abspath(sys.argv[sys.argv.index('--to') + 1]) if '--to' in sys.argv else None
EMAT = 'cave' if '--emat' in sys.argv and sys.argv[sys.argv.index('--emat') + 1] == 'cave' else 'day'
REL = 'Assets/Tunnels/Cave/Modular/'
INSTALLED = []   # nothing is skipped: the staging folder only holds the bent variants


def guid(key):
    return hashlib.md5(('SP_ET3_' + key).encode()).hexdigest()[:16].upper()


def staged_models():
    out = []
    for kind, sub, js in (('shell', 'shell', 'shell_build.json'), ('piece', 'pieces', 'piece_build.json')):
        d = os.path.join(stg, sub)
        if not os.path.isdir(d):
            continue
        for m in sorted(os.listdir(d)):
            if os.path.exists(os.path.join(d, m, m + '.fbx')) and os.path.exists(os.path.join(d, m, js)) and m not in INSTALLED:
                out.append(m)
    return out


def build_json(model):
    p = os.path.join(stg, 'shell', model, 'shell_build.json') if model.startswith('TT_Cave_Shell') else os.path.join(stg, 'pieces', model, 'piece_build.json')
    return json.load(open(p))


def fbx_path(model):
    return (os.path.join(stg, 'shell', model, model + '.fbx') if model.startswith('TT_Cave_Shell') else os.path.join(stg, 'pieces', model, model + '.fbx'))


def tgt(path):
    return os.path.join(TO, os.path.relpath(path, ADDON)) if TO else path


def put(path, text):
    path = tgt(path)
    print('write', os.path.relpath(path, TO or ADDON))
    if os.path.exists(path):
        sys.exit('exists already, not overwriting: ' + path)
    if not dry:
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, 'w', encoding='utf-8', newline='\n') as f:
            f.write(text)


def copy(src, dst):
    dst = tgt(dst)
    print('copy ', os.path.relpath(dst, TO or ADDON))
    if os.path.exists(dst):
        sys.exit('exists already, not overwriting: ' + dst)
    if not dry:
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        shutil.copy2(src, dst)


def emat_res():
    name = 'TT_Cave_Shell.emat' if EMAT == 'cave' else 'TT_Cave_Shell_Day.emat'
    meta = open(os.path.join(MOD, name + '.meta'), encoding='utf-8').read()
    g = re.search(r'Name "\{([0-9A-F]{16})\}', meta).group(1)
    return '{%s}%s%s' % (g, REL, name)


def xob_meta(model):
    rep = build_json(model)
    t = open(os.path.join(MOD, 'TT_Cave_Shell_Hall_Lake.xob.meta'), encoding='utf-8').read()
    t = re.sub(r' Name "[^"]*"', ' Name "{%s}%s%s.xob"' % (guid(model + '.xob'), REL, model), t, count=1)
    a, b = t.index('   MaterialAssigns {'), t.index('   MeshParams {')
    block = '   MaterialAssigns {\n'
    em = emat_res()
    used = [s_ for s_ in rep['slots_in_fbx'] if rep['slot_tris']['LOD0'].get(s_, 0) > 0]
    for s_ in used:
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
            % (guid(model + '.et.id'), guid(model + '.et.mesh'), xob_guid(model), REL, model, guid(model + '.et.rb')))


def xob_guid(model):
    """GUID of the xob: from the addon's own .xob.meta when it is installed (test 1, or after our meta step), else the one the meta step will write."""
    p = os.path.join(MOD, model + '.xob.meta')
    if os.path.exists(p):
        return re.search(r'Name "\{([0-9A-F]{16})\}', open(p, encoding='utf-8').read()).group(1)
    return guid(model + '.xob')


def prefab_ref(model):
    """'{GUID}Prefabs/Tunnels/TT/<model>.et': read from the installed .et.meta (test 1 models) else the one this script writes."""
    p = os.path.join(PREF, model + '.et.meta')
    if os.path.exists(p):
        g = re.search(r'Name "\{([0-9A-F]{16})\}', open(p, encoding='utf-8').read()).group(1)
    else:
        g = guid(model + '.et')
    return '{%s}Prefabs/Tunnels/TT/%s.et' % (g, model)


def children_block(items, tag):
    kids = []
    for i, c in enumerate(items):
        yaw = (-c['yaw'] + 180.0) % 360.0 - 180.0
        kids.append('  GenericEntity : "%s" {\n   ID "%s"\n   components {\n    Hierarchy "{%s}" {\n    }\n   }\n   coords %.3f %.3f %.3f\n   angleY %.2f\n  }'
                    % (prefab_ref(c['model']), guid('%s.child.%d' % (tag, i)), guid('%s.hier.%d' % (tag, i)), c['x'], c['z'], c['y'], yaw))
    return 'GenericEntity {\n ID "%s"\n {\n%s\n }\n}\n' % (guid(tag + '.root'), '\n'.join(kids))


def gallery_items(models):
    """Every bent link, unconnected, yaw 0: the _Left row at y = 0, the _Right row at y = -32 (a link box is 12 x 27.8 m), 18 m apart, in piece order."""
    items = []
    for row, tag in enumerate(('_Left', '_Right')):
        links = sorted(m for m in models if m.endswith(tag))
        for i, m in enumerate(links):
            items.append(dict(model=m, x=18.0 * i, y=-32.0 * row, z=0.0, yaw=0.0))
    return items


models = staged_models()
if stage == 'list':
    for m in models:
        b = build_json(m)
        used = [s_ for s_ in b['slots_in_fbx'] if b['slot_tris']['LOD0'].get(s_, 0) > 0]
        print('%-34s LOD0 %7d  slots %s  (fbx %s)' % (m, b['tris']['LOD0'], {s_: b['slot_tris']['LOD0'][s_] for s_ in used}, 'ok' if os.path.exists(fbx_path(m)) else 'MISSING'))
    print('%d new models' % len(models))
elif stage == 'meta':
    for m in models:
        put(os.path.join(MOD, m + '.xob.meta'), xob_meta(m))
    print('emat used:', emat_res())
elif stage == 'fbx':
    for m in models:
        if not os.path.exists(tgt(os.path.join(MOD, m + '.xob.meta'))) and not dry:
            sys.exit('xob.meta missing for ' + m)
        copy(fbx_path(m), os.path.join(MOD, m + '.fbx'))
elif stage == 'prefab':
    for m in models:
        put(os.path.join(PREF, m + '.et'), asset_et(m))
        put(os.path.join(PREF, m + '.et.meta'), et_meta(m))
    put(os.path.join(PREF, 'TT_CaveTest3_Gallery.et'), children_block(gallery_items(models), 'gallery3'))
    put(os.path.join(PREF, 'TT_CaveTest3_Gallery.et.meta'), et_meta('TT_CaveTest3_Gallery'))
else:
    sys.exit('list, meta, fbx or prefab')

r"""Engine test 2 install (modular cave): the rest of the set (5 room shells, 8 links, 7 plugs) + asset prefabs + TT_CaveTest2.et (6-room layout) + TT_CaveTest2_Gallery.et (every new link and plug in a row).
Same install order and rules as cave_et1_install.py (engine test 1 is installed: Bubble shell, Porch, Skylight, Apron, Blister; those are only REFERENCED here, their GUIDs are read from the addon).

  python -I cave_et2_install.py <engine_test2 staging folder> list                 what is staged and what each step would write
  python -I cave_et2_install.py <engine_test2 staging folder> meta   [--dry]       the .xob.meta of every new model     (step 1, Workbench idle)
  python -I cave_et2_install.py <engine_test2 staging folder> fbx    [--dry]       the FBX of every new model, LAST of the model files (Workbench imports them; wait for the .xob)
  python -I cave_et2_install.py <engine_test2 staging folder> prefab [--dry]       asset prefabs + TT_CaveTest2.et + TT_CaveTest2_Gallery.et (needs the .xob built: the prefab refers to the xob GUID only)
  add  --to <folder outside the addon>   to write the same files into <folder>\Assets\... / <folder>\Prefabs\... instead of the addon (the staged install tree, `install_tree` in the staging folder);
       the real install is then: copy that tree into the addon in the order meta -> (wait) fbx -> (wait for the .xob) prefab, or run the three steps without --to.

Staging folder (outside the addon): shell\\<model>\\<model>.fbx + shell_build.json, pieces\\<model>\\<model>.fbx + piece_build.json, placements.json (from cave_et1_placements.py on the layout's placements_rooms_links.json).
New files only, nothing is overwritten (a second run stops at the first existing file). No new texture: every slot uses the installed TT_Cave_Shell_Day.emat (ambient on); `--emat cave` assigns TT_Cave_Shell.emat.
Differences to engine test 1: the MaterialAssigns list only the slots that have triangles in LOD0 (test 1 listed the empty TT_Wood / TT_Ground slots too, and Workbench then showed the modal
'Deleted materials' dialog); NOT verified that this avoids the dialog. Prefab children: Enfusion coords = Blender (x, z, y); angleY = - Blender yaw (as test 1)."""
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
INSTALLED = ['TT_Cave_Shell_Bubble', 'TT_Cave_Link_07_Porch', 'TT_Cave_Link_09_Skylight', 'TT_Cave_Plug_Apron', 'TT_Cave_Plug_Blister']   # engine test 1


def guid(key):
    return hashlib.md5(('SP_ET2_' + key).encode()).hexdigest()[:16].upper()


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
    """Every new link (row y = 0, 18 m apart: a link box is 12 x 27.8 m) and every new plug (row y = -26, 14 m apart), unconnected, all yaw 0."""
    items = []
    links = [m for m in models if m.startswith('TT_Cave_Link')]
    plugs = [m for m in models if m.startswith('TT_Cave_Plug')]
    for i, m in enumerate(links):
        items.append(dict(model=m, x=18.0 * i, y=0.0, z=0.0, yaw=0.0))
    for i, m in enumerate(plugs):
        items.append(dict(model=m, x=14.0 * i, y=-26.0, z=0.0, yaw=0.0))
    return items


models = staged_models()
if stage == 'list':
    for m in models:
        b = build_json(m)
        used = [s_ for s_ in b['slots_in_fbx'] if b['slot_tris']['LOD0'].get(s_, 0) > 0]
        print('%-34s LOD0 %7d  slots %s  (fbx %s)' % (m, b['tris']['LOD0'], {s_: b['slot_tris']['LOD0'][s_] for s_ in used}, 'ok' if os.path.exists(fbx_path(m)) else 'MISSING'))
    print('%d new models; engine test 1 models referenced only: %s' % (len(models), ', '.join(INSTALLED)))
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
    pl = json.load(open(os.path.join(stg, 'placements.json')))
    put(os.path.join(PREF, 'TT_CaveTest2.et'), children_block(pl['children'], 'test2'))
    put(os.path.join(PREF, 'TT_CaveTest2.et.meta'), et_meta('TT_CaveTest2'))
    put(os.path.join(PREF, 'TT_CaveTest2_Gallery.et'), children_block(gallery_items(models), 'gallery2'))
    put(os.path.join(PREF, 'TT_CaveTest2_Gallery.et.meta'), et_meta('TT_CaveTest2_Gallery'))
else:
    sys.exit('list, meta, fbx or prefab')

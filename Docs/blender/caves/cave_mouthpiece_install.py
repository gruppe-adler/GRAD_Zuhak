r"""Install the cave mouthpieces (TT_Cave_Mouthpiece_<cls>_<NN>_<Name>, built by cave_mouth_ring.py) into the addon.

  python -I cave_mouthpiece_install.py <staging folder with the .fbx/.json> list
  python -I cave_mouthpiece_install.py <staging folder> meta   [--dry] [--only 06,07]   step 1: the .xob.meta   (Workbench may run: a meta alone imports nothing)
  python -I cave_mouthpiece_install.py <staging folder> fbx    [--dry] [--only ...]     step 2: the FBX, LAST of the model files (Workbench imports it; wait for the .xob)
  python -I cave_mouthpiece_install.py <staging folder> prefab [--dry] [--only ...]     step 3: Prefabs/Tunnels/Pieces/Adapters/Adapter_Mouth_<cls>_<NN>_<Name>.et (needs the .xob: the prefab holds its GUID)
  --to <folder outside the addon> writes the same tree there instead of into the addon.

A piece is only installed when its report says: no open / non-manifold edges, every slot < 65000 triangles, a walk route for its own class (S/C/P) through the whole piece.
New files only, nothing is overwritten. Model: Assets/Tunnels/Cave/Modular/ (like the links), material TT_Cave_Shell_Day.emat for all three slots.
The tunnel kit reads the sockets from the model's memory points: "1" = the kit ring end, "2" = the room end (cave outlet side, same convention as Adapter_Cave)."""
import hashlib, json, os, re, shutil, sys

HERE = os.path.dirname(os.path.abspath(__file__))
ADDON = os.path.abspath(os.path.join(HERE, '..', '..', '..'))
MOD = os.path.join(ADDON, 'Assets', 'Tunnels', 'Cave', 'Modular')
PREF = os.path.join(ADDON, 'Prefabs', 'Tunnels', 'Pieces', 'Adapters')
REL = 'Assets/Tunnels/Cave/Modular/'
stg, stage = sys.argv[1], sys.argv[2]
dry = '--dry' in sys.argv
TO = os.path.abspath(sys.argv[sys.argv.index('--to') + 1]) if '--to' in sys.argv else None
ONLY = sys.argv[sys.argv.index('--only') + 1].split(',') if '--only' in sys.argv else None
TEMPLATE = os.path.join(MOD, 'TT_Cave_Link_07_Porch.xob.meta')


def guid(key):
    return hashlib.md5(('SP_MP_' + key).encode()).hexdigest()[:16].upper()


def tgt(p):
    return os.path.join(TO, os.path.relpath(p, ADDON)) if TO else p


def put(path, text):
    path = tgt(path)
    print('write', os.path.relpath(path, TO or ADDON))
    if os.path.exists(path):
        sys.exit('exists already, not overwriting: ' + path)
    if not dry:
        os.makedirs(os.path.dirname(path), exist_ok=True)
        open(path, 'w', encoding='utf-8', newline='\n').write(text)


def models():
    out = []
    for f in sorted(os.listdir(stg)):
        m = re.match(r'^(TT_Cave_Mouthpiece_([SCP])_(\d\d)_(\w+))\.json$', f)
        if not m or not os.path.exists(os.path.join(stg, m.group(1) + '.fbx')):
            continue
        if ONLY and m.group(3) not in ONLY:
            continue
        out.append((m.group(1), m.group(2), m.group(3), m.group(4)))
    return out


def verdict(model, cls):
    j = json.load(open(os.path.join(stg, model + '.json')))
    why = []
    if j.get('open_edges') or j.get('nonmanifold_edges'):
        why.append('open/non-manifold edges')
    if not j.get('slot_limit_65000_ok'):
        why.append('a slot >= 65000 tris')
    if not j['routes'].get(cls, {}).get('path_exists'):
        why.append('no %s route: %s' % (cls, j['routes'].get(cls, {}).get('reason')))
    return j, why


def prefab_name(model):
    return 'Adapter_Mouth_' + model[len('TT_Cave_Mouthpiece_'):]      # Adapter_Mouth_<cls>_<NN>_<Name>: the tunnel catalog and the snap tool find the mouthpieces by this prefix


def xob_meta(model):
    t = open(TEMPLATE, encoding='utf-8').read()
    t = re.sub(r' Name "[^"]*"', ' Name "{%s}%s%s.xob"' % (guid(model + '.xob'), REL, model), t, count=1)
    t = t.replace('TT_Cave_Link_07_Porch', model)
    for slot in ('TT_Earth_B', 'TT_Ground', 'TT_Earth'):
        pass
    k = [0]

    def rid(m):
        k[0] += 1
        return '%s "{%s}"' % (m.group(1), guid('%s.id%d' % (model, k[0])))
    t = re.sub(r'(MaterialAssignClass|TXOCommonClass) "\{[0-9A-F]{16}\}"', rid, t)
    return t


def xob_guid(model):
    p = os.path.join(MOD, model + '.xob.meta')
    if os.path.exists(p):
        return re.search(r'Name "\{([0-9A-F]{16})\}', open(p, encoding='utf-8').read()).group(1)
    return guid(model + '.xob')


def et(model):
    n = model
    return ('Building {\n ID "%s"\n UndergroundStructure 1\n components {\n  MeshObject "{%s}" {\n   Object "{%s}%s%s.xob"\n  }\n'
            '  RigidBody "{%s}" {\n   LayerPreset "BuildingFireView"\n   SimState Collision\n   ModelGeometry 1\n  }\n'
            '  GZ_TunnelExposureComponent "{%s}" {\n   m_bKeepRendered 1\n   m_bExposureControl 0\n  }\n }\n}\n'
            % (guid(n + '.et.id'), guid(n + '.et.mesh'), xob_guid(n), REL, n, guid(n + '.et.rb'), guid(n + '.et.exp')))


def et_meta(pname):
    t = open(os.path.join(ADDON, 'Prefabs', 'Tunnels', 'Caves', 'Links', 'Cave_Link_07_Porch.et.meta'), encoding='utf-8').read()
    return re.sub(r' Name "[^"]*"', ' Name "{%s}Prefabs/Tunnels/Pieces/Adapters/%s.et"' % (guid(pname + '.et'), pname), t, count=1)


ms = models()
if stage == 'list':
    for model, cls, nn, nm in ms:
        j, why = verdict(model, cls)
        print('%-44s %s LOD0 %6d  %s' % (model, cls, j['tris'][model + '_LOD0']['total'], 'OK' if not why else 'NOT INSTALLABLE: ' + '; '.join(why)))
    sys.exit(0)
for model, cls, nn, nm in ms:
    j, why = verdict(model, cls)
    if why:
        print('skip', model, '-', '; '.join(why))
        continue
    if stage == 'meta':
        put(os.path.join(MOD, model + '.xob.meta'), xob_meta(model))
    elif stage == 'fbx':
        if not dry and not os.path.exists(tgt(os.path.join(MOD, model + '.xob.meta'))):
            sys.exit('xob.meta missing for ' + model)
        dst = tgt(os.path.join(MOD, model + '.fbx'))
        print('copy ', os.path.relpath(dst, TO or ADDON))
        if os.path.exists(dst):
            sys.exit('exists already, not overwriting: ' + dst)
        if not dry:
            os.makedirs(os.path.dirname(dst), exist_ok=True)
            shutil.copy2(os.path.join(stg, model + '.fbx'), dst)
    elif stage == 'prefab':
        pn = prefab_name(model)
        put(os.path.join(PREF, pn + '.et'), et(model))
        put(os.path.join(PREF, pn + '.et.meta'), et_meta(pn))
    else:
        sys.exit('list, meta, fbx or prefab')

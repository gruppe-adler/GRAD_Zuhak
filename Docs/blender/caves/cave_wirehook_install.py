"""Install of TT_Cave_Wire_Hook: the rusty anchor GZ_CaveWire spawns at every hook point (see cave_wirehook_build.py).
No new textures: the single material slot TT_Earth maps to the shell emat, like the cave pieces.

  python -I cave_wirehook_install.py <wirehook staging folder> meta [--dry]    the .xob.meta (materials, GUIDs)
  python -I cave_wirehook_install.py <wirehook staging folder> prefab [--dry]  Prefabs/Tunnels/Caves/Parts/Cave_Wire_Hook.et + .et.meta
  python -I cave_wirehook_install.py <wirehook staging folder> fbx [--dry]     the FBX (LAST; Workbench running and idle)

Staging folder (outside the addon): TT_Cave_Wire_Hook.fbx + wirehook_build.json.
emat: default TT_Cave_Shell.emat (production, ambient 0, matches the installed shells); `--emat day` uses TT_Cave_Shell_Day.emat
for the daylight test world. With `--model <name>` the same three stages install one part of cave_wirering_build.py
(TT_Cave_Wire_Ring, TT_Cave_Wire_Pin_<cm>) from that staging folder. New files only, nothing overwritten, nothing committed.
GZ_CaveWire.c already references the prefab GUID {7D4153F679F98D44}."""
import hashlib, json, os, re, sys

HERE = os.path.dirname(os.path.abspath(__file__))
ADDON = os.path.abspath(os.path.join(HERE, '..', '..', '..'))
MOD = os.path.join(ADDON, 'Assets', 'Tunnels', 'Cave', 'Modular')
PREF = os.path.join(ADDON, 'Prefabs', 'Tunnels', 'Caves', 'Parts')
stg, stage = sys.argv[1], sys.argv[2]
ONE = sys.argv[sys.argv.index('--model') + 1] if '--model' in sys.argv else None      # the ring and pins (cave_wirering_build.py)
dry = '--dry' in sys.argv
EMAT = sys.argv[sys.argv.index('--emat') + 1] if '--emat' in sys.argv else 'cave'
REL = 'Assets/Tunnels/Cave/Modular/'
MODEL = ONE or 'TT_Cave_Wire_Hook'
PNAME = MODEL[3:]  # prefab name after the 2026-12-20 rename (prefabs dropped the TT_ prefix)
GUID_EMAT = {'cave': '4E25D1F0333DF7F6', 'day': '07714F5D02C0F3DD'}


def guid(key):
    return hashlib.md5(('SP_HOOK_' + key).encode()).hexdigest()[:16].upper()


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


def xob_meta():
    slots = ['TT_Earth']
    if not ONE:
        slots = json.load(open(os.path.join(stg, 'wirehook_build.json')))['slots_in_fbx']
    t = open(os.path.join(MOD, 'TT_Cave_Shell_Hall_Lake.xob.meta'), encoding='utf-8').read()
    t = re.sub(r' Name "[^"]*"', ' Name "{%s}%s%s.xob"' % (guid(MODEL + '.xob'), REL, MODEL), t, count=1)
    a, b = t.index('   MaterialAssigns {'), t.index('   MeshParams {')
    block = '   MaterialAssigns {\n'
    em = emat_res()
    for s_ in slots:
        block += '    MaterialAssignClass "{%s}" {\n     SourceMaterial "%s"\n     AssignedMaterial "%s"\n    }\n' % (guid(MODEL + '.ma.' + s_), s_, em)
    block += '   }\n'
    t = t[:a] + block + t[b:]
    t = t.replace('TT_Cave_Shell_Hall_Lake', MODEL)
    # the hook has no collider: drop the GeometryParams block (the template's UTM_<shell> would point at nothing)
    ga, gb = t.index('   GeometryParams {'), t.index('   Common TXOCommonClass')
    t = t[:ga] + t[gb:]
    # MeshParam is keyed by the mesh name in the FBX
    t = t.replace('MeshParam %s {' % MODEL, 'MeshParam %s_LOD0 {' % MODEL)
    k = [0]

    def tid(m):
        k[0] += 1
        return '%s "{%s}"' % (m.group(1), guid('%s.tx%d' % (MODEL, k[0])))
    return re.sub(r'(TXOCommonClass) "\{[0-9A-F]{16}\}"', tid, t)


def et_meta(name):
    t = open(os.path.join(ADDON, 'Prefabs', 'Tunnels', 'Caves', 'Islands', 'Island_I1.et.meta'), encoding='utf-8').read()
    return re.sub(r' Name "[^"]*"', ' Name "{%s}Prefabs/Tunnels/Caves/Parts/%s.et"' % (guid(name + '.et'), name), t, count=1)


def asset_et():
    # pure mesh GenericEntity (like TT_Sup_Wire_Straight_4.et): no RigidBody, no collision - the hook is decoration
    return ('GenericEntity {\n ID "%s"\n components {\n  MeshObject "{%s}" {\n   Object "{%s}%s%s.xob"\n  }\n }\n}\n'
            % (guid(MODEL + '.et.id'), guid(MODEL + '.et.mesh'), guid(MODEL + '.xob'), REL, MODEL))


if stage == 'meta':
    put(os.path.join(MOD, MODEL + '.xob.meta'), xob_meta())
    print('emat used:', emat_res())
elif stage == 'prefab':
    put(os.path.join(PREF, PNAME + '.et'), asset_et())
    put(os.path.join(PREF, PNAME + '.et.meta'), et_meta(PNAME))
elif stage == 'fbx':
    if not os.path.exists(os.path.join(MOD, MODEL + '.xob.meta')) and not dry:
        sys.exit('xob.meta missing')
    copy(os.path.join(stg, MODEL + '.fbx'), os.path.join(MOD, MODEL + '.fbx'))
else:
    sys.exit('meta, prefab or fbx')

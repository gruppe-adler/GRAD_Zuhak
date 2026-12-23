r"""Engine test 4 install (modular cave): replaces the FBX of already installed cave models by the mesh-quality rebuild (large triangles split, small holes closed, flaps removed).
Only the FBX changes: the installed .xob.meta, prefabs and materials stay (same model names, same slots). Workbench re-imports a changed FBX by itself and rebuilds the .xob.

  python -I cave_et4_install.py <engine_test4 staging folder> list                          what is staged, which installed model it replaces, slot check against the installed .xob.meta
  python -I cave_et4_install.py <engine_test4 staging folder> check                          same, exit code 1 if a slot list differs (a differing slot list makes Workbench show the modal 'Deleted materials' dialog)
  python -I cave_et4_install.py <engine_test4 staging folder> fbx <backup folder> [--dry]    backs up each installed FBX to <backup folder> (MUST be outside the addon) and copies the new one over it
  python -I cave_et4_install.py <engine_test4 staging folder> restore <backup folder>        copies the backups back (each FBX is a plain file copy)

Staging folder (outside the addon): shell\<model>\<model>.fbx + shell_build.json, pieces\<model>\<model>.fbx + piece_build.json.
Run `fbx` with Workbench running and idle; wait for the .xob of each model (Workbench log: no 'Failed to load'), and watch for a modal dialog (click OK). Nothing is committed by this script."""
import json, os, re, shutil, sys

HERE = os.path.dirname(os.path.abspath(__file__))
ADDON = os.path.abspath(os.path.join(HERE, '..', '..', '..'))
MOD = os.path.join(ADDON, 'Assets', 'Tunnels', 'Cave', 'Modular')
stg, cmd = sys.argv[1], sys.argv[2]
dry = '--dry' in sys.argv


def staged():
    out = []
    for sub, js in (('shell', 'shell_build.json'), ('pieces', 'piece_build.json')):
        d = os.path.join(stg, sub)
        if os.path.isdir(d):
            for m in sorted(os.listdir(d)):
                if os.path.exists(os.path.join(d, m, m + '.fbx')) and os.path.exists(os.path.join(d, m, js)):
                    out.append((m, os.path.join(d, m, m + '.fbx'), os.path.join(d, m, js)))
    return out


def installed_slots(model):
    p = os.path.join(MOD, model + '.xob.meta')
    if not os.path.exists(p):
        return None
    return re.findall(r'SourceMaterial "([^"]+)"', open(p, encoding='utf-8').read())


def new_slots(js):
    r = json.load(open(js))
    lod0 = r['slot_tris']['LOD0']
    return [k for k, v in lod0.items() if v > 0]


def check():
    bad = 0
    for m, fbx, js in staged():
        old, new = installed_slots(m), new_slots(js)
        inst = os.path.exists(os.path.join(MOD, m + '.fbx'))
        ok = old is not None and sorted(old) == sorted(new)
        r = json.load(open(js))
        lim = r.get('slot_limit_65000_ok')
        print('%-34s installed %-5s slots %-4s limit65k %-5s tris %s' % (m, inst, 'same' if ok else 'DIFF (installed %s, new %s)' % (old, new), lim, r.get('tris')))
        if not (inst and ok and lim):
            bad += 1
    return bad


if cmd in ('list', 'check'):
    sys.exit(1 if check() and cmd == 'check' else 0)
bk = os.path.abspath(sys.argv[3])
if os.path.commonpath([bk, ADDON]) == ADDON:
    sys.exit('backup folder must be OUTSIDE the addon (Workbench indexes every resource file there)')
if cmd == 'fbx':
    if check():
        sys.exit('slot check failed, nothing written')
    for m, fbx, js in staged():
        dst = os.path.join(MOD, m + '.fbx')
        print('backup + replace', m)
        if not dry:
            os.makedirs(bk, exist_ok=True)
            shutil.copy2(dst, os.path.join(bk, m + '.fbx.bak'))
            shutil.copy2(fbx, dst)
elif cmd == 'restore':
    for m, fbx, js in staged():
        b = os.path.join(bk, m + '.fbx.bak')
        if os.path.exists(b):
            print('restore', m)
            if not dry:
                shutil.copy2(b, os.path.join(MOD, m + '.fbx'))
else:
    sys.exit('unknown command ' + cmd)

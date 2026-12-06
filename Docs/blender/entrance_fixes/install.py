"""Copies the staged fixes into the addon (originals kept in backup/ as .bak), models last, and has a running Workbench
build them (never "register": it opens a dialog that blocks the connection).
    python install.py             check and copy
    python install.py build       ask Workbench to rebuild what was copied
EF_STAGE: the staging folder, which must be OUTSIDE the addon."""
import json, os, shutil, socket, struct, sys, time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from lib import *

assert not os.path.abspath(STAGE).lower().startswith(ADDON.lower()), 'the staging folder must not be inside the addon'


def staged():
    out = []
    for folder, dirs, names in os.walk(STAGE):
        dirs[:] = [d for d in dirs if d != '_original']
        out += [os.path.relpath(os.path.join(folder, n), STAGE).replace('\\', '/') for n in names]
    order = lambda r: (r.endswith('.fbx'), r.endswith('.et'), r.endswith('.xob.meta'), r)
    return sorted(out, key=order)


def full(rel):
    return os.path.join(ADDON, *rel.split('/'))


def install():
    files = staged()
    # nothing may have changed in the addon since it was built from
    newer = [r for r in files if os.path.exists(full(r)) and not os.path.exists(backup_path(r))
             and os.path.getmtime(full(r)) > os.path.getmtime(stage(r))]
    assert not newer, ('changed in the addon since staging', newer)
    for rel in files:
        if os.path.exists(full(rel)) and not os.path.exists(backup_path(rel)):
            os.makedirs(os.path.dirname(backup_path(rel)), exist_ok=True)
            shutil.copy2(full(rel), backup_path(rel))
    pause = True
    for rel in files:
        if rel.endswith('.fbx') and pause:
            time.sleep(5)                       # materials and import settings are in place before any model changes
            pause = False
        new = not os.path.exists(full(rel))
        os.makedirs(os.path.dirname(full(rel)), exist_ok=True)
        shutil.copyfile(os.path.join(STAGE, *rel.split('/')), full(rel))
        print('NEW    ' if new else 'CHANGED', rel, flush=True)


def build():
    source = open(os.path.join(ADDON, 'Docs', 'blender', 'red_city_castle', 'rebuild_wb.py')).read()
    scope = {'socket': socket, 'struct': struct, 'json': json, 'os': os, 'time': time}
    exec(source[source.index('def pascal'):source.index('def files')], scope)
    files = staged()
    todo = [(r[:-5], None) for r in files if r.endswith('.png.meta')]
    todo += [(r, r[:-4] + '.edds') for r in files if r.endswith('.png')]
    todo += [(r, None) for r in files if r.endswith('.emat')]
    todo += [(r, r[:-4] + '.xob') for r in files if r.endswith('.fbx')]
    todo += [(r, None) for r in files if r.endswith('.et')]
    for rel, built in todo:
        start = time.time()
        scope['call']('EMCP_WB_Resources', action='rebuild', path=rel)
        if not built:
            print(rel, 'asked', flush=True)
            continue
        fresh = lambda: os.path.exists(full(built)) and os.path.getmtime(full(built)) >= os.path.getmtime(full(rel)) - 1
        while time.time() < start + 150 and not fresh():
            time.sleep(1)
        print(rel, 'built' if fresh() else 'NOT BUILT', flush=True)


if __name__ == '__main__':
    build() if sys.argv[1:] == ['build'] else install()

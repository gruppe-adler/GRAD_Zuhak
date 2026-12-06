"""Asks the running Workbench to build the support kit's own files and waits for the outputs.
  python ts_wb.py textures | models | prefabs"""
import json, os, socket, struct, sys, time

HERE = os.path.dirname(os.path.abspath(__file__))
ADDON = os.path.normpath(os.path.join(HERE, '..', '..', '..'))
src = open(os.path.join(ADDON, 'Docs', 'blender', 'red_city_castle', 'rebuild_wb.py')).read()
exec(src[src.index('def pascal'):src.index('def files')])


def run(folder, ext, built_ext):
    full = os.path.join(ADDON, *folder.split('/'))
    todo = sorted(f for f in os.listdir(full) if f.endswith(ext))
    ok = 0
    for f in todo:
        source = os.path.join(full, f)
        built = os.path.splitext(source)[0] + built_ext if built_ext else None
        call('EMCP_WB_Resources', action='rebuild', path=folder + '/' + f)
        if built:
            end = time.time() + 90
            while time.time() < end and not (os.path.exists(built) and os.path.getmtime(built) >= os.path.getmtime(source) - 1):
                time.sleep(1)
            good = os.path.exists(built) and os.path.getmtime(built) >= os.path.getmtime(source) - 1
        else:
            good = True
        ok += good
        print(f, 'ok' if good else 'NOT BUILT', flush=True)
        if not good:
            break
    print('built %d of %d' % (ok, len(todo)))


what = sys.argv[1]
if what == 'textures':
    run('Assets/Tunnels/TT/Support/Textures', '.tif', '.edds')
    run('Assets/Tunnels/TT/Support/Textures', '.png', '.edds')
    run('Assets/Tunnels/TT/Support/Data', '.emat', None)
elif what == 'models':
    run('Assets/Tunnels/TT/Support', '.fbx', '.xob')
else:
    run('Prefabs/Tunnels/TT/Support', '.et', None)

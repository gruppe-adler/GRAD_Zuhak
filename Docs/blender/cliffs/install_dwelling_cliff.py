"""Puts the cliff round the dwelling (prep_dwelling_cliff.py, then integrate_meshy_cliffs.py with DWELL_CLIFF_SRC) into the addon.
Same rules as install_tunnel_cliffs.py: metas and materials before the FBX (Workbench imports with these GUIDs), a file that
already has a GUID in the addon keeps it, loose stones the importer scattered where people walk are dropped.

  python -I Docs/blender/cliffs/install_dwelling_cliff.py <staging folder> tex|assets|prefabs [--dry] [--karez]
  order: tex -> (Workbench builds the .edds) -> assets -> rebuild the FBX -> prefabs

<staging folder> holds Dwelling.json (prep_dwelling_cliff.py) and stage/ (the importer's output, CLIFF_STAGE_DIR). The room
prefab gets its cliff child from Docs/blender/rooms_new/rn_install.py (RN_DWELL_CLIFF_JSON = <staging folder>/Dwelling.json).
--karez: the same for the karez outlet (Karez.json, Cliff_Karez; prep_karez_cliff.py); its prefabs come from karez_install.py.
"""
import glob, json, math, os, re, shutil, sys, time

sys.path.append(os.path.dirname(os.path.abspath(__file__)))
from prefab_children_follow import follow

ADDON = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', '..'))
STAGE, PHASE = sys.argv[1], sys.argv[2]
DRY = '--dry' in sys.argv
CLIFFS = 'Prefabs/Rocks/Cliffs'
SET = 'Karez' if '--karez' in sys.argv else 'Dwelling'
ASSET = 'Cliff_' + SET
NAME = re.compile(r'Name "\{([0-9A-F]{16})\}([^"]+)"')


def full(rel):
    return os.path.join(ADDON, rel.replace('/', os.sep))


def read(path):
    with open(path, encoding='utf-8') as f:
        return f.read()


def put(rel, text):
    print('write', rel)
    if DRY:
        return
    path = full(rel)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, 'w', encoding='utf-8', newline='\n') as f:
        f.write(text)


def copy(src, rel):
    print('copy ', rel)
    if DRY:
        return
    dst = full(rel)
    os.makedirs(os.path.dirname(dst), exist_ok=True)
    shutil.copyfile(src, dst)


def read_bytes(path):
    with open(path, 'rb') as f:
        return f.read()


def staged():
    root = os.path.join(STAGE, 'stage')
    files = [p for p in glob.glob(os.path.join(root, ASSET, '**', '*'), recursive=True) if os.path.isfile(p)]
    files += glob.glob(os.path.join(root, ASSET + '*.et')) + glob.glob(os.path.join(root, ASSET + '*.et.meta'))
    assert files, 'nothing staged for ' + ASSET
    return {CLIFFS + '/' + os.path.relpath(p, root).replace(os.sep, '/'): p for p in files}


def keep_guids(files):
    swap = {}
    for rel, path in files.items():
        if rel.endswith('.meta') and os.path.exists(full(rel)):
            old, new = NAME.search(read(full(rel))), NAME.search(read(path))
            if old and new and old.group(1) != new.group(1):
                swap[new.group(1)] = old.group(1)
    return swap


def place(rel, path, swap):
    if rel.endswith(('.meta', '.emat', '.et', '.json')):
        text = read(path)
        for new, old in swap.items():
            text = text.replace('{%s}' % new, '{%s}' % old)
        put(rel, text)
    else:
        copy(path, rel)


def in_the_way():
    """cliff-local Enfusion points (x, height, z) where loose stones must not lie: the niche's floor out to 6 m, the room, the back cut"""
    info = json.load(open(os.path.join(STAGE, SET + '.json')))
    yaw = math.radians(info['room_yaw_deg'])
    t = info['room_t']
    ca, sa = math.cos(yaw), math.sin(yaw)

    def to_room(x, y):                       # cliff (Blender x, y) -> room frame
        x, y = x - t[0], y - t[1]
        return ca * x + sa * y, -sa * x + ca * y
    rc = info.get('room_box', [-4.5, -9.0, 4.5, 4.5])      # room frame xy box: the room, the niche and its floor out to 6 m

    def test(x, height, z):
        rx, ry = to_room(x, z)
        if rc[0] < rx < rc[2] and rc[1] < ry < rc[3] and height - t[2] < 3.0:
            return True
        for zone in info['protect']:          # the back cut
            a, b = zone['a'], zone['b']
            ab = (b[0] - a[0], b[1] - a[1])
            L2 = ab[0] ** 2 + ab[1] ** 2
            tt = max(0.0, min(1.0, ((x - a[0]) * ab[0] + (z - a[1]) * ab[1]) / max(L2, 1e-9)))
            if math.hypot(x - a[0] - ab[0] * tt, z - a[1] - ab[1] * tt) < zone['r'] + 0.5:
                return True
        return False
    return test


files = staged()
swap = keep_guids(files)
if PHASE == 'tex':                          # FIRST (Workbench running): the maps and their metas; wait for the .edds, then 'assets'
    for rel in sorted((r for r in files if r.endswith(('.tif', '.edds.meta'))), key=lambda f: 0 if f.endswith('.meta') else 1):
        place(rel, files[rel], swap)
elif PHASE == 'assets':                     # emats, the xob.meta, then the FBX; maps only if 'tex' was skipped
    assets = {rel: p for rel, p in files.items() if not rel.endswith(('.et', '.et.meta'))
              and not (rel.endswith(('.tif', '.edds.meta')) and os.path.exists(full(rel)))}     # 'tex' put them; Workbench rewrites the metas
    order = sorted(assets, key=lambda f: 0 if f.endswith('.meta') else 2 if f.endswith('.fbx') else 1)
    for rel in order:
        if not rel.endswith('.fbx'):
            place(rel, assets[rel], swap)
    time.sleep(0 if DRY else 3)
    for rel in order:
        if rel.endswith('.fbx'):
            copy(assets[rel], rel)
elif PHASE == 'prefabs':
    test = in_the_way()
    pre = {rel: p for rel, p in files.items() if rel.endswith(('.et', '.et.meta'))}
    for rel in sorted(pre, key=lambda f: 0 if f.endswith('.meta') else 1):
        place(rel, pre[rel], swap)
        if rel.endswith('.et') and not DRY:
            dropped = []

            def stone(m):
                at = re.search(r'\n   coords ([-\d.e]+) ([-\d.e]+) ([-\d.e]+)', m.group(0))
                if at and test(*map(float, at.groups())):
                    dropped.append(1)
                    return ''
                return m.group(0)
            text = re.sub(r'  GenericEntity : "[^"]+" \{\n(?:   [^\n{]*\n|   components \{\n(?:    [^\n]*\n)*?   \}\n)*  \}\n', stone, read(full(rel)))
            put(rel, follow(text)[0])
            if dropped:
                print(rel, 'removed', len(dropped), 'stones from the walkway / the back cut')
else:
    raise SystemExit('phase: assets or prefabs')

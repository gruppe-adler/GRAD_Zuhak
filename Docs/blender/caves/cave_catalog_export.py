"""cave_catalog_export.py - writes GZ_CaveCatalog.txt, the piece catalog of the cave build kit (GZ tool, kit "Cave").

  python -I Docs/blender/caves/cave_catalog_export.py [--rooms <shell_ring dir>] [--rooms-list <file>] [--links <links_v3 dir>] [--plugs <plugs dir>] [--mouths <glob>] [--addon <addon root>] [--out <file>]...

Plain Python (no Blender): it only reads the JSON files the generators write. Defaults:
  rooms  %TEMP%\\shashpul_scratch\\shell_ring\\<dir>\\*_shellgen.json
         DATA-DRIVEN (2026-12-21): the rooms are the INSTALLED shell prefabs (glob Prefabs/Tunnels/Caves/Shells/Cave_Shell_*.et), so removed shells (Breakthrough,
         Breakdown, Hole, Crack, FaultSlot) are never written and a new shell appears by installing its prefab and re-running. A shell's generator json is found
         - by the (dir, name) list (--rooms-list file, or the built-in DEFAULT_ROOMS_LIST below; the json file names are generator names such as
           TT_Cave_Chamber_Bubble / TT_Cave_Ledge_Cascade, not the shell names, so they cannot be derived from the file name alone), or
         - automatically when a json follows the model-name convention TT_Cave_Shell_<name>_shellgen.json, or
         - not at all: then a shell whose name starts with another shell's name (Cave_Shell_Hall_Lake_Dressed) copies that room's footprint and outlets
           (same xob, only dressed / with a probe).
  links  %TEMP%\\shashpul_scratch\\links_v3\\<n>_<straight|left|right>\\TT_Cave_Link_<NN>_<Name>.json
  plugs  %TEMP%\\shashpul_scratch\\plugs_v4\\TT_Cave_OutletPlug_<variant>.json   (nine variants)
  mouths %TEMP%\\shashpul_scratch\\ring_v*\\TT_Cave_Mouthpiece_<S|C|P>_<NN>_<Name>.json (ring generator build jsons); only pieces whose prefab is installed
         (Prefabs/Tunnels/Pieces/Adapters/Adapter_Mouth_<S|C|P>_<NN>_<Name>.et) are written
  addon  the addon this script lives in (to look up which prefabs exist and their GUIDs in the .et.meta)
Outputs (all of them, when no --out is given):
  Documents\\My Games\\ArmaReforgerWorkbench\\profile\\GZ_CaveCatalog.txt         (what the tool reads: $profile:GZ_CaveCatalog.txt)
  Documents\\Shashpul_cave_grid\\engine_test1\\GZ_CaveCatalog.txt                   (durable copy)
Run it again after another piece has been installed (a piece whose prefab does not exist yet is written with an empty prefab: the tool greys it out).

FORMAT (text, ';' separated, '#' comment lines; every coordinate is in the BLENDER frame of the piece model: x right, y forward, z up, metres, degrees; the tool
converts to Enfusion (x, z, y) itself, so the numbers can be compared with the generator JSONs one to one):
  ROOM;<model>;<prefab>;<x0>;<y0>;<x1>;<y1>;<tile>                      footprint rectangle in the model frame (generator 'footprint', 4 m tiles)
  OUTLET;<index>;<fx>;<fy>;<fz>;<azimuth_deg>                            outlet floor point (socket empty z - 1.0) and the heading OUT of the room (Blender angle, 0 = +x, 90 = +y)
  LINK;<model>;<prefab>;<piece_no>;<variant>;<bend_deg>;<classes>;<box_xc>;<box_w>;<box_y0>;<box_y1>     classes = letters of the routes that exist: S walk, C crouch, P prone
  MOUTH;<model>;<prefab>;<class>                                        ring mouthpiece (a cave link end that narrows to a tunnel-kit ring); A = room end, B = kit ring end
  SOCK;<id>;<px>;<py>;<pz>;<into_x>;<into_y>;<into_z>                    sockets of the LINK, MOUTH or PLUG line above it; 'into' = the direction from the room INTO the piece = the heading of
                                                                          the room outlet it sits on (a link's B socket points back along the link)
  PLUG;<model>;<prefab>;<variant>                                         origin = outlet floor point, local +y = out of the room (SOCK A 0 0 0 into 0 1 0 follows)
A prefab field that is empty means: not installed (yet)."""
import glob, json, math, os, re, sys

HERE = os.path.dirname(os.path.abspath(__file__))
ADDON = os.path.abspath(os.path.join(HERE, '..', '..', '..'))
TMP = os.path.join(os.environ.get('LOCALAPPDATA', ''), 'Temp', 'shashpul_scratch')
DOCS = os.path.join(os.path.expanduser('~'), 'Documents')
args = sys.argv[1:]


def opt(name, default):
    return args[args.index(name) + 1] if name in args else default


ROOMS = opt('--rooms', os.path.join(TMP, 'shell_ring'))
LINKS = opt('--links', os.path.join(TMP, 'links_v3'))
PLUGS = opt('--plugs', os.path.join(TMP, 'plugs_v4'))
MOUTHS = opt('--mouths', os.path.join(TMP, 'ring_v*', 'TT_Cave_Mouthpiece_*.json'))
ROOMS_LIST = opt('--rooms-list', None)
ADDON = opt('--addon', ADDON)
OUTS = [opt('--out', None)] if '--out' in args else [
    os.path.join(DOCS, 'My Games', 'ArmaReforgerWorkbench', 'profile', 'GZ_CaveCatalog.txt'),
    os.path.join(DOCS, 'Shashpul_cave_grid', 'engine_test1', 'GZ_CaveCatalog.txt')]

# (shell_ring subdir, room name without the Cave_Shell_ prefix): the gen1 wave and the gen2 regen dirs. Lines whose prefab does
# not exist are skipped (removed shells), so this list may keep growing.
DEFAULT_ROOMS_LIST = [
    ('lake', 'Lake'), ('tri', 'Tri'), ('sump', 'Sump'), ('travertine', 'Travertine'), ('cleft', 'Cleft'), ('bubble', 'Bubble'),
    ('regen_lake', 'Hall_Lake'), ('regen_crack', 'Crack'), ('regen_faultslot', 'FaultSlot'), ('regen_cascade', 'Cascade'),
    ('regen_collapse', 'Collapse'), ('regen_switchback', 'Switchback'), ('regen_nuttyputty', 'NuttyPutty'), ('regen_breakdown', 'Breakdown'),
    ('regen_hole', 'Hole'), ('regen_breakthrough', 'Breakthrough'),
    ('levels_tiers', 'Tiers'), ('levels_gallery', 'Gallery'), ('levels_shelves', 'Shelves'), ('levels_undercut', 'Undercut'),
]
PLUG_VARIANTS = ['apron', 'blister', 'columns', 'drape', 'hood', 'slump', 'talus', 'twin', 'wedge']


def prefab_of(model):
    """since the 2026-12-20 prefab library rename (Docs/PrefabRename_2026-12-20.md) the prefabs have no TT_ prefix
    and sit in typed folders (Caves/Shells|Links|Plugs, Pieces/Adapters for the mouthpieces); the model names (TT_Cave_Shell_* etc.) are unchanged."""
    name = model[len('TT_'):] if model.startswith('TT_') else model
    if name.startswith('Cave_Shell_'):
        sub, folder = 'Shells', 'Caves'
    elif name.startswith('Cave_Link_'):
        sub, folder = 'Links', 'Caves'
    elif name.startswith('Cave_Plug_'):
        sub, folder = 'Plugs', 'Caves'
    elif name.startswith('Adapter_Mouth_'):
        sub, folder = 'Adapters', 'Pieces'
    else:
        return ''
    meta = os.path.join(ADDON, 'Prefabs', 'Tunnels', folder, sub, name + '.et.meta')
    if not os.path.isfile(meta):
        return ''
    m = re.search(r'Name\s+"(\{[0-9A-Fa-f]{16}\}Prefabs/Tunnels/%s/%s/%s\.et)"' % (folder, sub, re.escape(name)), open(meta, encoding='utf-8', errors='replace').read())
    return m.group(1) if m else ''


def pname(model):
    """the catalog names are the prefab names: no TT_ prefix since the library rename"""
    return model[3:] if model.startswith('TT_') else model


def f(v):
    return ('%.4f' % float(v)).rstrip('0').rstrip('.') if abs(float(v)) > 1e-9 else '0'


def shellgen_json(dirname):
    js = [x for x in glob.glob(os.path.join(ROOMS, dirname, '*_shellgen.json'))]
    return js[0] if js else None


def room_from_json(dirname, model):
    """ROOM + OUTLET lines of one shell from its generator json; returns None without the footprint/outlets when there is no json"""
    jf = shellgen_json(dirname)
    if not jf:
        return None
    info = json.load(open(jf))
    fp = info.get('footprint')
    if not fp:
        # recipe rooms (FaultSlot, Breakdown, Hole, Breakthrough) write no footprint: socket span along the axis,
        # opening width (pf) + 1 across; the rect only feeds the tool's overlap warning, so a close estimate is fine
        locs = [e['loc'] for e in info['socket_empties']]
        pf = max([o.get('pf', 4.0) for o in info['openings']] or [4.0]) + 1.0
        xs = [p[0] for p in locs] or [0.0]
        ys = [p[1] for p in locs] or [0.0]
        fp = {'x0': min(xs) - (pf if max(xs) - min(xs) < 0.5 else 0.1), 'x1': max(xs) + (pf if max(xs) - min(xs) < 0.5 else 0.1),
              'y0': min(ys) - (pf if max(ys) - min(ys) < 0.5 else 0.1), 'y1': max(ys) + (pf if max(ys) - min(ys) < 0.5 else 0.1), 'tile': 4.0}
        print('NOTE: %s has no footprint in the json, estimated %s' % (model, {k: round(fp[k], 2) for k in ('x0', 'y0', 'x1', 'y1')}))
    lines = ['ROOM;%s;%s;%s;%s;%s;%s;%s' % (pname(model), prefab_of(model), f(fp['x0']), f(fp['y0']), f(fp['x1']), f(fp['y1']), f(fp.get('tile', 4.0)))]
    for i, (op, emp) in enumerate(zip(info['openings'], info['socket_empties'])):
        loc = emp['loc']
        # gen2 jsons carry no outlet_index/azimuth: index = position, azimuth = socket empty rot_z_deg (heading OUT of the room)
        lines.append('OUTLET;%d;%s;%s;%s;%s' % (op.get('outlet_index', i), f(loc[0]), f(loc[1]), f(loc[2] - 1.0), f(op.get('azimuth_deg', (emp.get('rot_z_deg', -90.0) + 90.0) % 360.0))))
    return lines


def latest_mouths(pattern):
    """one file per mouthpiece: the one from the highest ring_v<N> folder (older versions stay in the scratch folders)"""
    best = {}
    for p in glob.glob(pattern):
        m = re.search(r'ring_v(\d+)$', os.path.dirname(p))
        v = int(m.group(1)) if m else 0
        base = os.path.basename(p)
        if base not in best or v > best[base][0]:
            best[base] = (v, p)
    return [best[b][1] for b in sorted(best)]


lines = ['# GZ_CaveCatalog.txt - cave build kit catalog, written by Docs/blender/caves/cave_catalog_export.py (see its docstring for the format). Blender frame; the tool converts.']
n_room = n_link = n_plug = n_mouth = 0
missing = []

# ---------------------------------------------------------------- rooms: the installed shell prefabs, in name order (a base shell sorts before its dressed variants)
rooms_list = DEFAULT_ROOMS_LIST
if ROOMS_LIST:
    rooms_list = []
    for line in open(ROOMS_LIST, encoding='utf-8'):
        line = line.strip()
        if not line or line.startswith('#'):
            continue
        d, short = line.split(';')
        rooms_list.append((d.strip(), short.strip()))

shells = sorted((os.path.basename(p)[:-len('.et')] for p in glob.glob(os.path.join(ADDON, 'Prefabs', 'Tunnels', 'Caves', 'Shells', 'Cave_Shell_*.et'))),
                key=lambda s: (s.replace('_', ''), len(s)))
dir_of = {short: d for d, short in rooms_list}
room_lines = {}
for shell in shells:                                            # e.g. Cave_Shell_Hall_Lake_Dressed
    short = shell[len('Cave_Shell_'):]
    dirname = dir_of.get(short)
    made = None
    if dirname:
        made = room_from_json(dirname, 'TT_' + shell)
    if made is None:
        # automatic: a json that follows the model-name convention TT_Cave_Shell_<name>_shellgen.json
        jf = os.path.join(ROOMS, '*', 'TT_%s_shellgen.json' % shell)
        hits = glob.glob(jf)
        if hits:
            dirname = os.path.basename(os.path.dirname(hits[0]))
            made = room_from_json(dirname, 'TT_' + shell)
            print('auto-matched room %s to %s' % (shell, dirname))
    if made is None:
        # derived variant (Cave_Shell_Hall_Lake_Dressed): the same xob, the footprint and outlets of the base room
        base = None
        for other in room_lines:
            if other != shell and shell.startswith(other):
                base = other
        if base:
            made = list(room_lines[base])
            t = made[0].split(';')
            t[1], t[2] = pname('TT_' + shell), prefab_of('TT_' + shell)      # the variant's own prefab, not the base room's
            made[0] = ';'.join(t)
            print('NOTE: %s reuses the footprint and outlets of %s (same xob)' % (shell, base))
    if made is None:
        print('NOTE: shell %s is installed but no generator json was found for it (add it to --rooms-list)' % shell)
        missing.append('room ' + short)
        continue
    room_lines[shell] = made
    lines += made
    n_room += 1

# ---------------------------------------------------------------- links (straight / left / right of pieces 1..10)
for n in range(1, 11):
    for variant in ('straight', 'left', 'right'):
        vd = os.path.join(LINKS, '%d_%s' % (n, variant))
        js = [x for x in os.listdir(vd) if x.endswith('.json') and x.startswith('TT_Cave_Link_')] if os.path.isdir(vd) else []
        if not js:
            missing.append('link %d %s' % (n, variant))
            continue
        j = json.load(open(os.path.join(vd, js[0])))
        base = j['name']
        bend = float(j['bend_deg'])
        # the variant is read from the JSON, not from the folder name (links_v2 had left / right swapped for some pieces)
        tag = '' if abs(bend) < 0.5 else ('_Right' if bend > 0 else '_Left')
        vname = {'': 'straight', '_Right': 'right', '_Left': 'left'}[tag]
        if vname != variant:
            print('WARNING: folder %s holds bend %.1f (%s)' % (os.path.basename(vd), bend, vname))
        model = base + tag
        routes = j.get('routes', {})
        classes = ''.join(c for c in 'SCP' if routes.get(c, {}).get('path_exists'))
        bx = j['box']
        lines.append('LINK;%s;%s;%d;%s;%s;%s;%s;%s;%s;%s' % (pname(model), prefab_of(model), n, vname, f(bend), classes, f(bx['x_center']), f(bx['width_m']), f(bx['y_range'][0]), f(bx['y_range'][1])))
        for s in j['sockets']:
            p, i = s['pos'], s['into']
            lines.append('SOCK;%s;%s;%s;%s;%s;%s;%s' % (s.get('id', s.get('name')), f(p[0]), f(p[1]), f(p[2]), f(i[0]), f(i[1]), f(i[2])))
        n_link += 1

# ---------------------------------------------------------------- mouthpieces (ring generator build jsons; only installed prefabs)
for path in latest_mouths(MOUTHS):
    base = os.path.basename(path)
    if not base.startswith('TT_Cave_Mouthpiece_') or not base.endswith('.json'):
        continue
    model = base[:-5]
    adapter = model.replace('TT_Cave_Mouthpiece_', 'Adapter_Mouth_')
    if not os.path.isfile(os.path.join(ADDON, 'Prefabs', 'Tunnels', 'Pieces', 'Adapters', adapter + '.et')):
        continue
    j = json.load(open(path))
    ring = next((s.get('ring') for s in j.get('sockets', []) if s.get('ring')), model.split('_')[3] if len(model.split('_')) > 3 else '')
    lines.append('MOUTH;%s;%s;%s' % (model, prefab_of(adapter), ring))      # model name stays TT_Cave_Mouthpiece_*, the prefab is Adapter_Mouth_*
    for s in j['sockets']:
        p, i = s['pos'], s['into']
        lines.append('SOCK;%s;%s;%s;%s;%s;%s;%s' % (s.get('id', s.get('name')), f(p[0]), f(p[1]), f(p[2]), f(i[0]), f(i[1]), f(i[2])))
    n_mouth += 1

# ---------------------------------------------------------------- plugs
for v in PLUG_VARIANTS:
    model = 'TT_Cave_Plug_' + v.capitalize()
    if not os.path.isfile(os.path.join(PLUGS, 'TT_Cave_OutletPlug_%s.json' % v)):
        missing.append('plug ' + v)
    lines.append('PLUG;%s;%s;%s' % (pname(model), prefab_of(model), v))
    lines.append('SOCK;A;0;0;0;0;1;0')
    n_plug += 1

text = '\n'.join(lines) + '\n'
for out in OUTS:
    if not out:
        continue
    os.makedirs(os.path.dirname(out), exist_ok=True)
    open(out, 'w', encoding='utf-8', newline='\n').write(text)
    print('wrote', out)
have = sum(1 for l in lines if l.split(';')[0] in ('ROOM', 'LINK', 'MOUTH', 'PLUG') and l.split(';')[2])
print('%d rooms, %d link variants, %d mouths, %d plugs; %d of them have a prefab in the addon; sources missing: %s' % (n_room, n_link, n_mouth, n_plug, have, missing or 'none'))

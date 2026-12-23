"""cave_wire_routes.py - packs the route centrelines of every cave piece into GZ_CaveRoutes.txt, the data file of the cave wire generator (Scripts/WorkbenchGame/GZ_CaveWire.c).

  python -I Docs/blender/caves/cave_wire_routes.py [--links <dir>] [--rooms <dir>] [--rooms-list <file>] [--mouths <glob>] [--addon <addon root>] [--out <file>]...

Plain Python, no Blender. It reads the *_routes.json files that Docs/blender/caves/cave_route_export.py writes:
  links  default %TEMP%\\shashpul_scratch\\wire_routes\\<n>_<straight|left|right>\\TT_Cave_Link_<NN>_<Name>_routes.json     (cave_route_export.py --link <links_v3 piece json> <that folder>)
  rooms  default %TEMP%\\shashpul_scratch\\shell_ring\\<dir>\\*_routes.json                                                 (cave_route_export.py <shell dir>)
         The room list is DATA-DRIVEN (2026-12-21): every room needs an entry in --rooms-list (default: the built-in DEFAULT_ROOMS_LIST below), which maps the shell_ring
         subdir to the room name (the json file names are generator names such as TT_Cave_Chamber_Bubble / TT_Cave_Ledge_Cascade, not the shell names, so they cannot be
         derived from the file name alone). A room is only written when its prefab exists (Prefabs/Tunnels/Caves/Shells/Cave_Shell_<name>.et): shells that were removed from
         the addon (Breakthrough, Breakdown, Hole, Crack, FaultSlot, 2026-12-21) never come back, and a new shell is added by installing its prefab and adding one list line
         (a dir whose json follows the model-name convention TT_Cave_Shell_<name>_routes.json is picked up without a list line).
  mouths default %TEMP%\\shashpul_scratch\\ring_v*\\TT_Cave_Mouthpiece_<S|C|P>_<NN>_<Name>.json (the build JSONs of the ring generator) and any
         TT_Cave_Mouthpiece_*_routes.json that cave_route_export.py --link wrote next to them (preferred: real 1 m samples with ceiling heights). A mouthpiece is only
         written when its prefab exists (Prefabs/Tunnels/Pieces/Adapters/Adapter_Mouth_<S|C|P>_<NN>_<Name>.et).
Outputs (all, when no --out is given):
  Documents\\My Games\\ArmaReforgerWorkbench\\profile\\GZ_CaveRoutes.txt            (what the script reads: $profile:GZ_CaveRoutes.txt)
  Documents\\Shashpul_cave_grid\\engine_test1\\GZ_CaveRoutes.txt                      (durable copy)

Piece names are the names of the installed prefabs (no TT_ prefix since the library rename): links Cave_Link_<NN>_<Name> (+ _Left / _Right for the bent variants: left = -15 deg,
B at -x; right = +15 deg, B at +x), rooms Cave_Shell_<Name>, mouthpieces Adapter_Mouth_<S|C|P>_<NN>_<Name>.

FORMAT (text, ';' separated, '#' comment lines; every coordinate is in the BLENDER frame of the piece model: x right, y forward, z up, metres; the script converts to Enfusion (x, z, y)):
  PIECE;<name>;<link|room>
  SOCK;<id>;<x>;<y>;<z>;<into_x>;<into_y>                 socket / outlet floor point; into = direction from the ROOM into the piece (link: A, B; room: 1, 2, ...; mouthpiece: A = room end, B = kit ring end)
  ROUTE;<from>;<to>;<stance S|C|P>;<length_m>               one walkable centreline; links and mouthpieces have ONE route A -> B; rooms have one per outlet pair (from < to) and one per outlet to the room centre (to = C)
  P;<x>;<y>;<z>;<ceil_z or ->;<nx>;<ny>;<nz>                the samples of the route above, about every 1 m: floor point, ceiling height straight above (absolute z, '-' = none), ceiling normal (points down)
The stance of a route is the best one that exists (S standing > C crouch > P prone): a link that fails the standing route (3, 4, 5, 8, 10) is wired along its crouch / prone route. Link routes run from
the floor tip inside the bulge of the room at end A to the one at end B (they reach past the socket planes into the room bays); room routes start at the socket (outlet floor point).
Mouthpiece routes from a BUILD json carry no ceiling samples (ceil '-'): the wire tool finds its hooks with live traces anyway; re-running cave_route_export.py --link on the
mouthpiece FBX fills the ceilings in (its *_routes.json is then preferred here)."""
import glob, json, os, re, sys

args = sys.argv[1:]


def opt(name, default):
    return args[args.index(name) + 1] if name in args else default


TMP = os.path.join(os.environ.get('LOCALAPPDATA', ''), 'Temp', 'shashpul_scratch')
DOCS = os.path.join(os.path.expanduser('~'), 'Documents')
LINKS = opt('--links', os.path.join(TMP, 'wire_routes'))
ROOMS = opt('--rooms', os.path.join(TMP, 'shell_ring'))
MOUTHS = opt('--mouths', os.path.join(TMP, 'ring_v*', 'TT_Cave_Mouthpiece_*.json'))
ROOMS_LIST = opt('--rooms-list', None)
ADDON = opt('--addon', os.path.join(DOCS, 'my games', 'ArmaReforgerWorkbench', 'addons', 'Shashpul'))
OUTS = [opt('--out', None)] if '--out' in args else [
    os.path.join(DOCS, 'My Games', 'ArmaReforgerWorkbench', 'profile', 'GZ_CaveRoutes.txt'),
    os.path.join(DOCS, 'Shashpul_cave_grid', 'engine_test1', 'GZ_CaveRoutes.txt')]

# (shell_ring subdir, room name without the Cave_Shell_ prefix). The gen1 wave (lake, tri, sump, travertine, cleft, bubble) and the gen2 regen dirs
# (regen_lake -> Hall_Lake etc.). Lines whose prefab does not exist are skipped (removed shells), so this list may keep growing.
DEFAULT_ROOMS_LIST = [
    ('lake', 'Lake'), ('tri', 'Tri'), ('sump', 'Sump'), ('travertine', 'Travertine'), ('cleft', 'Cleft'), ('bubble', 'Bubble'),
    ('regen_lake', 'Hall_Lake'), ('regen_crack', 'Crack'), ('regen_faultslot', 'FaultSlot'), ('regen_cascade', 'Cascade'),
    ('regen_collapse', 'Collapse'), ('regen_switchback', 'Switchback'), ('regen_nuttyputty', 'NuttyPutty'), ('regen_breakdown', 'Breakdown'),
    ('regen_hole', 'Hole'), ('regen_breakthrough', 'Breakthrough'),
    ('levels_tiers', 'Tiers'), ('levels_gallery', 'Gallery'), ('levels_shelves', 'Shelves'), ('levels_undercut', 'Undercut'),
]
VARIANT_SUFFIX = {'straight': '', 'left': '_Left', 'right': '_Right'}


def f(v):
    s = ('%.3f' % float(v)).rstrip('0').rstrip('.')
    return '0' if s in ('', '-0') else s


def best_stance(routes):
    """the routes of one (from, to) pair: S, else C, else P"""
    for s in 'SCP':
        for r in routes:
            if r['stance'] == s:
                return r
    return None


def write_route(out, r):
    out.append('ROUTE;%s;%s;%s;%s' % (r['from'], r['to'], r['stance'], f(r['length_m'])))
    for sm in r['samples']:
        p = sm['p']
        n = sm.get('ceil_n') or [0.0, 0.0, -1.0]
        cz = '-' if sm.get('ceil_z') is None else f(sm['ceil_z'])
        out.append('P;%s;%s;%s;%s;%s;%s;%s' % (f(p[0]), f(p[1]), f(p[2]), cz, f(n[0]), f(n[1]), f(n[2])))


def shell_prefab_exists(short, addon=ADDON):
    """a room is only written when its prefab is installed (removed shells have none)"""
    return os.path.isfile(os.path.join(addon, 'Prefabs', 'Tunnels', 'Caves', 'Shells', 'Cave_Shell_%s.et' % short))


def mouth_prefab_path(name, addon=ADDON):
    """the prefab of a mouthpiece model name TT_Cave_Mouthpiece_<cls>_<NN>_<Name>"""
    return os.path.join(addon, 'Prefabs', 'Tunnels', 'Pieces', 'Adapters', name.replace('TT_Cave_Mouthpiece_', 'Adapter_Mouth_') + '.et')


def room_routes_file(dirname):
    fs = glob.glob(os.path.join(ROOMS, dirname, '*_routes.json'))
    return fs[0] if fs else None


def write_room(out, dirname, short, n):
    """one room piece: sockets plus the best route of every outlet pair (and outlet -> centre)"""
    path = room_routes_file(dirname)
    if not path:
        print('no routes for room', dirname)
        return n
    J = json.load(open(path))
    out.append('PIECE;Cave_Shell_%s;room' % short)
    for sk in J['sockets']:
        out.append('SOCK;%s;%s;%s;%s;%s;%s' % (sk['id'], f(sk['pos'][0]), f(sk['pos'][1]), f(sk['pos'][2]), f(sk['into'][0]), f(sk['into'][1])))
    pairs = {}
    for r in J['routes']:
        pairs.setdefault((r['from'], r['to']), []).append(r)
    for key in sorted(pairs, key=lambda k: (str(k[1]) == 'C', str(k[0]), str(k[1]))):
        r = best_stance(pairs[key])
        if r:
            write_route(out, r)
    return n + 1


def write_mouth_from_build(out, J, n):
    """a mouthpiece from its BUILD json (ring generator): sockets as-is, the best existing stance route,
    floor samples only (no ceiling data in the build json: ceil '-')"""
    name = J['name']
    piece = name.replace('TT_Cave_Mouthpiece_', 'Adapter_Mouth_')
    out.append('PIECE;%s;link' % piece)
    for sk in J['sockets']:
        out.append('SOCK;%s;%s;%s;%s;%s;%s' % (sk['id'], f(sk['pos'][0]), f(sk['pos'][1]), f(sk['pos'][2]), f(sk['into'][0]), f(sk['into'][1])))
    best = None
    for s in 'SCP':
        r = J.get('routes', {}).get(s)
        if r and r.get('path_exists') and r.get('route_xyz'):
            best = (s, r)
            break
    if not best:
        out.append('# no walkable route in %s' % piece)
        return n + 1
    s, r = best
    pts = r['route_xyz']
    out.append('ROUTE;A;B;%s;%s' % (s, f(r.get('route_length_m', sum(
        ((a[0] - b[0]) ** 2 + (a[1] - b[1]) ** 2 + (a[2] - b[2]) ** 2) ** 0.5
        for a, b in zip(pts[:-1], pts[1:]))))))
    for p in pts:
        out.append('P;%s;%s;%s;-;0;0;-1' % (f(p[0]), f(p[1]), f(p[2])))
    return n + 1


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


def main():
    out = ['# GZ_CaveRoutes.txt - route centrelines of the cave pieces for the cave wire generator, written by Docs/blender/caves/cave_wire_routes.py (format in its docstring). Blender frame; the script converts.']
    n_pieces = 0
    # links: <n>_<variant> folders
    items = []
    for d in glob.glob(os.path.join(LINKS, '*_*')):
        m = re.match(r'^(\d+)_(straight|left|right)$', os.path.basename(d))
        if not m:
            continue
        fs = glob.glob(os.path.join(d, 'TT_Cave_Link_*_routes.json'))
        if fs:
            items.append((int(m.group(1)), m.group(2), fs[0]))
    for num, var, path in sorted(items):
        J = json.load(open(path))
        r = best_stance([x for x in J['routes'] if x['from'] == 'A' and x['to'] == 'B'])
        name = J['piece'] + VARIANT_SUFFIX[var]
        name = name[3:] if name.startswith('TT_') else name    # prefab names have no TT_ prefix since the library rename; the tool matches the route piece by prefab name
        out.append('PIECE;%s;link' % name)
        for sk in J['sockets']:
            out.append('SOCK;%s;%s;%s;%s;%s;%s' % (sk['id'], f(sk['pos'][0]), f(sk['pos'][1]), f(sk['pos'][2]), f(sk['into'][0]), f(sk['into'][1])))
        if r is None:
            out.append('# no walkable route in %s' % name)
        else:
            write_route(out, r)
        n_pieces += 1

    # rooms: the (dir, name) list (data-driven: --rooms-list file or the built-in default), a room only when its prefab exists
    rooms_list = DEFAULT_ROOMS_LIST
    if ROOMS_LIST:
        rooms_list = []
        for line in open(ROOMS_LIST, encoding='utf-8'):
            line = line.strip()
            if not line or line.startswith('#'):
                continue
            d, short = line.split(';')
            rooms_list.append((d.strip(), short.strip()))
    seen_dirs = set()
    for dirname, short in rooms_list:
        seen_dirs.add(dirname.lower())
        if not shell_prefab_exists(short):
            print('room %s skipped: no prefab in the addon (removed or not installed)' % short)
            continue
        n_pieces = write_room(out, dirname, short, n_pieces)
    # dirs not in the list whose json follows the model-name convention TT_Cave_Shell_<Name>_routes.json: auto-added when the prefab exists
    for path in glob.glob(os.path.join(ROOMS, '*', 'TT_Cave_Shell_*_routes.json')):
        dirname = os.path.basename(os.path.dirname(path))
        if dirname.lower() in seen_dirs:
            continue
        m = re.match(r'^TT_Cave_Shell_(.+)_routes\.json$', os.path.basename(path))
        if not m:
            continue
        short = m.group(1)
        if not shell_prefab_exists(short):
            continue
        print('auto-added room %s from %s' % (short, dirname))
        seen_dirs.add(dirname.lower())
        n_pieces = write_room(out, dirname, short, n_pieces)
    for d in sorted(set(os.path.basename(x) for x in glob.glob(os.path.join(ROOMS, '*')) if os.path.isdir(x))):
        if d.lower() not in seen_dirs and room_routes_file(d):
            print('NOTE: %s holds a routes json but is in no room list (add it to --rooms-list)' % d)

    # mouthpieces: the *_routes.json of cave_route_export.py --link when there is one, else the build json
    exported = {}
    for path in glob.glob(MOUTHS):
        if not os.path.basename(path).startswith('TT_Cave_Mouthpiece_'):
            continue
        if path.endswith('_routes.json'):
            exported[os.path.basename(path)[:-len('_routes.json')]] = path
    done = set()
    for path in latest_mouths(MOUTHS):
        base = os.path.basename(path)
        if not base.startswith('TT_Cave_Mouthpiece_') or base.endswith('_routes.json'):
            continue
        name = base[:-5]
        if name in done:
            continue
        done.add(name)
        if not os.path.isfile(mouth_prefab_path(name)):
            print('mouthpiece %s skipped: no prefab in the addon' % name)
            continue
        if name in exported:
            # the same shape as a link: one best A->B route with real ceiling samples
            J = json.load(open(exported[name]))
            piece = name.replace('TT_Cave_Mouthpiece_', 'Adapter_Mouth_')
            out.append('PIECE;%s;link' % piece)
            for sk in J['sockets']:
                out.append('SOCK;%s;%s;%s;%s;%s;%s' % (sk['id'], f(sk['pos'][0]), f(sk['pos'][1]), f(sk['pos'][2]), f(sk['into'][0]), f(sk['into'][1])))
            r = best_stance([x for x in J['routes'] if x['from'] == 'A' and x['to'] == 'B'])
            if r is None:
                out.append('# no walkable route in %s' % piece)
            else:
                write_route(out, r)
            n_pieces += 1
        else:
            n_pieces = write_mouth_from_build(out, json.load(open(path)), n_pieces)

    text = '\n'.join(out) + '\n'
    for o in OUTS:
        os.makedirs(os.path.dirname(o), exist_ok=True)
        open(o, 'w', encoding='utf-8', newline='\n').write(text)
        print('wrote', o, len(text), 'bytes')
    print('pieces', n_pieces, 'lines', len(out))


main()

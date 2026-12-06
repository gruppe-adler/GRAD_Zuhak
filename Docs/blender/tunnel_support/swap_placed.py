"""Swaps tunnel pieces placed in the world for the timbered (TT_..._Sup / _SupLamp / _SupL / _SupLampL) and rock
(TT_..._Rock) prefabs, and keeps the cable on one wall along each run.
  python swap_placed.py            says what it would do
  python swap_placed.py apply      does it (layers backed up to staging/layer_backup/ first)
Only with the world CLOSED in the Workbench: a save from an open world would put the old pieces back.
Plain pieces become timbered, every third along a run with a lamp. Pieces timbered already keep their lamp (or lack of
one) and only change wall where the cable would otherwise cross over; of the two ways round a run, the one that changes
fewer pieces to the left is taken. A placed piece is only a position and an angle, so nothing moves.
Running it again changes nothing."""
import os, re, sys, json, math, shutil, time, collections

HERE = os.path.dirname(os.path.abspath(__file__))
ADDON = os.path.normpath(os.path.join(HERE, '..', '..', '..'))
LAYERS = os.path.join(ADDON, 'worlds', 'gradzuhak_Layers')
PREFABS = os.path.join(ADDON, 'Prefabs', 'Tunnels', 'TT')
ENDS = json.load(open(os.path.join(HERE, 'piece_ends.json')))      # far end of each shape (across, along, up)
EVERY = 3

HEAD = re.compile(r'^(\$grp )?(\w+) : "\{[0-9A-F]{16}\}Prefabs/Tunnels/TT/(?:Support/Pieces/)?(TT_\w+)\.et" \{$')
SUFFIX = re.compile(r'_Sup(?:Lamp)?L?$')


def split_name(name):
    """(shape, timbered suffix or '')"""
    m = SUFFIX.search(name)
    return (name[:m.start()], m.group(0)) if m else (name, '')


def ref(rel):
    meta = os.path.join(ADDON, *rel.split('/')) + '.meta'
    return re.search(r'Name "(\{[0-9A-F]{16}\}[^"]+)"', open(meta, encoding='utf-8').read()).group(1)


def parse(text):
    """[text line] and, for each placed TT prefab block, {'cls', 'name', 'items': [[coords/angles lines]]}"""
    lines = text.split('\n')
    out, i = [], 0
    while i < len(lines):
        m = HEAD.match(lines[i])
        if not m:
            out.append(lines[i])
            i += 1
            continue
        grouped, cls, name = bool(m.group(1)), m.group(2), m.group(3)
        end = lines.index('}', i + 1)                      # the block's own closing brace is the first at column 0
        body = lines[i + 1:end]
        items = []
        if grouped:
            cur = None
            for line in body:
                if line == ' {':
                    cur = []
                elif line == ' }':
                    items.append(cur)
                    cur = None
                else:
                    assert cur is not None and line.startswith('  '), (name, line)
                    cur.append(line[2:])
        else:
            items = [[line[1:] for line in body]]
        plain = all(re.match(r'^(coords|angles|angleX|angleY|angleZ) [-\d. e]+$', s) for it in items for s in it)
        out.append({'cls': cls, 'name': name, 'items': items, 'plain': plain, 'raw': lines[i:end + 1]})
        i = end + 1
    return out


def write_block(cls, rel, items):
    if len(items) == 1:
        return ['%s : "%s" {' % (cls, ref(rel))] + [' ' + s for s in items[0]] + ['}']
    out = ['$grp %s : "%s" {' % (cls, ref(rel))]
    for it in items:
        out += [' {'] + ['  ' + s for s in it] + [' }']
    return out + ['}']


def place(item):
    d = {s.split()[0]: [float(v) for v in s.split()[1:]] for s in item}
    yaw = d['angles'][1] if 'angles' in d else d.get('angleY', [0.0])[0]
    return d['coords'], yaw


def joints(name, item):
    """World positions of the two openings of a standard piece: origin end, far end"""
    (x, y, z), yaw = place(item)
    across, along, up = ENDS[name]
    c, s = math.cos(math.radians(yaw)), math.sin(math.radians(yaw))
    return [(x, y, z), (x + across * c + along * s, y + up, z - across * s + along * c)]


def exists(shape, suffix):
    return os.path.exists(os.path.join(PREFABS, 'Support', 'Pieces', shape + suffix + '.et'))


def choose(pieces):
    """pieces: [(key, shape, item, current suffix)]. Returns {key: suffix it should have} and how many joints the cable
    still crosses over at"""
    ends = {k: joints(shape, item) for k, shape, item, _ in pieces}
    shape_of = {k: shape for k, shape, _, _ in pieces}
    now = {k: suffix for k, _, _, suffix in pieces}
    keys = [k for k, _, _, _ in pieces]
    links = collections.defaultdict(list)               # key -> [(neighbour, flip)]
    for i, a in enumerate(keys):
        for b in keys[i + 1:]:
            for ia, p in enumerate(ends[a]):
                for ib, q in enumerate(ends[b]):
                    if math.dist(p, q) < 0.15:
                        flip = int(ia == ib)             # origin meets origin or end meets end: one is turned round
                        links[a].append((b, flip))
                        links[b].append((a, flip))
    order = sorted(keys, key=lambda k: (len(links[k]) > 1, ends[k][0][0], ends[k][0][2]))
    left, lamp, count, owed = {}, {}, 0, False
    for start in order:                                 # run by run, from a loose end
        if start in left:
            continue
        left[start] = 0
        run, stack, seen = [], [start], set()
        while stack:
            k = stack.pop()
            if k in seen:
                continue
            seen.add(k)
            run.append(k)
            for n, flip in links[k]:
                if n not in seen:
                    left[n] = left[k] ^ flip
                    stack.append(n)
        if 2 * sum(left[k] for k in run) > len(run):
            for k in run:
                left[k] ^= 1
        for k in run:
            owed = owed or count % EVERY == 1
            count += 1
            if now[k]:
                lamp[k] = 'Lamp' in now[k]
            else:
                lamp[k] = owed and exists(shape_of[k], '_SupLamp')
            if lamp[k]:
                owed = False
    want = {k: '_Sup' + ('Lamp' if lamp[k] else '') + ('L' if left[k] else '') for k in keys}
    crossings = sum(left[b] != left[a] ^ flip for a in keys for b, flip in links[a]) // 2
    return want, crossings


def main(apply):
    layers = {}
    for f in sorted(os.listdir(LAYERS)):
        if f.endswith('.layer'):
            raw = open(os.path.join(LAYERS, f), 'rb').read().decode('utf-8')
            layers[f] = (raw, parse(raw.replace('\r\n', '\n')))

    pieces = []
    for f, (_, blocks) in layers.items():
        for bi, b in enumerate(blocks):
            if isinstance(b, dict) and b['plain']:
                shape, suffix = split_name(b['name'])
                if shape in ENDS:
                    pieces += [((f, bi, ii), shape, it, suffix) for ii, it in enumerate(b['items'])]
    want, crossings = choose(pieces)

    stamp = time.strftime('%m%d_%H%M%S')
    totals = collections.Counter()
    for f, (raw, blocks) in layers.items():
        out, changed = [], collections.Counter()
        for bi, b in enumerate(blocks):
            if not isinstance(b, dict):
                out.append(b)
                continue
            shape, suffix = split_name(b['name'])
            rock = not suffix and os.path.exists(os.path.join(PREFABS, b['name'] + '_Rock.et'))
            if not (shape in ENDS or rock):
                out += b['raw']
                continue
            if not b['plain']:
                print('  LEFT ALONE (has settings of its own):', f, b['name'])
                out += b['raw']
                continue
            split, here = collections.OrderedDict(), collections.Counter()
            for ii, it in enumerate(b['items']):
                if rock:
                    rel = 'Prefabs/Tunnels/TT/%s_Rock.et' % b['name']
                    here['rock'] += 1
                else:
                    new = want[(f, bi, ii)]
                    assert exists(shape, new), (shape, new)
                    rel = 'Prefabs/Tunnels/TT/Support/Pieces/%s%s.et' % (shape, new)
                    if not suffix:
                        here['timbered'] += 1
                        here['lamps'] += 'Lamp' in new
                    elif new != suffix:
                        here['sides'] += 1
                split.setdefault(rel, []).append(it)
            if not here:
                out += b['raw']
                continue
            changed += here
            for rel, items in split.items():
                out += write_block(b['cls'], rel, items)
        if not changed:
            continue
        totals += changed
        print('%s: %d newly timbered (%d with a lamp), %d moved to the other wall, %d rock' %
              (f, changed['timbered'], changed['lamps'], changed['sides'], changed['rock']))
        text = '\n'.join(out)
        if '\r\n' in raw:
            text = text.replace('\n', '\r\n')
        # nothing lost: the same number of placed things, at the same places
        assert sorted(re.findall(r'coords [^\r\n]+', raw)) == sorted(re.findall(r'coords [^\r\n]+', text)), f
        assert text.count('{') == text.count('}'), f
        if apply:
            backup = os.path.join(HERE, 'staging', 'layer_backup', stamp)
            os.makedirs(backup, exist_ok=True)
            shutil.copy2(os.path.join(LAYERS, f), os.path.join(backup, f))
            open(os.path.join(LAYERS, f), 'wb').write(text.encode('utf-8'))
    print('%s: %d newly timbered (%d with a lamp), %d moved to the other wall, %d rock; cable crosses over at %d joints' %
          ('DONE' if apply else 'WOULD CHANGE', totals['timbered'], totals['lamps'], totals['sides'], totals['rock'], crossings))


main(sys.argv[1:2] == ['apply'])

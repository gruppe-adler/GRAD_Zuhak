"""Which surface will each placed cliff show on its terrain-textured top? Read-only.

python check_cliff_blocks.py            cliffs whose _terrain slot is MatTerrainObject now
python check_cliff_blocks.py --all      every placed cliff that has a _terrain slot
python check_cliff_blocks.py --world gradzuhak

MatTerrainObject takes the surface list of the 32 m terrain block under the cliff's pivot and
applies it by slot to the ground around. With one surface in that block, the whole top shows it.
Reads the saved files only: save terrain and world in Workbench first.
Not covered: cliffs nested under other entities or created by generators.
"""
import argparse, collections, glob, os, re, struct

CLIFFS = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ADDON = os.path.dirname(os.path.dirname(os.path.dirname(CLIFFS)))
BLOCK, PER_ROW = 32, 64          # 2048 m terrain: 64 x 64 blocks, 4 x 4 per tile

ap = argparse.ArgumentParser()
ap.add_argument('--all', action='store_true')
ap.add_argument('--world', default='gradzuhak')
args = ap.parse_args()


def chunks(data):
    off = 12
    while off + 8 <= len(data):
        size = struct.unpack('>I', data[off + 4:off + 8])[0]
        yield data[off:off + 4], data[off + 8:off + 8 + size]
        off += 8 + size + (size & 1)


def read(path, mode='rb'):
    with open(path, mode) as f:
        return f.read()


terr = os.path.join(ADDON, 'worlds', 'Terrain')
mats = [m.decode().split('/')[-1][:-5] for m in re.findall(
    rb'\{[0-9A-F]{16}\}[^\x00]+', dict(chunks(read(os.path.join(terr, 'Terrain.terr'))))[b'MATS'])]

blocks = {}                       # block index -> material ids in slot order
for path in glob.glob(os.path.join(terr, '.Data', '*.ttile')):
    d = dict(chunks(read(path))).get(b'LRS2', b'')
    o = 0
    while o + 6 <= len(d):
        index, n = struct.unpack_from('<IH', d, o)
        blocks[index] = list(struct.unpack_from('<%dH' % n, d, o + 6))
        o += 6 + 2 * n
if not blocks:
    raise SystemExit('no terrain surface data found under ' + terr)

slot_cache = {}


def terrain_slot(prefab):
    """'MatTerrainObject', another material class, or None if the model has no _terrain slot"""
    if prefab not in slot_cache:
        m = re.match(r'Cliff_(Base|Cut)_(.+?)(_Sandstone|_SandstoneGrey)?$', prefab)
        slot_cache[prefab] = None
        if m:
            kind, name, variant = m.groups()
            asset = 'Cliff_' + name + ('_cut' if kind == 'Cut' else '')
            suffix = {None: '_terrain', '_Sandstone': '_Sandstone_terrain',
                      '_SandstoneGrey': '_Sandstone_terrainGrey'}[variant]
            emat = os.path.join(CLIFFS, asset, 'Data', asset + suffix + '.emat')
            if os.path.exists(emat):
                slot_cache[prefab] = read(emat).split(None, 1)[0].decode()
    return slot_cache[prefab]


head = re.compile(r'^(\$grp )?\w+ (?:\w+ )?: "\{[0-9A-F]+\}Prefabs/Rocks/Cliffs/(Cliff_\w+)\.et" \{')
placed = []                       # (prefab, x, z, layer)
for path in glob.glob(os.path.join(ADDON, 'worlds', args.world + '_Layers', '*.layer')):
    lines = read(path).decode('utf-8', 'ignore').replace('\r', '').split('\n')
    for i, line in enumerate(lines):
        g = head.match(line)
        if not g:
            continue
        indent = 2 if g.group(1) else 1      # $grp holds several instances, one level deeper
        j = i + 1
        while j < len(lines) and lines[j] != '}':
            c = re.match(r'^( +)coords (\S+) (\S+) (\S+)', lines[j])
            if c and len(c.group(1)) == indent:
                placed.append((g.group(2), float(c.group(2)), float(c.group(4)), os.path.basename(path)))
            j += 1

by_block = collections.defaultdict(list)
for prefab, x, z, layer in placed:
    slot = terrain_slot(prefab)
    if slot and (args.all or slot == 'MatTerrainObject') and 0 <= x < 2048 and 0 <= z < 2048:
        by_block[(int(x // BLOCK), int(z // BLOCK))].append((prefab, x, z, layer))

total = sum(len(v) for v in by_block.values())
clean = 0
print('%d cliffs in %d pivot blocks (world %s)' % (total, len(by_block), args.world))
for (col, row), items in sorted(by_block.items(), key=lambda kv: (len(blocks.get(kv[0][1] * PER_ROW + kv[0][0], [0])) == 1, kv[0])):
    ids = blocks.get(row * PER_ROW + col)
    names = [mats[i] for i in ids] if ids else [mats[0] + ' (no record, assumed)']
    ok = len(names) == 1
    clean += len(items) if ok else 0
    print('\n%s tile [%d,%d] block [%d,%d]  x %d-%d  z %d-%d' % (
        'OK   ' if ok else 'PAINT', col // 4, row // 4, col % 4, row % 4,
        col * BLOCK, col * BLOCK + BLOCK, row * BLOCK, row * BLOCK + BLOCK))
    print('      %s: %s' % ('top shows' if ok else 'surfaces in slot order', ', '.join(names)))
    for prefab, x, z, layer in sorted(items):
        print('      - %s at %.0f, %.0f (%s)' % (prefab, x, z, layer))
print('\n%d of %d cliffs have a single-surface pivot block' % (clean, total))

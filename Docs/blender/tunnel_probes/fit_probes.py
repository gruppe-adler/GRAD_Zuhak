"""Lower the dark probe boxes of the TT corridor and junction pieces to their own inside, so the darkness reaches less
far above them (terrain inside a box goes dark).

    blender --factory-startup -b --python-exit-code 1 --python fit_probes.py -- [--apply] [--only TT_Straight_4,...]

For every Prefabs/Tunnels/TT prefab with TT_TunnelProbe(.et|_Hub.et) children: the inside surfaces (walls, roof, floor)
are what rays from points inside the tunnel hit. Each box keeps its bottom and footprint; its top comes down in 5 cm
steps, highest box first, as long as every inside point that is in a box today stays in one, MARGIN below a top (or as
far below as today's box gives). The result goes into the piece prefab as an override of the child's ProbeVolume Size
and coords y. Without --apply nothing is written. Running it again changes nothing: the original box follows from the
unchanged bottom and the probe prefab's own size.
"""
import glob
import json
import math
import os
import re
import sys

import bpy
from mathutils import Vector
from mathutils.bvhtree import BVHTree

ADDON = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', '..'))
PREFABS = os.path.join(ADDON, 'Prefabs', 'Tunnels', 'TT')
ARGS = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
MARGIN = 0.15
STEP = 0.05
RAYS = 400
SEED_GRID = 0.5
CHILD = re.compile(r'^  GameEnvironmentProbeEntity : "\{\w+\}Prefabs/Tunnels/TT/(TT_TunnelProbe(?:_Hub)?)\.et" \{\n.*?^  \}\n', re.S | re.M)


def read(path):
    with open(path, 'rb') as f:
        return f.read().decode('utf-8')


def probe_base(name):
    text = read(os.path.join(PREFABS, name + '.et'))
    volume = re.search(r'ProbeVolume : "(\{\w+\}[^"]+)" \{\s*ID "(\w+)"\s*Box BoundingVolume "(\{\w+\})" \{\s*Size ([^\n]+)', text)
    return dict(volume=volume.group(1), id=volume.group(2), box=volume.group(3), size=[float(v) for v in volume.group(4).split()])


BASE = {n: probe_base(n) for n in ('TT_TunnelProbe', 'TT_TunnelProbe_Hub')}


def parse_boxes(text):
    """The probe children as they stand; 'top0' is the top the probe prefab's own size would give over the same bottom"""
    boxes = []
    for m in CHILD.finditer(text.replace('\r\n', '\n')):
        block, base = m.group(0), BASE[m.group(1)]
        assert not re.search(r'angle[XZ] |scale ', block), 'tilted or scaled probe'
        co = re.search(r'^   coords ([^\n]+)', block, re.M)
        yaw = re.search(r'^   angleY ([^\n]+)', block, re.M)
        size = re.search(r'Size ([^\n]+)', block)
        size = [float(v) for v in size.group(1).split()] if size else list(base['size'])
        c = [float(v) for v in co.group(1).split()] if co else [0.0, 0.0, 0.0]
        bottom = round(c[1] - size[1] / 2, 3)
        boxes.append(dict(prefab=m.group(1), c=c, yaw=float(yaw.group(1)) if yaw else 0.0, size=size, bottom=bottom,
                          top=round(bottom + size[1], 3), top0=round(bottom + base['size'][1], 3), block=block))
    return boxes


def in_footprint(p, box):
    """p in engine coords (x, y up, z forward)"""
    dx, dz = p[0] - box['c'][0], p[2] - box['c'][2]
    a = math.radians(box['yaw'])
    lx = dx * math.cos(a) - dz * math.sin(a)
    lz = dx * math.sin(a) + dz * math.cos(a)
    return abs(lx) <= box['size'][0] / 2 + 1e-4 and abs(lz) <= box['size'][2] / 2 + 1e-4


def load(fbx):
    for o in list(bpy.data.objects):
        bpy.data.objects.remove(o)
    for m in list(bpy.data.meshes):
        bpy.data.meshes.remove(m)
    bpy.ops.import_scene.fbx(filepath=fbx)
    verts, polys = [], []
    for o in bpy.data.objects:
        if o.type != 'MESH' or o.name.upper().startswith(('UCX', 'UTM', 'UBX', 'BSP', 'PRT', 'BOXVOL', 'USP', 'UCL')) or re.search(r'_LOD[1-9]', o.name):
            continue
        base = len(verts)
        verts += [o.matrix_world @ v.co for v in o.data.vertices]
        polys += [[base + i for i in p.vertices] for p in o.data.polygons]
    return verts, polys


def loose_parts(verts, polys):
    """Per face the part it belongs to; and the parts under 0.7 m thick in some horizontal direction (joint sleeves,
    timber frames, end plugs)"""
    root = list(range(len(verts)))

    def find(i):
        while root[i] != i:
            root[i] = root[root[i]]
            i = root[i]
        return i

    for p in polys:
        for i in p[1:]:
            root[find(i)] = find(p[0])
    of_face = [find(p[0]) for p in polys]
    members = {}
    for i in range(len(verts)):
        members.setdefault(find(i), []).append(verts[i])
    dirs = [(math.cos(math.radians(a)), math.sin(math.radians(a))) for a in range(0, 180, 5)]
    thin = {}
    for key, vs in members.items():
        if any(max(v.x * c + v.y * s for v in vs) - min(v.x * c + v.y * s for v in vs) < 0.7 for c, s in dirs):
            thin[key] = vs
    return of_face, thin


def normal(verts, p):
    n = Vector()
    for i in range(len(p)):
        a, b = verts[p[i]], verts[p[(i + 1) % len(p)]]
        n += a.cross(b)
    return n.normalized()


def sphere(n):
    golden = math.pi * (3 - math.sqrt(5))
    return [Vector((math.cos(golden * i) * math.sqrt(1 - z * z), math.sin(golden * i) * math.sqrt(1 - z * z), z))
            for i, z in ((i, 1 - 2 * (i + 0.5) / n) for i in range(n))]


DIRS = sphere(RAYS)
UP = Vector((0, 0, 1))


def inside_points(verts, polys):
    """Inside surface points (Blender coords): what is seen from points halfway between a floor and the roof over it.
    Returns the points, the seeds, and the points seen on joint sleeves and frames (left out: they stick out past the
    piece's ends, and within the tunnel they lie inside the walls' own outline)."""
    tree = BVHTree.FromPolygons(verts, polys)
    part, thin = loose_parts(verts, polys)
    norms = [normal(verts, p) for p in polys]

    # loose stones and debris are surfaces like any other; only the big thin things can be sleeves
    small = {key for key, vs in thin.items() if max(max(v[i] for v in vs) - min(v[i] for v in vs) for i in range(3)) < 1.5}

    # a thin part whose middle is inside its own substance is a slab (an end plug: a wall of the inside), not a ring
    plugs = set()
    for key, vs in thin.items():
        mid = Vector([(min(v[i] for v in vs) + max(v[i] for v in vs)) / 2 for i in range(3)])
        behind = 0
        for d in (Vector((1, 0, 0)), Vector((-1, 0, 0)), Vector((0, 1, 0)), Vector((0, -1, 0)), UP, -UP):
            hit, _, index, _ = tree.ray_cast(mid, d)
            if hit is not None and part[index] == key and norms[index].dot(d) > 0:
                behind += 1
        if behind >= 5:
            plugs.add(key)

    seeds, ups = {}, []
    for f, p in enumerate(polys):
        if part[f] in thin or norms[f].z < 0.7:
            continue
        centre = sum((verts[i] for i in p), Vector()) / len(p)
        hit, _, index, dist = tree.ray_cast(centre + UP * 0.01, UP)
        if hit is None or norms[index].dot(UP) >= 0 or not 0.6 <= dist <= 8.0:
            continue
        ups.append((index, hit))        # the roof straight above the floor: also between stones, unseen from the seeds
        if dist > 0.5:
            # once more from above the stones lying on the floor (still under the first thing overhead)
            over, _, above, _ = tree.ray_cast(centre + UP * 0.45, UP)
            if over is not None and norms[above].dot(UP) < 0 and over.z - centre.z <= 8.0:
                ups.append((above, over))
        mid = (centre + hit) / 2
        seeds.setdefault(tuple(int(math.floor(mid[i] / SEED_GRID)) for i in range(3)), mid)

    faces, points, left_out, used = set(), [], [], []
    for seed in seeds.values():
        hits, backs = [], 0
        for d in DIRS:
            hit, _, index, _ = tree.ray_cast(seed, d, 40.0)
            if hit is None:
                continue
            if norms[index].dot(d) >= 0:
                backs += 1
            else:
                hits.append((index, hit))
        if not hits or backs > 0.02 * (backs + len(hits)):
            continue        # inside something solid, or outside
        used.append(seed)
        for index, hit in hits:
            if part[index] not in thin:
                faces.add(index)
            elif part[index] in plugs or part[index] in small:
                points.append(hit)
            else:
                left_out.append(hit)
    for index, hit in ups:
        if part[index] not in thin or part[index] in plugs or part[index] in small:
            points.append(hit)
        else:
            left_out.append(hit)
    for f in faces:
        points += [verts[i] for i in polys[f]]
        points.append(sum((verts[i] for i in polys[f]), Vector()) / len(polys[f]))
    # sleeves and frames count too, up to the height of the roof: only what stands above it is a sleeve sticking out
    roof = max(v.z for v in points)
    points += [v for v in left_out if v.z <= roof]
    left_out = [v for v in left_out if v.z > roof]
    points = list({(round(v.x, 2), round(v.y, 2), round(v.z, 2)): v.copy() for v in points}.values())
    return points, used, left_out, tree


def fit(boxes, pts):
    """New tops for the boxes (as if they were all at their original top0 now). pts in engine coords."""
    hold = [[i for i, p in enumerate(pts) if p[1] >= b['bottom'] - 1e-4 and in_footprint(p, b)] for b in boxes]
    cap = {}
    for b, members in zip(boxes, hold):
        for i in members:
            if pts[i][1] <= b['top0'] + 1e-4:
                cap[i] = max(cap.get(i, -1e9), b['top0'])
    need = {i: min(pts[i][1] + MARGIN, top) for i, top in cap.items()}
    tops = [b['top0'] for b in boxes]
    members = [[i for i in m if i in need] for m in hold]
    count = {i: 0 for i in need}
    for b, m in enumerate(members):
        for i in m:
            if need[i] <= tops[b] + 1e-6:
                count[i] += 1
    frozen = [False] * len(boxes)
    level = math.ceil(max(tops) / STEP) * STEP
    while not all(frozen):
        level = round(level - STEP, 3)
        for b, box in enumerate(boxes):
            if frozen[b] or tops[b] <= level:
                continue
            drop = [i for i in members[b] if level + 1e-6 < need[i] <= tops[b] + 1e-6]
            if level < box['bottom'] + 1.0 or any(count[i] < 2 for i in drop):
                frozen[b] = True
                continue
            for i in drop:
                count[i] -= 1
            tops[b] = level
    return tops, need


def number(v):
    text = ('%.4f' % v).rstrip('0').rstrip('.')
    return '0' if text == '-0' else text


def rewrite(block, box, top):
    """The child block with this top: the override added, updated or taken out, coords y moved to keep the bottom"""
    base = BASE[box['prefab']]
    height = round(top - box['bottom'], 3)
    y = box['bottom'] + height / 2
    if abs(y - box['c'][1]) > 1e-4:
        coords = '   coords %s %s %s\n' % (number(box['c'][0]), number(y), number(box['c'][2]))
        block, n = re.subn(r'^   coords [^\n]+\n', lambda m: coords, block, flags=re.M)
        if not n:
            block = re.sub(r'^   ID "\w+"\n', lambda m: m.group(0) + coords, block, count=1, flags=re.M)
    block = re.sub(r'^   \{\n    ProbeVolume : .*?^    \}\n   \}\n', '', block, flags=re.S | re.M)
    assert '{\n    ' not in block, 'child has other children'
    if abs(height - base['size'][1]) > 1e-4:
        override = ('   {\n    ProbeVolume : "%s" {\n     ID "%s"\n     Box BoundingVolume "%s" {\n      Size %s %s %s\n'
                    '     }\n    }\n   }\n') % (base['volume'], base['id'], base['box'], number(base['size'][0]), number(height), number(base['size'][2]))
        assert block.endswith('  }\n')
        block = block[:-4] + override + '  }\n'
    return block


def centre_line_roof(tree, verts):
    """Independent check for a straight piece: straight up from a grid on the floor near the middle line"""
    y0, y1 = min(v.y for v in verts), max(v.y for v in verts)
    best = 0.0
    for k in range(9):
        x = -0.6 + 0.15 * k
        y = max(0.1, y0)
        while y < y1 - 0.35:
            hit, _, _, _ = tree.ray_cast(Vector((x, y, 0.45)), UP)
            if hit is not None:
                best = max(best, hit.z)
            y += 0.1
    return best


def main():
    apply = '--apply' in ARGS
    only = ARGS[ARGS.index('--only') + 1].split(',') if '--only' in ARGS else None
    report = {}
    for path in sorted(glob.glob(os.path.join(PREFABS, '*.et'))):
        name = os.path.basename(path)[:-3]
        if name.startswith('TT_TunnelProbe') or (only and name not in only):
            continue
        raw = read(path)
        crlf = '\r\n' in raw
        text = raw.replace('\r\n', '\n')
        boxes = parse_boxes(text)
        if not boxes:
            continue
        xob = re.search(r'Object "\{\w+\}([^"]+)\.xob"', text).group(1)
        verts, polys = load(os.path.join(ADDON, xob + '.fbx'))
        points, seeds, left_out, tree = inside_points(verts, polys)
        plain = os.path.join(ADDON, xob[:-5] + '.fbx') if xob.endswith('_Rock') else None
        if plain and os.path.exists(plain):
            # the rock lining sits on the plain piece's shell, which shows between stones only here and there
            points = points + inside_points(*load(plain))[0]
        pts = [(v.x, v.z, v.y) for v in points]
        tops, need = fit(boxes, pts)

        new_text = text
        for box, top in zip(boxes, tops):
            new_text = new_text.replace(box['block'], rewrite(box['block'], box, top), 1)

        # check what the new text says, not what was meant
        written = parse_boxes(new_text)
        assert new_text.count('{') == new_text.count('}'), name
        assert [b['bottom'] for b in written] == [b['bottom'] for b in boxes], name
        assert all(abs(b['top'] - t) < 2e-3 for b, t in zip(written, tops)), (name, tops, [b['top'] for b in written])
        lost = [i for i in need if not any(b['bottom'] - 1e-4 <= pts[i][1] <= b['top'] + 1e-3 and in_footprint(pts[i], b) for b in written)]
        assert not lost, (name, len(lost))

        above = [p[1] for i, p in enumerate(pts) if i not in need]
        frames, frames_min = 0, None
        for v in left_out:
            p = (v.x, v.z, v.y)
            was = any(b['bottom'] <= p[1] <= b['top0'] and in_footprint(p, b) for b in boxes)
            now = any(b['bottom'] <= p[1] <= b['top'] + 1e-3 and in_footprint(p, b) for b in written)
            if was and not now:
                frames += 1
                frames_min = p[1] if frames_min is None else min(frames_min, p[1])
        r = dict(seeds=len(seeds), points=len(pts), inside_max=round(max(p[1] for p in pts), 2),
                 outside_today=len(above), outside_today_max=round(max(above), 2) if above else None,
                 sleeve_hits_now_outside=frames, sleeve_hits_lowest=None if frames_min is None else round(frames_min, 2),
                 old=[b['top0'] for b in boxes], new=[round(t, 3) for t in tops], changed=new_text != text)
        if re.search(r'Straight', name):
            r['centre_line_roof'] = round(centre_line_roof(tree, verts), 2)
        report[name] = r
        print('FIT %-22s seeds %4d pts %6d inside max %.2f | tops %s > %s | outside today %d, sleeve hits out %d (from %s)%s%s' % (
            name, r['seeds'], r['points'], r['inside_max'], ' '.join('%.2f' % v for v in r['old']),
            ' '.join('%.2f' % v for v in r['new']), r['outside_today'], frames, r['sleeve_hits_lowest'],
            ' | centre-line roof %.2f' % r['centre_line_roof'] if 'centre_line_roof' in r else '', '' if r['changed'] else ' | same'), flush=True)
        if apply and new_text != text:
            with open(path, 'wb') as f:
                f.write((new_text.replace('\n', '\r\n') if crlf else new_text).encode('utf-8'))
    if '--report' in ARGS:
        with open(ARGS[ARGS.index('--report') + 1], 'w') as f:
            json.dump(report, f, indent=1)
    print('FIT done', len(report), 'pieces,', sum(r['changed'] for r in report.values()), 'changed' if apply else 'would change')


main()

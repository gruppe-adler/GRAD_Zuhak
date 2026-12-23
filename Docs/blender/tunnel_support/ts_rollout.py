"""The support system on every standard-width piece: TT_<piece>_Sup (frames, cable, wall detail) and TT_<piece>_SupLamp
(the same with one lamp), and TT_<piece>_SupL / _SupLampL with the cable on the LEFT wall (seen from the piece's origin),
so that it can keep to one wall along a run whichever way round the pieces are. The base pieces are not touched.
  blender --factory-startup -b --python ts_rollout.py        wire + detail per piece into staging/rollout, rollout.json, checks
  python ts_rollout.py install                               models and prefabs into the addon
  python ts_rollout.py build                                 the running Workbench builds them
TS_ONLY=a,b limits the Blender step to pieces whose name contains one of these (it then merges into rollout.json)."""
import os, sys, json, math, hashlib

HERE = os.path.dirname(os.path.abspath(__file__))
STAGE = os.path.join(HERE, 'staging', 'rollout')
PLAN = os.path.join(HERE, 'staging', 'rollout.json')
NL = chr(10)

# the standard-width pieces: (kit builder, arguments). Junction, End and the entries have no single centre line: not included
CALLS = [('build_straight', (1,)), ('build_straight', (2,))]
for var in ('', 'A', 'C'):
    CALLS.append(('build_straight', (4, 'S', var)))
    CALLS += [('build_curve', (a, 'S', var)) for a in (5, 10, 15)]
    CALLS += [('build_turn', ('S', var)), ('build_dogleg', ('L', 'S', var)), ('build_dogleg', ('R', 'S', var)), ('build_slope', ('S', var))]
CALLS += [('build_straight', (4, 'S', 'A', 'TT_Straight_Narrow')), ('build_straight', (5, 'S', 'C', 'TT_Straight_Wide')),
          ('build_turn_wide', ())]


def pick(name, key, options):
    return options[int(hashlib.md5((name + key).encode()).hexdigest(), 16) % len(options)]


def mirror(m):
    """A ts_lib.Mesh seen in a mirror (x -> -x), faces turned so they still face outwards"""
    flip = lambda p: type(p)((-p[0], p[1], p[2]))
    m.v = [flip(v) for v in m.v]
    m.f = [f[::-1] for f in m.f]
    m.uv = [u[::-1] for u in m.uv]
    m.c = [None if c is None else c[::-1] for c in m.c]
    m.n = [None if n is None else [(-x, y, z) for x, y, z in n][::-1] for n in m.n]
    m.hulls = [(kind, [flip(p) for p in pts]) for kind, pts in m.hulls]
    return m


# ---------------------------------------------------------------------------------------------------------------------
# Blender

def blender_main():
    g = {'__name__': 'ts_build_lib', '__file__': os.path.join(HERE, 'ts_build.py')}
    head = open(g['__file__'], encoding='utf-8').read().split('import bmesh\nkit = load_kit()')[0]
    exec(compile(head, g['__file__'], 'exec'), g)         # piece_bvh(), export(), lib, load_kit() - none of ts_build's exports
    import bpy, bmesh
    from mathutils import Vector
    from mathutils.bvhtree import BVHTree
    g['bmesh'] = bmesh
    g['STAGE'] = STAGE
    os.makedirs(STAGE, exist_ok=True)
    lib, Z = g['lib'], Vector((0, 0, 1))
    kit = g['load_kit']()
    only = [x for x in os.environ.get('TS_ONLY', '').split(',') if x]

    pieces = []
    for fn, args in CALLS:
        p = kit[fn](*args)
        pieces.append((p.name, [(a.copy(), b.copy()) for a, b in p.path]))
        p.bm.free()

    plan = json.load(open(PLAN)) if only and os.path.exists(PLAN) else {'pieces': {}, 'models': {}}
    heap = lib.collapse_model('Blocked', 1.0)
    heap_tree = BVHTree.FromPolygons(heap.v, heap.f)

    for name, path in pieces:
        if only and not any(x in name for x in only):
            continue
        wall = g['piece_bvh'](name)
        dist = [0.0]
        for a, b in zip(path, path[1:]):
            dist.append(dist[-1] + (b[0] - a[0]).length)
        L = dist[-1]

        def at(s):
            i = next((k for k in range(len(path) - 1) if dist[k + 1] >= s), len(path) - 2)
            f = (s - dist[i]) / max(1e-6, dist[i + 1] - dist[i])
            tan = path[i][1].lerp(path[i + 1][1], f).normalized()
            return path[i][0].lerp(path[i + 1][0], f), tan, Vector((tan.y, -tan.x, 0)).normalized()

        def reach(origin, d):
            hit = wall.ray_cast(origin, d, 4.0)
            return hit[3] if hit[0] is not None else 9.0

        def walls(s):
            pos, tan, right = at(s)
            return [sorted(reach(pos + tan * dy + Z * z, right * sg) for z in (0.4, 1.0, 1.5) for dy in (-0.07, 0.0, 0.07))
                    for sg in (-1, 1)]

        def cable_room(s, side):
            """How far from the centre line the cable can run at s, on the right (side 1) or left (-1)"""
            pos, tan, right = at(s)
            return min(reach(pos + tan * dy + Z * z, right * side) for z in (1.55, 1.68) for dy in (-0.12, 0.0, 0.12)) - 0.05

        def see_through(s):
            """Does the fallen earth close the tunnel here? Look through it along the tunnel, wherever there is air"""
            pos, tan, right = at(s)
            open_pts = []
            mid = pos + Z * 1.1
            for ix in range(-24, 25):
                for iz in range(1, 57):
                    x, z = ix * 0.05, iz * 0.05
                    d = pos + right * x + Z * z - mid
                    if d.length > 1e-3 and wall.ray_cast(mid, d.normalized(), d.length)[0] is not None:
                        continue          # in the earth
                    for hx in (x, -x):          # heap space: x, along, up; mirrored for the frame turned round
                        if heap_tree.ray_cast(Vector((hx, -3.0, z)), Vector((0, 1, 0)), 6.0)[0] is None:
                            open_pts.append((round(x, 2), round(z, 2)))
                            break
            return open_pts

        def station(from_end):
            """The farthest in from this end (0.9 .. 0.6 m) where the tunnel is still close to the frame's width and the fallen
            earth closes it"""
            best = None
            for k in range(0, 7):
                d = 0.9 - 0.05 * k
                s = d if from_end == 0 else L - d
                left, right = walls(s)
                lack = max(0.0, 0.74 - left[0]) + max(0.0, 0.74 - right[0]) + max(0.0, left[4] - 0.96) + max(0.0, right[4] - 0.96)
                # the lamp's feed is part of the frame: the cable has to be able to pass at its usual place
                lack += sum(max(0.0, lib.CABLE_X - 0.015 - cable_room(s, side)) for side in (1, -1))
                if see_through(s):
                    lack += 1.0
                if lack == 0:
                    return s, 0.0
                if best is None or lack < best[1]:
                    best = (s, lack)
            return best

        found = [] if L < 1.5 else [station(0)] if L < 2.5 else [station(0), station(1)]
        if name == 'TT_Straight_4':         # the demo places its frames on this piece's cable: keep its stations
            found = [(s, 0.0) for s in lib.STATIONS]
        stations = [s for s, _ in found]

        seed = int(hashlib.md5(name.encode()).hexdigest()[:6], 16)
        base = name[3:]

        def cable(side):
            """The cable on the right (side 1) or left (-1) wall: on the frames' posts, pulled in where a neck's wall comes
            closer. Returns the model and how far from the centre line it runs at each path sample"""
            offsets = []
            for pos, tan in path:
                out = Vector((tan.y, -tan.x, 0)).normalized() * side
                room = min(reach(pos + tan * dy + Z * z, out) for z in (1.55, 1.68) for dy in (-0.12, 0.0, 0.12))
                offsets.append(min(lib.CABLE_X, room - 0.05))
            low = [min(offsets[max(0, i - 1):i + 2]) for i in range(len(offsets))]
            offsets = [(low[max(0, i - 1)] + low[i] + low[min(len(low) - 1, i + 1)]) / 3 for i in range(len(low))]
            offsets[0] = offsets[-1] = lib.CABLE_X             # where the next piece's cable starts
            for st in stations:                                # at a frame it is where the frame expects it
                k = next((k for k in range(len(path) - 1) if dist[k + 1] >= st), len(path) - 2)
                offsets[k] = offsets[k + 1] = lib.CABLE_X
            # a left cable is a right cable on the mirrored path, mirrored back
            way = path if side > 0 else [(Vector((-p.x, p.y, p.z)), Vector((-t.x, t.y, t.z))) for p, t in path]
            # wire_model measures its pins along the cable, which on a bend is longer or shorter than the centre line
            line = [pos + Vector((tan.y, -tan.x, 0)) * o for (pos, tan), o in zip(way, offsets)]
            along = [0.0]
            for u, v in zip(line, line[1:]):
                along.append(along[-1] + (v - u).length)
            pins = []
            for st in stations:
                k = next((k for k in range(len(path) - 1) if dist[k + 1] >= st), len(path) - 2)
                f = (st - dist[k]) / max(1e-6, dist[k + 1] - dist[k])
                pins.append(along[k] + (along[k + 1] - along[k]) * f)
            model = lib.wire_model(way, offset=offsets, pins=pins, sags=0.09 if 'Straight' in name else 0.05)
            return (model if side > 0 else mirror(model)), offsets

        wire, offsets = cable(1)
        wire_l, offsets_l = cable(-1)
        detail = lib.detail_model(wall, path, seed=seed % 997, n_wall=max(30, int(42 * L)), n_floor=max(50, int(65 * L)))
        for kind, model in (('Wire', wire), ('WireL', wire_l), ('Detail', detail)):
            g['export']('TT_Sup_%s_%s' % (kind, base), lambda res, m=model: m, plan['models'])

        entries = []
        for s, lack in found:
            pos, tan, right = at(s)
            open_pts = see_through(s)
            k = next((k for k in range(len(path) - 1) if dist[k + 1] >= s), len(path) - 2)
            cable_x = offsets[k]
            entries.append({'s': round(s, 2), 'pos': [round(v, 3) for v in pos], 'yaw': round(math.degrees(math.atan2(tan.x, tan.y)), 2),
                            'lack': round(lack, 3), 'see_through': len(open_pts), 'cable_x': round(cable_x, 3), 'cable_left': round(offsets_l[k], 3)})
            if open_pts:
                print('GAP', name, round(s, 2), len(open_pts), 'x', min(p[0] for p in open_pts), max(p[0] for p in open_pts),
                      'z', min(p[1] for p in open_pts), max(p[1] for p in open_pts), flush=True)
        plan['pieces'][name] = {'L': round(L, 2), 'frames': entries}
        print('PLAN', name, ' '.join('s=%.2f lack=%.2f gap=%d cable=%.2f/%.2f' % (e['s'], e['lack'], e['see_through'], e['cable_left'], e['cable_x'])
                                     for e in entries), flush=True)
        json.dump(plan, open(PLAN, 'w'), indent=1)
    print('ROLLOUT done', len(plan['pieces']), 'pieces', flush=True)


# ---------------------------------------------------------------------------------------------------------------------
# install (plain python)

def install():
    import shutil, re
    # TS_CABLES=1 puts the built-in cable models back (2026-12-21: off by default, the wire generator hangs the
    # lines at runtime instead; see Docs/Handoff_Mistral_2026-12-21_wires.md)
    cables = os.environ.get('TS_CABLES') == '1'
    t = {'__name__': 'ts_install', '__file__': os.path.join(HERE, 'ts_install.py')}
    exec(compile(open(t['__file__'], encoding='utf-8').read(), t['__file__'], 'exec'), t)
    plan = json.load(open(PLAN))
    ADDON, ASSETS, guid, write = t['ADDON'], t['ASSETS'], t['guid'], t['write']
    for name, info in plan['models'].items():
        if not cables and name.startswith('TT_Sup_Wire'):
            continue                        # no built-in cable models any more
        path = os.path.join(ASSETS, name + '.xob.meta')
        text = t['xob_meta'](name, info)
        if os.path.exists(path):
            old = re.search(r'Name "([^"]+)"', open(path, encoding='utf-8').read()).group(1)
            text = re.sub(r'Name "[^"]+"', 'Name "%s"' % old, text, count=1)
        write(path, text)                       # the meta first, so the Workbench's auto-import finds it
        shutil.copy2(os.path.join(STAGE, name + '.fbx'), os.path.join(ASSETS, name + '.fbx'))

    wall = t['ref']('%s/Data/TT_Sup_Wall.emat' % t['ASSET_REL'])
    folder = os.path.join(ADDON, 'Prefabs', 'Tunnels', 'TT', 'Support', 'Pieces')
    os.makedirs(folder, exist_ok=True)
    for piece, spec in plan['pieces'].items():
        source = open(os.path.join(ADDON, 'Prefabs', 'Tunnels', 'TT', piece + '.et'), encoding='utf-8').read()
        cls = source.split()[0]
        comp = re.search(r'MeshObject "(\{[0-9A-F]{16}\})"', source).group(1)
        for suffix, lamp, left in (('_Sup', False, False), ('_SupLamp', True, False), ('_SupL', False, True), ('_SupLampL', True, True)):
            if lamp and not spec['frames']:
                continue
            name = piece + suffix
            out = ['%s : "%s" {' % (cls, t['ref']('Prefabs/Tunnels/TT/%s.et' % piece)), ' ID "%s"' % guid(name + '.id'),
                   ' components {', '  MeshObject "%s" {' % comp, '   Materials {',
                   '    MaterialAssignClass "{%s}" {' % guid(name + '.wall'), '     SourceMaterial "TT_Earth"',
                   '     AssignedMaterial "%s"' % wall, '    }', '   }', '  }', ' }', ' {']
            # cable and detail straight into the prefab: as prefabs of their own the generator's catalog would try each
            # TT_..._Straight / Turn... as a piece and warn that it has no openings
            kinds = ['Detail']
            if cables:
                kinds.insert(0, 'WireL' if left else 'Wire')
            for kind in kinds:
                key = kind.lower()
                out += ['  GenericEntity {', '   ID "%s"' % guid(name + '.' + key), '   components {',
                        '    MeshObject "{%s}" {' % guid(name + '.' + key + '.mesh'),
                        '     Object "%s"' % t['xob']('TT_Sup_%s_%s' % (kind, piece[3:])), '    }',
                        '    Hierarchy "{%s}" {' % guid(name + '.' + key + '.hier'), '    }', '   }', '  }']
            lit = len(spec['frames']) - 1 if lamp else -1
            for i, f in enumerate(spec['frames']):
                key = 'frame%d' % i                  # the same frame model on both sides
                frame = 'TT_Sup_Frame_%s_Lamp' % pick(piece, key, 'AC') if i == lit else 'TT_Sup_Frame_%s' % pick(piece, key, 'ABC')
                x, y, z = f['pos']                      # Blender (across, along, up) -> engine (x, up, z)
                # turned round, a frame has its posts' cable side (and the lamp's feed) on the left
                yaw = f['yaw']
                if left:
                    yaw = (yaw + 360.0) % 360.0 - 180.0           # +180, kept within -180 .. 180
                out += t['child'](name, key, t['pref'](frame), coords=(x, z, y), yaw=round(yaw, 2) if abs(yaw) > 0.01 else None)
            out += [' }', '}', '']
            rel = 'Prefabs/Tunnels/Support/Pieces/%s.et' % name
            write(os.path.join(folder, name + '.et'), NL.join(out))
            write(os.path.join(folder, name + '.et.meta'), t['meta'](rel, 'EntityTemplateResourceClass'), keep=True)
        print('piece', piece, len(spec['frames']), 'frames')


# ---------------------------------------------------------------------------------------------------------------------
# build in the running Workbench

def build():
    import socket, struct, time
    src = open(os.path.join(HERE, '..', 'red_city_castle', 'rebuild_wb.py'), encoding='utf-8').read()
    g = {'socket': socket, 'struct': struct, 'json': json, 'os': os, 'sys': sys, 'time': time}
    exec(src[src.index('def pascal'):src.index('def files')], g)
    addon = os.path.normpath(os.path.join(HERE, '..', '..', '..'))
    names = list(json.load(open(PLAN))['models'])
    bad = []
    for i, name in enumerate(names):
        fbx = os.path.join(addon, 'Assets', 'Tunnels', 'TT', 'Support', name + '.fbx')
        xob = fbx[:-3] + 'xob'
        if not (os.path.exists(xob) and os.path.getmtime(xob) >= os.path.getmtime(fbx)):
            os.utime(fbx)
            g['call']('EMCP_WB_Resources', action='rebuild', path=fbx)
            end = time.time() + 60
            while time.time() < end and not (os.path.exists(xob) and os.path.getmtime(xob) >= os.path.getmtime(fbx)):
                time.sleep(0.5)
            if not (os.path.exists(xob) and os.path.getmtime(xob) >= os.path.getmtime(fbx)):
                bad.append(name)
        print(i + 1, '/', len(names), name, flush=True)
    print('not built:', bad)


if 'bpy' in sys.modules:
    blender_main()
elif sys.argv[1:2] == ['install']:
    install()
elif sys.argv[1:2] == ['build']:
    build()

"""Puts the cliff tunnel entries into the addon: the three cliffs (prep_entry_cliffs.py, then integrate_meshy_cliffs.py),
the three descending passages (tunnelkit_build_cliff_entry.py, LODs added by tt_lods.py) and the entry prefabs.

  python -I Docs/blender/cliffs/install_tunnel_cliffs.py <staging folder> assets|prefabs

The staging folder holds entry/ (<variant>.json from prep_entry_cliffs), stage/ (the importer's output) and entry_lod/
(the passages). Run "assets" first (metas and materials before the FBX, so Workbench imports with these GUIDs), let
Workbench build the .xob, then "prefabs". A file that already has a GUID in the addon keeps it, so what is placed in a
world stays valid.
"""
import glob, hashlib, json, math, os, re, shutil, sys, time

sys.path.append(os.path.dirname(os.path.abspath(__file__)))
from prefab_children_follow import follow

ADDON = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', '..'))
STAGE, PHASE = sys.argv[1], sys.argv[2]
CLIFFS = 'Prefabs/Rocks/Cliffs'
TUNNELS = 'Assets/Tunnels/TT'
TT_PREFABS = 'Prefabs/Tunnels/TT'
EARTH_DARK = '{C0BEF3FC2CDDDC10}Assets/Tunnels/TT/Data/TT_Earth.emat'
SUFFIXES = ('', '_Sandstone', '_SandstoneGrey')
VARIANTS = {'Walk': 'TT_Entry_Cliff', 'Crouch': 'TT_C_Entry_Cliff', 'Prone': 'TT_P_Entry_Cliff'}
# the passage of each size, as in tunnelkit_build_cliff_entry.py: half width, height, socket drop, ramp length
SIZES = {'Walk': (0.80, 2.20, 4.0, 10.5), 'Crouch': (0.70, 1.64, 3.5, 9.5), 'Prone': (0.60, 0.965, 2.9, 8.0)}
LEAD, TAIL, EASE = 1.0, 1.5, 0.9
LERP = 0.8          # m, blend distance of the probe boxes
# the first metres of the passage wear the cliff's own rock layer, one 4 m tile (1024 px/m), tinted like the cliff, and take
# less of the sky than open rock: suffix -> (BCR layer, colour)
MOUTH = {'': ('CliffLayer_CliffBlocks_BCR', '0.72 0.58 0.6'),
         '_Sandstone': ('CliffLayer_CliffBlocksCream_BCR', '0.385 0.225 0.172'),
         '_SandstoneGrey': ('CliffLayer_CliffBlocksCream_BCR', '0.205 0.138 0.115')}
LAYERS = 'Prefabs/Rocks/Cliffs/_Layers'
UV_METRES = 16 * 2.0      # metres of passage per UV unit (UV_EARTH in tunnelkit_build_clear.py)


def guid(key):
    return hashlib.md5(('GZ_CliffTunnel:' + key).encode()).hexdigest()[:16].upper()


def full(rel):
    return os.path.join(ADDON, rel.replace('/', os.sep))


def read(path):
    with open(path, encoding='utf-8') as f:
        return f.read()


def put(rel, text):
    path = full(rel)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    for attempt in range(20):
        try:
            with open(path, 'w', encoding='utf-8', newline='\n') as f:
                f.write(text)
            return
        except PermissionError:
            time.sleep(1.0)
    raise RuntimeError('cannot write ' + rel)


def copy(src, rel):
    dst = full(rel)
    os.makedirs(os.path.dirname(dst), exist_ok=True)
    for attempt in range(30):
        try:
            shutil.copyfile(src, dst)
            return
        except OSError:
            time.sleep(2.0)
    raise RuntimeError('cannot copy ' + rel)


NAME = re.compile(r'Name "\{([0-9A-F]{16})\}([^"]+)"')


def ref(rel):
    """'{GUID}path' of a resource that has a meta"""
    return '{%s}%s' % NAME.search(read(full(rel + '.meta'))).groups()


def meta(rel, cls):
    platforms = ''.join('  %s %s : PC {\n  }\n' % (cls, p) for p in ('XBOX_ONE', 'XBOX_SERIES', 'PS4', 'PS5', 'HEADLESS', 'Xbox'))
    return 'MetaFileClass {\n Name "{%s}%s"\n Configurations {\n  %s PC {\n  }\n%s }\n}\n' % (guid(rel), rel, cls, platforms)


def fresh_ids(text, key):
    """New object ids ("{16 hex}" alone in quotes) in a meta copied from another asset; resource references stay"""
    seen = {}

    def swap(m):
        seen.setdefault(m.group(1), guid('%s#%d' % (key, len(seen))))
        return '"{%s}"' % seen[m.group(1)]
    return re.sub(r'"\{([0-9A-F]{16})\}"', swap, text)


# ----------------------------------------------------------------------------------------------------------------- cliffs

def staged(v):
    """Everything the importer wrote for this cliff, addon-relative path -> staged file"""
    asset = 'Cliff_Tunnel%s' % v
    root = os.path.join(STAGE, 'stage')
    files = [p for p in glob.glob(os.path.join(root, asset, '**', '*'), recursive=True) if os.path.isfile(p)]
    files += glob.glob(os.path.join(root, asset + '*.et')) + glob.glob(os.path.join(root, asset + '*.et.meta'))
    assert files, 'nothing staged for ' + asset
    return {CLIFFS + '/' + os.path.relpath(p, root).replace(os.sep, '/'): p for p in files}


def keep_guids():
    """new GUID -> GUID the addon already uses for that file, over all staged cliffs"""
    swap = {}
    for v in VARIANTS:
        for rel, path in staged(v).items():
            if rel.endswith('.meta') and os.path.exists(full(rel)):
                old, new = NAME.search(read(full(rel))), NAME.search(read(path))
                if old and new and old.group(1) != new.group(1):
                    swap[new.group(1)] = old.group(1)
    return swap


def place_cliff_file(rel, path, swap):
    if rel.endswith(('.meta', '.emat', '.et', '.json')):
        text = read(path)
        for new, old in swap.items():
            text = text.replace('{%s}' % new, '{%s}' % old)
        put(rel, text)
    else:
        copy(path, rel)


def cliff_assets(v, swap):
    files = {rel: p for rel, p in staged(v).items() if not rel.endswith(('.et', '.et.meta'))}
    order = sorted(files, key=lambda f: 0 if f.endswith('.meta') else 2 if f.endswith('.fbx') else 1)
    for rel in order:
        if not rel.endswith('.fbx'):
            place_cliff_file(rel, files[rel], swap)
    # the separate material of the old cut rock is gone: the cut is part of the cliff's own surface now
    for old in glob.glob(full('%s/Cliff_Tunnel%s/Data/*_throat*' % (CLIFFS, v))):
        os.remove(old)
    return [(files[rel], rel) for rel in order if rel.endswith('.fbx')]


# --------------------------------------------------------------------------------------------------------------- passages

def mouth_material(suffix):
    return '%s/Data/TT_Earth_CliffMouth%s.emat' % (TUNNELS, suffix)


def mouth_materials():
    for suffix, (layer, colour) in MOUTH.items():
        rel = mouth_material(suffix)
        tiling = UV_METRES / 4.0
        put(rel + '.meta', meta(rel, 'EMATResourceClass'))
        put(rel, 'MatPBRBasic {\n DielectricReflectance 0.05\n DiffuseIBL 0.45 0.45 0.45 1\n SpecularIBL 0.2 0.2 0.2 1\n'
                 ' Color %s 1\n MetalnessScale 0\n Cull none\n DisableFog 1\n BCRMap "%s"\n NMOMap "%s"\n'
                 ' GlobalMapsUVTransform MatUVTransform "{%s}" {\n  TilingU %g\n  TilingV %g\n }\n}\n'
                 % (colour, ref('%s/%s.edds' % (LAYERS, layer)), ref('%s/CliffLayer_CliffBlocks_NMO.edds' % LAYERS),
                    guid(rel + '#uv'), tiling, tiling))


def passage_assets(v):
    name = VARIANTS[v]
    xob = '%s/%s.xob' % (TUNNELS, name)
    text = read(full('%s/TT_C_Entry_Horizontal.xob.meta' % TUNNELS))
    keep = NAME.search(read(full(xob + '.meta'))).group(1) if os.path.exists(full(xob + '.meta')) else guid(xob)
    text = re.sub(r'Name "\{[0-9A-F]{16}\}[^"]+\.xob"', 'Name "{%s}%s"' % (keep, xob), text)
    text = fresh_ids(text, xob)
    text = re.sub(r'    MaterialAssignClass "\{[0-9A-F]{16}\}" \{\n     SourceMaterial "TT_Mouth"\n[^\n]*\n    \}\n', '', text)
    text = text.replace('TT_C_Entry_Horizontal', name)
    deep = ('    MaterialAssignClass "{%s}" {\n     SourceMaterial "TT_Earth_Deep"\n     AssignedMaterial "%s"\n    }\n'
            % (guid(xob + '#deep'), EARTH_DARK))
    text = text.replace('   MaterialAssigns {\n', '   MaterialAssigns {\n' + deep, 1)
    text, n = re.subn(r'(SourceMaterial "TT_Earth"\n\s*AssignedMaterial )"[^"]*"', lambda m: m.group(1) + '"%s"' % ref(mouth_material('')), text)
    assert n == 1 and 'TT_Mouth' not in text and 'UTM_' + name in text and 'TT_Earth_Deep' in text, v
    put(xob + '.meta', text)
    return (os.path.join(STAGE, 'entry_lod', name + '.fbx'), '%s/%s.fbx' % (TUNNELS, name))


# --------------------------------------------------------------------------------------------------------------- prefabs

def floor_z(y, drop, run):
    t = min(max(y - LEAD, 0.0), run)
    slope = drop / (run - EASE)
    if t < EASE:
        return -slope * t * t / (2 * EASE)
    if t > run - EASE:
        return -drop + slope * (run - t) ** 2 / (2 * EASE)
    return -slope * (t - EASE / 2)


def probes(v, rel):
    """Dark probes down the passage, darker with every step in, starting just outside the mouth. Each box blends inward
    over LERP metres, so it is that much larger than the space it darkens and overlaps its neighbour by more than that"""
    hw, H, drop, run = SIZES[v]
    total = LEAD + run + TAIL
    stretches = [(-LERP, 1.8, -2), (0.8, 3.2, -5), (2.2, 4.6, -8), (3.6, 6.0, -11)]
    y, level = 5.0, -14
    while y + 1.0 < total:
        stretches.append((y, min(y + 2.6, total + LERP), level))
        y, level = y + 1.6, -16
    stretches[-1] = (stretches[-1][0], total + LERP, stretches[-1][2])
    out = ''
    for i, (y0, y1, level) in enumerate(stretches):
        floors = [floor_z(y0 + (y1 - y0) * k / 8, drop, run) for k in range(9)]
        bottom, top = min(floors) - 0.1 - LERP, max(floors) + H + 0.15 + LERP
        key = '%s#probe%d' % (rel, i)
        black = '   VisiblePercentBlack 90\n   VisiblePercentWhite 55\n' if level <= -14 else ''
        out += ('  GameEnvironmentProbeEntity : "{565470F7BA530E0D}Prefabs/Structures/Core/ProbeHouse_Base.et" {\n'
                '   ID "%s"\n   coords 0 %.3f %.3f\n   LVReflectionBrightness %d\n   ReflectionColor 1 1 1 1\n'
                '   LVDiffuseBrightness %d\n   DiffuseColor 1 1 1 1\n%s   {\n'
                '    ProbeVolume : "{CD5BB05FBEEBAE01}Prefabs/Structures/Core/ProbeVolume_Base.et" {\n     ID "%s"\n'
                '     Box BoundingVolume "{%s}" {\n      Size %.3f %.3f %.3f\n     }\n     BoxLerp %.2f\n    }\n   }\n  }\n'
                % (guid(key), (bottom + top) / 2, (y0 + y1) / 2, level, level, black, guid(key + 'v'), guid(key + 'b'),
                   2 * (hw + 0.15 + LERP), top - bottom, y1 - y0, LERP))
    return out


def cliff_frame(v):
    """Where the importer's cliff sits under the entry (mouth at the origin, passage along +z): position, yaw, and a test
    for points (Enfusion, cliff local) that stand in the way in front of the mouth"""
    info = json.load(open(os.path.join(STAGE, 'entry', v + '.json')))
    mx, my, mz = info['mouth']                      # Blender: x, y ground plane, z up
    dx, dy = info['heading']
    turn = math.radians(90) - math.atan2(dy, dx)    # CCW in Blender, takes the heading onto +y
    c, s = math.cos(turn), math.sin(turn)
    pos = (-(mx * c - my * s), -mz, -(mx * s + my * c))        # Enfusion (x, height, z)
    yaw = (-math.degrees(turn) + 180) % 360 - 180
    hw, H = SIZES[v][0], SIZES[v][1]

    def in_the_way(x, height, z):
        along = (x - mx) * dx + (z - my) * dy
        across = -(x - mx) * dy + (z - my) * dx
        return -info['niche'] - 3.0 < along < 0.5 and abs(across) < hw + 0.9 and height - mz < H + 0.6
    return pos, yaw, in_the_way


def cliff_prefabs(v, swap):
    """The importer's prefabs, without the loose stones it may have scattered onto the floor in front of the mouth"""
    _, _, in_the_way = cliff_frame(v)
    files = {rel: p for rel, p in staged(v).items() if rel.endswith(('.et', '.et.meta'))}
    for rel in sorted(files, key=lambda f: 0 if f.endswith('.meta') else 1):
        place_cliff_file(rel, files[rel], swap)
        if rel.endswith('.et'):
            dropped = []

            def stone(m):
                at = re.search(r'\n   coords ([-\d.e]+) ([-\d.e]+) ([-\d.e]+)', m.group(0))
                if at and in_the_way(*map(float, at.groups())):
                    dropped.append(1)
                    return ''
                return m.group(0)
            text = re.sub(r'  GenericEntity : "[^"]+" \{\n(?:   [^\n{]*\n|   components \{\n(?:    [^\n]*\n)*?   \}\n)*  \}\n', stone, read(full(rel)))
            put(rel, text)
            if dropped:
                print(rel, 'removed', len(dropped), 'stones in front of the mouth')


def entry_prefab(v, suffix):
    name = VARIANTS[v]
    rel = '%s/%s%s.et' % (TT_PREFABS, name, suffix)
    pos, yaw, _ = cliff_frame(v)
    cliff = ('  GenericEntity : "%s" {\n   ID "%s"\n   coords %.3f %.3f %.3f\n   angles 0 %.2f 0\n  }\n'
             % (ref('%s/Cliff_Tunnel%s%s.et' % (CLIFFS, v, suffix)), guid(rel + '#cliff'), *pos, yaw))
    if not os.path.exists(full(rel + '.meta')):
        put(rel + '.meta', meta(rel, 'EntityTemplateResourceClass'))
    materials = ('   Materials {\n    MaterialAssignClass "{%s}" {\n     SourceMaterial "TT_Earth"\n     AssignedMaterial "%s"\n'
                 '    }\n   }\n' % (guid(rel + '#mouth'), ref(mouth_material(suffix))))
    put(rel, 'Building {\n ID "%s"\n UndergroundStructure 1\n components {\n  MeshObject "{%s}" {\n   Object "%s"\n%s  }\n'
        '  RigidBody "{%s}" {\n   LayerPreset "BuildingFireView"\n   SimState Collision\n   ModelGeometry 1\n  }\n'
        '  GZ_TunnelExposureComponent "{%s}" {\n   m_bEntrance 1\n   m_bKeepRendered 1\n   m_bExposureControl 0\n  }\n }\n'
        ' {\n%s%s }\n}\n' % (guid(rel), guid(rel + '#mesh'), ref('%s/%s.xob' % (TUNNELS, name)), materials, guid(rel + '#body'),
                             guid(rel + '#exposure'), probes(v, rel), cliff))


swapped = keep_guids()
if PHASE == 'assets':
    mouth_materials()
    copies = []
    for v in VARIANTS:
        copies += cliff_assets(v, swapped)
        copies.append(passage_assets(v))
    time.sleep(3)                      # the metas and materials are seen before any FBX
    for src, rel in copies:
        copy(src, rel)
        print('copied', rel)
elif PHASE == 'prefabs':
    for v in VARIANTS:
        cliff_prefabs(v, swapped)
        for suffix in SUFFIXES:
            entry_prefab(v, suffix)
        # the entry's cliff child, and any stone that came without the component
        for suffix in SUFFIXES:
            for rel in ('%s/Cliff_Tunnel%s%s.et' % (CLIFFS, v, suffix),
                        '%s/%s%s.et' % (TT_PREFABS, VARIANTS[v], suffix)):
                put(rel, follow(read(full(rel)))[0])
    print('prefabs written')
else:
    raise SystemExit('phase: assets or prefabs')

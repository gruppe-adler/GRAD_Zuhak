r"""Give every cave prefab (rooms, links, plugs, mouthpieces) the same interior lighting set-up as Cave_Shell_Hall_Lake:
a ProbeHouse_Base child with a ProbeVolume box that covers the model, and Building + UndergroundStructure + GZ_TunnelExposureComponent on the root.

  python -I cave_probe_install.py <probe_scan.json> <backup folder outside the addon> [--dry]

probe_scan.json: written by a Blender scan of the installed FBX (empties and the LOD0 bounding box, Blender frame). The box is the bounding box plus 0.3 m
on every side; run cave_probe_resize.py afterwards, it gives the plugs their larger margin. (Until 2026-12-26 it was 0.6 / 0.2 m SMALLER than the mesh: rock outside
the box was lit by the sky, worst on the plugs.) Settings are Hall_Lake's: LVReflectionBrightness -16,
LVDiffuseBrightness -16, VisiblePercentBlack 90, VisiblePercentWhite 55. Prefabs that already have a ProbeVolume are left alone. Originals are copied to the backup folder first.
Not done on purpose: islands (they stand inside a room's volume), the water plane, the wire hook."""
import glob, hashlib, json, os, re, shutil, sys

HERE = os.path.dirname(os.path.abspath(__file__))
ADDON = os.path.abspath(os.path.join(HERE, '..', '..', '..'))
scan = json.load(open(sys.argv[1]))
backup = sys.argv[2]
dry = '--dry' in sys.argv
INSET_XZ, INSET_Y = -0.3, -0.3


def guid(key):
    return hashlib.md5(('SP_PROBE_' + key).encode()).hexdigest()[:16].upper()


def model_of(text):
    m = re.search(r'Object "\{[0-9A-F]{16}\}Assets/[^"]*/(TT_[A-Za-z0-9_]+)\.xob"', text)
    return m.group(1) if m else None


def probe_block(name, aabb):
    lo, hi = aabb
    cx, cy, cz = [(lo[i] + hi[i]) / 2 for i in range(3)]
    sx, sy, sz = hi[0] - lo[0] - 2 * INSET_XZ, hi[1] - lo[1] - 2 * INSET_XZ, hi[2] - lo[2] - 2 * INSET_Y
    # Blender (x, y, z) -> Enfusion (x, z, y); the box size is (x, height, depth)
    return (' {\n'
            '  GameEnvironmentProbeEntity : "{565470F7BA530E0D}Prefabs/Structures/Core/ProbeHouse_Base.et" {\n'
            '   ID "%s"\n'
            '   coords %.3f %.3f %.3f\n'
            '   LVReflectionBrightness -16\n   ReflectionColor 1 1 1 1\n   LVDiffuseBrightness -16\n   DiffuseColor 1 1 1 1\n'
            '   VisiblePercentBlack 90\n   VisiblePercentWhite 55\n'
            '   {\n'
            '    ProbeVolume : "{CD5BB05FBEEBAE01}Prefabs/Structures/Core/ProbeVolume_Base.et" {\n'
            '     ID "%s"\n'
            '     Box BoundingVolume "{%s}" {\n'
            '      Size %.2f %.2f %.2f\n'
            '     }\n'
            '    }\n'
            '   }\n'
            '  }\n'
            ' }\n') % (guid(name + '.probe'), cx, cz, cy, guid(name + '.vol'), guid(name + '.box'), sx, sz, sy)


EXPOSURE = ('  GZ_TunnelExposureComponent "{%s}" {\n   m_bKeepRendered 1\n   m_bExposureControl 0\n  }\n')

targets = (sorted(glob.glob(os.path.join(ADDON, 'Prefabs/Tunnels/Caves/Shells/*.et'))) + sorted(glob.glob(os.path.join(ADDON, 'Prefabs/Tunnels/Caves/Links/*.et'))) +
           sorted(glob.glob(os.path.join(ADDON, 'Prefabs/Tunnels/Caves/Plugs/*.et'))) + sorted(glob.glob(os.path.join(ADDON, 'Prefabs/Tunnels/Pieces/Adapters/Adapter_Mouth_*.et'))))
done = skipped = 0
for f in targets:
    rel = os.path.relpath(f, ADDON).replace('\\', '/')
    name = os.path.basename(f)[:-3]
    t = open(f, encoding='utf-8', newline='').read().replace('\r\n', '\n')
    if 'ProbeVolume' in t:
        print('skip (has a probe)', rel)
        skipped += 1
        continue
    model = model_of(t)
    info = scan.get(model + '.fbx') if model else None
    if not info or 'aabb' not in info:
        print('skip (no scan of %s)' % model, rel)
        skipped += 1
        continue
    if not t.endswith('\n }\n}\n') or t.count('\n components {') != 1:
        print('skip (unexpected layout)', rel)
        skipped += 1
        continue
    body = t[:-len('\n }\n}\n')]
    if body.startswith('GenericEntity {'):
        body = 'Building {' + body[len('GenericEntity {'):]
        body = re.sub(r'(\n ID "[0-9A-F]{16}")', r'\1\n UndergroundStructure 1', body, count=1)
    if 'GZ_TunnelExposureComponent' not in body:
        body += '\n' + EXPOSURE.rstrip('\n') % guid(name + '.exp')
    new = body + '\n }\n' + probe_block(name, info['aabb']) + '}\n'
    print('probe', rel, model)
    if not dry:
        b = os.path.join(backup, rel)
        os.makedirs(os.path.dirname(b), exist_ok=True)
        shutil.copy2(f, b)
        open(f, 'w', encoding='utf-8', newline='\n').write(new)
    done += 1
print('written' if not dry else 'would write', done, 'skipped', skipped)

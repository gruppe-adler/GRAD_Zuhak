"""Fit the interior light box of the cave rooms and plugs to their models. Everything that can be seen from inside has to lie in the box: the box edge is hard
(BoxLerp 0.03), rock that sticks out of it gets full daylight.

  blender --factory-startup -b --python-exit-code 1 --python Docs/blender/caves/cave_probe_resize.py -- [--write | --out <folder>]

Reads the LOD0 bounds from the FBX and changes only `coords` of the probe and `Size` of its box. Without an option it only prints; --out writes copies
into a folder outside the addon (use it while Workbench is in play mode). Links and mouthpieces are left
alone, their boxes already reach at least 0.7 m past the model."""
import glob, os, re, sys
import bpy

ADDON = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', '..'))
WRITE = '--write' in sys.argv
OUT = sys.argv[sys.argv.index('--out') + 1] if '--out' in sys.argv else None
# how far the box reaches past the model, Enfusion axes: x both sides, y down / up, z towards the room / out of the room
ROOM = (0.3, 0.3, 0.3, 0.3, 0.3)
PLUG = (1.0, 0.5, 1.2, 3.0, 1.0)
for kind, (mx, down, up, near, far) in (('Shells', ROOM), ('Plugs', PLUG)):
    for f in sorted(glob.glob(os.path.join(ADDON, 'Prefabs', 'Tunnels', 'Caves', kind, '*.et'))):
        raw = open(f, encoding='utf-8', newline='').read()
        text = raw.replace('\r\n', '\n')
        fbx = os.path.join(ADDON, re.search(r'\}(Assets/[^"]+)\.xob', text).group(1) + '.fbx')
        bpy.ops.wm.read_factory_settings(use_empty=True)
        bpy.ops.import_scene.fbx(filepath=fbx)
        ob = next(o for o in bpy.data.objects if o.type == 'MESH' and o.name.endswith('LOD0'))
        co = [ob.matrix_world @ v.co for v in ob.data.vertices]
        lo, hi = [min(p[i] for p in co) for i in (0, 2, 1)], [max(p[i] for p in co) for i in (0, 2, 1)]
        lo = [lo[0] - mx, lo[1] - down, lo[2] - near]
        hi = [hi[0] + mx, hi[1] + up, hi[2] + far]
        m = re.search(r'(GameEnvironmentProbeEntity : [^\n]*\n(?:(?!\n {4}\}).)*?coords )([^\n]+)(\n.*?BoundingVolume [^\n]*\n\s+Size )([^\n]+)', text, re.S)
        c = ' '.join('%.3f' % ((a + b) / 2) for a, b in zip(lo, hi))
        s = ' '.join('%.2f' % (b - a) for a, b in zip(lo, hi))
        print('PROBEBOX %-34s coords %s -> %s | size %s -> %s' % (os.path.basename(f)[:-3], m[2], c, m[4], s))
        if WRITE or OUT:
            new = text[:m.start()] + m[1] + c + m[3] + s + text[m.end():]
            target = f if WRITE else os.path.join(OUT, os.path.relpath(f, ADDON))
            os.makedirs(os.path.dirname(target), exist_ok=True)
            open(target, 'w', encoding='utf-8', newline='').write(new.replace('\n', '\r\n') if '\r\n' in raw else new)

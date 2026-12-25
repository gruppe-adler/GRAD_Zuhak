"""The flap over the latrine's emptying port: four short planks on a pole, leather straps, two posts and a head stick. Built with ch_door.py's piece modeller.
  blender --factory-startup -b --python-exit-code 1 --python ch_flap.py
Both parts are modelled as a door lying on its side, because the engine's DoorComponent turns the leaf round its own up axis (the game's roof hatch does the same):
hinge = Z, the leaf hangs along +X, outside = +Y. The prefab tips the pair over (roll +90 after a half turn; confirmed in the engine by the first, wrong try), so +X points down. Sizes from port.json (ch_latrine.py)."""
import ast, bpy, math, os, sys
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); OUT = os.path.join(os.path.expanduser('~'), 'Documents', 'Shashpul_clay_houses', 'build'); RES = 1024
src = open(os.path.join(HERE, 'ch_door.py'), encoding='utf-8').read()
exec(compile(ast.Module([n for n in ast.parse(src).body if (isinstance(n, ast.FunctionDef) and n.name in ('noise', 'save')) or isinstance(n, ast.ClassDef)], []), 'ch_door', 'exec'))
UP = 1.0                                                       # modelled a metre up, so that the door's damp-foot paint stays off; moved back below


class Flap(Model):
    def mesh(s, lod, mat): from mathutils import Matrix; o = super().mesh(lod, mat); o.data.transform(Matrix.Translation((0, 0, -UP))); return o
    def add(s, a, b, *r, **k): s.piece((a[0], a[1], a[2] + UP), (b[0], b[1], b[2] + UP), *r, **k)


bpy.ops.wm.read_factory_settings(use_empty=True); X, Y, Z = (1, 0, 0), (0, 1, 0), (0, 0, 1); W, L = 0.490, 0.365      # width along the hinge, length down
m = Flap('ClayCompound_LatrineFlap', 45); rs = m.rs; z = 0.004
m.add((0, 0, -0.022), (0.002, 0, W + 0.022), X, 0.030, 0.030, segs=6, bow=0.002, rnd=1)
for i, w in enumerate((.135, .108, .138, .101)):
    x1 = L - rs.uniform(0, .014); y = 0.004 if i % 2 else -0.004; m.add((0.012 + rs.uniform(0, .006), y, z + w / 2), (x1, y + rs.uniform(-.002, .002), z + w / 2 + rs.uniform(-.002, .002)), Z, w + 0.008, 0.021 * rs.uniform(.9, 1.1), segs=7, bow=0.002, ragged=(.004, rs.uniform(.008, .022))); z += w
for x, a, b in ((0.128, .014, .012), (0.292, .008, .026)): m.add((x, 0.024, a), (x + rs.uniform(-.012, .012), 0.024, W - b), X, 0.048, 0.022, segs=6, bow=0.003, ragged=(.008, .01))
for h in (0.092, 0.392):                                       # leather straps round the pole
    m.add((-0.019, 0.004, h), (-0.004, 0.021, h), Z, 0.036, 0.005, segs=2, bow=0, kind='latch'); m.add((-0.006, 0.0195, h), (0.108, 0.0185, h + .004), Z, 0.036, 0.005, segs=4, bow=0.001, ragged=(0, .004), kind='latch'); m.add((-0.019, 0.006, h), (-0.014, -0.019, h), Z, 0.036, 0.005, segs=2, bow=0, kind='latch')
m.add((0.292, 0.062, 0.180), (0.297, 0.060, 0.315), X, 0.022, 0.022, segs=5, bow=0.004, rnd=1, kind='latch')      # a stick to lift it by, on two pegs
for h in (0.200, 0.295): m.add((0.293, 0.030, h), (0.295, 0.064, h), X, 0.016, 0.016, segs=1, bow=0, rnd=1, kind='peg')
for x in (0.128, 0.292):
    for h in (.06, .19, .31, .43): m.add((x + rs.uniform(-.01, .01), 0.012, h), (x, 0.0395, h), X, 0.010, 0.010, segs=1, bow=0, rnd=1, kind='peg')
m.finish([((0.0, -0.014, 0.004), (L, 0.034, W - 0.004))])
f = Flap('ClayCompound_LatrineFlapFrame', 52)
for h in (-0.036, W + 0.036): f.add((-0.022, 0.0, h), (0.440, 0.002, h), Z, 0.056, 0.070, segs=8, bow=0.004, ragged=(.004, .0))
f.add((-0.031, 0.004, -0.075), (-0.029, 0.0, W + 0.075), X, 0.020, 0.066, segs=6, bow=0.002)
f.add((0.376, -0.004, -0.030), (0.382, -0.004, W + 0.030), X, 0.016, 0.085, segs=5, bow=0.002)
for h in (-0.002, W + 0.002): f.add((0.0, -0.028, h), (0.372, -0.028, h), Z, 0.022, 0.018, segs=4, bow=0.001)      # what the leaf rests against
f.finish([((-0.022, -0.035, h - 0.028), (0.44, 0.035, h + 0.028)) for h in (-0.036, W + 0.036)])

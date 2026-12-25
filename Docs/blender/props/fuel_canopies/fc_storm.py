"""Does wood or rope come through the roof when the wind moves it? Counts what stands above the cloth in the wind and did not in rest: three LODs, winds from eight sides, three strengths, six moments.
  blender --factory-startup -b --python-exit-code 1 --python fc_storm.py -- Blue|Gray"""
import math, os, sys
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree
sys.dont_write_bytecode = True; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); import fc_wind
n = 'Bamiyan_FuelCanopy_' + sys.argv[-1]; Z = np.load(os.path.join(os.path.expanduser('~'), 'Documents', 'Shashpul_canopies', 'build', n, 'storm.npz')); P, R, names, rest = Z['P'][::2], Z['R'][::2], [str(x) for x in Z['names']], Z['rest']


def above(V, F):
    b = BVHTree.FromPolygons(V.tolist(), F.tolist()); out = np.full(len(P), -1.0)
    for i, (p, r) in enumerate(zip(P, R)):
        h = b.find_nearest(Vector(p), 0.05)
        if h[0] is None: continue
        o = p - np.array(h[0]); m = np.array(h[1]); e = o @ m
        if np.linalg.norm(o - m * e) < 0.004: out[i] = e + r
    return out


for l in range(3):
    V, F, W = Z['V%d' % l], Z['F%d' % l], Z['W%d' % l]; calm = above(V, F) > 0; bad = {}
    for sp in (4, 9, 16):
        for a in range(0, 360, 45 if l == 0 else 90):
            for ph in np.linspace(0, 40, 6 if l == 0 else 3):
                d = math.cos(math.radians(a)), math.sin(math.radians(a)); off = np.array([(lambda o: (o[0], o[2], o[1]))(fc_wind.offset(nm, k, (q[0], q[2], q[1]), d, fc_wind.blow(sp), ph)) for k, (nm, q) in enumerate(zip(names, rest))]); e = above(V + W @ off, F); hit = np.flatnonzero((e > 0.0015) & ~calm)
                for i in hit: bad.setdefault(int(i), []).append((round(float(e[i]) * 1000, 1), sp))
    print('LOD', l, 'points that come through:', len(bad), 'of', len(P), 'worst mm', max([max(x)[0] for x in bad.values()], default=0)); q = P[list(bad)] if bad else np.empty((0, 3))
    for c in sorted({tuple((x / 0.25).round().astype(int)) for x in q})[:14]: print('   near', (np.array(c) * 0.25).tolist())

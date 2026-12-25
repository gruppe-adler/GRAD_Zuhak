"""Layouts of the terrace houses for the clay house pipeline (../clay_houses/ch_*.py with CH_SET=terrace; ch_layout.py loads this file).
Same keys as ch_layout.py. House space as in th_concept.py: x 0..W, y 0 = front (looks down the slope, -Y) .. T, z 0 = living floor = roof of the
house below, -R = stable floor, +R = own roof. The engine files are lifted by ZO: their origin is the front left corner on the stable floor.
What the grid fixes: side planes, back plane, both floors, the roof path (y > GAP). All else may be crooked.
More keys than a compound:
  cell      (W, T): nothing moves on its borders, beams and spouts only stick out of the front
  parapets  (x0, x1, y0, y1, foot z, height)        adds / digs  boxes put in / cut out after the rooms: (x0, x1, y0, y1, z0, z1)
  poles     (a, b, r0, r1, tag, (open end a, open end b))                                          mats  (x0, x1, y0, y1, z)
  spouts    (x, y, z) through the front parapet      skylight (x, y, half width)                   stone  height of the rubble foot, D: up to the living floor
  openings of kind gate: a wide way into the stable without a door
Rooms of kind stable are cut like flat ones, look like the cellars and get their light from probes (dark once a row stands in front)."""
R, T, WALL, SLAB = 3.4, 6.4, 0.5, 0.45
FL, FLOOR_C, CEIL_C, ZO = 0.0, -R, -SLAB, R
PREFIX, STAGE, GROUND, GAP = 'TerraceHouse_', 'Shashpul_terrace_houses', None, 4.55
CT, CB, PH = R - SLAB, 5.9, 0.5                                # ceiling of the living floor, inner face of the back wall, height of the parapets
WIDTH = {'A': 10.0, 'B': 12.0, 'C': 8.0, 'D': 10.0, 'E': 6.0, 'F': 12.0, 'G': 10.0, 'H': 8.0}
D = lambda x, y=0.25, d=(0, -1): (x, y, d, 1.10, 2.10, 0.0, 'door')
SD = lambda x: (x, 0.25, (0, -1), 1.10, 2.10, -R, 'door')
G = lambda x, w=1.5: (x, 0.25, (0, -1), w, 2.15, -R, 'gate')
V = lambda x: (x, 0.25, (0, -1), 0.45, 0.40, -R + 1.6, 'win')
W_ = lambda x, w=0.8, h=0.9, y=0.25, z=0.95: (x, y, (0, -1), w, h, z, 'win')
PX = lambda x, y, z=0.0: (x, y, (1, 0), 1.12, 2.12, z, 'pass')
down = lambda start, d, side: dict(start=start, dir=d, z=0.0, n=17, rise=0.2, run=0.25, w=1.0, head=2.3, solid=1, side=side)      # side: where its wall is, along (-dir y, dir x)


def common(k, **h):
    W = WIDTH[k]; h.setdefault('bodies', [(0, W, 0, T, R, 0.0)]); h.setdefault('parapets', [(0, W, 0, 0.3, R, PH), (0, 0.3, 0.1, GAP, R, PH), (W - 0.3, W, 0.1, GAP, R, PH)]); h.setdefault('niches', [])
    sx = h['socket'][0]; h['bodies'] = [*h['bodies'], (sx - 1.18, sx + 1.18, T - 0.3, T + 1.2, FLOOR_C + 2.62, 0.0)]      # the neck to the tunnel, buried behind the stable
    for q in ('steps', 'bench', 'adds', 'digs', 'poles', 'mats', 'posts', 'headers', 'soot'): h.setdefault(q, [])
    lo, hi = h.pop('flush', (0, 4.3) if k == 'D' else (0, 0)); mud = lambda a, b, y, z: [(a, b, y, 0.3, -0.13, z)] if b - a > 0.1 else []      # mud fillet: closes the joint to the roof this front stands on; lower where one walks over it
    h['adds'] = [*h['adds'], *mud(0.02, lo, -0.09, 0.11), *mud(hi or 0.02, W - 0.02, -0.09, 0.11), *mud(lo + 0.02 if not lo else lo, hi, -0.07, -0.01)]
    h.update(cell=(W, T), gaps=[], base=-6.0, deep=0.95, taper=0.0, rd=0.07, lift=[(-1, W + 1, -1, T + 1, 0.0)], walk=[(0.35, 5.45, R), (W / 2, 5.45, R), (W - 0.35, 5.45, R)]); return h


HOUSES = {}
# A -- plain farmhouse over one wide stable: living room with a bench, kitchen
HOUSES['A'] = common('A', title='Stable house', seed=6101, tint=(1.0, 0.95, 0.88), style='a', stone=0.95,
    rooms={'living': (0.5, 6.6, 0.5, CB, 0.0, CT, 'flat'), 'kitchen': (6.95, 9.5, 0.5, CB, 0.0, CT, 'flat'), 'stable': (0.5, 9.5, 0.5, CB, -R, -SLAB, 'stable')},
    openings=[D(5.0), W_(2.4), W_(8.1, 0.7, 0.8), PX(6.775, 3.4), G(7.6), V(2.0), V(4.4)],
    niches=[(5.75, CB, (0, 1), 0.95, 0.7, 0.85, 0.25), (0.5, 2.9, (-1, 0), 1.05, 0.6, 0.7, 0.24), (9.5, 3.6, (1, 0), 0.95, 0.75, 0.75, 0.25), (9.5, 5.0, (1, 0), 1.05, 0.5, 0.6, 0.23), (9.5, 2.6, (1, 0), -R + 1.05, 0.55, 0.5, 0.25)],
    stairs=[down((4.85, 5.4), (-1, 0), -1)], bench=[(0.45, 1.25, 0.45, 3.6, 0.62)],
    adds=[(0.3, 1.2, 1.2, 4.1, -R - 0.3, -R + 0.62), (1.55, 5.0, 4.62, 4.84, -0.2, 0.38)], digs=[(0.62, 1.03, 1.36, 3.94, -R + 0.33, -R + 0.9)],      # the manger, a low mud wall along the stair hole
    socket=(8.0, 7.25, (0, 1)), beams={'living': 'y', 'kitchen': 'y', 'stable': 'y'}, props=[(3.3, 2.9), (6.4, 2.9)], soot=[(9.0, 1.1, 1.1)], spouts=[(3.6, 0.0, R), (8.9, 0.0, R)])
# B -- open veranda across two thirds of the front, living room and kitchen behind it, a separate winter room over the stair
HOUSES['B'] = common('B', title='Veranda house', seed=6203, tint=(0.95, 0.90, 0.84), style='b', stone=0.65,
    rooms={'winter': (0.5, 4.1, 0.5, CB, 0.0, CT, 'flat'), 'living': (4.6, 8.3, 2.8, CB, 0.0, CT, 'flat'), 'kitchen': (8.65, 11.5, 2.8, CB, 0.0, CT, 'flat'), 'veranda': (4.6, 11.5, 0.0, 2.3, 0.0, CT, 'porch'),
           'stable': (0.5, 4.1, 0.5, CB, -R, -SLAB, 'stable'), 'stable2': (4.6, 11.5, 0.5, CB, -R, -SLAB, 'stable')},
    openings=[D(6.1, 2.55), D(9.6, 2.55), W_(2.8, 1.0), W_(7.45, 0.75, 0.85, 2.55), PX(4.35, 4.0), PX(4.35, 1.5, -R), G(9.2, 1.45), V(2.7), V(7.4)],
    niches=[(5.5, CB, (0, 1), 0.95, 0.8, 0.85, 0.25), (6.8, CB, (0, 1), 1.05, 0.5, 0.6, 0.23), (3.0, CB, (0, 1), 1.0, 0.65, 0.75, 0.24), (9.6, CB, (0, 1), 1.0, 0.75, 0.7, 0.25), (11.5, 3.6, (1, 0), 1.05, 0.5, 0.55, 0.23), (11.5, 4.2, (1, 0), -R + 1.0, 0.6, 0.5, 0.25)],
    stairs=[down((1.0, 5.15), (0, -1), -1)], bench=[(2.6, 4.12, 0.45, 1.25, 0.60), (4.55, 5.25, 4.75, 5.95, 0.60)], adds=[(1.56, 1.78, 1.75, 5.0, -0.2, 0.38), (4.4, 5.35, 3.5, 5.6, -R - 0.3, -R + 0.6)], digs=[(4.72, 5.18, 3.66, 5.44, -R + 0.32, -R + 0.9)],
    posts=[(x, 0.22, 0.0, 2.52) for x in (4.95, 6.9, 9.0, 11.15)], headers=[((4.3, 0.22, 2.60), (8.2, 0.23, 2.60), 0.085), ((7.8, 0.24, 2.59), (11.8, 0.22, 2.60), 0.08)], open={'veranda': (-1,)},
    poles=[((a, 0.2, 0.86), (b, 0.21, 0.84), 0.034, 0.028, 'rail', (False, False)) for a, b in ((4.9, 5.55), (6.85, 9.05), (8.95, 11.5))] + [((a + (b - a) * (i + 0.5) / n + 0.02 * (-1) ** i, 0.2, -0.05), (a + (b - a) * (i + 0.5) / n, 0.2, 0.85), 0.021, 0.017, 'rail', (False, False)) for a, b, n in ((4.9, 5.55, 3), (6.95, 8.95, 9), (9.05, 11.1, 9)) for i in range(n)],
    socket=(7.2, 7.25, (0, 1)), beams={'winter': 'y', 'living': 'y', 'kitchen': 'y', 'veranda': 'y', 'stable': 'x', 'stable2': 'y'}, props=[(7.6, 3.0), (9.7, 3.4)], soot=[(11.0, 5.3, 1.1), (3.7, 5.4, 0.7)], spouts=[(1.9, 0.0, R), (10.1, 0.0, R)])
# C -- narrow: one tall room under a stepped timber skylight, five posts, benches round it; way in beside the stair
HOUSES['C'] = common('C', title='Skylight house', seed=6317, tint=(1.03, 0.93, 0.80), style='a', stone=1.15,
    rooms={'living': (0.5, 5.3, 0.5, CB, 0.0, CT, 'flat'), 'entry': (5.65, 7.5, 0.5, CB, 0.0, CT, 'flat'), 'stable': (0.5, 3.5, 0.5, CB, -R, -SLAB, 'stable'), 'stable2': (4.05, 7.5, 0.5, CB, -R, -SLAB, 'stable')},
    openings=[D(6.35), W_(2.2, 0.6, 0.7, z=1.15), PX(5.475, 1.45), PX(3.775, 2.4, -R), SD(4.75), V(2.2)],
    niches=[(1.4, CB, (0, 1), 1.05, 0.6, 0.7, 0.24), (2.9, CB, (0, 1), 1.0, 0.85, 0.85, 0.25), (4.4, CB, (0, 1), 1.05, 0.5, 0.65, 0.23), (0.5, 2.0, (-1, 0), 1.0, 0.65, 0.7, 0.24), (0.5, 4.6, (-1, 0), -R + 1.0, 0.6, 0.5, 0.25)],
    stairs=[down((7.0, 5.15), (0, -1), 1)], bench=[(0.45, 1.35, 0.45, 5.95, 0.64), (1.2, 5.15, 4.35, 5.95, 0.64)], adds=[(6.24, 6.44, 1.95, 4.95, -0.2, 0.34)],
    posts=[(x, y, 0.0, 2.52) for x, y in ((1.85, 1.35), (4.15, 1.35), (1.85, 3.9), (4.15, 3.9), (4.15, 2.6))], headers=[((0.3, 1.35, 2.60), (5.5, 1.36, 2.60), 0.085), ((0.3, 3.9, 2.60), (5.5, 3.9, 2.60), 0.085)],
    skylight=(2.95, 2.6, 0.62), socket=(2.1, 7.25, (0, 1)), beams={'living': 'y', 'entry': 'x', 'stable': 'y', 'stable2': 'y'}, props=[(2.3, 2.9)], soot=[(2.95, 2.6, 1.0)], spouts=[(5.2, 0.0, R)])
# D -- rubble stone below, timber courses in the clay above, a terrace of its own cut out of the front corner, a shade roof on top
_lace = []
for z in (-2.55, -1.55, -0.62): _lace += [(a, b, z) for a, b in {-2.55: ((-.02, 6.8), (8.0, 10.02)), -1.55: ((-.02, 1.85), (2.55, 4.25), (4.95, 6.8), (8.0, 10.02))}.get(z, ((-.02, 10.02),))]
HOUSES['D'] = common('D', title='Timber house', seed=6421, tint=(0.96, 0.92, 0.87), style='b', stone=3.3,
    bodies=[(0, 10, 0, T, 0.0, 0.0), (0, 10, 2.4, T, R, 0.0), (4.2, 10, 0, T, R, 0.0)],
    parapets=[(4.2, 10, 0, 0.3, R, PH), (4.2, 4.5, 0.1, 2.6, R, PH), (0, 4.4, 2.4, 2.7, R, PH), (0, 0.3, 2.5, GAP, R, PH), (9.7, 10, 0.1, GAP, R, PH), (0, 0.3, 0, 2.5, 0.0, 0.55), (0.1, 2.25, 0, 0.3, 0.0, 0.55), (3.6, 4.3, 0, 0.3, 0.0, 0.55)],
    rooms={'back': (0.5, 4.35, 2.9, CB, 0.0, CT, 'flat'), 'living': (4.7, 9.5, 0.5, CB, 0.0, CT, 'flat'), 'stable': (0.5, 9.5, 0.5, CB, -R, -SLAB, 'stable')},
    openings=[D(4.45, 1.45, (-1, 0)), D(3.1, 2.65), W_(1.3, y=2.65), W_(5.95), W_(8.2), PX(4.525, 4.0), SD(7.4), V(2.2), V(4.6)],
    niches=[(1.2, CB, (0, 1), 1.0, 0.8, 0.8, 0.25), (2.7, CB, (0, 1), 1.05, 0.5, 0.65, 0.23), (9.5, 3.7, (1, 0), 1.0, 0.7, 0.75, 0.25), (0.5, 4.2, (-1, 0), 1.05, 0.55, 0.65, 0.23), (4.3, CB, (0, 1), -R + 1.0, 0.6, 0.5, 0.25)],
    stairs=[down((5.2, 5.4), (1, 0), 1)], bench=[(0.45, 1.25, 3.0, 5.95, 0.62), (4.65, 5.2, 0.45, 1.0, 0.0)][:1], adds=[(5.35, 8.5, 4.62, 4.84, -0.2, 0.38)],
    posts=[(x, y, R - 0.1, R + 2.15) for x, y in ((6.1, 0.75), (9.25, 0.75), (6.1, 3.75), (9.25, 3.75))], headers=[((5.65, 0.75, R + 2.24), (9.75, 0.76, R + 2.22), 0.06), ((5.65, 3.75, R + 2.2), (9.72, 3.74, R + 2.24), 0.06)],
    poles=[((a, 0.02, z), (b, 0.015, z + 0.01), 0.062, 0.058, 'beam', (False, False)) for a, b, z in _lace] + [((a, 0.02, z), (b, 0.015, z), 0.058, 0.055, 'beam', (False, False)) for z, s in ((0.62, ((4.2, 10.02),)), (1.55, ((4.2, 5.45), (6.45, 7.7), (8.7, 10.02))), (2.45, ((4.2, 10.02),))) for a, b in s]
        + [((a, 2.42, z), (b, 2.415, z), 0.058, 0.055, 'beam', (False, False)) for z, s in ((0.62, ((-.02, 2.45), (3.75, 4.3))), (1.55, ((-.02, 0.8), (1.8, 2.45), (3.75, 4.3))), (2.45, ((-.02, 4.3),))) for a, b in s] + [((4.22, a, z), (4.215, b, z), 0.058, 0.055, 'beam', (False, False)) for z, s in ((0.62, ((-.02, 0.8), (2.1, 2.5))), (1.55, ((-.02, 0.8), (2.1, 2.5))), (2.45, ((-.02, 2.5),))) for a, b in s]
        + [((x, 0.35, R + 2.31), (x + 0.03, 4.12, R + 2.32), 0.032, 0.025, 'rail', (True, True)) for x in (5.8, 6.45, 7.1, 7.75, 8.4, 9.05, 9.6)],
    mats=[(5.72, 9.68, 0.42, 4.05, R + 2.365)], socket=(2.0, 7.25, (0, 1)), beams={'back': 'y', 'living': 'y', 'stable': 'y'}, props=[(3.2, 2.6), (6.6, 2.7)], soot=[(9.0, 2.4, 1.1)], spouts=[(7.1, 0.0, R), (1.9, 2.4, R)])
# E -- narrow tower: a third floor over the front of the roof, its door opens on the path across the roofs
Z3 = R + 2.98
HOUSES['E'] = common('E', title='Tower house', seed=6521, tint=(0.99, 0.94, 0.86), style='b', stone=1.7,
    bodies=[(0, 6, 0, T, R, 0.0), (0, 6, 0, 4.4, Z3, 0.0)], parapets=[(0, 6, 0, 0.3, Z3, 0.42), (0, 0.3, 0.1, 4.3, Z3, 0.42), (5.7, 6, 0.1, 4.3, Z3, 0.42), (0, 6, 4.1, 4.4, Z3, 0.36)],
    rooms={'living': (0.5, 5.5, 0.5, CB, 0.0, CT, 'flat'), 'upper': (0.5, 5.5, 0.5, 3.9, R, R + 2.52, 'flat'), 'stable': (0.5, 5.5, 0.5, CB, -R, -SLAB, 'stable')},
    openings=[D(1.5), W_(3.35, 0.65, 0.75), D(1.7, 4.15, (0, 1))[:5] + (R, 'door'), W_(1.65, 0.7, 0.85, z=R + 0.85), W_(4.1, 0.95, 0.95, z=R + 0.8), SD(3.3), V(4.9)],
    niches=[(1.2, CB, (0, 1), 1.0, 0.75, 0.8, 0.25), (2.7, CB, (0, 1), 1.05, 0.55, 0.65, 0.23), (0.5, 3.0, (-1, 0), 0.95, 0.6, 0.75, 0.24), (0.5, 2.0, (-1, 0), R + 0.95, 0.8, 0.75, 0.24), (5.5, 2.3, (1, 0), R + 1.0, 0.6, 0.65, 0.24), (0.5, 3.6, (-1, 0), -R + 1.0, 0.6, 0.5, 0.25)],
    stairs=[down((5.0, 5.15), (0, -1), 1)], bench=[(0.45, 1.25, 3.75, 5.95, 0.62)], adds=[(4.24, 4.44, 1.95, 4.95, -0.2, 0.34), (3.6, 5.6, 0.45, 1.2, R - 0.2, R + 0.4)],
    socket=(2.0, 7.25, (0, 1)), beams={'living': 'y', 'upper': 'y', 'stable': 'y'}, props=[(2.6, 3.1)], soot=[(5.0, 1.1, 1.0)], spouts=[(5.0, 0.0, Z3), (0.9, 0.0, Z3)])
# F -- two wings round a small open court, one room across the back
HOUSES['F'] = common('F', title='Courtyard house', seed=6607, tint=(1.02, 0.94, 0.84), style='a', stone=0.8, flush=(4.2, 8.2),
    bodies=[(0, 12, 0, T, 0.0, 0.0), (0, 12, 3.2, T, R, 0.0), (0, 4.2, 0, T, R, 0.0), (8.2, 12, 0, T, R, 0.0)],
    parapets=[(0, 4.2, 0, 0.3, R, PH), (8.2, 12, 0, 0.3, R, PH), (3.9, 4.2, 0.1, 3.4, R, PH), (8.2, 8.5, 0.1, 3.4, R, PH), (4.0, 8.4, 3.2, 3.5, R, PH), (0, 0.3, 0.1, GAP, R, PH), (11.7, 12, 0.1, GAP, R, PH), (4.1, 5.35, 0, 0.3, 0.0, 0.6), (7.05, 8.3, 0, 0.3, 0.0, 0.6)],
    rooms={'hall': (4.2, 8.2, 3.7, CB, 0.0, CT, 'flat'), 'winter': (0.5, 3.7, 0.5, CB, 0.0, CT, 'flat'), 'kitchen': (8.7, 11.5, 0.5, CB, 0.0, CT, 'flat'), 'stable': (0.5, 4.1, 0.5, CB, -R, -SLAB, 'stable'), 'stable2': (4.6, 11.5, 0.5, CB, -R, -SLAB, 'stable')},
    openings=[D(6.6, 3.45), D(8.45, 1.75, (-1, 0)), W_(5.1, 0.75, 0.85, 3.45), W_(2.3, 0.85, 0.95), W_(10.2, 0.7, 0.8), PX(3.95, 4.75), PX(8.45, 4.75), PX(4.35, 1.5, -R), G(10.0, 1.45), V(2.7), V(7.6)],
    niches=[(5.3, CB, (0, 1), 0.95, 0.85, 0.85, 0.25), (7.1, CB, (0, 1), 1.05, 0.55, 0.65, 0.23), (2.9, CB, (0, 1), 1.0, 0.65, 0.75, 0.24), (11.5, 4.3, (1, 0), 1.0, 0.7, 0.7, 0.25), (11.5, 3.2, (1, 0), 1.05, 0.5, 0.6, 0.23), (11.5, 4.0, (1, 0), -R + 1.0, 0.6, 0.5, 0.25)],
    stairs=[down((1.0, 5.15), (0, -1), -1)], bench=[(2.3, 3.72, 0.45, 1.2, 0.60)], adds=[(1.56, 1.78, 1.75, 5.0, -0.2, 0.38), (4.25, 5.0, 2.55, 3.25, -0.2, 0.42), (4.4, 5.35, 3.5, 5.6, -R - 0.3, -R + 0.6)], digs=[(4.72, 5.18, 3.66, 5.44, -R + 0.32, -R + 0.9)],
    socket=(7.2, 7.25, (0, 1)), beams={'winter': 'y', 'hall': 'y', 'kitchen': 'y', 'stable': 'x', 'stable2': 'y'}, props=[(7.4, 3.0), (9.6, 3.4)], soot=[(11.0, 5.3, 1.1)], spouts=[(1.9, 0.0, R), (10.4, 0.0, R)])
# G -- a stair of its own up the side to the roof, and up there a summer room, open towards the path
ZS = R + 2.95
HOUSES['G'] = common('G', title='Roof house', seed=6701, tint=(0.94, 0.91, 0.86), style='a', stone=1.3, flush=(0, 1.5),
    bodies=[(0, 10, 0, T, 0.0, 0.0), (1.5, 10, 0, T, R, 0.0), (0, 10, 5.3, T, R, 0.0), (5.2, 10, 0, 4.4, ZS, 0.0)],
    parapets=[(1.5, 5.3, 0, 0.3, R, PH), (1.5, 1.8, 0.1, 4.7, R, PH), (5.2, 10, 0, 0.3, ZS, 0.3), (5.2, 5.5, 0.1, 4.3, ZS, 0.3), (9.7, 10, 0.1, 4.3, ZS, 0.3)],
    rooms={'living': (2.0, 6.2, 0.5, CB, 0.0, CT, 'flat'), 'kitchen': (6.55, 9.5, 0.5, CB, 0.0, CT, 'flat'), 'loggia': (5.65, 9.6, 0.45, 4.4, R, R + 2.55, 'porch'), 'stable': (0.5, 9.5, 0.5, CB, -R, -SLAB, 'stable')},
    openings=[D(4.6), W_(3.0, 0.75, 0.85), W_(8.1, 0.75, 0.8), PX(6.375, 2.7), SD(2.9), V(8.3), V(5.4)],
    niches=[(2.0, 2.4, (-1, 0), 1.0, 0.8, 0.8, 0.25), (2.0, 3.7, (-1, 0), 1.05, 0.5, 0.65, 0.23), (9.5, 3.0, (1, 0), 0.95, 0.75, 0.75, 0.25), (8.2, CB, (0, 1), 1.0, 0.7, 0.75, 0.25), (9.5, 3.4, (1, 0), -R + 1.0, 0.6, 0.5, 0.25)],
    stairs=[down((5.95, 5.4), (-1, 0), -1), dict(start=(0.87, 1.1), dir=(0, 1), z=0.0, n=17, rise=0.2, run=0.25, w=1.25, head=2.4, up=1, out=1)], bench=[(1.95, 2.75, 0.45, 2.0, 0.60)],
    adds=[(2.7, 6.1, 4.62, 4.84, -0.2, 0.38), (5.6, 6.35, 0.4, 3.6, R - 0.2, R + 0.42), (0.0, 0.25, 0.1, 1.4, -0.3, 0.75)] + [(0.0, 0.25, 1.3 + 0.8 * i, 2.2 + 0.8 * i, -0.3, 0.95 + 0.64 * i) for i in range(5)],
    digs=[(6.65, 7.6, -0.3, 0.7, R + 0.85, R + 1.95), (8.25, 9.1, -0.3, 0.7, R + 0.9, R + 1.9)], posts=[(x, 4.18, R, R + 2.12) for x in (6.3, 7.7, 9.05)], headers=[((5.3, 4.18, R + 2.2), (9.95, 4.19, R + 2.2), 0.08)], open={'loggia': (1,)},
    socket=(2.0, 7.25, (0, 1)), beams={'living': 'y', 'kitchen': 'y', 'loggia': 'y', 'stable': 'y'}, props=[(3.4, 2.8), (6.6, 2.7)], soot=[(9.0, 5.3, 1.1)], spouts=[(3.4, 0.0, R), (7.8, 0.0, ZS)])
# H -- its front corner is a round tower that ends as a lookout on the roof
HOUSES['H'] = common('H', title='Round corner house', seed=6803, tint=(1.0, 0.92, 0.82), style='b', stone=2.1, flush=(0, 2.0),
    bodies=[(0, 8, 0, T, 0.0, 0.0), (2.2, 8, 0, T, R, 0.0), (0, 8, 2.2, T, R, 0.0)], rounds=[(2.2, 2.2, 2.2, R, 1.05)], parapets=[(2.2, 8, 0, 0.3, R, PH), (0, 0.3, 2.2, GAP, R, PH), (7.7, 8, 0.1, GAP, R, PH)],
    rooms={'living': (1.15, 4.7, 0.8, CB, 0.0, CT, 'flat'), 'entry': (5.1, 7.5, 0.5, CB, 0.0, CT, 'flat'), 'stable': (0.5, 7.5, 0.5, CB, -R, -SLAB, 'stable')},
    openings=[D(5.75), W_(3.35, 0.75, 0.85, 0.4), PX(4.9, 2.3), G(2.6, 1.4), V(5.3)],
    niches=[(1.15, 2.4, (-1, 0), 0.95, 0.75, 0.8, 0.3), (1.15, 4.0, (-1, 0), 1.0, 0.9, 0.85, 0.35), (2.0, CB, (0, 1), 1.05, 0.55, 0.65, 0.23), (3.6, CB, (0, 1), 0.95, 0.8, 0.8, 0.25), (0.5, 3.8, (-1, 0), -R + 1.0, 0.6, 0.5, 0.25)],
    stairs=[down((7.0, 5.15), (0, -1), 1)], bench=[(1.1, 1.85, 3.0, 5.95, 0.60)], adds=[(6.24, 6.44, 1.95, 4.95, -0.2, 0.34)],
    socket=(2.1, 7.25, (0, 1)), beams={'living': 'y', 'entry': 'x', 'stable': 'y'}, props=[(2.6, 3.4), (4.6, 2.6)], soot=[(4.2, 5.3, 1.0)], spouts=[(4.6, 0.0, R)])
import th_decay
for _k in 'ABCDEFGH': th_decay.plan(_k, HOUSES[_k], WIDTH[_k], T, R)
# the same houses without the way into the tunnels: nothing sticks out at the back, the stable's back wall is whole
for _k in 'ABCDEFGH': HOUSES[_k + '_Closed'] = {**HOUSES[_k], 'closed': 1, 'socket': (60.0, 60.0, (0, 1)), 'bodies': HOUSES[_k]['bodies'][:-1]}; WIDTH[_k + '_Closed'] = WIDTH[_k]
for _k in 'EFGH': del HOUSES[_k]                              # with a tunnel only when one is asked for
# stairs laid by hand: no two steps alike. A flight = steps (foot x, y, direction, distance of the edge, end of the flight, left, right, top, how much the edge is askew, how far the middle is worn)
import math as _m, random as _rnd


def flight(seed, x, y, d, n, length, w0, w1, z0=0.0, z1=R, end=None, rest=None, fan=0.0):
    q = _rnd.Random(seed); ru, ri = [q.uniform(0.72, 1.32) for _ in range(n)], [q.uniform(0.74, 1.24) for _ in range(n)]; a = length / sum(ru); 
    for _ in range(9): m = 0.236 * sum(ri) / (z1 - z0); ri = [min(v, m) for v in ri]      # no step higher than 24 cm
    b = (z1 - z0) / sum(ri); s, z, out = 0.0, z0, []
    for i in range(n):
        z += ri[i] * b; f = fan * max(0.0, 1 - i / (n * 0.7)) ** 1.5
        out.append((x, y, d, s, end or length + 0.9, w0 - f + q.uniform(0, 0.09) * (w0 != 0), w1 + f - q.uniform(0, 0.09) * (w1 != 2), z, q.uniform(-0.075, 0.075), q.uniform(0.008, 0.045))); s += ru[i] * a
        if rest and i == rest[0]: s += rest[1]
    return out


def at_(t, s, w):                                             # point of a flight: s along it, w across
    x, y, d = t[:3]; q = (1, 0) if d[1] else (0, -1); return (x + d[0] * s + q[0] * w, y + d[1] * s + q[1] * w)


def slabs(ts, seed, share=0.8, w0=None, size=(0.34, 0.85)):
    """flat stones let into the treads: (x, y, half length, half depth, turn, top, number)"""
    q = _rnd.Random(seed); out = []
    for t, n in zip(ts, ts[1:] + [None]):
        dep = min((n[3] if n and n[2] == t[2] else t[3] + 0.7) - t[3], 0.7); w = (t[5] if w0 is None else w0) + q.uniform(0.02, 0.22)
        while w < t[6] - size[0] * 0.9:
            l = min(q.uniform(*size), t[6] - 0.04 - w)
            if q.random() < share and l > size[0] * 0.75:       # along the askew edge, a finger's width over it
                hd, e = dep * q.uniform(0.42, 0.50), lambda v: t[3] + t[8] * (2 * (v - t[5]) / (t[6] - t[5]) - 1); a, b = (at_(t, e(v), v) for v in (w, w + l)); x, y = at_(t, e(w + l / 2) + hd - q.uniform(0.005, 0.035), w + l / 2)
                out.append((x, y, l / 2, hd, _m.atan2(b[1] - a[1], b[0] - a[0]) + q.uniform(-0.05, 0.05), t[7] + q.uniform(0.008, 0.028), len(out)))
            w += l + q.uniform(0.02, 0.10)
    return out


def logs(ts, seed):
    """a pole along the edge of every step, pegged at both ends"""
    q = _rnd.Random(seed); out = []
    for t in ts:
        r = q.uniform(0.045, 0.068); a, b = at_(t, t[3] - t[8] + 0.035, t[5] - 0.02), at_(t, t[3] + t[8] + 0.035, t[6] + 0.02); z = t[7] - r + 0.012; out.append(((*a, z + q.uniform(-.012, .012)), (*b, z + q.uniform(-.012, .012)), r, r * q.uniform(.8, .95), (True, True)))
        for w in (t[5] + 0.22, t[6] - 0.25): p = at_(t, t[3] + 0.035 - r - 0.018, w + q.uniform(-.06, .06)); out.append(((*p, t[7] - 0.3), (*p, t[7] - q.uniform(0.0, 0.035)), 0.021, 0.018, (False, True)))
    return out


def rail(ts, seed, w, s1, z1=R, h=0.93):
    """crooked poles: posts let into the steps, a handrail and a thinner one below it"""
    q = _rnd.Random(seed); s, P = ts[0][3] + 0.16, []
    while s < s1 + 0.1: k = [t for t in ts if t[3] <= s - 0.05] or ts[:1]; P.append((at_(ts[0], min(s, s1), w + q.uniform(-.02, .02)), k[-1][7])); s += q.uniform(0.95, 1.25)
    out = [((*p, z - 0.3), (p[0] + q.uniform(-.04, .04), p[1] + q.uniform(-.04, .04), z + h + q.uniform(0.0, 0.11)), 0.043, 0.034, (False, True)) for p, z in P]
    for hh, rr in ((h - 0.05, 0.033), (h * 0.5, 0.025)):
        for (p, z), (p2, z2) in zip(P, P[1:]):
            d = [(b - a) for a, b in zip((*p, z), (*p2, z2))]; e = [q.uniform(0.05, 0.14) for _ in (0, 1)]; side = 0.045 * (1 if q.random() < .5 else -1); u = (0, side) if ts[0][2][0] else (side, 0)
            if hh < h * 0.6 and p == P[len(P) // 2][0]:              # the lower rail is broken here: a stump on either side, one hangs
                f = lambda k, dz: (p[0] + d[0] * k + u[0], p[1] + d[1] * k + u[1], z + hh + d[2] * k + dz); out += [(f(-e[0], 0), f(0.30, -0.05), rr, rr * 0.9, (True, True)), (f(0.74, -0.30), f(1 + e[1], 0.01), rr, rr * 0.8, (True, True))]; continue
            out.append(((p[0] - d[0] * e[0] + u[0], p[1] - d[1] * e[0] + u[1], z + hh - d[2] * e[0]), (p2[0] + d[0] * e[1] + u[0], p2[1] + d[1] * e[1] + u[1], z2 + hh + d[2] * e[1] + q.uniform(-.03, .03)), rr, rr * 0.8, (True, True)))
    ropes.setdefault(seed, []).extend(((*p, z + hh), (0, 0, 1), tuple(b - a for a, b in zip((*(P[i - 1] if i else P[i])[0], (P[i - 1] if i else P[i])[1]), (*(P[i + 1] if i + 1 < len(P) else P[i])[0], (P[i + 1] if i + 1 < len(P) else P[i])[1])))) for i, (p, z) in enumerate(P) for hh in (h - 0.05, h * 0.5))
    return out


ropes = {}                                                      # lashings of the rails, by the rail's seed: where, direction of the post, direction of the rail
# loose pieces (th_parts.py). Heights from their own foot; blocks = boxes of clay or stone, fixed = side planes that touch a neighbour
_piece = lambda title, seed, blocks, **h: dict(title=title, seed=seed, tint=(0.98, 0.94, 0.88), rooms={}, openings=[], socket=(60.0, 60.0, (1, 0)), soot=[], niches=[], bodies=[(min(b[0] for b in blocks), max(b[1] for b in blocks), min(b[2] for b in blocks), max(b[3] for b in blocks), max(b[5] for b in blocks), 0.0)], blocks=blocks, **h)
_low = lambda *b: [(*b, -9, 0.02)]                                # what the flights stand on
_FL = {'Lane': flight(11, 0, 0, (0, 1), 17, 4.75, 0, 2, end=T), 'LaneRest': flight(23, 0, 0, (0, 1), 15, 4.45, 0, 2, end=T, rest=(7, 1.05)), 'LaneGutter': flight(37, 0, 0, (0, 1), 19, 5.2, 0.46, 2, end=T),
      'Front': flight(41, 0, 0, (1, 0), 17, 4.7, -0.06, 1.45, end=6.3), 'FrontR': flight(53, 6.3, 0, (-1, 0), 15, 4.6, -0.06, 1.38, end=6.3), 'FrontWide': flight(71, 1.3, -5.6, (0, 1), 16, 4.5, -0.80, 0.80, end=5.66, fan=0.6),
      'FrontCorner': flight(61, 0, -3.35, (0, 1), 9, 2.15, 0.05, 1.45, z1=1.82, end=3.41, fan=0.12) + flight(62, 1.45, 0, (1, 0), 8, 2.0, -0.06, 1.42, z0=1.82, end=3.2)}
for _k in ('Lane', 'LaneGutter', 'FrontWide', 'FrontCorner'): _FL[_k] = [(*t[:9], t[9] * 0.25) for t in _FL[_k]]      # slabs lie level, mud up to their edge
_st = lambda k, title, seed, blocks, tint, stone, **h: {**_piece(title, seed, blocks, deep=R + 0.95 if k[0] == 'L' else 2.8, fixed=(0.0, 2.0) if k[0] == 'L' else (None, None), stone=stone, treads=_FL[k], **{'patches': [], 'tris': 17000 if k in ('Lane', 'FrontWide') else 12000, 'vox': 0.03 if k[0] == 'L' else 0.028, **h}), 'tint': tint}
# every stair of another make and another clay. stone: 99 = rubble all over, 0.01 = clay, only the slabs are stone. ramps (x, y, direction, from, to, left, right, z, z, end): slopes beside the steps
EXTRA = {'Lane': _st('Lane', 'stair lane, clay with stone slabs', 6533, _low(0, 2, 0.1, T), (1.0, 0.95, 0.88), 0.01, slabs=slabs(_FL['Lane'], 5), walk=[(1.0, 0.05), (1.0, 6.3)]),
         'LaneRest': _st('LaneRest', 'stair lane edged with poles, a rail, a place to rest', 7013, _low(0, 2, 0.1, T) + [(1.52, 2, 2.75, 3.8, -9, 2.25)], (0.88, 0.83, 0.76), None, poles=logs(_FL['LaneRest'], 6) + rail(_FL['LaneRest'], 7, 0.13, 5.6), walk=[(0.8, 0.05), (0.8, 6.3)]),
         'LaneGutter': _st('LaneGutter', 'stair lane of rubble with a channel for the rain', 7027, _low(0, 2, 0.1, T), (0.94, 0.94, 0.93), 99, slabs=slabs(_FL['LaneGutter'], 21, 0.96, size=(0.17, 0.46)), ramps=[(0, 0, (0, 1), 0.1, 5.3, 0.1, 0.55, -0.14, R - 0.12, T), (0, 0, (0, 1), 0.1, 5.3, 0, 0.13, 0.02, R + 0.03, T)], walk=[(1.25, 0.05), (1.25, 6.3)]),
         'Front': _st('Front', 'front stair, pale clay with a side wall', 6619, _low(0.05, 6.3, -1.4, 0.06), (1.16, 1.14, 1.09), None, ramps=[(0, 0, (1, 0), 0.15, 4.75, 1.20, 1.46, 0.72, R + 0.74, 6.3)], walk=[(0.05, -0.6), (6.1, -0.6)]),
         'FrontR': _st('FrontR', 'front stair of dark earth and logs, comes up from the right', 6637, _low(0, 6.25, -1.36, 0.06), (0.76, 0.71, 0.65), None, poles=logs(_FL['FrontR'], 8), walk=[(6.25, -0.75), (0.2, -0.75)]),
         'FrontCorner': _st('FrontCorner', 'front stair that turns a corner, red clay and a rail', 7039, _low(0.1, 4.6, -1.4, 0.06) + _low(0.1, 1.45, -3.25, -1.3), (1.10, 0.83, 0.68), 0.01, tris=15000, slabs=slabs(_FL['FrontCorner'][:9], 9, 0.35), poles=rail(_FL['FrontCorner'][9:], 10, 1.33, 3.1) + rail(_FL['FrontCorner'][:9], 12, 0.16, 2.1), walk=[(0.75, -3.3), (0.75, -0.8), (4.4, -0.7)]),
         'FrontWide': _st('FrontWide', 'straight stair of big slabs, wide at the foot', 7043, _low(0.55, 2.05, -5.3, 0.06), (1.05, 0.98, 0.90), 99, slabs=slabs(_FL['FrontWide'], 13, 1.0), walk=[(1.3, -5.5), (1.3, -0.1)]),
         'Kerb': _piece('low wall for a roof edge', 6703, [(0, 0.28, 0, 1.9, -0.25, 0.42)], fixed=(None, None), deep=0.6, stone=None, tris=1600, vox=0.02, worn=0.40, rd=0.08),
         'Pier': _piece('end of a parapet', 6793, [(0, 0.42, 0, 0.62, -0.25, 0.80)], fixed=(None, None), deep=0.6, stone=None, tris=1200, vox=0.02, worn=0.76, rd=0.10)}
# what an upper house stands on where the ground is lower than its floor: 7.4 m of rubble wall, a little wider with every course. Origin as the house's
for _n, (_k, _s) in enumerate({'A': 6907, 'B': 6911, 'C': 6917, 'D': 6947, 'E': 6949, 'F': 6959, 'G': 6961, 'H': 6967}.items()):
    EXTRA['Base_' + _k] = {**_piece('foundation of house ' + _k, _s, [(-0.05 - 0.004 * i, WIDTH[_k] + 0.05 + 0.004 * i, -0.05 - 0.016 * i, T + 0.05 + 0.016 * i, -9, -0.30 - 0.5 * i) for i in range(14)], fixed=(-0.05, WIDTH[_k] + 0.05), deep=7.4, stone=99, tris=11000, vox=0.036, rd=0.07), 'tint': HOUSES[_k + '_Closed']['tint']}
    _q = _rnd.Random(_s + 5); _W = WIDTH[_k]; _P = []           # timber laced into the rubble: long poles along the courses, the ends of the ties between them
    for _z in (-1.55, -3.35, -5.2):
        _o = 0.016 * -_z / 0.5; _a = 0.0
        while _a < _W:
            _b = min(_W + 0.04, _a + _q.uniform(2.6, 4.4)); _P.append(((_a - 0.05, -0.05 - _o + 0.01, _z + _q.uniform(-.04, .04)), (_b, -0.05 - _o + 0.012, _z + _q.uniform(-.04, .04)), 0.082, 0.066, (True, True))); _a = _b - _q.uniform(0.0, 0.25) if _b < _W else _W
        for _x, _n in ((0.0, -1), (_W, 1)): _P += [((_x + _n * 0.05, -0.12 - _o, _z + 0.1), (_x + _n * 0.045, T * 0.55, _z + 0.1 + _q.uniform(-.05, .05)), 0.078, 0.064, (True, True)), ((_x + _n * 0.045, T * 0.5, _z + 0.06), (_x + _n * 0.05, T + 0.12 + _o, _z + _q.uniform(0, .1)), 0.074, 0.064, (True, True))]
        _x = _q.uniform(0.5, 1.2)
        while _x < _W - 0.3: _P.append(((_x, 0.35, _z + 0.105), (_x + _q.uniform(-.03, .03), -0.05 - _o - _q.uniform(0.07, 0.2), _z + 0.10), 0.066, 0.058, (False, True))); _x += _q.uniform(1.3, 2.2)
    EXTRA['Base_' + _k].update(poles=_P, gouges=[(_q.uniform(0.4, _W - 0.4), -0.05, _q.uniform(-6.0, -0.9), _q.uniform(0.30, 0.7), _q.uniform(0.05, 0.08), _q.uniform(0.16, 0.34)) for _ in range(7)] + [(_x, -0.05, _q.uniform(-4.5, -0.8), 0.15, 0.15, _q.uniform(0.35, 0.8)) for _x in (0.0, _W)])      # stones fallen out, corners knocked off
for _k, _ts in _FL.items(): th_decay.steps(EXTRA[_k], _ts, at_, EXTRA[_k]['seed'], 5 if 'slabs' in EXTRA[_k] else 8)
for _k, _s in (('LaneRest', (7,)), ('FrontCorner', (10, 12))): EXTRA[_k]['ropes'] = [v for s in _s for v in ropes[s]]
# kitchens (ch_kitchen.py): room, hearth (x, y, side it opens to), pot, things along the walls, things in the niches
_C, _F = 'Bamiyan_CookingPot_', 'Bamiyan_Food_'
KITCHENS = {'A': ('kitchen', (9.02, 1.02, 315), _C + 'Deg', ['fuel', 'Sack', 'Sack', 'Bucket1', 'table', _F + 'Prop_ButterChurn', _C + 'Basin'], [_F + 'Prop_ClayCup', _F + 'Prop_Teapot']),
            'B': ('kitchen', (11.0, 5.40, 225), _C + 'Kettle', ['WoodPile', _C + 'Deg', 'Sack', 'board', 'Bucket2', _F + 'Yogurt_And_Lassi_Jars', 'Stool1'], [_F + 'Prop_TeaCup', _F + 'Prop_ChutneyBowl', _F + 'Prop_ClayCup']),
            'C': ('living', (2.95, 2.62, 180), _C + 'Kettle', ['dung', 'Basket', 'Sack', 'Bucket1', 'board'], [_F + 'Prop_Teapot', _F + 'Prop_TeaCup']),
            'D': ('living', (9.05, 2.40, 270), _C + 'Deg', ['fuel', 'Basket', 'Sack', 'table', 'Bucket2', 'Stool2', _C + 'Kettle'], [_F + 'Prop_SweetsDish', _F + 'Prop_ClayCup']),
            'E': ('living', (5.02, 0.98, 315), _C + 'Kettle', ['fuel', 'Sack', 'Bucket1', 'board'], [_F + 'Prop_ClayCup', _F + 'Prop_ChutneyBowl']),
            'F': ('kitchen', (11.02, 5.42, 225), _C + 'Deg', ['WoodPile', 'Sack', 'Sack', 'Basket', 'table', 'Bucket2', _C + 'Basin', _F + 'Prop_ButterChurn'], [_F + 'Prop_Teapot', _F + 'Prop_TeaCup']),
            'G': ('kitchen', (9.02, 5.42, 225), _C + 'Deg', ['dung', 'Sack', 'Bucket1', 'table', _C + 'Kettle', 'Stool2'], [_F + 'Prop_SweetsDish', _F + 'Prop_Teapot']),
            'H': ('living', (4.22, 5.42, 225), _C + 'Kettle', ['fuel', 'Basket', 'Sack', 'board', 'Bucket2'], [_F + 'Prop_TeaCup', _F + 'Prop_ClayCup'])}
__all__ = ['KITCHENS', 'HOUSES', 'EXTRA', 'FL', 'FLOOR_C', 'CEIL_C', 'ZO', 'R', 'PREFIX', 'STAGE', 'GROUND', 'GAP']

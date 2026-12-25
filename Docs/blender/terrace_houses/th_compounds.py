"""Ready-made terrace compounds: TerraceCompound_<n>_<name>.et (th_write.py). Every one holds all eight houses once.
GROUPS: a compound is one or more terraces, each (x, height, y, turn in degrees, rows). A row = (metres of yard in front of it, [(x, piece), ...]); piece = A..H, 'L' = lane stair up to the roofs of this row,
'P' = the way up to the ground between two houses (a yard behind the front row). Row r stands 3.4 m higher and 6.4 m further back than r - 1.
solve() finds the rest: which houses are bricked up below, stairs to every door, low walls at the open roof ends - and says what cannot be reached or stands in the way.
  python th_compounds.py          check all, print the pieces and the ground each one needs"""
import math, os, random, sys
os.environ.setdefault('CH_SET', 'terrace'); sys.dont_write_bytecode = True; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from th_layout import WIDTH, T, R, HOUSES, EXTRA
W = {k: WIDTH[k] for k in 'ABCDEFGH'}; LANE = 2.0; LANES = ('Lane', 'LaneRest', 'LaneGutter')
DOOR = dict(A=5, B=6.1, C=6.35, D=3.1, E=1.5, F=6.2, G=4.6, H=5.75)                       # middle of the living room door (F: way into the court), as in GZ_TerracePlugin.c
LOW = {k: next((o[0], o[3]) for o in HOUSES[k + '_Closed']['openings'] if o[6] in ('door', 'gate') and o[5] < -1) for k in W}
FRONT = dict(Front=(5.5, 6.3, 1.5), FrontR=(0.75, 6.3, 1.5), FrontCorner=(4.0, 4.7, 3.5), FrontWide=(1.3, 2.6, 5.7))      # landing, length, how far out it stands
WALK = {k: [(e['walk'][0][0], e['walk'][0][1] - 0.5 * (k[0] == 'L'))] + e['walk'][1:] + ([] if k[0] == 'L' else [(FRONT[k][0], e['walk'][-1][1]), (FRONT[k][0], 0.5)]) for k, e in EXTRA.items() if 'walk' in e}      # to the door and over its sill
COMPOUNDS = {
    1: ('Stairway', 3, [(0, 0, 0, 0, [(0, [(0, 'F'), (12, 'L'), (14, 'A')]), (0, [(-2, 'C'), (6, 'L'), (8, 'B')]), (0, [(0, 'G'), (10, 'L'), (12, 'E')]), (0, [(4, 'D'), (14, 'H')])])]),      # narrow and high
    2: ('LongRow', 3, [(0, 0, 0, 0, [(0, [(0, 'D'), (10, 'H'), (18, 'F'), (30, 'L'), (32, 'B')]), (0, [(2, 'A'), (12, 'G'), (22, 'E'), (28, 'C')])])]),      # low and wide
    3: ('Crown', 3, [(0, 0, 0, 0, [(0, [(0, 'E'), (6, 'C'), (14, 'B'), (26, 'L'), (28, 'F')]), (0, [(2, 'H'), (10, 'L'), (12, 'A'), (22, 'G')]), (0, [(4, 'D')])])]),      # one house above all others
    4: ('Yard', 3, [(0, 0, 0, 0, [(0, [(0, 'E'), (7, 'P'), (10, 'A'), (20, 'B')]), (9, [(2, 'D'), (12, 'L'), (14, 'H'), (22, 'C')]), (0, [(4, 'F'), (16, 'G')])])]),      # a level yard behind the front row
    5: ('Bend', 3, [(0, 0, 0, 0, [(0, [(0, 'A'), (10, 'L'), (12, 'H')]), (0, [(-2, 'D'), (8, 'C')])]), (24, 0, -5, 28, [(0, [(0, 'E'), (6, 'L'), (8, 'F')]), (0, [(2, 'G'), (12, 'B')])])]),      # round the inside of a valley
    6: ('Split', 3, [(0, 0, 0, 0, [(0, [(0, 'B'), (12, 'L'), (14, 'C')]), (0, [(-2, 'D'), (8, 'L'), (10, 'E')]), (0, [(-4, 'A')])]), (32, R, 5, -6, [(0, [(0, 'H'), (8, 'L'), (10, 'F')]), (0, [(4, 'G')])])]),      # two terraces, the right one a floor higher, a path of bare ground between them
}


def solve(groups, seed=1):
    q = random.Random(seed); out, err, info, foot = [], [], [], []
    for gi, (gx, gz, gy, ga, rows) in enumerate(groups):
        c, s = math.cos(math.radians(ga)), math.sin(math.radians(ga)); solid = []            # boxes on the ground plan: x0, x1, y0, y1, bottom, top, name
        put = lambda k, x, z, y: out.append((k, round(gx + x * c + y * s, 3), round(gz + z, 3), round(gy - x * s + y * c, 3), ga))
        ys, y = [], 0.0
        for r, (yard, row) in enumerate(rows): y += (T if r else 0) + yard; ys.append(y)
        wide = lambda k: W.get(k, LANE); reach, lanes, last = [], 0, ''
        for r, (yard, row) in enumerate(rows):
            row = sorted(row); y, z = ys[r], r * R; joined = r and not yard; below = [(x, x + wide(k)) for x, k in rows[r - 1][1] if k != 'P'] if joined else []
            cov = lambda a, b: all(any(p <= a + i * (b - a) / 8 <= t for p, t in below) for i in range(9)); hit = lambda a, b: any(p < b and t > a for p, t in below); fr = []; busy = []
            for (x, k), (x2, k2) in zip(row, row[1:]):
                if x + wide(k) > x2 + 0.01: err.append('row %d: %s and %s overlap' % (r, k, k2))
            runs = []                                                                   # houses and lanes that touch: one walkway on their roofs
            for x, k in row:
                if k == 'P': continue
                if runs and abs(runs[-1][1] - x) < 0.01: runs[-1][1] = x + wide(k); runs[-1][2].append((x, k))
                else: runs.append([x, x + wide(k), [(x, k)], False])
            for x, k in row:
                if k in W:
                    a, b = x + LOW[k][0] - LOW[k][1] / 2, x + LOW[k][0] + LOW[k][1] / 2
                    if cov(a - 0.3, b + 0.3): up = 1
                    elif hit(a - 0.4, b + 0.4): err.append('row %d: the stable of %s is half hidden' % (r, k)); up = 0
                    else: up = 0
                    put(k + ('_Upper' if up else ''), x, z, y); solid.append((x, x + W[k], y, y + T, z, k)); foot.append((gi, r, x, x + W[k], up)); d = x + DOOR[k]
                    if not up: busy.append((a - 0.25, b + 0.25))
                    if k == 'G' and not cov(x + 0.2, x + 1.5): err.append('row %d: nothing to stand on before the roof stair of G' % r)
                    if cov(d - 0.65, d + 0.65):
                        if not any(p <= d <= t and ok for p, t, _, ok in reach): err.append('row %d: no way to the door of %s' % (r, k))
                    elif hit(d - 0.65, d + 0.65): err.append('row %d: the door of %s is half over an edge' % (r, k))
                    else: fr.append((d, k))
            for x, k in row:
                if k not in 'LP': continue
                n = LANES[(lanes + seed) % 3]; lanes += 1; run = next((u for u in runs if (x, k) in u[2]), None)
                if k == 'L':
                    put(n, x, z + R, y)
                    if len(run[2]) < 2: err.append('row %d: a lane without a house beside it' % r)
                if k == 'L' and cov(x + 0.05, x + LANE - 0.05): run[3] = run[3] or any(p <= x + 1 <= t and ok for p, t, _, ok in reach)
                elif hit(x + 0.05, x + LANE - 0.05): err.append('row %d: the foot of a lane is half over an edge' % r)
                else:
                    if k == 'L': run[3] = True; n = LANES[(lanes + seed) % 3]; lanes += 1
                    put(n, x, z, y - T); busy.append((x, x + LANE))
                    if hit(x - 0.05, x + LANE + 0.05): err.append('row %d: the lane runs into the row in front' % r)
            for d, k in fr:
                fits = [n for n, (l, w, o) in FRONT.items() if not any(d - l < b and d - l + w > a for a, b in busy) and not any(p < d - l + w + 0.3 and t > d - l - 0.3 for p, t in below) and not (yard and o > yard - 2.5)]
                if len(fits) > 1 and last in fits: fits.remove(last)
                if not fits: err.append('row %d: no room for a stair to %s' % (r, k)); continue
                last = q.choice(fits); l, w, o = FRONT[last]; put(last, d - l, z, y); busy.append((d - l, d - l + w)); solid.append((d - l, d - l + w, y - o, y - 0.1, z, last))
            for a, b, u, ok in runs: put('Kerb', a + 0.02, z + 2 * R, y + 4.5); put('Kerb', b - 0.3, z + 2 * R, y + 4.5)
            reach = runs
        info.append([(r * R, ys[r], min(x for x, _ in row), max(x + wide(k) for x, k in row)) for r, (_, row) in enumerate(rows)])
        for x0, x1, y0, y1, z, k in solid: foot.append((gi, k, [(gx + a * c + b * s, gy - a * s + b * c) for a, b in ((x0, y0), (x1, y0), (x1, y1), (x0, y1))], z + gz))
    P = [f for f in foot if len(f) == 4]                                                 # two terraces turned against each other must not run into one another
    for i, a in enumerate(P):
        for b in P[i + 1:]:
            if a[0] != b[0] and not any(max(u) + 1.2 < min(v) or max(v) + 1.2 < min(u) for p in (a[2], b[2]) for e, f in zip(p, p[1:]) for n in [((f[1] - e[1]) / math.dist(e, f), (e[0] - f[0]) / math.dist(e, f))] for u, v in [([m[0] * n[0] + m[1] * n[1] for m in a[2]], [m[0] * n[0] + m[1] * n[1] for m in b[2]])]): err.append('%s and %s of two terraces are too close' % (a[1], b[1]))
    return out, err, info


if __name__ == '__main__':
    for n, (title, seed, g) in COMPOUNDS.items():
        out, err, info = solve(g, seed); ks = sorted(k[0] for k, *_ in out if k.split('_')[0] in W); print(n, '-', title, '|', len(out), 'pieces |', 'all eight houses once' if ks == list('ABCDEFGH') else 'HOUSES ' + ''.join(ks), '|', err or 'ok')
        for i, t in enumerate(info): print('   terrace %d: ' % (i + 1) + '; '.join('ground %.1f m at %.1f m back, %.0f m wide' % (h + g[i][1], y, b - a) for h, y, a, b in t))
    sys.exit(any(solve(g, s)[1] for _, s, g in COMPOUNDS.values()))

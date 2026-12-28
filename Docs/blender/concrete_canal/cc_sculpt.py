"""Where the ground would have to change for the concrete canal. Changes nothing: prints a list and draws a picture.
  python cc_sculpt.py <points.npz> <heights.npy (row = z, column = x, metres)> <out folder>"""
import os, sys
import numpy as np
from PIL import Image, ImageDraw
HERE = os.path.dirname(os.path.abspath(__file__)); sys.dont_write_bytecode = True; sys.path.insert(0, HERE)
import cc_layout
from cc_profile import W0
Z, G = np.load(sys.argv[1]), np.load(sys.argv[2]).astype(float); NEW = G.copy()
STONE = {'canal_north': (3.0, 112.5)}                           # here two stone retaining walls carry the canal


def H(g, x, z): i, j = int(x), int(z); a, b = x - i, z - j; return (g[j, i] * (1 - a) + g[j, i + 1] * a) * (1 - b) + (g[j + 1, i] * (1 - a) + g[j + 1, i + 1] * a) * b


def stations(name):
    P = cc_layout.line(Z, name); s = np.r_[0, np.cumsum(np.linalg.norm(np.diff(P, axis=0), axis=1))]; at = lambda q: np.array([np.interp(q, s, P[:, k]) for k in range(3)]); own = cc_layout.OWN[name]['own']
    for q in np.arange(0.1, s[-1] - 0.1, 0.25):
        p, d = at(q), at(q + 0.05) - at(q - 0.05); d /= np.hypot(d[0], d[2]); note = next((n or 'pipe' for a, b, n, *_ in own if (a + s[-1] if a < 0 else a) <= q <= (b + s[-1] if b <= 0 else b)), ''); left = s[-1] - q
        hi = W0 if 'Weir' not in note else np.interp(left, [2.5, 4.0], [0.50, W0]); yield q, p, np.array([d[2], 0, -d[0]]), hi, hi + 0.18, note, 'Weir' in note and left < 1.95      # the last 1.95 m lie inside the weir


def check(g):
    o = []
    for name in cc_layout.OWN:
        for q, p, r, hi, ho, note, gate in stations(name):
            if note == 'pipe': continue
            ins = max(H(g, *(p + r * k * hi)[[0, 2]]) for k in (-1, -.5, 0, .5, 1)) - p[1]; sd = [H(g, *(p + r * k * (ho + 0.05))[[0, 2]]) - p[1] for k in (-1, 1)]; buried = min(ins, *sd) > 0.21; st = STONE.get(name, (0, 0)); stone = st[0] <= q <= st[1]
            o.append((name, q, p, 0 if buried else max(ins + 0.03, 0), 0 if buried or gate else max(max(sd) - 0.13, 0), 0 if stone or gate else max(-0.66 - min(sd), 0), buried, r, hi, ho))
    return o


def show(o, tag):
    print(tag)
    for k, t in ((3, 'ground in the channel, up to its water or higher'), (4, 'ground over the kerb beside it'), (5, 'foot hangs free')):
        for name in cc_layout.OWN:
            R = [x for x in o if x[0] == name and x[k] > 0.005]; i = 0
            while i < len(R):
                j = i
                while j + 1 < len(R) and R[j + 1][1] - R[j][1] < 1.1: j += 1
                m = max(x[k] for x in R[i:j + 1]); a, b = R[i], R[j]; print('  %-19s %-50s %6.1f to %6.1f m   (%.0f, %.0f) to (%.0f, %.0f)   %.2f m' % (name, t, a[1], b[1], a[2][0], a[2][2], b[2][0], b[2][2], m)); i = j + 1
    b = [x for x in o if x[6]]; print('  under the ground, left out:', *sorted({'%s %.0f' % (x[0], round(x[1])) for x in b}))


o = check(G); show(o, 'NOW')
for it in range(40):                                            # the smallest change of the height points around that clears it
    bad = [x for x in check(NEW) if x[3] > 0.004 or x[4] > 0.004 or x[5] > 0.004]
    if not bad: break
    for name, q, p, a, b, c, _, r, hi, ho in bad:
        for off, dy in ([(k * hi, -a) for k in (-1, 0, 1) if H(NEW, *(p + r * k * hi)[[0, 2]]) - p[1] + 0.03 > 0] if a > 0 else []) + [(k * (ho + 0.05), -b if b > 0 else c) for k in (-1, 1) if (b > 0 and H(NEW, *(p + r * k * (ho + 0.05))[[0, 2]]) - p[1] > 0.13) or (b <= 0 and c > 0 and -0.66 - (H(NEW, *(p + r * k * (ho + 0.05))[[0, 2]]) - p[1]) > 0)]:
            w = p + r * off; i, j = int(w[0]), int(w[2]); u, v = w[0] - i, w[2] - j
            for jj, ii, k in ((j, i, (1 - u) * (1 - v)), (j, i + 1, u * (1 - v)), (j + 1, i, (1 - u) * v), (j + 1, i + 1, u * v)): NEW[jj, ii] += np.clip(dy * k * 0.7, -0.2, 0.2)
show(check(NEW), 'AFTER %d steps' % it); D = NEW - G; idx = np.argwhere(np.abs(D) > 0.01); print('height points (1 m grid) to change:', len(idx), ' lowered %d, at most %.2f m; raised %d, at most %.2f m' % ((D < -0.01).sum(), -D.min(), (D > 0.01).sum(), D.max()))
left = {tuple(q) for q in idx}; groups = []
while left:
    st = [left.pop()]; grp = []
    while st:
        a = st.pop(); grp.append(a)
        for b in [b for b in left if abs(b[0] - a[0]) <= 3 and abs(b[1] - a[1]) <= 3]: left.remove(b); st.append(b)
    groups.append(grp)
for n, grp in enumerate(sorted(groups, key=lambda g: -len(g)), 1):
    x, z = [b for _, b in grp], [a for a, _ in grp]; d = [D[a] for a in grp]; print('area %d: x %d-%d, z %d-%d, %d points, change %.2f to %+.2f m, mean %+.2f' % (n, min(x), max(x), min(z), max(z), len(grp), min(d), max(d), np.mean(d)))
np.save(os.path.join(sys.argv[3], 'heights_wanted.npy'), NEW.astype(np.float32))
views = [('North end and climb', 1140, 1292, 1012, 1118, 8), ('Weir', 600, 622, 832, 852, 34)]
for n, (t, x0, x1, z0, z1, s) in enumerate(views):
    im = Image.new('RGB', ((x1 - x0) * s, (z1 - z0) * s + 30), (255, 255, 255)); d = ImageDraw.Draw(im); T = lambda x, z: ((x - x0) * s, (z1 - z) * s + 30); g = G[z0:z1 + 1, x0:x1 + 1]; lo, hi = np.percentile(g, [3, 97])
    shade = Image.fromarray(np.uint8(np.clip((g[::-1] - lo) / (hi - lo), 0, 1) * 130 + 95)).resize(((x1 - x0 + 1) * s, (z1 - z0 + 1) * s), Image.BICUBIC); im.paste(shade.convert('RGB'), (-s // 2, 30 - s // 2))
    for a, b in idx:
        if z0 <= a <= z1 and x0 <= b <= x1: X, Y = T(b, a); v = D[a, b]; q = s * 0.46; d.rectangle((X - q, Y - q, X + q, Y + q), fill=(210, 90, 60) if v < 0 else (60, 110, 210)); s > 20 and d.text((X - q + 1, Y - 6), '%+.2f' % v, fill=(255, 255, 255))
    for name in cc_layout.OWN: P = cc_layout.line(Z, name); d.line([T(p[0], p[2]) for p in P], fill=(255, 255, 255), width=3)
    for grp in groups if s < 20 else []: a, b = grp[0]; X, Y = T(b, a); z0 <= a <= z1 and x0 <= b <= x1 and d.text((X + 14, Y + 8), '%d points, down to %.2f m' % (len(grp), min(D[q] for q in grp)), fill=(255, 255, 255))
    d.rectangle((0, 0, im.width, 29), fill=(255, 255, 255)); d.text((6, 8), t + ': red = lower the ground, blue = raise it, white = canal line', fill=(0, 0, 0)); im.save(os.path.join(sys.argv[3], 'sculpt_%d.png' % (n + 1)))

"""The layout of Scripts/Game/Generators/GZ_ConcreteCanalGeneratorEntity.c in Python, for the preview render and the test below. x, z on the ground, y up, yaw clockwise.
  python cc_layout.py <points.npz> [line]     test: every place of the canal covered, no piece through a corner's wall"""
import math, os, sys
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); sys.dont_write_bytecode = True; sys.path.insert(0, HERE)
from cc_profile import ANGLES, ARM, SLACK, WIDE, reach
LAP, TOL = 0.04, 0.025


def simplify(P, tol=TOL):
    keep, st = {0, len(P) - 1}, [(0, len(P) - 1)]
    while st:
        a, b = st.pop()
        if b - a < 2: continue
        w = P[b] - P[a]; t = np.clip((P[a:b + 1] - P[a]) @ w / max(w @ w, 1e-9), 0, 1); e = np.linalg.norm(P[a:b + 1] - P[a] - t[:, None] * w, axis=1); i = int(e.argmax())
        if e[i] > tol: keep.add(a + i); st += [(a, a + i), (a + i, b)]
    return P[sorted(keep)]


def cut(P, a, b):
    """the part of the line from a to b metres"""
    s = np.r_[0, np.cumsum(np.linalg.norm(np.diff(P, axis=0), axis=1))]; at = lambda q: np.array([np.interp(q, s, P[:, k]) for k in range(3)]); return np.array([at(a), *P[(s > a + 0.01) & (s < b - 0.01)], at(b)])


def layout(P, seed=1, own=(), turn_after=0.0, ground=None):
    """pieces [(name, position, yaw, pitch)] and the simplified parts of the line. own = [(from, to, name or '', covers its start, covers its end)] in metres along the line, negative = from its end"""
    r = np.random.RandomState(seed); P = np.asarray(P, float); S = float(np.linalg.norm(np.diff(P, axis=0), axis=1).sum()); own = sorted([(a + S if a < 0 else a, b + S if b <= 0 else b, *q) for a, b, *q in own]); out, parts, at, soft = [], [], 0.0, False
    for a, b, name, c0, c1 in own + [(S, S, None, False, False)]:
        if a - at > 0.05: Q = simplify(cut(P, at, a)); out += part(Q, r, soft, c0, turn_after if name is None else 0.0); parts.append(Q)
        if name: q = cut(P, a, b); d = q[1] - q[0]; out.append((name, q[0], math.degrees(math.atan2(d[0], d[2])), 0.0))
        at, soft = b, c1
    if ground: out = [o for o in out if not buried(o, ground)]
    return out, parts


def buried(o, ground):
    n, p, yaw, pitch = o; f = np.array([math.sin(math.radians(yaw)), math.cos(math.radians(yaw))]); s = np.array([f[1], -f[0]]); L = {'4m': 4.0, '2m': 2.0, '1m': 1.0, '05': 0.5}.get(n[17:19]); K = (0, L / 2, L) if L else (-0.3, 0, 0.3); rise = -math.tan(math.radians(pitch))
    return n[17:19] not in ('We', 'Ch') and all(ground(*(p[[0, 2]] + f * k + s * q)) > p[1] + rise * k + 0.16 + 0.05 for k in K for q in (-WIDE, 0, WIDE))


def part(P, r, soft0, soft1, turn_after):
    """one stretch of canal. soft = its end disappears under a piece that covers it, otherwise it stops exactly there"""
    d = np.diff(P, axis=0); L = np.linalg.norm(d, axis=1); yaw = np.degrees(np.arctan2(d[:, 0], d[:, 2])); pit = -np.degrees(np.arcsin(d[:, 1] / L)); n = len(d); out = []; turn = [(yaw[i + 1] - yaw[i] + 180) % 360 - 180 for i in range(n - 1)]; more = abs(turn_after) > 0.5; R = [0.0]; SL = ARM - LAP - 0.02
    for i, t in enumerate(turn + ([turn_after] if more else [])):
        a = min(ANGLES, key=lambda q: abs(q - abs(t))); rest = (abs(t) - a) / 2; R.append(float(reach(a))); y1, p1 = (yaw[i + 1], pit[i + 1]) if i + 1 < n else (yaw[i] + t, pit[i]); h = yaw[i] + rest if t >= 0 else y1 + 180 + rest; m = (pit[i] + p1) / 2; out.append(('GZ_ConcreteCanal_Corner_%02d' % a, P[i + 1] + [0, 0.003 * (i % 2), 0], h, m if t >= 0 else -m))
    if not more: R.append(0.0)
    for i in range(n):
        a = R[i] - LAP if i else (-LAP if soft0 else 0.0); b = R[i + 1] - LAP if (i < n - 1 or more) else (-LAP if soft1 else 0.0); sa = SL if (i or soft0) else 0.0; sb = SL if (i < n - 1 or more or soft1) else 0.0; need = L[i] - a - b
        if need <= 0.01: continue
        T = math.ceil(need / 0.5 - 1e-6) * 0.5; over = T - need; q = [4.0] * int(T // 4); rest = T - 4 * len(q)
        for k in (2.0, 1.0, 0.5):
            if rest >= k - 1e-6: q.insert(r.randint(0, len(q) + 1), k); rest -= k
        lap = max(0.0, over - sa - sb)
        if lap > 0.005 and len(q) == 1 and q[0] > 0.6: q = [q[0] / 2] * 2
        free = over - lap; s = a - (free * sa / (sa + sb) if sa + sb else 0.0); u = d[i] / L[i]; joint = r.randint(1, len(q)) if lap > 0.005 and len(q) > 1 else -1
        for j, k in enumerate(q):
            if j == joint: out.append(('GZ_ConcreteCanal_Corner_00', P[i] + u * (s - lap / 2) + [0, 0.0015, 0], yaw[i], pit[i])); s -= lap      # two pieces overlap here, under a collar
            nm = {4.0: 'GZ_ConcreteCanal_4m_' + 'ABC'[r.randint(3)], 2.0: 'GZ_ConcreteCanal_2m_' + 'AB'[r.randint(2)], 1.0: 'GZ_ConcreteCanal_1m', 0.5: 'GZ_ConcreteCanal_05m'}[k]
            if r.rand() < 0.5: out.append((nm, P[i] + u * s, yaw[i], pit[i]))
            else: out.append((nm, P[i] + u * (s + k), yaw[i] + 180, -pit[i]))
            s += k
    return out


def blocks(P, ground, most=3.0):
    """foundation blocks under the simplified line P where ground(x, z) lies below the canal's foot; most = how deep they may go"""
    out = []; hang = 0
    for i in range(len(P) - 1):
        w = P[i + 1] - P[i]; L = np.linalg.norm(w); u = w / L; r = np.array([u[2], 0, -u[0]]); r /= np.linalg.norm(r); span = L + 2 * WIDE; n = max(1, math.ceil(span / 2)); st = (span - 2) / (n - 1) if n > 1 else 0
        for b in range(n):
            s = b * st - WIDE; low = min(ground(*(P[i] + u * (s + k) + r * q)[[0, 2]]) - (P[i] + u * (s + k))[1] for k in (0, 1, 2) for q in (-WIDE, 0, WIDE)); miss = -low - 0.72 + 0.05
            if miss <= 0: continue
            want = math.ceil(miss); hang += L / n * (want > int(most))
            for k in range(min(want, int(most))): out.append(('GZ_ConcreteCanal_Foot', P[i] + u * s + [0, -0.67 - 0.97 * k - 0.008 * (b % 2) - 0.004 * ((i + 1) % 2), 0], math.degrees(math.atan2(w[0], w[2])), -math.degrees(math.asin(w[1] / L))))
    return out, hang


OWN = {'canal_north': dict(own=[(42.0, 45.7, '', False, False), (-52.50, -48.509, '', False, False), (-48.509, -42.918, 'GZ_ConcreteCanal_Chute', False, True)], turn_after=8.32), 'canal_north_middle': dict(own=[(-4.473, 0, 'GZ_ConcreteCanal_WeirAdapter', True, False)])}      # places from cc_place.py; the gaps are the buried pipes under the stairs and the concrete pipe
MOVED = {'canal_north': (8, (1183.30, -32.54, 1054.65))}         # wanted: the point before the pipe onto the pipe's axis, it stands 0.44 m beside it


def line(Z, name, moved=True):
    P = np.array(Z[name], float)
    if moved and name in MOVED: P[MOVED[name][0]] = MOVED[name][1]
    return P


def covered_everywhere(P, out, own):
    """widest gap: samples the line every centimetre and looks for a piece over it"""
    S = np.r_[0, np.cumsum(np.linalg.norm(np.diff(P, axis=0), axis=1))]; q = np.arange(0, S[-1], 0.01); X = np.stack([np.interp(q, S, P[:, k]) for k in (0, 2)], 1); ok = np.zeros(len(q), bool)
    for n, p, yaw, _ in out:
        f = np.array([math.sin(math.radians(yaw)), math.cos(math.radians(yaw))]); L = {'4m': 4.0, '2m': 2.0, '1m': 1.0, '05': 0.5}.get(n[17:19]); d = X - p[[0, 2]]
        if L: ok |= (d @ f > -0.012) & (d @ f < L + 0.012) & (abs(d @ [f[1], -f[0]]) < 0.1)
        elif 'Corner' in n: ok |= np.hypot(*d.T) < reach(int(n[-2:])) - 0.01
    for a, b, *_ in own: a, b = (a + S[-1] if a < 0 else a), (b + S[-1] if b <= 0 else b); ok |= (q >= a) & (q <= b)
    bad = np.nonzero(~ok)[0]; return len(bad) * 0.01, (float(q[bad[0]]) if len(bad) else None)


if __name__ == '__main__':
    import collections
    Z = np.load(sys.argv[1])
    for name in sys.argv[2:] or list(OWN):
        for seed in (1, 2, 3, 4): P = line(Z, name); o, Q = layout(P, seed, **OWN[name]); print(name, 'seed', seed, len(o), 'pieces; uncovered metres, first at', covered_everywhere(P, o, OWN[name]['own']))
        print('  ', dict(collections.Counter(x[0][17:] for x in o)))

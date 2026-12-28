"""The two pieces of the concrete canal that are made for one place: the adapter to the weir at the west end of canal_north_middle, and the chute at 118-123 m of canal_north.
Everything in metres. World = (x, z) on the ground, height y. Frame of a piece: origin on the line where the piece starts (height of the water there), +y along the line, x to the right.
  python cc_place.py      checks that the water stays inside the walls and prints the values for the generator and the river points"""
import json, math, os, sys
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); sys.dont_write_bytecode = True; sys.path.insert(0, HERE)
from cc_profile import ARM, HALF, WIDE, W0
# last points of canal_north_middle (irrigationsystem.layer, 2026-12-28); full width of the river: now -> wanted
END = [((613.808, -31.005, 844.841), None, None), ((611.663, -31.005, 843.097), 0.5, 0.5), ((610.773, -31.089, 842.048), 1.0, 0.9), ((610.551, -31.092, 841.547), None, 1.15), ((610.965, -31.070, 839.799), 1.35, 1.15)]
# FloodGate_01_concrete_open: origin, yaw; its opening lies between x -0.52 and 0.48 of its own axes, upstream face at z -1.066, downstream 0.289, no floor in it
GATE = dict(at=(610.817, 840.366), y=-31.336, yaw=164.519, x0=-0.520, x1=0.480, z0=-1.066, z1=0.289)
CH = [(1180.33, -32.54, 1051.54), (1178.36, -31.87, 1049.58), (1176.86, -31.01, 1048.62), (1175.12, -31.01, 1047.10)]      # canal_north from the mouth of the concrete pipe up to the bench
SILL = -0.45                                                    # where the floor ends in the gate (its own axis, z1 = pond side). Not at the front: the pond's clear water showed it as a pale strip next to the canal's opaque water
BACK, TAIL = 0.75, 0.75                                        # straight beginning of the adapter before the point at 611.66, straight end of the chute past 1176.86
fr = lambda yaw: (np.array([math.sin(math.radians(yaw)), math.cos(math.radians(yaw))]), np.array([math.cos(math.radians(yaw)), -math.sin(math.radians(yaw))]))


def frame(o, yaw): f, r = fr(yaw); return lambda p: (lambda d: np.array([d @ r, d @ f]))(np.asarray(p, float) - o)


def adapter():
    """rings: (left inner wall, right inner wall, height) in the piece's frame, first ring = start; and the sill's corners"""
    a, b = np.array(END[0][0])[[0, 2]], np.array(END[1][0])[[0, 2]]; d = (b - a) / np.linalg.norm(b - a); yaw = math.degrees(math.atan2(d[0], d[1])); o = b - d * BACK; F = frame(o, yaw); gf, gr = fr(GATE['yaw']); g = lambda x, z: F(np.array(GATE['at']) + gr * x + gf * z)
    dg = g(0, 1) - g(0, 0); L, R = [np.array([-W0, y]) for y in np.linspace(0, BACK - 0.30, 6)], [np.array([W0, y]) for y in np.linspace(0, BACK - 0.05, 6)]; L1, R1 = g(GATE['x0'], GATE['z0']), g(GATE['x1'], GATE['z0'])

    def bez(p, q, k0, k1, n=22): t = np.linspace(0, 1, n)[1:, None]; c0, c1 = p + np.array([0, 1.0]) * k0, q - dg * k1; return list(((1 - t) ** 3) * p + 3 * t * (1 - t) ** 2 * c0 + 3 * t * t * (1 - t) * c1 + t ** 3 * q)
    side = np.linalg.norm(L1 - L[-1]), np.linalg.norm(R1 - R[-1]); L += bez(L[-1], L1, 0.45 * side[0], 0.15 * side[0]); R += bez(R[-1], R1, 0.30 * side[1], 0.25 * side[1]); sill = [g(GATE['x0'] - 0.03, GATE['z0'] - 0.02), g(GATE['x1'] + 0.03, GATE['z0'] - 0.02), g(GATE['x1'] + 0.03, SILL), g(GATE['x0'] - 0.03, SILL)]
    return dict(o=o, yaw=yaw, F=F, L=np.array(L), R=np.array(R), z=np.zeros(len(L)), sill=np.array(sill), g=g)


def chute():
    P = np.array(CH); d = P[1] - P[0]; yaw = math.degrees(math.atan2(d[0], d[2])); F = frame(P[0][[0, 2]], yaw); u = P[3] - P[2]; u /= np.linalg.norm(u); Q = np.array([[*F(p[[0, 2]]), p[1] - P[0][1]] for p in (P[0], P[1], P[2], P[2] + u * TAIL)]); L, R, z = [], [], []; dr = np.diff(Q[:, :2], axis=0); dr /= np.linalg.norm(dr, axis=1)[:, None]
    for i in range(4):
        a, b = dr[max(i - 1, 0)], dr[min(i, 2)]; m = a + b; m /= np.linalg.norm(m); e = np.array([m[1], -m[0]]) / (m @ a); L.append(Q[i, :2] - e * W0); R.append(Q[i, :2] + e * W0); z.append(Q[i, 2])
    out = [[], [], []]
    for i in range(3):
        n = max(2, int(np.linalg.norm(Q[i + 1] - Q[i]) / 0.06)); t = np.linspace(0, 1, n + 1)[(i > 0):, None]
        for k, A in enumerate((L, R)): out[k] += list(A[i] + (A[i + 1] - A[i]) * t)
        out[2] += list(z[i] + (z[i + 1] - z[i]) * t[:, 0])
    return dict(o=P[0][[0, 2]], yaw=yaw, F=F, L=np.array(out[0]), R=np.array(out[1]), z=np.array(out[2]), sill=None)


def strip(F, pts, w):
    """edges of the river as the engine draws them: mitred at the points, width in between evenly"""
    P = np.array([F(np.array(p)[[0, 2]]) for p in pts]); d = np.diff(P, axis=0); d /= np.linalg.norm(d, axis=1)[:, None]; E = []
    for i in range(len(P)): m = d[max(i - 1, 0)] + d[min(i, len(d) - 1)]; m /= np.linalg.norm(m); e = np.array([m[1], -m[0]]) / (m @ d[min(i, len(d) - 1)]); E.append((P[i] - e * w[i] / 2, P[i] + e * w[i] / 2))
    return np.array(E)


def covered(wall, edge, sgn, upto):
    """distance of the water's edge behind the inner face of a wall, smallest and largest, over the piece's length"""
    t = np.linspace(0, 1, 60)[:, None]; q = np.concatenate([edge[i] + (edge[i + 1] - edge[i]) * t for i in range(len(edge) - 1)]); q = q[upto(q)]; out = []
    for p in q:
        a, b = wall[:-1], wall[1:]; u = b - a; s = np.clip(((p - a) * u).sum(1) / (u * u).sum(1), 0, 1); c = a + u * s[:, None]; k = np.linalg.norm(p - c, axis=1).argmin(); n = np.array([u[k][1], -u[k][0]]) / np.linalg.norm(u[k]); out.append(sgn * float((p - c[k]) @ n))
    return min(out), max(out)


if __name__ == '__main__':
    A = adapter(); g = A['g']; y0, y1 = 0.02, None; gz = frame(np.array(GATE['at']), GATE['yaw']); face = lambda q: np.array([(p[1] > 0.02) and (np.linalg.det(np.array([g(1, GATE['z0']) - g(0, GATE['z0']), p - g(0, GATE['z0'])])) < 0) for p in q])
    for nm, k in (('now', 1), ('wanted', 2)):
        w = [END[i][k] or 0.5 for i in range(5)]; E = strip(A['F'], [q[0] for q in END], w); print('adapter, river widths', nm, w[1:], 'edge behind the wall face: left %.3f..%.3f  right %.3f..%.3f' % (*covered(A['L'], E[:, 0], -1, face), *covered(A['R'], E[:, 1], 1, face)))
    C = chute(); E = strip(C['F'], CH, [0.5] * 4); f = lambda q: (q[:, 1] > 0.02) & (np.linalg.norm(q - (C['L'][-1] + C['R'][-1]) / 2, axis=1) > 0.3) & (q[:, 1] < 5.0); print('chute: left %.3f..%.3f right %.3f..%.3f' % (*covered(C['L'], E[:, 0], -1, f), *covered(C['R'], E[:, 1], 1, f)))
    print('adapter: starts at', A['o'].round(3), 'heading %.2f' % (A['yaw'] % 360), ' chute: starts at', C['o'].round(3), 'heading %.2f' % (C['yaw'] % 360), 'length', round(float(np.linalg.norm(np.diff((C['L'] + C['R']) / 2, axis=0), axis=1).sum()), 2)); print('width of the adapter along', np.linalg.norm(A['R'] - A['L'], axis=1)[::3].round(2))

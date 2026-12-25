"""Lashings that are really tight. The turns are pulled first, almost without friction and with wide spacing (a pull travels along the rope much faster that way), their two ends held
where the knot will sit on the wood; then the reef knot is laid onto the wood there and everything is pulled once more with friction. Taut rope runs dead straight wherever it touches nothing."""
import math
import numpy as np
from mathutils import Vector
from mathutils.geometry import convex_hull_2d
from we_rope import TAU, reef, settle, spaced, unit


def lash(s, c, post, rail, r=0.0048, turns=3, tails=(0.07, 0.11), front=None):
    """a pole tied into a crossing: turns one way round, turns the other way, a reef knot on the side front"""
    q = s.r; c, u, w = (np.array(a, float) for a in (c, post, rail)); u, w = unit(u), unit(w); w = w if w @ u >= 0 else -w; e = unit(np.cross(u, w)); e = -e if front is not None and e @ np.asarray(front, float) < 0 else e
    V, F, M = np.array(s.v), np.array(s.f), np.array(s.m); F = F[np.isin(M, (4, 6, 10))]; F = F[np.linalg.norm(V[F].mean(1) - c, axis=1) < 0.45]; T = V[F] - c; line = []
    for sg in (1, -1):                                         # start: spirals on the hull of the wood, one on top of the other
        t0 = unit(u + w * sg); n = np.cross(e, t0); d = T @ n; X = []
        for i, j in ((0, 1), (1, 2), (2, 0)): m = d[:, i] * d[:, j] < 0; f = (d[m, i] / (d[m, i] - d[m, j]))[:, None]; X.append(T[m, i] + (T[m, j] - T[m, i]) * f)
        X = np.concatenate(X); xy = np.c_[X @ e, X @ t0]; xy = xy[np.hypot(*xy.T) < 0.125]; xy = xy[convex_hull_2d([tuple(p) for p in xy])]; m_ = xy.mean(0); lift = r * (1.6 if sg == 1 else 4.0)
        a0, a1 = (0, TAU * (turns + 0.5) - 0.5) if sg == 1 else (math.pi + 0.5, TAU * (turns + 1)); A = np.arange(a0, a1, 0.12); D = np.c_[np.cos(A), np.sin(A)]; h = (xy @ D.T).max(0) - m_ @ D.T; dh = np.gradient(h, A); Y = m_ + D * (h + lift)[:, None] + np.c_[-D[:, 1], D[:, 0]] * dh[:, None]; off = ((A - a0) / (a1 - a0) - 0.5) * (turns - 0.3) * 2.15 * r
        line.append(c + np.outer(Y[:, 0], e) + np.outer(Y[:, 1], t0) + np.outer(off, n))
    L = np.concatenate(line); wood = s.solid(L); x = unit(unit(L[1] - L[0]) + unit(L[-1] - L[-2])); x = unit(x - e * (x @ e)); y = np.cross(e, x); y = -y if y[2] < 0 else y; still = s.done(L)
    m = (L[0] + L[-1]) / 2; m = m - e * ((m - c) @ e) + c * 0; hit = wood.ray_cast(Vector(m + e * 0.25), Vector(-e), 0.5)[0]; p = np.array(hit) if hit else m      # where the knot sits
    a, b = p + e * r * 1.2 + x * r * 7, p + e * r * 1.2 - x * r * 7; L = L[7:-7]; far = np.linalg.norm(L[0] - a) + np.linalg.norm(L[-1] - b) > np.linalg.norm(L[0] - b) + np.linalg.norm(L[-1] - a); a, b = (b, a) if far else (a, b)
    X = np.r_[[a], L, [b]]
    for h, steps, mu, T_ in ((2.2, 260, 0.03, 0.9), (1.4, 200, 0.05, 0.8)): X = settle([X], r, wood, steps=steps, T=T_, stiff=0.03, mu=mu, h=h, hold=1, still=still)[0]
    # the knot: its loaded legs meet the two ends
    k = p + e * r * 2.45; A, B = [k + (o * r) @ np.array([x, y, e]) for o in reef()]; A, B = (A, B) if np.linalg.norm(A[0] - X[-1]) + np.linalg.norm(B[0] - X[0]) <= np.linalg.norm(A[0] - X[0]) + np.linalg.norm(B[0] - X[-1]) else (B, A)
    cut = lambda K_: K_[int(np.argmax(np.linalg.norm(K_ - k, axis=1) < 7.5 * r)):]; A, B = cut(A), cut(B); trim = lambda Z, end: Z[int(np.argmax(np.linalg.norm(Z - end, axis=1) > 2.0 * r)):] if np.linalg.norm(Z[0] - end) < 6 * r else Z
    X = trim(X, B[0]); X = trim(X[::-1], A[0])[::-1]; full = np.r_[B[::-1], spaced([B[0], X[0]], r)[1:-1], X, spaced([X[-1], A[0]], r)[1:-1], A]
    X = settle([full], r, wood, steps=170, T=0.6, stiff=0.03, mu=0.25, still=still)[0]; end = lambda Z: int(np.argmax(np.linalg.norm(Z - Z[0], axis=1) > 8.0 * r))
    i, j = end(X), end(X[::-1]); body = X[i + 5:len(X) - j - 5]; body = body if still is None else np.r_[body, still]; ends = []
    for l, m, sd in ((tails[0], X[:i + 3][::-1], 0), (tails[1], X[len(X) - j - 3:], 1)): t = unit(m[2] - m[0]); l *= 0.55 if t[2] > 0.25 else 1.0; ends.append(s.tail(np.r_[m[:3], spaced([m[2], m[2] + t * l], r)[1:]], r, wood, body, q.randint(999), away=e))
    from we_rope import eased
    s.lay(eased(np.r_[ends[0][::-1][:-1], X[i + 2:len(X) - j - 2], ends[1][1:]], r, 2), r); s.lines[-1]['knot'] = (p, e, k); return X

"""Cast concrete irrigation canal: what mesh, mask and relief share. Lengths in metres, z = 0 is the water.
One half of the cross-section is unrolled to the strip (u along the canal, v from the middle of the floor over the wall to the outer foot). The strip is LEN long and repeats; the other half of
the canal is the same half turned by 180 degrees, LEN/2 further along, so no texture is mirrored. A pour joint stands at every 2 m of the strip."""
import numpy as np
LEN, VH, POUR = 8.0, 1.75, 2.0
TOP, FLOOR, FOOT = 0.16, -0.30, -0.72
# half cross-section: floor, fillet, inner wall, [inner edge] top [outer edge], kerb, step, outer wall
IN, OUT = (0.236, TOP), (0.392, TOP)                            # the two sharp edges; the mesh rounds or chips them
HALF = np.array([(0.0, FLOOR), (0.165, FLOOR), (0.200, FLOOR + 0.035), IN, OUT, (0.394, 0.052), (0.376, 0.032), (0.390, FOOT)])
V = np.r_[0, np.cumsum(np.hypot(*np.diff(HALF, axis=0).T))]      # v of the corners
VI, VO = V[3], V[4]
WIDE = 0.40                                                    # outermost half width, used by the generator as well
ARM, SLACK = 0.31, 0.02                                        # a corner piece reaches WIDE tan(turn/2) + ARM + SLACK from its corner
ANGLES = [0, 5, 10, 15, 20, 25, 30, 35, 40, 45, 50, 55, 60, 70, 80, 90]


def at(v):
    """strip v -> (x, z)"""
    return np.stack([np.interp(v, V, HALF[:, 0]), np.interp(v, V, HALF[:, 1])], -1)


def _edge(seed):
    """rounding of an edge along the strip: (down the wall, in over the top), worn a little everywhere, broken out in places"""
    r = np.random.RandomState(seed); u = np.arange(0, LEN, 0.01); n = len(u); w = lambda p, a: a * np.sin(2 * np.pi * np.round(p) * u / LEN + r.uniform(0, 6.28))
    a = 0.013 + sum(w(r.uniform(5, 60), 0.0014) for _ in range(6)); b = 0.013 + sum(w(r.uniform(5, 60), 0.0014) for _ in range(6)); x = 0.0
    while x < LEN:
        x += r.exponential(0.62) + 0.10
        if x >= LEN - 0.3: break
        big = r.rand() < 0.22; wd = r.uniform(0.10, 0.26) if big else r.uniform(0.02, 0.09); dp = wd * r.uniform(0.13, 0.24)
        if r.rand() < 0.3: x = round(x / POUR) * POUR + r.choice([-1, 1]) * (wd / 2 + r.uniform(0.05, 0.09))      # near the ends of a pour more often
        k = r.randint(3, 6); q = np.r_[-1, np.sort(r.uniform(-0.85, 0.85, k)), 1]; h1 = np.r_[0, r.uniform(0.55, 1, k), 0]; h2 = np.r_[0, r.uniform(0.55, 1, k), 0]; d = ((u - x + LEN / 2) % LEN - LEN / 2) / (wd / 2)
        a = np.maximum(a, 0.010 + dp * r.uniform(0.8, 1.5) * np.interp(d, q, h1, 0, 0)); b = np.maximum(b, 0.010 + dp * r.uniform(0.7, 1.2) * np.interp(d, q, h2, 0, 0))
    return u, np.minimum(a, 0.085), np.minimum(b, 0.055)


EDGE = [_edge(11), _edge(29)]                                  # inner, outer


def edge(k, u):
    """(down the wall, in over the top) of edge k at strip position u"""
    U, a, b = EDGE[k]; u = np.asarray(u) % LEN; return np.interp(u, U, a, period=LEN), np.interp(u, U, b, period=LEN)


reach = lambda turn: WIDE * np.tan(np.radians(turn) / 2) + ARM + SLACK
PIECES = {'GZ_ConcreteCanal_4m_A': (4.0, 0.0), 'GZ_ConcreteCanal_4m_B': (4.0, 2.0), 'GZ_ConcreteCanal_4m_C': (4.0, 6.0), 'GZ_ConcreteCanal_2m_A': (2.0, 0.0), 'GZ_ConcreteCanal_2m_B': (2.0, 2.0), 'GZ_ConcreteCanal_1m': (1.0, 0.0), 'GZ_ConcreteCanal_05m': (0.5, 2.0)}      # length, first u
CORNERS = {'GZ_ConcreteCanal_Corner_%02d' % a: a for a in ANGLES}


# pieces made for one place, on the user's lines (cc_place.py writes the points)
SPECIAL = {'GZ_ConcreteCanal_WeirAdapter': 'adapter', 'GZ_ConcreteCanal_Chute': 'chute'}
W0 = float(np.interp(0, HALF[2:4, 1], HALF[2:4, 0]))             # inner half width at the water


def widen(x, h):
    """moves the wall of the half cross-section so that the channel is 2 h wide at the water"""
    d = h - W0; return np.where(x >= 0.2, x + d, x * (0.2 + d) / 0.2)

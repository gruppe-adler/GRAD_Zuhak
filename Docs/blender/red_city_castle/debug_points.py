"""Which daylit / half-light surface points sit near a position (they stop a volume box from reaching it)?

    AT="-30.8,2.5,10.2" RADIUS=1.8 blender --background --factory-startup --python debug_points.py
"""
import os
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
src = open(os.path.join(HERE, "lighting.py"), encoding="utf-8").read()
L = {"__file__": os.path.join(HERE, "lighting.py"), "__name__": "lib"}
exec(compile(src, "lighting", "exec"), L)
surface = L["Surface"]()
P = np.concatenate([surface.sp, surface.p])
D = np.concatenate([surface.sd, surface.d])
for spec in os.environ["AT"].split(";"):
    at = np.array([float(v) for v in spec.split(",")])
    r = float(os.environ.get("RADIUS", "1.8"))
    sel = np.nonzero((np.linalg.norm(P - at, axis=1) < r) & (P[:, 2] > -0.5))[0]
    print("\n=== around plan (%.1f %.1f %.1f), radius %.1f: %d points" % (*at, r, len(sel)))
    for lo, hi in ((0, 0.6), (0.6, 1.2), (1.2, 2.4), (2.4, 3.2), (3.2, 90)):
        s = sel[(D[sel] >= lo) & (D[sel] < hi)]
        if len(s):
            c = P[s].mean(0)
            nearest = s[np.argmin(np.linalg.norm(P[s] - at, axis=1))]
            print("  daylight %4.1f-%4.1f m: %5d points, centre (%.1f %.1f %.1f), nearest to the spot (%.1f %.1f %.1f) at %.2f m"
                  % (lo, hi, len(s), *c, *P[nearest], np.linalg.norm(P[nearest] - at)))

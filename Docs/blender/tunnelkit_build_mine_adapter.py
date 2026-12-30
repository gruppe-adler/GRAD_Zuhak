"""TT_Adapter_Mine: a funnel from a mine side opening (mouth 1.5 wide x 2.5 high) down to the tunnels' walk ring.

Made for the side branch of the vanilla CoalMineShaft_USSR_01_junction (about 2.1 m wide and 2.5 m high inside, ending 5 m
from its pivot, floor 0.16 m above it): a wall of earth round the mouth fills whatever is left round the funnel, so it can be
pushed some way in or sit a little off without a gap.

Piece space: the mouth at y = 0 facing -Y, the tunnel opening (memory point "1") at y = 3 facing +Y, floor at z = 0.
Run (headless):  blender --factory-startup -b --python Docs/blender/tunnelkit_build_mine_adapter.py
  CL_OUT_DIR=<folder>  default Docs/blender/redesign_staging/mine_adapter
  MINE_RISE=<metres>   default 0 (TT_Adapter_Mine). Anything else builds TT_Adapter_Mine_Ramp: the floor climbs by that much
                       from the mine to the tunnel. Installed: 0.50, made for the tunnel at the east mine (0.52 m above the mine floor)
"""
import os

ADDON = r"C:\Users\nomisum\Documents\my games\ArmaReforgerWorkbench\addons\Shashpul"
_name, __name__ = globals().get('__name__'), 'tt_lib'
CL_NORUN = True
exec(open(os.path.join(ADDON, "Docs", "blender", "tunnelkit_build_asym.py"), encoding="utf-8").read(), globals())
__name__ = _name
OUT = os.environ.get("CL_OUT_DIR", os.path.join(ADDON, "Docs", "blender", "redesign_staging", "mine_adapter"))

LENGTH = 3.0
RISE = float(os.environ.get('MINE_RISE', '0'))
NAME = 'TT_Adapter_Mine' if RISE == 0 else 'TT_Adapter_Mine_Ramp'
MOUTH_HW, MOUTH_H = 0.75, 2.5
LIP = 0.4            # the mouth's shape is held this far in
NECK = 2.4           # from here on: the tunnels' ring
COLLAR = 0.45        # how far the collar reaches back over the outside of the mine's branch
WALL = 0.85          # the wall round the mouth reaches this far out from it (3.2 m wide, down to -0.85, up to 3.35)


def mine_adapter():
    p = Piece(NAME, 'S')
    p.noise = 0.5
    ring_in = ring_profile('S')
    mouth = mk_profile(MOUTH_HW, MOUTH_H, 0.12)
    side = p.bm.faces.layers.int.get('side') or p.bm.faces.layers.int.new('side')

    ys = [0.0, LIP] + [LIP + (NECK - LIP) * i / 12 for i in range(1, 13)] + [NECK + (LENGTH - NECK) * i / 3 for i in range(1, 4)]
    inners = [lerp_profile(mouth, ring_in, smooth(clamp01((y - LIP) / (NECK - LIP)))) for y in ys]
    # the ramp: an even climb between the held mouth and the last 0.2 m, which stay level for the joints
    lift = [RISE * clamp01((y - LIP) / (LENGTH - 0.2 - LIP)) for y in ys]
    samples = [(Vector((0, y, z)), Vector((0, 1, 0))) for y, z in zip(ys, lift)]
    sweep(p.bm, samples, inners, [offset(i, SHELL) for i in inners], mat=MAT_EARTH, us=[y - LENGTH for y in ys])

    # the wall round the mouth: TT_Earth even where the sky would see it, it faces into the mine
    before = set(p.bm.faces)
    wall = [(Vector((0, y, 0)), Vector((0, 1, 0))) for y in (-0.06, 0.34)]
    sweep(p.bm, wall, offset(mouth, 0.004), offset(mouth, WALL), mat=MAT_EARTH)
    # a collar from that wall back over the OUTSIDE of the mine's side branch (inside 2.04 x 2.32 m): when the tunnel meets the
    # mine a few degrees askew, one edge of the mouth stands off the branch by some cm and the sky would show through
    collar = [(Vector((0, y, -0.3)), Vector((0, 1, 0))) for y in (-COLLAR, -0.2, 0.1)]
    # square like the branch: the tunnels' arched profile would cut through its upper corners and show inside the mine
    corners = [(1.28, 0.0), (1.28, 2.95), (-1.28, 2.95), (-1.28, 0.0)]
    ring = [(a[0] + (b[0] - a[0]) * i / 6, a[1] + (b[1] - a[1]) * i / 6)
            for a, b in zip(corners, corners[1:] + corners[:1]) for i in range(6)]
    sweep(p.bm, collar, ring, offset(ring, 0.2), mat=MAT_EARTH)
    side = p.bm.faces.layers.int.get('side')
    for f in p.bm.faces:
        if f not in before:
            f[side] = SIDE_INNER

    p.fades.append((Vector((0, 0, 0)), Vector((0, -1, 0))))       # the mouth's edge stays true
    p.socket(Vector((0, LENGTH, RISE)), Vector((0, 1, 0)))
    return p


if not globals().get('ADAPTER_NORUN'):
    export(mine_adapter())

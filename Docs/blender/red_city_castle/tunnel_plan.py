"""Tunnel network of the Red City castle (ZohakCastle_01).

Coordinates are metres in the scaled reference space: X along the castle (-55..55),
front side = -Y, rear side = +Y, Z up from the lowest point.
Every position is (x, y, FLOOR height).
"""

# kind: "mouth" = end wall of an existing cave or doorway in the Meshy shell,
#       "junction", "hall" (carved chamber), "stair" (stair end / landing)
NODES = {
    # west, lower level
    "mOverhang": ((-37.0,  4.5,  3.8), "mouth"),
    "mCaveW1":   ((-35.7, -4.1,  3.6), "mouth"),
    "hWest":     ((-33.5,  1.0,  3.4), "hall"),
    "jW":        ((-28.5,  0.0,  2.6), "junction"),
    "mRearSmall":((-29.0,  9.0,  2.2), "mouth"),
    "mCaveW2":   ((-28.6, -6.7,  2.0), "mouth"),
    "hCentral":  ((-19.5,  0.3,  2.4), "hall"),
    "mCaveW3":   ((-19.5, -2.9,  2.05), "mouth"),
    "mDwelling": ((-19.2,  3.0,  2.9), "mouth"),
    # middle, lower level
    "jC":        ((-12.5,  0.0,  3.0), "junction"),
    "mCaveW4":   ((-12.8, -5.1,  2.7), "mouth"),
    "jN":        (( -5.0, -0.2,  4.0), "junction"),
    "mCaveN":    (( -5.0,  3.6,  4.2), "mouth"),
    "jM":        ((  4.0,  0.8,  4.2), "junction"),
    "jE":        (( 11.5,  3.0,  3.9), "junction"),
    "mCaveE":    (( 12.0, 12.0,  3.2), "mouth"),
    # east, lower level
    "hStore":    (( 19.5,  0.0,  4.4), "hall"),
    "mUnderTower":((21.0, -5.9,  5.6), "mouth"),
    "jX":        (( 29.0, -1.5,  4.4), "junction"),
    "mMound":    (( 28.8,-14.0,  1.8), "mouth"),
    "mHouse":    (( 35.9,  9.3,  5.4), "mouth"),
    "jF":        (( 42.0, -2.0,  3.5), "junction"),
    "jF2":       (( 47.5, -6.4,  3.0), "junction"),
    "mFarEast":  (( 51.3, -9.2,  4.0), "mouth"),

    # keep stair (west): dog-leg from the central hall into the keep rooms
    "sK0":       ((-21.5,  3.0,  2.4), "stair"),
    "sK1":       ((-30.0,  3.0,  8.0), "stair"),
    "sK2":       ((-30.0, -1.2,  8.0), "stair"),
    "sK3":       ((-23.5, -1.2, 12.6), "stair"),
    "sK4":       ((-23.5,  1.1, 12.6), "stair"),
    "sK5":       ((-28.0,  1.1, 12.6), "stair"),
    "sK6":       ((-28.2,  3.4, 12.6), "stair"),
    "sK7":       ((-25.0,  3.4, 14.9), "stair"),
    "uPass":     ((-30.2, -0.6, 12.6), "mouth"),
    "uBalcony":  ((-35.5, -1.0, 12.7), "mouth"),
    "uArch":     ((-25.0,  2.2, 14.9), "mouth"),

    # tower stair (middle): up to the tower passage between front and rear
    "sT0":       ((-11.8, -2.8,  3.1), "stair"),
    "sT1":       (( -0.5, -2.8, 11.1), "stair"),
    "sT2":       (( -0.5, -0.4, 11.1), "stair"),
    "uTowerF":   ((  1.7, -0.2, 11.1), "mouth"),
    "uGateR":    (( -2.5,  0.2, 11.2), "mouth"),

    # east stair and east upper rooms
    "sE0":       (( 12.6, -2.6,  4.1), "stair"),
    "sE1":       (( 19.8, -2.6,  8.5), "stair"),
    "uArchRoom": (( 20.7,  0.5,  8.5), "mouth"),
    "uVault":    (( 30.0,  1.5,  9.3), "mouth"),
    "uGateRoom": (( 33.9,  0.2,  7.1), "mouth"),
    "sG0":       (( 39.8,  0.5,  3.7), "stair"),
}

# (a, b, kind, width, height)   kind: "tunnel" or "stairs"
EDGES = [
    ("mOverhang", "hWest",   "tunnel", 2.4, 2.6),
    ("mCaveW1",   "hWest",   "tunnel", 2.0, 2.4),
    ("hWest",     "jW",      "tunnel", 2.0, 2.4),
    ("jW",        "mRearSmall", "tunnel", 1.8, 2.3),
    ("jW",        "mCaveW2", "tunnel", 1.8, 2.3),
    ("jW",        "hCentral","tunnel", 2.2, 2.5),
    ("hCentral",  "mCaveW3", "tunnel", 2.2, 2.5),
    ("hCentral",  "mDwelling","tunnel", 2.0, 2.5),
    ("hCentral",  "jC",      "tunnel", 2.2, 2.5),
    ("jC",        "mCaveW4", "tunnel", 1.8, 2.3),
    ("jC",        "jN",      "tunnel", 2.0, 2.4),
    ("jN",        "mCaveN",  "tunnel", 2.2, 2.5),
    ("jN",        "jM",      "tunnel", 2.0, 2.4),
    ("jM",        "jE",      "tunnel", 2.0, 2.4),
    ("jE",        "mCaveE",  "tunnel", 2.0, 2.4),
    ("jE",        "hStore",  "tunnel", 2.0, 2.4),
    ("hStore",    "mUnderTower", "tunnel", 1.8, 2.3),
    ("hStore",    "jX",      "tunnel", 2.0, 2.4),
    ("jX",        "mMound",  "tunnel", 1.8, 2.3),
    ("jX",        "mHouse",  "tunnel", 1.8, 2.3),
    ("jX",        "jF",      "tunnel", 2.0, 2.4),
    ("jF",        "jF2",     "tunnel", 1.8, 2.3),
    ("jF2",       "mFarEast","tunnel", 1.8, 2.3),

    ("hCentral",  "sK0",     "tunnel", 1.8, 2.4),
    ("sK0",       "sK1",     "stairs", 1.7, 2.5),
    ("sK1",       "sK2",     "tunnel", 1.8, 2.5),
    ("sK2",       "sK3",     "stairs", 1.7, 2.5),
    ("sK3",       "sK4",     "tunnel", 1.7, 2.4),
    ("sK4",       "sK5",     "tunnel", 1.7, 2.4),
    ("sK5",       "uPass",   "tunnel", 1.7, 2.4),
    ("uPass",     "uBalcony","tunnel", 1.7, 2.4),
    ("sK5",       "sK6",     "tunnel", 1.6, 2.4),
    ("sK6",       "sK7",     "stairs", 1.6, 2.4),
    ("sK7",       "uArch",   "tunnel", 1.6, 2.4),

    ("jC",        "sT0",     "tunnel", 1.8, 2.4),
    ("sT0",       "sT1",     "stairs", 1.7, 2.5),
    ("sT1",       "sT2",     "tunnel", 1.8, 2.3),
    ("sT2",       "uTowerF", "tunnel", 1.8, 2.3),
    ("sT2",       "uGateR",  "tunnel", 1.8, 2.3),

    ("jE",        "sE0",     "tunnel", 1.8, 2.4),
    ("sE0",       "sE1",     "stairs", 1.7, 2.5),
    ("sE1",       "uArchRoom","tunnel", 1.7, 2.4),
    ("uArchRoom", "uVault",  "tunnel", 1.8, 2.4),
    ("uVault",    "uGateRoom","stairs", 1.6, 2.4),
    ("uGateRoom", "sG0",     "stairs", 1.7, 2.5),
    ("sG0",       "jF",      "tunnel", 1.7, 2.4),
]

# carved chambers: node -> (size x, size y, height)
HALLS = {
    "hWest":    (5.0, 4.0, 3.2),
    "hCentral": (6.5, 4.6, 3.6),
    "hStore":   (4.6, 3.8, 3.0),
}

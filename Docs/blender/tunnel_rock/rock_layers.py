"""The rock material, shared by the preview and the installer. R, G, B of the mask lay layers 2, 3, 4 over the first."""
LAYER_SOURCES = {       # addon path stem, or van:<name of a decoded vanilla texture>
    'stone': 'Prefabs/Rocks/Cliffs/_Layers/CliffLayer_StoneTan',
    'strata': 'Prefabs/Structures/ZohakCastle_01/_Layers/ZohakLayer_Strata',
    'soil': 'Assets/Tunnels/TT/Support/Textures/TT_Sup_Wall',   # as TT_Earth: the rock's dust is the tunnel's own earth
    'pale': 'Prefabs/Rocks/Cliffs/_Layers/CliffLayer_SandstonePale',
}
ROCK_LAYERS = [        # (source, metres per repeat, tint). Kept near the earth's own tone: the rock is part of the same ground
    ('stone', 1.3, (0.52, 0.42, 0.31)),
    ('strata', 1.7, (0.50, 0.40, 0.31)),         # R: the beds on steep faces
    ('soil', 4 / 3, (0.8, 0.68, 0.54)),          # G: earth and dust, exactly TT_Earth
    ('pale', 0.9, (0.66, 0.52, 0.37)),           # B: freshly picked stone
]

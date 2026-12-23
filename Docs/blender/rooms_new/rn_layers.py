"""Single source for the rock material of the rooms (rn_install.py writes the emats, rn_build.py previews them).

The rock is the TAN SANDSTONE cliff: the layer setup of Prefabs/Rocks/Cliffs/Cliff_ErodedSandstoneWall/Data/Cliff_ErodedSandstoneWall_Sandstone.emat
(Color 0.385 0.225 0.172, CliffBlocksCream / SandCream / ScreeCream / SandstonePaleCream with their NMO and DETAIL_MASK, NormalPower 1.25,
CavityFromAO 0.2, GlobalLayerGlobalAO 1.2). That cliff's UV runs at about 90 m per UV unit (measured on the FBX, median 90.5 m); the room's UV1
does the same (1 / 90 per metre), so the same tiling number means the same size of rock on both. Tilings differ from the cliff's only where the cliff
falls under the project's 1024 px/m minimum on its 4K maps:
    layer 1  cliff 10    (9.0 m per repeat,  455 px/m)  -> 22.5 (4.0 m, 1024 px/m)
    layer 2  cliff 32.6  (2.76 m, 1484 px/m)            -> 32.6 (same)
    layer 3  cliff 26.6  (3.38 m, 1212 px/m)            -> 26.6 (same)
    layer 4  cliff 21.4  (4.2 m,  975 px/m)             -> 24.0 (3.75 m, 1092 px/m)
"""
UV1_M_PER_UNIT = 90.0
LAYERS = [   # (BCR, NMO, DETAIL_MASK or None, tiling, DetNormal, MaskSharpness, rotation)
    ('CliffBlocksCream', 'CliffBlocks', None, 22.5, 1.5, None, 0),
    ('SandCream', 'Sand', 'Sand', 32.6, 1.15, 0.75, 0),
    ('ScreeCream', 'Scree', 'Scree', 26.6, 1.25, 0.75, 0),
    ('SandstonePaleCream', 'SandstonePale', 'SandstonePale', 24.0, 1.15, 0.65, 90),
]
CLIFF_COLOUR = (0.385, 0.225, 0.172)
# per model and slot: (underground: no sky light as the tunnel kit, colour, dirt opacity)
EMATS = {
    'TT_Room_Alcove': {
        'Shell': (True, (0.31, 0.18, 0.14), 0.85),      # the shady look: the cliff colour at about 80 %; no sky light, the dark probe of the prefab does the rest
        'Outer': None,            # unseen, underground: the existing TT_Ground.emat
    },
    'TT_Room_CliffDwelling': {
        'Shell': (False, (0.35, 0.205, 0.158), 0.95),   # inside: a little smoked
        'Outer': (False, CLIFF_COLOUR, 0.95),           # the cliff face: exactly the cliff's colour
    },
}

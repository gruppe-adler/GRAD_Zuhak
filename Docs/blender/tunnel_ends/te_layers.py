"""Surface layers of the tunnel ends, one place for the preview (te_preview.py) and the .emat (te_install.py).
(texture base, colour, repeats over 32 m). Mask on UV set 2: R -> layer 2, G -> layer 3, B -> layer 4."""
W = 'Assets/Tunnels/TT/Support/Textures/TT_Sup_Wall'
L = 'Prefabs/Rocks/Cliffs/_Layers/CliffLayer_'
EARTH = (W, (0.80, 0.68, 0.54), 24)
GRIT = (L + 'Sand', (0.40, 0.37, 0.35), 34)
SOOT = (W, (0.17, 0.14, 0.12), 24)
LAYERS = {
    # hard rock: the dark stone, a little greyer than the earth so that the band reads as another material
    'HardRock': [EARTH, (L + 'StoneDark', (0.62, 0.64, 0.66), 16), GRIT, (L + 'StoneDark', (0.22, 0.22, 0.23), 16)],
    'Collapse': [EARTH, (L + 'StoneTan', (0.47, 0.37, 0.26), 19), (L + 'Scree', (1.0, 1.35, 1.55), 20), SOOT],
    'DigFace': [EARTH, (L + 'StoneTan', (0.45, 0.35, 0.24), 21), GRIT, SOOT],
    'Latrine': [EARTH, (L + 'StoneTan', (0.44, 0.36, 0.27), 22), GRIT, (W, (0.30, 0.24, 0.18), 24)],
}

"""The MatPBRMulti layers of the reworked rooms (read by rw_preview.py and rw_install.py). Tiling is on UV set 1, the kit's
1/32 per metre: tiling T repeats T/32 times a metre, so a 2K layer gives T/32 * 2048 px/m and a 4K one T/32 * 4096.
Colours multiply the layer (linear), set from each texture's measured mean (linear sRGB) to land on the wanted tone:
  TT_Sup_Wall  mean (0.176 0.104 0.045)  x (0.8 0.68 0.54)  = the tunnels' TT_Earth, unchanged       24 -> 1536 px/m (2K)
  StoneTan     mean (0.512 0.398 0.266)  x (0.42 0.33 0.23) = (0.215 0.131 0.061) fresh, paler earth  22 -> 2816 px/m (4K)
  Sand         mean (0.343 0.202 0.097)  x (0.40 0.37 0.35) = (0.137 0.075 0.034) trodden floor grit  34 -> 4352 px/m (4K)
  TT_Sup_Wall  mean (0.176 0.104 0.045)  x (0.17 0.14 0.12) = (0.030 0.015 0.005) soot, same tiling   24 -> 1536 px/m (2K)
Mask order (MatPBRMulti): layer 2 = R, 3 = G, 4 = B, each over what is below it."""
_L_DIR = 'Prefabs/Rocks/Cliffs/_Layers/'
EARTH = dict(bcr='{4633A465D4B012AE}Assets/Tunnels/TT/Support/Textures/TT_Sup_Wall_BCR.edds',
             nmo='{6FBB352C15E3D3B9}Assets/Tunnels/TT/Support/Textures/TT_Sup_Wall_NMO.edds',
             tif=('Assets/Tunnels/TT/Support/Textures/TT_Sup_Wall_BCR.tif', 'Assets/Tunnels/TT/Support/Textures/TT_Sup_Wall_NMO.tif'),
             tiling=24, color=(0.8, 0.68, 0.54), rough=1.0)
FRESH = dict(bcr='{88C99B64B7A637E7}Prefabs/Rocks/Cliffs/_Layers/CliffLayer_StoneTan_BCR.edds',
             nmo='{B01120F66ED16579}Prefabs/Rocks/Cliffs/_Layers/CliffLayer_StoneTan_NMO.edds',
             tif=(_L_DIR + 'CliffLayer_StoneTan_BCR.tif', _L_DIR + 'CliffLayer_StoneTan_NMO.tif'),
             tiling=22, color=(0.42, 0.33, 0.23), rough=1.0)
GRIT = dict(bcr='{400909965D675648}Prefabs/Rocks/Cliffs/_Layers/CliffLayer_Sand_BCR.edds',
            nmo='{78D1B204841004D6}Prefabs/Rocks/Cliffs/_Layers/CliffLayer_Sand_NMO.edds',
            tif=(_L_DIR + 'CliffLayer_Sand_BCR.tif', _L_DIR + 'CliffLayer_Sand_NMO.tif'),
            tiling=34, color=(0.40, 0.37, 0.35), rough=1.0)
SOOT = dict(EARTH, tiling=24, color=(0.17, 0.14, 0.12), rough=1.0)   # the same earth, blackened: soot is a deposit, the earth shows through
LAYERS = {'default': [EARTH, FRESH, GRIT, SOOT]}

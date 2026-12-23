# Rock crawls (`TT_P_*_Rock`, `TT_Trans_*_P_Rock`) - 2026-12-05

Why one has to lie down here: the diggers met a bed of hard rock, picked at it and went underneath. Seven pieces, each the
standard kit piece (same joints and openings) with a broken rock bed, wall blocks, spoil and earth banked against the rock.
Built in the Workbench; **not yet tried in game**.

## Rebuild
    blender --factory-startup -b --python rock_build.py        staging/ (FBX, masks, manifest.json); CL_ONLY=Dogleg,Trans for some
    python rock_install.py                                     metas, masks, emats, FBX, prefabs into the addon
    python rock_install.py build                               the running Workbench builds them
`rock_render.py -- <decoded ST_Soil_01_1m .dds folder> <out> 48 [shots]` previews them.

## Limits kept by the build
- No rock inside the crawl space: half width 0.50 m, height 0.70 m (`clearance` in manifest.json).
- Every material slot under 65k triangles: the bed and the blocks have a slot each (two emats with the same content, so the
  engine does not merge them); on long pieces the earth banking is coarsened until it fits.
- The mix of layers is in `rock_layers.py`; the mask per piece says where beds, dust and fresh stone show.

## Generator
`GZ_TunnelGrower.KindWeight` gives `_Rock` pieces half weight, like the `_A` / `_C` variants. Rebuild the generator's
catalog to pick the new prefabs up. The two transitions are placed by hand, as all transitions are.

## A trap
`Shell.world(s, x, z)` (along, right, up) is left-handed: a winding that looks outward in those numbers faces inward in the
world. Cycles draws back faces, so previews do not show it; the engine culls them.

## Low-poly rebuild (2026-12-23)

`rock_lowpoly.py` builds the seven crawl pieces at 21-46k triangles instead of 86-173k and bakes the fine relief into one normal map per
piece (`GlobalNMOMap` in its two `TT_Rock_*` materials). Collider and mask are unchanged. `../lod_rework/install_models.py` puts them
into the addon.

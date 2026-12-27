# Tunnel ends that show why the digging stopped

Eleven end pieces next to the plain flat walls `End`, `C_End` and `P_End`, which stay.

| Kind | What it shows | Sizes |
|---|---|---|
| `Plug_HardRock` | a band of hard dark rock: the earth walls run out into broken, bedded rock | walk, crouch, crawl |
| `Plug_Collapse` | the roof came down: a slope of earth up to a dark gap under a hollow | walk, crouch, crawl |
| `Plug_DigFace` | work left lying: a stepped face with pick marks, loose earth, baskets (not in the crawl size) | walk, crouch, crawl |
| `Plug_Latrine` | the last stretch widened into a chamber with a pit | walk, crouch |

Prefabs: `Prefabs/Tunnels/Pieces/{Standing,Crouch,Prone}/{,C_,P_}Plug_*.et`. Stones, baskets, pit basin and plank cover are child prefabs, never part of the mesh.

## In the tools

- **By hand:** every size is a cap in the catalog (`GZ_TunnelCatalog.c`: a name with `Plug_`). Rebuild the catalog after installing.
- **Generator:** with *Varied ends* on (default), a plain dead end gets hard rock, collapse or digging face where one fits, else the flat wall. The place decides which one, not the random numbers, so a seed still grows the same network. The latrine is placed by hand only.
- New end pieces must have `Plug_` in the name. A name with `End` and without `Plug_` becomes the plain cap of its size.

## Building

    blender --factory-startup -b --python-exit-code 1 -P Docs/blender/tunnel_ends/te_build.py -- <stage> <HardRock|Collapse|Latrine|DigFace> <S|C|P>
    blender --factory-startup -b -P Docs/blender/tunnel_ends/te_preview.py -- <stage> <pictures> TT_C_Plug_Collapse ...
    python Docs/blender/tunnel_ends/te_install.py <stage> <install folder>      (then copy: textures and metas, materials, FBX, prefabs)

- The first 6 cm are exactly the joint ring of the kit.
- The shape is one function (`pos()`); the fine model for the bake samples the same function more finely. Smoothing subdivision instead left ring marks in the relief.
- Surfaces are in `te_layers.py`, used by both the preview and the materials. Only textures that were in the addon already.
- The builder checks each LOD and the collider for open edges, holes and back faces with rays from inside.

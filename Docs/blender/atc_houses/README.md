# Terrain-core houses: our surfaces

The village houses, courtyard walls and small mosques come from the addon ArmaTerrainCore (`60B524F7A5AE96A8`). Its materials were too dark and grey next to our own buildings. The files here write new materials for them.

## How placed houses pick it up

- Each new `.emat` has the **dependency's own path and GUID**, so it replaces the original for every house, already placed or not. No world layer is changed.
- To get an original back, delete our file and its `.meta`.
- **Write every setting.** The game appears to merge our file into the original: what our file leaves out keeps the original's value. `AO_3 0` of the original turned the cracked mud of `House_L_1` pitch black in the shade; old roughness and specular values made stone and wood shine blue. `full()` in `ah_write.py` adds the neutral value for everything a recipe does not set. A Blender preview cannot show this fault, it only reads our file.
- `MudUserOpacity 1` / `DirtUserOpacity 1` multiply the layer by a value of the placed object, 0 if it has none (read from the shader). They stay 0 here, otherwise bare patches and dust are invisible.
- Prefabs of the dependency are never copied, that is likely against its terms. Parts that have no material there (see below) stay white.

## What a material consists of

| Part | Source |
|---|---|
| Layers | Our photo scans (clay, mud, cracked plates, lime plaster, concrete, `MUDBRICK`, `FIRED`, worn plaster `OLD`, worn concrete `CONW`; the last four from `ah_bricks.py`; clay and plaster that cover whole walls from `ah_even.py`), the game's field stones and wood |
| Where which layer goes | The mask the dependency painted for that house |
| Weathering in colour | `TCH_<house>_MCR`: run-off below parapets, sills and beam ends, damp foot, soot over some doors and windows, darker below eaves, bleached tops, repairs, paint washed down |
| Dust and missing plaster | `TCH_<house>_VFX`: red = dust on ledges, tops and at the foot, green = plaster gone; the material shows what is below: sun-dried mud brick in the wall's own colour on village houses (`ADOBE`), rough rammed earth on a few (`EARTH`), pale fired brick in earth mortar in the bazaar and on the mosques (`FB`) |
| Cracks | Layer `CRACK` = the clay of the wall with the relief `HouseLayer_ClayCracked`: drying cracks in a few patches, no dark lines. Covering whole walls with cracks looked wrong in the game |
| Relief of the house | `TCH_<house>_NMO`: thickness of the broken plaster edges, eroded foot, uneven hand-laid surface |
| Far models | The dependency's picture says only where wall and opening are; the colour is that of the new walls |

`ah_spec.py` holds all colours and sizes: wanted mean colour in sRGB 0..255, metres for one repeat. `ah_write.py` works out the factors and warns when a scan is too dark for the wanted colour (the factor stays at 1 or below).

## Even clay and plaster (2026-12-27)

`ah_even.py [clay] [cracks] [plaster]` pieces 4 m tiles together from turned and mirrored cuts of our own scans, so no blotch, band or crack comes back every 1.3 to 1.6 m:

- `HouseLayer_ClayEven`: hand-laid clay with sandy grain. The upper fifth of the scan is left out, it shows a lattice of canes that turns into drawn rectangles.
- `HouseLayer_ClayCracked`: relief only, the same clay with cracks in patches.
- `HouseLayer_PlasterWorn`: calmer version, the mean colour is unchanged. The mosque, the gate and the barracks use it too.
- `HouseLayer_PlasterPale`: the same picture paler, for light walls.

Read our `.tif` files with PIL, not with `cv2.imread`: OpenCV multiplies colour and normal by the alpha channel (roughness, occlusion). The relief then leans and every crack becomes a flat slope.

## Colour rule

`soil()` in `ah_spec.py` runs over every clay, plaster and dust colour at the end: lightness stays, hue and strength go to those of the new soils (`Docs/blender/ground`). Clay is a touch yellower and paler than the soil. A colour typed into a recipe is therefore not the final one. Paint, tiles, wood, metal, concrete and field stones are left alone.

## Where the weathering comes from

`ah_maps.py` works on the positions of the model, not on the picture, so nothing breaks at a UV seam:

- **Water** starts at every surface that faces up and at every beam, shutter and roof edge. A streak ends after 0.4 to 3 m, different for each.
- Bricks only show where the maps say so. Where the dependency's mask asks for a whole wall of bricks, the rough coat of clay under the lime lies there instead. No red European brick (user, 2026-12-26).
- Large plain surfaces (flat roofs, whole walls) must not use a layer with stains or seams one can recognise: `MosqueV5Layer_PlasterOld` and the game's `ST_Concrete_Bare_01` showed the same blobs every 2 m on every roof. `OLD` and `CONW` are 4 m tiles laid three times over themselves instead.
- `stain` = strength of the run-off, 0.55 for walls, 1 for sheet iron.
- **Plaster** breaks off at outward corners, round openings and at the foot. `off` is the share of the outer walls.
- **Soot** sits only over openings 0.5 to 2.2 m wide, and only over some of them.
- Photo scans break up all edges. Options per house stand in `MAPS` in `ah_spec.py` (`streak`, `off`, `rise` = height of the damp foot, `brown` = warm stains for lime walls, `paint` = colour running down from painted bands).
- Sheet iron uses the same maps with `thick=0`: rust instead of missing plaster. `Shed_Ind04` has none: its second UV set stacks walls and roof on each other.
- The clay colours are for clay and plaster only. Metal is galvanised grey or has the paint of the original (`bare`, `painted`); `Metal_Door`, `Metal_Door_2`, `Metal_A` and `metal_blue` are planks in the original and here (`planks`), concrete is grey (`CBARE`, `CWOOD`), tiles are glossy (`GLAZE`).

The relief is drawn for the second UV set. The engine keeps separate tangents for it (shader variant `TSPACE2`), so it stays right where the two sets are turned against each other.

## Steps

1. Decoded models (`mesh/`), pictures and prefabs of the dependency (`atc/`) are expected in the work folder `Documents/Shashpul_atc_houses`. They are not kept in the repository.
   Models whose first UV set is the one without overlaps (`cncblock_T`, `dum_istan2`, `dum_istan3_hromada`, `Door_01`) need a copy `<name>_uv_lod0.npz` with `U1 = U0`.
2. `blender --factory-startup -b --python-exit-code 1 --python ah_open.py`: how much sky each spot sees.
3. `python ah_even.py` (even clay and plaster, about a minute), `python ah_write.py maps`, then `python ah_write.py`: everything goes to `engine/` in the work folder.
4. `python ah_write.py install textures`, wait for the `.edds`, then `install materials`.

`python ah_write.py` also carries over how the original is drawn (`Cull none` on thin sheet metal, `DisableInteriorProbes`, `DisableUserAphaInShadow`) from the originals in `base/`.

## Far models

- The wall colours of the far models are set by measurement: near and far model in the same light, back faces left out as in the game, mean colour of the house in the picture. Repeat this after changing a wall colour.
- Some far models (`House_L_8`, `House_K_5`) have wall triangles that face inwards, so a dark inner side shows from some directions. This is in the dependency's models. The normals stored in the files face the same way, so no material can close these gaps.
- Packed normal in an `.xob` vertex (the 4 bytes after the position): bits 0-8 angle of the tangent (not checked), bit 9 set = Z positive, bits 10-20 = Y, bits 21-31 = X, both 0..2047 for -1..1, |Z| = 1 - |X| - |Y|, then normalise.

`atc_guids.json` lists the dependency's GUIDs and paths, read from its resource database.

## Left as they are

Floors, tiles and one wall of the game's own houses (`Floor_1..3`, `House_Wall_01`, `House_Tile_01`, `mermer`), `Tinwall_02`, `h_Int_Walls`, `dum_istan3_hromada2`, `dum_istan3_hromada_in`, the conveyer, awnings, market stalls, wrecks, posters and rocks.

Five parts have no material in the dependency and show up white: window frames of `House_C_9`, one inner wall of `House_C_4_Police`, posts of `House_C_2`, slot `housel_01` of `House_L_1_EP1_Full` and slot `house_k_5_multi` of `House_K_5_EP1`. Only a copy of the prefab could change that, so they stay as they are.

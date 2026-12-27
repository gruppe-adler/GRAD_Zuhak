# Ground surface GZ_TanSandstoneDirt_01

Soft tan soil with real relief, and a clutter set of small tan sandstone pieces.

| Script | Writes |
|---|---|
| `gz_ground_sand.py` | `GZ_TanSandstoneSand_BCR/NHO.tif`: a 4 m tile at 1024 px/m, three scans mixed so that no repeat shows; `PATCH` and `LONE` set how many pebbles |
| `gz_stones_tan.py` (Blender) | Three patches of stones, 2 to 30 cm before scaling, once for tan and once for grey ground, LOD0 to LOD2, coloured by the cliffs' sandstone layer |
| `gz_ground_write.py` | The terrain material, stone material, clutter settings and all metas |

Everything goes to `Documents/Shashpul_ground/engine`, not into the addon. The scans are expected in `Documents/Shashpul_ground/scans/<name>`.

## What the terrain shader does

Read from `ps_enfterrain_detail`:

- Near: `Color * (detail + MiddleBCRBlend * MiddleColor * (middle map - its mean))`
- Far: `Color * MiddleColor * middle map`

So:

- `MiddleColor * mean of the middle map` must equal the mean of the detail map (linear). Otherwise the ground changes colour with the distance.
- `GZ_GreySandstoneDirt_01` uses one sand photo for both maps, so its `MiddleColor` is 1. With the old 0.23 it was four times darker in the distance.
- A middle map must not show single stones. The old surface used its gravel photo there at 16 m a tile, which drew gravel as large cobblestones over everything.
- `NHO`: R and G are the normal (DirectX), **B is height**, A is occlusion. The old map had the normal's Z in B, so parallax had nothing to work with.

## Clutter

- `Occurrence` is the chance per spot in percent, not a weight. Whole numbers only: 0.5 gives `Unexpected data` in the log and the rest of the file is not read. For less, lower `Density`.
- `c_set_Dirt_01_tan` belongs to `GZ_TanSandstoneDirt_01`, `c_set_Dirt_01_grey` to `GZ_GreySandstoneDirt_01`. `c_set_Dirt_01_red` is shared by four others and was left alone.
- A new clutter set shows only after the world has been loaded again (`not in cache! Config reload needed` in the log). Until then the surface has no stones at all.
- `GZ_GravelDirt_01` uses `c_set_gravel_01` (see Gravel ground): the tan stones, 1 % each. The red set covered the ground with large red plates.
- The engine draws at most 32 different clutter models at a time (`Maximum number (32) of simultaneous clutter models reached!`). Small leftovers of `Grass_02_aut`, `Grass_03` and `Grass_03_coastal` bring six models each. Procedural blades (`PlantMat`) do not count.

## Valley

- `GrassTakistan_Light` lies almost only in the irrigated valley (96 % of its paint), so it is a lush meadow, not dry ground: `gz_ground_valley.py`, blades in `GZ_cp_grass_valley.emat`.
- About 39 ha of the valley are not painted at all (`default`). They show the satellite map and no grass.
- Do not use "Remove Surface Layer" in the Terrain Tool on a painted surface: it fills the gaps with `default` (unpainted ground), not with the neighbouring surface. To replace a surface, swap its entry in the surface list instead ("Change Layer's Material..." in the tool, or the `MATS` chunk of `Terrain.terr` with Workbench closed); the painting stays as it is.
- Swapped 2026-12-27: `Grass_02_aut` -> `GZ_DrySteppe_01` (dry hills), `Grass_03` -> `GZ_Grass_Green_01_Short`, `Grass_03_coastal` -> `GZ_Grass_Green_02_Short`. The three old ones brought six clutter models each. Scripts: `gz_ground_steppe.py` (textures), `gz_ground_hill.py` (materials, plants).

## Hill soil

- `GZ_HillDirt_01` takes the place of `Dirt_02` (27 % of the map). Order: `gz_ground_hilldirt.py detail`, `middle`, `view`, then `gz_ground_hilldirt_write.py`. The mean colours of the finished files stand in `<staging>/hilldirt_means.txt` (line 1 detail, line 2 middle map).
- `Dirt_02` was flat because its relief map had no height, and it looked stamped because it used a single ready-made group of 11 stones on 30 % of all spots.
- Its middle map is made of aerial photos at true size, so the ground keeps shape from afar. Broad brightness and broad slopes have to be taken out of the 4 m tile, or it shows as a grid of dots.
- Stones: `c_set_hill_01` has two collections and one of the game's patch masks: thin scatter nearly everywhere, stony patches in between.
- No plants in the surface: clutter has no slope limit and tilts plants with steep ground. They come from the scrub generator (below).
- Colour set against three photos of the place: dry ground in the sun has lightness 70 to 74, chroma 12 to 25, hue 67 to 77 on screen.
- Average 4096 px float32 pictures with `dtype=np.float64`: the plain mean over all pixels is up to 25 % off.

## Gravel ground

- `GZ_GravelDirt_01` takes the place of `DirtTakistan_Dark` (23 % of the map): a pale, greyer gravel, so it differs from the warmer hill soil. Until the surface is swapped in the terrain ("Change Layer's Material..."), `DirtTakistan_Dark.emat` holds the same content; delete it afterwards.
- Order: `gz_ground_gravel.py detail`, `middle`, `view`, then `gz_ground_gravel_write.py`. The mean colours stand in `<staging>/graveldirt_means.txt`. The methods come from `gz_ground_hilldirt.py`.
- Stones: `c_set_gravel_01`, a very thin scatter with a few stonier patches.
- `Color` was calculated from the hill soil's, a little darker and greyer.

## Packed earth

- `GZ_PackedEarth_01` takes the place of `Dirt_03` (2 % of the map: open ground on the valley floor, slope south of the red cliff): beaten soil, crumbly spots, faint drying cracks in patches.
- Order: `gz_ground_packed.py detail`, `view`, then `gz_ground_packed_write.py`. The mean colour stands in `<staging>/packedearth_means.txt`. The middle map is the hill soil's, at 49 m.
- `c_set_packed_01`: next to no stones, only models the hill soil uses already.
- Compare soils on the same patch in the same light: copy one material into the surface under the camera, rebuild, capture. The light in the editor changes the measured lightness by more than 10.

## Loose earth

- `GZ_LooseEarth_01` takes the place of `Dirt_01` (1.4 % of the map: under the river in the northeast, a strip at the northern map edge, patches in the valley). Crumbly earth with small clods; a plain dirt with its own pattern, a little warmer than the gravel.
- Order: `gz_ground_loose.py detail`, `view`, then `gz_ground_loose_write.py`. Mean colour in `<staging>/looseearth_means.txt`. The middle map is the gravel's, at 53 m. Stones only (`c_set_loose_01`), no plants, because of the river.
- No satellite photo on the hills: all four own dirts (hill soil, gravel, packed earth, loose earth) have `SatMapBlend 0`.
- The occlusion channel (NHO alpha) must average about 0.95, in the middle map too. The aerial scans average 0.15, which made the ground half as bright and nearly black in the shade; `save()` lifts it now.
- `Dirt_01`, `Dirt_02` and `Dirt_03` are base-game names: a file of ours there is merged with the original (`Dirt_01` and `Dirt_03` bring `SatMapBrightness 0.3`), so a preview in those slots can differ from the real material.
- The four `Color` values were lowered together by 0.78 after the occlusion fix; sunlit ground measures lightness 77 on screen, as before.

## No repeat at middle distance

- The first middle map was 40 m wide, made of two layings of the same scans. Its pale and dark blotches showed as a grid on the hills (user, 2026-12-27).
- Now `scatter()` in `gz_ground_hilldirt.py` pieces a 57 m tile together from 81 round pieces of the two aerial scans, each from another spot and turned. Pale and dark blotches are evened out first.
- Blotches of 30 / 60 / 120 cm on the ground, as contrast: before 0.106 / 0.082 / 0.054, now 0.042 / 0.029 / 0.019. Measure this for a new middle map and look at a 4 x 4 tiling.
- The four own dirts repeat at different lengths (57, 57, 49, 53 m), so borders do not line up.

## Scrub generator

`Prefabs/WEGenerators/Vegetation/GZ_ScrubGenerator.et`, script `Scripts/Game/Generators/GZ_ScrubGeneratorEntity.c`, prefabs written by `gz_scrub_write.py` (table `K`). Compile the script before the prefab is loaded: Workbench drops classes it does not know.

- Use it like the stone generators: draw a closed spline and put the generator under it as a child. It only plants inside that shape.
- **Colonies.** Plants stand in patches of one species: dense in the middle, uneven outline, loose edge, a few plants around it, 10-25 % companions. Old large plants in the middle, young ones outside. Between the colonies the ground is bare. A species rules some stretches of land (45 m) and is missing from others.
- **Moisture decides the species.** Runoff over the terrain is worked out first, 80 m beyond the shape: every 4 m square drains to its lowest neighbour. Much water on gentle ground = moist. North faces count as a little moister. Rivers and canals of the world make a strip of 5 to 25 m along them moist, depending on their width; water in caves does not count.

| Ground | Colonies |
| --- | --- |
| Open dry slope | thorn cushions, wormwood, thistles, wild rhubarb, dry steppe grass, saltbush |
| Hollows, slope feet, gully edges | tall wormwood, golden grass, wild rose, Ephedra-like dwarf juniper |
| Gully floors and banks | willow, green reed grass, meadow herbs, dock, nettle |
| Water's edge only | reeds |

- Picked after the vegetation described for a dry slope 6 km from Bamiyan (up to 15 % cover, single plants and small colonies of Acantholimon, Artemisia persica, Astragalus, Cousinia, Rheum ribes, Haloxylon; Edinburgh Journal of Botany, paper on Phlomidoschema parviflorum) and for Band-e-Amir (Rangelands 2010). The models are the game's own plants that come closest, referenced only. Real species that differ: cushions = dry heather, rhubarb = small burdock.
- Calculated with the real heights and rivers, plants per hectare: steep dry hill about 550, gentle dry slope 1000-1450, hollows 1700-2200, river banks 2100. Ground covered: 2-4 % dry, 5-8 % in between, 10-17 % moist.
- Nothing grows above `Max Slope` (40 degrees), plants thin out over the last 12. All stand upright. The middle of large stream beds stays clear. Roads, rivers, tracks, power lines and objects are avoided.
- Sliders to try first: `Scrub Amount` (plants per colony) and `Dry Ground Share` (colonies on dry ground). Per species: the cluster's density, radius, spacing and moisture range.
- `Print Water Stats` writes the moist share, the time needed and the colonies and plants per species to the script log.
- Plain circle clusters still work. There, a prefab with `_dry` in its path counts as hardy and may also stand on dry ground.

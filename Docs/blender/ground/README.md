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

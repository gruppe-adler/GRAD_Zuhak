# Stone stair generator

Rows of stones across a spline, spaced by how fast the terrain climbs. Stones are cut from
`Meshy_AI_Desert_Stone_Stairway_20261130_generate.fbx` (original in Downloads, not in the addon).

## Use
1. Draw a SplineShapeEntity or PolylineShapeEntity up the slope.
2. Add `Prefabs/Generators/SP_StoneStairGenerator.et` as its child.
3. Tick `Regenerate` to place the stones again. `Width` defaults to 2 m. Rows narrow where the ground climbs more than `Max Side Slope` (30 deg) to the left or right;
   each side is measured separately, and 90 turns this off. Rows follow `Step Rise`, `Min Run`, `Max Run`. If the stone fronts face uphill, set `Yaw Offset` to 180.

## Level steps (`Steps` on)
- Rows and tread heights come from one evened-out profile: median of the ground across the path, averaged over 1 m,
  never going down. Treads are level; bumps and side tilt are not followed. Rows are at most 1 m apart.
- `Prefabs/Rocks/StairStones/Earth/`: 4 middle pieces (0.56 x 1.1 m) and 2 + 2 side pieces that slope 0.36 m down to the
  left or right, outside the walking width. Fixed size (the engine only scales uniformly); the next step covers the back.
- Terrain only: both slots are `MatTerrainObject` with vertex colour R 0 everywhere, so the pieces show just the painted
  ground. Fronts slope at 50 deg (user's choice after trying 35, 45, 60; the projection stretches about 1.6x there). Slope: the `lean` factor in
  `s9_earth.py` (0.84 = 50 deg, 0.58 = 60 deg, 1.0 = 45 deg). Own front textures were tried and rejected: they never matched. `SP_StairEarth_Ground_*` are unused.
- Build: `s9_earth.py`, then `s10_earth_wb.py` (first time only).

## Stones missing on one side
The tread is level; where the ground tilts sideways, the high side rises above it and covers stones (invisible, same texture).
`Tread Height` towards 1, or a positive `Step Lift`, counters that. `Row Level` below 1 sinks stones on the low side into the
earth piece: set it to 1.

## Row irregularity
`Gap` and `Gap Random` (spacing), `Forward Jitter` (stones out of line forward/back), `Jitter` (turn, tilt, size, height),
`Stone Forward` (moves all stones), `Sink` (positive = lower), `Row Level`.

## Files
- `Scripts/Game/Generators/SP_StoneStairGeneratorEntity.c`
- `Prefabs/Rocks/StairStones/SP_StairStone_01..08.et` plus `_Grey` and `_Red` variants (24 prefabs)
- `Prefabs/Rocks/StairStones/Data/`: FBX (LOD0-3 at 700/320/150/70 tris, convex `UTM_` collider), 3 `MatPBRMulti`
  materials, shared 2K `SP_StairStones_NMO`. One stone texture per material: the ground contact is darker
  vertex colour plus occlusion in NMO alpha, never a second layer (user requirement)
- Base prefabs set `PixelSizeScale 4` and `LODFactors 4 4 4 4` (as the debris rocks do) so stones do not vanish at distance, and
  `ObjectHeightmapBias 1` against solid-black stones from terrain heightmap shadow (cause not yet confirmed in engine).
- Stone pivots sit on the ground line; 9-14 cm of each stone is below it.
- Stones are closed rounded shapes: a smooth surface fitted through each scanned top (the original has no undersides),
  two UV islands with the seam below ground. Straight extruded walls were tried first and rendered black in-engine.

The generator holds the stone GUIDs and widths in code: adding or swapping stones means updating
`STONE_GUIDS`, `STONE_WIDTHS` and `STONE_COUNT`.

## Status (2026-11-30)
Not yet compiled or imported in Workbench. The look was checked in Blender only, with a Python copy of the row rules.
To check in engine: script compiles, assets import, stone facing, characters walking over the stones, bullet hits.

## Open
Grow the kit to about 36 stones plus pebbles, per-point width, edge stones.

## Build scripts
`Docs/blender/desert_stairs/` (Blender 4.5, `--factory-startup`). `a_`..`k_` build the whole-stairway asset
`Stairs_DesertStone_01`; the stones need `a_work`, `b_feat`, `c_seg`, then `s1_cut`, `s2_assets`, `s2b_tif`, `s3_wb` (first time only), `s4_update`. The saved `s2_assets` already includes the contact shading.
Paths are passed as arguments; some scripts hold positions measured on this one model.

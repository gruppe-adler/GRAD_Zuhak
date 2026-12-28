# Concrete canal

Short cast concrete channel pieces that follow a river line. They replace the two hand-offset kerb lines of the north canal.
The generator is `Scripts/Game/Generators/GZ_ConcreteCanalGeneratorEntity.c`; it goes under a `RiverEntity` or a spline.

## Files

| Script | What it does |
| --- | --- |
| `cc_profile.py` | Measures of the channel, list of pieces and corner angles |
| `cc_masks.py` | Mask and relief map shared by all pieces |
| `cc_build.py` | All models with 4 LODs and colliders |
| `cc_place.py` | Shape and place of the two special pieces (weir adapter, chute) from the canal's points |
| `cc_layout.py` | Python copy of the generator's layout, with a test for gaps |
| `cc_view.py` | Preview renders with the engine's layer mixing |
| `cc_sculpt.py` | Lists where the ground is in the way; changes nothing |
| `cc_write.py` | Writes the engine files, staged outside the addon; `install` copies them in |

Build output, staged files and pictures are in `Documents/Shashpul_concrete_canal`. `cc_view.py` and `cc_sculpt.py` read
the canal points and the ground from `.npz`/`.npy` files that are exported from the world layers and the terrain; these files
are not kept in the repo.

## Measures

Water at 0. Kerb top +0.16 m, channel floor -0.30 m, foot -0.72 m. 0.80 m wide outside, 0.445 m inside at the water, so a river
0.5 m wide ends inside the walls. Straight pieces 4, 2, 1 and 0.5 m; corner pieces every 5 degrees up to 60, then 70, 80 and 90.
Corner models turn right; for a left turn the generator uses the same piece from the other end.

## Generator values for the north canal

| Line | Foundation | Turn After End | Own Stretches (from, to, prefab) |
| --- | --- | --- | --- |
| `canal_north` | 0 (stone walls carry it) | 8.32 | 42.0 to 45.7 empty (buried pipes); -52.50 to -48.509 empty (concrete pipe); -48.509 to -42.918 Chute, Covers End |
| `canal_north_middle` | 3 | 0 | -4.473 to 0 WeirAdapter, Covers Start |

Negative values count from the end of the line. The `canal_north` values are valid once its point 8 is moved onto the axis of the
concrete pipe, to (1183.30, 1054.65), and its water is 0.5 m wide everywhere. The last points of `canal_north_middle` need the
widths 0.5, 0.9, 1.15 and 1.15 m.

## Install order

1. `cc_write.py install textures`, wait for the `.edds`
2. `cc_write.py install materials`
3. `cc_write.py install models`, then `rebuild` and wait for the `.xob`
4. `cc_write.py install prefabs`, `rebuild`
5. Row for `Prefabs/Structures/Irrigation/ConcreteCanal/Data` in section 4 of `THIRD_PARTY_TEXTURES.md` (geometry masks, no new
   outside source) and `Prefabs/Structures/Irrigation/ConcreteCanal/Data/*.tif` in `.gitignore`

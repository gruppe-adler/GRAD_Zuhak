# TT rooms: quality pass and LODs (2026-12-23/24)

Status: all 14 clay rooms built, checked and STAGED, **not installed**. The user sees the pictures first. Nothing was seen in
the engine. TT_Room_CliffDwelling and TT_Room_Alcove were not touched and not examined; the TT_Pow_Room_* cable models neither.

- Staging: `C:\Users\nomisum\Documents\Shashpul_rooms_quality\build\<room>\` (`<room>.fbx`, `_NMO.tif` 2048, `_MASK.tif` 1024, reports)
- Pictures, old left, new right: `C:\Users\nomisum\Documents\Shashpul_rooms_quality\cmp\<room>.jpg`; LODs: `cmp\LODs_*.jpg`
- Scripts: `Docs/blender/rooms_rework/rq_*.py` (new); the older `rw_*.py` are unchanged and still used for recipes, layers and install

## Cause of the creases
They were in the mesh, not in the normal map or the custom normals (they stay in a grey render without any map). The rooms were
still the kit's separate solids: the doorway tubes dive through the room shell and leave an open seam round each arch.
Decimation then left long slivers and folded faces along the 45 degree wall feet, niches and jamb feet, and the kit's UVs were
stretched into streaks there.

## What was done
1. The room's air is flooded in a 4 cm voxel volume and turned into one continuous surface; edges are rounded unevenly.
2. Broad shape in the mesh, own recipe per room: lumps, sags, leaning walls, hollows (thin partitions, doorways, lamp brackets
   and the middle of the floor are limited or kept).
3. New charts; UV1 (tiling) and UV2 (Atlas) are the same projection, so one tangent frame serves both.
4. Fine detail in the normal map only: tool marks, spalls, bedding, cracks, gouges, smears. No stones in mesh or maps.
   The pebbles in the pictures come from the existing scanned TT_Earth layer.
5. LOD1..3 are edge collapses whose vertices are a subset of LOD0 with the same UVs and normals.
Joint parts (flange, collar, last 0.30 m of each doorway) are taken from the installed model. Slots TT_Earth and TT_Ground,
names, sockets and texture names are the same. The collider UTM_<room> is a copy of the new LOD0.

## LOD argument (Bohemia wiki, "Level Of Detail" / "Model Performance")
The engine switches when the size on screen halves, and that rule holds exactly when each LOD has half the triangles of the one
before. Hence 100 / 50 / 25 / 12.5 %. The installed rooms already had LOD1 and LOD2 (Armory also LOD3), near 50 and 20 %. So
the gain is the added LOD3 and cleaner levels: LOD1 and LOD2 are about the same size as before, LOD2 mostly somewhat larger.
A 6 % LOD4 was tried and dropped: walls moved 0.3 to 0.6 m and holes appeared.

## Triangles and creases (old / new; sharp and folded edges in metres, slivers in % of the area)
| Room | old LOD0 / 1 / 2 | new LOD0 / 1 / 2 / 3 | sharp | folded | slivers |
|---|---|---|---|---|---|
| TT_Room | 28104 / 14174 / 6586 | 27000 / 13688 / 7032 / 3326 | 103.0 / 0.0 | 21.09 / 0.0 | 10.42 / 0.13 |
| TT_Room_Aid | 25516 / 12868 / 5210 | 24999 / 12683 / 6525 / 3079 | 49.7 / 1.4 | 6.8 / 0.0 | 10.81 / 0.19 |
| TT_Room_Ambush | 27104 / 13584 / 5250 | 26500 / 13434 / 6900 / 3266 | 100.2 / 1.3 | 17.78 / 0.0 | 7.25 / 0.05 |
| TT_Room_Armory | 15442 / 7788 / 3442 / 2246 | 15399 / 7905 / 4157 / 1872 | 108.5 / 1.7 | 23.23 / 0.0 | 9.36 / 0.18 |
| TT_Room_Barracks | 26018 / 12768 / 5278 | 25500 / 12940 / 6660 / 3140 | 76.7 / 1.1 | 12.67 / 0.0 | 10.2 / 0.13 |
| TT_Room_Cache | 27370 / 13804 / 5280 | 26999 / 13689 / 7033 / 3326 | 88.2 / 3.0 | 17.83 / 0.0 | 12.48 / 0.22 |
| TT_Room_Cells | 24272 / 12480 / 4926 | 23499 / 11949 / 6173 / 2886 | 103.6 / 1.8 | 20.81 / 0.0 | 8.46 / 0.08 |
| TT_Room_Commander | 24646 / 12116 / 5376 | 24000 / 12182 / 6272 / 2954 | 49.6 / 1.3 | 8.17 / 0.0 | 9.64 / 0.09 |
| TT_Room_Crossroads | 31912 / 16096 / 7048 | 30999 / 15679 / 8019 / 3828 | 85.4 / 0.8 | 13.9 / 0.0 | 8.2 / 0.2 |
| TT_Room_Guardpost | 21308 / 10746 / 4606 | 20500 / 10448 / 5422 / 2512 | 76.6 / 1.4 | 15.78 / 0.0 | 10.56 / 0.09 |
| TT_Room_Kitchen | 19742 / 9310 / 4314 | 19499 / 9943 / 5165 / 2388 | 40.5 / 1.8 | 6.53 / 0.0 | 5.98 / 0.1 |
| TT_Room_Prayer | 20818 / 10500 / 4658 | 20300 / 10346 / 5370 / 2487 | 59.7 / 1.0 | 9.68 / 0.0 | 11.12 / 0.16 |
| TT_Room_Shura | 28192 / 14218 / 5582 | 27499 / 13951 / 7177 / 3386 | 80.4 / 2.7 | 15.8 / 0.0 | 10.5 / 0.1 |
| TT_Room_Sleeping | 20146 / 10160 / 4282 | 19499 / 9947 / 5171 / 2388 | 66.5 / 3.3 | 13.83 / 0.0 | 11.35 / 0.22 |

## Checks (rq_check.py; ray casts from inside, LOD0 1 2 3 and collider)
| Room | holes | back faces old | back faces new | joint ring mm | standing spots old / new | narrowest doorway m | wall move mm p50, p95, max | LOD1 LOD2 LOD3 deviation mm p99/max |
|---|---|---|---|---|---|---|---|---|
| TT_Room | 0 0 0 0, col. 0 | 0 0 0 1 | 0 0 0 0, col. 0 | 0 0 0 0 | 704 / 691 | 1.50 | [29, 130, 228] | 6/11 19/35 40/78 |
| TT_Room_Aid | 0 0 0 0, col. 0 | 38 6 0 16 | 0 0 0 3, col. 0 | 0 0 0 24 | 582 / 572 | 1.49 | [20, 60, 146] | 7/14 20/35 38/61 |
| TT_Room_Ambush | 0 0 0 0, col. 0 | 10 1 0 4 | 0 0 0 7, col. 0 | 0 0 0 56 | 629 / 613 | 1.48 | [21, 78, 173] | 8/14 21/46 45/91 |
| TT_Room_Armory | 0 0 0 0, col. 0 | 83 19 5 1 29 | 0 0 0 0, col. 0 | 0 0 0 0 | 461 / 445 | 1.50 | [23, 69, 133] | 11/27 24/38 45/76 |
| TT_Room_Barracks | 0 0 0 0, col. 0 | 29 0 0 11 | 0 0 0 6, col. 0 | 0 0 0 24 | 555 / 534 | 1.48 | [26, 118, 224] | 7/18 21/37 43/74 |
| TT_Room_Cache | 0 0 0 0, col. 0 | 345 37 80 147 | 0 0 0 0, col. 0 | 0 0 0 24 | 552 / 517 | 1.49 | [18, 59, 130] | 8/20 27/70 44/75 |
| TT_Room_Cells | 0 0 0 0, col. 0 | 103 270 1 30 | 0 0 0 0, col. 0 | 0 0 0 0 | 543 / 516 | 1.49 | [26, 98, 191] | 9/19 23/48 46/84 |
| TT_Room_Commander | 0 0 0 0, col. 0 | 26 10 2 15 | 0 0 0 5, col. 0 | 0 0 0 24 | 547 / 533 | 1.48 | [22, 73, 307] | 7/18 22/36 41/71 |
| TT_Room_Crossroads | 0 0 0 0, col. 0 | 1 0 0 0 | 0 0 0 11, col. 0 | 0 0 0 24 | 610 / 602 | 1.47 | [23, 98, 204] | 6/12 19/44 41/91 |
| TT_Room_Guardpost | 0 0 0 0, col. 0 | 3 1 0 3 | 0 0 0 0, col. 0 | 0 0 0 0 | 473 / 473 | 1.50 | [24, 96, 187] | 8/15 22/36 48/74 |
| TT_Room_Kitchen | 0 0 0 0, col. 0 | 16 0 2 6 | 0 0 0 0, col. 0 | 0 0 0 0 | 338 / 334 | 1.47 | [21, 79, 155] | 8/14 21/36 46/72 |
| TT_Room_Prayer | 0 0 0 0, col. 0 | 2 2 0 1 | 0 0 0 0, col. 0 | 0 0 0 0 | 473 / 469 | 1.50 | [29, 94, 153] | 7/13 19/29 38/66 |
| TT_Room_Shura | 0 0 0 0, col. 0 | 36 9 0 11 | 0 0 0 0, col. 0 | 0 0 0 0 | 678 / 650 | 1.48 | [30, 116, 258] | 8/15 18/32 36/52 |
| TT_Room_Sleeping | 0 0 0 0, col. 0 | 0 391 0 0 | 0 0 0 0, col. 0 | 0 0 0 0 | 537 / 543 | 1.50 | [29, 117, 230] | 8/14 21/56 48/79 |

Joint ring: distance of the mesh to the installed joint ring. The non-zero LOD3 values lie more than 45 mm outside the opening's
edge, on the flange; the opening itself is locked in every LOD.
Lost standing spots (1.9 to 2 m of headroom on a grid) lie close to walls or under low edges.

## Install (after approval; Workbench running)
For each room, S = its staging folder, from the addon root: `python Docs/blender/rooms_rework/rw_install.py <S> <phase> <room>`
1. `tex` for all rooms. Wait until both `.edds` of every room are rebuilt (28 files, newer than the `.tif`).
2. `emat` and `meta`: not needed, both already exist and no name changes. (`emat` would only rewrite the same file.)
3. `fbx` for all rooms, last. Do not leave a long gap after step 1: new maps on old models look wrong until then.
4. wb_resources `rebuild` on what did not build itself; then search the newest console.log for `Failed to load`, `Wrong GUID`.
Backups go to `<S>/install_backup/<time>/`; undo with `rw_install.py <S> restore <time>`.
Then walk through each room: doorway joints from both sides, lamps, colliders, LOD switches from the neighbouring tunnel.

## Rebuild
`RQ_ROOM=<room> blender --factory-startup -b --python-exit-code 1 --python rq_build.py`, then rq_check.py; pictures rq_render.py,
sheets rq_sheet.py. The switches are listed in the head of each script, the per-room recipes in rq_clay.py. After an install,
RQ_KIT must point to the backed-up old model or another copy with the kit joints.

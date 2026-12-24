# TT rooms: quality pass and LODs (2026-12-23/24)

Status: all 14 clay rooms built, checked and STAGED, **not installed**. The user sees the pictures first. Nothing was seen in
the engine. TT_Room_CliffDwelling and TT_Room_Alcove were not touched and not examined; the TT_Pow_Room_* cable models neither.

- Staging: `Documents\Shashpul_rooms_quality\build\<room>\` (`<room>.fbx`, `_NMO.tif` 2048, `_MASK.tif` 1024, reports)
- Pictures, old left, new right: `Documents\Shashpul_rooms_quality\cmp\<room>.jpg`; LODs: `cmp\LODs_*.jpg`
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
5. Wall niches (rq_niches.py): the 27 small niches of the original definitions are cut afresh into the wall's real face, each with
   its own size and a level floor. They move with their wall as one piece. RQ_NICHES=0 turns this off.
6. LOD1..3 are edge collapses whose vertices are a subset of LOD0 with the same UVs and normals.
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
| TT_Room_Aid | 25516 / 12868 / 5210 | 25000 / 12682 / 6524 / 3079 | 49.7 / 1.3 | 6.8 / 0.0 | 10.81 / 0.13 |
| TT_Room_Ambush | 27104 / 13584 / 5250 | 26500 / 13434 / 6900 / 3266 | 100.2 / 1.3 | 17.78 / 0.0 | 7.25 / 0.07 |
| TT_Room_Armory | 15442 / 7788 / 3442 / 2246 | 15399 / 7905 / 4157 / 1872 | 108.5 / 1.7 | 23.23 / 0.0 | 9.36 / 0.18 |
| TT_Room_Barracks | 26018 / 12768 / 5278 | 25500 / 12940 / 6660 / 3139 | 76.7 / 1.8 | 12.67 / 0.0 | 10.2 / 0.14 |
| TT_Room_Cache | 27370 / 13804 / 5280 | 26999 / 13689 / 7033 / 3326 | 88.2 / 3.0 | 17.83 / 0.0 | 12.48 / 0.22 |
| TT_Room_Cells | 24272 / 12480 / 4926 | 23499 / 11949 / 6173 / 2886 | 103.6 / 1.8 | 20.81 / 0.0 | 8.46 / 0.08 |
| TT_Room_Commander | 24646 / 12116 / 5376 | 23999 / 12183 / 6273 / 2953 | 49.6 / 2.6 | 8.17 / 0.06 | 9.64 / 0.14 |
| TT_Room_Crossroads | 31912 / 16096 / 7048 | 30999 / 15679 / 8019 / 3828 | 85.4 / 1.2 | 13.9 / 0.0 | 8.2 / 0.23 |
| TT_Room_Guardpost | 21308 / 10746 / 4606 | 20500 / 10446 / 5420 / 2512 | 76.6 / 0.5 | 15.78 / 0.0 | 10.56 / 0.07 |
| TT_Room_Kitchen | 19742 / 9310 / 4314 | 19499 / 9943 / 5165 / 2388 | 40.5 / 1.8 | 6.53 / 0.0 | 5.98 / 0.1 |
| TT_Room_Prayer | 20818 / 10500 / 4658 | 20300 / 10346 / 5370 / 2487 | 59.7 / 1.2 | 9.68 / 0.0 | 11.12 / 0.2 |
| TT_Room_Shura | 28192 / 14218 / 5582 | 27500 / 13952 / 7178 / 3386 | 80.4 / 3.6 | 15.8 / 0.0 | 10.5 / 0.15 |
| TT_Room_Sleeping | 20146 / 10160 / 4282 | 19499 / 9949 / 5175 / 2386 | 66.5 / 4.6 | 13.83 / 0.0 | 11.35 / 0.21 |

## Checks (rq_check.py; ray casts from inside, LOD0 1 2 3 and collider)
| Room | holes | back faces old | back faces new | joint ring mm | standing spots old / new | narrowest doorway m | wall move mm p50, p95, max | LOD1 LOD2 LOD3 deviation mm p99/max |
|---|---|---|---|---|---|---|---|---|
| TT_Room | 0 0 0 0, col. 0 | 0 0 0 1 | 0 0 0 0, col. 0 | 0 0 0 0 | 704 / 691 | 1.50 | [29, 130, 228] | 6/11 19/35 40/78 |
| TT_Room_Aid | 0 0 0 0, col. 0 | 38 6 0 16 | 0 0 0 3, col. 0 | 0 0 0 24 | 582 / 572 | 1.49 | [20, 59, 185] | 7/16 22/38 41/70 |
| TT_Room_Ambush | 0 0 0 0, col. 0 | 10 1 0 4 | 0 0 0 8, col. 0 | 0 0 0 56 | 629 / 614 | 1.48 | [22, 80, 242] | 8/13 21/51 46/71 |
| TT_Room_Armory | 0 0 0 0, col. 0 | 83 19 5 1 29 | 0 0 0 0, col. 0 | 0 0 0 0 | 461 / 445 | 1.50 | [23, 69, 133] | 11/27 24/38 45/76 |
| TT_Room_Barracks | 0 0 0 0, col. 0 | 29 0 0 11 | 0 0 0 5, col. 0 | 0 0 0 24 | 555 / 536 | 1.48 | [26, 109, 284] | 8/27 20/39 41/66 |
| TT_Room_Cache | 0 0 0 0, col. 0 | 345 37 80 147 | 0 0 0 0, col. 0 | 0 0 0 24 | 552 / 517 | 1.49 | [18, 59, 130] | 8/20 27/70 44/75 |
| TT_Room_Cells | 0 0 0 0, col. 0 | 103 270 1 30 | 0 0 0 0, col. 0 | 0 0 0 0 | 543 / 516 | 1.49 | [26, 98, 191] | 9/19 23/48 46/84 |
| TT_Room_Commander | 0 0 0 0, col. 0 | 26 10 2 15 | 0 0 0 0, col. 0 | 0 0 0 24 | 547 / 534 | 1.47 | [21, 74, 206] | 7/14 22/37 46/71 |
| TT_Room_Crossroads | 0 0 0 0, col. 0 | 1 0 0 0 | 0 0 0 10, col. 0 | 0 0 0 24 | 610 / 603 | 1.47 | [23, 96, 197] | 6/13 20/40 46/79 |
| TT_Room_Guardpost | 0 0 0 0, col. 0 | 3 1 0 3 | 0 0 0 0, col. 0 | 0 0 0 0 | 473 / 473 | 1.50 | [25, 93, 271] | 8/14 22/54 49/78 |
| TT_Room_Kitchen | 0 0 0 0, col. 0 | 16 0 2 6 | 0 0 0 0, col. 0 | 0 0 0 0 | 338 / 334 | 1.47 | [21, 79, 155] | 8/14 21/36 46/72 |
| TT_Room_Prayer | 0 0 0 0, col. 0 | 2 2 0 1 | 0 0 0 0, col. 0 | 0 0 0 0 | 473 / 469 | 1.50 | [28, 95, 161] | 7/13 18/34 38/64 |
| TT_Room_Shura | 0 0 0 0, col. 0 | 36 9 0 11 | 0 0 0 0, col. 0 | 0 0 0 0 | 678 / 650 | 1.48 | [29, 117, 260] | 8/15 18/34 39/61 |
| TT_Room_Sleeping | 0 0 0 0, col. 0 | 0 391 0 0 | 0 0 0 0, col. 0 | 0 0 0 0 | 537 / 542 | 1.50 | [27, 118, 235] | 9/17 21/34 49/72 |

Joint ring: distance of the mesh to the installed joint ring. The non-zero LOD3 values lie more than 45 mm outside the opening's
edge, on the flange; the opening itself is locked in every LOD.
Lost standing spots (1.9 to 2 m of headroom on a grid) lie close to walls or under low edges.

## Wall niches (room_deco_niches.py; position x, y up, z; width x level depth in metres)
| Room | floor at | installed | new | least earth beside or behind to another cavity (m) |
|---|---|---|---|---|
| TT_Room_Aid | -1.98, 1.09, 3.54 | 0.37 x 0.10 | 0.32 x 0.26, 0.35 high | - |
| TT_Room_Aid | 4.01, 1.10, 0.69 | not usable | 0.33 x 0.26, 0.34 high | - |
| TT_Room_Aid | -3.20, 0.81, -1.65 | 0.63 x 0.16 | 0.73 x 0.36, 0.64 high | 1.7 |
| TT_Room_Ambush | -3.25, 0.46, 1.13 | 0.72 x 0.34 | 0.85 x 0.44, 0.72 high | - |
| TT_Room_Ambush | 3.42, 1.14, 1.47 | 0.37 x 0.08 | 0.39 x 0.26, 0.43 high | - |
| TT_Room_Barracks | -2.54, 1.14, 1.12 | not usable | 0.38 x 0.26, 0.37 high | 0.97 |
| TT_Room_Barracks | -3.89, 1.17, 1.24 | not usable | 0.38 x 0.28, 0.39 high | 0.97 |
| TT_Room_Barracks | 1.18, 1.16, 2.78 | not usable | 0.38 x 0.26, 0.40 high | 1.75 |
| TT_Room_Barracks | 1.54, 1.15, -1.73 | not usable | 0.35 x 0.30, 0.38 high | - |
| TT_Room_Commander | 1.59, 0.84, 3.21 | 0.78 x 0.28 | 0.94 x 0.40, 0.79 high | - |
| TT_Room_Commander | -0.40, 1.14, 3.15 | not usable | 0.40 x 0.26, 0.42 high | 0.46 |
| TT_Room_Commander | -1.12, 1.17, 2.67 | 0.30 x 0.22 | 0.38 x 0.26, 0.43 high | 0.1 |
| TT_Room_Crossroads | -1.86, 1.11, 2.62 | 0.51 x 0.08 | 0.54 x 0.26, 0.59 high | - |
| TT_Room_Crossroads | -3.30, 1.15, 0.87 | not usable | 0.38 x 0.20, 0.45 high | - |
| TT_Room_Crossroads | 3.41, 1.16, -0.97 | not usable | 0.41 x 0.24, 0.44 high | - |
| TT_Room_Guardpost | -3.07, 0.45, 1.52 | 0.92 x 0.44 | 1.09 x 0.56, 0.88 high | - |
| TT_Room_Prayer | -1.91, 1.22, 2.41 | 0.90 x 0.20 | 0.83 x 0.24, 0.38 high | 0.94 |
| TT_Room_Prayer | 1.90, 1.21, 2.43 | 0.85 x 0.20 | 0.82 x 0.24, 0.35 high | 0.95 |
| TT_Room_Shura | -1.51, 1.15, 3.22 | 0.49 x 0.18 | 0.56 x 0.26, 0.72 high | 0.99 |
| TT_Room_Shura | 0.01, 1.15, 3.23 | 0.51 x 0.22 | 0.53 x 0.24, 0.73 high | 0.99 |
| TT_Room_Shura | 1.51, 1.15, 3.17 | 0.50 x 0.18 | 0.55 x 0.28, 0.70 high | 0.96 |
| TT_Room_Shura | 4.57, 1.26, 1.60 | 0.45 x 0.08 | 0.52 x 0.24, 0.52 high | - |
| TT_Room_Sleeping | -2.46, 1.15, -1.80 | 0.39 x 0.10 | 0.36 x 0.26, 0.40 high | 1.43 |
| TT_Room_Sleeping | -2.52, 1.14, -0.01 | 0.38 x 0.14 | 0.35 x 0.28, 0.38 high | 1.42 |
| TT_Room_Sleeping | -2.43, 1.15, 1.79 | 0.36 x 0.12 | 0.39 x 0.20, 0.40 high | 1.42 |
| TT_Room_Sleeping | 2.41, 1.16, -1.80 | 0.36 x 0.12 | 0.35 x 0.24, 0.40 high | 1.32 |
| TT_Room_Sleeping | 2.45, 1.15, -0.12 | 0.37 x 0.12 | 0.38 x 0.24, 0.40 high | 1.15 |

The search also lists other spots (Shura's ledge, Ambush's and Guardpost's firing slits, sometimes the foot of a wall over a
sleeping platform); those are no niches of the design.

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

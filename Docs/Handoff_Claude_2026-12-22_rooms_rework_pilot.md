# Rooms rework pilot (Claude, 2026-12-22): TT_Room_Kitchen, v1 INSTALLED, v2 (rounded doorways, stage v4) INSTALLED 2026-12-23, NOT SEEN IN THE ENGINE, NOT COMMITTED

User to-do (end of `Handoff_Claude_2026-12-21_rooms_new_result.md`): the 14 old TT rooms from 12-06 do not look on par with
the tunnels; more variation in wall geometry and bump mapping without more triangles, more asymmetry, more defects.
This pass did ONE room (Kitchen) as the pilot. The other 13 are not started.

## Approach (karez / cave bake, applied to the installed model)
Scripts: `Docs/blender/rooms_rework/` (`rw_room.py`, `rw_recipes.py`, `rw_layers.py`, `rw_check.py`, `rw_preview.py`, `rw_install.py`).
The builder reads the INSTALLED FBX (not `tunnelkit_build_rooms*.py`): it only moves the existing LOD0 vertices, so the
triangle count, the sockets (empties `1`, `2`), the collider shape at the openings and the props' fit stay as they were.
- Big forms on LOD0 (no new triangles):
  1. corner rounding: normal-only relaxation on and next to creases (floor/wall, wall/ceiling, niche and hearth edges), max 15 cm;
  2. the room's own forms as one smooth displacement field (`rw_recipes.py` `k_warp`): off-centre smoke vault over hearth and
     tandoor (+20 cm), NW pocket, ceiling sag over a slumped SE corner, E wall leaning in at the top, S wall dug further out in its
     east half, NW corner dug round and wide, smoke hood over the fire mouths, W wall belly; the slump = scar (+17 cm into the
     earth) over a heap pushing 25 cm into the room, a floor heap of 13 cm in front; spill before the water-jar recess; worn
     paths from both doors to the hearth/tandoor (-3 cm); floor rising 5 cm towards the walls;
  3. a stronger mid relief along the normal (walls 5.5 cm, ceiling 3.5, floor 3).
  A field (not normal pushes) can not fold the surface; remaining folds are evened out, then fall back to the field alone / old
  position. Nothing moves within the doorway tube and 0.25 m in front of the wall (full effect 1.25 m further in), nor within
  0.15-0.6 m of the TT_Pow model (lamp arm, cables).
- Small forms only on a high poly (6.28 M tris, edges <= 2 cm, smooth-subdivided): pick/mattock marks in patches of one swing
  direction, gouges, pockmarks and small stones, spalled patches with crisp rims, ridged cracks (tension cracks round the slump),
  shrink-crack net and hand-smeared mud on the plastered hearth/tandoor, broken clods on the slump, grit on the floor, dig courses.
  Baked to `TT_Room_Kitchen_NMO.tif` (4K: tangent normal, DirectX G, cavity AO in A) on UV set 2 `Atlas` (inside faces the
  room can see, found by rays from 673 eye points; buried faces get one corner texel): 124 charts, 62.9 % coverage, 323 px/m,
  0 mirrored triangles. Mask `TT_Room_Kitchen_MASK.tif` (2K) baked from the high poly's colours: R fresh earth (spalls,
  slump, cracks), G trodden floor grit, B soot (hearth, shaft, tandoor, ceiling). Gains 0.65 / 0.6 / 1.0 (`RW_MASK_GAIN`)
  after the first previews (pale patches and floor dust too strong).
- LOD1 / LOD2 decimated again from the new LOD0 (UV1 + atlas seams, material borders, joint rims protected; LOD2 atlas seams
  free, its UV2 reprojected from LOD0 chart by chart, corners clamped onto their own chart).
- Material `Assets/Tunnels/TT/Data/TT_Room_Kitchen.emat`: MatPBRMulti like the engine-approved cave shells, TT_Earth's switches
  (no IBL, DisableFog 1, Cull none). Layers on UV1 (kit UVs, 1/32 per m): 1 TT_Sup_Wall earth tiling 24 (= TT_Earth, 1536 px/m),
  2 (R) CliffLayer_StoneTan 22 (2816 px/m), 3 (G) CliffLayer_Sand 34 (4352 px/m), 4 (B) TT_Sup_Wall blackened, 24 (1536 px/m).

## v2 (2026-12-22 evening): rounded doorway edges
User on v1 (`new_bake_inside2.png`): the doorway has a hard seam where the door reveal meets the room wall and the floor; it must
be rounded at the entrance like every other corner. Cause: v1 froze everything within 1.45 m of each socket.
- Keep zone now only the joint ring: nothing moves within `RW_DOOR_KEEP` 0.4 m of the joint plane, full effect from 0.8 m
  (`RW_DOOR_ZONE=ring`, default; `wide` = the v1 rule). rw_check: joint ring max move 0.000 mm (LOD0 and UTM).
- The doorway fillet, `rw_doors.py` (exec'd by rw_room.py and rw_check.py). A kit doorway is two meshes (the room with a hole
  0.04 m wider than the ring, and a separate tube from the wall to the joint), so the rounding can not run over them; it is built
  by hand in the door's cross-section. `RW_DOOR_MODE=dive` (default):
  - the tube carries the whole fillet, radius `RW_DOOR_R` 0.2 m at jambs and lintel, fading out towards the doorway floor:
    its first 0.6 m of rings are re-spaced round a quarter circle (fillet end on the wall, 30 and 60 degrees, reveal) and the
    circle is sheared onto the room's real wall (found by ray), so over the lintel and at the feet, where the wall is the hall's
    45 degree ceiling / floor bevel, it still runs tangent onto that bevel;
  - its start ring goes 4 cm past the fillet's end and 4 cm behind the wall, the fillet's end stands 6 mm proud: the tube turns
    back into the wall at ~50 degrees, so the line where tube and wall meet is clean (the first try, `RW_DOOR_MODE=flush`, laid
    the tube flat on the wall; the two met almost tangentially and the wall's facets showed as a row of teeth along the jamb);
    the old 4 cm start-cap ledge is now hidden behind the wall (rw_check seam: cap hits 79 -> 0 at the S door);
  - room vertices under the fillet go 18 mm behind the tube (near the fillet's end only those really in front of it);
  - the room's floor under the doorway floor goes 15 mm further down (the room's floor relief had pushed it up through the
    tube's floor in patches) and is kept out of the relief; the threshold keeps the kit's 5 mm;
  - the tube's UV1 along it is re-measured over the new rings (`RW_DOOR_UV` 1, default; 2 also re-measures it round the ring,
    which sheared the texture badly over the lintel; 0 = the kit's UV1, stretched up to 5x over the fillet).
  Relief and rounding stay off within 8 cm of the fillet's seam (fading in to 30 cm) and off the tubes.
- LODs: decimated from LOD0 without the fillet (`RW_LOD_FILLET` 0; the decimator turned the fillet's faces over and pulled
  slivers across the doorway); faces it turned over, seen from the room, are turned back (`RW_LOD_TURN_BACK` 1). So LOD1/LOD2
  keep the old hard doorway edge (seen from 10+ m). Other switches: `RW_LOD_DOOR_TUBE` 0|1|2, `RW_LOD_PER_ISLAND` 0,
  `RW_LOD_FLIP_ROUNDS` 1, `RW_LOD_FLIP_R` 0.12.
- Bake fixes after the first v2 bake (stage `v4`, the install candidate):
  - a row of dark teeth along the S arch (`v2/preview/new_bake_inside2.png`) and blotches on the lintels: NOT a bake fault
    (checked: AO, baked normal and mask rendered one by one show nothing with a lamp at the camera; with a point lamp at the
    prefab's Pow_Lamp spot, 8 cm under the S lintel, the baked normals alone show the teeth). They were the pick marks on the
    new fillet in that raking light. Doorway edges are rubbed smooth by shoulders and hands, so within 12 cm of the seam
    (fading out by 45 cm) pick marks and gouges are cut by `RW_DOOR_WEAR` 0.75 and spalls by half of that (0: off).
  - edges between a visible and a hidden face bent more than `RW_SHARP_HIDDEN` 25 deg are sharp (199 edges, mostly where the
    tube's start dives into the wall), so hidden faces no longer bend the visible faces' normals (bake and engine alike).
    Tried first as the cause of the teeth: no visible change, kept because it is right.
  - 7 faces were left folded at the foot of the SE slump in v2 (half their vertices reset, half not; seen from a crouch
    eye at (1.0, -1.2, 0.5)): the fold fallback now runs `RW_FOLD_ROUNDS` 20 rounds per stage (v1: 6): folded_left 0.
- Numbers v4: LOD0 28,276 / LOD1 9,598 / LOD2 4,448 / UTM 28,276 (unchanged from v1); moves mean 47 mm, max 300 mm (fillet up
  to 443 mm: the tubes' hidden outer lips); atlas 109 charts, 62.4 %, 327 px/m; high poly 4.93 M tris; bake normal tilt mean
  10.9 deg, AO mean 0.919; UV1 tiling: 4.8 % of the area changed texel density by more than 25 % (v1 1.5 %; the fillets).
- Checks v4 (`v4/TT_Room_Kitchen_check.json`): holes 0 on all; back faces LOD0 6, LOD1 9, UTM 7, all at the water-jar recess
  (pre-existing, old 10/9/12), LOD2 1 (inside the W doorway's left jamb, -2.51, -1.44, 1.85; old LOD2 3,088); joint ring
  max move 0.000 mm (LOD0 and UTM); standing clearance 335 -> 339, 5 points lost: SW corner (-2,-2) 2.04 -> 1.75 m (0.2 m
  from two walls), (-2,2) 2.05 -> 1.99, (1.75,2) 2.07 -> 1.96, the slumped SE corner 2.18 -> 1.47 and 2.52 -> 1.82 (by
  design, as v1); doorway clearance (rays from the room into the doorways blocked) LOD0 287 of 1860 (old 358); floor within
  3 deg of flat 33 %; seam rays door 0 / 1: room 136 / 132, tube 741 / 741, start cap 0 / 0 (old door 0: cap 79).
- Offline geometry checks used while building: `scratchpad/rooms_rework/isl_render.py` (islands coloured: room vs tube),
  `uv_render.py` (UV1 checker), `poke_diag.py` (room in front of the tube), `back_cam.py` (back faces from the door cams: 0).
- Known, not fixed: (1) the TT_Pow cable runs round the doorway corners at the W door's left jamb (-2.25, -1.45, 1.65) and the
  S door's left jamb (-1.62, -2.04, 1.78): the corner is now rounded, so those cable pieces stand up to 8 cm off the wall
  (218 TT_Pow vertices changed their wall distance by more than 1 cm; the rooms are to be de-cabled anyway, see
  no-built-in-cable rule). (2) At each jamb's foot (z < 0.1 m, 0.1-0.25 m into the doorway) 1-3 faces of the doorway's floor
  corner turn down (40-110 cm2 each, e.g. S door (-1.62, -2.08, 0.04)): a thin dark sliver on the floor in the close-ups
  (`v4/preview/new_bake_door_S_jambR.png`, `_S_foot`, `_W_foot`). Cause: the fillet's radius fades by the profile normal, so it
  jumps from none to 60 % between two segments of the floor corner's quarter circle and the offset along their normals folds
  it. Tried offline (`scratchpad/rooms_rework/foot_*`, plain renders `sheet_foot.png`, `sheet_foot2.png`), all worse, kept as
  switches with the old behaviour as default: `RW_DOOR_FOOT` 0.3 / 0.6 (also fade with height: the half-rounded foot stood out
  over the room's floor bevel as a lip with a dark gap under it), `RW_DOOR_SHEAR_K` 1 (smaller lip, still there),
  `RW_DOOR_FOOT_FLAT` 1 (sideways offset only: more faces turned over). A real fix needs the foot built as its own surface
  between the reveal, the room's floor bevel and the doorway floor. (3) One small room triangle shows a few mm in front of the
  tube near the W lintel's fillet end, seen only at grazing angles. (4) The lamp hangs 8 cm under the S lintel (prefab
  Pow_Lamp): the lintel close-up is blown out and every bump there reads strongly; the prefab was not touched.

## v1 numbers (before -> after)
| | before | after |
|---|---|---|
| LOD0 | 28,276 (Earth 27,428, Ground 848) | 28,276 (same) |
| LOD1 | 9,896 | 9,598 |
| LOD2 | 4,586 | 4,448 |
| UTM_ collider (= LOD0) | 28,276 | 28,276 |
Moves: mean 47 mm, max 300 mm; 0 mm in the doorway zones (LOD0 and UTM, rw_check); TT_Pow distance to wall unchanged.
UV1 tiling: 1.5 % of the area changed texel density by more than 25 %.

## v1 checks (rw_check.py, offline; `<stage>/TT_Room_Kitchen_check.json`)
- Holes: 0 on LOD0/1/2/UTM (12,440 rays from 311 eye points).
- Back faces: LOD0 8, LOD1 6, UTM 6 hits, all at the water-jar recess threshold (x 2.07, y -1.2..-0.3, z < 0.13): PRE-EXISTING,
  the old model has the same (10 / 9 / 12). LOD2 59 hits near the W doorway jamb (old LOD2: 3,088 back + 2,374 holes).
- Standing clearance (>= 2.0 m on a 0.25 m grid): 335 -> 338 points; 4 points lost: the slumped SE corner (2.18 -> 1.47 m,
  2.52 -> 1.82 m, by design, within 0.25-0.5 m of both walls) and two wall-edge points over the hearth/plinth (2.05 -> 1.99,
  2.07 -> 1.96).
- Floor within 3 deg of flat: 68 % -> 47 %; ceiling 31 % -> 16 %. The floor is still the flattest part.

## v1 previews (Cycles, emat layers + baked mask/AO/NMO, room lamp at the Pow_Lamp spot)
`<stage>/preview/`: old_layers_overview / _inside2 (installed model, TT_Earth) against new_bake_overview / _inside2 / _inside3,
close-ups at 42-45 cm new_bake_close_wall_pick / _wall_scar / _floor_corner / _hearth and new_layers_close_wall_pick /
_floor_corner (tiling-layer normals instead of the baked one). `<stage>/preview_round1/`: before the mask gains and the
darker floor grit. Seen: pick marks, spalls, soot over the hearth, rounder corners, asymmetric vault and slump; no black
triangles or seams found in these shots. Remaining look issues: floor still plain; a few pale spall patches read as flat
decals on the N wall.

## Install v1 (2026-12-22 20:00, Workbench running, Shashpul open)
`rw_install.py <stage> tex|emat|meta|fbx TT_Room_Kitchen`, each followed by `wb_resources rebuild` on the single file:
MASK.tif, NMO.tif (both .edds written), emat, then the FBX ("Build successful" for all four; console.log
logs_2026-12-22_19-55-01: no "Failed to load" / "Wrong GUID"). xob.meta: only the TT_Earth assign changed. Backups (old FBX,
old xob.meta) in `<stage>/install_backup/20261222_2000xx/`; `rw_install.py <stage> restore <stamp>` puts them back.
Stage: `C:\Users\nomisum\AppData\Local\Temp\claude\s\115210364594\scratchpad\rooms_rework\v1\` (scratchpad, may be wiped: copy the
backups somewhere durable if the pilot is kept for long). The prefab `Room_Kitchen.et` (probe, Pow_Lamp, TT_Pow child) is untouched.

## v2 previews and install state (2026-12-22 23:50)
- Previews (rounded doorways, stage `scratchpad/rooms_rework/v4/preview/`): new_bake_inside2 (the user's view, doorway now
  rounded, no teeth along the arch), new_bake_door_<S|W>_<jambR|jambL|foot|lintel> (close-ups 40 cm from inside the room);
  the matching old_layers_* (installed kit model) are in `v2/preview/` (same cameras). Seen: rounded jambs and lintels at
  both doorways, no hard seam, no start-cap ledge; the dark slivers at the jambs' feet (known issue 2) remain.
- INSTALLED 2026-12-23 09:12 (tex, emat, fbx; every rebuild "Build successful", no Room_Kitchen error in console.log). Stage and v1 backups
  copied to `Documents\Shashpul_rooms_new\kitchen_v4_2026-12-23\` (`install_backup\20261223_0900xx..0912xx`). Before that, on 12-22: the addon still held v1 (consistent: v1 .tif / .edds / FBX). At 22:13 the first v2 textures were copied
  in, but the NMO rebuild got no answer (another agent's Workbench crash test was restarting and crashing Workbench); they
  were put back with `rw_install.py v2 restore 20261222_221315`. At 23:49 Workbench was not running (wb_connect: no
  connection) and was not started, so as not to collide with the other agent's Workbench work.
- To install v4 (Workbench running, Shashpul open), from the addon root, each step's files rebuilt one at a time with
  `wb_resources rebuild` (never `register`), waiting for the output before the next:
  1. `python Docs/blender/rooms_rework/rw_install.py <scratchpad>/rooms_rework/v4 tex TT_Room_Kitchen`, rebuild
     `Assets/Tunnels/TT/Data/TT_Room_Kitchen_MASK.tif` and `..._NMO.tif`, wait for both new .edds;
  2. `... v4 emat TT_Room_Kitchen`, rebuild `Assets/Tunnels/TT/Data/TT_Room_Kitchen.emat` (content as v1);
  3. `... v4 meta TT_Room_Kitchen` (as v1);
  4. `... v4 fbx TT_Room_Kitchen`, rebuild `Assets/Tunnels/TT/TT_Room_Kitchen.fbx`, check the .xob time;
  5. newest console.log: no "Failed to load" / "Wrong GUID" for Room_Kitchen.

## Not verified
- Anything in the engine (look, tangent space of the global NMO on UV2 in a TT room, mask order, LOD switch, collider walk).
  Workbench was not restarted after the install; the emat was built after its .edds existed.
- The engine LOD switch with the reprojected LOD2 atlas (border triangles may show smeared normals far away).
- Cost: one 4K NMO (15.4 MB .edds) + 2K mask (1.9 MB) per room; RW_NMO_RES=2048 would quarter it (~160 px/m).
- The cables in TT_Pow_Room_Kitchen are still there (rooms are not de-cabled yet); the walls near them were held still.

## Next
0. (v4 installed 2026-12-23) The user's look at both doorways in Workbench.
1. User verdict on the Kitchen in Workbench / in game.
2. Recipes for the other 13 rooms in `rw_recipes.py` (each its own story; no two alike), then `RW_ROOM=<name>` per room.
   The skew rooms (Aid, Ambush, Barracks, Cache, Commander, Crossroads) have other outlines: check their sockets and TT_Pow first.
3. Floor: still fairly flat and plain in the previews; consider more floor relief (`RW_FLOOR_RELIEF`, `RW_FLOOR_BOWL`).

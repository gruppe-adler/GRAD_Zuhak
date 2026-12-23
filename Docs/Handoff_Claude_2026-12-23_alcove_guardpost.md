# Rooms Rework & Alcove Handoff (2026-12-23)

## 1. Alcove (`TT_Room_Alcove`, `Room_LatrinePit`, `Room_PitCover`) — INSTALLED, NOT COMMITTED

### Changes
- Rebuilt `Room_PitCover` (`Docs/blender/rooms_new/rn_props.py`): matches the ancient-alcove reference (`alcove_iso.png` / `alcove_top.png`) with two wide weathered planks (`~0.30 m` wide, `~1.75 m` long) separated by a `~0.38 m` central squat gap, resting on two narrower cross-battens (`0.13 x 1.06 m`). Baked `2K` `Room_PitCover_NMO.tif` DetailNormalMap on UV set 2.
- Added `Room_LatrinePit` (`Docs/blender/rooms_new/rn_props.py`): separate sculpted earthen/muddy pit basin + rim + `subdivisions=2` rim stones (`-0.37 m` depth so the Alcove shell's `-0.455 m` pit floor never clips through; triplanar UV1 at `1/32` per m on `TT_Sup_Wall` = `1536 px/m`, plus baked `2K` `Room_LatrinePit_NMO.tif` DetailNormalMap on UV set 2).
- Updated `Docs/blender/rooms_new/rn_rooms.py`, `Docs/blender/rooms_new/rn_install.py` (added `RN_PROPS` filter, `Room_PitEarth`, `Room_LatrinePit`, and `Room_PitCover` DetailNormalMap slots), and `C:\Users\nomisum\Documents\Shashpul_rooms_new\alcove\TT_Room_Alcove_report.json` (`Room_LatrinePit` + `Room_PitCover` placed at `floor_ref: 0.0`).

### Numbers & Checks
- `TT_Room_Alcove`: `LOD0 26,000` tris (`25,526 / 474`), `LOD1 13,000`, `LOD2 9,492`, `UTM 13,000`; `0` open/non-manifold edges; `16,320` rays: `0` leaks, `0` back-face hits; `0.000 m` pin drift.
- `Room_LatrinePit`: `LOD0 4,622`, `LOD1 2,311`, `LOD2 1,154`, `UTM 12`.
- `Room_PitCover`: `LOD0 144`, `LOD1 72`, `LOD2 36`, `UTM 24`.
- Visual previews inspected (`C:\Users\nomisum\Documents\Shashpul_rooms_new\alcove\overview_pit.png`, `closeup_pit_cover.png`, `closeup_pit_basin.png`): clean wood grain, no vertical UV stretch on pit walls, no floor clipping.
- Install (`RN_ROOMS=alcove RN_PROPS=Room_PitCover,Room_LatrinePit RN_UPDATE=1 RN_UPDATE_PUT='Room_PitCover\.xob\.meta$'`): `Room_BunkLog` was **not** touched or overwritten.
- Workbench build verified: `TT_Room_Alcove_{NMO,MASK,DIRT}.edds` (`12:15:40`), `TT_Room_Alcove.xob`, `Room_LatrinePit.xob`, `Room_PitCover.xob` (`12:16:54`), and `.txo` (`12:23:54–55`) all built; newest `console.log` (`logs_2026-12-23_12-25-02\console.log`) has **0** `Failed to load` or `Wrong GUID` entries for `Alcove`, `LatrinePit`, or `PitCover`.

### Not Verified in Engine
- `Room_Alcove.et` has not been opened/inspected visually in the World Editor / in-game.
- Tunnel catalog needs to be rebuilt so `Room_Alcove` appears in the tunnel tools.

---

## 2. Guardpost Rework (`TT_Room_Guardpost`) — STAGED, NOT INSTALLED

### Changes
- Added `TT_Room_Guardpost` recipe in `Docs/blender/rooms_rework/rw_recipes.py` (`gp_warp`, `gp_protect`, `gp_soot`, `gp_slump`, `gp_worn`, `seed=23`) and camera set in `Docs/blender/rooms_rework/rw_preview.py`.
- Updated `Docs/blender/rooms_rework/rw_doors.py` (`RW_DOOR_FOOT_CLEAN=1`, preserving all existing switches) and `Docs/blender/rooms_rework/rw_room.py` (`JW[v]` applied to `warp` when `JUNCTION` is active).
- Staged in `C:\Users\nomisum\Documents\Shashpul_rooms_rework\guardpost\`.

### Numbers & Checks (`TT_Room_Guardpost_check.json`)
- `LOD0: 36,506` tris (`TT_Ground 902`, `TT_Earth 35,604`, unchanged); `LOD1: 12,392` (old `12,776`); `LOD2: 4,750` (old `4,898`); `UTM: 36,506`.
- `folded_left: 0`, `tiny_faces: 0`, `max_move_in_door_zone_mm: 0.0`.
- High poly: `7,444,599` tris; `4K` NMO/AO (`normal_tilt_mean_deg: 10.38`, `ao_mean: 0.927`), `2K` MASK (`[0.033, 0.151, 0.046]`).
- `rw_check.py`: `0` holes on LOD0/1/2/UTM (old LOD2: `119`); back faces LOD0 `2`, LOD1 `3`, LOD2 `5`, UTM `2` (old LOD2: `6,682`); joint rings `0.000 mm` max move; standing clearance `477 -> 473` (4 corner points at `(±2.5, ±2.5)`); floor flatness `67.7% -> 29.4%`; ceiling flatness `31.6% -> 16.9%`.

### Remaining Issue (Why Guardpost Was Held Back from Install)
- Inspecting `C:\Users\nomisum\Documents\Shashpul_rooms_rework\guardpost\preview\new_bake_door_S_foot.png` and `new_bake_door_N_foot.png` still shows a stepped/protruding corner at the jamb foot where the tube's `0.16` ring meets the room's 45° floor bevel (`rw_check.py` `seam_new`: `room_deep 20` on S door, `11` on N door). Held back from install until the foot surface is resolved.
- The remaining 12 TT rooms (`Room`, `Aid`, `Ambush`, `Armory`, `Barracks`, `Cache`, `Cells`, `Commander`, `Crossroads`, `Prayer`, `Shura`, `Sleeping`) are not started yet.

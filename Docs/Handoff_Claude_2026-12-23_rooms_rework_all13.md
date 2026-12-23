# TT Rooms Rework Handoff — Guardpost + All 12 Remaining Rooms (2026-12-23)

## Status: ALL 13 ROOMS INSTALLED IN ADDON & WORKBENCH-BUILT — NOT YET VERIFIED VISUALLY IN-ENGINE, NOT COMMITTED

- **Alcove** (`TT_Room_Alcove`, `Room_LatrinePit`, `Room_PitCover`) and **Kitchen** (`TT_Room_Kitchen`) were already installed previously and were **not** touched.
- **Guardpost** (`TT_Room_Guardpost`) + **all 12 remaining TT rooms** (`TT_Room`, `TT_Room_Aid`, `TT_Room_Ambush`, `TT_Room_Armory`, `TT_Room_Barracks`, `TT_Room_Cache`, `TT_Room_Cells`, `TT_Room_Commander`, `TT_Room_Crossroads`, `TT_Room_Prayer`, `TT_Room_Shura`, `TT_Room_Sleeping`) were staged offline in `C:\Users\nomisum\Documents\Shashpul_rooms_rework\<room>\` and **installed into the addon on 2026-12-23** via `rw_install.py` in strict order (`tex` → 26 `.edds` verified → `emat` → `meta` → `fbx`).
- **Backups:** Every replaced `.xob.meta` and `.fbx` was backed up outside the addon to `C:\Users\nomisum\Documents\Shashpul_rooms_rework\<room>\install_backup\20261223_171430..171432\`.
- **Workbench build verified (`logs_2026-12-23_13-32-38\console.log`):**
  - All **26 / 26** `.edds` (`*_NMO.edds`, `*_MASK.edds`) built in `Assets/Tunnels/TT/Data/` before `.emat` / `.xob.meta` / `.fbx`.
  - All **13 / 13** `.emat` files rebuilt (`Build successful`, `17:14:33–17:14:34`).
  - All **13 / 13** `.fbx` → `.xob` files rebuilt (`Build successful`, `17:14:34–17:14:52`, sizes `3.10–4.84 MB`).
  - **`0`** `Failed to load` and **`0`** `Wrong GUID` entries for any `TT_Room*` asset in `console.log` (and `0` in the last 200 lines overall).
- **Not touched:** `Prefabs/` (prefabs, probes, lamps, `TT_Pow` untouched), `Scripts/`, `Docs/blender/karez`, `Docs/blender/cliffs`, `Assets/Tunnels/Karez`. Not committed or pushed.
- **No new third-party textures added:** all 13 rooms use the existing scanned `MatPBRMulti` layers in `Docs/blender/rooms_rework/rw_layers.py` (`TT_Sup_Wall` at 1536 px/m, `CliffLayer_StoneTan` at 2816 px/m, `CliffLayer_Sand` at 4352 px/m, blackened `TT_Sup_Wall` at 1536 px/m; all `>= 1024 px/m`).

---

## 1. Pipeline Fixes (`Docs/blender/rooms_rework/`)

All existing switches and settings were preserved (`RW_DOOR_MODE`, `RW_DOOR_FOOT`, `RW_DOOR_FOOT_CLEAN`, `RW_DOOR_SHEAR_K`, `RW_DOOR_FOOT_FLAT`, `RW_DOOR_UV`, `RW_LOD_*`, etc.).

1. **Doorway jamb-foot fix (`rw_doors.py`):**
   - **Root cause on Guardpost:** `clean_foot` had disabled `wall_t` shearing and `wall_t` clamping below `z = 0.305`, placing the tube's `0.16` ring behind the room's 45° floor bevel (`t = -0.18..-0.05`) while step 2 only pushed room vertices with `t > tws - 0.05`, leaving a sharp protruding block (`room_deep: 20` on S door, `11` on N door).
   - **Fix:** Below `z = 0.305`, use purely horizontal outward flare (`±lat`, $C^1$-continuous with the vertical jamb at `z = 0.30`, never driving vertices below `z = 0`), smooth radius fade `k = _ss(0, 1, _u_foot(q))`, active `wall_t` probing along the 45° floor bevel (ramped smoothly by `_ss(0.08, 0.35, u)` so the flat doorway threshold stays exact), outlier-guarded `cap_v`/`0.16` clamping (`abs(th - tws) < 0.25`, max step `0.12 m`), and step-2 protection that skips flat room floor vertices (`v.normal.z > 0.75 and v.co.z < 0.12`) and never pushes low bevel vertices downward below `z = 0`.
   - **Result on Guardpost:** `room_deep` dropped from `20 -> 3` (S door) and `11 -> 5` (N door); `cap: 1 / 0`. Visually verified in `guardpost/preview/new_bake_door_S_foot.png` and `new_bake_door_N_foot.png` (protruding step and blocky corner completely gone).
2. **Dynamic doorway tube length for skew rooms (`rw_doors.py`, `rw_check.py`):**
   - `TT_Room_Aid` (door 1: `1.369 m`), `TT_Room_Cache` (doors 0/1/2: `1.402 / 1.475 / 1.562 m`), and `TT_Room_Commander` (door 2: `1.398 m`) have doorway tubes longer than `1.2 m` with `L/8` ring spacing. `fillet_doors`, `cap_faces`, and `seam` now detect each tube's actual length `L` relative to its socket and scale `dive_t` / `door_span` accordingly.
   - Clamped `FLOOR_UNDER` range to `t < min(0.95, tube_len - 0.45)` so it never enters the `0.40 m` joint keep-zone (`0.000 mm` joint-ring movement on all 13 rooms).
3. **Skew-room LOD1/LOD2 decimation & naming (`rw_room.py`):**
   - Tightened socket joint-ring protection radius from `6.0 m` to `2.2 m` so skewed room walls 4–5 m away are not frozen during decimation.
   - Reset `ratio` when `LOD1` releases `uv1` at `attempt == 4`, and release `material` border protection on `LOD2` (`free_mat = level >= 2`), matching the old kit's LOD2 behavior and eliminating LOD1/LOD2 collapses on all 6 skew rooms.
   - Fixed object renaming after replacing `best` so LOD objects never export with a `.001` Blender suffix.
4. **Recipes & Previews (`rw_recipes.py`, `rw_preview.py`):**
   - Added 12 unique room recipes (`TT_Room`, `Aid`, `Ambush`, `Armory`, `Barracks`, `Cache`, `Cells`, `Commander`, `Crossroads`, `Prayer`, `Shura`, `Sleeping`), each with its own architectural story, asymmetric vault/sag, wall defects, slump, worn paths, plaster zones, soot plumes, and distinct seed (`31..79`).
   - Added per-room camera sets and `Pow_Lamp` positions (converted from `Prefabs/Tunnels/Rooms/Room*.et`) in `rw_preview.py`, plus automatic socket-aligned doorway cameras (`door_<i>_foot`, `jambR`, `lintel`) for angled/skew walls.

---

## 2. All 13 Rooms — Summary Table (`rw_check.py` + `rw_room.py`)

All rooms passed with `folded_left = 0`, `tiny_faces = 0`, `joint ring max move = 0.000 mm` (LOD0 & UTM), `LOD0` tris unchanged (`max material slot <= 48,556 < 65,000`), and `LOD1`/`LOD2` tris strictly below old counts.

| Room | Stage Folder | LOD0 (Max Slot) | LOD1 (Old) | LOD2 (Old) | Holes (0/1/2/U) | Back Faces (0/1/2/U) [Old 0 / Old 2] | Joint Ring | Standing (Old→New, Lost) | Floor Flat (Old→New) | Door `room_deep` / `cap` | NMO / MASK |
|---|---|---:|---:|---:|---|---|---|---:|---|---|---|
| `TT_Room_Guardpost` | `guardpost` | 36,506 (35,604) | 12,392 (12,776) | 4,750 (4,898) | 0/0/0/0 | 2/3/5/2 [0 / 6,682] | 0.000 mm | 477→473 (4) | 67.7→29.4% | `[3, 5]` / `[1, 0]` | 4K / 2K |
| `TT_Room` | `room` | 45,548 (44,085) | 15,460 (15,940) | 6,790 (7,000) | 0/0/0/0 | 0/19/0/1 [42 / 5,794] | 0.000 mm | 704→704 (0) | 70.4→43.4% | `[7, 6, 0]` / `[0, 1, 0]` | 2K / 2K |
| `TT_Room_Aid` | `aid` | 39,120 (37,950) | 13,280 (13,692) | 5,372 (5,540) | 0/0/0/0 | 28/12/0/22 [57 / 8,738] | 0.000 mm | 582→582 (4) | 79.4→50.0% | `[4, 5, 24]` / `[0, 1, 0]` | 2K / 2K |
| `TT_Room_Ambush` | `ambush` | 41,258 (40,088) | 14,006 (14,440) | 5,414 (5,582) | 0/0/0/0 | 5/1/1/4 [0 / 7,688] | 0.000 mm | 640→630 (10) | 79.8→38.0% | `[15, 4, 4]` / `[0, 3, 0]` | 2K / 2K |
| `TT_Room_Armory` | `armory` | 30,510 (30,050) | 10,356 (10,678) | 3,550 (3,660) | 0/0/0/0 | 38/16/4/54 [76 / 57] | 0.000 mm | 481→466 (19) | 76.1→29.1% | `[2]` / `[0]` | 2K / 2K |
| `TT_Room_Barracks` | `barracks` | 38,778 (37,608) | 13,164 (13,572) | 5,442 (5,612) | 0/0/0/0 | 0/0/0/0 [0 / 7,089] | 0.000 mm | 580→559 (19) | 76.2→36.5% | `[15, 2, 12]` / `[0, 0, 0]` | 2K / 2K |
| `TT_Room_Cache` | `cache` | 42,274 (41,126) | 14,350 (14,794) | 5,444 (5,614) | 7/8/13/5* | 218/47/131/176* [241 / 5,439] | 0.000 mm | 589→550 (42) | 77.9→44.4% | `[22, 7, 14]` / `[0, 0, 0]` | 2K / 2K |
| `TT_Room_Cells` | `cells` | 43,662 (42,752) | 14,820 (15,280) | 5,080 (5,238) | 0/0/0/0 | 36/37/2/41 [26 / 182] | 0.000 mm | 565→544 (23) | 64.9→23.1% | `[4, 5]` / `[1, 0]` | 2K / 2K |
| `TT_Room_Commander` | `commander` | 36,802 (35,634) | 12,492 (12,880) | 5,544 (5,716) | 0/0/0/0 | 26/5/0/19 [15 / 8,209] | 0.000 mm | 552→547 (6) | 78.6→46.8% | `[7, 9, 4]` / `[2, 0, 5]` | 2K / 2K |
| `TT_Room_Crossroads` | `crossroads` | 49,576 (48,016) | 16,854 (17,350) | 7,266 (7,492) | 0/0/0/0 | 2/1/0/0 [0 / 7,442] | 0.000 mm | 612→611 (4) | 76.5→36.0% | `[1, 0, 3, 8]` / `[2, 2, 0, 1]` | 2K / 2K |
| `TT_Room_Prayer` | `prayer` | 33,516 (32,582) | 11,378 (11,730) | 4,804 (4,954) | 0/0/0/0 | 0/4/5/1 [15 / 7,085] | 0.000 mm | 494→473 (31) | 77.6→40.4% | `[1, 0]` / `[1, 0]` | 2K / 2K |
| `TT_Room_Shura` | `shura` | 49,476 (48,556) | 16,796 (17,316) | 5,756 (5,936) | 0/0/0/0 | 2/2/4/8 [1 / 31] | 0.000 mm | 684→682 (10) | 78.0→35.2% | `[10, 1]` / `[0, 0]` | 2K / 2K |
| `TT_Room_Sleeping` | `sleeping` | 33,660 (32,829) | 11,426 (11,780) | 4,416 (4,554) | 0/0/0/0 | 0/0/2/0 [0 / 6,234] | 0.000 mm | 550→541 (11) | 66.6→35.3% | `[13, 6]` / `[0, 0]` | 2K / 2K |

*\*`TT_Room_Cache` pre-existing installed model had `14/9/1426/11` holes and `241/237/5439/235` back faces; the reworked model strictly improves every LOD (`7/8/13/5` holes, `218/47/131/176` back faces).*

---

## 3. Room-by-Room Notes & Preview Paths

All previews are under `C:\Users\nomisum\Documents\Shashpul_rooms_rework\<folder>\preview\` and were visually inspected via `read_file`:

1. **`TT_Room_Guardpost`** (`guardpost`, seed 23): Watch choke-point with central baffle wall, NE watch vault, SW entry sag, SE slump scar + heap, patrol track around baffle nose, lamp soot. Jamb foot verified clean in `new_bake_door_S_foot.png` and `new_bake_door_N_foot.png` (13 previews).
2. **`TT_Room`** (`room`, seed 31): Tall 6×6×3 m central hub; NW dome vault, SE sag, deep dug W belly, SW slump scar + heap, Y-shaped worn traffic paths connecting S/E/N doors, lamp & W-wall soot (14 previews).
3. **`TT_Room_Aid`** (`aid`, seed 37, skew): 7-sided casualty station; central stretcher vault, W basin sag + damp seepage slump, mud-plastered recessed patient beds (protected), stretcher paths between S/NE/W doors (14 previews).
4. **`TT_Room_Ambush`** (`ambush`, seed 41, skew): 7-sided kill-box with crooked 2-segment baffle wall + protected firing slits; low S kill-zone ceiling, higher N defenders' gallery, battered baffle south face, SW collapse scar + heap (14 previews).
5. **`TT_Room_Armory`** (`armory`, seed 43): 5 arched raised-floor munitions bays + plastered E workbench (protected); arched central loading ceiling, SW wall scar + mound, crate-drag ruts from S door. Note: a narrow pre-existing kit UV1 band on the SE wall corner bevel outside the doorway shows slight stretch in `new_bake_door_0_foot.png` (8 previews).
6. **`TT_Room_Barracks`** (`barracks`, seed 47, skew): Bent 8-sided L-dormitory dug around a hard-rock inner rib; outer SE bend vaulted wider & higher, 3 mud-plastered sleeping ledges, S-curve trodden walkway, soot above 4 lamp niches + W lamp (14 previews).
7. **`TT_Room_Cache`** (`cache`, seed 53, skew): Squeezed 6-sided smuggling cache with 5 angled recesses + bench (all 3 doorway tubes `1.40–1.56 m` dynamically filleted); low W ceiling, E bench vault, dry SE slump scar + scree (14 previews).
8. **`TT_Room_Cells`** (`cells`, seed 59): Guard gallery + 3 holding cells behind protected arched doorways; E gallery higher, W gallery sagging, distinct per-cell character (W slumped corner, M wall hollow, E pacing depression), guard pacing trough (11 previews).
9. **`TT_Room_Commander`** (`commander`, seed 61, skew): 6-sided leader's quarters; vaulted mud-plastered NE sitting dais, plastered W sleeping nook, protected E map niche, rougher S/SE entry with SW slump scar (14 previews).
10. **`TT_Room_Crossroads`** (`crossroads`, seed 67, skew): 7-sided 4-door roundabout around central earth pillar; pillar asymmetrically eroded (NW spall scar, S/E shoulder wear), N/NE ring vault, SW sag, deep circular trodden track + 4 spokes (17 previews).
11. **`TT_Room_Prayer`** (`prayer`, seed 71): Reverently hand-finished hall; gentle central dome before protected mud-plastered arched mihrab + 2 book shelves, plastered raised prayer floor, rougher trodden shoe-strip between both S doors, dry SW corner slump (11 previews).
12. **`TT_Room_Shura`** (`shura`, seed 73): Grand council hall with 2 asymmetric sculpted pillars, raised plastered N dais, protected E radio alcove + table ledge, lofty dais vault, SW entry sag, E pillar base spall (11 previews).
13. **`TT_Room_Sleeping`** (`sleeping`, seed 79): Narrow dormitory with W and E mud-plastered sleeping platforms, 5 lamp niches with soot plumes, N aisle vault, S sag, bowed W wall, N end-wall slump scar + clods, deep central aisle trough (11 previews).

---

## 4. Remaining Verification (Not Yet Verified in Engine)

- **Visual in-engine inspection:** Open and inspect the 13 reworked rooms in World Editor / Arma Reforger to verify `MatPBRMulti` layer blend, global UV2 NMO/AO tangent orientation, doorway jamb-foot transitions, lighting, LOD1/LOD2 transitions, and collider walkability.
- **Rollback (if needed for any room):** `python Docs/blender/rooms_rework/rw_install.py C:\Users\nomisum\Documents\Shashpul_rooms_rework\<folder> restore <stamp>` (stamps `20261223_171430` for `.xob.meta`, `20261223_171431` / `171432` for `.fbx`).
- **Git:** Changes are not committed or pushed.

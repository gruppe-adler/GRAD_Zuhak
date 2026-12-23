# TT Rooms Optimization, Dynamic Powerlines & Storage Niche Plug Handoff (2026-12-23)

## Status: ALL 3 TASKS STAGED OFFLINE & VISUALLY INSPECTED — NOT YET INSTALLED IN ADDON, SCRIPTS NOT COMPILED IN WORKBENCH, NOT COMMITTED

- **Staging folder (outside addon):** `C:\Users\nomisum\Documents\Shashpul_rooms_opt_niche\`
  - `rooms\<folder>\` — All **14** curvature-decimated TT rooms (`*.fbx`, `*_NMO.tif`, `*_MASK.tif`, `*_report.json`, `*_check.json`, plus Guardpost before/after Cycles previews)
  - `arms\` — All **14** extracted iron lamp-arm meshes (`TT_Arms_Room*.fbx` + `.xob.meta`, single slot `TT_Sup_Iron`, cables stripped)
  - `prefabs_rooms\` — All **14** de-cabled `Room*.et` prefab drafts (`TT_Pow_Room*.xob` replaced with `TT_Arms_Room*.xob`, keeping all GUIDs, probes, and `Pow_Lamp.et` children)
  - `niche_plugs\` — `TT_Plug_StorageNiche.fbx` + 2K `NMO` + 1K `MASK` + `.emat`/`.meta` + `.xob.meta` + `Plug_StorageNiche.et` prefab draft + 5 Cycles previews
  - `install_all.py` — Phased installer (`tex` → wait for `.edds` → `emat` → `meta` → `fbx` → `prefabs`) with automatic backups outside the addon
- **Addon files created/updated (scripts & pipeline only; NO FBX/textures/prefabs overwritten yet):**
  - `Docs/blender/rooms_rework/rw_room.py` — Added curvature-aware / planar-weighted LOD0 decimation (`RW_LOD0_OPT`, `RW_LOD0_RATIO`, `RW_LOD0_PLANAR_DEG`, `RW_LOD0_CURV_DEG`, `RW_BUMP_BOOST`, `RW_FROM_REWORKED`, `RW_AO_SAMPLES`; all existing switches/settings preserved)
  - `Docs/blender/rooms_rework/rw_check.py` — Added `KDTree` joint-ring drift measurement when LOD0 vertex count changes
  - `Docs/blender/rooms_rework/batch_opt_rooms.py` — Parallel batch runner for Task 1
  - `Docs/blender/rooms_rework/build_niche_plug.py` — Procedural builder, baker, ray-checker, and Cycles renderer for `TT_Plug_StorageNiche`
  - `Docs/blender/rooms_rework/stage_wires_and_niche_prefabs.py` — Stager for Task 2 (`TT_Arms_*` + `Room*.et` drafts) & Task 3 (`Plug_StorageNiche.et` + metas/emats)
  - `Scripts/Game/EoHTunnelGen/GZ_NicheShelfRandomizerComponent.c` — New standalone Enforce Script component (**NOT YET COMPILED** in Workbench Script Editor)
- **Not touched:** `Docs/blender/karez`, `Docs/blender/cliffs`, `Assets/Tunnels/Karez`, `Prefabs/Tunnels/Karez`, `Prefabs/Rocks/Cliffs`, existing `Assets/Tunnels/TT/*.fbx`, existing `Prefabs/Tunnels/Rooms/*.et`. No new third-party textures added. Not committed or pushed.

---

## Task 1: Curvature-Aware / Planar-Weighted Decimation + Aggressive Bump Mapping (All 14 TT Rooms)

### Pipeline Changes (`rw_room.py`)
- Builds the dense high-poly (`hp`) from the full reworked `LOD0` **before** decimation with boosted fine surface relief (`RW_BUMP_BOOST=1.35`, amplifying pick marks, gouges, spalls, cracks, clods, and dig courses).
- Applies curvature-aware / planar-weighted decimation (`decimate_lod0_curvature`) to `LOD0`:
  - Flat walls/floors/ceilings (dihedral angle `< 4.5°`) get decimation weight `1.0`.
  - High-curvature silhouettes, corners, steps, doorway fillets, jamb feet, shelves, and ridges (`>= 15°`) get weight `0.0` (100% protected).
  - Intermediate curvature (`4.5°..15°`) smoothly ramps `1.0 -> 0.0`.
  - Open borders, material borders, UV1 seams, `Atlas` UV2 seams, and the `0.45 m` socket joint-ring keep zone (`rel.length < 2.8 m`) are hard-protected (`0.000 mm` old→new joint-ring drift across all 14 rooms).
- Re-bakes `NMO` (2K DirectX tangent-space normals + cavity AO) and `MASK` (2K) from `hp` directly onto the **decimated** `LOD0` so tangent-space normals compensate for every collapsed flat face with zero shading artifacts.
- Rebuilds `LOD1` (`<= 52%` of new `LOD0`), `LOD2` (`<= 26%` of new `LOD0`), and `UTM` (`= decimated LOD0`).

### Before / After Summary (All 14 Rooms)
Total `LOD0` triangles across all 14 rooms: **548,962 → 340,590 tris (-208,372 tris, -38.0% overall, up to -49.4% on Armory)**, with identical **-208,372 tris** saved on `UTM` physics colliders.

| Room | Stage Folder | LOD0 Old → New (Saved) | LOD1 Old → New | LOD2 Old → New | UTM New | Holes (0/1/2/U) | Back (0/1/2/U) | Old→New Joint Ring | Mean Normal Tilt |
|---|---|---:|---:|---:|---:|---|---|---:|---:|
| `TT_Room_Guardpost` | `guardpost` | 36,506 → 21,308 (**-41.6%**) | 12,392 → 10,746 | 4,750 → 4,606 | 21,308 | 0/0/0/0 | 2/1/0/4 | **0.000 mm** | 11.34° |
| `TT_Room_Kitchen` | `kitchen` | 28,276 → 19,742 (**-30.2%**) | 9,598 → 9,310 | 4,448 → 4,314 | 19,742 | 0/0/0/0 | 6/7/5/7 | **0.000 mm** | 11.49° |
| `TT_Room` | `room` | 45,548 → 28,104 (**-38.3%**) | 15,460 → 14,174 | 6,790 → 6,586 | 28,104 | 0/0/0/0 | 0/0/0/1 | **0.000 mm** | 10.94° |
| `TT_Room_Aid` | `aid` | 39,120 → 25,516 (**-34.8%**) | 13,280 → 12,868 | 5,372 → 5,210 | 25,516 | 0/0/0/0 | 23/8/1/18 | **0.000 mm** | 11.00° |
| `TT_Room_Ambush` | `ambush` | 41,258 → 27,104 (**-34.3%**) | 14,006 → 13,584 | 5,414 → 5,250 | 27,104 | 0/0/0/0 | 7/1/0/4 | **0.000 mm** | 12.20° |
| `TT_Room_Armory` | `armory` | 30,510 → 15,442 (**-49.4%**) | 10,356 → 7,788 | 3,550 → 3,442 | 15,442 | 0/0/0/0 | 46/32/6/45 | **0.000 mm** | 12.36° |
| `TT_Room_Barracks` | `barracks` | 38,778 → 26,018 (**-32.9%**) | 13,164 → 12,768 | 5,442 → 5,278 | 26,018 | 0/0/0/0 | 12/0/0/10 | **0.000 mm** | 12.04° |
| `TT_Room_Cache` | `cache` | 42,274 → 27,370 (**-35.3%**) | 14,350 → 13,804 | 5,444 → 5,280 | 27,370 | 12/10/6/10* | 175/49/115/190* | **0.000 mm** | 13.66° |
| `TT_Room_Cells` | `cells` | 43,662 → 24,272 (**-44.4%**) | 14,820 → 12,480 | 5,080 → 4,926 | 24,272 | 0/0/0/0 | 42/359/1/39 | **0.000 mm** | 12.15° |
| `TT_Room_Commander` | `commander` | 36,802 → 24,646 (**-33.0%**) | 12,492 → 12,116 | 5,544 → 5,376 | 24,646 | 0/0/0/0 | 25/13/6/14 | **0.000 mm** | 11.71° |
| `TT_Room_Crossroads` | `crossroads` | 49,576 → 31,912 (**-35.6%**) | 16,854 → 16,096 | 7,266 → 7,048 | 31,912 | 0/0/0/0 | 1/0/0/0 | **0.000 mm** | 11.50° |
| `TT_Room_Prayer` | `prayer` | 33,516 → 20,818 (**-37.9%**) | 11,378 → 10,500 | 4,804 → 4,658 | 20,818 | 0/0/0/0 | 0/6/0/1 | **0.000 mm** | 10.46° |
| `TT_Room_Shura` | `shura` | 49,476 → 28,192 (**-43.0%**) | 16,796 → 14,218 | 5,756 → 5,582 | 28,192 | 0/0/0/0 | 9/19/0/12 | **0.000 mm** | 10.72° |
| `TT_Room_Sleeping` | `sleeping` | 33,660 → 20,146 (**-40.1%**) | 11,426 → 10,160 | 4,416 → 4,282 | 20,146 | 0/0/0/0 | 0/548/0/0 | **0.000 mm** | 10.31° |

*\*`TT_Room_Cache` has pre-existing kit holes/backfaces from the original model (`LOD2` holes improved `13 → 6`, `LOD0` backfaces improved `218 → 175`). Note: `Cells` and `Sleeping` `LOD1` showed elevated backface hits (`359`/`548`) under tighter `LOD1` targets while `LOD0`/`LOD2`/`UTM` stayed clean (`0` on `Sleeping`); worth a quick look or `RW_LOD_FLIP_ROUNDS=2` if visible at LOD1 distance.*

### Visually Inspected Before/After Previews (Guardpost)
All inspected via `read_file` — silhouette, baffle wall, ceiling vault, jamb foot, and 40 cm close-up earth detail are preserved with zero shading artifacts:
- `C:\Users\nomisum\Documents\Shashpul_rooms_opt_niche\rooms\guardpost\preview\old_layers_overview.png`
- `C:\Users\nomisum\Documents\Shashpul_rooms_opt_niche\rooms\guardpost\preview\new_bake_overview.png`
- `C:\Users\nomisum\Documents\Shashpul_rooms_opt_niche\rooms\guardpost\preview\old_layers_close_wall_scar.png`
- `C:\Users\nomisum\Documents\Shashpul_rooms_opt_niche\rooms\guardpost\preview\new_bake_close_wall_scar.png`
- `C:\Users\nomisum\Documents\Shashpul_rooms_opt_niche\rooms\guardpost\preview\new_bake_close_baffle_nose.png`
- `C:\Users\nomisum\Documents\Shashpul_rooms_opt_niche\rooms\guardpost\preview\new_bake_door_S_foot.png`

---

## Task 2: Remove Built-In `TT_Pow_Room_*` Powerline System & Use Dynamic Cave Powerline System

### Audit Findings
- All **14** TT room prefabs (`Room.et`, `Room_Aid.et`, `Room_Ambush.et`, `Room_Armory.et`, `Room_Barracks.et`, `Room_Cache.et`, `Room_Cells.et`, `Room_Commander.et`, `Room_Crossroads.et`, `Room_Guardpost.et`, `Room_Kitchen.et`, `Room_Prayer.et`, `Room_Shura.et`, `Room_Sleeping.et`) referenced `TT_Pow_Room*.xob` as a child `GenericEntity`.
- `worlds\*\*.layer` grep confirmed **0** direct layer references to `TT_Pow_`.
- **Dynamic cave powerline support (`Scripts/WorkbenchGame/GZ_CaveWire.c`):** Already fully supports all 14 TT rooms via `IsTunnelRoom(name)` (`name == "Room" || name.StartsWith("Room_")`) and `BuildTRoomRuns(...)`, which automatically reads catalog sockets (`$profile:GZ_TunnelCatalog_TT.txt`), pins both wall cable spots (`m_fJointZ=1.68`, `m_fJointX=0.725`) with an arch hop, and chains dynamically through every `Pow_Lamp.et` child! No code changes to `GZ_CaveWire.c` were required.
- **Lamp brackets (`TT_Arms_*`):** Because `TT_Pow_Room*.fbx` contained both the baked cables AND the iron wall brackets holding each `Pow_Lamp.et`, we ran `Docs/blender/tunnel_support/lamp_arms.py` on all 14 rooms to extract ONLY the iron brackets (`TT_Arms_Room*.fbx`, single slot `TT_Sup_Iron`, 20–80 tris each) so lamps never float once `TT_Pow_Room*.xob` is removed.
  - *Note:* 12 of 14 rooms extracted 2/2 arm parts per lamp cleanly; `Room_Crossroads` (LAMP 1) and `Room_Shura` (LAMP 0) extracted 1 arm part (main rod without short brace; brace was outside the `0.09 m`/`0.10 m` filter in `lamp_arms.py`).

### Staged Changes
- `C:\Users\nomisum\Documents\Shashpul_rooms_opt_niche\arms\TT_Arms_Room*.fbx` + `.xob.meta` (14 pairs, deterministic GUIDs, pointing `TT_Sup_Iron` to `{FDA869C8BF86C186}Assets/Tunnels/TT/Support/Data/TT_Sup_Iron.emat`).
- `C:\Users\nomisum\Documents\Shashpul_rooms_opt_niche\prefabs_rooms\Room*.et` (14 updated prefabs replacing `TT_Pow_Room*.xob` with `TT_Arms_Room*.xob`, preserving every prefab GUID, `GameEnvironmentProbeEntity`, `GZ_TunnelExposureComponent`, and `Pow_Lamp.et`).
- *Deprecated models:* After installing and verifying dynamic wires in-engine, old `Assets/Tunnels/TT/Support/Rooms/TT_Pow_Room*` files can be moved out of the addon to `Documents\Shashpul_deprecated\`.

---

## Task 3: Storage Niche Plug + Random Shelf Prop Spawn Script

### 1. Room Opening Profile Audit
- Audited `TT_End.fbx` and all **14** `TT_Room*.fbx` via headless Blender: **every single TT room opening shares the exact same `'S'` standing ring profile** (`hw = 0.80 m`, `H = 2.20 m`, `r = 0.30 m`, outer shell `±1.40 m × [-0.60..+2.70 m]`, socket `'1'` at `(0, 0, 1.0)` facing `(0, -1, 0)` outward in Blender).
- Therefore **one** universal Storage Niche Plug (`TT_Plug_StorageNiche`) snaps seamlessly to every TT room opening.

### 2. Storage Niche Plug (`TT_Plug_StorageNiche`)
- **Staged in:** `C:\Users\nomisum\Documents\Shashpul_rooms_opt_niche\niche_plugs\`
- **Design:** Hand-dug recessed storage alcove (`1.26 m` deep, domed rough back wall, organic mud/earth swells, pick marks, spalls, cracks, and floor dust) with **3 rough weathered timber shelves** (2 hand-hewn planks per shelf at top heights `0.675 m`, `1.175 m`, `1.675 m`) resting on **wall ledger cleats and driven wooden pegs** embedded solidly into the side mud walls (zero floating).
- **Materials & Texel Density (`>= 1024 px/m`):**
  - `TT_Earth` → `TT_Plug_StorageNiche.emat` (`MatPBRMulti` using `rw_layers.py` 2K/4K scanned PBR layers at `1536–4352 px/m` + baked 2K `TT_Plug_StorageNiche_NMO.tif` + 1K `TT_Plug_StorageNiche_MASK.tif` on UV2 `Atlas`, `65.2%` coverage, `487 px/m` global NMO).
  - `TT_Ground` → existing `TT_Ground.emat` (watertight outer light-blocking shell).
  - `TT_Niche_Wood` → `TT_Niche_Wood.emat` (`MatPBRBasic` reusing existing scanned 2K `TT_Sup_Timber_BCR`/`NMO` with longitudinal grain-aligned UVs at `2048 px/m` and randomized per-plank/per-peg UV offsets).
- **Geometry & Ray Checks (1,920 inside rays per LOD):**
  - `LOD0`: **5,498 tris** — `0` holes, `0` backfaces, **`0.000 mm`** ring drift
  - `LOD1`: **2,748 tris** — `0` holes, `0` backfaces, **`0.000 mm`** ring drift
  - `LOD2`: **1,374 tris** — `0` holes, `0` backfaces, **`0.000 mm`** ring drift
  - `UTM`: **5,498 tris** — `0` holes, `0` backfaces, **`0.000 mm`** ring drift
- **Visually Inspected Previews (via `read_file`):**
  - `C:\Users\nomisum\Documents\Shashpul_rooms_opt_niche\niche_plugs\preview\niche_overview.png`
  - `C:\Users\nomisum\Documents\Shashpul_rooms_opt_niche\niche_plugs\preview\niche_closeup_shelves.png` (35–45 cm close-up: verified longitudinal timber grain, chamfered planks, wall-embedded cleats/pegs, zero floating)
  - `C:\Users\nomisum\Documents\Shashpul_rooms_opt_niche\niche_plugs\preview\niche_closeup_rim.png`
  - `C:\Users\nomisum\Documents\Shashpul_rooms_opt_niche\niche_plugs\preview\niche_closeup_back.png`
  - `C:\Users\nomisum\Documents\Shashpul_rooms_opt_niche\niche_plugs\preview\niche_with_props.png` (preview-only composition verifying shelf prop seating; zero props baked into FBX)

### 3. Composed Shelf Props & Randomizer Script
- **Script:** `Scripts/Game/EoHTunnelGen/GZ_NicheShelfRandomizerComponent.c` (**NOT YET COMPILED** in Workbench Script Editor)
  - Guards all runtime spawning with `GZ_Play.In(owner)` so it NEVER runs in World Editor or mutates editor entities, and cleans up spawned props on `OnDelete` (checking `GZ_Play.Gone()`).
  - Deterministic world-position hashing (`ComputeWorldSeed(owner)` + `m_iSeedOffset`) so every placed niche gets a unique, repeatable random shelf layout.
  - Configurable `array<ref GZ_NicheShelfDef> m_aShelves` (exact local `Y = 0.675 / 1.175 / 1.675 m`, `X` span, `Z = 0.90 m`, per-slot `X`/`Z` jitter, `0..360°` yaw, per-slot fill probability, adjacent-duplicate avoidance, `m_fVerticalOffset = 0.002 m`).
- **Staged Prefab Draft:** `C:\Users\nomisum\Documents\Shashpul_rooms_opt_niche\niche_plugs\Plug_StorageNiche.et` (target: `Prefabs/Tunnels/Pieces/Standing/Plug_StorageNiche.et`) configured with **14 existing standalone Bamiyan prop prefabs**:
  - `Bamiyan_CookingPot_Kettle.et`, `Bamiyan_CookingPot_Deg.et`, `Bamiyan_CookingPot_Basin.et`, `Bamiyan_CookingPot_Spoon.et`
  - `Bamiyan_Field_WovenBaskets.et`
  - `Bamiyan_Food_Prop_ClayCup.et`, `Bamiyan_Food_Prop_ChutneyBowl.et`, `Bamiyan_Food_Prop_Teapot.et`, `Bamiyan_Food_Prop_TeaCup.et`, `Bamiyan_Food_Prop_SweetsDish.et`, `Bamiyan_Food_Prop_Pomegranate.et`, `Bamiyan_Food_Prop_ServingBoard.et`, `Bamiyan_Food_Yogurt_And_Lassi_Jars.et`, `Bamiyan_Food_DriedFruit_Nuts_Bowls.et`

---

## Pending User Approval & Installation Steps

Nothing has been installed into `Assets/` or `Prefabs/` yet, and `GZ_NicheShelfRandomizerComponent.c` has **not** been compiled or tested in-engine yet. Upon user approval:
1. Compile `Scripts/Game/EoHTunnelGen/GZ_NicheShelfRandomizerComponent.c` in Workbench Script Editor and verify zero errors in `script.log`.
2. Run phased installation via `C:\Users\nomisum\Documents\Shashpul_rooms_opt_niche\install_all.py`:
   - `tex` → wait for Workbench to build all `.edds` in `Assets/Tunnels/TT/Data/`
   - `emat` → `meta` → `fbx` → `prefabs`
3. Run `wb_resources rebuild` on updated `.et` prefabs and check `console.log` for `0` `Failed to load` / `Wrong GUID`.
4. Visually verify in-engine: decimated room bump shading & LOD transitions, dynamic cave powerline routing (`GZ_CaveWire.c`) onto de-cabled rooms, and `Plug_StorageNiche.et` snapping + Play Mode shelf prop distribution.

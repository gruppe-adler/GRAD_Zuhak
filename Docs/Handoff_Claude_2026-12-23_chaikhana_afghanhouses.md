# Handoff: Chaikhana Canopy Rework & Afghan Houses (01–04) Full Rework (2026-12-23)

> **Status: STAGED OFFLINE — NOT INSTALLED IN ADDON OR VERIFIED IN ENGINE YET.**
> All new/reworked FBXs, textures, materials, metas, prefab drafts, and install scripts are staged strictly outside the addon awaiting user review and approval:
> - **Part 1 (Chaikhana Canopy + 11 Split Props):** `C:\Users\nomisum\Documents\Shashpul_chaikhana_rework\`
> - **Part 2 (Afghan Houses 01–04 + FrontDoors):** `C:\Users\nomisum\Documents\Shashpul_afghanhouses_rework\`
> - Zero third-party texture sources were added (100% reused existing Poly Haven CC0 2K scans already in `Assets/Props/Bamiyan/Textures/` and `afghan-houses` `_Layers/`).
> - Zero karez/cliff/script files were touched; Workbench and other Blender processes were left untouched.

---

## PART 1: `{5CC0B163A663C5F9}Prefabs/Props/Bamiyan/Bamiyan_Chaikhana_Canopy.et`

### What Was Wrong Before
- Monolithic `138,640`-tri FBX with **only `LOD0`** (no `LOD1`/`LOD2`).
- All furniture (`TakhtBed`, `TushakMattress`, 3 bolsters, 4 throw pillows, 8 loose mudbricks) was fused permanently into the canopy mesh.
- No woven cloth shade awning, no side curtain, no braided rope lashings, no iron brackets/lantern hook, no low tea table or hanging lantern, and no composed tea set.

### What Was Built & Split (12 Assets + Updated Composite Prefab)
- **`Bamiyan_Chaikhana_Canopy.fbx` (Architectural Structure ONLY):**
  - Asymmetric hand-plastered mudbrick enclosure walls with a recessed `taqcha` wall niche & split-plank wooden shelf/lintel.
  - 4 gnarled poplar corner posts, 2 main beams, 7 rafters, 4 diagonal knee braces (longitudinal cylindrical UVs with per-log random offsets).
  - Braided hemp rope lashings at post-beam and rafter joints (`Bamiyan_Reed`), forged-iron U-brackets, nails, and front-beam lantern hook (`Bamiyan_Metal`).
  - Conformed reed-thatch roof + mud roof cap (0 mm floating).
  - Tensioned/sagging crimson front sun-shade awning with stitched hem, metal grommets, and corner tie-down ropes (`Bamiyan_Cloth_Crimson`, continuous pre-deformation quad UVs).
  - Tied-back green side shade curtain at right-front post (`Bamiyan_Cloth_Green`) + rear wall kilim valance (`Bamiyan_Rug`) — keeps all 7 original `.xob.meta` material slots actively in use (preventing Workbench slot-removal dialogs) plus new 8th slot `Bamiyan_Metal`.
- **11 Split Standalone Props** (each origin-centered at `z_min = 0.0`, except Lantern at top hook `z_max = 0.0`; each with `LOD0`, `LOD1`, `LOD2`, `UTM_*` collider, `.xob.meta`, `.et`, `.et.meta`):
  - `Bamiyan_Chaikhana_Takht` (slatted wooden daybed with low back/left rails & iron corner brackets)
  - `Bamiyan_Chaikhana_Tushak` (plush tufted quilted mattress with welt piping, grounded flat underside)
  - `Bamiyan_Chaikhana_Bolster_Crimson`, `Bamiyan_Chaikhana_Bolster_Green` (plump cylindrical bolsters with pleated ends & button dimples)
  - `Bamiyan_Chaikhana_Pillow_Rug`, `Bamiyan_Chaikhana_Pillow_Crimson`, `Bamiyan_Chaikhana_Pillow_Green` (slumped throw pillows with lived-in elbow indents)
  - `Bamiyan_Chaikhana_LowTable` (low Afghan wooden tea table with splayed legs & iron corner straps)
  - `Bamiyan_Chaikhana_Lantern` (forged-iron hanging oil lantern with chain, vented dome, cage struts, reservoir)
  - `Bamiyan_Chaikhana_Mudbrick_01`, `Bamiyan_Chaikhana_Mudbrick_02` (chipped sun-dried mudbricks placed loosely outside walls)
- **Updated `Bamiyan_Chaikhana_Canopy.et`:** Composes all 11 standalone split props (14 child instances) **plus reuses 6 existing Bamiyan food/tea prefabs** (`Bamiyan_Food_Prop_Dastarkhan.et`, `Bamiyan_Food_Tea_And_Sweets_Tray.et`, `Bamiyan_Food_Prop_Teapot.et`, `Bamiyan_Food_Prop_TeaCup.et` ×2, `Bamiyan_Food_Prop_SweetsDish.et`) cleanly on the low table and wall niche.

### Part 1 Metrics (All Slots `< 65,000` tris, Triangles Only, `>= 1759 px/m`)

| Asset | LOD0 Tris | LOD1 Tris | LOD2 Tris | Collider Tris | Avg TD @2K | Slots |
|---|---:|---:|---:|---:|---:|---:|
| `Bamiyan_Chaikhana_Canopy` | 49,492 | 22,270 | 9,898 | 96 | 2,579 px/m | 8 |
| `Bamiyan_Chaikhana_Takht` | 2,660 | 1,330 | 664 | 36 | 2,031 px/m | 2 |
| `Bamiyan_Chaikhana_Tushak` | 12,288 | 4,300 | 1,720 | 12 | 3,180 px/m | 1 |
| `Bamiyan_Chaikhana_Bolster_Crimson` | 12,288 | 4,300 | 1,720 | 12 | 5,046 px/m | 1 |
| `Bamiyan_Chaikhana_Bolster_Green` | 12,288 | 4,300 | 1,720 | 12 | 5,046 px/m | 1 |
| `Bamiyan_Chaikhana_Pillow_Rug` | 12,288 | 4,300 | 1,720 | 12 | 3,739 px/m | 1 |
| `Bamiyan_Chaikhana_Pillow_Crimson` | 12,288 | 4,300 | 1,720 | 12 | 4,672 px/m | 1 |
| `Bamiyan_Chaikhana_Pillow_Green` | 12,288 | 4,300 | 1,720 | 12 | 4,675 px/m | 1 |
| `Bamiyan_Chaikhana_LowTable` | 1,472 | 736 | 368 | 12 | 2,407 px/m | 2 |
| `Bamiyan_Chaikhana_Lantern` | 532 | 266 | 133 | 12 | 4,338 px/m | 2 |
| `Bamiyan_Chaikhana_Mudbrick_01` | 768 | 306 | 138 | 12 | 1,759 px/m | 1 |
| `Bamiyan_Chaikhana_Mudbrick_02` | 768 | 306 | 138 | 12 | 1,759 px/m | 1 |

### Part 1 Verification Renders (Inspected via `read_file`)
- Overview: `C:\Users\nomisum\Documents\Shashpul_chaikhana_rework\renders\chaikhana_overview.png`
- Canopy awning, rope lashing & timber joint (40 cm): `C:\Users\nomisum\Documents\Shashpul_chaikhana_rework\renders\chaikhana_closeup_canopy_lashing.png`
- Tushak, bolsters & pillows macro (35 cm): `C:\Users\nomisum\Documents\Shashpul_chaikhana_rework\renders\chaikhana_closeup_pillows_tushak.png`
- Low tea table, dastarkhan, tea tray, teapot & cups (40 cm): `C:\Users\nomisum\Documents\Shashpul_chaikhana_rework\renders\chaikhana_closeup_teatable_lantern.png`
- Wall niche & kilim valance (40 cm): `C:\Users\nomisum\Documents\Shashpul_chaikhana_rework\renders\chaikhana_closeup_wall_niche.png`
- Standalone split props lineup: `C:\Users\nomisum\Documents\Shashpul_chaikhana_rework\renders\chaikhana_props_lineup.png`

---

## PART 2: Half-Done Afghan Houses Found & Full Rework (`AfghanHouse_01`–`04`)

### Where They Were Found & What Was Broken
- Found on branch `afghan-houses` (`3fd708d5`, `"afghan houses wip"`), with only orphaned `.txo` files left on `main` under `Prefabs/Structures/AfghanHouses/`.
- **Before (verified via diagnostic renders in `C:\Users\nomisum\Documents\Shashpul_afghanhouses_rework\diag_orig\`):**
  1. Blobby melted AI-mesh geometry with jagged paper-thin floating roof overhangs (`AfghanHouse_01`, `03`).
  2. Melted vertical-extruded foundation skirts with gaping cutout holes (`AfghanHouse_02`, `03`).
  3. Missing underside void under the exterior staircase on `AfghanHouse_04` (stairs floated over an empty triangular hole).
  4. All 4 base houses were closed solid boxes with **no enterable interiors**.
  5. Severe texel density failure: `WoodPlanks` at **105 px/m**, `WoodLogs` at **178 px/m**, and `AfghanHouse_02`/`03`/`04` exterior walls at **627–814 px/m** (all below the mandatory `1024 px/m`).

### What Was Reworked (4 Houses + 2 Articulated FrontDoors)
- **`AfghanHouse_01` (`~5.0 × 4.8 × 3.6 m`):** Compact single-room enterable `pakhsa` mudbrick dwelling with battered walls, rubble-stone plinth, eroded parapet coping, protruding poplar roof beams, 2 carved wooden `parnala` rain spouts, timber lintels & ajar shuttered windows with forged-iron security bars/hinges, worn stone threshold, interior clay floor, 2 recessed `taqcha` wall niches, corner stone hearth + rooftop chimney, and reed-matting + poplar-beam interior ceiling.
- **`AfghanHouse_02` (`~6.8 × 6.2 × 5.8 m`) + `AfghanHouse_02_FrontDoor`:** Two-story Afghan valley house with recessed upper `aiwan` veranda supported by crooked poplar posts & header beam, solid rubble-stone plinth, clean sturdy wooden exterior ladder, enterable ground & upper levels, protruding floor/roof joists, `parnala` spouts, rooftop chimney, shuttered windows, and standalone hinged plank `FrontDoor`.
- **`AfghanHouse_03` (`~7.8 × 5.4 × 3.9 m`):** Stepped two-room rural compound house on solid rubble-stone plinth with clean stepped stone entry stoops (zero holes/melted skirts), two enterable rooms connected by an interior mudbrick doorway, stepped parapets, protruding poplar rafters, `parnala` spouts, shuttered windows, interior niches & reed-and-beam ceilings.
- **`AfghanHouse_04` (`~9.2 × 9.6 × 4.6 m`) + `AfghanHouse_04_FrontDoor`:** Large terrace house with a **solid built-in mudbrick exterior staircase** + stepped mudbrick handrail parapet climbing cleanly to the walled walkable roof terrace (zero underside voids!), rooftop chimney, `parnala` spouts, enterable main hall with reed-and-beam ceiling, stone hearth, wall niches, shuttered windows, and standalone hinged plank `FrontDoor`.
- **Materials & Weathering:** `MatPBRMulti` exterior walls (`HouseLayer_ClayPlaster` + eroded `HouseLayer_MudBrick` [R] + `HouseLayer_CrackedPlaster` [G] + `HouseLayer_RubbleStone` plinth [B]) with freshly baked 2K `MASK`, `DirtMASK` (rain streaks, ground splash, AO crevices), and `GlobalNMOMap` (baked AO), plus direct world-meter UVs on all timber/iron/stone/reed slots.

### Part 2 Metrics (All Slots `< 65,000` tris, `0` Interior Backfaces, All Slots `>= 1182 px/m`)

| Asset | LOD0 Tris | LOD1 Tris | LOD2 Tris | Collider Tris | Wall TD (Effective) | Min Other Slot TD | Interior Ray-Check |
|---|---:|---:|---:|---:|---:|---:|---|
| `AfghanHouse_01` | 38,106 | 17,146 | 7,620 | 96 | 1,850 px/m (`×16.44`) | 1,219 px/m | 192 rays, **0 backfaces** |
| `AfghanHouse_02` | 61,898 | 27,854 | 12,378 | 108 | 1,850 px/m (`×23.20`) | 1,289 px/m | 384 rays, **0 backfaces** |
| `AfghanHouse_02_FrontDoor` | 1,000 | 500 | 250 | 12 | — | 1,975 px/m | N/A |
| `AfghanHouse_03` | 43,392 | 19,526 | 8,678 | 96 | 1,850 px/m (`×21.19`) | 1,193 px/m | 384 rays, **0 backfaces** |
| `AfghanHouse_04` | 53,914 | 24,260 | 10,782 | 240 | 1,850 px/m (`×25.29`) | 1,182 px/m | 192 rays, **0 backfaces** |
| `AfghanHouse_04_FrontDoor` | 1,000 | 500 | 250 | 12 | — | 1,892 px/m | N/A |

### Part 2 Verification Renders (Inspected via `read_file`)
All 16 renders live in `C:\Users\nomisum\Documents\Shashpul_afghanhouses_rework\renders\`:
- `AfghanHouse_01_overview.png`, `AfghanHouse_01_closeup_wall_plinth.png`, `AfghanHouse_01_closeup_roof_parapet.png`, `AfghanHouse_01_interior.png`
- `AfghanHouse_02_overview.png`, `AfghanHouse_02_closeup_wall_plinth.png`, `AfghanHouse_02_closeup_roof_parapet.png`, `AfghanHouse_02_interior.png`
- `AfghanHouse_03_overview.png`, `AfghanHouse_03_closeup_wall_plinth.png`, `AfghanHouse_03_closeup_roof_parapet.png`, `AfghanHouse_03_interior.png`
- `AfghanHouse_04_overview.png`, `AfghanHouse_04_closeup_wall_plinth.png`, `AfghanHouse_04_closeup_roof_parapet.png`, `AfghanHouse_04_interior.png`
- Before-comparison renders: `C:\Users\nomisum\Documents\Shashpul_afghanhouses_rework\diag_orig\AfghanHouse_01..04_orig.png`

---

## Install Plan (Pending User Approval)

**Nothing has been installed into `addons\Shashpul` or verified in Enfusion Workbench yet.** Once approved:

1. **Install Part 1 (Chaikhana Canopy + 11 Split Props):**
   ```powershell
   python C:\Users\nomisum\Documents\Shashpul_chaikhana_rework\install_chaikhana_rework.py
   ```
   - Automatically backs up existing `Bamiyan_Chaikhana_Canopy.fbx` as `.fbx.bak`.
   - Installs `.xob.meta` first, then `.fbx` into `Assets/Props/Bamiyan/`.
   - Installs the 11 child `.et`/`.et.meta` prefabs first, then updates `Prefabs/Props/Bamiyan/Bamiyan_Chaikhana_Canopy.et`.
2. **Install Part 2 (Afghan Houses 01–04 + FrontDoors) in 2 Workbench-safe phases:**
   ```powershell
   python C:\Users\nomisum\Documents\Shashpul_afghanhouses_rework\install_afghanhouses_rework.py textures
   # Wait for Workbench to import all .tif -> .edds
   python C:\Users\nomisum\Documents\Shashpul_afghanhouses_rework\install_afghanhouses_rework.py assets
   ```
3. **Workbench Verification:**
   - Rebuild resources via `wb_resources` (`rebuild`, never `register`).
   - Check the newest `console.log` for zero `Failed to load` and zero `Wrong GUID`.
   - Inspect `Bamiyan_Chaikhana_Canopy.et` and `AfghanHouse_01..04.et` in-engine in first-person (walkthrough doorways, interiors, House 04 exterior stairs & roof terrace).

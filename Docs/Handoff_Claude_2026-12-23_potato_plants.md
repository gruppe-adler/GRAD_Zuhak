# Handoff — Potato Plants (`Solanum tuberosum_01`) Offline Build & Staging

**Date:** 2026-12-23  
**Status:** Built, rendered, and visually verified offline — **staged outside addon, awaiting user approval to install**.

---

## 1. Summary

Converted the purchased **3D Garden Plants — Solanum tuberosum_01** arch-viz potato plants (`9.5k–149k` tris each) into **6 wind-reactive, single-draw-call Enfusion foliage assets** (`GZ_Potato_01` .. `GZ_Potato_06`) with 4 LODs (`LOD0`–`LOD3`), a unified 2048×2048 photo-scanned PBR atlas with alpha-preserving mipmaps, **3 lightweight Bamiyan hand-hoed earth ridge mound variants** (`GZ_PotatoRidge_01` .. `GZ_PotatoRidge_03`), and a pre-wired `GZ_PotatoFieldGenerator.et` prefab for `Scripts/Game/Generators/GZ_PotatoFieldGeneratorEntity.c`.

All outputs and pipeline scripts are staged strictly **outside the addon** in:
- `C:\Users\nomisum\Documents\Shashpul_potato_plants\`
  - `addon_stage/` — exact target addon directory tree ready to copy
  - `stage/` — raw exported `.fbx`, `.tif`, `.dds`, `.json` metrics
  - `previews/` — 5 Cycles verification renders
  - `scripts/` — reproducible Python/Blender pipeline scripts
  - `install_potato_plants.py` — strict Enfusion-order installer

---

## 2. Selected Variants & LOD Triangle Table

Six field-ready variants were selected from `001`–`008` to cover young shoots, compact/medium bushy plants, and lush flowering clumps suited to `0.75 m × 0.40 m` potato rows (`009`/`010` mega-clusters omitted).

| Variant | Source Mesh | Role | Dimensions (X × Y × Z m) | Source Tris | LOD0 | LOD1 | LOD2 | LOD3 | Wind `Col.B` |
|---|---|---|---|---:|---:|---:|---:|---:|---|
| `GZ_Potato_01` | `01-001` | Small young non-flowering | 0.22 × 0.28 × 0.30 | 10,648 | 816 | 354 | 210 | 80 | `0.00 – 1.00` |
| `GZ_Potato_02` | `01-002` | Compact upright non-flowering | 0.29 × 0.37 × 0.40 | 44,658 | 1,899 | 780 | 310 | 110 | `0.00 – 0.92` |
| `GZ_Potato_03` | `01-004` | Medium bushy non-flowering | 0.53 × 0.50 × 0.41 | 47,088 | 2,250 | 899 | 360 | 130 | `0.00 – 0.91` |
| `GZ_Potato_04` | `01-006` | Small young flowering | 0.38 × 0.38 × 0.34 | 9,542 | 882 | 286 | 166 | 84 | `0.00 – 0.89` |
| `GZ_Potato_05` | `01-007` | Medium bushy flowering | 0.63 × 0.53 × 0.46 | 60,238 | 2,499 | 980 | 390 | 144 | `0.00 – 0.90` |
| `GZ_Potato_06` | `01-008` | Full lush bushy flowering | 0.92 × 0.75 × 0.61 | 148,977 | 2,750 | 1,079 | 440 | 164 | `0.00 – 0.88` |

- **Geometry notes:**
  - Every variant uses **1 material slot (`GZ_Potato_Foliage`)** across all 4 LODs (**1 draw call per plant**).
  - Origin centered on the stem root crown at `(0, 0, 0)`, lowest stem vertices extended `-0.01 m` below `z = 0` for slope grounding (in addition to `GROUND_SINK_M = 0.02` in `GZ_PotatoFieldGeneratorEntity.c`).
  - Triangles only, no concave n-gons, no `RigidBody` collider (walkable / shoot-through crop foliage).
  - Leaflets and flower petals rebuilt cleanly from source UV parameterization (4-tri curved strips at LOD0, 2-tri quads at LOD1–LOD3); branching stems & flower pedicels decimated directly from source geometry so thin stalks and blossoms remain connected with zero floating flowers.
  - `LODFactors`: `3 3 3 2.5` (strictly decreasing `tris × factor` across LOD0→LOD3 for all 6 variants).

### Bamiyan Earth Ridge Mound Variants (`GZ_PotatoRidge_01..03`)

Modelled after real Bamiyan potato fields (reddish-brown/terracotta hand-hoed cloddy earth ridges ~0.58–0.64 m wide, ~0.20–0.22 m tall with deep irrigation furrows between rows):

| Variant | Length (m) | Width (m) | Crest Height (m) | Underground Skirt | LOD0 | LOD1 | LOD2 | Texel Density |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| `GZ_PotatoRidge_01` | 2.00 | 0.62 | 0.21 | -0.12 m | 224 | 96 | 40 | 1,638 px/m |
| `GZ_PotatoRidge_02` | 2.20 | 0.64 | 0.22 | -0.12 m | 224 | 96 | 40 | 1,638 px/m |
| `GZ_PotatoRidge_03` | 1.80 | 0.58 | 0.20 | -0.12 m | 224 | 96 | 40 | 1,638 px/m |

- **Seamless overlap & grounding:** Gradual `0.48 m` tapered underground ends (`-0.075 m`) and `-0.12 m` side skirts prevent floating or visible seams along wavy rows and sloped terrain when placed at `1.30 m` spacing (`0.50–0.90 m` buried overlap).
- **Material (`Data/GZ_PotatoRidge_Soil.emat`):** `MatPBRBasic` reusing existing CC0 Poly Haven `brown_mud_dry` textures already compiled in the addon (`{D02D1DEA9EC84D19}Prefabs/Structures/DirtWall_01/_Layers/DirtWallLayer_Broken_BCR.edds` + `{555BEDB340EC6B1E}..._NMO.edds`), tinted warm Bamiyan terracotta (`Color 0.68 0.43 0.34 1`) with base-game `ST_Mud_01_NMO.edds` micro-detail (`Tiling 4×4`). No `RigidBody` collider; `LODFactors: 4 3.5 3`.

---

## 3. Unified 2K PBR Atlas & Alpha-Preserving Mips

All 9 source material maps (`Leaves_01..04`, `Flowers`, `Stem_01`, `Calyx_01`, `Stamens`, `Stamens_02`) had UVs within `[0, 1]` and were packed into a single power-of-two grid `2048 × 2048` atlas (`512 × 1024` and `512 × 512` cells, `8 px` margin + 40-iter RGB/normal edge dilation):

- **`GZ_Potato_Foliage_BCR.tif`** (`TextureColorMap.conf`): sRGB photo-scanned albedo in `RGB`, leaf/petal/stem roughness in `A` (`0.60–0.84` with subtle vein variation).
- **`GZ_Potato_Foliage_NTC.tif`** (`TextureNType.conf`): DirectX normal (`RG`, green flipped `1 - Y`), translucency/thickness (`B`: `0.70–0.86` leaves/petals, `0.25` stems), micro-cavity AO (`A`).
- **`GZ_Potato_Foliage_A.dds`** (`DDSResourceClass`, `TextureOneChannel.conf`, `ContainsMips 1`, `GenerateMips 0`): 8-bit L8 opacity with custom per-cell coverage-preserving mip chain (matching `Docs/blender/poplars/p6_mips.py`):
  - Visible texel share stays locked at `0.623` (mip 0) → `0.625` (mip 4) → `0.627` (mip 6) → `0.656` (mip 8), preventing leaves from thinning/vanishing at distance.
- **Texel density:** `> 2,000 px/m` on stems and `> 5,000 px/m` on leaflets/flowers (well above the `1,024 px/m` minimum).

---

## 4. Enfusion Wind & Material Setup

- **Vertex colour attribute:** `Col` (float color, exported with `colors_type='LINEAR'`), `(1.0, 1.0, flutter_weight, 1.0)`.
  - `B = 0.0` at soil base (`z <= 0.018 m`), smoothly ramping with height, radial distance, and leaflet tip `v` up to `~0.90–1.00` at upper stems, outer leaves, and flower tips.
- **Shared Material:** `Prefabs/Vegetation/Vegetables/Potato/Data/GZ_Potato_Foliage.emat` inheriting `{43AE18CB72CB7084}Assets/Vegetation/_Data/crown_base.emat` (`MatPBRTreeCrown`):
  - `WindSmoothness 0.85`, `WindLocalBranchLength 0.03`, `WindObjectScale 0.12` (tuned for gentle `0.3–0.6 m` crop breeze flutter rather than tree sway).
  - `GeometryAO` & `EllipsoidAO` centered at `y = 0.22 m` (`Height 0.35 / 0.28 m`, `Width 0.35 / 0.32 m`).
  - `ThicknessScale 0.75`, `SSSIndirectionIntensity 0.85`, `SSSColor 0.52 0.56 0.36 1` for sunlit backlit leaves.

---

## 5. Staged Prefabs & Field Generator

Target addon paths (in `C:\Users\nomisum\Documents\Shashpul_potato_plants\addon_stage\`):
- `Prefabs/Vegetation/Vegetables/Potato/`:
  - `GZ_Potato_Foliage_{BCR.tif, NTC.tif, A.dds}` + `.edds.meta`
  - `Data/GZ_Potato_Foliage.emat` + `.emat.meta`
  - `Data/GZ_PotatoRidge_Soil.emat` + `.emat.meta`
  - `GZ_Potato_01..06.{fbx, xob.meta, et, et.meta}`
  - `GZ_PotatoRidge_01..03.{fbx, xob.meta, et, et.meta}`
- `Prefabs/WEGenerators/Vegetation/`:
  - `GZ_PotatoFieldGenerator.et` + `.et.meta` — pre-populated with all 6 `GZ_Potato_01..06.et` prefabs in `m_aPrefabs`, all 3 `GZ_PotatoRidge_01..03.et` prefabs in `m_aRidgePrefabs`, and defaults `m_fRowSpacing 0.75`, `m_fPlantSpacing 0.40`, `m_fDensity 0.9`, `m_fLineNoise 0.25`, `m_fRowAngle -1`, `m_fScaleMin 0.8`, `m_fScaleMax 1.2`.
- `Scripts/Game/Generators/GZ_PotatoFieldGeneratorEntity.c`:
  - Updated with `m_aRidgePrefabs` (total `[Attribute]` count = **10**, strictly `<= 10`; uses inherited `m_iSeed`). When populated, lays overlapping ridge segments continuously along each wavy row aligned to the curve tangent and terrain slope, and automatically raises plants onto the ridge crest (`~+0.18 m` minus `0.02 m` ground sink).

---

## 6. Visual Verification (All 5 Renders Inspected via `read_file`)

All renders were produced from the re-imported exported `.fbx` files in headless Blender 4.5 Cycles:
1. `C:\Users\nomisum\Documents\Shashpul_potato_plants\previews\01_lineup_overview.png` — All 6 variants (`GZ_Potato_01..06`, LOD0) grounded cleanly on soil.
2. `C:\Users\nomisum\Documents\Shashpul_potato_plants\previews\02_closeup_35cm.png` — First-person ~38 cm close-up confirming crisp photo-scanned leaf veins, normal relief, slender branching stems/flower pedicels, blossoms, zero black triangles, zero floating parts.
3. `C:\Users\nomisum\Documents\Shashpul_potato_plants\previews\03_lod_comparison.png` — `LOD0 | LOD1 | LOD2 | LOD3` side-by-side on `GZ_Potato_05` and `GZ_Potato_06`.
4. `C:\Users\nomisum\Documents\Shashpul_potato_plants\previews\04_potato_field_rows.png` — Simulated `0.75 m × 0.40 m` multi-row Afghan potato field with natural row wobble and mixed growth stages.
5. `C:\Users\nomisum\Documents\Shashpul_potato_plants\previews\05_wind_vertex_color.png` — `Col.B` wind weight debug visualization (`0.0` anchored blue at base → `1.0` tips).
6. `C:\Users\nomisum\Documents\Shashpul_potato_plants\previews\06_ridge_closeup.png` — First-person ~40 cm close-up of the reddish-brown cloddy earth ridge mound with potato bushes rooted into the crest.
7. `C:\Users\nomisum\Documents\Shashpul_potato_plants\previews\07_field_with_ridges.png` — Multi-row Bamiyan potato field with overlapping wavy earth ridges, irrigation furrows, and dense flowering potato bushes on the ridge crests.

*Note: Assets have been verified offline in Blender Cycles; they have **not** yet been installed or viewed inside Arma Reforger Workbench.*

---

## 7. How to Install (After User Approval)

1. Dry-run check:
   ```powershell
   py "C:\Users\nomisum\Documents\Shashpul_potato_plants\install_potato_plants.py" --dry-run
   ```
2. Install with Workbench running (enforces strict `tex + .edds.meta -> wait for .edds -> .emat -> .xob.meta -> .fbx -> .et` order):
   ```powershell
   py "C:\Users\nomisum\Documents\Shashpul_potato_plants\install_potato_plants.py"
   ```
   *(Or pass `--no-wait` if Workbench is currently closed, then open Workbench to import.)*
3. Check newest Workbench `console.log` for zero `Failed to load` / `Wrong GUID` entries.
4. Add `.gitignore` rules matching `GZ_Poplar` before committing derived `.xob`/`.edds`/`.emat`/`.et` files:
   ```gitignore
   # Purchased potato plants (3D Garden Plants, no resale of raw/source assets)
   Prefabs/Vegetation/Vegetables/Potato/**/*.fbx
   Prefabs/Vegetation/Vegetables/Potato/**/*.tif
   Prefabs/Vegetation/Vegetables/Potato/**/*.dds
   ```
5. `THIRD_PARTY_TEXTURES.md` has already been updated to reflect the unified `GZ_Potato_Foliage_{BCR,NTC,A}` atlas.

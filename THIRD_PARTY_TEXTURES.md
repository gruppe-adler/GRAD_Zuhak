# Texture Sources and Licenses

This document tracks the provenance and license of every texture set shipped in or referenced by **GRAD Zuhak** (`Shashpul`). Sets from external PBR libraries are re-packed into Enfusion's channel layout (`BCR` = sRGB base colour + roughness in alpha; `NMO` = DirectX normal X/Y + metalness + ambient occlusion) and are frequently colour-graded, tiled, or baked onto custom geometry in Blender.

Status as of **2026-12-26**.

---

## License Summary

| Source / Category | License | Attribution Required | Redistribution in Addon |
|---|---|---|---|
| **Poly Haven** (`https://polyhaven.com`) | [CC0 1.0 Universal (Public Domain)](https://polyhaven.com/license) | No | Yes (unrestricted) |
| **ambientCG** (`https://ambientcg.com`) | [CC0 1.0 Universal (Public Domain)](https://docs.ambientcg.com/license/) | No | Yes (unrestricted) |
| **In-house procedural, Cycles bakes & terrain masks** | Project license (All Rights Reserved by Gruppe Adler / authors until a repo license is chosen; underlying scans are CC0) | Internal | Yes |
| **In-house AI-generated textures (Google Gemini)** | [Google Generative AI Terms](https://policies.google.com/terms/generative-ai) (project-owned output) | No | Yes |
| **Meshy AI** (`https://www.meshy.ai`) | [Meshy Terms of Use](https://www.meshy.ai/terms-of-use): Paid tier = commercial ownership; Free tier = [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) | Yes if Free tier (`Gate` prototype) | Yes (verify tier / attribute if Free) |
| **Sketchfab models** (birds, section 9) | [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) | **Yes: author, title, link, licence and "modified"; also on the Workshop page** | Yes (with attribution) |
| **Bohemia Interactive (Base Game)** | [Bohemia Interactive Game Content Usage Rules / Arma Reforger Tools EULA](https://www.bohemia.net/community/game-content-usage-rules) (non-commercial, Arma ecosystem only) | Yes (BI credit) | Derived retextures in Arma Workshop addons only; base `.edds` referenced by GUID |

---

## 1. Poly Haven — CC0 1.0 Universal (Public Domain)

- **License URL:** https://creativecommons.org/publicdomain/zero/1.0/ (see also https://polyhaven.com/license)
- **Terms:** Dedicated to the public domain worldwide. May be copied, modified, channel-packed, baked, and redistributed for any purpose without attribution.

| Addon Path / Asset Group | Local Texture Stems | Poly Haven Asset ID |
|---|---|---|
| **Cliffs & Terrain Surfaces** (`Prefabs/Rocks/Cliffs/_Layers`, `Terrains/Common/Surfaces`) | `CliffLayer_RockPorous_{BCR,NMO,NHO,T_BCR,RAW_BCR,RAW_NMO,DETAIL_MASK}`, `CliffLayer_RockPorousCream_BCR` | `cracked_red_ground` |
| **Cliffs & Terrain Surfaces** (`Prefabs/Rocks/Cliffs/_Layers`) | `CliffLayer_SandstonePale_{BCR,NMO,RAW_BCR,RAW_NMO,DETAIL_MASK}`, `CliffLayer_SandstonePaleCream_BCR` | `worn_rock_natural_01` |
| **Cliffs & Terrain Surfaces** (`Prefabs/Rocks/Cliffs/_Layers`, `Terrains/Common/Surfaces`) | `CliffLayer_Sand_{BCR,NMO,NHO,T_BCR,RAW_BCR,RAW_NMO,DETAIL_MASK}`, `CliffLayer_SandCream_BCR` | `sandy_gravel_02` |
| **Terrain Surface** (`Terrains/Common/Surfaces/Data`) | `GZ_TanSandstoneDirt_{BCR,NHO}` (4K sandstone-tinted recolour; BCR.A = roughness; NHO = DirectX normal) | `dry_mud_field_001` |
| **Terrain Surface** (`Terrains/Common/Surfaces/Data`) | `GZ_TanSandstoneSand_{BCR,NHO}` (4 m tile, three scans mixed and recoloured; NHO.B = height, NHO.A = occlusion) | `dirt_floor`, `gravelly_sand`, `dry_mud_field_001` |
| **Terrain Surface** (`Terrains/Common/Surfaces/Data`) | `GZ_DrySteppe_{BCR,NHO}` (4 m tile, two scans mixed and recoloured; NHO.B = height, NHO.A = occlusion) | `withered_grass`, `rocky_trail_02` |
| **Terrain Surface** (`Terrains/Common/Surfaces/Data`) | `GZ_HillDirt_{BCR,NHO}` (4 m tile, two scans mixed, dusted and recoloured; NHO.B = height, NHO.A = occlusion) | `rocks_ground_08`, `rocks_ground_09` |
| **Terrain Surface** (`Terrains/Common/Surfaces/Data`) | `GZ_HillDirt_Middle_{BCR,NHO}` (57 m middle map, pieces of two aerial scans, recoloured) | `aerial_ground_rock`, `dirt_aerial_03` |
| **Terrain Surface** (`Terrains/Common/Surfaces/Data`) | `GZ_GravelDirt_{BCR,NHO}` (4 m tile, two scans mixed, dusted and recoloured; NHO.B = height, NHO.A = occlusion) | `gravel_ground_01`, `rocks_ground_09` |
| **Terrain Surface** (`Terrains/Common/Surfaces/Data`) | `GZ_GravelDirt_Middle_{BCR,NHO}` (57 m middle map, pieces of two aerial scans, recoloured) | `aerial_ground_rock`, `dirt_aerial_03` |
| **Terrain Surface** (`Terrains/Common/Surfaces/Data`) | `GZ_PackedEarth_{BCR,NHO}` (4 m tile, three scans mixed, dusted and recoloured; NHO.B = height, NHO.A = occlusion) | `baseball_playground`, `rocks_ground_08`, `dry_ground_01` |
| **Terrain Surface** (`Terrains/Common/Surfaces/Data`) | `GZ_LooseEarth_{BCR,NHO}` (4 m tile, two scans mixed, dusted and recoloured; NHO.B = height, NHO.A = occlusion) | `dry_mud_field_001`, `dry_ground_rocks` |
| **Cliffs** (`Prefabs/Rocks/Cliffs/_Layers`) | `CliffLayer_Scree_{BCR,NMO,RAW_BCR,RAW_NMO,DETAIL_MASK}`, `CliffLayer_ScreeCream_BCR`, `CliffLayer_ScreeWarm_BCR` | `red_laterite_soil_stones` |
| **Rock Debris** (`Prefabs/Rocks/Debris/_Layers`) | `RockLayer_Rock05_{BCR,NMO}`, `RockLayer_Rock05Cream_BCR` | `rock_05` |
| **`ZohakCastle_01`** (`Prefabs/Structures/ZohakCastle_01/_Layers`) | `ZohakLayer_Strata_{BCR,NMO}` | `cliff_side` |
| **`CitadelTower_01`** (`Prefabs/Structures/CitadelTower_01`, `_Layers`) | `CitadelTower_01_Bark_{BCR,NMO}` (beam sides), `CitadelTowerLayer_MudBrick_{BCR,NMO}` (mud brick) | `bark_willow_02`, `clay_block_wall` |
| **`FarewellGate_01`** (`Prefabs/Structures/FarewellGate_01/_Layers`) | `GateLayer_BrickTan_{BCR,NMO}`, `GateLayer_BrickWarm_{BCR,NMO}` | `red_brick` |
| **`FarewellGate_01`** (`Prefabs/Structures/FarewellGate_01/_Layers`) | `GateLayer_WoodYellow_{BCR,NMO}`, micro-surface detail in `GateLayer_MetalGalv_{BCR,NMO}` | `fine_grained_wood` |
| **`DirtWall_01`** (`Prefabs/Structures/DirtWall_01/_Layers`) | `DirtWallLayer_Mud_{BCR,NMO}` (recoloured), `DirtWallLayer_MudSoft_{BCR,NMO}` (same scan, strong cracks, pebbles and large light and dark areas toned down) | `clay_block_wall` |
| **`DirtWall_01`** (`Prefabs/Structures/DirtWall_01/_Layers`) | `DirtWallLayer_Broken_{BCR,NMO}` (recoloured, lower contrast) | `brown_mud_dry` |
| **`DirtWall_01`** (`Prefabs/Structures/DirtWall_01/_Layers`) | `DirtWallLayer_Plates_{BCR,NMO}` (recoloured) | `mud_cracked_dry_riverbed_002` |
| **`DirtWall_01`** (`Prefabs/Structures/DirtWall_01/_Layers`) | `DirtWallLayer_Straw_{BCR,NMO}` (recoloured) | `reed_roof_03` |
| **`DirtWall_01`** (`Prefabs/Structures/DirtWall_01/_Layers`) | `DirtWallLayer_Wood_{BCR,NMO}` (bleached and desaturated, gate timber) | `rough_wood` |
| **`DirtWall_01`** (`Prefabs/Structures/DirtWall_01/_Layers`) | `DirtWallLayer_WoodEnd_{BCR,NMO}` (sawn ends of the gate lintel, two cells; the rims blend into `DirtWallLayer_Wood`) | `TreeEnd004`, `TreeEnd005` (ambientCG, CC0) |
| **`ClayCompounds`** (`Prefabs/Structures/ClayCompounds/Data`) | `ClayCompound_WoodEnd_{BCR,NMO}` (open ends of the roof and wall poles, `1024x1024`, four cells; the rims blend into `DirtWallLayer_Wood`) | `TreeEnd003`, `TreeEnd004`, `TreeEnd005` (ambientCG, CC0) |
| **`ClayCompounds`**, **`TerraceHouses`** (`Prefabs/Structures/ClayCompounds/Data`) | `ClayLayer_Reed_{BCR,NMO}` (ceiling mats of split reed), `ClayLayer_Rush_{BCR,NMO}` (plaited mats), `ClayLayer_Stems_{BCR,NMO}` (loose stems in worn spots), `ClayLayer_SmoothWood_{BCR,NMO}` (weathered poles, brightened); broad light and dark patches evened out | `Wicker013` (ambientCG, CC0); `tatami_mat_borderless`, `thatch_roof_angled`, `fine_grained_wood` (Poly Haven, CC0) |
| **`DirtWall_01`** (plaster walls, discarded 2026-12-15 and not in the addon; source kept in `staging/dirt_walls/discarded_plaster`) | `DirtWallLayer_Plaster_{BCR,NMO}` (4K, recoloured to a warm clay plaster) | `beige_wall_001` |
| **`Mosque_01` v5** (`Prefabs/Structures/Mosque_01/_Layers`) | `MosqueV5Layer_Plaster_{BCR,NMO}`, `MosqueV5Layer_Dome_{BCR,NMO}` | `beige_wall_001` |
| **`Mosque_01` v5** (`Prefabs/Structures/Mosque_01/_Layers`) | `MosqueV5Layer_Band_{BCR,NMO}`, `MosqueV5Layer_Rib_{BCR,NMO}` | `beige_wall_002` |
| **`Mosque_01` v5** (`Prefabs/Structures/Mosque_01/_Layers`) | `MosqueV5Layer_Joint_{BCR,NMO}`, `MosqueV5Layer_Trim_{BCR,NMO}` | `white_stucco` |
| **`Mosque_01` v5** (`Prefabs/Structures/Mosque_01/_Layers`) | `MosqueV5Layer_PlasterOld_{BCR,NMO}` | `worn_plaster_wall` |
| **`Mosque_01` v5** (`Prefabs/Structures/Mosque_01/_Layers`) | `MosqueV5Layer_Concrete_{BCR,NMO}`, `MosqueV5Layer_ConcreteDark_BCR` (`ConcreteDark_NMO` deduplicated into `Concrete_NMO` 2026-12-25) | `concrete_floor_worn_02` |
| **Cave & Tunnel Kit** (`Assets/Tunnels/Cave/Textures`, see `LICENSE.txt` there) | `Cave_Flowstone_{BCR,NMO}` | `marble_rock_02` |
| **Cave & Tunnel Kit** (`Assets/Tunnels/Cave/Textures`) | `Cave_Wall_{BCR,NMO}` | `rock_face_03` |
| **Cave & Tunnel Kit** (`Assets/Tunnels/Cave/Textures`) | `Cave_WallDark_{BCR,NMO}` | `dark_rock_02` |
| **Cave & Tunnel Kit** (`Assets/Tunnels/Cave/Textures`) | `Cave_Floor_{BCR,NMO}` | `dry_riverbed_rock` |
| **Cave & Tunnel Kit** (`Assets/Tunnels/Cave/Textures`) | `Cave_Riverbed_{BCR,NMO}` | `river_small_rocks` |
| **Cave & Tunnel Kit** (`Assets/Tunnels/Cave/Textures`) | `Cave_Limestone_{BCR,NMO}` (removed 2026-12-25, unused) | `marble_rock_03` |
| **Cave & Tunnel Kit** (`Assets/Tunnels/Cave/Textures`) | `Cave_Dripstone_{BCR,NMO}` | `marble_cliff_05` |
| **Cave & Tunnel Kit** (`Assets/Tunnels/Cave/Textures`) | `Cave_Mud_{BCR,NMO}` | `brown_mud_02` |
| **Swallow nests** (`Assets/Animals/Birds/Nests`) | `GZ_SwallowNest_{A,B}_{BCR,NMO}` (baked from our own model; colours from our `Cave_Mud` and `HouseLayer_ClayPlaster`) | `brown_mud_02`, `clay_plaster` |
| **Bone of the bearded vulture** (`Assets/Animals/Birds/Bone`) | `GZ_Bone_Sheep_{BCR,NMO}` (baked from our own model; colour from our `Cave_Chalk`, tinted) | `rock_boulder_dry` |
| **Cave & Tunnel Kit** (`Assets/Tunnels/Cave/Textures`) | `Cave_Chalk_{BCR,NMO}` | `rock_boulder_dry` |
| **Cave & Tunnel Kit** (`Assets/Tunnels/Cave/Textures`) | `Cave_Sediment_{BCR,NMO}` | `brown_mud_03` |
| **Cave & Tunnel Kit** (`Assets/Tunnels/Cave/Textures`) | `Cave_Gravel_{BCR,NMO}` (removed from the addon 2026-12-20, unused; copy in `shashpul_scratch\removed_old_caves2`) | `low_tide_rocks` |
| **Cave & Tunnel Kit** (`Assets/Tunnels/Cave/Textures`) | `Cave_Sandstone_{BCR,NMO}` | `sandstone_cracks` |
| **Bamiyan Props** (`Assets/Props/Bamiyan/Textures`, see `LICENSE.txt` there) | `Bamiyan_CorrugatedRust_{BCR,NMO}` | `corrugated_iron_02` |
| **Bamiyan Props** (`Assets/Props/Bamiyan/Textures`) | `Bamiyan_RustMetal_{BCR,NMO}` | `green_metal_rust` |
| **Bamiyan Props** (`Assets/Props/Bamiyan/Textures`) | `Bamiyan_PoplarBark_{BCR,NMO}` | `bark_willow` |
| **Bamiyan Props** (`Assets/Props/Bamiyan/Textures`) | `Bamiyan_ClayPlaster_{BCR,NMO}` | `clay_plaster` |
| **Bamiyan Props** (`Assets/Props/Bamiyan/Textures`) | `Bamiyan_RugFabric_{BCR,NMO}` | `fabric_pattern_07` |
| **Bamiyan Props** (`Assets/Props/Bamiyan/Textures`) | `Bamiyan_WhitePlaster_{BCR,NMO}` | `damaged_plaster` |
| **Bamiyan Props** (`Assets/Props/Bamiyan/Textures`) | `Bamiyan_ReedThatch_{BCR,NMO}` | `reed_roof_03` |
| **Bamiyan Props** (`Assets/Props/Bamiyan/Textures`) | `Bamiyan_Burlap_{BCR,NMO}` | `hessian_230` |
| **Fuel station canopies** (`Assets/Props/Bamiyan/Textures`) | `Bamiyan_TarpLayer_Synthetic_{BCR,NMO}` (colour removed, dyed in the materials) | `terlenka` |
| **Fuel station canopies** (`Assets/Props/Bamiyan/Textures`) | `Bamiyan_TarpLayer_Canvas_{BCR,NMO}` (colour removed, dyed in the materials) | `rough_linen` |
| **Bamiyan Props** (`Assets/Props/Bamiyan/Textures`) | `Bamiyan_WeatheredPlanks_{BCR,NMO}` | `wood_planks_dirt` |
| **Bamiyan Props** (`Assets/Props/Bamiyan/Textures`) | `Bamiyan_RustCoarse_{BCR,NMO}` | `rust_coarse_01` |
| **Bamiyan Props** (`Assets/Props/Bamiyan/Textures`) | `Bamiyan_Rubber_{BCR,NMO}` | `rubber_tiles` |
| **Bamiyan Props** (`Assets/Props/Bamiyan/Textures`) | `Bamiyan_AshGround_{BCR,NMO}` | `asphalt_04` |
| **Bamiyan Props** (`Assets/Props/Bamiyan/Textures`) | `Bamiyan_ClayPlasterPale_BCR` (recoloured to pale loess; uses `Bamiyan_ClayPlaster_NMO`) | `clay_plaster` |
| **Bamiyan food props** (`Assets/Props/Bamiyan/Textures/Baked`) | `Bamiyan_Food_*_{BCR,NMO}` (baked from high-poly models in `Docs/blender/props/food_v2`) | textures `macro_flour`, `rough_linen`, `gingham_check`, `metal_plate_02`, `rusty_metal_04`, `brown_mud_dry`, `burned_ground_01`, `clay_plaster`, `leather_white`, `brown_leather`, `wood_table_worn`; models `food_pomegranate_01`, `wooden_bowl_01`, `tea_set_01` (teapot), `brass_pan_01` (trays) |
| **Old Castle (`Castle3`)** (`Assets/Structures/Castle3/Textures`) | `red_dirt_mud_01_diff_4k`, `red_dirt_mud_01_N` | `red_dirt_mud_01` |
| **Wells** (`Assets/Props/Bamiyan/Wells`) | `WellLayer_FieldStone_{BCR,NMO}` (`4096x4096`, tinted in the materials; its height map also shapes the stones of the mesh) | `old_stone_wall` |
| **Wells** (`Assets/Props/Bamiyan/Wells`) | `WellLayer_Rope_{BCR,NMO}` (`1024x2048`, fibres of the scan laid along three strands; the relief of the strands is computed) | `thatch_roof_angled` |
| **`AfghanHouses`**, **`ClayCompounds`**, **`TerraceHouses`** (`Prefabs/Structures/AfghanHouses/_Layers`) | `HouseLayer_ClayPlaster_{BCR,NMO}` (recoloured; the relief also carries `reed_roof_03`) ¹ | `clay_plaster` |
| **`TerrainCoreHouses`** (`Prefabs/Structures/AfghanHouses/_Layers`) | `HouseLayer_MudCourses_{BCR,NMO}` (recoloured) | `slumped_mortar_brick` |
| **`TerrainCoreHouses`** (`Prefabs/Structures/AfghanHouses/_Layers`) | `HouseLayer_ClayEven_{BCR,NMO}`, `HouseLayer_ClayCracked_NMO` (4 m tiles pieced together from our own `HouseLayer_ClayPlaster`, `CliffLayer_Sand` and `DirtWallLayer_Plates`) | `clay_plaster`, `reed_roof_03`, `sandy_gravel_02`, `mud_cracked_dry_riverbed_002` |
| **`TerrainCoreHouses`** (`Prefabs/Structures/AfghanHouses/_Layers`) | `HouseLayer_PlasterWorn_{BCR,NMO}`, `HouseLayer_PlasterPale_BCR` (4 m tile mixed from our own `HouseLayer_ClayPlaster` and `MosqueV5Layer_Concrete`) | `clay_plaster`, `reed_roof_03`, `concrete_floor_worn_02` |
| **`TerrainCoreHouses`** (`Prefabs/Structures/AfghanHouses/_Layers`) | `HouseLayer_ConcreteWorn_{BCR,NMO}` (4 m tile mixed from our own `MosqueV5Layer_Concrete`) | `concrete_floor_worn_02` |
| **`TerrainCoreHouses`** (`Prefabs/Structures/AfghanHouses/_Layers`) | `HouseLayer_FiredBrickPale_{BCR,NMO}` (recoloured, brick colours evened out) | `brown_brick_02` |
| **`AfghanHouses`**, **`ClayCompounds`**, **`TerraceHouses`** (`Prefabs/Structures/AfghanHouses/_Layers`) | `HouseLayer_CrackedPlaster_{BCR,NMO}` (colour of the first set, relief mainly of the second) ¹ | `worn_plaster_wall`, `cracked_red_ground` |
| **`AfghanHouses`**, **`ClayCompounds`**, **`TerraceHouses`** (`Prefabs/Structures/AfghanHouses/_Layers`) | `HouseLayer_ForgedIron_{BCR,NMO}` ¹ | `green_metal_rust` |
| **`AfghanHouses`**, **`ClayCompounds`**, **`TerraceHouses`** (`Prefabs/Structures/AfghanHouses/_Layers`) | `HouseLayer_MudBrick_{BCR,NMO}` ¹ | `clay_block_wall` |
| **`AfghanHouses`**, **`ClayCompounds`**, **`TerraceHouses`** (`Prefabs/Structures/AfghanHouses/_Layers`) | `HouseLayer_PoplarBark_{BCR,NMO}` ¹ | `bark_willow_02` |
| **`AfghanHouses`**, **`ClayCompounds`**, **`TerraceHouses`** (`Prefabs/Structures/AfghanHouses/_Layers`) | `HouseLayer_ReedCeiling_{BCR,NMO}` ¹ | `reed_roof_03` |
| **`AfghanHouses`**, **`ClayCompounds`**, **`TerraceHouses`** (`Prefabs/Structures/AfghanHouses/_Layers`) | `HouseLayer_WeatheredPlanks_{BCR,NMO}` ¹ | `wood_planks_dirt` |
| **Tunnel support kit** (`Assets/Tunnels/TT/Support/Textures`) | `TT_Sup_Timber_{BCR,NMO}`, `TT_Sup_Wall_{BCR,NMO}`, `TT_Sup_Rubble_{BCR,NMO}`, `TT_Sup_Stone_{BCR,NMO}` (packed by `Docs/blender/tunnel_support/ts_textures.py`) | `rough_wood`, `brown_mud_dry`, `rocks_ground_08`, `rocky_trail` |

¹ The source was not written down when these layers were made. It was found on 2026-12-25 by comparing each relief map with the documented sets of this addon.

---

## 2. ambientCG — CC0 1.0 Universal (Public Domain)

- **License URL:** https://creativecommons.org/publicdomain/zero/1.0/ (see also https://docs.ambientcg.com/license/)
- **Terms:** Dedicated to the public domain worldwide. No attribution required.

| Addon Path / Asset Group | Local Texture Stems | ambientCG Asset ID |
|---|---|---|
| **`CitadelTower_01`** (`Prefabs/Structures/CitadelTower_01`) | `CitadelTower_01_WoodEnd_{BCR,NMO}` (sawn timber beam ends) | `TreeEnd002` |
| **Old Castle (`Castle3`)** (`Assets/Structures/Castle3/Textures`) | `Bricks083_1K-JPG_Color_BCR`, `Bricks083_1K-JPG_NormalDX` | `Bricks083` |
| **Tunnel rooms, window tarps** (`Assets/Tunnels/Rooms/Props/Textures`, planned: written by `Docs/blender/rooms_new/rn_install.py`, not installed yet) | `RoomProp_Plastic_{BCR,NMO}` (blue/grey tarp plastic; Color, Roughness and NormalDX of the 2K-JPG set re-packed to BCR / NMO, tinted in the emats) | `Plastic010` |
| **Tunnel rooms, front screen films** (`Assets/Tunnels/Rooms/Props/Textures`, planned: written by `Docs/blender/rooms_new/rn_install.py`, not installed yet) | `RoomProp_Plastic{Blue,Grey,Clear}_BCR` (Plastic010 colour and roughness with the film colour baked in; dust laid on from the Color and Opacity maps of the overlay set, dusty spots matt; packed by `rn_pack_plastic.py`) | `Plastic010` + `SurfaceImperfections017` |
| **Tunnel rooms, front screen films** (`Assets/Tunnels/Rooms/Props/Textures`) | `RoomProp_PlasticFilm_A` (opacity of the film: dust from the overlay set; packed by `rn_pack_plastic.py`) | `SurfaceImperfections017` |

---

## 3. Meshy AI — Meshy Terms of Use (Paid Commercial Ownership / Free Tier CC BY 4.0)

- **License URL:** https://www.meshy.ai/terms-of-use
- **Terms:** Assets generated under a paid Meshy subscription belong to the creator for commercial and non-commercial use; assets generated under the Meshy Free tier are licensed under [Creative Commons Attribution 4.0 International (CC BY 4.0)](https://creativecommons.org/licenses/by/4.0/) and require attribution to **Meshy** (`https://www.meshy.ai`).

| Addon Path / Asset Group | Local Texture Stems | Notes |
|---|---|---|
| **Legacy Gate Prototype** (`Assets/Structures/Gate`) | `gate_BC`, `gate_MAC`, `gate_N` | UV-baked texture atlas exported directly from Meshy AI alongside `gate_collider_manual.fbx` (superseded by `Prefabs/Structures/FarewellGate_01`). |
| **Red Rock cliffs** (`Prefabs/Rocks/Cliffs/Cliff_RedRockCliff01` to `05`) | `Cliff_RedRockCliff0{1..5}_MCR` | Baked from Meshy AI cliff models of December 2026 (`Docs/blender/cliffs/integrate_meshy_cliffs.py`). The subscription tier is not recorded: **to be confirmed**; under the Free tier these need attribution. |

---

## 4. In-House Creations, Blender Bakes & AI-Generated Artwork

All files below were authored or baked in-house for this project (All Rights Reserved by Gruppe Adler / authors until a repository license is chosen; any underlying PBR scans used in composite bakes are the CC0 Poly Haven scans listed in Section 1).

| Addon Path | Local Texture Stems | Origin & License Notes |
|---|---|---|
| `Assets/Props/Bamiyan/Textures/Baked` | `Bamiyan_Cairn_Marker_{BCR,NMO}`, `Bamiyan_CookingPot_StoneFire_{BCR,NMO}`, `Bamiyan_Field_WaterTrough_Stone_{BCR,NMO}`, `Bamiyan_Field_WovenBaskets_{BCR,NMO}`, `Bamiyan_Food_Kebab_Skewers_Grill_EM` (glow mask; the other food maps are in section 1), `Bamiyan_Kiln_Lime_Dome_{BCR,NMO}`, `Bamiyan_Kiln_Pottery_Beehive_{BCR,NMO}`, `Bamiyan_Tandoor_Oven_{NMO,MASK,DIRT}` (masks only, no photo texture), `Bamiyan_Ziyarat_{BCR,NMO}` | Baked in Blender 4.5 Cycles (`Docs/blender/props/`) from in-house sculpted high-poly meshes, procedural Cycles shaders, and the CC0 Poly Haven scans in `Assets/Props/Bamiyan/Textures` and `Assets/Tunnels/Cave/Textures` (`Cave_Sandstone`). |
| `Assets/Props/Bamiyan/Textures` | `Bamiyan_Dirt_{BCR,NMO}` | Procedurally generated in-house in Blender 4.5 as a seamless 2K loess-dust heightfield + DirectX normal map (predates rule 2 in [AGENTS.md](AGENTS.md); used only as subtle secondary dust blend in baked props). |
| `Assets/Tunnels/Cave`, `Assets/Structures/Castle3/{Data,Textures}`, `Prefabs/Rocks/{Cliffs,Debris,StairStones}`, `Prefabs/Structures/{CitadelTower_01,ClayCompounds,DirtWall_01,FarewellGate_01,Mosque_01,TerraceHouses,ZohakCastle_01}`, `Assets/Props/Bamiyan/Wells`, `Prefabs/Structures/Irrigation/River/Data`, `Prefabs/Structures/Irrigation/ConcreteCanal/Data` | All `*_MASK`, `*_DirtMASK`, `*_DIRT`, per-asset global `*_NMO`, `*_AO`, `*_Dirt_BCR`, `*_Flat_VFX`, `clay_multimat_MASK*`, `GZ_StairStones_NMO`, `GateLayer_DarkInterior_{BCR,NMO}` | Geometry masks, ambient occlusion, cavity, and surface-normal maps baked directly from our own 3D models in Blender (`Docs/blender/`). |
| `Assets/Structures/TerrainCoreHouses/Data` | `TCH_*_{VFX,MCR,NMO}` | Weathering and relief maps drawn in `Docs/blender/atc_houses/` from the shape of the ArmaTerrainCore houses, broken up with the pattern of our own `DirtWallLayer_Broken` and `MosqueV5Layer_Concrete` scans. The houses' masks, tiles and far pictures stay in ArmaTerrainCore (Arma Public License) and are referenced by GUID only. |
| `Assets/Tunnels/Cave/Islands` | `TT_Island_I{1,2,3}_A` | Opacity of the island rims, generated from our own meshes. |
| `Docs/blender/coalmine/staging/textures` (not in the game) | `CoalMine_*_MCR`, `Mine_Cage_01_MCR` | Mask bakes of our own meshes for the discarded coal mine. |
| `Prefabs/Structures/FarewellGate_01` | `FarewellGate_01_Plaques_{BCR,NMO}` | 4K relief and calligraphy atlas rendered and composited in Blender (`Docs/blender/farewell_gate/make_textures.py`) over CC0 Poly Haven scans (`cracked_red_ground`, `beige_wall_001`) plus `MosqueLayer_Marble_BCR` (see Section 6) and the surface of `MosqueV5Layer_Joint_NMO`. The heights of the monk and eagle relief were estimated from our reference picture with Depth-Anything-V2-Small (Apache 2.0; `adler_depth.py`, result `adler_height.npz`). Persian and English text was drafted with Gemini. |
| `Assets/Structures/Castle3/Textures`, `worlds/raw_textures`, `Prefabs/Rocks/StairStones/Earth/Data` | `lehm_albedo`, `lehm_normal`, `lehm3_albedo`, `lehm3_normal`, `lehm3_{normal_nml,roughness,AO,depth}` (`worlds/raw_textures/lehm3_albedo_co` deduplicated into `Castle3/Textures/lehm3_albedo` 2026-12-25), `GZ_StairEarth_Ground_{BCR,NMO}` | Clay PBR textures generated in-house with Google Gemini (`GZ_StairEarth_Ground_*` is graded from `lehm3` and unused in the final `MatTerrainObject` blend). |
| `Assets/Tunnels/Rooms` (planned, not installed yet) | `TT_Room_Alcove_{NMO,MASK,DIRT}`, `TT_Room_CliffDwelling_{NMO,MASK,DIRT}` | Baked in-house in Blender from the room meshes by `Docs/blender/rooms_new/rn_build.py` (normal map from a high mesh, ambient occlusion, layer mask, soot mask). They carry no photo texture; the rock layers they mask are the existing cliff layers in `Prefabs/Rocks/Cliffs/_Layers`. |
| `Assets/Tunnels/TT/Data` (rooms rework pilot, installed 2026-12-22) | `TT_Room_Kitchen_{NMO,MASK}` | Baked in-house in Blender 4.5 from the room's own mesh by `Docs/blender/rooms_rework/rw_room.py` (global normal + cavity AO from a displaced high mesh; layer mask fresh earth / floor grit / soot). No photo texture of their own; the layers they mask are existing addon textures: `TT_Sup_Wall_{BCR,NMO}` (the tunnel earth, provenance row still missing, pre-existing gap), `CliffLayer_StoneTan_{BCR,NMO}`, `CliffLayer_Sand_{BCR,NMO}`. |
| `Assets/Props/Commercial/SignPub_01/Data`, `Assets/ME_Sign/Billboard` | `shashpul_pubsigns`, `GZ_billboard` | Chalkboard menu sign and AfghanConnect billboard artwork generated in-house with Google Gemini. |
| `Assets/Clutter/Rocks/Data` | `c_stones_sharp_small_01_red_{BCR,NMO}` | Red stone clutter PBR textures generated in-house. |
| `.`, `worlds`, `worlds/Terrain/{.Data,.EditorData}` | `thumbnail`, `bamiyanhighway`, `gradzuhak`, `Terrain_*_{layer,normal,supertexture}` | In-house world overview maps, addon thumbnail, and Enfusion Workbench-baked terrain tile maps. |

---

## 5. Bohemia Interactive Base Game & Addon Dependencies — Arma Reforger Tools EULA

- **License URL:** https://www.bohemia.net/community/game-content-usage-rules
- **Terms:** Permitted exclusively for non-commercial content within the Arma Reforger ecosystem (Arma Reforger Workshop). May not be extracted or redistributed for standalone or non-Arma projects.

| Where Used | Files / References | Source |
|---|---|---|
| `Assets/Structures/Walls/Stone/Data` | `StoneWall_01_MLOD_sand_BCR`, `StoneWall_02_MLOD_sand_BCR` | Neutral sand-tinted distant-LOD (`MLOD`) retextures created for vanilla Bohemia Interactive `StoneWall_01` and `StoneWall_02` wall prefabs. |
| `Assets/Animals/Birds/Models`, `Assets/Animals/Birds/Data` | `GZ_Bird_{Vulture,BeardedVulture,Eagle,Kestrel,KestrelMale,Crow,Magpie,Chough,Dove,Sparrow,Roller,Chukar,Swallow}` flying models and `GZ_Bird_<name>_Body_{BCR,NMO}` | Three pictures per bird (from above, from below, from the side) generated with **Google Gemini (Nano Banana)** by the project (2026-12-28); mesh built from their outlines and the pictures projected onto it with `Docs/birds/generator/photo`, on the skeletons of the game's gull and pigeon. |
| `Assets/Animals/Birds/Models`, `Assets/Animals/Birds/Data` | `GZ_Bird_{Vulture,Eagle,BeardedVulture,Chukar,Dove,Sparrow,Roller,Swallow,Kestrel,KestrelMale}_Sit` models and `GZ_Bird_<name>_Sit_Body_{BCR,NMO}` | Three pictures per bird (side, front, above) generated with **Google Gemini (Nano Banana)** by the project (2026-12-28); mesh and textures built from them with `Docs/birds/generator/photo/stand.py`. |
| `Assets/Animals/Birds/Models`, `Assets/Animals/Birds/Data` | `GZ_Bird_<name>_Land` models of all kinds and `GZ_Bird_{Vulture,Eagle,BeardedVulture,Chukar,Dove,Sparrow,Roller,Swallow,Kestrel,KestrelMale}_Land_Body_{BCR,NMO}` | Put together from the two models above; the flanks from ten pictures of the standing birds with raised wings, generated with **Google Gemini (Nano Banana)** by the project (2026-12-29) (`Docs/birds/generator/raptors/land.py`, `stand_land.py`). Crow, magpie and chough use the sitting models of section 9. |
| `Assets/Animals/Birds/Droppings` | `GZ_Dropping_{White,Mixed,Streak}_{BCR,NMO,A}` | Cut from three pictures supplied by the project, made with an image generator (2026-12-28); opacity, roughness, normal and AO derived from the same pictures (`Docs/birds/generator/cut_droppings.py`). The falling drop is the game's `Water_Drop.xob`, referenced by GUID. |
| `Assets/Animals/Birds/Feathers` | `GZ_Feather_<name>_{BCR,A}`, `GZ_Feather_Down_BCA` | 15 pictures (three feathers per bird, one of down flakes) generated with Google Gemini (Nano Banana) for this project, supplied by the project 2026-12-29. Cut out and cleaned by `Docs/birds/generator/feathers/tex.py`. |
| `Assets/Animals/Bats` | `GZ_Bat_{Myotis,Horseshoe,Freetailed}_{BCR,NMO}` and the models `GZ_Bats_*` | Six pictures (each bat hanging, and from above) generated with **Google Gemini (Nano Banana)**, supplied by the project 2026-12-29. Shape: our own low-poly meshes, modelled after three reference models that **Meshy AI** (Pro plan, 2026-12-29) made from the hanging pictures; the Meshy meshes are not in the repository. Colour from the pictures; undersides and parts of the wings that no picture shows from the Meshy texture, matched in colour. Normal and AO from the reference shape and the pictures, roughness from the pictures. |
| `Assets/Animals/Bats` | `GZ_BatFly_{Myotis,Horseshoe,Freetailed}_{BCR,NMO}` and the models `GZ_Bat_*_Fly`, `GZ_Bats_*_Leave` | Six pictures (each bat with open wings from above and from below) generated with **Google Gemini (Nano Banana)**, supplied by the project 2026-12-29. Changed here: cut out, both sides brought onto one outline, darkened to the tone of the hanging bats; normal, AO and roughness derived from the pictures. Meshes are our own. |
| `Assets/Animals/Bats/Bits` | `GZ_BatGore_{Myotis,Horseshoe,Freetailed}_{BCR,NMO}` and the models `GZ_BatBit_*` | Three pictures (pieces of each bat laid out on grey) generated with **Google Gemini (Nano Banana)**, supplied by the project 2026-12-29. Shape: our own low-poly meshes cut along the outlines in the pictures. |
| `Assets/Props/Bamiyan/Data`, `Terrains/Common/Surfaces`, `Prefabs/**` | Base-game `.edds` / `.emat` GUID references (e.g. `Assets/_SharedData/Foliage/Hay_01_*`, `Hay_02_*`, `Assets/_SharedData/Dirt/ST_*`, `Terrains/Common/Surfaces/Data/Crop_Field_*`) | Referenced by GUID from the Arma Reforger base game (`58D0FB3206B6F859`); no base-game texture binaries are copied into this repository. |
| `worlds/gradzuhak_Layers`, `Terrains/Common` | External Workshop addon GUID references listed in `addon.gproj` (`60B524F7A5AE96A8`, `61F0D506562D9BC9`, `61F2B96F0D3F27D4`; Takistan `615EEBD9BDFEEE9B` removed 2026-12-25) | Referenced by GUID only, not redistributed here. |

---

## Purchased: 3DShaker "Poplar 6 - Populus nigra" (Superhive)

| Addon Path | Local Texture Stems | License Notes |
|---|---|---|
| `Prefabs/Vegetation/Tree/GZ_Poplar` | `GZ_Poplar_Bark_{BCR,NMO}`, `GZ_Poplar_Crown_{BCR,NTC,A}`, `GZ_Poplar_Impostor_{BCR,NTC,A}` | Bark repacked, leaf sprays and distant views rendered from the purchased model (`Docs/blender/poplars/`). Vendor licence: no resale of the model or its textures (textures by Magomed). The game FBX is derived from the model and is not committed (`.gitignore`); the model itself is not in the repository. |

---

## Purchased: 3D Garden Plants "Solanum tuberosum 01" (Potato Plants)

| Addon Path | Local Texture Stems | License Notes |
|---|---|---|
| `Prefabs/Vegetation/Vegetables/Potato` | `GZ_Potato_Foliage_{BCR,NTC,A}` *(unified 2K atlas: leaves, flowers, calyx, stamens, stems; `GZ_Potato_01..06`)* | **3D Garden Plants User License Agreement** (non-exclusive, non-transferable, perpetual; No AI training). Permits compiled/packaged interactive game use where end-users cannot access raw 3D meshes or source textures. Raw source `.blend`, `.fbx`, and source textures are not in the repository (`.gitignore` excludes `Prefabs/Vegetation/Vegetables/Potato/**/*.{fbx,tif,dds}`); only compiled `.xob`/`.edds` game assets are committed. |

---

## 6. Unknown Upstream Scan IDs (To Be Filled In)

The following pre-existing sets were imported into the repository before source tracking was added, so their exact upstream scan slugs are not recorded in the repository or conversation logs:

| Addon Path | Local Texture Stems | Notes |
|---|---|---|
| `Prefabs/Structures/Mosque_01/_Layers` | `MosqueLayer_Marble_BCR` | Shared 2K marble PBR layer retained for `FarewellGate_01_Plinth` and `FarewellGate_01_Plaques`. |
| `Prefabs/Rocks/Cliffs/_Layers` | `CliffLayer_StoneTan_{BCR,NMO}`, `CliffLayer_StoneDark_{BCR,NMO}` | 4K stone layers used on `CitadelTower_01` base and `GZ_StairStone_*`, imported prior to `Prefabs/Rocks/Cliffs/_Layers/layers.json`. `DirtWallLayer_Stone_BCR` (`Prefabs/Structures/DirtWall_01/_Layers`) is a recolour of `CliffLayer_StoneDark_BCR`, and the dirt walls use `CliffLayer_StoneDark_NMO` by GUID. |
| `Assets/Structures/Irrigation/Graben/Data` | `Graben_Lehm_{BCR,NMO}` | Repacked by `Docs/blender/graben_export.py` from external `GRABEN_Lehm_{diff,rough,nor_dx,ao}_2k.jpg` files (Poly Haven filename convention, likely CC0, exact slug unrecorded). |
| `Prefabs/Structures/Infrastructure/Power/Powerlines/GZ_Connector` | `metal_bc`, `metal_n`, `porcelain_bc`, `porcelain_n` | Imported alongside `old_electrical_connector2.fbx` (`WroughtIron.emat` uses `metal_bc`/`metal_n`; `porcelain_*` is unused by `Porcelain.emat`). |
| `Prefabs/Rocks/Cliffs/_Layers` | `CliffLayer_CliffBlocks_{BCR,NMO}`, `CliffLayer_CliffBlocksCream_BCR` | Poly Haven `rock_face_03` (CC0), added 2026-12-09/10 with the Meshy cliffs. |
| `Prefabs/Structures/AfghanHouses/_Layers` | `HouseLayer_RubbleStone_{BCR,NMO}` | Same scan as `CliffLayer_StoneDark` above, source unknown for both. |
| `Particles/_Materials/Fluid` | `T_GZ_Water_Wake_8x8_BCA` | Not a scan: own water simulation baked by `Docs/particles/wake_sheet.py` (2026-12-27), foam lace taken from the game's own `Foam_01_MASK` and `foam_ca` textures (Bohemia Interactive). |
| `Particles/_Materials/Fluid` | `T_RiverCurrent_FoamRipples_8x8_{2048,4096}_BCR` | Foam flipbook added 2026-12-06, origin not recorded. |
| `Assets/Props/Bamiyan/Textures/Baked` | `Bamiyan_Tandoor_Oven_BCR` | Colour bake of the first oven, no longer used by any material. |
| `Assets/Tunnels/Cave/Textures` | `TT_NuttyPutty_Diagram` | Crop of a published illustration of the 2009 Nutty Putty accident, author and licence unknown. **Not cleared**: replace with an own drawing or get permission. |

---

## 7. Audio (not textures, recorded here until there is an audio record)

| Addon Path | Files | Source / License |
|---|---|---|
| `Sounds/Tunnels/Collapse/Samples` | `GZ_Tunnel_Collapse_Rumble_01..04.wav` (used by `GZ_Tunnel_Collapse.acp`) | **ElevenLabs** (AI sound effects generator; user 2026-12-22). Generated and supplied by the user on 2026-12-22 as downloads named `exploding_rumble,_sh_#3-1797956819114.wav` (01), `#4-1797956855031` (02), `#3-1797956855029` (03), `#2-1797956855028` (04); Changed here: stereo averaged to mono (3D one-shot), level-matched to about -23 dBFS RMS (gain -0.6 / +2.7 / +3.3 / +7.0 dB). **Licence:** [pay as you go does not change the plan](https://elevenlabs.io/docs/overview/administration/pay-as-you-go). Without a paid subscription at the time of generating, the [terms of the free plan](https://elevenlabs.io/docs/help-center/legal/can-i-publish-the-content-i-generate-on-the-platform) apply: non-commercial use only, credit `elevenlabs.io` wherever it is shared, also on the Workshop page. |
| `Sounds/Tunnels/Collapse/Samples` | `GZ_Tunnel_Trickle_01..02.wav` (used by `GZ_Tunnel_Trickle.acp`) | **ElevenLabs** (AI sound effects generator; user 2026-12-22). Supplied by the user on 2026-12-22 as `trickling_debris_aft_#1-1797959287350.wav` (01) and `#2-1797959287351.wav` (02). Changed here: the explosion at the start cut off (01 from 2.0 s, 02 from 2.8 s), 5 s kept with 0.12 s fade-in and 0.8 s fade-out, stereo averaged to mono, levelled to about -28 dBFS RMS. Licence as above. |
| `Sounds/Animals/Birds/Samples` | 72 files `GZ_Bird_*.wav` (used by `Sounds/Animals/Birds/GZ_Bird_*.acp`) | **ElevenLabs** (AI sound effects generator), generated and supplied by the user on 2026-12-28. Changed here: background noise removed, trimmed to the call, stereo to mono, equal loudness (`Docs/birds/generator/soundclean.py`). **Licence:** [pay as you go does not change the plan](https://elevenlabs.io/docs/overview/administration/pay-as-you-go) (user 2026-12-28: pay as you go). Without a paid subscription at the time of generating, the [terms of the free plan](https://elevenlabs.io/docs/help-center/legal/can-i-publish-the-content-i-generate-on-the-platform) apply: non-commercial use only, credit `elevenlabs.io` wherever it is shared, also on the Workshop page. The original download name of every file is in `Docs/birds/generator/sound_sources.json` |
| `Sounds/Animals/Birds/Samples` | 28 files `GZ_Bird_Wing{Small,Medium,Large}_NN.wav` (used by `Sounds/Animals/Birds/GZ_Bird_Wings.acp`) | **ElevenLabs** (AI sound effects generator), generated and supplied by the user on 2026-12-29 as `large_bird_flapping__#2-1798503194663.wav`, `large_bird_flapping__#3-1798503194666.wav`, `large_bird_flying_pa_#1-1798502987756.wav`, `large_bird_flying_pa_#2-1798502987759.wav`, `small_bird_flapping__#4-1798503124928.wav`, `small_bird_flapping__#4-1798503175169.wav`, `small_bird_flying_pa_#2-1798503016768.wav`, `small_bird_flying_pa_#3-1798503016771.wav`, `small_bird_flying_pa_#4-1798503016773.wav`. Changed here: single wing beats cut out, slowed for medium and large birds, soft noise of moved air added for large ones, mono, equal loudness (`Docs/birds/generator/wings/cut.py`). **Licence:** as in the row above |
| `Sounds/Animals/Bats/Samples` | `GZ_Bats_Roost_LP_01..02.wav` (used by `GZ_Bats_Roost.acp`), `GZ_Bats_Flight_LP_01..02.wav` (used by `GZ_Bats_Flight.acp`), `GZ_Bats_Chirp_01..10.wav` (used by `GZ_Bats_Chirp.acp`) | **Freesound**, both [CC0 1.0](https://creativecommons.org/publicdomain/zero/1.0/): loops from [#245768 "Hundreds of bats screaming and coming out of their nest"](https://freesound.org/s/245768/) by Felix Blume, single calls from [#437967 "G12-35-Bats Chirping"](https://freesound.org/s/437967/) by craigsmith; downloaded 2026-12-29 as the MP3 previews of the site. Changed here: cut, made into seamless loops, mono, levelled. |

---

## 8. Tripo AI — User-Supplied 3D Model Textures

| Addon Path | Local Texture Stems | Source / License |
|---|---|---|
| `Assets/Props/Bamiyan/Textures` | `Bamiyan_EthnicClothes_{BCR,NMO}` (`4096x4096`), `Bamiyan_EthnicClothes_Back_BCR` (`4096x4096`), `Bamiyan_Cloth_Torn_A` (in-house procedural tear mask) | Front textures from **Tripo AI** (`tripo_convert_5d0b02fc-bdac-47cd-956b-25965498be1e`, supplied by user 2026-12-23); true non-mirrored back-side textures generated via **Google Gemini (Nano Banana)** and packed into a 3×2 4K BCR atlas for the 6 hanging ethnic clothesline garments (`Bamiyan_Cloth_*`). Verify Tripo plan commercial/redistribution terms before publishing. |
| `Prefabs/Vegetation/Tree/GZ_Poplar` | `GZ_Poplar_Bark_{BCR,NMO}`, `GZ_Poplar_Bark_Var{B,C,D}_{BCR,NMO}` (`2048x2048`, four bark sheets) | All from the trunk and `bark1` scans of the purchased Poplar 6 (textures by Magomed, no resale; see the 3DShaker entry above): other stretches and directions of the scan, own tone each, fine relief taken from the photo (`Docs/blender/poplars/p6_barkset.py`, 2026-12-25). No other source. |
| `Assets/Decals/Bamiyan/Textures` | `Bamiyan_Decal_Billboard_Peace_{BCR,A}`, `Bamiyan_Decal_Billboard_AfghanConnect_{BCR,A}`, `Bamiyan_Decal_Mural_WomansGarden_{BCR,A}` | **Google Gemini (Nano Banana)** `2:1` Bamiyan Peace & Heritage billboard and Woman's Garden folk mural (`2048x1024`), plus existing project `GZ_billboard.png` formatted as `2:1` decal. |
| `Assets/Props/Bamiyan/Textures` | `Bamiyan_Curtain_Kilim_Red_BCR`, `Bamiyan_Curtain_Hazara_Ochre_BCR`, `Bamiyan_Curtain_Kilim_Teal_BCR` (`2048x2048`) | **Google Gemini (Nano Banana)** handwoven Afghan tribal kilim & Hazara striped wool rug-curtain textures (2026-12-24), paired with existing CC0 `Bamiyan_RugFabric_NMO` micro-weave detail normal. |
| `Assets/Props/Bamiyan/Textures` | `Bamiyan_Line_*_{BCR,NMO}` (`20` sets, `2048x2048`: `Perahan_{White,Indigo,Olive,Slate}`, `Partug_{Tan,Navy}`, `Chapan_Striped`, `Waskat_Brown`, `Kuchi_{Emerald,Saffron}`, `Child_Terracotta`, `Burqa_SkyBlue`, `Kilim_{Crimson,Ochre,Indigo}`, `Carpet_Brown`, `Patu_{Camel,Charcoal}`, `Dupatta_Saffron`, `Quilt_Patchwork`) | Generated via connected **Tripo Studio MCP** (`HD v3.1-20260211`, 2K PBR, delit, 2026-12-24) and repacked to Enfusion `BCR`/`NMO` (DirectX Y-flip) by `Docs/blender/process_tripo_line20.py`, paired with existing `Bamiyan_RugFabric_NMO` detail normal and `Bamiyan_Cloth_Torn_A` tear opacity mask. Verify Tripo plan commercial/redistribution terms before publishing. |

## 9. Sketchfab Models — CC BY 4.0

- **License URL:** https://creativecommons.org/licenses/by/4.0/
- **Terms:** Free to use, change and redistribute, as long as the author is credited, the licence is linked and changes are stated. **Repeat these credits on the Workshop page of every release.**

All files are in `Assets/Animals/Birds/Models` and `Assets/Animals/Birds/Data` (`<name>_Body_{BCR,NMO}`). Both models were changed (2026-12-28): resized, fitted to the skeleton of the game's pigeon, reduced to five levels of detail, textures repacked; further changes are in the table.

| Used for | Model | Author | Changes |
|---|---|---|---|
| `GZ_Bird_Crow_Sit`, `GZ_Bird_Chough_Sit` | ["Crow"](https://sketchfab.com/3d-models/crow-45a169ef98804f06a9b7a4af1a04d6f9) | [zixisun02](https://sketchfab.com/zixisun51) | Darkened. Chough: slim curved bill, bill and legs red |
| `GZ_Bird_Magpie_Sit` | ["Eurasian Magpie"](https://sketchfab.com/3d-models/eurasian-magpie-e3c0111732f04153b696bffd13169e70) | [Fayer Wildlife 3D (faerbogdan99)](https://sketchfab.com/faerbogdan99) | Slightly brightened, eye ring darkened |

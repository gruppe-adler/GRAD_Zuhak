# Enfusion / Arma Reforger PBR Quality Rules (Project Standard)

Why Cycles renders can look sharper/more realistic than Enfusion Workbench — and the mandatory rules to achieve 1:1 photorealistic parity in-engine:

## 1. Exact Enfusion `MatPBRBasic` Channel Packing
- **`*_BCR.tif` (`BCRMap`)**: `RGB` = Base Color (sRGB), **`Alpha` = Roughness** (`0.16..0.98`).
- **`*_NMO.tif` (`NMOMap`)**: `R` = Normal.X, **`G` = `1.0 - Normal.Y` (DirectX flip!)**, `B` = Metalness (`0.0..0.95`), **`A` = Real Baked Ambient Occlusion (AO)**!
  - **NEVER hardcode `NMO.A = 1.0`!** Enfusion uses `NMO.A` for specular occlusion and `CavityFromAO 1`. Hardcoding `1.0` disables cavity contrast and makes crevices look flat in-engine.
- **`.emat` must explicitly set `MetalnessScale 1.0`** whenever `NMO.B` contains metallic surfaces (otherwise Enfusion defaults to `0.0` dielectric).

## 2. True PBR BaseColor Baking for Metals (Never Use Cycles `DIFFUSE`!)
- Cycles `bake(type="DIFFUSE")` multiplies `Base Color` by `(1 - Metallic)`, baking metallic brass/aluminum nearly black.
- **Rule:** Always bake `Base Color` via temporary **Emission routing** (`_switch_mats_to_input_emission(..., "Base Color")`) so metallic surfaces keep their true specular tint.

## 3. Enfusion Albedo Calibration (Avoid Washed-Out Chalky Metals)
- Workbench Resource Browser uses a bright uniform sky dome with no dark ground reflection. Over-bright linear albedos (`> 0.72` on aluminum) turn into chalky white porcelain in-engine.
- **Rule:** Keep weathered aluminum linear albedo in **`0.36..0.56`**, dark forged iron in **`0.06..0.18`**, brass in **`0.62..0.82`**, and wood-smoke soot in **`0.008..0.020`**.

## 4. Don't Stamp Heavy Mud `DetailNormalMap` Over Smooth Metal
- Putting `DetailNormalPower 0.65` (`ST_Mud_01_NMO.edds`) onto a single-atlas `.emat` that combines **stones + smooth aluminum/brass** stamps chunky mud bumps onto the metal, making it look like painted plaster.
- **Rule:**
  - Pure stone/mud/kiln/wood outdoor props: `DetailNormalPower 0.55..0.65`, `NormalPower 1.25`.
  - Mixed stone + smooth metal props (e.g., `CookingPot_StoneFire`): keep `DetailNormalPower 0.16..0.22` and boost baked `NormalPower 1.35` so high-poly stone cracks & hammered metal dents stay crisp without mud-bumps on aluminum.
  - Fresh food props: `CavityFromAO 1`, `NormalPower 1.2`, no mud `DetailNormalMap`.

## 5. Watertight Geometry & Real 3D Micro-Deformations
- Every lathe vessel (pots, jars, bowls, baskets, platters) MUST cap both ends (`cap_ends=True`) with full interior walls down to the floor so Enfusion backface culling never makes interiors see-through.
- Add subtle **real 3D deformations** (hand-hammered dents `disp=0.003–0.005`, slightly uneven rims, Voxel-Remesh chipped stone corners) + strong Voronoi/Noise bump normals so silhouettes and specular highlights break up realistically under dynamic lighting.

## 6. Exploded-Mesh Baking & Texel Efficiency
- Always explode `(HP, LP)` component pairs during High-to-Low baking to eliminate 100% of cross-object ray-cast bleed.
- Decimate only Voxel-Remeshed organic sculpts (stones, dung cakes, mud domes); keep curved metal/pottery un-decimated (`36–48` radial segments).

# Asset & Texture Quality Rules (Mandatory)

1. **Minimum First-Person Texel Density (`>= 1024 px/m`) — Never Cram Large Assemblies into One 2K Baked Atlas**
   - Never pack a multi-meter architectural asset, pavilion, enclosure, or multi-part furniture assembly (`> 2 m` span or `> 4 m²` total surface area) into a single `2048x2048` `Smart UV Project` baked atlas. Doing so starves close-up sub-parts (e.g. pillows, rails, bricks) down to `< 100 px/m`, producing blurry, pixelated textures in first-person view.
   - For multi-material structures and furniture assemblies, assign **multi-material slots** (`MaterialAssigns` in `.xob.meta`) referencing full-resolution `2048x2048` photo-scanned tileable PBR `.emat` materials at real-world UV texel density (`1024–2500+ px/m`), or give hero close-up sub-assets their own dedicated high-density UV space.

2. **Real Photo-Scanned PBR Textures Only — Never Use Synthetic Procedural Wave/Noise Patterns as Albedo**
   - Never bake synthetic procedural Blender `Wave`, `Voronoi`, or `Noise` color-ramps as cloth, rug, wood, or stone albedo textures, and never multiply procedural stripes over scanned fabric maps.
   - Always use authentic photo-scanned PBR texture sets (`BCR` + `NMO`, e.g. Poly Haven CC0 scans or Enfusion `_SharedData` scans) with proper Enfusion `MatPBRBasic` packing (`BCR.RGB` = Albedo, `BCR.A` = Roughness; `NMO.R` = Normal.X, `NMO.G` = `1 - Normal.Y` DirectX, `NMO.B` = Metalness, `NMO.A` = AO; `MetalnessScale 1.0`).

3. **Clean Continuous UVs on Soft Goods — Never Cage-Bake Over Decimated Cloth Folds**
   - Never run `Voxel Remesh` -> `Decimate` -> `Smart UV Project` -> extruded-cage raycast baking on folded/creased cloth (pillows, bolsters, mattresses, tarps). Opposing folds self-occlude rays and produce jagged black ray-miss triangles and shattered UV seams.
   - Generate clean, continuous seam-aligned UVs on the quad mesh **before** Cloth simulation / `Subsurf` deformation so photo-scanned woven fabric UVs flow naturally with every fold and crease at full `2K` tileable resolution with zero bake artifacts.

4. **Grain-Aligned Non-Repeating Wood UVs**
   - Never project plank-wall textures (with dark inter-plank gaps) across narrow single beams, rails, or furniture legs, and never use uncalibrated scene-linear RGB values that bake bleached/white wood.
   - Align wood/bark UVs longitudinally along each log, beam, slat, and leg with randomized per-element UV offsets so grain flows naturally without visible tiling or plank-gap stripes.

5. **Mandatory Close-Up First-Person Visual Verification**
   - Before presenting any 3D asset or texture change to the user, always render and inspect a **first-person close-up camera shot (`30–50 cm` distance)** in addition to an overview render via `read_file` to verify crispness, texel density, zero black triangles, zero floating, and zero clipping.

# Desert cave dwelling (DW_) - Tripo FBX cleanup for Enfusion, 2026-12-21

The download (`C:\Users\nomisum\Downloads\desert cave dwelling 3d model`) is a Tripo AI convert: one 145 MB FBX
and five flat AI maps (basecolor / normal / roughness / metallic / rm) in the `.fbm` folder. This folder turns it
into separable Enfusion pieces with the project's material standard, ready to recompose in the Workbench.

## Workflow

    1. download the tiling sets (links below), unzip each into staging_src/<Name>/
    2. blender --factory-startup -b --python dwelling_clean.py -- "<...>\tripo_convert_....fbx" "<...>\tripo_convert_....fbm" staging 0.35
    3. for every tiling folder: blender --factory-startup -b --python dwelling_tiling.py -- staging_src/<Name> staging/textures
    4. python dwelling_install.py textures
    5. python dwelling_install.py models
    6. Workbench: rebuild the resource database (your usual way), then compose prefabs

`0.35` in step 2 is the decimate ratio (AI meshes are dense). Start without it (use `1.0`) to see the real
triangle counts in the console report, then re-run with a ratio. Check `staging/manifest.json` afterwards:
every part with dims in metres (Tripo exports metres; if the console shows a 500 m object, the FBX is in
centimetres - re-run, the report tells you).

## What the scripts do

- `dwelling_clean.py` (bpy): imports, joins, removes doubles / degenerate faces, recalculates normals, splits
  by loose parts (= the mesh separation), drops crumbs, optionally decimates, names parts `DW_01_<WxHxD>cm`
  largest first, pivot at each part's base centre (compose on the floor), one material slot `DW_Atlas`, exports
  one FBX per part + `manifest.json`. Also packs the Tripo maps into `DW_Atlas_BCR/_NMO.tif`:
  BCR.A = roughness, NMO.G = 1 - normal Y (DirectX flip; if the Workbench preview shows bumps pointing IN,
  set `FLIP_NORMAL_Y = False` and re-run), NMO.B = metallic, NMO.A = AO approximated from blurred basecolor
  luminance (Tripo ships no AO - an approximation, the rules doc wants a real bake for hero pieces).
- `dwelling_tiling.py` (bpy): packs a downloaded CC0 set (ambientCG or Poly Haven file names) into
  `<folder>_BCR/_NMO.tif` for the big surfaces. No normal flip here, both sources ship DirectX maps.
- `dwelling_install.py` (plain python): copies textures + models into `Assets/Desert/Dwelling/`
  (Textures / Data / Models), writes `.edds.meta`, `.emat.meta` and `.xob.meta` (GUID pattern and FBX meta like
  `ts_install.py`; existing metas are kept). The atlas emat is `MatPBRBasic` with `Cull none` (the AI mesh has
  no clean backfaces everywhere), IBL dark like TT_Earth, `DisableFog 1` (same reason as the tunnel walls).

## Recomposing in the Workbench

1. Let the resource database rebuild: the `.fbx` + `.xob.meta` become `<Part>.xob`, the TIFFs become `.edds`.
2. Per part: `Prefabs/Desert/Dwelling/DW_nn.et` with `Object` = `Assets/Desert/Dwelling/Models/DW_nn_*.xob`
   (the .xob.meta already maps the FBX slot `DW_Atlas` to `DW_Atlas.emat`).
3. Compose `Desert_Dwelling.et`: an empty parent with the parts at their manifest `origin` offsets (the manifest
   origins are world positions from the cleaned import - relative placement is up to you, the parts are
   independent now).
4. Colliders: the AI mesh is not watertight. Give the big parts simple `GeometryParams` (boxes / convex hulls,
   layer preset `BuildingFireView`, `Mass 0`) in the model editor like the tunnel kit does - do not use the
   render mesh as collision.
5. Texture check: `DW_Atlas` is one UV atlas for the whole model - it stays correct on every part. The tiling
   materials (`DW_Rock026` etc.) are for surrounding terrain / cliff, assign them to your own surfaces.

## Better PBR textures (CC0) - download 2K-JPG

- Cliff / exterior rock: [Rock026](https://ambientcg.com/view?id=Rock026) (tags: cliff, gray, light)
- Sand / mud floor: [Ground087](https://ambientcg.com/view?id=Ground087) (tags: mud, sand, yellow)
- Dry desert earth: [Ground098](https://ambientcg.com/view?id=Ground098) (tags: desert, dry, earthy)
- Adobe / sandstone walls: [ambientCG sand search](https://ambientcg.com/list?q=sandstone),
  [Poly Haven sandstone](https://polyhaven.com/textures/sandstone)

Each ambientCG page has `2K-JPG .zip`; unzip into `staging_src/<Name>/` (the folder name becomes the texture
stem, e.g. `staging_src/Rock026/`). License CC0, noted in the written `Textures/LICENSE.txt`.

## Not verified (2026-12-21)

- None of the scripts have run (written blind; the FBX is too large to inspect outside the user's machine).
- Blender operator names matched to the tunnel scripts (`remove_doubles`, `separate LOOSE`, `origin_set
  ORIGIN_CURSOR`, FBX import/export args identical to `ts_build.py`); expect a first-run hiccup, the console
  report says where it stopped.
- The FBX slot mapping (`SourceMaterial "DW_Atlas"`) depends on step 2 renaming the slot; if the Workbench
  import shows no material assigned, set it once in the model editor.

## Rebuild route (2026-12-21, replaces the decimate route for the mesh itself)

The Tripo mesh turned out to be ONE fused 4.3 M-tri shell (the 40 deg sharp split just shaved 185 surface
flakes off it). Decision: rebuild the dwelling clean, use the mesh only as a template.

    blender --factory-startup -b --python dwelling_build.py -- "<tripo fbx>" staging_build
    blender --factory-startup --python dwelling_build.py -- "<tripo fbx>" staging_build --gui   # tweak visually

- Builds DW_Rock (arch half-torus, 3.0 m opening), DW_Adobe (dome r 1.1 m with boolean door arch),
  DW_Floor (disc), DW_Steps; the Tripo mesh comes in as x3 wire reference 'REF_Tripo' and is never exported.
- All sizes are PARAMS at the top of the script; target footprint 3.0 x 2.1 x 2.5 m (Tripo x 3).
- Material slots = tiling stems: DW_Rock026 (arch) and DW_Ground087 (dome/floor/steps). If you use other
  ambientCG sets, name your staging_src folders accordingly (e.g. staging_src/Rock026) - the emat names,
  slot names and texture stems must match.
- manifest.json now carries 'slots' per part; dwelling_install.py writes one MaterialAssignClass per slot.

# Server-side validation of the dwelling scripts (2026-12-21)

The three dwelling scripts cannot run on the user's machine (no Python outside Blender, Blender itself
cannot be driven by Vibe). Validation instead runs on the Vibe server:

- `dwelling_clean.py` / `dwelling_tiling.py`: the real scripts are executed with stubbed `bpy` /
  `bmesh` / `mathutils` modules and synthetic image data under **NumPy 2.3.3** (same integer-promotion
  rules as Blender 5.x). Checks: `blur_grey` on a real 4096x4096 map, `pack_textures` end-to-end
  (BCR.A = roughness, NMO.G = 1-Y flip, NMO.A within [40,220]), tiling end-to-end with ambientCG
  file naming (no G flip, real AO passthrough), and the written TIFFs are parsed back (header, dims,
  8-bit RGBA, uncompressed) and channel contents asserted.
- `dwelling_install.py`: dry-run against a sandbox addon tree (ADDON patched to a temp dir, fake
  staging with the validated TIFFs, a manifest and a stub FBX). Checks the written
  `Assets/Desert/Dwelling` tree: Textures (.edds.meta + tif, correct TextureColorMap/TextureNType confs,
  all platforms), Data (one emat per BCR/NMO pair, Cull none + DisableFog on the atlas, BCR/NMO refs),
  Models (.xob.meta with the DW_Atlas slot assign).

This caught and fixed three real bugs (all fixed in the scripts):
1. NumPy 2 OverflowError: uint8 arithmetic in `pack_textures` (luma weights) -> int16 cast.
2. Same in the NMO.G flip (`255 - uint8`) -> int16 cast.
3. `blur_grey` broadcast error: the four neighbour slices each trimmed the wrong axis
   (`p[:-2,:]` etc.) -> `p[:-2,1:-1]`, `p[2:,1:-1]`, `p[1:-1,:-2]`, `p[1:-1,2:]`.
4. `dwelling_install.materials()` created one emat per TIFF (`DW_Atlas_BCR.emat`,
   `DW_Atlas_NMO.emat`) instead of one per BCR/NMO pair (`DW_Atlas.emat`, which the xob.meta
   references) -> pair stems via `f[:-8]`.

Status after fixes: all checks pass. NOT covered by validation (still needs a real Blender run):
everything bpy actually does - FBX import/join/split/decimate/origin_set/export, real image loading,
real GUIDs from existing Workbench metas.

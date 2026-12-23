# Result: one clay-look prototype room (TT_Room_Aid), for review

Task file: `Docs/Handoff_Mistral_2026-12-21_clay_room.md`. Built 2026-12-21. **NOT RUN, NOT SEEN in the
engine or in Blender**: Vibe cannot run Blender on this machine. The script is complete and syntax-checked;
the numbers and pictures the task asks for are produced BY the run, in the output folder below.

## What was built

`Docs/blender/tunnel_clay_room.py` (new; no other file touched, `cave_shell_bake.py` not edited, nothing
installed into the addon). One headless call, `--factory-startup -b --python-exit-code 1`:

    blender --factory-startup -b --python-exit-code 1 --python Docs/blender/tunnel_clay_room.py

- **Input** stays unchanged: `Assets/Tunnels/TT/TT_Room_Aid.fbx` is only read. **Output folder**
  (outside the addon, `CL_OUT_DIR` overrides): `C:\Users\nomisum\Documents\Shashpul_clay_room\` -
  `TT_Room_Aid_clay.fbx` (LOD0/1/2 + `UTM_` + the memory-point empties), `TT_Room_Aid_NMO.tif`,
  `TT_Room_Aid_nrm_raw.png`, `TT_Room_Aid_clay_report.json`, the render PNGs.
- **High mesh**: only the earth shell is reworked. Sharp edges fully outside the opening pins get bevelled
  (rounded corners), then subdivided, then displaced: Perlin bulges (`CL_BULGE`, default 0.15 m) plus fine
  clay relief (`CL_FINE`, 0.025 m), along the vertex normals, seedable (`CL_SEED`).
- **Pins**: every vertex within 0.5 m of an opening axis (from the memory-point empties, arrow = outward)
  keeps its position on BOTH meshes; after the low-mesh decimate every pinned vertex is snapped back to the
  nearest original vertex, so the openings stay exact and the sockets/empties are re-exported untouched.
- **Low mesh**: the same bevel (rounded silhouette, not only normal detail), then decimated back to at most
  the original LOD0 triangle count, plus LOD1 (0.5), LOD2 (0.25) and the `UTM_` collider copy. All material
  slots kept.
- **UVs**: UV1 kept for every original vertex; new bevel loops copy the UV of the nearest original vertex.
  UV2 `UVMask` = smart-project unique atlas for the bake.
- **Bake**: tangent normal from high to low, `normal_g NEG_Y` (DirectX, exactly `cave_shell_bake.py`), AO
  baked into NMO.A, NMO.B = 0 (non-metal). 2048 px prototype resolution (`NMO_RES` in the script).
- **Checks in the same run**: ray leak test (rays from inside may only escape through an opening;
  opening-aligned directions are skipped), gap report (every original vertex's distance to the new surface,
  regions over 3 cm listed for the lamp / cable check). Everything lands in `TT_Room_Aid_clay_report.json`.
- **Pictures** (Cycles, same camera for each before/after pair): `overview_before/after.png`,
  `closeup_before/after.png` (42 cm from the wall), `opening_before/after.png` with `TT_Straight_4.fbx`
  placed on socket 0 (yaw from the pieces' memory-point arrows; if the placement fails the shot is taken
  without the piece and a NOTE line says so). The 'after' shots render the low mesh WITH the baked normal
  map; 'before' renders the untouched original.
- **Textures**: no new texture sources (bakes only), so `THIRD_PARTY_TEXTURES.md` needs no entry. The
  eventual engine material will reuse the addon's existing tiling layers (a `MatPBRMulti` like
  `TT_Cave_Shell.emat` with the baked NMO on UV set 2) - deliberately NOT built here: nothing is installed.

## Triangle counts per LOD, before and after

Produced by the run (script not executed yet): `lod0_before` (imported LOD0), `high_tris`, `lod0_after`
(warning if over budget), `lod1`, `lod2`, plus `max_displacement` in `TT_Room_Aid_clay_report.json` and the
console log. Expectation: high ~4x LOD0 (2 subdivide cuts), low <= LOD0, but the exact numbers are only
valid after the run.

## Ray test result

From the run: `rays`, `ray_escapes`, `escape_points` in the report JSON, plus `escape at ... towards ...`
log lines. Not yet measured.

## What I could not verify (nothing has been seen in the engine)

- The script has never been executed (written blind against the addon's own builder/bake scripts:
  `tunnelkit_build_clear.py` for the FBX structure - `TT_Room_Aid_LOD0` mesh, `UTM_` copy, empties with
  the out-arrow as local +Z - and `cave_shell_bake.py` for bake/TIFF conventions). Syntax and the pin
  geometry are machine-checked; every bpy call is not.
- FBX import naming: if the imported room object is not called `TT_Room_Aid_LOD0`, `name` comes out wrong
  and the outputs rename accordingly (the script derives everything from the actual object name).
- Bake behaviour: `bpy.ops.object.bake` writes into the ACTIVE image node of the active material (the
  script switches `nt.nodes.active` between the normal and the AO node); if a Blender version handles this
  differently, the bake lands in the wrong image - the `_nrm_raw.png` save catches that.
- AO `use_selected_to_active`, the smart-project atlas quality, and the neighbour-piece socket placement
  (yaw/offset from its own empty) are unproven; failures degrade to a NOTE line, never a crash.
- Everything engine-side: the `_clay.fbx` has not been imported, no `.meta`/`.emat` written (by design),
  no Workbench rebuild done. Nothing seen in the engine.

## Test list for the user (one command)

1. `blender --factory-startup -b --python-exit-code 1 --python Docs\blender\tunnel_clay_room.py`
   (in any folder; ~2-5 min, mostly the bakes and the Cycles renders).
2. Read the console: `low: N tris` must be <= the `room: ... LOD0 M tris` line; `ray test: ... escapes`
   should be 0; `gaps: ... over 0.03 m: N` tells where lamps/cables could float or sink.
3. Look at the PNGs in `C:\Users\nomisum\Documents\Shashpul_clay_room\`: overview / close-up / opening,
   each before vs after from the same camera, the after with the baked normal.
4. Judge the look. Tuning knobs without code edits: `CL_BULGE`, `CL_FINE`, `CL_SEED`, `CL_OUT_DIR`
   (e.g. rerun with `CL_BULGE=0.1` for a calmer room, another seed for a different character).
5. If the look is approved, the next step (separate change): import `TT_Room_Aid_clay.fbx` as a candidate
   model, point a `MatPBRMulti` (TT_Cave_Shell pattern) at the packed layers + the baked NMO on UV set 2,
   and only then replace the installed model.

## Fix after first user run (2026-12-21)
- User run failed at the NORMAL bake: `RuntimeError: Error: Current render engine does not support baking`.
  Cause: `render.engine = 'CYCLES'` was only set in the render section AFTER the bake; under
  `--factory-startup` the scene starts in EEVEE, which cannot bake.
- Fix: engine + samples now set BEFORE the bake (with an explanatory comment). The later engine line in the
  render section was left in place (harmless). Backup of the pre-fix script: `tunnel_clay_room.py.bak`.
- Whole file re-syntax-checked on the server (py_compile): OK. Still NOT re-run by us; the next run is the
  user's. Everything after the bake (AO bake, NMO pack, export, ray test, renders) remains unverified in a
  real Blender run.

## Run and rework by Claude, 2026-12-22 (20 runs, headless Blender 4.5)

The script now runs to the end. Output: `C:\Users\nomisum\Documents\Shashpul_clay_room\`. Nothing installed, nothing committed. Nothing seen in the engine.
Backups of each step: `Docs/blender/tunnel_clay_room.py.bak2` .. `.bak19` (move them out when the script is accepted).

### Fixes to make it run and bake
- `materials.remove` → restore by slot; `tex.color_space` removed (the image is Non-Color already).
- Bake target: the bake material was an extra, unused slot, so nothing was baked (flat map). It now sits on all slots during the bake; the originals come back afterwards.
- UV2 atlas: smart_project gave ~1 % coverage (thousands of tiny islands). Replaced by charts (dominant axis of the smoothed normal, planar, metre scale) + `pack_islands`, as `Docs/blender/rooms_new/rn_build.py` does: **42.4 % coverage**.
- Bake at 4096 px. Texels whose ray hit the back of a thin rim (normal tipped > ~70 deg, 3.5 %) are set flat and blurred into their surroundings, which removed the black blotches at the openings.
- Previews: every other mesh (FBX LOD1/LOD2, new LOD1/LOD2/UTM) is hidden. Those meshes overlapped the shell, and **every earlier picture showed them as dark "shards"**; the original room is in fact smooth. Previews use the room's real tiling texture (`TT_Sup_Wall_BCR/NMO`, tiling 24, Color as `TT_Earth.emat`), with the baked normal added in "after" (green flipped for DirectX, Normal Map node on `UVMask`).

### Reworked high/low step (user wishes 2026-12-21: bump mapping, smooth corners everywhere incl. floor and ceiling, small imperfections)
- High mesh: bevel 0.22 m / 3 segments on every sharp edge outside the 0.5 m opening pins; split to <= 7 cm edges (1.25 M tris); 14 relax passes; three noise scales (bulges ~1 m, lumps ~30 cm, grain ~9 cm); slow warp up to 4 cm.
- Low mesh: same bevel and warp, 1 relax pass, decimated to the budget. UV1 of the new corner vertices is now interpolated from the nearest point on the original surface, not copied from the nearest vertex.
- Switches (env): `CL_EDGE`, `CL_RELAX`, `CL_RELAX_LOW`, `CL_BEVEL`, `CL_WARP`, `CL_RES`, plus the existing `CL_BULGE`, `CL_FINE`, `CL_SEED`.

### Numbers (final run)
| | before | after |
|---|---|---|
| LOD0 | 39,120 | 38,835 |
| LOD1 | (FBX) | 20,891 |
| LOD2 | (FBX) | 11,024 |
| high mesh | — | 1,245,434 |
| ray escapes (720 rays) | 7 | 6 |

The original room has the same escapes, so they are its openings (slanted rays), not new holes.
Gaps: 161 original vertices lie more than 3 cm from the new surface, max 0.26 m. These are the 22 cm rounded corners (see `over_3cm_points` in the report). Anything mounted at a corner must sit on the new surface.

### What the pictures show
- A 30–50 cm close-up is crisp: the tiling texture carries the fine grain. Before and after look almost the same at that distance, as intended.
- The baked forms (soft bulges, rounded junctions) are visible without the texture. Under the dark tiling texture and flat preview light they read only weakly. They need a judgement in the engine with real lamps.
- Open defects:
  1. Two dark slits at the upper corners of one opening reveal, seen in `overview_after.png` and not in "before". Unexplained, possibly back faces where the pinned rim meets the moved shell.
  2. The opening reveals show stretched, streaky texture. This is already in the original room ("before" shots), so it was not introduced here.

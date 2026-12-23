# Modular caves: state of the work (19 Dec 2026)

Goal: cave rooms as a bare shell plus separate formations/props, dressed by an algorithm that keeps walk, crouch and prone routes free, so one shell can be reused and a big cave
can be built from many pieces. The long plan is in the Claude plan file of the session; this page says what exists and what has been checked. Nothing here is in the engine yet.

## What exists

| piece | where | state |
|---|---|---|
| Bare shell generator | `Docs/blender/caves/cave_shell_gen.py` | Runs the wave-2 generator for one asset (`W2_ASSET=lake`) and stops after `finish(piece)`: no formations, no voxel merge. 80 s for Hall_Lake. Works. |
| Shell export + analysis | `Docs/blender/caves/cave_shell_export.py` | Strips (if needed), reduces to a triangle budget with slot slices, finds sockets/anchors/routes, measures irregularity, renders. 40 s. Works. |
| Hall_Lake results | scratchpad `shell_hall_lake\` (outside the addon; `shell_report.md` there) | 200k-tri shell FBX, JSON, walkable cells, 4 renders. Not installed. |
| Island prototype | `Docs/blender/caves/cave_island_*.py`, `Assets/Tunnels/Cave/Islands/` | Separate track (ceiling pad with welded pendants), in test. Not part of this page. |

## Findings that change the plan

1. **Stripping the formation slot does not make a bare shell.** In the merged FBX (v5) the big formations are fused into the `TT_Earth` slot; only straws and small formations sit in
   `TT_CalciteGlow`. The bare shell has to come from the generator, as `cave_shell_gen.py` does. It keeps the floor drip mounds because `plan_specs` still runs.
2. **The raw shell is 1.1 M triangles** (TT_Earth 720k). It reduces to 200k with at most 19 mm vertex error (mean 2 mm), but only with the Earth slot cut into 3 slices that share
   one material (each under 65,000). The wall relief at that budget was not looked at up close.
3. **The sleeves at the openings are 1.4 x 2.1 m** (generator), the kit ring is 1.6 x 2.2. A kit-size walking stance does not fit in them; the wave-2 clearances (2.0 / 1.6 / 0.92 m high) do.
4. **Flat ceiling is rare.** Over a 0.9 m radius, 90 of 1,923 ceiling anchors are within 5 cm of a plane and 24 also have 0.8 m of free length and 0.5 m of free radius (all above the lake basin).
   Islands need a flat slot made by the generator.
5. **The shell is not irregular enough by the plan's own checks** at the rim-walk level: 25 % of wall area is within 5 degrees of a world axis (random is 11 %), straight runs reach 2.5 to 2.8 m
   (the plan says 1.5 m), outline fill of the oriented box 0.72 to 0.80. Probably the sleeves, frames and ledge faces; not separated yet.

## Checked (and how)

- No stalactites, stalagmites, straws or columns in the bare shell: renders `view_plan.png` and `view_from_socket1.png` (Workbench, back faces culled).
- All six socket pairs connect for walk, crouch and prone (kit ring numbers and wave-2 numbers): route search on a 0.25 m grid over ray-cast floor cells (floor slope <= 45 degrees,
  step <= 0.35 m between cells, headroom, wall clearance at mid-body height). Routes start at the nearest walkable cell inside the room (0.15 to 2.35 m from the socket), not inside the sleeve.
- Triangle counts per slot after the reduction: 48,835 / 48,835 / 48,835 (Earth slices), 53,495 (Ground), 0 (Wood).

## Not checked

- Anything in the engine. Shell UVs and mask after the reduction. LODs and the collider of the shell. Wall detail of the reduced shell up close.
- Stance sizes against the character prefab (they are the kit's ring sizes and the generator's route clearances). The 0.35 m step limit.
- 105 open edges in the generator output (also present in the source mesh, cause not found).
- The anchors are measured, not used: there is no dresser yet, no formation library, no service volumes (cables, lamps) on the bare shell.

## Next steps (in the plan's order)

1. Look at the reduced shell in Workbench with the cave material (emat slots `TT_Earth`, `TT_Earth_2`, `TT_Earth_3`, `TT_Ground` need the same assignments in `xob.meta`).
2. Run the same two scripts on the other rooms (`W2_ASSET=<key>`), compare sleeve sizes and flat-ceiling counts.
3. Service volumes from the cable/lamp router on the bare shell, then the dresser (pair solver for drips, keep-outs, re-verification).
4. Flat-roof slot in the generator for islands; socket-frame UVs near each socket; the five mouth pieces.

## How to run

```
set W2_ASSET=lake & set CAVE_OUT=<folder outside the addon> & set CAVE_RENDER=0
blender --factory-startup -b --python-exit-code 1 --python Docs/blender/caves/cave_shell_gen.py     (working directory: the addon folder)
set SHELL_GEN_FBX=<CAVE_OUT>\TT_Cave_Hall_Lake_shellgen.fbx
blender --factory-startup -b --python-exit-code 1 --python Docs/blender/caves/cave_shell_export.py -- <original model>.fbx <out folder> TT_Cave_Hall_Lake
```
Options of the export: `SHELL_TARGET_TRIS` (200000), `SHELL_STEP` (0.35), `SHELL_CELL` (0.25), `SHELL_ANCHOR_STEP` (0.5), `SHELL_FLAT_R` (0.9), `SHELL_RENDER` (1).
Use the original high-poly FBX for the sockets (the addon holds the reduced one after `cave_reduce_install.py`). Keep the output folders outside the addon.

## Measured savings, Hall_Lake modular test (2026-12-19)

Sources: the xob and edds files in the addon, `shell_build.json`, the island export report. Nothing here is a frame-time measurement; the turn test has not been run and the dressed prefab has not been judged in the engine.

| Metric | Original welded room | Modular (shell + 4x I1 + 3x I2) |
|---|---|---|
| LOD0 triangles, everything in view | 324,019 | 90,000 + 4 x 16,862 + 3 x 15,428 = **203,732** (-37 %) |
| Unique triangles stored (LOD0) | 324,019 | 90,000 + 16,862 + 15,428 = **122,290** (-62 %); each island mesh is stored once |
| LOD1 / LOD2 of the shell | 34,679 / 13,871 (pilot) | 26,998 / 15,298 |
| Model file (xob) | 28.1 MB original, 8.8 MB pilot | shell 6.4 MB + islands 0.76 + 0.69 MB = **7.9 MB** |
| Mask texture | 2.77 MB (4096 px) | shell 256x16 mask 1.3 KB, per island opacity map 7-8 KB |
| Normal map NMO | 3.8 MB in the pilot (2K) | none, the layers carry the relief (user judged it fine with the shell at 90k) |
| Entities per room | 1 model | 1 shell + 7 island children (+ probe, water, lamps as before) |
| Material slots | 3 | shell 4 (earth in three slices, ground), islands 2 each (opaque + rim) |

Notes:
- The shell reached 90k from 1.1M by dropping the generator's leak-plug boxes, a Taubin pre-smooth (10 passes) and a collapse; surface moved mean 3.6 mm, p99 1.5 cm, max 15 cm.
- Only 3 of the 7 roof slots fit the flat island I1 well; three need a tilted island variant (rim gap 13-20 cm with I2). Until then the 7-island count is not a verified layout.
- Criterion "modular LOD0 in view at least 30 % below welded": met on paper (-37 %) at this island count. Entity cap of 20: met (8).
- Open: engine frame time, resident memory with instancing, the island texture seams, the lamps and power model fit the old room shape.

## Mouth pieces prototype (2026-12-19, offline only)

`Docs/blender/caves/cave_mouth.py` builds five cave-mouth pieces (1 walk cleft, 2 crouch slot under an overhang, 3 crouch sloped-ceiling funnel, 4 crouch boulder-choked, 5 prone lens crawl). Nothing is installed in the addon, no UVs, no materials/emats, no prefab.
Run: `blender --factory-startup -b --python-exit-code 1 --python cave_mouth.py -- <folder outside addon> <1..5|all|1,3> [terrain slope deg]`. Env options at the top of the file (`MOUTH_H`, `MOUTH_TRIS`, `MOUTH_RENDER`, ...).

Method: numpy SDF, air = swept superellipse section blended into the kit's exact socket ring polygon (stance class S/C/P, ring at y = 6..7 m, +1.5 cm margin), rock = hillside + floor slab + rotated chunks with cleavage planes + lumpy guard shell, naive surface nets, bury filter under the terrain plane, Taubin, weighted collapse to ~60k LOD0 (LOD1 21k, LOD2 7.2k, collider ~1.5k). Kit frame: pivot at the mouth floor, into the hill = +y, socket empty at ring floor + mid-body height.

Measured (slope 20; path numbers are identical at 0 and 35): stance route outside -> ring exists for all five (route 8.4-9.3 m, max floor slope 1.9-10.8 deg, step <= 0.06 m, roof and wall clearance meet the stance rule within the 2 cm wall tolerance), every slot < 65k, axis-aligned normals 12-20 % of area. Mouth opening 3.4-7 m wide, whole rock mass 10-16 m at the lip.
Not met: straight sharp-edge runs <= 1.5 m hold only for 2 (1.1 m) and 4 (1.6 m); 1/3/5 have 2.7/3.9/5.3 m runs where the floor skin meets the terrain plane (z ~ 0). Edges buried > 15 cm under the terrain are excluded from that metric.
Unverified: terrain interface (flat plane assumed, no terrain hole), engine look, joint with the kit ring (1.5 cm margin), thin rock patches in the forecourt of 3, ~1000-1400 open boundary edges (the deliberate buried cut), render-only checks (flat shaded, untextured).

## Decision (2026-12-19, user): no universal adapter piece, several distinct connector pieces

The link between a cave mouth and the tunnel kit is not one shared adapter or ring piece with decoration around it. Each mouth type is its own connector piece with its own passage shape (fissure, chute, twin lobe, terraces, blister), and the kit's socket ring exists only at the joint plane and in the short overlapping sleeve; nothing inside the piece may read as a ring. Consequences: one mesh per type and stance class (more files, no instancing saving across types), the ring size is the only rigid part, each piece carries its own UVs and slots (TT_Earth, TT_Ground). The v1 mouths (presets 1-5, ring-shaped tunnel with boulders around it) are superseded by presets 6-10.

## Grid rules: rectangular footprints, reserved ring, free path (decision 2026-12-19, user + Claude)

Status: **rules only. No piece is built to them yet, nothing is checked in the engine.** The test of the idea is `Docs/blender/caves/cave_grid_test.py` (offline).

Idea (user sketch): every piece keeps a rectangular footprint on a tile grid. The outer tile row is a reserved connector ring, the inner tiles are the content zone (formations, islands).
Connectors are rectangular tile boxes laid between two rings; only the box is axis-aligned, the passage inside is free (angled, bent, sloped). This keeps layout a fit-check without forcing the path onto the axes.

| Rule | Value | Why |
|---|---|---|
| Tile | 4 m | outlet depth is 3.8 m (`back` in the shell JSON) |
| Room footprint | w x d tiles, at least 2 x 2 (2 x 2 = all ring, no content zone); content zone = everything inside the ring | rooms of 6-20 m are 2 x 2 to 5 x 5 |
| Ring | exactly 1 tile, an invisible reservation, **not** separate meshes | entity cap 20 (room 6 -> 14 entities already); no visible adapter ring (see the decision above) |
| Cavity inside the rectangle | rock margin at least 1.5 m to the footprint edge everywhere except at an outlet tile | a neighbour box never meets air; checked in `cave_grid_test.py` |
| Outlets per room | 3 to 5 (fewer when small), plugged by default, on ring edges; slot = edge midpoint, lateral offset -1 / 0 / +1 m | user feedback; the plug (`TT_Cave_OutletPlug`) is replaced by the connector |
| Outlet size | large enough for the largest connector (about 3.9 x 3.6 m); smaller connectors shrink the radius | user feedback |
| Interface yaw | within 25 degrees of the box edge normal (measured earlier: fine to about 25, 38 pinches the neck) | free path angle comes from the bend inside the box, not from the interface |
| Connector box | w x d tiles, chosen per piece; steep diagonals use bigger boxes (2 x 3, 3 x 3); the whole passage plus 1.5 m rock margin lies inside | user decision |
| Mouth box | **3 x 3 tiles (12 x 12 m), user decision 2026-12-19 (option A)**: the scree apron counts as part of the mouth; open end on the inner box edge; the generator clips the mesh to the box (`MOUTH_BOX_W` / `MOUTH_BOX_D`, 0 = off). **A 15-25 degree interface yaw turns the 12 x 12 box into a 14.6-16.5 m footprint, i.e. a 4 x 4 tile reservation** unless the mouth bends inside its own box (not built) | box clip in `cave_mouth.py`; the earlier 3 x 2 box did not hold any mouth |
| Height | grid is plan only; floor z free per socket; slope at most 30 degrees, step at most 0.35 m, at least 3 m of rock between stacked floors | roster section 3 |
| Floors and roofs | still no flat plane; the rectangle is only the footprint | user rule |

Measured against the rules (2026-12-19, staged files in `%TEMP%\shashpul_scratch\`, no engine; script `cave_grid_test.py`, results `grid_test1..4\grid_test.json`):
- **Hall_Lake with 5 outlets does not obey the rules.** Footprint 9 x 8 tiles (36 x 32 m for a 31.8 x 24.7 m shell). Outlets 1, 2, 4, 5 lie 7.5 / 5.0 / 5.0 / 5.7 m from the nearest footprint edge, outside the 4 m ring; outlet 3 is in the ring (2.35 m) but 36 degrees off the edge normal. Angle to the nearest edge normal: 45.0 / 22.4 / 36.3 / 21.6 / 30.2 degrees (only 2 and 4 are within 25). Rock margin away from the outlets: minimum 1.22 m (rule 1.5 m). The generator has to put outlets on the ring edges and grow the cavity to them; it places them round the elliptical outline today.
- **Mouth rock against the 12 x 8 m box, whole mesh above the terrain including the scattered scree in front** (the build reports' "rock width at the lip" only looks at y 0.5 +- 1 m and is narrower; the earlier line here saying 01, 03, 04 fit was wrong): 01 Fissure 7.9 x 11.8, 03 TwinLobe 11.8 x 10.6, 04 Terraces 14.5 x 9.7, 05 Blister 15.6 x 9.8, 10 UnderCutCrawl 15.1 x 11.5; new 02 Teardrop 12.3 x 11.9, 06 Keyhole 13.8 x 8.6, 07 Porch 13.9 x 8.3, 08 DipLens 15.9 x 11.6, 09 Skylight 15.9 x 11.9 (width x depth, m). So no mouth fits yet; the scree apron is what makes them deep and wide. Open decision: a 3 x 3 tile mouth box (12 x 12), or clip the scatter to the box in `cave_mouth.py`.
- Box overlaps: two boxes overlap when five mouths sit on Hall_Lake's five outlets (both runs), because the outlets are crowded on the west side.

## Replacement mouths (2026-12-19, offline, route checked, not seen in the engine)

The user judged 02, 06, 07, 08, 09 weak (all read as round arches from the front). They are replaced, with silhouettes from cave morphology (the user's references: cross-section types bedding-bound ellipse / circle / joint-bound ellipse / joint-bound teardrop, inclined strata, layered overhangs, ragged entrance windows; keyhole = phreatic tube cut by a vadose slot; the web search found keyhole, pit, sinkhole-with-debris-cone, outflow cave and rockshelter, not triangular passages). The old ones stay in `RETIRED_PRESETS` in `cave_mouth.py`, not built. Run: `cave_mouth.py -- <out> grid 20`.

| # | Piece | Class | Idea | route | roof / wall clearance | end section |
|---|---|---|---|---|---|---|
| 02 | Teardrop | C | joint-bound teardrop: round base, narrow leaning crack above, wedged chockstone | 9.7 m, floor 8.0 deg | 2.63 / 0.69 m | 2.7 x 3.4 m |
| 06 | Keyhole | S | tube above a narrow slot cut into its floor | 10.0 m, 8.2 deg | 3.52 / 0.78 m | 2.5 x 3.5 m |
| 07 | Porch | C | rockshelter: wide low wings, taller central dome, passage from the back right corner | 11.4 m, 16.7 deg | 1.67 / 0.70 m | 2.6 x 2.6 m |
| 08 | DipLens | C | bedding-bound ellipse tilted about 35 deg with the strata, ledges along the bedding | 9.5 m, 7.4 deg | 1.65 / 0.73 m | 4.0 x 2.6 m (wider than the 3.9 m outlet) |
| 09 | Skylight | C | collapse window: passage climbs a debris cone, roof hole to the sky, low rock collar | 9.8 m, 24.2 deg | open sky / 1.37 m | 2.8 x 2.3 m |

Kept: 01 Fissure, 03 TwinLobe, 04 Terraces, 05 Blister, 10 UnderCutCrawl. Not yet done for any mouth: flatness measure, the faceted triangle fans on the outer rock (01, 03, 04, 06, 07), the rock-width / box fit above, the 90-degree share for the new five (walls 0.04-0.16; 02, 08, 09 above the 0.11 random value).

## Layout test: 6 rooms, all 10 mouths (2026-12-20, offline Blender, untextured, not in the engine)

Script `cave_grid_layout.py`, spec = room list + rotation (0/90/180/270) + vertical offset per room; output (outside the addon) `C:\Users\nomisum\Documents\Shashpul_cave_grid\`: `cave_grid_layout.blend`, plan / aerial / side renders, per-room renders, `layout_report.json`. Mouths rebuilt with the 12 x 12 clip (28-35k of ~170-240k triangles clipped each). Rooms: Hall_Lake, Bubble, Cleft, Jct_Tri, Bamiyan Travertine, Grotto Sump; Cleft is a 1.2k-triangle stand-in shell, the others are decimated to about 110k. Each mouth takes its own ground height from its outlet (outlet floor minus the mouth's floor offset): ground z ranges from -8.2 to +4.4 m across the layout; mouths sit on all four world sides (W 4, S 3, N 2, E 1).
Result: **0 of 10 mouths satisfy the grid rules** (outlets are not on ring edges, none within 25 degrees of an edge normal), and two mouth pairs overlap in plan (01 Fissure / 07 Porch on Hall_Lake, 04 Terraces / 09 Skylight on Jct_Tri). That is the expected result of the generator not yet putting outlets on the ring edges; the layout mechanics (transforms, heights, all four sides) work.

Open: how the connector rock joins the room rock inside the ring tile (overlap and plug removal, shared material and mask so the seam is not visible); whether grid cells help the unsolved underground culling; layout solver (grid occupancy, box sizes, height check) not written.

**Link layout, six rooms (2026-12-20, offline, untextured, not in the engine).** `cave_grid_layout.py` dispatches to `cave_grid_layout_links.py` when the spec has `links` or `auto_links`: rooms joined by the two-ended Porch link (link11, 12 x 27.8 m, 15 degree bend). Each link reserves its real rotated rectangle, each room its tile rectangle (the room footprint is read from the shell JSON `footprint` when present, else from the bound box). The solver picks outlet pairs for the chain lake, bubble, travertine, tri, sump, cleft (residual limit 25 degrees, polygon overlap limit 2 m2, at least 8 m between two used outlets of one room), puts plugs (9 variants, round robin) on unused outlets, and writes `layout_links_report.json` plus plan / aerial / per-link seam renders. Output outside the addon: `C:\Users\nomisum\Documents\Shashpul_cave_grid\layout_links\` (bay shells, all six rooms) and `layout_links_ring\` (ring-edge shells for lake, bubble, cleft; bay4 shells for travertine, tri, sump because their ring shells did not exist yet).
Result with ring shells: residual yaw per link -0.4 / -5.0 / 0.0 / -3.8 / -7.2 degrees, no rule break, no polygon overlap, link ends N 3 / E 4 / S 1 / W 2. With bay shells (previous run): -0.0 / -0.5 / -1.3 / -0.5 / -4.5, no rule break, no overlap. The solver finds a chain in both; the pair table is NOT better with ring shells (ring outlets are within 25 degrees of an axis, not on it, and a 15 degree bend adds on top): pairs inside the rule, bay / ring: lake-tri 20/20 -> 12/20, lake-travertine 23/25 -> 15/25, lake-sump 20/20 -> 8/20, cleft-sump 12/12 -> 2/12, cleft-travertine 15/15 -> 6/15; pairs involving bubble stay full. Ground: with ring shells the lake / bubble / cleft outlet floors sit 1.7 to 2.0 m above the others (floor z -0.52 to +2.0, room dz up to +2.0); links were built with LINK_DZ 0, so links 1 and 5 join floors at the same height only because the whole room is lifted. A real vertical-offset link is not tested. Not verified: any engine view; seam quality (light bay-wall slivers are still visible beside the lobes, link bay-wall share 19-40 %, above the 3 % target); only the Porch link exists, so all five links are the same piece.
**Link layout with ring shells for all six rooms and one piece per link (2026-12-20, offline, untextured, not in the engine).** Spec `variants` lists link pieces; the solver (`cave_grid_layout_links.py`) picks a piece per link, preferring one not yet used (penalty 8 degrees per reuse) and straight over bent (penalty 5 degrees). Variants: presets 01, 03, 04, 05, 08, 10 straight / left (-15) / right (+15) from `links_v2`, plus 02 Teardrop and 06 Keyhole (`links_v1`, +15 bend only) and 07 Porch (`porch_link11`, +15 only). Rooms: ring shells lake, cleft, tri, travertine, bubble (8.6 x 7.2 m, 4x3 tiles), sump; footprints from the shell JSON. Output `C:\Users\nomisum\Documents\Shashpul_cave_grid\layout_links_ring2\` (report, plan, aerial, 10 seam views).
Result: chain lake-cleft (04 Terraces, straight) -0.2 / cleft-tri (10 UnderCutCrawl) -0.3 / tri-travertine (08 DipLens) -0.2 / travertine-bubble (01 Fissure) +0.2 / lake-sump (05 Blister) -1.8 degrees: five distinct pieces, all straight, no rule break, no polygon overlap, link ends N 3 / E 2 / S 3 / W 2, outlet floor z -1.23 to +0.93 m (room dz up to 1.0 m between neighbours, nothing over 3 m). Pairs inside 25 degrees (any variant incl. +-15 bends, straight only): lake-tri 20/20, 15/20; lake-travertine 25/25, 22/25; lake-sump 15/15, 13/15; bubble-lake 15/15, 14/15; bubble-cleft 9/9, 9/9; bubble-tri 12/12, 12/12; bubble-travertine 14/15, 12/15; bubble-sump 9/9, 7/9; cleft-lake 15/15, 13/15; cleft-tri 12/12, 12/12; cleft-travertine 14/15, 13/15; cleft-sump 8/9, 8/9; travertine-tri 18/20, 14/20; sump-tri 10/12, 7/12; sump-travertine 14/15, 12/15. Not verified: engine view; seam quality (light bay-wall floor slivers still show beside the lobes in the seam views, e.g. link 2 from tri); vertical-offset pieces (all pieces built with dz 0; room lift only); the v1 pieces 02, 06, 07 come from the first link generation and may differ in funnel fill from the v2 pieces; none of this is installed or committed.

## Outlets on the ring (2026-12-20, shell generator, offline)

`SHELL_RING=1` (new default; `SHELL_RING=0` = the old rule) changes `plan_outlets` in `wave2/W2_engine.py` and the footprint written to the shell JSON:
- **Footprint:** whole 4 m tiles round the CAVITY (air plan bounds), not round the shell mesh; per axis the least tile count that leaves 2 m of rock on both sides, the left-over shared in 0.5 m steps (each side stays within the 4 m ring), the shift that gives the most sides a valid outlet wins. JSON key `footprint` (x0, y0, x1, y1, nx, ny, air).
- **Outlet rule (replaces the old "at least 15 degrees OFF the axes" rule, which conflicted with the 25 degree interface tolerance):** the rim point lies 2-4 m from a footprint edge, its heading is within 25 degrees OF that edge's normal, and it keeps 4.2 m from the footprint corners (the bay is 7.6 m wide). One outlet per side first, then more up to 5; two outlets are compatible when their bay rectangles do not touch and, on the same side, they are at least `SHELL_OUTLET_SPACING` apart (default 8 m in ring mode, 5.5 m with `SHELL_RING=0`). A side without a candidate gets a lobe grown out of the rim.
- **Grid bounds fix:** the SDF grid (`Cave2D.bounds()`) now includes the corners of every outlet's funnel bay. On small rooms (Bubble) the old 3.4 m margin cut the outer rind surface at the grid edge: the outer mesh was open, the remesh gave a 6.7k-face skin with volume 0, and the shell body came out with inverted normals while the sleeves were fine.

### Follow-up 2026-12-20: grid growth, bay reach, Bubble (shell generator, offline)

- **Outer skin open at the grid top (Travertine, Sump, Bubble, Cleft).** The SDF grid's z range (`Cave2D.bounds()`: highest ceiling + 2.8 m) is too low where the rind (0.9 m) reaches the top
  face; the marching surface is open there, the voxel remesh of an open mesh has volume 0 and the "shell" is only the void surface (Travertine: 15k tris, volume 0).
  `build_room` (W2_overrides.py) now grows the grid 1.6 m on every face whose rind distance is < 0.35 m and re-evaluates (up to 6 passes; `SHELL_GRID_GROW=0` = off).
  Travertine now: outer vol 1434, shell 800.7 vs void 587.5, 1.52 M tris.
- **Bay reach.** The funnel bay (BAY_R 3.8) is wider than a small room's wall and carves 1-1.5 m beyond the nominal 7.6 m. `SHELL_RING_BAYM` (default 1.5): the bay mouth corners
  (u = +-1.2 x BAY_R, 1 m in front of the rim) must stay 1.5 m inside the footprint. Measured wall-to-edge minimum afterwards: Hall_Lake 2.09, Sump 2.46, Bubble 1.08, Tri 1.25,
  Travertine 1.20, Cleft 0.96 m (the nominal corner underestimates the ragged carve by ~0.3-0.5 m). `SHELL_RING_BAYSTRICT=1` checks the measured reach (1.35 x BAY_R, 1.8 m in front);
  that leaves Bubble 2, Cleft 2, Travertine 3 outlets.
- **Bubble is now 8.6 x 7.2 m** (was 7.2 x 6.2; `SHELL_BUBBLE_WIDE=0` = old size): a 7 m room cannot hold two 7.6 m bays with 1.5 m of rock. Outlets W, S, N (footprint 4 x 3 tiles).
- `cave_grid_test.py` reports two margins: the old one (rays that run into a bay are now left out, they measured the bay) and `wall_edge_min_m` (wall point to footprint edge on all rays except bay throats).

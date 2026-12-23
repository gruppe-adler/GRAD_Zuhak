# Handoff Mistral 2026-12-21 - result

All three jobs done. Nothing committed, no install script run, no layer touched, `wb_resources`/`wb_state` unused.
Temp/staging writes went to the addon `Docs` only (audit, patches) and to `%TEMP%\shashpul_scratch` conventions the
scripts themselves define. The relay copy `Docs/blender/_obsolete/_pycheck_bundle.tmp` is leftover and can be deleted.

## Job 1: powerline routes for the 10 mouthpieces

**Changed**
- `Scripts/WorkbenchGame/GZ_CaveWire.c` (uncompiled, see below): `Adapter_Mouth_` treated like a link in five places:
  `ModelName` (all three `Contains` checks), the plugin's `IsCavePiece`, `GatherPieces` (`Tunnels/Pieces/Adapters/`
  accepted as a cave source), the `RebuildSelection` fallback and the links-first build loop. Everything else unchanged.
- `Docs/blender/caves/cave_wire_routes.py`: rewritten. Rooms are data-driven (`DEFAULT_ROOMS_LIST` of (dir, name) pairs,
  optional `--rooms-list` file, auto-match for `TT_Cave_Shell_<name>_routes.json` convention); a room or mouthpiece is
  only written when its prefab is installed, so the five removed shells never come back. New mouthpiece section:
  `--mouths` glob (default `ring_v*/TT_Cave_Mouthpiece_*.json`), prefers a `cave_route_export.py --link`-exported
  `*_routes.json` (real 1 m samples with ceilings) when present, else synthesizes the route from the build JSON
  (floor points only, `ceil '-'`, normal `0 0 -1`). Piece name = prefab short name (`Adapter_Mouth_<cls>_<NN>_<Name>`).
- `profile/GZ_CaveRoutes.txt`: 10 mouthpiece `PIECE;Adapter_Mouth_<...>;link` blocks with `SOCK;A` (room end, into =
  out of the room), `SOCK;B` (kit ring end, into = back along the piece) and the best-stance `ROUTE;A;B;<stance>;<len>`
  spliced in. Now 51 pieces (30 links, 11 rooms, 10 mouths), no removed shell. Durable copy updated:
  `Documents\Shashpul_cave_grid\engine_test1\GZ_CaveRoutes.txt`.

**Decision to know about**: the far (ring) end of a mouthpiece is a kit ring, and the wire run simply ENDS there.
I did NOT add the tunnel kit's two cable spots (+-0.725 m, 1.68 m up, `ts_rooms.py` conventions): `GZ_CaveWire` builds
its hook points from live traces along the route, and pinning kit-ring cable geometry into the cave wire path was not
cheap. If the wire should visually dock onto the kit ring's two cables, that is a follow-up in `BuildLinkRuns`/`JoinedLink`.

**Checked / how**
- Route data of the 10 mouthpieces read from the build JSONs (`ring_v6`, with `ring_v7` superseding Terraces C 04 and
  Blister P 05): socket positions/into, `routes.{S|C|P}.path_exists / route_length_m / route_xyz`, best stance = first of
  S, C, P with a path. Stance/length/sample blocks assembled exactly as the exporter's format defines.
- File counts verified with grep: 51 `PIECE` lines, 10 `Adapter_Mouth_` pieces, zero removed-shell names.
- `cave_wire_routes.py` passes `python -I -m py_compile` (relayed copy; the local machine has no Python).

**Unverified / not done**
- `GZ_CaveWire.c` is NOT compiled (you compile in the Script Editor). Until then nothing about wires is proven.
- No mouthpiece has been placed next to a room in the engine, so the wire-over-a-mouthpiece path is untested. Expect the
  wire to reach the room outlet bay and run to the ring end; the ring end has no ceiling samples (ceil '-') by design.
- The routes file was NOT regenerated end to end (no Python on your machine): the pre-existing content was script-written
  by Claude the same day, and I spliced the mouthpiece blocks in the same format. Re-run
  `python -I Docs/blender/caves/cave_wire_routes.py` once (it is idempotent and data-driven) to get a fully
  script-generated file, ideally after the four new shells are installed.

## Job 2: mouthpieces (and Hall_Lake_Dressed) in the cave kit catalog

**Changed**
- `Scripts/WorkbenchGame/GZ/GZ_CaveCatalog.c`: new `KIND_MOUTH` (=3) and `MOUTH` line parsing (variant = classes field =
  ring class S/C/P). `ShortName` strips `Adapter_Mouth_`. Uncompiled (see below).
- `Scripts/WorkbenchGame/GZ/GZ_CaveBuildTool.c`: `TYPE_MOUTH`; outlets offer Links / Mouths / Plugs; a mouth has ONE
  connecting end (socket A = room end, "room end on the outlet"), its far (ring) end is NOT offered as a node and an
  outlet occupied by a mouth's A counts as joined; `FootQuad` includes mouths; type page "Mouths"; last-mouth memory in
  `SelectInitial`/`PlaceSelected`; hints and menu text. Uncompiled.
- `Docs/blender/caves/cave_catalog_export.py`: rewritten. Rooms = the INSTALLED shell prefabs
  (`glob Prefabs/Tunnels/Caves/Shells/Cave_Shell_*.et`), json found via the (dir, name) list, the
  `TT_Cave_Shell_<name>_shellgen.json` convention, or the derived-variant fallback (Hall_Lake_Dressed copies
  Hall_Lake's footprint/outlets, same xob). New `MOUTH` section (only installed `Adapter_Mouth_*` prefabs), `prefab_of`
  extended to `Pieces/Adapters`. Removed shells have no prefab, so they can never be written again.
- `profile/GZ_CaveCatalog.txt`: `Hall_Lake_Dressed` ROOM block (prefab GUID {16FD6A59C0FD8BF5}, Hall_Lake's outlets,
  verified same xob) inserted after Hall_Lake; 10 MOUTH blocks with SOCK A/B after the Link_10 block. Counts now
  12 ROOM, 30 LINK, 10 MOUTH, 9 PLUG. Durable copy updated in `engine_test1`.
  Note: 12 rooms, not 11, because Hall_Lake_Dressed was added on top of the 16-minus-5 = 11 shells.

**Checked / how**
- All 10 mouthpiece prefab GUIDs read from the `Adapter_Mouth_*.et.meta` files and written into the blocks.
- Hall_Lake_Dressed verified to reference the same xob as Hall_Lake (`.et` text), outlets copied 1:1 from Hall_Lake's
  catalog lines.
- Counts verified with grep (ROOM/LINK/MOUTH/PLUG line counts, GUID presence).
- `cave_catalog_export.py` passes `python -I -m py_compile`.

**Unverified**
- Tool code uncompiled (you compile). Placing a mouthpiece in the GZ tool (type page "Mouths", attach on a free room
  outlet, socket anti-parallel like a link) is NOT engine-tested. The four new shells are not installed yet; after you
  install them, re-run `python -I Docs/blender/caves/cave_catalog_export.py` (and the routes exporter) and they appear
  with no code change.

## Job 3: old install scripts with dead prefab paths

**Changed**
- `Docs/blender/_script_audit_2026-12-21.md`: the full audit table (script / purpose / useful / dead path or dead piece)
  for every grep hit under `Docs/blender`, plus the classification rules and what was deliberately not patched.
- Patched to the post-rename paths (details in the audit): `caves/cave_finish.py`, `caves/wave2/W2_finish.py`,
  `tunnelkit_finish.py`, `tunnelkit_finish_cp.py` (all via a shared `prefab_target()` model-name -> typed-folder mapping),
  `caves/cave_shell_install.py`, `caves/cave_wirehook_install.py`, `coalmine/coalmine_install.py`,
  `coalmine/verify_install.py`, `props/build_bamiyan_props.py`, `tunnel_support/ts_install.py`, `ts_wb.py`,
  `ts_rollout.py` (folder constants only; piece-name remap in the rollout noted as not done).
- Moved to `Docs/blender/_obsolete/` (NOT deleted): `caves/add_cave_water.py`, `caves/fix_openings.py`,
  `caves/cave_dripstone_room.py`, `caves/cave_kit_port_check.py`, and the whole `caves/newrooms/NR_*.py` set (14 files).
  All serve only removed pieces (old single-piece caves, removed shells, the TT_CaveTest1 port check).

**Checked / how**
- Classification grounded in: `Prefabs/Tunnels/TT/` no longer exists (ls), the rename map CSV (277 lines), the removal
  docs (`CaveOldRemoval_2026-12-20.md`, `Deprecated_2026-12-20.md`), and per-file reads of every patched script.
- `cave_wire_routes.py`, `cave_catalog_export.py`, `cave_finish.py`, `tunnelkit_finish.py` pass
  `python -I -m py_compile` (on relayed copies; your machine has no usable Python from my shell, so the other patched
  scripts were verified line-by-line with grep after each change instead; they contain the identical helper that
  compiles, or single-line string replacements).
- Claude's files untouched: `GZ_TunnelSnapTool.c`, `GZ_TunnelCatalog.c`, `W2_assets*.py`, `cave_shell_gen.py`,
  `shashpul_scratch\levels\`, `cave_mouthpiece_install.py`, `cave_probe_install.py`, `cave_et5_install.py` (read and
  reported: cave_et5 still writes `Prefabs/Tunnels/TT/` and lists 5 removed shells among its MODELS).

**Unverified / not done**
- No install script was run (per the handoff rules), so no patched installer has been exercised. `rock_install.py`,
  `install_tunnel_cliffs.py`, `swap_placed.py`, `fit_probes.py`, `CL_install*.py`, `entrance_fixes/*`,
  `cave_island*_install.py`, `cave_et1/2/3_install.py`, `tt_to_building.py` were left as one-shot history with dead
  paths, each with the reason in the audit table.
- `tunnel_support/ts_rollout.py` still references `TT_`-prefixed piece names in its generated Sup prefabs (folder
  constants were fixed); rerunning it would need a per-piece name remap first. The support kit is installed, so I left it.

## What you should do next

1. Compile in the Script Editor: `GZ_CaveWire.c`, `GZ_CaveCatalog.c`, `GZ_CaveBuildTool.c` (nothing else in Scripts changed).
2. In the GZ cave build tool: "Reload cave catalog" (or reopen the tool) so the mouthpieces and Hall_Lake_Dressed appear.
3. Place one mouthpiece on a free room outlet, then rebuild wires (or place the next cave piece, which calls the wire
   generator) and check the log: the `no route data for 'Adapter_Mouth_...'` line should be gone and a wire should run
   to the ring end.
4. After installing the four new shells (Hall_Tiers, Hall_Gallery, Shaft_Shelves, Hall_Undercut), re-run
   `python -I Docs/blender/caves/cave_catalog_export.py` and `python -I Docs/blender/caves/cave_wire_routes.py`; both
   are data-driven and will pick them up (rooms-list lines or the model-name convention, plus the installed prefab).
5. Delete `Docs/blender/_obsolete/_pycheck_bundle.tmp` (relay copy for the syntax check) whenever you like.

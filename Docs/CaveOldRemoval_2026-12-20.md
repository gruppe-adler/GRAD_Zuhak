# Old single-piece caves removed from the addon (2026-12-20)

Done with Workbench closed. Nothing committed. Not yet checked in Workbench (see "To verify").

## What was removed

27 old single-piece cave prefabs, taken out of the world and out of the addon:

- 24 x `TT_Cave_*`: Chamber_Bubble, Chamber_Cleft, Crawl_Rubble, Grotto_Crawl, Grotto_NuttyPutty, Grotto_Sump,
  Hall_Lake, Hall_ThreeTier, Hall_TwoLevel, Jct_Island, Jct_Tri, Ledge_Cascade, Ledge_Collapse, Ledge_Switchback,
  Pass_Crack, Pass_Flooded, Pass_GalleryCrawl, Pass_Meander, Pass_SqueezeC, Pass_SqueezeP, Room_CrawlSlab,
  Room_Grotto, Room_Pillars, Room_SwimThrough
- 3 x `TT_Brk_*`: Breakthrough, Cutting, Hole

How "old" was decided: the prefab's mesh is `Assets/Tunnels/Cave/TT_<Name>.xob` (single piece). The new generation
uses `Assets/Tunnels/Cave/Modular/TT_Cave_Shell_*.xob` and prefabs named `TT_Cave_Shell_*`, `TT_Cave_Link_*`,
`TT_Cave_Plug_*`. Names do **not** collide (the earlier handoff worry was unfounded): `TT_Cave_Hall_Lake` is old,
`TT_Cave_Shell_Hall_Lake` is new.

- `worlds/gradzuhak_Layers/tunnel.layer`: 36 entity instances removed (1773 -> 1615 lines, braces balanced). No other
  layer or world referenced them.
- 452 files moved out of the addon: the prefabs and metas, old `.xob/.fbx/.txo`, `_MASK` and `_NMO` textures
  (`.edds/.tif`), `_info.json`, 30 `.emat` in `Assets/Tunnels/Cave/Data`, and 23 `TT_Pow_Cave_*` room models in
  `Assets/Tunnels/TT/Support/Rooms`. Only files used by nothing else were taken (GUID reference check).

## Where it went (restore from here)

`C:\Users\nomisum\AppData\Local\Temp\shashpul_scratch\removed_old_caves\` with the same relative paths as in the
addon. `worlds\gradzuhak_Layers\tunnel.layer` in that folder is the layer as it was before the edit.
The uncommitted old Hall_Lake work (`TT_Cave_Hall_Lake_NMO.*`, modified emat/fbx/xob/MASK) is in there too.
Tracked files are also in git history. To restore: copy the folder content back over the addon, with Workbench closed.

## Deliberately kept

- `TT_Statue_GruppeAdler` and `TT_NuttyPutty_Diagram.edds` (user decision, NuttyPutty easter egg).
- `TT_Pow_Cave_Hall_Lake` (used by `TT_Cave_Shell_Hall_Lake` and `_Dressed`), `TT_Cave_WaterPlane(_Rect)`, `TT_Pow_Lamp`.
- Everything in `Modular/`, `Islands/`, `Mouths/`, all `TT_Bamiyan_*` (single-piece too, but the handoff said leave them),
  and the Tunnel kit (`TT_C_*`, `TT_Room_*`, `TT_P_*`, `TT_Trans_*`).

## Side effects

- `Scripts/WorkbenchGame/GZ_CaveWireTest.c:9` now points at `TT_Cave_Shell_Hall_Lake.et` (was the removed old
  Hall_Lake). Not compiled.
- `Docs/blender/caves/cave_shell_install.py` (line 123) reads the old `TT_Cave_Hall_Lake.xob` GUID as a template.
  Already run for the gen2 shells; a rerun needs that file restored first.
- Docs and old backups still mention the old names; that is history, not edited.

## To verify (not done)

- Open Workbench, load the world: `console.log` should have no `Failed to load` / `Wrong GUID` for `TT_Cave_` or
  `TT_Brk_`. Let it rebuild resources (`rebuild`), then check the Resource Browser has no leftovers.
- Recompile scripts (also pending from `GZ_CaveWire`).
- Look at the former cave positions in `tunnel.layer`: the entries and tunnel pieces next to them may now open into
  nothing. The removed rooms were mostly inside the mine/tunnel network, so check the connections.

## Not done: rename and sort the prefab library

Requested: drop the `TT_` prefix and sort prefabs into subfolders by type (tunnels, rooms, caves, ...).
Not started, waiting for the layout OK. Constraints found:

- Name-prefix logic in `GZ_TunnelCatalog.c` (`TT_C_`, `TT_P_`, `TT_Trans_`, `TT_Adapter_`), `GZ_TunnelConnect.c`
  (`TT_Curve_5`), `GZ_TunnelGrower.c` (`TT_Straight_1/2`), `GZ_TunnelSnapTool.c` (`TT_Adapter_Cave`),
  `GZ_CaveWire.c` (`TT_Cave_Shell_`, `TT_Cave_Link_`, `TT_Cave_Plug_`), `GZ_CaveCatalog.c`.
- 31 Blender/install scripts under `Docs/blender` build prefab names or paths.
- 179 prefabs in `Prefabs/Tunnels/TT` (+114 in `Support/Pieces`); 228 prefabs reference each other. GUIDs survive a
  move, so placed instances stay valid; path hints in scripts and prefabs need updating.
- Proposed layout: `Prefabs/Tunnels/{Tunnels,Entries,Rooms,Caves/{Shells,Links,Plugs,Rooms},Support,Probes,Test}`,
  prefab names without `TT_`, models and materials keep their names.

## Second round (same night): Drip rooms and Bamiyan caves

The big `TT_Room_Drip_E` (about 28 x 115 x 21 m, water) was still placed, twice (`tunnel.layer` and `default.layer`).
The handoff had listed `TT_Room_*` and `TT_Bamiyan_*` as "do not touch"; the user then asked for all old caves to go.

- Removed prefabs (10): `TT_Room_Drip_A` to `E`, `TT_Bamiyan_Chamber_Breakdown`, `_Grotto_Travertine`, `_Hall_Sanctuary`,
  `_Pass_FaultSlot`, `_Pass_Karez`. Same removal as round one: 13 instances (12 `tunnel.layer`, 1 `default.layer`),
  158 files moved, layer backups included.
- Also moved as exclusive to them: their `.xob/.fbx/.txo/_MASK`, 10 `.emat`, 20 `TT_Pow_*` room files,
  `Cave_Gravel_{BCR,NMO}` textures and `TT_Cave_WaterPlane_Rect.et`. `THIRD_PARTY_TEXTURES.md` row for `Cave_Gravel` annotated.
- Location: `C:\Users\nomisum\AppData\Local\Temp\shashpul_scratch\removed_old_caves2\` (same relative paths).
- Kept: `TT_Bamiyan_Karez_Wellhead_Entrance` (surface entrance prop, not a cave), the other `TT_Room_*` (furnished
  rooms of the tunnel kit), `TT_Cave_WaterPlane`, `TT_Pow_Lamp`.
- Checked after: no layer, prefab, asset or script references any moved GUID. Not yet loaded in Workbench.

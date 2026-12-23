# Result: drag a cable waypoint and re-string the run (GZ cable kit, key T)

Task file: `Docs/Handoff_Mistral_2026-12-21_cable_anchors.md`. All changes 2026-12-21, NOT compiled, NOT seen
in the engine. Backup: `Scripts/WorkbenchGame/GZ/GZ_CableKit.c.bak`.

## What changed

`Scripts/WorkbenchGame/GZ/GZ_CableKit.c` only (no `GZ_CaveWire.c` / `GZ_Tool.c` change needed):

- `ReStringSelectedRun()` (new, called from `OnKeyPressEvent`): the rings are the anchors.
  1. Finds the run owner from the selection exactly like `DeleteSelectedRun` does (prefix `GZW_path`, first
     `_` after it).
  2. `ScanWires` over all editor entities; everything of that run (cable `.._0` / `.._0s<i>`, ring `.._0h<i>`,
     pin `.._0p<i>`) goes into the kill list.
  3. Ring positions are read through `m_API.SourceToEntity(w).GetOrigin()` - i.e. wherever the user has
     dragged the ring with the gizmo - and kept in waypoint order by the index `<i>` (insertion sort, index
     gaps allowed). Old pin positions are ignored; `StringRun` recomputes pins via `MakeHook`.
  4. Fewer than two rings: nothing is changed, the HUD says so.
  5. Delete + `StringRun` under the SAME run name inside ONE `BeginEntityAction/EndEntityAction`
     ("GZ cable kit: re-string"), so one undo should restore the old run.
- Key **T** (`KeyCode.KC_T`) in `OnKeyPressEvent`. T is unused in the Cable kit; `KC_T` appears elsewhere
  only in `GZ_CaveBuildTool.c` (cave kit, per-kit keys) and is not among the forbidden X/Q/W/E/R/V. The HUD
  strip and the file header now list "T: re-string selected run".
- New log line: `cable kit: re-strung <owner> through N rings (deleted M, made K cables)`.
- Nothing removed, renamed or switched off. The optional "delete a single ring and re-string without it"
  was NOT built (no key was free to request; ask if wanted - it is a small addition inside the same
  structure).

## What I could not verify (cannot compile)

- `SourceToEntity` on a just-dragged ring returning the dragged world position (the pattern is the codebase's
  own: `GZ_CanalTool.c:434`, and `MakeHook` itself uses `SourceToEntity` + `GetWorldTransform`). If the
  position comes back stale, the re-stringed run will use the pre-drag spot: say so and we read the
  transform from the entity source instead.
- Nested entity actions: `StringRun`/`MakeRun` can itself open a short action in its one-entity-per-span
  fallback (readback mismatch). If nested `BeginEntityAction` asserts, undo may come in two steps there.
- One-undo behaviour of the combined action (editor-side, untestable from script).
- Engine calls verified against this addon's own scripts only (`ToInt` in `GZ_TunnelCatalog.c`, string
  helpers in `GZ_CaveWire.c`), not against the game's scripts.

## Also checked, not fixed (per task)

- **One entity per span**: such a run re-strings the same way (all `.._0s<i>` entities match the owner
  prefix and are deleted; the new run is built under whatever `m_Cfg.m_bOneEntity` is now, so the shape
  is the same, the entity layout may change). Unverified: whether that matters for the user.
- **Ring orientation after re-stringing**: `MakeHook` yaws the ring from the run direction (yaw only) and
  turns the pin to the rock; the dragged ring's own rotation is replaced on rebuild, so the ring stays
  vertical (yaw only). Not verifiable without the engine.

## Test list for the user (compile first in the Script Editor)

1. Kit Cable: click 3+ waypoints, Space: a run strings (`GZW_pathN_*`).
2. Select any entity of the run, press **T**: HUD "re-strung pathN (...)", log line in the console,
   run looks identical.
3. Drag a MIDDLE ring somewhere else with the gizmo, select any part of the run, press **T**:
   the cable re-strings through the moved ring; the pins near it are recomputed.
4. Undo (Ctrl+Z) once: the old run (old ring position included) should come back.
5. Drag a ring so only ONE ring would remain after a hypothetical delete - not applicable; instead:
   select a non-cable entity (e.g. a tunnel piece), press **T**: HUD "the selection is not a hand-laid
   cable", nothing changes.
6. While waypoints are being placed (before Space), press **T**: should still work on the selection,
   the placed waypoint list is untouched by it.

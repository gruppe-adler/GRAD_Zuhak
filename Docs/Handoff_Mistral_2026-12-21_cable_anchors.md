# Task: drag a cable waypoint and re-string the run (GZ tool, kit "Cable")

Repository: this addon (GRAD Zuhak). Read `CLAUDE.md` and `AGENTS.md` first.

## Decisions already made (do not change)

- **Powerlines are never placed automatically.** The user clicks every waypoint. No routing, no path finding, no
  default anchors written when a piece is built, no hooks added or moved by the tool on its own.
- The auto-build switches stay in the code and stay **off** by default.

## What exists

- `Scripts/WorkbenchGame/GZ/GZ_CableKit.c`: click waypoints, Space strings, Backspace undoes or deletes a selected run.
- `Scripts/WorkbenchGame/GZ_CaveWire.c`: `StringRun`, `PreviewSpan`, `ScanWires`, `DeleteOwned`, `MakeRun`, `MakeHook`.
- A strung run is already made of ordinary entities, so **the rings are the anchors**:
  - cable: `GZW_path<n>_0` (or `GZW_path<n>_0s<i>` when it falls back to one entity per span)
  - ring at waypoint i: `GZW_path<n>_0h<i>`
  - pin at waypoint i: `GZW_path<n>_0p<i>`

No new prefab and no new anchor entity are needed.

## To build

In the Cable kit: the user drags one or more rings with the normal editor gizmo, selects any part of that run and
presses one key to re-string it.

1. Find the run name from the selection (as `DeleteSelectedRun` does).
2. Read the positions of its rings, ordered by the index `<i>`. Indices can have gaps.
3. Delete the run, then `StringRun` through those positions under the same run name. New pins are computed by
   `MakeHook`; the old pin positions are ignored.
4. Fewer than two rings: change nothing and say so in the HUD line.
5. One editor action if possible, so that one undo restores the old run.

Key: **T**. Never use X, Q, W, E, R or V (editor shortcuts). Check that T is free in `GZ_Tool.c` and in the editor, and
name the key you used in the HUD text.

Optional, only if small: delete a selected ring and re-string the run without it.

## Also check and report (do not fix unasked)

- Can a run made while "one entity per span" is active be re-strung the same way?
- Does the ring stay vertical after re-stringing (yaw only, the pin turns to the rock)?

## Rules

- Do not commit. Do not remove or rename existing settings, buttons or log lines.
- Touch only `GZ_CableKit.c`, and `GZ_CaveWire.c` / `GZ_Tool.c` where really needed. Keep a `.bak` of what you change
  (non-resource extension).
- Do **not** touch `GZ_CaveDeco.c`, `GZ_CaveDecoAssets.c` or anything under `Prefabs/Tunnels/Caves/` and
  `Assets/Tunnels/Cave/`: that work is in progress elsewhere.
- You cannot compile. The user compiles in the Script Editor. Check braces and names, and verify every engine call
  against the game's own scripts, not the online documentation. `GZ_CaveDeco.c` is new and not yet compiled, so a
  compile error there is not yours.

## Done when

Write `Docs/Handoff_Mistral_2026-12-21_cable_anchors_result.md`: what changed (file and function), the key, what you
could not verify, and a short test list for the user (string a run, drag a middle ring, press the key, undo).

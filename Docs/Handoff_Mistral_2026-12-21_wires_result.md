# Wires result notes, Mistral, 2026-12-21

Handoff: `Docs/Handoff_Mistral_2026-12-21_wires.md`. Status at the time of writing: **Job A and Job C are coded but NOT
compiled and NOT seen in the engine. Job B is prepared (install scripts) but NOT applied to any prefab yet** (per the
handoff: the generated lines are verified first, then the cable models go).

## What changed

### `Scripts/WorkbenchGame/GZ_CaveWire.c` (not compiled)
- Tunnel corridors (`<piece>_Sup / _SupL / _SupLamp / _SupLampL`) and tunnel rooms (`Room`, `Room_Aid` .. `Room_Sleeping`)
  are now wired pieces, like the cave pieces. **No route file**: the routes are traced at runtime.
  - Corridor: its two PATH sockets come from the tunnel catalog (`$profile:GZ_TunnelCatalog_TT.txt`, loaded, never rebuilt
    here); a goal-guided corridor follower (`FollowCorridor`) walks the piece joint A -> joint B (wall rays to recentre,
    floor ray each step, headroom check); the cable runs along one wall (side 0 = `_Sup`/`_SupLamp` = right seen from the
    piece's origin, `_SupL`/`_SupLampL` = left; a plugin setting swaps them if the convention turns out flipped), pulled
    in where a neck's wall is closer than `CABLE_X`. Joints are pinned exactly to the old cable's convention
    (1.68 m up, 0.725 m off the middle; both plugin settings). A `_SupLamp` piece gets a hook at the lamp's station so
    the `TT_Sup_Lamp` feed (which stays) meets the line.
  - Room: every outlet gets BOTH cable spots (the two walls' junction spots, same convention) joined by a hop over the
    doorframe arch (ceiling-hooked), and the line is chained through the room's `Pow_Lamp` children in nearest-first
    order per outlet (their feed goes away with the `TT_Pow_<room>` cable model, so the line reaches them).
  - New shared machinery: `RunsFromAnchors` (3D anchor polyline -> nodes -> hooks -> runs, with the Climb spacing of
    rule 3 on wall-to-ceiling climbs), `AnchorHook` (wall toward the cable side, else ceiling, else any surface near),
    `SubdivideNodes` (rock and clearance subdivision), `AssembleRuns` (also used by the cave `BuildRuns` now, which was
    otherwise untouched).
- Routing rules (Job C), thresholds all plugin settings:
  - rule 1, never across an opening: `CountRuleViolations` tests every sagged span against every socket of every piece
    near (within Opening radius of the socket's middle, at its plane, below the head clearance); a crossing span is
    rerouted over the arch (a hook above the opening), what cannot be rerouted is counted and logged.
  - rule 2, never in the way: the lowest sagged point of every span is measured over the floor below it; below the
    clearance it gets a subdivision hook (pulled up toward the needed height first). A passage whose own ceiling is
    lower than the clearance is exempt (the line is tight at the ceiling / wall corner).
  - Per piece the log now reports `spans across openings N (rerouted M), below clearance K` in addition to the old lines
    (all old logs and settings kept).
- New plugin settings: Tunnels on/off, cable side swap, Joint height, Joint offset, Head clearance standing / crouch /
  prone / tunnel, Slack clearance, Opening radius, Climb spacing. `TakeSettings` clamps them like the old ones.

### `Scripts/WorkbenchGame/EoHTunnelGen/GZ_TunnelSnapTool.c` (not compiled)
- `CaveWireHook` now classifies timbered tunnel corridors as kind 1 (link) and tunnel rooms as kind 0 (room), in
  addition to the cave names; the path-build loop calls it for those names too (corridors before rooms).

### `Scripts/WorkbenchGame/EoHTunnelGen/GZ_TunnelGenPlugin.c` (not compiled)
- New setting "Hang powerline wires ... on the placed timbered pieces and tunnel rooms" (Output category, default on):
  after the placement loop the generator invokes `GZ_CaveHook.s_OnPieceBuilt` per created piece (corridors first, rooms
  after), the same hook the cave kit uses. Plain corridor pieces get no wire (they never had a cable model).

### `Docs/blender/tunnel_support/ts_install.py`, `ts_rollout.py`, `ts_rooms.py` (python, not run)
- All three leave the built-in cable models and cable children out unless `TS_CABLES=1` is set (default: off). Frames,
  wall detail, lamps, power box, collapse states are installed as before.
- `ts_rooms.py install` additionally writes the lamp arms as a `TT_Arms_<room>` child when `lamp_arms.py` has put
  `staging/rooms/TT_Arms_<room>.fbx` there, and finds the room prefabs at their current path
  (`Prefabs/Tunnels/Rooms/Room*.et`, name mapping `TT_Room_X` -> `Room_X`).

### `Docs/blender/tunnel_support/README.md`
- New section "No built-in cables any more (2026-12-21)" documenting the flag, the lamp-arm workflow and the check below.

## What is verified and how
- **Lamp positions**: all 14 room prefabs' `Pow_Lamp` coords compared numerically against
  `staging/rooms/rooms.json` (`TT_Room*` keys): 21 lamps, all positions match exactly. (Static text comparison with jq,
  2026-12-21.) The arms themselves are built by `lamp_arms.py` in Blender; its `LAMP` lines must say 2 arm parts per
  lamp, and every lamp must sit on its arm (one Hall_Lake lamp was 25 cm below its arm - that check is part of the
  Blender run, not done here).
- **Cable child inventory** (for Job B): `grep` over `Prefabs/Tunnels`: 113 `_Sup*` piece prefabs reference
  `TT_Sup_Wire*`/`TT_Sup_WireL*`, all 15 `Rooms/Room*.et` reference `TT_Pow_*`, `Sup_Demo.et` references the wire
  prefabs, `Sup_Wire_Straight_4.et` / `Sup_Wire_Turn90.et` are the cable models as prefabs. Layers were NOT yet grepped
  for these (open).
- **EnfusionScript**: brace balance of the edited files checked mechanically; API usage kept to the patterns already in
  the codebase. **Not compiled**: the Workbench Script Editor compile is still to be done by the user.

## Not done / open
1. **Compile** all three `.c` changes in the Script Editor and check `script.log` (the user does this).
2. **Engine check** (the done-when list): place `Cave_Shell_Travertine`, `Cave_Shell_Hall_Lake`, one room, one turn
   (`Turn90_*_Sup*`), one crouch piece; the log must report `spans across openings 0 ... below clearance 0` per piece;
   look at the wires: the lamp feeds must meet the line, the joint pins must line up between pieces and rooms.
3. **The corridor cable side convention** (`RightOf`) is inferred from the Blender -> Enfusion axis mapping, not proven in
   the engine. If the cable comes out on the wrong wall, tick "Tunnels: swap the cable wall" (no recompile needed).
4. `Adapter_Mouth_S_06_Keyhole`: the wire the log shows on it (8 spans) is now measured against the routing rules
   (crossing + clearance counters); re-check after compile, when a piece is placed again.
5. `PowerlineEntity` per-cable sag: NOT checked (needs the base game scripts); the rules assume `m_fSagDip` as before and
   shape slack with extra points where needed.
6. **Job B proper** (after 1-3 pass): remove the cable children from the 113 `_Sup*` prefabs, `Sup_Demo.et` and the 15
   `Room*.et` (keeping every GUID, lamp, box, frames, detail, collapse state, and keeping `_SupL`/`_SupLampL` as they
   are); run `lamp_arms.py` per room (15 runs, commands in the README) and `ts_rooms.py install`; grep `.et` AND
   `worlds/gradzuhak_Layers/*.layer` for the wire models before moving them (FBX, xob, meta) to
   `Documents\Shashpul_deprecated\2026-12-21\` with the same relative paths; then `wb_resources rebuild`.
7. Cave pieces: no route-file changes (Claude's `cave_wire_routes.py` keeps `GZ_CaveRoutes.txt`); nothing of Claude's
   in-progress files (`TT_Cave_Shell_*`, `shashpul_scratch`) or the two Hall_Lake prefabs was touched.

## Claude's pre-compile check (2026-12-21)
- `GZ_TunnelGenPlugin.c`: `wired` was declared twice (int counter, then a piece def inside its loop); the def is now `wiredDef`.
- Ternaries (`a ? b : c`) replaced by `if` in `GZ_CaveWire.c` and `GZ_TunnelGenPlugin.c`.
- Checked by script: no other redeclaration in nested scopes, braces balanced, no undeclared members. Still **not compiled**.
- "One crouch piece" in the done-when list: there are no timbered crouch corridors; use a `C_` mouthpiece instead.

## Bug fix: placement tools rendered their HUD/menu text twice (2026-12-21, not compiled)
- **Cause**: both placement tools draw every text twice, the second copy 0.7 px apart (`BOLD_OFFSET`), to fake bold
  (the engine's debug text has no bold). On high-DPI screens the sub-pixel offset is scaled up, so the HUD line and
  every chip of the menu strip show as two clearly offset copies (user screenshot confirmed: two identical lines,
  one shifted right and down). Only visible on the menu/strip, which is reached via the keybinds (N, Up/Down etc.).
- **Fix** (draw once, no more second copy) in two files, backups `*.c.bak` next to them:
  - `Scripts/WorkbenchGame/EoHTunnelGen/GZ_TunnelSnapTool.c`: `m_HudBold` field, its creation, the three
    `m_HudBold = null` lines, the bold `SetText` in `SetHud`, the second `Create` in `AddBold`, `BOLD_OFFSET` removed.
  - `Scripts/WorkbenchGame/GZ/GZ_CaveBuildTool.c`: the same six spots.
- **Verified**: no `m_HudBold` / `BOLD_OFFSET` references left (grep), braces balanced in both files (awk),
  CRLF endings kept in the snap tool, LF kept in the cave tool. **Not compiled** — compile both in the Script
  Editor like the wire changes; nothing else in the files was touched.
- No other files use the trick (`grep BOLD_OFFSET` over `Scripts/WorkbenchGame` finds nothing else).

## Bug fix part 2: strip chips slid into each other (2026-12-21, not compiled)
- The user reported the placement-tool UI (the strip, reached via the keybinds) not only drew doubled but the labels
  ran into each other. Measured from the user's screenshot (pixel analysis, HUD line of known content, 173 chars,
  rendered 2127 px wide): the engine's debug font advances ~12.3 px per character at size 13 (letter-spaced /
  proportional), while the strip layout assumed `STRIP_CHAR_W = 7.4`. Every chip's box was therefore ~40 % too
  narrow and the next chip started inside the previous label; with `STRIP_ROW_H = 19` and real chip boxes up to
  ~21 px tall the rows also grew into each other (the KEY row in the screenshot is one solid 560 px slab).
- **Fix** (same three strip tools, backups `*.c.bak` next to them):
  `STRIP_CHAR_W` 7.4 -> 12.0 and `STRIP_ROW_H` 19 -> 26 in `EoHTunnelGen/GZ_TunnelSnapTool.c`,
  `GZ/GZ_CaveBuildTool.c` and `Canal/GZ_CanalTool.c`.
- **Verified**: no other `7.4` references (grep), braces balanced in all three files, line endings unchanged
  (CRLF snap tool, LF the other two). **Not compiled** — compile together with the bold fix.
- After compiling, check: chips now have visible gaps, rows are separate, the wrap to a new row happens earlier
  (correct, the old limit assumed narrow text). If the pitch is still off on your screen (DPI scaling may shift
  it), `STRIP_CHAR_W` is a single constant per file to tune.

## Bug fix part 3: two wires in one adapter (2026-12-21, not compiled)
- **Cause (inferred, engine check pending)**: a joint is shared by two pieces and each piece ends its OWN wire run
  at the joint pin (`PinSpot`, CABLE_X/CABLE_Z convention). The pin is derived from the piece's walk direction and
  its cable side, so when the two neighbours do not derive the exact same pin (walk direction at the joint, side
  convention, mirrored placement) their two wire ends sit apart and the joint's adapter shows TWO wires.
- **Fix** in `Scripts/WorkbenchGame/GZ_CaveWire.c` (backup `GZ_CaveWire.c.bak2`): new `SnapJointPin(cable, idx, mine)` —
  after pinning, both ends of a corridor piece's cable are snapped onto the nearest end point of ANOTHER piece's
  wire (wire entity origins, hook mesh origins, and cable Start/EndPoint read back from the Cables container,
  within 0.8 m). Whichever of the two neighbours is placed later snaps onto the earlier one, so the pair meets in
  one point. Logs per joint: "continuous", "snapped ... N m away (two wires would have shown here)", or
  "no neighbour wire yet (snaps when the neighbour is placed)".
- **Verified**: braces balanced, no other file touched. **Not compiled** — compile with the rest; then place a
  corridor chain and check the log lines at the joints. If a joint still shows two wires, the log now says which
  joint and how far apart the ends were.

## Wire glow (2026-12-21): fixed by the user, not by us
- The wires' foggy glow in the dark tunnel was fog, not skylight: the user ticked "disable fog" and that removed it.
  The wire material `Assets/Tunnels/Cave/Modular/TT_Cave_Wire.emat` is UNCHANGED (an edit that darkened Diffuse /
  SpecularMul was rejected and was NOT applied; no `.bak` was created either).

## Compile fix (2026-12-21)
- `SnapJointPin` first used non-existent APIs; the compile errors at GZ_CaveWire.c(1934-1937) are fixed:
  `BaseContainer.GetVector` -> `BaseContainer.Get("StartPoint"/"EndPoint", v)` (the same pattern the tunnel gen
  plugin uses in ReadMark) and `IEntity.CoordToWorld` -> `GetWorldTransform(mat)` + `mat[0]*x + mat[1]*y +
  mat[2]*z + mat[3]` (the plugin's ToWorld pattern). Braces balanced, no other change.

## Desert cave dwelling (Tripo download) - cleanup pipeline prepared (2026-12-21, NOT RUN)
- New `Docs/blender/desert_dwelling/`: `dwelling_clean.py` (bpy: import the 145 MB FBX, clean, split by loose
  parts, optional decimate, pivot at base centre, one `DW_Atlas` slot, FBX per part + manifest, packs the AI maps
  into BCR/NMO per the project rules), `dwelling_tiling.py` (packs downloaded ambientCG / Poly Haven sets),
  `dwelling_install.py` (installs into `Assets/Desert/Dwelling` + metas/emats like ts_install), `README.md`
  (workflow, CC0 texture links: ambientCG Rock026 / Ground087 / Ground098, recompose steps).
- Nothing executed (FBX not inspectable outside the user's machine; the scripts have not run once). No files
  written outside `Docs/blender/desert_dwelling/`.

## Desert dwelling pipeline - first runs + server-side validation (2026-12-21)
- User ran `dwelling_clean.py` in Blender 5.x (stat pass, ratio 1.0). Two runtime crashes, both fixed in place:
  1. NumPy 2 OverflowError (NEP 50) in `pack_textures` luma weights and in the NMO.G flip -> int16 casts.
  2. `blur_grey` broadcast error (neighbour slices trimmed the wrong axis) -> `p[:-2,1:-1]` etc.
- To stop the crash-restart loop, the scripts are now validated on the Vibe server before the user runs them:
  `dwelling_clean.py` + `dwelling_tiling.py` execute for real with stubbed bpy and synthetic data under NumPy
  2.3.3 (incl. a full 4096x4096 blur and TIFF round-trip channel asserts); `dwelling_install.py` gets a
  dry-run against a sandbox addon tree. Details: `Docs/blender/desert_dwelling/tools_validate_note.md`.
- Validation found + fixed a third real bug: `dwelling_install.materials()` wrote one emat per TIFF
  (`DW_Atlas_BCR.emat`) instead of one per BCR/NMO pair (`DW_Atlas.emat`, which the xob.meta references).
- Status: all three scripts pass every server-side check. NOT covered (needs a real Blender run): bpy-side
  work (import/join/split/decimate/origin/export, real image loading) and real Workbench GUIDs.
- Blender on the user's machine is NOT in PATH; exe at `C:\Program Files\Blender Foundation\Blender 5.x\`
  (configs for 3.2 / 4.5 / 5.2 exist). PowerShell there has no `&&` - use `;`.
- Next: user reruns the clean command (now expected to complete: mesh part already worked, texture pack was
  the last failing step), then `dwelling_install.py textures|models`.

## Desert dwelling - stat run result + sharp-edge split (2026-12-21)
- First full run of `dwelling_clean.py` succeeded: FBX 7400, 1 object, 4,989,968 tris, one material, UV ok;
  staging has one 149 MB FBX `DW_01_100x71x82.fbx` (4.43 M tris after cleanup) + manifest + both 4096 TIFFs.
- The mesh is ONE fused shell: `separate(LOOSE)` yields 1 part. Added a `[split_angle]` 5th argument:
  `edges_select_sharp(sharpness=radians(angle))` + `edge_split()` before the LOOSE split. Start at 40;
  higher (60) if still 1 part, lower (25) if it shatters. Braces balanced; texture path untouched.
- Model dims are only 1.0 x 0.7 x 0.8 m; scale decision still open with the user.
- Tri budget note: even ratio 0.35 leaves 1.55 M tris - far over a Reforger static prop budget. Decide after
  the split run how far to decimate each part.

## Desert dwelling - decision: REBUILD from template (2026-12-21)
- The 40 deg sharp-edge split failed structurally: 186 parts, but 4.29 of 4.38 M tris stayed in part 1;
  the other 185 are cm-scale surface flakes (18k tris and below). The Tripo mesh is an organic fused shell
  with no logical seams. The floating island crumbled into these flakes too.
- User decision: rebuild the dwelling clean via Blender (no Blender MCP exists in this environment - Vibe
  cannot drive Blender on the user's machine), Tripo mesh only as template/guideline, target scale x3
  (3.0 x 2.1 x 2.5 m). Old 186-part staging still on disk, superseded.
- New `dwelling_build.py`: parametric DW_Rock (arch half-torus 3.0 m opening), DW_Adobe (r 1.1 m dome,
  boolean door arch), DW_Floor (disc r 1.6), DW_Steps (3 stones); Tripo imported as x3 WIRE reference
  'REF_Tripo', never exported; smart-project UVs; EDGE-normal export; manifest now carries per-part
  'slots'. PARAMS block at the top for tweaking. NOT RUN YET (bpy-side untestable on the server).
- `dwelling_install.py` extended: material assigns per slot from manifest ('slots', fallback 'DW_Atlas');
  slot name must equal the tiling-set stem (folder Rock026 / Ground087 in staging_src).
- Server-side validation: build script AST-checked (syntax OK, all p['...'] keys exist), install dry-run
  green with a 2-slot manifest (two MaterialAssignClass entries in the xob.meta). Known Blender-5 risk
  handled in code: use_auto_smooth removed in 4.1 -> shade_auto_smooth with (AttributeError, TypeError)
  fallback; origin_set deselects all first (it moves EVERY selected object).

## Concept: anchor-based tunnel wires + clay rooms (2026-12-21, CONCEPT ONLY)
- `Docs/Concept_AnchorWires_ClayRooms_2026-12-21.md`: semi-auto `TT_WireAnchor.et` entities (chain/height/side
  props), auto-defaults on piece build (2 anchors per joint + 1 per lamp station = today's look), anchor
  polylines feed the EXISTING AssembleRuns/SagPoints/MakeRun/rules/SnapJointPin stack, follower stays as
  fallback setting. Tunnel assets only, cave untouched. Rooms: voxel remesh + smooth + Ground098 height
  displacement + smart UVs via a new ts_rooms_clay.py mode, no baking, budgets kept.
- Suggested order: compile+test current wire runtime first, then one clay prototype room, then anchors.

## Part: cable kit T-key re-string + clay prototype (2026-12-21, both UNCOMPILED/UNRUN)

### Cable kit: re-string selected run (GZ_CableKit.c)
- `ReStringSelectedRun()` added (~75 lines, before `Back()`), bound to `T` in `OnKeyPressEvent`; HUD + header
  updated ("T: re-string selected run"). `.c.bak` next to the file. NOT compiled.
- Mechanics: run owner parsed from selection like `DeleteSelectedRun`; ScanWires; rings sorted by index;
  positions via `m_API.SourceToEntity(w).GetOrigin()` (GZ_CanalTool pattern); kill list = all
  `Contains(NAME_PREFIX+owner+"_")`; ONE BeginEntityAction wrapping delete + StringRun under the same
  owner name; <2 rings -> HUD note, no change. Key T was free in the cable kit (KC_T only in
  GZ_CaveBuildTool). Details + risks: `Docs/Handoff_Mistral_2026-12-21_cable_anchors_result.md`.

### Clay room prototype (Docs/blender/tunnel_clay_room.py)
- New script, one headless run: reads `Assets/Tunnels/TT/TT_Room_Aid.fbx` (unchanged), writes
  `C:\Users\nomisum\Documents\Shashpul_clay_room\`: bevel+subdivide+Perlin-displaced earth shell with
  0.5 m opening pins (exact sockets kept, low mesh re-pinned after decimate), kept UV1 + smart UV2,
  DirectX normal + AO baked into packed NMO.tif, LOD1/2 + UTM, ray leak test, gap report, before/after
  Cycles renders (overview/closeup/opening with TT_Straight_4 on socket 0), report JSON. Syntax + pin
  geometry machine-checked; NEVER RUN. Details: `Docs/Handoff_Mistral_2026-12-21_clay_room_result.md`.
- Engine approval path (not built here): import `_clay.fbx` candidate, MatPBRMulti (TT_Cave_Shell
  pattern) with baked NMO on UV set 2, then replace the installed model.

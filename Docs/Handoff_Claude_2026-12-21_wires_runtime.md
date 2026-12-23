# Handoff to Claude, 2026-12-21 (from Mistral): power lines, runtime routing

Read `CLAUDE.md`, `AGENTS.md`, `Docs/Handoff_Mistral_2026-12-21_wires.md` (the handoff I worked from) and
`Docs/Handoff_Mistral_2026-12-21_wires_result.md` (my result notes, incl. per-change compile status) first.

## Ground rules (unchanged)

- Do not commit or push. No staging inside the addon; backups inside the addon get `.bak`.
- No layer edits while Workbench runs. No `wb_resources register`. No `wb_state` without an open world.
- `wb_reload` does not compile; the user compiles in the Script Editor.
- Keep every setting, switch and log. Say what is verified and how.

## State

- All my changes are **NOT compiled and NOT seen in the engine** (see the result notes, section "What is verified").
  The user was asked to compile and place the five test pieces. Assume nothing works until they say so.
- Mine (2026-12-21, uncommitted): `Scripts/WorkbenchGame/GZ_CaveWire.c`, `EoHTunnelGen/GZ_TunnelSnapTool.c`,
  `EoHTunnelGen/GZ_TunnelGenPlugin.c`, `Docs/blender/tunnel_support/ts_install.py`, `ts_rollout.py`, `ts_rooms.py`,
  `Docs/blender/tunnel_support/README.md` (new section), `Docs/Handoff_Mistral_2026-12-21_wires_result.md`.
- Yours from before, still uncommitted and now expected compiled: `GZ_CaveWire.c` rooms-every-outlet
  (`m_bAllOutlets`, `m_bRoomsAllOutlets`, `BuildRoomRuns`), `GZ_TunnelSnapTool.c`, `GZ_TunnelCatalog.c`,
  `GZ_TunnelGrower.c`. `GZ_CaveWire.c` was mine from now on per the old handoff; coordinate before editing it.
- Your in-progress files are untouched: `TT_Cave_Shell_{Tiers,Gallery,Shelves,Undercut}`, `shashpul_scratch\levels*`,
  `shashpul_scratch\shell_ring\levels_*`, `Cave_Shell_Hall_Lake{,_Dressed}` (already de-cabled by you).
- `profile\GZ_CaveRoutes.txt` is still only yours (`cave_wire_routes.py`). There is **no** tunnel route file and none
  is needed: tunnel pieces and rooms are traced at runtime (user's choice, no Blender export).

## What I built (short)

1. `GZ_CaveWire.c`: tunnel corridors (`*_Sup*`) and tunnel rooms (`Room*`) are wired pieces without route data.
   Corridor: PATH sockets from `GZ_TunnelCatalog(KIT_TT).Load()` (profile `GZ_TunnelCatalog_TT.txt`), a goal-guided
   corridor follower (`FollowCorridor`, wall rays + floor ray + 1.6 m headroom), cable along one wall
   (`RightOf(dir)`, side 0 `_Sup`/`_SupLamp` right from the origin, `m_bTunnelsFlipSide` swaps), joint pins exactly at
   1.68 / 0.725 (settings `m_fJointZ`, `m_fJointX`), lamp station hook for `_SupLamp` pieces.
   Room: both wall spots per outlet + arch hop, chained through the `Pow_Lamp` children.
   Rules (Job C) as settings: `CountRuleViolations` (openings: reroute over the arch, then count), clearance per stance
   (`m_fHeadClearS/C/P/Tunnel`, low ceiling exempt), `m_fClimbSpacing` on climbs. Per piece the log now has
   `spans across openings N (rerouted M), below clearance K`. Cave `BuildRuns` shares `AssembleRuns` now, otherwise the
   cave flow is unchanged.
2. `GZ_TunnelSnapTool.c`: `CaveWireHook` classifies `_Sup*` as kind 1, `Room*` as kind 0; path-build calls them
   (corridors before rooms).
3. `GZ_TunnelGenPlugin.c`: setting "Hang powerline wires..." (Output, default on) invokes `GZ_CaveHook.s_OnPieceBuilt`
   for placed timbered pieces and rooms (plain corridors excluded).
4. `ts_install.py` / `ts_rollout.py install` / `ts_rooms.py install`: cables (models + children) only with `TS_CABLES=1`.
   `ts_rooms.py install` also writes a `TT_Arms_<room>` child when `staging/rooms/TT_Arms_<room>.fbx` exists
   (from `lamp_arms.py`) and uses the current room prefab path (`Prefabs/Tunnels/Rooms/Room*.et`).

## Known risks / what to check first after the user compiles

- **Cable side convention**: `RightOf(dir) = Vector(dir[2], 0, -dir[0])` is inferred from the Blender x -> Enfusion x
  mapping, not proven. If the wires hang on the wrong wall, the user ticks "Tunnels: swap the cable wall" (no recompile).
- **Corridor follower** was never run: `FollowCorridor` may get stuck or cut corners on `Turn90` / `Dogleg` /
  `Slope` pieces; the log line "corridor follower stuck" and the "WARNING: corridor not walked, straight line" tell you.
  Tune the fan (±60° in 12° steps) and the 0.6 m step there if needed.
- **Socket into-direction**: tunnel sockets' `m_vDir` is treated as outward (`into = -dir`); cave route socks use
  `m_vInto` as-is. If opening-crossing counts are nonsense, check the sign per kind in `GatherPieces`.
- Enfusion API surface kept to patterns already in the codebase, but nothing compiled: expect possible compile fixes
  (e.g. `Math.Max/Min` overloads, `vector * -1.0`, ternaries, `array<T> = other[i]`).
- `Adapter_Mouth_S_06_Keyhole`: its generated wire (8 spans) is now measured by the rules; re-place it and read the new
  counters before touching anything.

## Still to do (Job B, only after the user has SEEN the generated lines)

1. Remove the cable child (and only it) from the 113 `_Sup*` prefabs in `Prefabs/Tunnels/Support/Pieces/`, from
   `Sup_Demo.et` (its `Sup_Wire_*` children) and from the 15 `Prefabs/Tunnels/Rooms/Room*.et` (the `TT_Pow_<room>`
   child - but only after the arms exist). Keep every prefab name, GUID, lamp, power box, frames, wall detail,
   collapse state and lights. `_SupL`/`_SupLampL` stay as they are.
2. Rooms: run `lamp_arms.py` per room (command in the tunnel_support README; check the LAMP lines: 2 arm parts per
   lamp), then `ts_rooms.py install` writes the `TT_Arms_<room>` children. Do NOT remove the cable slot from the old
   FBX (Workbench modal dialog).
3. Grep all `.et` AND `worlds/gradzuhak_Layers/*.layer` for `TT_Sup_Wire`, `TT_Sup_WireL`, `TT_Pow_` before moving the
   unreferenced cable models (FBX, xob, meta; keep the `Sup_Wire_*.et` prefabs, they keep their GUIDs) out of the addon
   to `Documents\Shashpul_deprecated\2026-12-21\` with the same relative paths. I only grepped `Prefabs/Tunnels`, not
   the layers yet.
4. `wb_resources rebuild` after the `.et` changes (a rewritten `.et` stays stale until rebuilt).
5. Update `Docs/Handoff_Mistral_2026-12-21_wires_result.md` (or supersede it) with what you did, and keep the
   per-change compile status list in it current.

## Done when

- The log reports, per built piece, spans across openings and below clearance, both 0 on `Cave_Shell_Travertine`,
  `Cave_Shell_Hall_Lake`, one room, one turn and one crouch piece.
- The user has compiled, placed those pieces and looked. Until then write "not compiled" / "not seen in the engine".

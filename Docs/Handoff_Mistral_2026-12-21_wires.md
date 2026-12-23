# Handoff to Mistral, 2026-12-21 (from Claude): power lines

Goal, from the user: the cable **models** built into tunnel, room and cave prefabs go away, the lines are hung by the
generator when a piece is placed, and the generator routes them better.

Read `CLAUDE.md`, `AGENTS.md`, `Scripts/WorkbenchGame/GZ_CaveWire.c` (header first) and
`Docs/blender/tunnel_support/README.md` before starting.

## Ground rules

- Do not commit or push.
- Do not stage files inside the addon. Backups inside the addon get a non-resource extension (`.bak`).
- Do not edit layers (`worlds/gradzuhak_Layers/*.layer`) while Workbench runs.
- Do not use `wb_resources register` (modal dialog). Do not call `wb_state` without an open world (crashes Workbench).
- `wb_reload` does not compile scripts. The user compiles in the Script Editor.
- Keep every setting, switch and log that exists. If you remove one, name it and ask.
- Say what you verified and how.

## State of the working tree

- Uncommitted and partly **not compiled** changes by Claude, keep them: `GZ_CaveWire.c` (rooms wire every outlet:
  `m_bAllOutlets`, `m_bRoomsAllOutlets`, `BuildRoomRuns`), `EoHTunnelGen/GZ_TunnelSnapTool.c`, `GZ_TunnelCatalog.c`,
  `GZ_TunnelGrower.c` (cave links in the snap tool, mouthpiece openings). Ask the user for a compile before you start.
- `GZ_CaveWire.c` is yours from now on.
- Claude is still working on: `TT_Cave_Shell_{Tiers,Gallery,Shelves,Undercut}` (all files), `shashpul_scratch\levels*`
  and `shashpul_scratch\shell_ring\levels_*`. Claude will re-run `cave_wire_routes.py` for these four shells, which
  rewrites `profile\GZ_CaveRoutes.txt`. Put tunnel and room routes in a **separate file** (for example
  `GZ_TunnelRoutes.txt`) that the generator loads as well, so neither export erases the other.

## Where the cable models are

| Place | Child model |
|---|---|
| `Prefabs/Tunnels/Support/Pieces/*_Sup, _SupL, _SupLamp, _SupLampL` | `Assets/Tunnels/TT/Support/TT_Sup_Wire_<piece>` / `TT_Sup_WireL_<piece>` |
| `Prefabs/Tunnels/Support/Sup_Wire_Straight_4.et`, `Sup_Wire_Turn90.et` (check `Sup_Demo.et` for them) | same |
| `Prefabs/Tunnels/Rooms/Room*.et` (15) | `TT_Pow_<room>` |

`worlds/gradzuhak_Layers/tunnel.layer` uses some of these prefabs.

Already done by Claude (2026-12-21): the two `Cave_Shell_Hall_Lake` prefabs. Their cable model is gone; the eight lamp
arm rods it also contained are now `TT_Arms_Cave_Hall_Lake`. Do the same for the rooms: `TT_Pow_<room>` holds the iron
lamp arms too, so removing the whole child would leave the lamps floating. Use
`Docs/blender/tunnel_support/lamp_arms.py` (tried on Room_Aid and Room_Commander) and give each room a new
`TT_Arms_<room>` model; do not remove the cable slot from the old FBX (modal dialog).

The user also reported a built-in looking cable at `Adapter_Mouth_S_06_Keyhole`. That prefab has no cable child, its
model is one connected mesh and Claude's interior renders show no cable. The log shows a generated wire on it (8 spans),
so check that wire against the routing rules below.

## Job A: dynamic lines for tunnel pieces and rooms

Do this **before** removing models, so that the tunnels are never left without lines.

- The generator only knows `Cave_Shell_`, `Cave_Link_` and `Adapter_Mouth_` (`ModelName`, `FindPieces`, `IsCavePiece`).
- Route data: the existing cable paths are in `Docs/blender/tunnel_support/ts_rollout.py` (tunnel pieces, right and left
  handed) and `ts_rooms.py` (rooms). At every joint the old cable sits 1.68 m up and 0.725 m either side of the middle;
  keep those spots so neighbouring pieces meet.
- Calls: `CaveWireHook` in `GZ_TunnelSnapTool.c` only fires for cave names, and `GZ_TunnelGenPlugin.c` makes no call.
- Lamps stay. The tunnel lamp (`TT_Sup_Lamp`) carries its own feed wire to the old cable, so the new line has to pass
  that point. The room lamps have no feed of their own: it is part of `TT_Pow_<room>` and goes with the cable, so the
  generator has to bring the line to them.

## Job B: remove the cable models

- Remove only the cable child. Keep every prefab name and GUID, the lamps, power box, frames, wall detail, collapse
  states and lights.
- `_SupL` / `_SupLampL` differ mainly in the cable side but also in the frames. Keep them; do not merge or delete.
- `ts_install.py`, `ts_rollout.py install` and `ts_rooms.py install` would put the cables back. Make them leave the
  cables out (a flag that is off by default).
- Move cable models that nothing references any more (FBX, xob, meta) out of the addon to
  `Documents\Shashpul_deprecated\2026-12-21\` with the same relative paths. Grep all `.et` and layers first.

## Job C: better routing (caves, rooms and tunnels)

What the user sees today: some lines span straight across openings.

1. **Never across an opening** (room outlet, piece end, doorway, junction branch, shaft). Go around it, along the wall
   and over the arch, or along the ceiling.
2. **Never in the way.** The lowest point of a span, sag included, stays above head height (suggestion: 2.0 m over the
   floor where the ceiling allows). In crouch and prone passages keep it tight in the wall or ceiling corner.
3. **Wall to ceiling: well supported.** Where the line climbs from wall to ceiling, set hooks closely (suggestion: every
   0.5 m or less) along the rock contour, with no noticeable sag.
4. **Slack is welcome where there is room:** high up on tall ceilings, or across a big gap or drop, as long as the lowest
   point stays well clear (suggestion: 2.5 m over the floor).

Make the thresholds settings of the plugin. `m_fSagDip` is only the sag the clearance test assumes; Claude has not
checked whether `PowerlineEntity` lets a script set the slack per cable. Find out first; if it does not, shape the sag
with extra points.

## Done when

- The log reports, per built piece, the number of spans that cross an opening and that dip below the clearance, and both
  are 0 on `Cave_Shell_Travertine`, `Cave_Shell_Hall_Lake`, one room, one turn and one crouch piece.
- The user has compiled, placed those pieces and looked. Until then write "not compiled" / "not seen in the engine".
- Result notes in `Docs/Handoff_Mistral_2026-12-21_wires_result.md`: what changed, what is verified and how, what is open.

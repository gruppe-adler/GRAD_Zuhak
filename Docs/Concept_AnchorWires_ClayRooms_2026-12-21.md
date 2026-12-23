# Concept: anchor-based tunnel powerlines + clay-look rooms (2026-12-21)

Status: CONCEPT, nothing implemented. Ground rules unchanged (no commits, settings/switches/logs stay,
user compiles). Everything below builds on the existing, currently-uncompiled wire runtime
(`GZ_CaveWire.c` runtime routing + rules, `CaveWireHook` in `GZ_TunnelSnapTool.c`, Output hook in
`GZ_TunnelGenPlugin.c`). Scope: TUNNEL ASSETS ONLY (`Prefabs/Tunnels/**`, catalog `KIT_TT`). The cave
side keeps its route files and is deliberately untouched.

---

## Part 1 - Tunnel powerlines: semi-auto anchors instead of the corridor follower

### Current state (what we reuse)

- Wires are generated at runtime in the Workbench editor (WorldEditor plugin), never hardcoded into prefabs.
- For tunnels the generator walks corridors itself: `FollowCorridor` (wall/floor rays), `BuildCorridorRuns`,
  cable side via `RightOf(dir)` + `m_bTunnelsFlipSide`, joint pins at `m_fJointZ/m_fJointX` (1.68 / 0.725),
  `SnapJointPin` welds neighbouring wire ends together, lamps via `LampChildren`.
- Rules (`CountRuleViolations`): openings rerouted + counted, stance clearance, climb spacing.
- All knobs are plugin settings (`TakeSettings`), every run logs spans/hooks/counter lines.

The known weak spot (per handoff): the corridor follower is unproven (`Turn90`/`Dogleg`/`Slope`), the
cable-side convention is inferred, and the whole thing is "magic" - the user cannot influence WHERE the
cable hangs without flipping global switches.

### Goal

The user places/moves a handful of **anchor entities**; the wire between them generates itself. No
hardcoded cable models in prefabs (Job B de-cabling stays as planned), no route files for tunnels.

### Design

**1. Anchor entity `TT_WireAnchor.et`** (new prefab, tunnel namespace only)

- Minimal entity: a small visible gizmo in the editor (nail / ring mesh from an existing `TT_Sup_Wire`
  hook mesh is enough), `invisible` at runtime, `m_bVisibleInEditor = 1`.
- Per-anchor editable properties (EntitySource properties, all with defaults):
  - `chain` (int, 0 = auto): groups anchors into one cable run. 0/auto = chain by proximity.
  - `height` (float, 0 = keep as placed): lets the user pin the exact hang height per anchor.
  - `side` (int, -1 auto / 0 left / 1 right): only relevant when the anchor rides a wall; auto keeps
    the existing `RightOf(dir)` logic.
- Anchors are ordinary Workbench entities saved in the layer - moving them is just a gizmo drag,
  nothing is generated into the prefab, so nothing is hardcoded.

**2. Generator: `GZ_TunnelAnchorWire` (new class beside the corridor code in `GZ_CaveWire.c`)**

- `GatherAnchors`: collect all `TT_WireAnchor` entities in a radius (existing `FindPieces` pattern),
  filter by chain, sort into a polyline (nearest-neighbour with `m_fMaxGap` as the chain break, the same
  value the follower uses today).
- Runs: feed the anchor polyline straight into the EXISTING stack - `AssembleRuns` (subdivision,
  headroom), `SagPoints` (slack/dip), `MakeRun`/`MakeHookMeshes` (entities + hooks), `CountRuleViolations`
  (openings, clearance) and `SnapJointPin` at both ends. Nothing new geometrically; anchors only replace
  the `FollowCorridor` polyline source.
- Wall attach: for each anchor with `side != -1` / `height != 0`, the run hooks snap to the wall/floor
  via the existing wall-ray logic (`AddCandidates` pattern) so the cable still hugs the wall, it just
  passes where the user pinned it.

**3. Semi-auto defaults (the "semi" in semi-auto)**

- On piece build (`s_OnPieceBuilt`, kind 1 corridor / 0 room), if a piece has NO anchors yet, the plugin
  writes the default anchor set into the layer automatically: 2 anchors per socket joint
  (exactly today's `PinSpot` convention, `m_fJointZ/m_fJointX`) plus 1 at every `_SupLamp` station.
  - That reproduces today's automatic look with zero user work.
  - From then on the anchors are DATA: drag one and only that segment regenerates
    (`RebuildAround(pos)` already exists and is called on piece moves - it just needs to also rebuild
    anchor chains, not only piece polylines).
- Follower becomes fallback: setting `m_eTunnelSource` = `Anchors` (new default) | `Follower` | `Off`.
  `Follower` keeps working untouched - nothing is deleted, per the ground rules.

**4. Regeneration triggers**

- after every SnapTool/gen-plugin piece build (existing hook path, unchanged),
- after an anchor is moved: `RebuildAround(anchorPos)` - already exposed, extend to anchor sources,
- plugin buttons (the plugin already has Rebuild/Delete selection buttons): "Rebuild anchor wires
  (selection)" and "(world)".

**5. What stays as-is**

Cave side (route files, `BuildRuns`), joint pin snapping, rules, all existing settings and logs.
Job B (remove cable children from `_Sup*`/`Room*` prefabs) is orthogonal and still pending - anchors make
it MORE valuable, not obsolete.

### Risks / open decisions

- **Anchor chaining across pieces**: nearest-neighbour with a gap limit can zigzag across a corridor
  if two chains run in parallel. Mitigation: chain id per corridor (the piece name hash as default chain),
  gap limit, and the existing log line per run (chain, anchors, spans) so mischaining is visible.
- **Editor-entity spam**: 2 anchors per joint on long tunnels = many entities. They are editor-only
  gizmos; runtime cost is zero (`invisible`). If it bothers, `chain 0` + sparse manual anchoring.
- Open: does the user want a visible little nail/ring mesh at each anchor in the editor, or a plain
  gizmo box? (Default: reuse an existing hook mesh, no new asset needed.)

---

## Part 2 - Rooms rework: dirt/clay look, smooth rounded corners, irregular walls

Current rooms: `Room*.et` from the `ts_rooms.py` pipeline, boxy timber-framed rooms, flat tiling
textures. Goal: clay/dirt cave-room feel - rounded corners, organic irregular wall shapes.

### Approach (Blender-side, asset pipeline - NO runtime code)

New script `ts_rooms_clay.py` (or a `CLAY=1` mode in `ts_rooms.py`), run per room FBX before install:

1. **Rounded corners**: voxel remesh (`0.04-0.06` voxel) + Laplacian smooth (2-3 iterations) melts the
   hard 90-degree edges into clay-like fillets; alternative for lighter rooms: bevel modifier
   (weight by angle) - cheaper but less organic. Voxel remesh kills the UVs, so:
2. **UVs**: re-project after remesh (`smart_project` like `dwelling_build.py`), tiling textures carry
   the detail.
3. **Irregular walls**: displace with a tiling height source (ambientCG `Ground098` height map,
   low strength 0.05-0.15 m, midlevel 0) + a subtle second noise layer (Blender `cloud` texture,
   higher frequency, 0.02 m) - walls bulge and dip unevenly instead of being flat planes.
4. **Budget**: remesh+displace inflates tri counts; decimate to the room budget afterwards
   (`ts_rooms.py` already knows the per-room targets). Target: no room above its current budget.
5. **Textures**: reuse the packed tiling sets - `Ground098` (dry desert earth) for walls, `Ground087`
   (mud) for floors; both already CC0-curated for this addon. The emats (`MatPBRBasic`, tiling 1.5,
   DisableFog) exist in the install script; rooms just point their slots at them.
6. **Normals**: after remesh the sharp-edge normal export is meaningless - rooms switch to
   `mesh_smooth_type='OFF'` (smooth vertex normals) since everything is organic now.

### What this deliberately does NOT do

- No baking (no high->low pipeline in this addon yet) - the organic look comes from geometry + tiling
  textures, keeping the pipeline scriptable and reproducible.
- No changes to room prefab names/GUIDs/lamps/power boxes/frames - only the FBX geometry and slots.
- `lamp_arms.py` output stays compatible (arms import the room FBX; the clay rework runs before arms).

### Suggested order

1. User compiles + test-places the current wire runtime (still pending from today's session!) - the
   anchor concept builds ON that code; verdict on cable side + follower comes first.
2. One prototype room (`Room_01`) through `ts_rooms_clay.py`, eyeballed in the Workbench, budget check.
3. Then anchor implementation (`GZ_TunnelAnchorWire` + `TT_WireAnchor.et` + auto-defaults), fallback
   follower intact.
4. Job B de-cabling once wires are SEEN and approved (unchanged plan).

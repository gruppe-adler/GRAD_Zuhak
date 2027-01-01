# Powerlines

How powerlines work in this project, what is supported, and what still needs
verification in Workbench. Written 2026-12-31 after the "all supported" pass.

## The system

- Poles and cables are **generated in Workbench only** by
  `SCR_PowerlineGeneratorEntity` (vanilla, `#ifdef WORKBENCH`): a spline shape
  parented to the generator gets poles every `m_fDistance` metres, and one
  `PowerlineEntity` per span with `Cables { Cable { StartPoint, EndPoint } }`
  in local space.
- Each pole prefab is an `SCR_PowerPole` with `m_aCableSlotGroups`: one group
  per `SCR_EPoleCableType` (POWER_LV, POWER_HV, POWER_EHV, TELEPHONE,
  POWER_BUILDING), each with slot positions in pole space. Between two poles,
  slot i connects to slot i (auto-reversed if that is shorter), one connection
  per cable type. Hard limits: span max 500 m, min 0.1 m, poles closer than
  1 m are dropped, junctions snap at 0.1 m XZ.
- **Birds sit on cables by material** (GRAD_Birds `GZ_BirdWires.c`): the
  generator writes a `Material` onto each cable entity; `SagOf()` decides by
  name whether birds can perch and with how much sag. The drawn cable hangs
  as a parabola, so the material must have **fixed** min = max sag and no
  wind swing, otherwise the birds' feet float or sink.

## What this project uses

| Prefab | Purpose | Cables |
| --- | --- | --- |
| `Prefabs/Structures/.../PowerLine_HV_01/GZ_PowerLine_HV_01_pole.et` | HV line pole, vanilla `PowerLine_HV_01_base` with 3 POWER_HV slots at y 9.15 | material set by the generator that places them |
| `Prefabs/Structures/.../PowerLineHook/PowerlineHook.et` | ceramic facade connector (`old_electrical_connector2.xob`), slot groups for all 5 cable types, 1 slot each at `0.066 0.097 0` | see below |
| `Prefabs/WEGenerators/Powerline/HookGenerator.et` | runs hook connectors along a spline | see below |

## Changes of 2026-12-31

1. `HookGenerator.et`: `m_fDistance` **500 -> 35**. 500 m pole spacing is
   above nothing (cable hard limit is 500 m, error above) and made the
   experiment unusable; 35 m matches the vanilla LV spacing and street-width
   hook runs.
2. `HookGenerator.et`: added `m_PowerlineMaterial` =
   GRAD_Birds' `WoodenSmall_01_powerline.emat`, so every cable type of the
   hook that has no entry in `m_aCables` gets the wooden LV look with the
   fixed-sag material. (Later found out: birds can sit on the vanilla
   `default_powerline_wire` as well, its sag is already fixed; the override
   matters for the WoodenSmall look, not for the birds.)
3. GRAD_Birds `GZ_BirdWires.c`: `SagOf()` now also accepts
   `default_powerline_wire` (0.07 m/m).
4. GRAD_Birds: new override
   `Assets/Structures/Infrastructure/Power/Powerlines/data/default_powerline_wire.emat`
   with `MinSagPerMeter 7 = MaxSagPerMeter 7`, wind and swingness 0, same
   look as the other two overrides. (Later found out: unnecessary. The
   vanilla `default_powerline_wire` already has exactly these values, so
   the birds' `SagOf()` name match puts them centimetre-exact on every
   default-material line without any override. The file also carries a
   non-vanilla GUID, so it never intercepted baked references anyway.)
5. 2026-12-31, later: `SagOf()` generic fallback — any material whose name
   contains `powerline` (any capitalization) is let through at 0.07 m/m, so
   third-party custom powerlines work too.
6. 2026-12-31, latest: EHV and HV_02 resolved with duplicates of the two
   vanilla materials (read via the Workbench duplicate workflow). EHV is
   already fixed 4/4, so 0.04 in `SagOf()` is exact and nothing else was
   needed. HV_02 had random sag 4.5-6: new override
   `data/HV_02_powerline_wire.emat` (pinned 5/5, wind 0, swingness 0, meta
   GUID `{65F9E303C0BAB226}`) plus a `SagOf()` entry at 0.05.
7. 2026-12-31, evening: **the generalization bug, found in game on Arland**
   (`bird_tests_gm`, flock under vanilla lines, `m_bLog`): "0 of 6 cables
   and 3 poles in reach" — the poles registered, the vanilla cables did
   not. Cause: the `SCR_PowerlineGeneratorEntity` exists in Workbench only
   (`#ifdef WORKBENCH`), so shipped worlds stream their poles and cables
   as plain, parentless entities; the pole constructor's parent-chain
   read finds no `Cables`. Fix, two parts: (a) every pole now also reads
   its own `m_aCableSlotGroups` while it is created and stores the
   attachment points in world space; (b) flocks scan a sphere around
   their home for cable entities (`ScanWires()` +
   `GZ_BirdWires.RegisterCableEntity()`), pair each entity's bounding box
   to the two nearest poles, run the wire slot-to-slot, and take the sag
   from the box (lowest point against the chord middle; entity sources
   are not readable at play time, `IEntity.GetSource()` does not exist).
   One wire per cable entity, deduplicated against what poles already
   read. Works on any shipped map, next to the pole hook.

Supported cable materials after this pass: `WoodenSmall_01_powerline`,
`HV_03_powerline_wire`, `default_powerline_wire` (all 0.07 m/m, fixed sag),
`HV_02_powerline_wire` (0.05 m/m; the vanilla sag is random 4.5-6, our
override pins it to 5/5) and `EHV_powerline_wire` (0.04 m/m; the vanilla
sag is already fixed 4/4, no override needed).

## Vanilla powerline inventory (verified 2026-12-31)

The vanilla `PG_*` World Editor generators use exactly four wire materials,
one per voltage family (source: `tubalainen/arma_reforger_base_map_generator_ng`,
`webapp/config/power_lines.py`, which checks every GUID against the game's
`resourceDatabase.rdb`; wire sag is the material's, `PowerlineEntity` has no
sag setting):

| Material (in `Assets/.../Powerlines/data/`) | Vanilla GUID | Family | Vanilla span |
| --- | --- | --- | --- |
| `EHV_powerline_wire.emat` | `{AA7D53B131495BB1}` | >= 220 kV, lattice pylon, 6 wires | 130 m |
| `HV_02_powerline_wire.emat` | `{65F9E303C0BAB226}` | 45-150 kV, metal lattice pole | 80 m |
| `HV_03_powerline_wire.emat` | `{DBCB509A5CEE0488}` | distribution, wooden 3-wire pole | 50 m |
| `WoodenSmall_01_powerline.emat` | `{DEA1487EB64DB0C9}` | low voltage, wooden 1-wire pole | 35 m |

The wire prefab itself is `Prefabs/WEGenerators/Powerline/Powerline.et`
(`PowerlineEntity`, `{613763D114E7CD1C}`), shared with the rail catenary;
its base adds destruction phases (`Powerline_Base.et` `{C5BE4148D6331200}`).
Every vanilla pole is an `SCR_PowerPole`, which the birds' pole registration
already hooks. `default_powerline_wire.emat` is a fifth material used
elsewhere in vanilla; it is already fixed-sag 7/7, so it needs nothing.

## Existing maps and third-party powerlines

The feature is not limited to this world. What runs everywhere a flock stands
near a powerline, on any map with GRAD_Birds loaded:

- **Poles**: every pole prefab derived from the vanilla `SCR_PowerPole` class
  registers itself (that is all vanilla poles on Arland/Everon/Cain and most
  community kits).
- **Cables, two paths**: (1) worlds whose layers still carry the Workbench
  generator output: the pole reads its line's `Cables` while it is created
  (the original path). (2) shipped worlds, streamed without the generator:
  each flock scans a sphere around its home for cable entities at play
  time, pairs each to the nearest two poles and runs the wire between
  their cable slots, with the sag measured from the entity's bounding box.
  The four vanilla materials cover every line generated with the vanilla
  World Editor generators.
- **Generic fallback (new)**: any other material whose name contains
  `powerline` (any capitalization) is let through at 0.07 m/m. Birds then sit
  on third-party custom lines too; if that material's real sag differs, the
  feet float or sink slightly, which we accept over "no birds at all".

The override `.emat` files in
`GRAD_Birds/Assets/Structures/Infrastructure/Power/Powerlines/data/` exist so
the **drawn** cable matches the birds' parabola. They must carry the vanilla
GUIDs, because baked worlds reference materials by GUID. Status, verified
with duplicates of the vanilla materials (2026-12-31):

- `WoodenSmall_01_powerline` {DEA1487EB64DB0C9}: vanilla has **random sag
  2.5-15** and wind 2; our override fixes it to 7/7, wind 0. The GUID matches
  the vanilla one (the old vanilla-generator bakes in this world reference
  it). Intercepts on every map. Done.
- `HV_03_powerline_wire` {DBCB509A5CEE0488}: same, fixed to 7/7. GUID matches
  the vanilla one. Intercepts on every map. Done.
- `default_powerline_wire`: vanilla is **already fixed sag 7/7, wind 0**,
  exactly what `SagOf()` assumes. No override needed. The redundant
  `default_powerline_wire.emat` override (non-vanilla GUID
  {7A107E5F75536044}) and all four `*_duplicate.emat` test files were
  deleted on 2026-12-31 (user-approved); the data folder now holds exactly
  the three working overrides (WoodenSmall, HV_03, HV_02).
- `EHV_powerline_wire` {AA7D53B131495BB1}: resolved 2026-12-31 with a
  duplicate of the vanilla material. Vanilla has **fixed sag 4/4** (rope
  look: ST_Rope_BW texture, thickness 4, no wind/swingness lines), so the
  drawn parabola is deterministic and `SagOf()` 0.04 is exact. **No override
  needed**, same situation as `default_powerline_wire`.
- `HV_02_powerline_wire` {65F9E303C0BAB226}: resolved 2026-12-31 with a
  duplicate of the vanilla material. Vanilla has **random sag 4.5-6**
  (Rubber_Aged look like HV_03, no thickness line). The new override
  `HV_02_powerline_wire.emat` pins it to 5/5, wind 0, swingness 0, with the
  vanilla GUID in its meta, and `SagOf()` returns 0.05. Intercepts on every
  map. Done.

## Verify in Workbench (open the world first)

- [ ] Re-generate the hook lines: tick `m_bDrawDebugShapes` on the
      HookGenerator, move a shape point, check pole spacing (35 m) and that
      no "Cable's 3D length is too big" warnings remain.
- [ ] The hook slot at `0.066 0.097 0` is in the **connector's local space**:
      confirm with debug spheres that cables start at the ceramic top and not
      inside the wall. If the hook prefab is placed on facades at ~10 m
      height, the slot is probably correct as it is.
- [ ] HV_01 lines in the world: check the `Material` of one of their cable
      entities. If it is a dedicated `HV_01...` material (not default), it
      still needs a fixed-sag override + `SagOf()` entry like the others.
- [ ] In game: birds should now land on hook wires between houses; feed a
      crow near a hook line and watch it perch.

## Not done (needs the world open)

- No start/end/junction variants of the hook or the HV_01 pole: the vanilla
  base kit has them, our overrides only cover the default pole. Add
  `GZ_PowerLine_HV_01_end/junction` overrides only if the world needs them.
- The world layer with the actual powerline shapes is not in this addon's
  local `worlds/` (nearly empty); nothing was regenerated here. Regenerate
  existing hook lines after opening the world so the new 35 m spacing takes
  effect.

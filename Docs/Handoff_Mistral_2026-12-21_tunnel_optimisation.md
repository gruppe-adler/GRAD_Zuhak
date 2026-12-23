# Handoff for Mistral: optimise the existing tunnel kit (2026-12-21)

You own the **pre-existing tunnel pieces** (`Assets/Tunnels/TT/**`, `Prefabs/Tunnels/Pieces`, `Rooms`, `Support`).
Claude owns everything cave: `Assets/Tunnels/Cave/**`, `Prefabs/Tunnels/Caves/**`, the `Adapter_Mouth_*` prefabs,
`Docs/blender/caves/**` and `Scripts/WorkbenchGame/GZ_CaveWire.c`. Do not edit those. Read `CLAUDE.md` and `AGENTS.md`.

## The rule that matters most (user, 2026-12-21)
**Lose geometry, keep the detail.** Every bit of relief taken out of a mesh comes back as bump mapping (baked normal
maps). A piece that looks poorer than before fails, even if it meets a triangle number. Outlines (openings, edges seen
against light, steps) stay geometry. Compare before and after from the same cameras, close up (30-50 cm) and in low side
light, and show the user the pictures before installing.

## Task 1: remove the old modelled cables
Job B in `Docs/Handoff_Claude_2026-12-21_wires_runtime.md`. Its condition is met: the user has seen the generated power
lines and reports they work well apart from minor clipping. The user's rule: no prefab may carry a modelled cable.
This takes 58 `TT_Sup_Wire*` models and the `TT_Pow_*` room models out, so do not optimise those.

## Task 2: triangles and LODs (LOD0 counted from the FBX files on 2026-12-21)

| group | count | now | what is wrong |
|---|---|---|---|
| Rock corridor pieces `TT_P_*_Rock`, `TT_Trans_*_Rock` | 7 | 86k to 173k (Dogleg_L 172,608; Dogleg_R 169,879; Trans_S_P 160,643; P_Straight_4 158,793) | far too heavy |
| Other corridor pieces | 50 | median about 15k | 35 pieces (with rooms and entrances) have only LOD0 and LOD1 |
| Rooms | 14 | median 39k | collider = the full visual mesh |
| Entrances | 7 | median 25k | collider = the full visual mesh |
| Timber frames `TT_Sup_Frame_A/B/C` | 3 | 80,648 / 88,898 / 93,288 | very heavy and repeated in every `_Sup` piece |
| Collapse piles `TT_Sup_Collapse_*` | 3 | 114k to 139k | very heavy |
| `TT_Sup_Detail_*`, `TT_Sup_Lamp*` | 31 | a few thousand | no LODs at all |

71 of 78 corridor, room and entrance pieces use a collider with 90 % or more of the LOD0 triangles.

Count again with:
`blender --factory-startup -b --python-exit-code 1 --python Docs/blender/tri_tally.py -- <text file, one FBX path per line> <out.json>`

Order: rock pieces and timber frames first (biggest gain), then collapse piles, colliders, missing LODs.

## Targets
- Rock surfaces use the density rule agreed for the caves, so tunnel and cave meet without a jump: about **20 tris/m2**
  where the player is close (floor, walls up to 2.5 m, passages), about **6** out of reach, about **2** on buried outer
  skin. At most 30k LOD0 per piece; density matters more than the ceiling. The missing relief goes into a baked normal
  map (`Docs/blender/caves/cave_shell_bake.py` shows how the caves do it; copy what you need, do not change that file).
- Timber and collapse piles have no agreed number. Propose one per group, argued from the Bohemia pages "Model
  Performance" and "Level Of Detail", with a before/after picture, and let the user decide.
- LODs: at least three levels. `Docs/blender/tt_lods.py` adds LODs to kit pieces and keeps joints and UV seams.
- Collider: a simple reduced mesh, never the visual mesh. Walkability, surface materials and collapse states unchanged.

## Must not change
- Joint rings and sockets (memory points) stay exactly where they are, or pieces no longer snap.
- Prefab names, GUIDs, lamps, power boxes, lights, collapse behaviour.
- Never remove a material slot from an existing FBX (Workbench opens a modal dialog). Every slot under 65,000 triangles.
- Never stage files inside the addon. Back up what you replace outside it. A running Workbench imports new files itself:
  textures first, wait for `.edds`, then metas and emat, the FBX last. Use `wb_resources rebuild`, never `register`.
- Do not edit layers while Workbench runs. No commit or push unless the user asks.

## Report back
Write `Docs/Handoff_Mistral_2026-12-21_tunnel_optimisation_result.md`: per group the counts before and after, what was
compared and how, and what is not verified ("not seen in the engine" where that is true).

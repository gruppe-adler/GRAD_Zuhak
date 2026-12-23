# Script audit: dead prefab paths and removed pieces (2026-12-21)

Scope: `Docs/blender/**/*.py`, grepped for `Prefabs/Tunnels` (the `Prefabs/Tunnels/TT/` tree no longer exists after the
2026-12-20 prefab library rename, `Docs/PrefabRename_map_2026-12-20.csv`), `TT_Adapter_Cave`, `CoalMine`, `CaveTest`,
`IslandTest`, the five removed shells (Breakthrough, Breakdown, Hole, Crack, FaultSlot) and the 27 removed old
single-piece caves (`Docs/CaveOldRemoval_2026-12-20.md`). **No install script was run.** Nothing committed.

Key facts the classification rests on:
- `Prefabs/Tunnels/TT/` is gone. Prefabs lost the `TT_` prefix and moved into typed folders (Caves/Shells|Links|Plugs|Parts,
  Pieces/Standing|Crouch|Prone|Transitions|Adapters, Rooms, Entries, Support, Test, Probes). Models and materials KEEP `TT_`.
- The five removed shells have no prefab any more; the old single-piece caves (`TT_Cave_Chamber_Bubble` etc.) were removed
  2026-12-20. `TT_CaveTest*`, `TT_IslandTest`, `TT_Adapter_Cave`, the CoalMine entries and the Bamiyan wellhead entrance
  still EXIST (renamed), so scripts touching them have dead paths, not dead pieces.

## Moved to `Docs/blender/_obsolete/` (serve only removed pieces; not deleted)

| script | what it did | why obsolete |
|---|---|---|
| `caves/add_cave_water.py` | added water planes to water-bearing cave prefabs | all four targets (Room_SwimThrough, Pass_Flooded, Grotto_Sump, Hall_ThreeTier) are removed old single-piece caves |
| `caves/fix_openings.py` | one-shot 2026-12-05 mesh fix of the old cave models | already run; every model it touched was removed |
| `caves/cave_dripstone_room.py` | PROTOTYPE dripstone room ("not for the addon") | its output room names are the removed old single-piece caves |
| `caves/cave_kit_port_check.py` | checked the CaveTest1 layout at `Prefabs/Tunnels/TT/TT_CaveTest1.et` | one-shot check, done; dead path |
| `caves/newrooms/NR_*.py` (14 files: check, defects, export, finish, overrides, preview, room, shapes, uvcheck, uvstrict, uvzero, v4, v5, voxelize) | the "new rooms" prototype pipeline (Hall_TwoLevel, SwimThrough) | both rooms were removed as old single-piece caves (2026-12-20) |

`caves/newrooms/` now holds only `__pycache__/`.

## Patched (still useful; now write/read the post-rename paths)

| script | change |
|---|---|
| `caves/cave_wire_routes.py` | rewritten for job 1: data-driven rooms + mouthpieces, only installed prefabs (see the result handoff) |
| `caves/cave_catalog_export.py` | rewritten for job 2: rooms = installed shell prefabs, MOUTH section (see the result handoff) |
| `caves/cave_finish.py` | new `prefab_target()` maps the model name to the typed prefab folder + name without `TT_`; `prefab()` writes there |
| `caves/wave2/W2_finish.py` | same `prefab_target()` + write path fix (this is the finisher for the four new shells) |
| `tunnelkit_finish.py` | same helper; `prefabs()` derives folder + prefab name per piece (Room_/Entry_/C_/P_/Trans_/default Standing) |
| `tunnelkit_finish_cp.py` | same helper + write path fix in `main()` |
| `caves/cave_shell_install.py` | writes `Prefabs/Tunnels/Caves/Shells/Cave_Shell_<name>.et`; template reads changed from the removed `TT_Cave_Hall_Lake.et` to the installed `Cave_Shell_Hall_Lake.et`(+`.et.meta`); `PNAME` drops `TT_` |
| `caves/cave_wirehook_install.py` | `PREF` = `Caves/Parts`, prefab `Cave_Wire_Hook.et` (no `TT_`), meta Name path `Prefabs/Tunnels/Caves/Parts/`, island template read from `Caves/Islands/Island_I1.et.meta` |
| `coalmine/coalmine_install.py` | `PREFAB_TT_DIR` -> `Prefabs/Tunnels/Entries`; `TT_Entry_CoalMine_*` -> `Entry_CoalMine_*` |
| `coalmine/verify_install.py` | expected files now `Prefabs/Tunnels/Entries/Entry_CoalMine_*.et` |
| `props/build_bamiyan_props.py` | underground prefab -> `Prefabs/Tunnels/Entries/<name without TT_>.et` (wellhead entrance); surface props unchanged |
| `tunnel_support/ts_wb.py` | `Prefabs/Tunnels/TT/Support` -> `Prefabs/Tunnels/Support` |
| `tunnel_support/ts_install.py` | folder constants to `Prefabs/Tunnels/Support`; demo section: pieces read from `Pieces/Standing`, `Sup_*` prefab names without `TT_` (the `TT_Sup_Wall.emat` ASSET reference was deliberately kept) |
| `tunnel_support/ts_rollout.py` | `Prefabs/Tunnels/TT/Support/Pieces` -> `Prefabs/Tunnels/Support/Pieces`. NOTE: the piece references (`Prefabs/Tunnels/TT/<piece>.et`, line ~223) and `TT_`-prefixed piece names were NOT remapped: the support kit is installed and this is a one-shot rollout script; a rerun would need a per-piece folder mapping first |

Syntax check: `cave_wire_routes.py`, `cave_catalog_export.py`, `cave_finish.py`, `tunnelkit_finish.py` pass
`python -I -m py_compile` (run on a relayed copy; the local machine has no Python). `W2_finish.py` and
`tunnelkit_finish_cp.py` contain the identical `prefab_target()` helper that compiles in the checked files; the sed-patched
scripts (`cave_shell_install.py`, `cave_wirehook_install.py`, `coalmine_install.py`, `verify_install.py`,
`build_bamiyan_props.py`, `ts_install.py`, `ts_wb.py`, `ts_rollout.py`) were verified line-by-line with grep after each sed
(no structural changes), not py-compiled.

## Reviewed, deliberately NOT patched (one-shot history or owned by Claude)

| script | what it does | dead ref | decision |
|---|---|---|---|
| `caves/cave_et1/2/3_install.py` | engine-test 1/2/3 installers (Bubble shell, links, plugs, test prefabs `TT_CaveTest1/2/3`) | write `Prefabs/Tunnels/TT/...` | already run; content installed and renamed; kept as history |
| `caves/cave_et5_install.py` (Claude's) | installs 9 shells | 5 of the MODELS are removed shells; TT paths | report only, untouched |
| `caves/cave_et6_install.py` | gen2 shell install | none: already uses post-rename paths | OK |
| `caves/cave_mouthpiece_install.py`, `caves/cave_probe_install.py` (Claude's) | mouthpiece / probe installers | none: use `Pieces/Adapters`, shell/link/plug globs | OK, untouched |
| `caves/cave_dressed_prefab.py` | wrote `Cave_Shell_Hall_Lake_Dressed.et` | one old-path string in its meta rewrite | already run, output installed and renamed; kept |
| `caves/cave_island_install.py`, `cave_island_alpha_install.py`, `cave_island_i3_install.py` | island installers | write `Prefabs/Tunnels/TT/TT_Island_*.et` | already run; islands installed at `Caves/Islands`; kept |
| `caves/wave2/W2_room.py` | prototype dripstone room (copy of cave_dripstone_room.py) | removed room names | left in place (Claude's active wave2 area); same candidate for `_obsolete` as cave_dripstone_room.py |
| `caves/wave2/W2_assets.py`, `W2_assets2.py`, `W2_assets3.py`, `W2_assets5_levels.py`, `caves/cave_shell_gen.py` | wave-2 asset generators | reference `TT_Cave_*` MODEL names (which keep `TT_`) of pieces whose prefabs were removed | Claude is editing these; untouched |
| `tt_to_building.py` | the 2026-12-20 rename tool itself | matches the old `Prefabs/Tunnels/TT/` pattern by design | its job is done; kept as the record of the rename |
| `tunnel_support/swap_placed.py` | one-shot in-world prefab swap | `Prefabs/Tunnels/TT/...` | already run; kept |
| `tunnel_support/ts_rooms.py` | room dressing | already on `Prefabs/Tunnels/Support/...` | OK |
| `tunnel_probes/fit_probes.py` | one-shot probe fit over `Prefabs/Tunnels/TT/` prefabs | dead path | already run; kept |
| `tunnel_rock/rock_install.py` | rock-variant installer | `PREFAB_REL = Prefabs/Tunnels/TT` | already run; a patch needs a per-piece folder mapping (Prone/Standing rock variants); kept |
| `cliffs/install_tunnel_cliffs.py` | cliff-entry installer | `TT_PREFABS = Prefabs/Tunnels/TT` | already run; same per-piece mapping problem; kept |
| `CL_install.py`, `CL_install_adapter.py` | redesign-staging installs (dark variants, `TT_Adapter_Cave`) | write old TT paths | already run; kept |
| `tunnelkit_build_adapter.py`, `tunnelkit_build_mine_adapter.py` | Blender builders for `TT_Adapter_Cave` / mine adapter | model/socket names only (models keep `TT_`); `Adapter_Cave.et` still exists | OK |
| `entrance_fixes/fix_adapter.py`, `fix_probes.py`, `fix_brk.py`, `fix_hall.py`, `seam.py` | one-shot 2026-12-05 fixes | staging/prefab TT paths | already run; kept |
| `coalmine/coalmine_build.py`, `coalmine_preview.py` | Blender build/preview of the mine pieces | model names only | OK |

Nothing was deleted. Temp file `_obsolete/_pycheck_bundle.tmp` was a relay copy for the syntax check and can be deleted.

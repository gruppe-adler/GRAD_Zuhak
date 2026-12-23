# Tunnel prefab library: no TT_, sorted by type (2026-12-20)

Done with Workbench closed, after the old-cave removal ([CaveOldRemoval_2026-12-20.md](CaveOldRemoval_2026-12-20.md)).
Nothing committed. Scripts NOT compiled, not yet loaded in Workbench: both are the first things to check.

## Result

`Prefabs/Tunnels/TT/` is gone. 276 prefabs now sit in `Prefabs/Tunnels/<type>/`, names without `TT_`
(`TT_Curve_5.et` -> `Pieces/Standing/Curve_5.et`). GUIDs did not change, so everything placed in the world stays valid.
Full old -> new list: [PrefabRename_map_2026-12-20.csv](PrefabRename_map_2026-12-20.csv).

| Folder | Count | Content |
|---|---|---|
| Pieces/Standing | 31 | Straight, Curve, Dogleg, Turn90, Slope, End, Junction (and _A/_C variants) |
| Pieces/Crouch, Prone | 12, 17 | `C_*`, `P_*` families (incl. their entries) |
| Pieces/Transitions, Adapters | 5, 2 | `Trans_*`, `Adapter_Cave/Mine` |
| Entries | 9 | `Entry_*`, `Bamiyan_Karez_Wellhead_Entrance` |
| Rooms | 14 | `Room`, `Room_*` |
| Caves/Shells, Links, Plugs | 17, 10, 9 | modular cave kit (`Cave_Shell_*`, `Cave_Link_*`, `Cave_Plug_*`) |
| Caves/Islands, Parts | 3, 2 | `Island_I1-3`; `Cave_WaterPlane`, `Cave_Wire_Hook` |
| Probes | 5 | `TunnelProbe*`, `ManProbe` |
| Props | 1 | `Statue_GruppeAdler` |
| Test | 4 | `CaveTest1/2`, `CaveTest2_Gallery`, `IslandTest` |
| Support, Support/Pieces | 21, 114 | `Sup_*`, `Pow_Lamp`, `PowerBox`; timbered/lamp variants of the pieces |

Models, materials and textures keep their `TT_` names (only prefabs were renamed); model names such as
`TT_Cave_Shell_Crack.xob` are unchanged.

## What was rewritten

- 975 path references in 488 files (`.et`, `.meta`, `worlds/*_Layers/*.layer`, `.c`, `Docs/**/*.py`). Originals of every changed
  file: `C:\Users\nomisum\AppData\Local\Temp\shashpul_scratch\rename_backup\textbackup\` (same relative paths).
- Check run after: 959 `{GUID}Prefabs/Tunnels/...` references in prefabs, layers and scripts, 0 pointing at a wrong or missing path.
- Script logic that depended on the `TT_` name (hand-edited):
  - `GZ_TunnelCatalog.c`: scans `Prefabs/Tunnels`; the "name starts with TT_" test is gone; `TT_C_/TT_P_/TT_Trans_/TT_Adapter_`
    became `C_/P_/Trans_/Adapter_`.
  - `GZ_TunnelConnect.c` (`Curve_5`), `GZ_TunnelGrower.c` (`Straight_1/2`), `GZ_TunnelSnapTool.c` (`Adapter_Cave`).
  - `GZ_CaveWire.c`, `GZ_CaveCatalog.c`: `Cave_Shell_/Cave_Link_/Cave_Plug_` (matches prefab and model names); ancestor test
    is now `Tunnels/Caves/` or `CaveTest`. Line 369 still tests the model name `TT_Cave_`.

## Do now

1. Compile scripts in the Script Editor, confirm in `script.log` (also pending: `GZ_CaveWire`, `GZ_CaveWireTest`).
2. Rebuild the tunnel catalog (GZ tool). `$profile:GZ_TunnelCatalog_TT.txt` still holds the old piece names.
3. Start Workbench, look in `console.log` for `Failed to load` / `Wrong GUID` on `Prefabs/Tunnels`.
4. Check that generated tunnels still pick pieces (timbered variants rely on the `_Sup...` suffix, unchanged).

## Not changed (known)

- Generator backups in `worlds/gradzuhak_Layers/*.tnbak/.clbak/.fgbak/.pgbak` still hold the old paths. The GUID still resolves
  if one is restored, but the path hint is stale (log error only).
- Python scripts that build prefab paths from a variable (`'Prefabs/Tunnels/TT/' + name`) still point at the old folder.
  They only matter when re-run; look names up in the csv. They are:
- `Docs/blender/caves/add_cave_water.py`
- `Docs/blender/caves/cave_catalog_export.py`
- `Docs/blender/caves/cave_dressed_prefab.py`
- `Docs/blender/caves/cave_et1_install.py`
- `Docs/blender/caves/cave_et2_install.py`
- `Docs/blender/caves/cave_et3_install.py`
- `Docs/blender/caves/cave_et5_install.py`
- `Docs/blender/caves/cave_finish.py`
- `Docs/blender/caves/cave_island_install.py`
- `Docs/blender/caves/cave_kit_port_check.py`
- `Docs/blender/caves/cave_shell_install.py`
- `Docs/blender/caves/cave_wirehook_install.py`
- `Docs/blender/caves/newrooms/NR_finish.py`
- `Docs/blender/caves/wave2/W2_finish.py`
- `Docs/blender/cliffs/install_tunnel_cliffs.py`
- `Docs/blender/CL_install.py`
- `Docs/blender/CL_install_adapter.py`
- `Docs/blender/coalmine/verify_install.py`
- `Docs/blender/entrance_fixes/fix_probes.py`
- `Docs/blender/props/build_bamiyan_props.py`
- `Docs/blender/tt_to_building.py`
- `Docs/blender/tunnelkit_finish.py`
- `Docs/blender/tunnelkit_finish_cp.py`
- `Docs/blender/tunnel_probes/fit_probes.py`
- `Docs/blender/tunnel_rock/rock_install.py`
- `Docs/blender/tunnel_support/swap_placed.py`
- `Docs/blender/tunnel_support/ts_install.py`
- `Docs/blender/tunnel_support/ts_rollout.py`
- `Docs/blender/tunnel_support/ts_wb.py`
- Older `Docs/*.md` notes still use the `TT_` names (history).

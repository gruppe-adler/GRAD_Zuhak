# Deprecated pieces, 2026-12-20

Moved OUT of the addon (so Workbench does not index them) to `C:\Users\nomisum\Documents\Shashpul_deprecated\2026-12-20\`, same relative paths as in the addon.
To restore a piece: copy it back with its `.meta` (the GUIDs stay the same) and, for `Adapter_Cave`, put its placement back into `tunnel.layer` (the original layer is in the same folder under `worlds\gradzuhak_Layers\`).

| Group | What | Files |
|---|---|---|
| Coal mine pack (`Docs/CoalMine_MVP_Pack.md`) | `Entry_CoalMine_Adapter/ShaftBottom/ShaftMidLanding`, `Adapter_Mine`, `CoalMineShaft_USSR_01_BlindShaftTop/ShaftTube_4m/airlock/curve30/switch`, `Mine_Cage_01`, the 9 models `CoalMine_*` + `TT_Adapter_Mine`, their per-piece emats, MCR and GLOBAL_MASK textures | 222 incl. metas (all groups) |
| Test prefabs | `CaveTest1`, `CaveTest2`, `CaveTest2_Gallery`, `IslandTest` (folder `Prefabs/Tunnels/Test` is gone) | |
| Adapter_Cave | prefab, `TT_Adapter_Cave` model, `TT_Adapter_Cave_Blend.emat`; its 20 placements were removed from `worlds/gradzuhak_Layers/tunnel.layer` (the cave rooms they joined now have an open outlet until a mouthpiece is placed) | |

Not touched: the vanilla-derived coal mine files that stay in `Assets/Structures/Industrial/CoalMineShaft_01` (`CoalMineShaft_01_*` emats, `CM_SumpWater`, `junction`, `complete_Aurora`): the mine in `mine_east.layer` and `default.layer` uses them. Nothing outside the moved set referred to a moved GUID (checked by GUID over the whole addon; only old layer backups in `Docs/blender/tunnel_support/staging` do).
Not touched either: the Sup_Demo family (`Sup_Demo`, `Sup_Detail_*`, `Sup_Wire_*`, `Sup_State_*`), the `*_Rock`, `Narrow/Wide` variants and the non-C/P `Entry_Cliff*` (the user chose only coal mine, tests and Adapter_Cave).
Moved aside as well: the stale tunnel catalog cache `profile\GZ_TunnelCatalog_TT.txt` (it listed the moved pieces); the tool rebuilds it on the next start.
Scripts: nothing in `Scripts/` named a coal mine piece. `GZ_TunnelSnapTool` no longer looks for `Adapter_Cave` but for `Adapter_Mouth_S_*` (see `Docs/CaveMouthpieces_2026-12-20.md`).

**2026-12-29:** `Adapter_Mine` and its model `TT_Adapter_Mine` are back in the addon (same GUIDs, model rebuilt with a collar), see `TunnelKit_Plan.md`.

# Handoff 2026-12-22: cave tasks and the former Mistral jobs (Claude subagent)

Branch `new-cavesystem`. Nothing is committed. All work was offline: the running Workbench had another project open, so
nothing was imported, rebuilt or seen in the engine. Staging, scripts and logs are in
`C:\Users\nomisum\Documents\shashpul_scratch\caves_agent_2026-12-22\`.

## Changes in the addon

| File | Change | Backup |
|---|---|---|
| `Assets/Tunnels/Cave/Modular/TT_Cave_Shell_NuttyPutty.fbx` | 132 loose flake bodies and TT_Wood fragments (outside the shell, around the old island box) removed; main body (176,988 faces) and the 2 outlet rings unchanged; TT_Wood slot kept on one 2 cm² triangle per LOD so no slot empties | `Documents\Shashpul_cave_grid\levels_2026-12-21\nutty_before_flakes_2026-12-22\` (FBX + xob.meta of 12-21 19:56) |
| `Assets/Tunnels/Cave/Data/TT_Cave_Water.emat` | MatPBRBasic with the cave recipe: `DiffuseIBL/SpecularIBL/Ambient 0 0 0 1`, `DisableFog 1`, AlphaBlend 0.62, dark green-black, roughness 0.06, AddWetness | `TT_Cave_Water.emat.bak` next to it, and `shashpul_scratch\...\backup_water\` |
| `Assets/Tunnels/Cave/Islands/TT_Cave_Island_Opaque.emat`, `TT_Cave_Island_Alpha_I1/I2/I3.emat`, `Assets/Tunnels/Cave/Modular/Data/TT_Wood.emat` | added `DiffuseIBL 0 0 0 1`, `SpecularIBL 0 0 0 1`, `Ambient 0 0 0 1`, `DisableFog 1` (they had none, so the islands and the wood showed sky light / fog underground) | `shashpul_scratch\...\backup_emats\` |
| 113 `Prefabs/Tunnels/Support/Pieces/*_Sup*.et` + `Prefabs/Tunnels/Support/Sup_Demo.et` | built-in cable children removed (113 inline `TT_Sup_Wire*/TT_Sup_WireL*` mesh children, 4 `Sup_Wire_*.et` children in the demo). Lamps, frames, detail models untouched. Script `decable.py`, report `decable_report.json` | `shashpul_scratch\...\backup_decable\Prefabs\...` (all 114 originals) |
| `Docs/blender/tunnel_clay_room.py` | warp along a smoothed normal field; warp and relax hold back any vertex whose move turns a face over; decimate ratio 0.975 | `Docs/blender/tunnel_clay_room.py.bak20` |

`TT_Cave_Island_Day.emat` (test material on `TT_IslandTest_Slab`) was left as it is on purpose.

## Per task

### 1. GZ_CaveDeco.c (slope burial, size variety, vertical pairs, LOD)
The live file (27,521 bytes, 12-21 19:58:44) holds all the new code: `Seated` 8 samples at 0.9 radius plus a
size-dependent sink; pairs share one vertical line, big pairs over the middle allowed in rooms > 6 m / > 9 m;
showpieces scale to the room (0.9-1.8); columns pick from all fitting models and are stretched by both buried ends;
heroes `area/60`, 2-24. Lint by reading: no ternaries, no shadowed declarations, only calls that already compiled in
this file or in the base game (`Math.Clamp`, `Math.ClampInt`, `RandFloatXY`, `float a, b;`). **Not compiled.**
The last compile (12-21 19:51:51, 237 files, no error) was before the final edit. `GZ_CaveDecoAssets.c` (92 entries,
20:22) is not compiled either.

### 2. Decoration models
Static check (`guid_check.py`): 256 files, 1,551 references, 0 broken. 91 models with 3 LODs each, max LOD0 14,396 tris,
colliders 200 tris on the solid kinds (Straws/Curtains have none on purpose), `Deco_Base.et` LODFactors 6 5 4.
51 FBX are not imported yet; the 12-21 log has "Wrong GUID" for 16 deco xobs and TT_Wood, which is the known
"added to a running Workbench" case. Needs a Workbench start with Shashpul.

Pre-existing finding, not changed: the cave prefabs reference `Prefabs/Structures/Core/ProbeHouse_Base.et` under the
base-game GUID 565470F7BA530E0D, while the addon's own file at that path has F927FFB4B5E4378D. The statue references
`Assets/Rocks/Granite/Data/clay_without_bricks_rock.emat`, which has no meta.

### 3. Debug-cave plugs and mouth caps
`plug_fit.py`: 55 outlets x 9 plugs = 495 fits, 0 ray escapes, 0 back faces on the rind or the plug; the plug always
sits 2.15-3.51 m inside the bay and fills it. Mouth ring points read from all 10 mouthpiece FBX (empty "1" at y 3.4)
match the patched tunnel catalog exactly. The user's report (12-21 14:52) predates the plug rebuild (15:00) and the
ring fix (19:58), and the last debug cave (19:52) was built with the old catalog. No code change; needs the user's
rebuild of both catalogs and the debug cave. The tunnel catalog still has old bbox/TOP lines for the mouths.

### 4. Nutty Putty
Installed file checked: open edges 0, ray probe 1 back-face hit in 45,000 rays, floor 5,252 samples of which 17 lack
collider - all at the two outlet ends where the tunnel piece's floor takes over; collider 26,000 tris, 0 open edges.
The "island" was the cloud of loose flakes and wood bits outside the shell next to the old island box. The fall
through the floor is not reproduced by the probe: the collider covers the walkable floor. Needs a walk test.

### 5. Cave water
Cause: the material had no IBL/ambient zeroing, so it mirrored the sky probe (the fog tint). Fixed as above. Not seen.

### 6. Cable kit (T = re-string)
Compiled 12-21 19:51:51 without error (Mistral's `ReStringSelectedRun`, backup `GZ_CableKit.c.bak`). Not tested.

### 7. Shell defects
`shell_leaks.py` on 35 models (15 shells, 10 links, 10 mouths): 0 open edges away from the openings; back-face hits
Collapse 1, Tri 1, Undercut 2, NuttyPutty 1 of 45,000 rays each, links and mouths 0. Each is one folded triangle
(11-74 cm², manifold, neighbour normal dot -0.8 to -0.98): left as they are. The check was validated on the
pre-fix Collapse (16 open edges) and Travertine (4). All cave and deco emats pass the fog/IBL check now. The old
tunnel kit's `TT_Ground.emat` / `TT_Ground_Mouth.emat` have no DisableFog (not changed).

### 8. Mouths and links
Nothing changed. What to look at is in the user list below.

### 9. Clay room (dark slits)
Cause found by logging folded faces after every low-mesh step: bevel 87, relax 164 (but 2.98 m² folded area: Laplace
moves on the game mesh's long fan triangles), warp 3,353 (each vertex pushed along its own normal folds the narrow
bevel strips). The slits were such folds at the upper reveal corners: the ray probe from the overview camera hit 31
back faces at opening 1, at z 1.9-2.3 m where the reveal meets the room wall.

Fix in `Docs/blender/tunnel_clay_room.py` (backup `.bak20`): warp along a smoothed normal field of the original room
(`CL_WARP_R` 0.45 m); warp and relax halve the move of every vertex whose face would turn over (faces under 0.2 cm²
do not count), up to 10 rounds; decimate ratio factor 0.975 (0.985 overshot the budget after the fix).

Run 21 (headless, output `C:\Users\nomisum\Documents\Shashpul_clay_room\run21\`, the previous run stays in the parent
folder): LOD0 38,967 (budget 39,120), LOD1 20,833, LOD2 10,999; folded faces 2,186 -> 387, folded area 5.7 m² ->
0.31 m² (the original room has 0.34 m²); back faces through the three openings 31/5/14 -> 0/0/0 (original 17/13/1,
grazing hits on the rim); ray escapes 7 (original 7); opening gap p95 2.1 cm. `overview_after.png`: the corner slits
are gone; a thin dark line remains along the right reveal edge at two heights, probe finds no back face there (likely
shadow at the bevel, unconfirmed). Close-up at 42 cm: crisp, no black triangles. Nothing installed; the room files are
another session's area.

### 10. Built-in cables (Mistral job B)
Done for the support pieces (table above). No world layer references a removed child ID or a wire model directly;
the install scripts already leave cables out unless `TS_CABLES=1`. **Blocked:** the 15 `Prefabs/Tunnels/Rooms/Room*.et`
with `TT_Pow_*` (rooms are another session's area; needs `lamp_arms.py` first). The now unused `TT_Sup_Wire*` models
and `Sup_Wire_*.et` stay in place.

### 11. Old tunnel optimisation (~30k per piece + baked normals)
Not started: it needs before/after pictures approved by the user before any install, and a choice of which pieces
first (Dogleg_L 172,608 tris, the 7 rock pieces 86-173k, frames 80-93k, collapse piles 114-139k).

### 12. Anchor wires / clay rooms concept
Superseded: powerlines are placed by hand (own tool), clay rooms became `tunnel_clay_room.py` (task 9).

## User actions, in order

1. Start Workbench with **Shashpul** (a restart; the 51 new deco FBX, their textures and the emats import). Check the
   newest `console.log` for `Failed to load` and `Wrong GUID`.
2. Script Editor: compile. Confirm in `script.log` that `GZ_CaveDeco.c` and `GZ_CaveDecoAssets.c` load without error.
3. If not reimported by themselves: rebuild `TT_Cave_Shell_NuttyPutty.xob`, the water plane and island xobs.
4. GZ tool: Rebuild catalog (tunnel **and** cave), then Build debug caves. Check that every plug seals its opening and
   every mouth cap sits on its ring.
5. Walk Nutty Putty end to end (floor, the former island spot from outside).
6. Hall_Lake: water under the lamps (no fog glow, reflects only lamps); the Dressed variant: islands without haze.
7. Cable kit: string a run, drag a ring, press T, undo.
8. Mouths and links: collar variant and half length at all 10 mouths; LOD switching with Diag "Colorize objects LODs"
   on the decorations (factors in `Deco_Base.et`).
9. Tunnel support pieces: no cables left, lamps still hanging; open `Sup_Demo.et` once.
10. Decide on task 11 (which pieces first) and on the room prefabs' cables.

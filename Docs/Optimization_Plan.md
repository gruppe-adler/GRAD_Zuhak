# Release size optimization plan

Status: **Step 1 duplicates, `Cave_Limestone`, and 4 unplaced `Cliff_Sandstone_*` cliffs applied 2026-12-25** (59 files / 169.7 MB disk / 56.7 MB shipped removed; `CliffLayer_ScreeWarm_BCR` pilot and Steps 2–5 still pending). Written 2026-12-18 after the texture audit (memory note `texture-sharing-audit-2026-12-18`).

Release size today (compiled files only: `.xob`, `.edds`, materials, prefabs, layers, terrain): **about 6.4 GB**, summed from the working folder, not from a built pak.
Cliffs are 2.4 GB of that, cave and tunnel models 1.05 GB.

## How every change is signed off

No change goes to the real assets before you have seen an example of it.

1. **Pilot pair.** For each step I build the changed version of one or two chosen assets under **new file names** (new textures, new materials, new prefab, no copied metas, so Workbench assigns fresh GUIDs; this respects the "never stage copies of metas" rule). The original stays untouched.
2. **Side by side in the world.** Original and pilot stand next to each other at a spot you name, so you flip between them in one view. I remove them again after your verdict (no test entities left in the open world).
3. **Three fixed views per pilot**, same camera for both: 0.4 m (AGENTS.md rule 5), about 5 m, about 40 m. I also hand you the numbers (error, size).
4. **Your verdict per step:** accept, reject, or accept with a limit (for example "only for cliffs bigger than 40 m"). The verdict is written into the table at the bottom.
5. **Rollout only for accepted steps**, as a background batch, then a log check and a measured size report.

Where the pilots are chosen: the **worst case I measured**, plus one typical asset, so you judge the downgrade at its ugliest.

When the downgrade is actually visible (assumption: 1080p, 70 degree vertical FOV; I have not checked the game's real settings): one texel fills one screen pixel at about 20 m for a 38 px/m cliff map and about 40 m once that map is halved. Beyond that distance the engine already shows the 2048 mip of today's 4096 maps, so there is no difference. Only the 0.4 m and 5 m views can show a loss; the 40 m view is the control.

## Steps, lowest risk first

### Step 1: changes with no visible difference (about 65 MB)

| Item | Saving | What is checked |
|---|---|---|
| Mosque `ConcreteDark_NMO` and `Concrete_NMO` are byte-identical; `MosqueLayer_Marble_NMO` and `MosqueV5Layer_Trim_NMO` `.edds` are byte-identical | about 11 MB | repoint the materials to one file, delete the twin; hashes before and after |
| `Castle3/Textures/lehm3_albedo` equals `worlds/raw_textures/lehm3_albedo_co` | about 20 MB | same |
| `Cave_Limestone` BCR + NMO, referenced by nothing | about 11 MB | delete; GUID scan before and after |
| `CliffLayer_ScreeWarm_BCR` (one user: `Stairs_DesertStone_01`) is Scree times a per-channel gain of 1.5 to 1.8 (correlation 0.999) | up to 22 MB | **open question:** Scree is darker, so the gain must be `Color > 1`. I do not know whether MatPBRMulti accepts that (terrain Color clamps at 1). Test on the stairs first. If it clamps, the fallback is ScreeWarm at 2048 (saves about 17 MB) |

Sign-off example: the stairs with ScreeWarm vs. Scree plus Color (the only step here that can differ visibly). The rest is hash-verified, no look needed.

### Step 2: 8 cave masks 4096 to 2048 (about 45 MB)

Rooms: `TT_Room_Drip_A/B/D`, `TT_Cave_Room_Grotto`, `TT_Cave_Hall_TwoLevel`, `TT_Cave_Room_SwimThrough`, `TT_Cave_Grotto_Sump`, `TT_Cave_Grotto_NuttyPutty`. The other 29 are already 2048.
Risk: formations got their own dense mask area on purpose (see `cave-kit-project` memory), so check stalagmites and the flowstone to rock transition.
Pilot: `TT_Room_Drip_A` (biggest mask, 11 MB), views at a formation root, a flowstone sheet, a plain wall.

### Step 3: cliff masks 4096 to 2048, 61 cliffs (about 310 MB shipped, about 510 MB of source `.tif`)

Measured on 8 cliffs: mean error 0.4 to 1.1 of 255, so this should be invisible. The one real risk is the island border: averaging an island edge with black padding darkens a rim, so the tool pads each island outward before shrinking (coverage taken from the FBX UVs, headless Blender with `--factory-startup --python-exit-code`).
Pilots: `Cliff_DesertFortress` (worst measured, 7.5% of pixels off by more than 8) and `Cliff_DesertRockSpire04` (small, 84 px/m, the kind you walk up to).
Views: ledge with sand, crevice with scree, the foot of the cliff.

### Step 4: cliff NMOs 4096 to 2048 (about 520 MB shipped, about 780 MB source), the only real quality trade

Measured: normal error 0.6 to 1.7 degrees on average, 4 to 13 degrees at the worst 1% (micro relief gets softer; large forms and AO stay). Normals are shrunk as vectors and renormalised, AO and metalness averaged, same padding rule as step 3.
Pilots, chosen to show both ends:
- `Cliff_RidgeCliff03`, worst measured (1.73 degrees mean)
- `Cliff_RedRockPlatformA`, typical large cliff (0.56 degrees)
- `Cliff_TunnelWalk`, 88 px/m and walked up to: the candidate for staying at 4096

Possible verdicts: all at 2048; all except the tunnel-entry cliffs and the 25 m spires; or reject. A **tiered** rule costs part of the 520 MB; I will recompute the saving from the rule you pick.

### Step 5 (experiment, decide after step 4): no global NMO at all

Blank `GlobalNMOMap` on one pilot cliff and look. If the loss of crevice shadow is acceptable, this would save the whole NMO set (740 MB shipped) instead of 520 MB. Unknown until seen; it may well fail on AO.

### Plan B if step 4 is rejected: repack UVs

Atlas coverage is 48% on average, so repacking to about 75% gives about 1.6 times the density at the same size. Costs a re-run of the cliff pipeline for all 61 cliffs and a new look at every mask. Only worth it if the 2048 NMO is judged too soft.

### Not recommended unless you ask: Cream layers as a Color tint

The five `*Cream_BCR` layers (about 90 MB shipped) are a different grade, not a tint (fit correlation 0.85 to 0.93), so replacing them changes the look of every Sandstone variant. I expect a reject, so no pilot unless you want one.

### Later, same rule on other families

Rock debris (NMO + MASK about 180 MB), DirtWall (about 250 MB of maps) and structures use the same per-asset map pattern. Once steps 3 and 4 are decided, the same rule can be offered there; I have not measured their error, so each needs its own pilot. Rough ceiling about 0.3 GB.

## Where this lands

| After | Shipped size (estimate) |
|---|---|
| Today | 6.4 GB |
| Steps 1 to 3 | about 6.0 GB |
| Steps 1 to 4 (all cliffs 2048) | about 5.5 GB |
| Step 5 works, instead of 4 | about 5.3 GB |
| Plus other families | about 5.2 GB or less |

All figures assume a 2048 `.edds` is about 0.3 times the 4096 one (from the four cliff masks already at 2048). **The pilots replace that assumption with real sizes**, and I will rewrite this table from them.

Not in this plan: the cave models (805 MB `.xob`) and tunnel kit models (248 MB). Texture work does not touch them; they need a separate LOD and triangle review.

## Safety and mechanics

- Originals are in git `HEAD` (working tree was clean). Rollback of a step is a checkout of its files.
- Source `.tif` files are replaced in place at 2048 with the same name and channel layout, so the `.meta` GUIDs and all materials stay valid; the UVs are 0 to 1 so no model changes.
- Write order in a running Workbench: textures first, wait for the `.edds`, then materials. After each batch I search the newest `console.log` for `Failed to load` and `Wrong GUID`. A modal Reimport dialog stalls rebuilds: I check for one.
- Batches run in the background, never behind a sleep loop.
- Nothing is committed unless you ask. Git history only grows (the old 4096 blobs stay), so the clone size does not shrink from this.
- The tool does not exist yet: `Prefabs/Rocks/Cliffs/_Tools/downscale_maps.py` (pad, shrink, write; dry-run prints sizes and errors).

## Decisions I need from you

1. The four unplaced `Cliff_Sandstone_*` cliffs (models and masks ship but are in no layer): keep or delete?
2. Test spot in the world for the side-by-side pilots.
3. Tunnel-entry cliffs (`Cliff_Tunnel*`): treat as hero assets that stay at 4096 unless the pilot says otherwise?

## Sign-off log

| Step | Pilot | Verdict | Limit / note | Date |
|---|---|---|---|---|
| 1 duplicates, Limestone, 4 unplaced `Cliff_Sandstone_*` | hash & GUID check | Accepted & verified | 59 files removed (169.7 MB disk / 56.7 MB shipped); verified clean in `logs_2026-12-25_20-57-07` | 2026-12-25 |
| 1 ScreeWarm | Stairs_DesertStone_01 | | | |
| 2 cave masks | TT_Room_Drip_A | | | |
| 3 cliff masks | DesertFortress, DesertRockSpire04 | | | |
| 4 cliff NMOs | RidgeCliff03, RedRockPlatformA, TunnelWalk | | | |
| 5 no global NMO | one cliff | | | |

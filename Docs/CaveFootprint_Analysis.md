# Cave footprint analysis: welded rooms vs modular shells, islands and adapters

Written 2026-12-19. Analysis only: nothing in the addon was changed, nothing committed. Every number is tagged **measured** (read from files in the addon, counted with Blender 4.5 headless on the FBX) or **assumed** (listed in section 3 so you can change it). **No engine-measured memory figure appears here.** Section 7 says how to get one.

## 1. Short answer

**The footprint goal is intact, but the margin is smaller than the plan suggests and it moved from memory to per-frame cost.**

- **On disk (R=37):** welded today ~1,019 MB; welded + reduce (Hall_Lake pilot extrapolated) ~571 MB; modular 143 to 288 MB depending on shell variants S (R/4 to R). Modular is 3.5 to 7x smaller than today and 2 to 4x smaller than the reduce route.
- **Resident, 6 rooms in streaming range (assumed):** welded ~226 MB, reduced ~153 MB, modular ~128 to 145 MB. So modular is 36 to 43% below today but only 5 to 16% below the reduce route, because five 4.4 MB / 60k-triangle mouth adapters (22 MB) and the 13 shared layer textures (72.7 MB, now 50 to 57% of the resident set) dominate. S barely matters for resident memory, it matters for disk and download.
- **Texture count falls the most:** 50 unique textures (37 masks) to 17 (13 layers + shell mask + 3 opacity maps). The modular shell needs no per-room mask or baked NMO.
- **Asset count does not fall at S=R:** 172 vs 177 unique resources (3 per shell + 4 per island + 2 per adapter + 1 dressed prefab per room). It falls to 88 to 115 at S=R/4 to R/2.
- **What got worse is per frame:** entities per room 6 to 14, draw sections 3 to 20, LOD0 triangles in a fully visible hall ~160k (shell + 6 islands) + 85 to 120k for two adapters, against 60k for the reduced welded room and 225k for today's. The shell alone (90k) is already above the reduced pilot room (86.7k).
- **Break-even:** modular wins on disk from 1.2 rooms (vs today) and ~3 rooms (vs reduce route); in resident memory from ~3 loaded rooms (vs reduce route). Shell variants may rise to ~2.5x R (92 for R=37) before modular loses on disk, so free-angle sockets must not multiply shells; let the adapters absorb the angle.

## 2. Baseline: the welded cave kit today (measured)

What was counted: all 37 room/piece models in `Assets/Tunnels/Cave/` (5 Bamiyan, 3 Brk, 24 TT_Cave_*, 5 TT_Room_Drip). Excluded: 2 water planes (404 B) and `TT_Statue_GruppeAdler` (not a cave room). Triangles: FBX imported into Blender, `loop_triangles` per LOD object (`_LOD0/1/2`) and per collider object (`UTM_*`). xob/edds: file sizes. Entities: blocks in the `.et` that are an entity (Building/GenericEntity/probe/volume), approximate. `Hall_Lake` is already the reduced pilot (original in brackets: 324,019 / 97,204 / 49,864 tris, 28.1 MB xob, 2.77 MB mask, no NMO). The 5.6 MB layer textures are shared and counted once in section 2.2.

### 2.1 Per room

| Room | xob MB | LOD0 | LOD1 | LOD2 | collider | slots | biggest slot (LOD0) | MASK MB | NMO MB |
|---|--:|--:|--:|--:|--:|--:|--:|--:|--:|
| TT_Bamiyan_Chamber_Breakdown | 18.5 | 180,960 | 54,288 | 33,808 | 21,999 | 2 | 115,117 | 2.44 | 0.00 |
| TT_Bamiyan_Grotto_Travertine | 20.0 | 173,322 | 51,996 | 35,408 | 21,998 | 3 | 114,287 | 3.35 | 0.00 |
| TT_Bamiyan_Hall_Sanctuary | 17.0 | 165,959 | 49,786 | 31,072 | 20,000 | 2 | 108,419 | 2.47 | 0.00 |
| TT_Bamiyan_Pass_FaultSlot | 17.9 | 170,958 | 51,286 | 23,464 | 21,999 | 2 | 109,267 | 2.70 | 0.00 |
| TT_Bamiyan_Pass_Karez | 23.3 | 210,955 | 63,286 | 36,472 | 23,999 | 2 | 157,316 | 3.63 | 0.00 |
| TT_Brk_Breakthrough | 14.8 | 137,355 | 41,206 | 19,838 | 13,998 | 5 | 40,663 | 2.83 | 0.00 |
| TT_Brk_Cutting | 13.9 | 130,375 | 39,112 | 17,108 | 13,997 | 5 | 36,776 | 2.68 | 0.00 |
| TT_Brk_Hole | 12.4 | 116,660 | 34,998 | 16,622 | 14,000 | 5 | 41,053 | 2.74 | 0.00 |
| TT_Cave_Chamber_Bubble | 12.1 | 127,946 | 38,382 | 14,648 | 9,527 | 3 | 86,483 | 3.18 | 0.00 |
| TT_Cave_Chamber_Cleft | 10.6 | 115,780 | 34,734 | 17,004 | 13,993 | 3 | 82,345 | 2.66 | 0.00 |
| TT_Cave_Crawl_Rubble | 14.7 | 154,212 | 46,263 | 24,592 | 15,713 | 3 | 111,646 | 3.52 | 0.00 |
| TT_Cave_Grotto_Crawl | 9.9 | 102,348 | 30,704 | 18,458 | 13,715 | 3 | 69,835 | 2.28 | 0.00 |
| TT_Cave_Grotto_NuttyPutty | 23.8 | 202,801 | 81,178 | 76,558 | 31,989 | 3 | 102,139 | 4.52 | 0.00 |
| TT_Cave_Grotto_Sump | 18.5 | 183,361 | 55,008 | 30,122 | 12,447 | 3 | 120,554 | 8.09 | 0.00 |
| TT_Cave_Hall_Lake | 8.8 | 86,701 | 34,671 | 13,871 | 35,998 | 3 | 39,513 | 2.76 | 3.82 |
| TT_Cave_Hall_ThreeTier | 23.4 | 275,467 | 82,640 | 40,352 | 31,999 | 3 | 167,319 | 2.63 | 0.00 |
| TT_Cave_Hall_TwoLevel | 17.3 | 224,253 | 86,824 | 26,206 | 42,757 | 3 | 135,285 | 8.12 | 0.00 |
| TT_Cave_Jct_Island | 39.0 | 351,358 | 108,654 | 89,528 | 19,995 | 3 | 292,391 | 3.39 | 0.00 |
| TT_Cave_Jct_Tri | 20.2 | 191,309 | 57,392 | 30,950 | 15,993 | 3 | 119,172 | 3.50 | 0.00 |
| TT_Cave_Ledge_Cascade | 21.2 | 220,215 | 66,064 | 34,286 | 18,998 | 3 | 133,235 | 3.24 | 0.00 |
| TT_Cave_Ledge_Collapse | 24.0 | 310,865 | 93,258 | 31,086 | 39,999 | 3 | 202,048 | 2.38 | 0.00 |
| TT_Cave_Ledge_Switchback | 18.9 | 225,891 | 67,766 | 36,134 | 23,996 | 3 | 145,920 | 2.70 | 0.00 |
| TT_Cave_Pass_Crack | 9.9 | 115,084 | 34,524 | 14,372 | 13,999 | 3 | 75,665 | 2.06 | 0.00 |
| TT_Cave_Pass_Flooded | 11.8 | 117,226 | 35,166 | 19,926 | 14,000 | 3 | 68,295 | 2.75 | 0.00 |
| TT_Cave_Pass_GalleryCrawl | 19.1 | 181,808 | 54,542 | 23,716 | 19,997 | 3 | 109,581 | 3.01 | 0.00 |
| TT_Cave_Pass_Meander | 39.3 | 353,064 | 112,034 | 90,390 | 19,973 | 3 | 276,871 | 3.27 | 0.00 |
| TT_Cave_Pass_SqueezeC | 10.2 | 92,461 | 27,738 | 15,498 | 11,998 | 3 | 58,042 | 2.96 | 0.00 |
| TT_Cave_Pass_SqueezeP | 11.1 | 101,521 | 30,456 | 21,192 | 15,997 | 3 | 60,568 | 2.41 | 0.00 |
| TT_Cave_Room_CrawlSlab | 26.2 | 335,312 | 100,592 | 33,530 | 20,000 | 3 | 259,492 | 2.35 | 0.00 |
| TT_Cave_Room_Grotto | 24.1 | 276,060 | 109,356 | 38,468 | 40,722 | 3 | 104,504 | 8.62 | 0.00 |
| TT_Cave_Room_Pillars | 19.3 | 233,220 | 69,965 | 38,854 | 21,450 | 3 | 173,550 | 3.02 | 0.00 |
| TT_Cave_Room_SwimThrough | 14.0 | 186,292 | 69,932 | 23,316 | 41,329 | 3 | 127,043 | 6.24 | 0.00 |
| TT_Room_Drip_A | 40.6 | 485,828 | 191,521 | 67,883 | 42,295 | 3 | 207,866 | 11.11 | 0.00 |
| TT_Room_Drip_B | 41.1 | 521,314 | 205,584 | 72,833 | 42,782 | 3 | 243,028 | 10.03 | 0.00 |
| TT_Room_Drip_C | 35.6 | 357,836 | 107,349 | 74,866 | 19,994 | 3 | 303,676 | 3.43 | 0.00 |
| TT_Room_Drip_D | 38.0 | 463,742 | 184,216 | 65,639 | 42,783 | 3 | 187,178 | 10.07 | 0.00 |
| TT_Room_Drip_E | 43.7 | 445,784 | 194,605 | 114,820 | 18,726 | 3 | 294,560 | 2.60 | 0.00 |
| **Total (37)** | **784** | **8,325,603** | **2,797,076** | **1,412,890** | **865,154** | | | **149.8** | **3.8** |
| Average | 21.2 | 225,016 | 75,597 | 38,186 | 23,383 | | | 4.05 | |

Per room also: 1 `.emat` (MatPBRMulti, all slots of the room map to it; 37 emats), 1 prefab, about 6.0 entities per prefab (range 3 to 9), 29 of 37 rooms have their own power-cable xob in `Assets/Tunnels/TT/Support/Rooms/` (12.2 MB, avg 0.42 MB). Hall_Lake: 9 entities (Building, probe, probe volume, water plane, cable, 4 lamps).

Bytes per triangle in the xob: Hall_Lake original 28.1 MB / (324k+97k+50k+36k collider) = 55 B/tri; pilot 8.81 MB / 171k = 52 B/tri; shell 6.44 MB / 138k = 47 B/tri; mouth 4.4 MB / 90k = 49 B/tri; islands ~30 B/tri. So the xob size tracks the summed triangles of all LODs plus collider at roughly 50 B/tri, and the xob is the best proxy for resident geometry.

### 2.2 Shared and kit-wide

| Item | Count | MB | Note |
|---|--:|--:|---|
| Layer textures referenced by room emats (Chalk, Dripstone, Flowstone, Gravel, Sandstone, Sediment BCR+NMO, Mud BCR) | 13 | 72.7 | 5.59 MB each (2K), counted once. The folder holds 23 + a diagram (128.6 MB) because other kit emats use the rest. |
| Per-room MASK `.edds` | 37 | 149.8 | 2.06 to 11.1 MB each; 6 rooms are 6 to 11 MB. |
| Baked NMO | 1 | 3.8 | Hall_Lake only; the emat in the addon does not reference it right now (`withNMO.bak` is the staged version). |
| Room xobs | 37 | 784 | |
| Room cable xobs | 29 | 12.2 | |
| Room emats / prefabs | 37 / 37 | ~0.1 | text |

**Welded kit on disk, R=37: about 1,019 MB** (784 xob + 12 cable + 150 mask + 73 layers). Triangles unique on disk: LOD0 8.33 M, all LODs 12.54 M, plus 0.87 M collider.

Side observation (not footprint): 33 of the 37 FBX have a material slot above 65,000 triangles at LOD0 (largest 303,676 in Drip_C). CLAUDE.md says the XOB counter wraps silently above that. The rooms were imported and work in the editor, so the xob either splits sections itself or the limit is per section, but I did not verify which. The modular shell keeps every slot under 19k for LOD0 and 34k for the ground slot.

## 2b. New components (measured)

| Component | xob MB | LOD0 | LOD1 | LOD2 | collider | slots | extra textures | other |
|---|--:|--:|--:|--:|--:|--:|---|---|
| Shell TT_Cave_Shell_Hall_Lake | 6.44 | 90,000 | 26,998 | 15,298 | 6,000 | 4 used (Earth x3 slices, Ground) | none; shared `TT_Shell_MASK` 256x16 = 1.3 KB | 1 emat shared by all shells (+Day) ; relief comes from the layer NMOs, no baked NMO |
| Island I1 | 0.75 | 16,796 | 6,108 | 1,832 | 699 | 2 (Island opaque, IslandRim alpha) | opacity map `I1_A.edds` 7.9 KB | 1 alpha emat each, 1 shared opaque emat, 1 prefab |
| Island I2 | 0.69 | 15,450 | 5,617 | 1,685 | 700 | 2 (Island opaque, IslandRim alpha) | opacity map `I2_A.edds` 6.8 KB | 1 alpha emat each, 1 shared opaque emat, 1 prefab |
| Island I3 | 0.62 | 13,921 | 5,061 | 1,517 | 700 | 2 (Island opaque, IslandRim alpha) | opacity map `I3_A.edds` 7.7 KB | 1 alpha emat each, 1 shared opaque emat, 1 prefab |
| Mouth 1 Cleft (v1) | 4.63 | 59,999 | 20,999 | 7,199 | 1,500 | 2 (Earth, Ground) | none yet (no UVs, user is texturing) | emats in Mouths/Data |
| Mouth 2 Slot (v1) | 4.53 | 59,999 | 20,998 | 7,199 | 1,499 | 2 (Earth, Ground) | none yet (no UVs, user is texturing) | emats in Mouths/Data |
| Mouth 3 Funnel (v1) | 4.31 | 60,000 | 21,000 | 7,198 | 1,498 | 2 (Earth, Ground) | none yet (no UVs, user is texturing) | emats in Mouths/Data |
| Mouth 4 Boulders (v1) | 4.26 | 59,999 | 20,998 | 7,198 | 1,499 | 2 (Earth, Ground) | none yet (no UVs, user is texturing) | emats in Mouths/Data |
| Mouth 5 Crawl (v1) | 4.40 | 59,997 | 20,997 | 7,197 | 1,498 | 2 (Earth, Ground) | none yet (no UVs, user is texturing) | emats in Mouths/Data |

Dressed Hall_Lake prefab: 16 entity blocks (9 as before + 7 islands: 3x I1, 4x I3). LOD0 in view = shell 90,000 + 3x16,796 + 4x13,921 = 196,072 against 324,019 for the original and 86,701 for the reduced pilot. (`CaveModular_Plan.md` still quotes an older 203,732.) Mouth presets 6 to 10 were not in the scratchpad yet when this was written (another agent is still producing them); they are counted as assumed connectors below, so A=10 and A=12 already stand in for them. Hero formations and room-to-room adapters beyond the five mouths do not exist yet: their sizes are assumed (section 3).

## 3. Assumptions (change here, then re-run the model script (`footprint\model.py` in the session scratchpad, not in the repo))

| Symbol | Value | Source |
|---|--:|---|
| R | 9 and 37 | request. R=9 uses 9 rooms with the 37-room averages. |
| Shell size vs Hall_Lake shell | x0.75 (4.8 MB xob, 67k LOD0) | **assumed**: average original room xob 21.2 MB / Hall_Lake original 28.1 MB = 0.75. The shell script targets 90k for any room, so small passes may be cheaper and big halls equal. |
| Shell variants S | R, R/2, R/4 | request |
| Island variants I | 3 now, 8 tried | each assumed 0.69 MB / 15,389 LOD0 (average of I1-I3) |
| Islands per room | 6 | Hall_Lake dressed has 7; smaller rooms fewer (**assumed**) |
| Adapter types A | 5 to 12 | first 5 = the measured mouths (4.4 MB, 60k LOD0); the other A-5 = **assumed** connectors 2.0 MB, 30,000 LOD0 |
| Adapters instanced per room | 2 | 4 sockets per room, each joint shared by two rooms (**assumed**) |
| Resident rooms K | 6 and whole cave | **assumed**: objects stream by distance, not by visibility; underground culling is unsolved, so rooms in range are loaded |
| Reduced welded (b) | xob x0.313, LOD tris x0.268, mask capped 2.76 MB, +3.82 MB NMO per room | **measured on one room** (Hall_Lake pilot), extrapolated to all |
| Resident memory | sum of xob + texture bytes of the distinct assets within K rooms | proxy. Real GPU geometry is probably 0.4 to 0.6 of xob bytes (vertex stride / index size not known). Ratios between scenarios are more reliable than absolutes. |

## 4. Scenarios

Unique assets = resource files that must exist (xob, texture, emat, prefab, cable xob). Welded: per room xob, mask, emat, prefab and cable (~4.8 per room incl. the 29/37 cables); (b) adds an NMO. Modular: per shell xob+prefab+cable, per island xob+opacity+emat+prefab, per adapter xob+prefab, plus one dressed prefab per placed room and 2 shell emats. Draw sections = number of material sections drawn per room at LOD0 (welded 3, shell 4, island 2, adapter 2).

### 4.1 R = 37

| Scenario | Unique assets | Unique textures | Disk MB (all) | of which xob | of which textures | Unique tris, all LODs | Entities / room | Draw sections / room | LOD0 tris / room (shell+islands) | + adapters | Resident MB, K=6 | Resident MB, whole cave |
|---|--:|--:|--:|--:|--:|--:|--:|--:|--:|--:|--:|
| (a) welded as today | 177 | 50 | 1,019 | 796 | 222 | 13.40 M | 6.0 | 3 | 225,016 | 0 | 226 | 1,019 |
| (b) welded + reduce (Hall_Lake pilot ratios) | 214 | 87 | 571 | 258 | 313 | 3.59 M | 6.0 | 3 | 60,210 | 0 | 153 | 571 |
| (c) modular S=37 I=3 A=5 | 172 | 17 | 288 | 215 | 73 | 4.36 M | 14.0 | 20 | 159,834 | 119,998 | 128 | 288 |
| (c) modular S=18 I=3 A=5 | 115 | 17 | 190 | 117 | 73 | 2.39 M | 14.0 | 20 | 159,834 | 119,998 | 128 | 190 |
| (c) modular S=9 I=3 A=5 | 88 | 17 | 143 | 71 | 73 | 1.45 M | 14.0 | 20 | 159,834 | 119,998 | 128 | 143 |
| (c) modular S=18 I=8 A=8 | 141 | 22 | 199 | 126 | 73 | 2.64 M | 14.0 | 20 | 159,834 | 97,498 | 137 | 199 |
| (c) modular S=18 I=8 A=12 | 149 | 22 | 207 | 134 | 73 | 2.82 M | 14.0 | 20 | 159,834 | 84,999 | 145 | 207 |
| (c) modular S=9 I=8 A=12 | 122 | 22 | 161 | 88 | 73 | 1.88 M | 14.0 | 20 | 159,834 | 84,999 | 145 | 161 |

### 4.2 R = 9

| Scenario | Unique assets | Unique textures | Disk MB (all) | of which xob | of which textures | Unique tris, all LODs | Entities / room | Draw sections / room | LOD0 tris / room (shell+islands) | + adapters | Resident MB, K=6 | Resident MB, whole cave |
|---|--:|--:|--:|--:|--:|--:|--:|--:|--:|--:|--:|
| (a) welded as today | 43 | 22 | 303 | 194 | 109 | 3.26 M | 6.0 | 3 | 225,016 | 0 | 226 | 303 |
| (b) welded + reduce (Hall_Lake pilot ratios) | 52 | 31 | 194 | 63 | 131 | 0.87 M | 6.0 | 3 | 60,210 | 0 | 153 | 194 |
| (c) modular S=9 I=3 A=5 | 60 | 17 | 143 | 71 | 73 | 1.45 M | 14.0 | 20 | 159,834 | 119,998 | 128 | 143 |
| (c) modular S=4 I=3 A=5 | 45 | 17 | 118 | 45 | 73 | 0.93 M | 14.0 | 20 | 159,834 | 119,998 | 118 | 118 |
| (c) modular S=2 I=3 A=5 | 39 | 17 | 107 | 34 | 73 | 0.73 M | 14.0 | 20 | 159,834 | 119,998 | 107 | 107 |
| (c) modular S=4 I=8 A=8 | 71 | 22 | 127 | 54 | 73 | 1.19 M | 14.0 | 20 | 159,834 | 97,498 | 127 | 127 |
| (c) modular S=4 I=8 A=12 | 79 | 22 | 135 | 62 | 73 | 1.37 M | 14.0 | 20 | 159,834 | 84,999 | 135 | 135 |
| (c) modular S=2 I=8 A=12 | 73 | 22 | 125 | 52 | 73 | 1.16 M | 14.0 | 20 | 159,834 | 84,999 | 125 | 125 |

### 4.3 Break-even, computed from the tables

| Comparison | Result | How |
|---|---|---|
| Modular (S=R, I=3, A=5) vs welded today, disk | wins from R >= 1.2 | fixed cost 24.2 MB (3 islands 2.1 + 5 mouths 22.1) / (25.6 - 5.2 MB per room) |
| vs welded + reduce, disk | R >= 2.9 (A=12, I=8: R >= 5.0); S=R/2: R >= 2.2 | fixed cost / (13.5 - 5.2 MB per room) |
| vs welded + reduce, resident | >= 3 loaded rooms if all five mouths are resident (K=6: 128 vs 153 MB) | 3 x 8.3 MB saved = 24 MB fixed cost |
| Shell variants S at which modular disk equals welded + reduce, R=37 | S ~ 92 (2.5 x R) | (571 - 72.7 - 24.2) / 5.16 MB |
| ... equals welded today | S ~ 178 (4.8 x R) | same with 1,019 |
| Islands per room before in-view LOD0 triangles exceed the original Hall_Lake (324k) | 15 (shell 90k + n x 15.4k; adapters excluded) | |
| ... exceed the reduced pilot Hall_Lake (86.7k) | never; the bare shell is already 90k | |

## 5. Effect of each idea on its own

Baseline for the deltas: R=37, S=18, I=3, A=5 (190 MB disk, 128 MB resident K=6).

| Idea | Assets | Textures | Disk | Resident | Entities / sections / tris in view | Verdict |
|---|---|---|---|---|---|---|
| Bare shell instead of welded room (welded to reduced welded to shell) | xob per room stays 1; cable xob stays | -37 masks, -1 NMO | xob 21.2 to 7.0 to 4.8 MB per room | per room 25.6 to 13.5 to 5.2 MB | tris LOD0 225k to 60k to 67k (shell only) | **Decrease**, the main saving. The shell must not need per-room textures. |
| Islands as separate objects | +4 files per variant (xob, opacity, emat, prefab) | +1 tiny per variant | +0.69 MB per variant (3 to 8: +3.4 MB) | +0.69 MB per variant in range | +6 entities, +12 sections, +92k LOD0 per room; but per-instance LOD and culling | Memory **neutral** (instances share the xob). The cost is per frame. |
| Alpha rim slot per island | +1 emat per island variant (opacity differs) | +1 opacity map, 7 KB each | ~0 | ~0 | +1 alpha-blended section per instance (+6 per room), 40 to 57% of island triangles sit in the rim slot, no shadow cast | Memory neutral; **overdraw and sorting risk**. A shared atlas opacity would drop the extra emats. |
| UV unwrap (polar, 2 UV sets) | 0 | 0 | 0 | ~0 | none measured; vertex count 0.51 per tri on islands, same as the shell | Neutral. Seam splitting cost was not measured separately. |
| Several adapters per socket (A 5 to 12) | +2 files each | 0 (user is texturing mouths: +1 mask each would add up) | +2.0 MB per connector, 4.4 per mouth; A 5 to 12: +14 MB | +up to 14 MB if all in range | adapters at LOD0: 60k (mouth) or 30k (connector, assumed) each, 2 per room | **Increase**, linear in A; the biggest fixed cost. |
| Free-angle sockets | if baked into shells: S multiplies by the number of angle sets (Hall_Lake variants A/B/C = x3) | 0 | S 18 to 54: +186 MB | none (only neighbours resident) | none | **Increase if the angle lives in the shell**. Put it in the adapters instead: each extra adapter costs 2 to 4 MB, each extra shell variant 5.2 MB plus a cable xob. |
| Per-shell power-cable xob | +1 xob per shell variant | 0 | +0.33 to 0.42 MB per shell | same | none | Small but easy to avoid: make cables modular too. |
| Dressed prefab per placed room | +1 prefab per room | 0 | text | 0 | the entities above | Count as assets, not as memory. |

## 6. Verdict

**Is the memory goal intact? Yes for disk and download, mostly for resident memory, no for per-frame cost.**

- Compared with what exists, modular is a large win (resident 226 to ~130 MB at K=6, disk 1,019 to 143 to 288 MB). Texture count 50 to 17.
- Compared with the reduce route that was already piloted (Hall_Lake 28.1 to 8.8 MB xob), modular saves less than it seems: ~25 MB at K=6, and nothing in triangles. What modular buys over reduce is **no per-room textures** (6.5 MB per room in the pilot: 2K mask + 3.8 MB NMO) and **repetition** (S < R). It is a fair trade only if S stays at or below R/2 and the adapters stay few.
- The biggest remaining resident block is no longer rooms but the 13 shared layer textures (72.7 MB of 128 MB). That is where the next saving is, not in more shell tuning.

### The three biggest risks

1. **Per-frame cost of the dressed room, not memory.** 14 entities and 20 draw sections per room, ~160k LOD0 triangles for shell + islands plus 85 to 120k for adapters, an alpha-blended rim per island, and underground culling is unsolved (rooms in streaming range are drawn). The reduced welded room is 60k triangles and 3 sections. If the frame time test fails, islands need a cheaper far LOD (they already drop to 6k and 1.8k at LOD1/2) or only 2 to 3 per room.
2. **Adapters are the dominant fixed cost and are not yet specified.** The five mouths are 4.3 to 4.6 MB and 60k LOD0 each, more than half a shell. They have no UVs and will gain textures; presets 6 to 10 will push A to 10+. Connector sizes are my assumption (2 MB, 30k). If every joint uses a mouth-sized piece, the adapters cost more than the shells they join.
3. **Shell variant explosion and visible repetition.** S=R/4 repeats a shell every four rooms (visible), S=R keeps every shell unique but costs 215 MB of xob against 117 MB at S=R/2. Free-angle sockets baked into shells multiply S (x3 for three angle sets, past the break-even of ~2.5 x R). Per-shell cables and lamps add a unique xob per variant.

Also unverified: the resident figures rest on K=6 loaded rooms, the shell scale 0.75 and the xob-as-proxy rule. If the real streaming radius loads the whole cave, use the right-hand column.

## 7. How to measure the real engine numbers in Workbench

Nothing below was run; this is a plan. What the BI wiki confirms: the Diag Menu opens in any 3D viewport (world or model preview) and has entries FPS, General, Counters, Render debug mode, Show AABB, Layers diag mode, Debug manual camera and Teleport; Statistics > Script profiler exists (not needed here); the **FPS Diagnostic plugin** (World Editor) captures FPS on a grid and writes a heatmap, with a Game-mode option that avoids Workbench overhead; the Model Editor has wireframe overlay, collider and volumetric-info toggles; the Texture Editor Details tab shows file size, surface size, mip count and format. The wiki page "Model Performance" also says an unretouched heavy model stays in memory for as long as it is in the world and that repeated complex elements should be split into instances, which is the idea behind islands. The wiki text I could read does not list the exact sub-entries of the Diag Menu counters, nor a resident-memory counter: check them in the menu.

**Procedure** (same empty test spot, identical camera, restart between variants, game mode via Play, not the editor viewport):

1. Variants: (A) one original welded room, (B) one reduced welded room, (C) shell + islands (dressed prefab), (D) C + 2 adapters, (E) 3 and 6 rooms of D, (F) the same with S=3 shells repeated.
2. **Memory:** Windows Task Manager, Details, add columns Dedicated GPU memory and Working set for the game process (or PowerShell `Get-Counter "\GPU Process Memory(*)\Dedicated Usage"`); record before spawning, 30 s after, and after walking out of range (does it fall = streaming works). This gives K directly.
3. **Draw cost:** Diag Menu > Counters / General: draw calls, triangles, visible entity count, frame time (CPU and GPU if shown). Fixed camera in the middle of the hall looking at the widest view, and one in a passage.
4. **Culling:** Show AABB and Render debug mode (wireframe or overdraw) to see whether rooms behind walls still draw and how heavy the alpha rims are.
5. **Exact asset bytes:** Texture Editor Details for one MASK, NMO, layer BCR (format, mips, surface size); Model Editor statistics for one shell and island, to replace the 50 B/tri xob proxy.
6. **Heatmap:** FPS Diagnostic plugin across the cave footprint for welded vs modular, Game-mode accuracy on.

Record per variant: GPU MB, RAM MB, draw calls, triangles, frame ms. Then rerun the model script with those numbers in place of the section 3 assumptions.

## 8. Notes on the data

- Triangle counts: Blender 4.5 headless import of every FBX, `loop_triangles`, per object `_LOD0/_LOD1/_LOD2/UTM_*` (colliders) and per material slot (script `count.py` in the session scratchpad; results `tris.json`, `new.json`).
- Original Hall_Lake figures come from `Documents/cave_reduce_backup/TT_Cave_Hall_Lake/` (FBX/xob backups).
- `.txo` files are Workbench intermediates and are not counted. Island/shell metas, FBX and TIFF sources are not counted (not shipped).
- Mouth presets 6 to 10 did not exist yet in the scratchpad `mouth\` folder (only presets 1 to 5 at s0/s20/s35 detail levels). They are represented by the assumed connectors.
- Nothing was written to the addon, nothing committed.

# Cave kit roster: 30 naked caves from the 37 welded rooms (plan, 2026-12-19)

Status: **plan only, nothing built from it yet, nothing committed.** Sizes and triangle counts of the existing rooms are measured
(`CaveFootprint_Analysis.md` section 2.1 and the `_info.json` boxes in `Assets/Tunnels/Cave/`). Everything marked "estimate" is my calculation, not a measurement.
Reason, rules and decisions behind it: `CaveModular_Plan.md` (no universal adapter, several distinct connector pieces, ring never visible).

## 1. The idea in one paragraph

No hero room. A cave is many small bare shells (30 types, each 6-20 m) joined by the 10 distinct mouths/connector pieces, with islands and later formations as
separate objects. Height comes from the pieces themselves (sockets at different floor heights, rubble and flowstone slopes, shafts with ledges), not from stair
or ramp objects. Variety comes from the number of different outlines and from where the sockets sit, not from size.

## 2. Is "large models are the most taxing" true? (what we know)

- **Memory and disk: yes, measured.** The 37 welded rooms are 784 MB of xob (avg 21 MB, 225k LOD0 triangles); the six biggest are 39-44 MB each.
  The 30 naked pieces below come to about 120 MB (estimate, section 6).
- **Frame time: not shown yet.** Smaller pieces only save rendering if the engine skips the ones you cannot see. Underground culling is unsolved in this project
  (`underground-culling` note: the no-cull FEATURE flag is needed and is now set only under terrain), so a cave of 30 pieces may draw all of them regardless.
  The footprint analysis also found entities per room 6 -> 14 and draw sections 3 -> 20 for the modular room. Smaller is better for memory; for frame time
  it is a hypothesis until the **turn test** (Workbench, same view, original Hall_Lake vs shell + islands) says so. That test is gate 0 below.

## 3. Rules that decide keep / shrink / kill

| Rule | Value | Why |
|---|---|---|
| Longest horizontal side (without stubs) | at most 20 m; vertical pieces at most 12 m high | no hero room; a 25 m piece is two pieces |
| Shell LOD0 (bare, no formations) | nook 25k, passage 30-40k, chamber 50-70k, vertical/junction 60-80k, hard cap 90k | pilot shell is 90k at 33 x 25 m; mouths are 60k |
| Collider | at most 6-8k | pilot 6k |
| Material slot | under 65k at every LOD | CLAUDE.md |
| Floor height at sockets | free; at least 12 of 30 pieces have sockets 1.5 m or more apart, at least 7 have 3 m or more | multi-level without stair pieces |
| Floor / roof relief | no flat plane (see the hard rule below); checked by the planned flatness measure | user rule |
| Walkable climb | slope at most 30 degrees, step at most 0.35 m, so 3 m of rise needs 5.2 m of run | measured limits in `CaveKit_Concept_30.md` 3.1 |

**Hard rule (user, 2026-12-19): no flat floor, no flat ceiling.** Floors and roofs are never a flat plane and never read as one. Reference photos the user sent: (1) a wide arch mouth whose
gravel floor rolls and slopes up to the walls under a roof of layered, overhanging rock; (2) a quarry-like chamber with several differently shaped arch exits, scree piled against every
wall so the floor is a bowl, roof uneven and stepped; (3) a passage with rock shelves, ledges and a pool, walls bulging into the route; (4) a stalactite hall with terraced pools and a
roof of different heights. What that means for a shell: macro undulation of the floor (bowl / scree slopes to the walls, ledges, low steps), a roof with relief and different heights
(pockets, overhangs, layers), entries of different shapes and sizes with scree aprons in front, not a plane with bumps.
Planned check (not written yet): for floor and roof separately, the share of area that lies within 3 degrees of horizontal over a patch of 2 m or more must stay below a limit (to be set from the
reference look; first measurement on batch 1: floors 25-42 % of the area within 3 degrees of horizontal (Hall_Lake shell 12.5 %), roofs 0.2-8 %: the floors are the problem), plus a minimum height range (floor p95 - p5 and roof p95 - p5 per room). Same family as the
axis-alignment histogram in `CaveModular_Plan.md`.

Two different reasons an original dies:
- **Density kill:** small footprint, huge triangle count because formations are welded in (Drip_A-D, Pass_Meander, CrawlSlab, Room_Grotto). The shape is fine; the naked rebuild fixes it.
- **Size kill:** the footprint itself is a hero room (Drip_E 28 x 115 m, NuttyPutty 29 x 39 x 23.5 m, ThreeTier, TwoLevel, Switchback, Collapse, Hall_Lake). Only the idea survives, rebuilt smaller.

## 4. What reuse means technically

- **Same generator, formations off.** `cave_shell_gen.py` rebuilds any wave-2 asset by key (`W2_ASSET=<key>`, same seed) and stops before formations. Keys that exist:
  squeezep, squeezec, crack, flooded, saddle, rubble, bubble, cleft, tri, star, sump, grottocrawl, breakthrough, hole, cutting, pillars, lake, lake_odd,
  cascade, collapse, gallerycrawl, threetier, switchback, nuttyputty, travertine, sanctuary, karez, faultslot, breakdown. These need only a shell build and the
  existing reduce/export/install scripts (Hall_Lake path).
- **Old generator (no key yet):** Drip_A-E, CrawlSlab, Pass_Meander, Room_Grotto come from `cave_dripstone_room.py` variants A-H. They need a shell option in that generator
  or a port to a wave-2 key. This is the largest piece of new work in the roster.
- **New-rooms generator:** TwoLevel and SwimThrough are `NR_shapes.py` SDF shapes (`newrooms/`). Shell mode needs a small hook as in `cave_shell_gen.py`.
- **Scaling down is a parameter change, not a copy:** `rx, ry, h` in the asset recipe, then the traversal check re-runs.
- Old welded FBX/xob stay in the addon until the replacement is in the world; nothing is deleted without asking (stale GUIDs in placed prefabs).

## 5. The roster of 30 (target) and what happens to each of the 37 originals

Class codes: P passage, X swim, C chamber, V height changer (multi-level), J junction, D dead end, T dug transition, K crawl room.
`dz` = floor height between the two furthest sockets (design intent from the recipes, not measured on the new shells).

| # | Piece | Class | From (original, LOD0 / xob) | Action | Target LOD0 | dz | Idea we keep |
|--:|---|---|---|---|--:|--:|---|
| 1 | Pass_Meander | P | Meander 353k / 39 MB | density kill, port to wave-2 key, shell | 35k | +1.1 | everyday winding connector; make 2 outline variants (mirror + own seed) |
| 2 | Pass_Crack | P | 115k / 10 MB | shell | 35k | +1.5 (6 degree floor rise) | tall leaning crack, sideways pinch |
| 3 | Pass_Flooded | P | 117k / 12 MB | shell | 35k | 0 | water-cut channel between ledges |
| 4 | Pass_SqueezeC | P | 92k / 10 MB | shell | 25k | 0 | crouch squeeze, standing ends |
| 5 | Pass_SqueezeP | P | 102k / 11 MB | shell | 30k | 0 | prone squeeze with a jog (no line of sight) |
| 6 | Pass_GalleryCrawl | P | 182k / 19 MB, 28 m | shorten to 16 m, shell | 40k | 0 | long crawl with rest pockets |
| 7 | Pass_FaultSlot | P | 171k / 18 MB, 8 m tall | shell, height capped at 8 | 40k | +2 | Bamiyan fault slot |
| 8 | SwimBore | X | SwimThrough 186k / 14 MB | **size kill, idea kept:** only the submerged S-bend bore + funnels as one connector; basins come from chambers with a pool | 30k | 0 (sockets 1 m above water) | the swim-through passage |
| 9 | Chamber_Bubble | C | 128k / 12 MB | shell | 45k | 0 | round dome |
| 10 | Room_Pillars | C | 233k / 19 MB, 18 x 18 m | shell, shrink to 13 x 12 as in the concept | 60k | +0.5 | slalom through columns (columns are shell geometry here) |
| 11 | Hall_Sanctuary | C | Bamiyan 166k / 17 MB | shell | 60k | 0 | Bamiyan hall |
| 12 | Chamber_Breakdown | C | Bamiyan 181k / 18 MB | shell | 60k | +1 | breakdown blocks |
| 13 | Grotto_Travertine | C | Bamiyan 173k / 20 MB | shell | 60k | +3 (terraces) | travertine terraces climb |
| 14 | Room_Drip_A | C | 486k / 41 MB | density kill, port, shell | 55k | 0 | dripstone room outline A |
| 15 | Room_Drip_B | C | 521k / 41 MB | density kill, port, shell | 60k | 0 | outline B |
| 16 | Chamber_Cleft | V | 116k / 11 MB, 11 m tall | shell | 55k | +3 (main vs high route) | tall cleft with a high second route |
| 17 | Ledge_Cascade | V | 220k / 21 MB | shell (original build failed the width check once; recheck) | 60k | +4.5 | flowstone cascade into gour steps |
| 18 | Ledge_CollapseCone | V | Collapse 311k / 24 MB, 27 x 28 m | **size kill:** rebuild at 16 x 16 | 70k | +4.2 | rubble cone, switchback up to a crest socket |
| 19 | Ledge_Ramp | V | Switchback 226k / 19 MB, 28 x 21 x 16 m | **size kill:** one floor change of 3.5 m instead of 15 m | 65k | +3.5 | zig-zag ledge climb |
| 20 | Hall_Gallery | V | TwoLevel 224k / 17 MB, 60 m long | **size kill:** 14 x 20 m, gallery 5.4 m up with a rubble ramp | 80k | +5.4 | gallery over a hall |
| 21 | Shaft | V | NuttyPutty 203k / 24 MB, 23.5 m deep | **size kill:** 8 x 8 shaft, spiral ledge, 6 m drop | 60k | -6 | the deep shaft |
| 22 | Ledge_Rift | V | new (concept) | new | 70k | +5.5 | rift with high gallery |
| 23 | Jct_Tri | J | 191k / 20 MB | shell | 60k | 1.2 to 2.2 | 3-way, stepped, west half lower |
| 24 | Jct_Island | J | 351k / 39 MB, 22 x 21 m | density kill, shrink to 14 x 12, shell | 70k | 0 | loop round a rock island, crouch on the short side |
| 25 | Jct_Star | J | built and failed width check, never exported | new attempt, 2 levels | 80k | +2.4 | 5-way hub |
| 26 | Grotto_Sump | D | 183k / 19 MB | shell | 45k | -1 (basin) | dry basin, sealed arch |
| 27 | Grotto_Crawl | D | 102k / 10 MB | shell | 30k | 0 | secret nook behind a prone neck |
| 28 | Brk_Breakthrough | T | 137k / 15 MB | shell (dug stub keeps timber) | 55k | -0.6 | dug tunnel breaks into cave |
| 29 | Brk_Hole | T | 117k / 12 MB | shell | 45k | +0.8 | rubble steps into a crouch squeeze |
| 30 | Crawl_Rubble | K | 154k / 15 MB | shell | 45k | 0 | breakdown crawl with in-piece loop |

Not in the 30 (reserve, in this order if we need more): Karez (qanat with wellheads, 211k / 23 MB: shorten, keep the wellhead idea), Brk_Cutting, Drip_C, Drip_D,
Room_Grotto (first-wave dead-end dome), CrawlSlab (335k / 26 MB, lens crawl room), Lake (see below).

Fully retired, idea carried by another piece: **Drip_E** (28 x 115 x 21.5 m, 446k, 43.7 MB; the 115 m cathedral: cut into 3-4 chambers if wanted, none built), **ThreeTier** (25 x 34 x 19.5 m;
its three levels are now three pieces 16 + 19 + 21), Lake (33 x 25 m; stays as the pilot and the odd-angle test bed, not part of the 30).

Multi-level count (recipe intent): 11 pieces with dz of 1.5 m or more (target was 12; Jct_Tri at 1.2 to 2.2 is borderline) (rows 2, 7, 13, 16, 17, 18, 19, 20, 21, 22, 25), 8 with 3 m or more (rows 13, 16-22).
Check this when the shells exist; the numbers above are design values, not measurements.

## 6. Footprint of the 30 (estimate)

| | Pieces | Avg LOD0 | LOD0 sum |
|---|--:|--:|--:|
| Passages (7) + swim bore (1) | 8 | 34k | 270k |
| Chambers (7) | 7 | 57k | 400k |
| Height changers (7) | 7 | 65k | 460k |
| Junctions (3) | 3 | 70k | 210k |
| Dead ends, transitions, crawl (5) | 5 | 44k | 220k |
| **Total** | **30** | 52k | **1.56 M** (today 8.33 M for 37) |

All LODs about 1.45 x LOD0 plus 6k collider each: 2.44 M triangles x about 48 bytes (measured 47-52 B/tri in the xobs) = about **117 MB xob** against 784 MB (-85 %). With the
10 mouths (about 45 MB), islands and adapters this lands in the 143-288 MB band of the footprint analysis. All textures stay shared: one shell mask 256 x 16, the 13 layer textures.
The per-room masks (150 MB today) disappear.

## 7. Building order and gates

0. **Turn test (user).** Original Hall_Lake vs bare shell + islands, same view, in Workbench. This decides whether "small pieces are faster" or only "smaller in memory".
1. **Tier 1, shell only (keys exist, no generator work):** cleft, crack, flooded, squeezec, squeezep, bubble, tri, sump, grottocrawl, breakthrough, hole, rubble, pillars, cascade, collapse (shrunk), switchback (shrunk), nuttyputty (shrunk), travertine, sanctuary, breakdown, faultslot, gallerycrawl, star = 23 of 30. Run `cave_shell_gen.py` -> shell build -> export, one at a time, background jobs.
2. **Tier 2, port:** Meander, Drip_A, Drip_B, Jct_Island (shrunk) = 4 pieces (a second Meander outline would be piece 31). Needs the shell option in the older generator or a wave-2 recipe.
3. **Tier 3, new shapes:** SwimBore (from `NR_shapes.py` SwimShape), Hall_Gallery (HallShape shrunk), Ledge_Rift = 3 pieces. 23 + 4 + 3 = 30.
4. **Joints:** socket-matched UV1, the free-angle socket decision (odd-angle experiment running), plug pieces for unused sockets.
5. **Fit table:** at least 2 different adapters per socket class on the exemplar (Hall_Lake) before rolling out.
6. **Layout generator:** read piece volumes, allow vertical stacking (at least 3 m of rock between floors), prefer pieces whose sockets differ in height when a level change is wanted.

## 8. Open points

- I have not looked at Drip_A-D and the first-wave rooms as shapes in this session; the Drip outlines are assumed distinct enough for two of them.
- Bamiyan pieces use their own theme; I have not checked whether they need their own shell mask or can share the cave mask.
- Shrinking changes route lengths and the traversal check must re-run on each shell (collider, three stances).
- Triangle targets are guesses from the Hall_Lake shell (90k for 33 x 25 m) and the mouths (60k); the real count comes out of each build.
- Two older builds failed the width check (Star, Cascade up-route); they may fail again at the new size.

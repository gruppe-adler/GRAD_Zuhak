# BatKit — Concept & Execution Template (for Claude Code)

> **Purpose:** self-contained handoff spec for implementing bats in the GRAD Zuhak addon. Feed this document to Claude Code in the `bamiyanhighway` repo (suggested location: `Docs/BatKit_Concept.md`). Everything Claude needs to execute is in here: behaviour spec with numbers, architecture, assets, phased plan with acceptance criteria, and engine pitfalls.
> Project conventions apply: `GZ_` prefix, project docs in English, one change at a time, in-game verdict before further tuning, API verified against the installed build only.
>
> **Status 2026-12-29:** homework done (§5.1), phase P0 (hanging colonies) approved by the user in the game; the startle of P3 is built and checked in our own test game, the user's try is pending. Next: leaving at dusk and return before dawn. Everything added to the original text is marked **Result** or **Note**. Winter hibernation is **dropped by the user 2026-12-29**: the time of day counts (hang by day, out at dusk, back before dawn), summer and autumn stay as written. "bamiyanhighway" is this addon.

---

## 1. Feature goal

Ambient bat colonies in the Bamiyan Valley caves: bats hang in clusters on cave ceilings, crawl short distances on rock, fly out through the cave mouth at dusk to hunt, and stream back before dawn. Startle-able by gunfire/explosions like vanilla birds. Seasonal: summer maternity roosts, autumn entrance swarming, winter torpid clusters with no nightly emergence. Mass flights are cheap (VFX); individual agents only near players.

> **Note:** "winter torpid clusters with no nightly emergence" is **dropped by the user 2026-12-29**.

Evidence base: see research summary in §9. All behaviour numbers below are starting values from bat research; tune only after in-game verdicts.

---

## 2. Behaviour spec (research-backed starting values)

### 2.1 Daily state machine

```mermaid
stateDiagram-v2
    [*] --> Hibernation : winter season gate
    Hibernation --> Roosting : spring
    Roosting --> Emergence : sun altitude below gate
    Emergence --> Foraging : outside dispersal
    Foraging --> NightRoosting : rest between bouts
    NightRoosting --> Foraging
    Foraging --> DawnReturn : pre-dawn gate
    DawnReturn --> Roosting
    Roosting --> Swarming : autumn evenings
    Swarming --> Hibernation : late autumn
    Roosting --> Startled : danger event, any hour
    Startled --> Roosting : calm timer
```

> **Note:** the state `Hibernation` and its three arrows are **dropped by the user 2026-12-29**. The cycle starts in `Roosting`, and `Swarming` leads back to `Roosting`.

### 2.2 Timing gates (sun altitude, not clock time)

| Transition | Gate | Notes |
|---|---|---|
| Emergence start | sun altitude < -1 deg | first scouts leave |
| Emergence peak | sun altitude 0 to -12 deg | the whole stream happens inside nautical twilight |
| Per-bat delay | random 0-40 min after start | fast colony species (Miniopterus-type) earlier mean (~34 min after sunset in the source study), Myotis-type later (~43 min) |
| Colony stream length | 30-60 min | staggered individual exits through the narrow mouth, never one blob |
| Dawn return | sun altitude > -12 deg on the morning side | stream back over ~20-40 min; last bats in before -0 deg |
| Night activity shape | peak first 2-3 h after sunset | second smaller bout mid-night (night-roost pause in between) |

> **Result:** sun altitude in this build, called on the client or the server:
> ```c
> ChimeraWorld world = GetGame().GetWorld();
> TimeAndWeatherManagerEntity time = world.GetTimeAndWeatherManager();
> vector sun; vector moon; float phase;
> time.GetCurrentSunMoonDirAndPhase(sun, moon, phase);
> float altitude = -Math.Asin(Math.Clamp(sun[1], -1, 1)) * Math.RAD2DEG; // sun points away from the sun, so minus
> ```
> There is no call that returns the altitude itself. Measured in our own test game on our map: 70.3 deg at 12:00, 22.7 at 18:00, 10.8 at 19:00, 5.0 at 19:30, -0.7 at 20:00 (sunset 19:55), -20.2 at 4:00, -10.6 at 5:00 (sunrise 6:00). Around sunset it falls by about 11.5 deg an hour, so -1 is reached at about 20:01 and -12 at about 21:00. Morning or evening: compare `GetTimeOfTheDay()` with `GetSunriseHour(out hour)` and `GetSunsetHour(out hour)`.
>
> **Note, contradictions (numbers left as they are):**
> - "Emergence start < -1 deg" and "peak 0 to -12 deg" overlap: the peak would begin before the start. Suggestion: start at -1, peak from -3 to -9, end at -12.
> - "before -0 deg" for the last bats back is sunrise itself. Together with "compressed before first light" (§9) that is late; -3 would fit both.
> - Delays and stream length are given in minutes. The map runs in real time (day length 86400 s), but a server can speed the day up. Tie them to the sun altitude, or scale the minutes with `GetDayDuration()`.

### 2.3 Flight model (two layers, no per-bat physics)

**Layer 1, route layer (deterministic):**
- Pre-baked spline chains per roost: roost spots → along cave wall/ceiling contour (hugging walls, ~1 m offset, thigmotaxis) → funnel at the mouth → dispersal curves outside (over water/fields, use canal and river entities as attractors).
- 3-5 spline variants per roost, picked per individual; randomized orientation; wind factor added to curvature outside only (mirrors vanilla bird paths).

**Layer 2, local layer (boids-lite, nearest neighbours only):**
- Neighbour sample: 1-3 nearest agents, updated at 5-10 Hz, not per frame.
- Separation: preferred spacing ~0.5 m; separation weight multiplied up inside narrow tunnel sections and near the cave mouth funnel.
- Weak alignment inside the stream; no global attraction to a leader (colonial stream = local following).
- Per-bat noise: lateral jitter, speed variation, occasional drop-outs that peel off and land.
- Speed: cave interior 3-8 m/s (flutterer archetypes at the low end), outside 8-15 m/s for the fast open-air archetype.

### 2.4 Roosting and hanging

- Two roost styles: **dense cluster** (Myotis/Miniopterus-type, fur-to-fur ceiling cluster, 20-80 individuals) and **free hangers** (horseshoe-type, singles or small groups, wing-wrapped).
- Roost fidelity is absolute: bats are permanently bound to their roost entity; no roost migration logic. Real colonies reuse the same cave and spots for years.
- Roost spot markers on cave ceilings; snap to Cave-Kit/Tunnel-Kit rooms.

### 2.5 Crawling (deliberately minimal)

- Most species: short slow scramble only, a few body lengths, after landing or before take-off, or when repositioning on the ceiling. Forelimb-driven shuffle. NO fast ground scurrying.
- Torpid winter bats disturbed by player: drop, crawl/scrabble confusedly, then re-launch (real torpid arousal behaviour; great atmosphere).
  - **Note:** **dropped by the user 2026-12-29**.
- Optional specialty: one "crawler" species (desert long-eared bat archetype) that gleans on cave floors with listening pauses. Phase P3+, only if budget allows.

### 2.6 Startle (danger events)

- Same trigger set as vanilla ambient birds: gunfire, explosions, vehicle engines, horns, loud footsteps.
- Any hour, any state (except deep hibernation, see below): roost erupts, bats circle at the cave mouth/room, re-enter after a calm timer (~2-5 min game time).
- Hibernation: disturbance causes crawl-and-drop confusion and slow re-settle, not a hunting flight.
  - **Note:** **dropped by the user 2026-12-29**, and with it "except deep hibernation" above.
- **Result:** vanilla danger events (`AIDangerEvent`) only reach AI agents, see §5.1. "Vehicle engines" and "loud footsteps" are not single events for our own entities: our birds measure the distance to people and vehicles instead (`GZ_BirdFlock.CheckThreat`), bats can do the same.

### 2.7 Season gates

| Season | Behaviour |
|---|---|
| Summer (maternity) | full nightly cycle, louder roost audio, emergence earlier relative to sunset |
| Late summer/autumn | evening entrance swarming: dense circling at cave mouths for 1-2 h after sunset, more individuals than roost count (visitors) |
| Winter | torpid clusters, no emergence, muffled audio, startle = crawl confusion only |

> **Note:** the winter row is **dropped by the user 2026-12-29**.
> **Result, season:** the engine has a date (`TimeAndWeatherManagerEntity.GetDate(out year, out month, out day)`, a game master can change it) but no seasons. Our map sets no date and inherits 24 July 1989 from the base game's prefab, with latitude 34.8 and time zone 4.3 (Afghanistan is 4.5, so the sun runs about 12 minutes off; not changed), so it is always high summer unless someone changes the date. Autumn swarming would follow from the month (September to October) and would never be seen with the present setting; it needs a date in the world, a mission setting, or a switch on the roost.

---

## 3. Architecture

### 3.1 Classes and entities

| Name | Type | Responsibility |
|---|---|---|
| `GZ_BatColonyManager` | world system/component | sun-altitude + season gates; owns the state machine; registers all roosts; issues emergence/return waves; receives danger events |
| `GZ_BatRoostEntity` | entity placed in caves | roost spot markers, archetype, colony size, cluster style, exit spline chain reference, audio emitter, LOD cluster prefab |
| `GZ_BatFlightAgent` | light agent entity | individual flying bat: follows spline + boids-lite layer; only spawned near players (cap 10-30 active) |
| `GZ_BatSwarmVFX` | particle/sprite emitter | mass emergence/return bulk individuals; always the majority of visible bats |
| `GZ_BatAudioComponent` | audio | roost loop (squeaks, rustle, flutter), emergence intensity envelope, dusk flyby chirps |

- Prefabs: `GZ_Bat_RoostCluster_*`, `GZ_Bat_FreeHanger_*`, `GZ_Bat_Agent_*` (per archetype), `GZ_Bat_SwarmEmitter`.
- Archetypes as data on the roost/agent: `BAT_ARCHETYPE_FLUTTERER`, `BAT_ARCHETYPE_COLONY`, `BAT_ARCHETYPE_FAST_AIR` (speed, size, skin, timing offset, roost style).

> **Result, P0 names:** `GZ_BatRoostEntity` (Scripts/Game/Bats), `enum GZ_EBatArchetype { FLUTTERER, COLONY, FAST_AIR }`. Roosts to place: `Prefabs/Animals/Bats/GZ_BatRoost_*`. The audio sits on the roost itself (`SoundComponent`, `Sounds/Animals/Bats`), a separate `GZ_BatAudioComponent` was not needed yet.

### 3.2 Integration points

- **Cave-Kit / Tunnel-Kit:** roost entities snap to cave room ceilings; exit splines authored along existing tunnel path tooling (drag paths, never move placed pieces; distribute fixes on the joints).
- **Weather/time:** read sun altitude from the installed weather/time manager (verify exact accessor in this build, see §5.1). Bats must respect the custom `WeatherStates_Shashpul.conf` setup; do not touch weather states.
- **Danger events:** hook the same event sources vanilla ambient birds use (verify class names in installed data, see §5.1).
- **Canal/river kit:** outside dispersal curves should favour water surfaces (drinking/commuting flights), free waypoint material.

### 3.2a Proposal: how the bats find their way out, hunt and come back (P2, nothing built yet)

**Checked in our scripts (2026-12-29):**
- Every tunnel piece has its openings in a catalog: position, outward direction, size and role (`GZ_TunnelSocketDef` in `GZ_TunnelCatalog.c`; the snap tool turns them into world positions, `GZ_HoverSocket`). Cave links and mouthpieces have the same as `GZ_CaveSock`, cave rooms as `GZ_CaveOutlet` with the floor point (`GZ_CaveCatalog.c`), together with the footprint of the room and how high a passage is (walk, crouch, prone).
- `GZ_TunnelPathFinder.c` searches for *new pieces* between two openings. It cannot be used for the flight itself, but the search pattern (weighted A*) can.
- All of this is editor code (`Scripts/WorkbenchGame`) and does not exist in the running game. **So the route is worked out in the editor and stored on the roost.** The roost entity already runs editor code while it is selected.
- Ray, ball and box traces exist in the build (`TraceParam`, `TraceSphere`, `TraceOBB`); the ceiling search of P0 uses the first one.

**The way from the roost to the mouth (idea), worked out once in the editor with a button on the roost:**
1. Which piece does the roost hang in? Two openings that lie on each other and face each other connect two pieces. That gives a net of rooms and passages.
2. An opening without a partner, with open sky in front of it (ray up from 3 m outside), is a mouth. Karez outlets and cliff entries come out the same way. If none is found, a hand-placed mouth marker is used.
3. The shortest way through the net (Dijkstra) gives the chain of openings. A second or third mouth gives a second route.
4. Between two openings, rays test the straight line. Where a wall is in the way (L-shaped rooms, bent caves), a coarse search on a 0.5 m grid inside that room finds the way round.
5. Every metre, rays to the sides and up measure the free width. The line moves to 1 m from the wall and ceiling (§2.3); in passages narrower than about 2.5 m it stays in the middle.
6. The smoothed line is flown once with a ball of 0.25 m radius. What touches is moved or reported in red. Three to five variants (left wall, right wall, high, low) are stored as points with the free width at each point.

**Outside (idea):**
- The mouth gets five to eight fan-shaped exit curves that climb over the ground and the trees (`GetSurfaceY` plus a ray).
- Hunting places are also collected once in the editor, within about 1 km: rivers and canals, field edges, tree rows, compounds. Horseshoe bats get places close to bushes and trees, mouse-eared bats fields and water, free-tailed bats circle high over the valley.
- A bat flies to a place, circles there in changing loops with short dives for a few minutes, then takes the next place. Two or three passes low over water belong to it (drinking).
- Back: before dawn the same curves run backwards into the mouth, with a few loops in front of it, and then the stored route to the roost.

**What costs something when:**

| When | What |
|---|---|
| Once, in the editor | net of openings, routes, widths, hunting places |
| Every few seconds, per roost | sun altitude, how many bats are out, who leaves next |
| 5-10 times a second, per bat near a player | nearest one to three neighbours, side step inside the free width, one ray ahead outside |
| Every frame, per visible bat | move along the stored line, wing beat |
| Never | path search in the running game, physics |

Bats far from all players are only a number ("so many are out"), as in §3.3.

**What can be taken over from `GZ_BirdFlock.c`:** wandering goals (`GoalAt`), the ray 1.3 s ahead (`LookAhead`), the update rate by distance and view (`IsDue`), fright (`Fright`), and the way of putting local entities up and away near the camera. The flight itself needs its own numbers: tighter turns, faster beat, no gliding, no perches on top of things. Copy the pattern into a class of its own, do not derive from it.

**Open:** no route has been worked out yet, not even as a test. Unsure points: how clean the openings match on pieces that were moved by hand, and dug-out or hand-built rooms without a catalog entry; those need hand-placed points.

### 3.3 Performance rules (hard)

- No per-bat physics, no per-bat per-frame AI. Manager owns time-of-day checks; agents tick at 5-10 Hz with async neighbour sampling.
- Roost clusters are merged static props with LODs (reuse Cave-Kit LOD ratios: LOD1 ~30%, LOD2 ~17% of tri count; LOD0 generous but under the 65k-per-slot counter wrap limit).
- Bulk of any mass flight is VFX sprites; full agents only within player radius, hard cap 10-30 active; despawn behind the grid like vanilla birds (spawn/despawn radius on the roost, not free-roaming agents).
- Materials: tiled `MatPBRMulti` per project convention; no baked textures for new assets.
  - **Note:** P0 departs from this for the bats. A tiling material needs a surface larger than its pattern; a bat is 9 cm long and gets one photo sheet per species (2048 px, 13,000 to 15,000 px/m) with `MatPBRBasic`, like our birds. The shape, part of the normal map and AO, and the colour of sides no picture shows come from a Meshy AI reference model; all other colour is the photo.

---

## 4. Assets

| Asset | Spec |
|---|---|
| Bat mesh A (flutterer) | body ~4-5 cm, wingspan ~25 cm, horseshoe-face variant |
| Bat mesh B (colony) | body ~6-7 cm, wingspan ~35-40 cm, plain face (Myotis-type) |
| Bat mesh C (fast air, optional) | body ~7 cm, narrow wings (Tadarida/Nyctalus-type) |
| Cluster prefab | 20-80 hanging instances, 2-3 cluster shape variants, merged + LODs |
| Animations | hang idle (subtle twitch), wingbeat cycle (2 speeds), launch/hover, slow crawl scramble, torpid droop |
| Textures | 2 fur variants per mesh, tiled MatPBRMulti + mask; provenance into THIRD_PARTY_TEXTURES.md on day one |
| Audio | roost loop, emergence flutter burst, dusk chirps (pitched-down audible layer), crawl/scratch |
| Splines | exit/return spline chains per roost (3-5 variants), authored per cave |

---

## 5. Engine rules & pitfalls (from project memory, non-negotiable)

1. **Verify against the installed build only** (`C:/SteamLibrary` core `data.pak` + offline API docs under `Arma Reforger Tools\Workbench\docs\EnfusionScriptAPI\html\`), never BI online docs.
2. Enforce Script pitfalls: no ternary `?:`, `out`/`set` are keywords, `float.INFINITY` in native calls crashes Workbench, no custom DiagMenu IDs.
3. Workbench: `wb_resources rebuild` on the .fbx/.tif, no dialog; textures + metas first, FBX last; grep console for "Failed to load" / "Wrong GUID" before theorizing about any visual bug.
4. No staging inside the addon; backups as `.bak`; never rebuild assets with placed entities while a world is open.
5. Long-running jobs detached (PowerShell `Start-Process`), never foreground sleep-polls.
6. One change at a time; user gives the in-game verdict (screenshot comparison) before further tuning; mark causes "unconfirmed" until the user has seen the fix in game.

### 5.1 Claude homework (do these first, before writing any script)

- [x] Locate the vanilla ambient bird system in the installed `data.pak` (search for bird/flock/danger event class names; e.g. grep the offline API docs). Record the exact class names for: bird spawn system, flock behaviour, danger/danger-event handling, grid spawn/despawn logic. Decide inherit vs. mirror.
- [x] Find the sun-altitude / time-of-day accessor available in this build (time-of-day manager or weather API). Record the exact call for the emergence gate.
- [x] Find how gunfire/explosion danger events are broadcast in this build and how vanilla birds subscribe.
- [x] Confirm spline/path tooling usable for exit routes (existing tunnel path tooling).

Fill results into §2/§3 of this document before implementation.

#### Results (2026-12-29, game version installed at C:/SteamLibrary; read from its data paks and the offline API pages of the Tools)

**1. Vanilla birds.** Verified by reading the scripts, prefabs and behaviour tree in the paks.

| Part | Name |
|---|---|
| One bird (an AI agent) | `SCR_Bird : AIFlock : AIAnimal` |
| Flight along splines, wind | `AIFlockMovementComponent` (`PossibleSplinesToUse`, `WindFactor`, `MaxWindSkewFactor`), spline prefabs `SplineBirdMovement*.et` |
| Animation | `BirdAnimationComponent` |
| Spawning and removing | `AIBirdManagerComponent` on `Prefabs/AI/SCR_AIWorld.et` (`AnimalPrefabsToUse`, `AnimalToAnimalSpawnRange` 180, `CheckAnimalTime` 5) |
| Fright | behaviour tree `AI/BehaviorTrees/Animals/AnimalReactToDanger.bt`; `BirdFlock_Base.et`: `DangerEventRange` 50, `ReactionCooldown` 35 |

Almost all of it is native code. Scripts only get events (`OnTakeOff`, `OnLanding`, `OnReactToDanger` ...).

**Inherit or mirror? Neither: own classes after the pattern of our own birds (recommended).**

| Option | For | Against |
|---|---|---|
| Inherit `SCR_Bird` / `AIFlock` | danger events and network for free | server-side AI agents, spawning and landing are native and know no ceilings or caves |
| Mirror the vanilla system | known behaviour | most of it cannot be read or copied, it is native |
| Subclass our `GZ_BirdFlock` | flight, fright and update rates exist | about 6200 lines tied to the bird skeletons, perches and landing |
| **Own classes, pattern of `GZ_BirdFlock`** | local on every client, no network, measured cost of the birds 2.2 to 3.0 ms a frame with about 200 | danger must be hooked by ourselves (small, see 3) |

**2. Sun.** See §2.2.

**3. Shots and explosions.** Vanilla sends `AIDangerEvent` (types in `EAIDangerEventType`: weapon fire, explosion, vehicle, horn, grenade landing ...) with `AIWorld.RequestBroadcastDangerEvent`. AI agents receive it through their behaviour tree (`DecoratorTimedDangerPerception`); an entity that is no AI agent cannot subscribe from script. Our birds therefore hear shots through `modded class SCR_MuzzleEffectComponent` (`OnFired`). Bats can add a second one of their own; the bird scripts need no change. Verified by reading, not tried for bats.

**4. Paths.** `ShapeEntity` / `SplineShapeEntity` give points in the running game (`GetPointsPositions`, `GenerateTesselatedShape`). Our tunnel path tooling exists only in the editor, see §3.2a.

---

## 6. Phased plan with acceptance criteria

### Phase P0 — Static roosts (atmosphere baseline)
**Tasks:** roost entity (no logic), cluster prefabs, snap to Cave-Kit ceilings, roost audio loop, 2 fur variants.
**Done when:** roost clusters hang in several cave rooms in-game; audio loop audible near clusters; user verdict on look/placement.
**Explicitly not in scope:** any flight.

> **Status 2026-12-29:** built, uncommitted. Nine models with four levels of detail (one material slot each, at most 31,117 triangles): `GZ_Bats_Myotis_{Patch,Crack,Loose,A}`, `GZ_Bats_Horseshoe_{Loose,A,B}`, `GZ_Bats_Freetailed_{Crack,A}`; groups of 72, 44 and 26 bats, singles; a brown and a grey fur for each. Six ready roosts `GZ_BatRoost_{Colony_Large,Colony_Large_Grey,Colony_Small,Horseshoe,Horseshoe_Group,Freetailed}`. The roost looks for the ceiling above itself, also in the editor while it is selected. Checked in our own test game: the script compiles from the addon, all groups found the ceiling in three cave shells (Bubble, Undercut, Gallery) and four tunnel rooms (Shura, Sleeping, Prayer, Armory), the colony sound starts. Not checked: how it sounds, whether rock muffles it, multiplayer. The shapes follow three Meshy AI models made from the reference pictures (2026-12-29, evening): own closed mesh, 3,000 triangles for a single bat, no opacity map. Checked again in our own test game and on the map.
> **Note:** on the map since 2026-12-29 (`worlds/gradzuhak_Layers/bats.layer`): two roosts at the north east mine (Shura, Armory) and four in the cave near east town (Travertine 2, Cleft, Link). The test run by the user is pending.
> **Note:** 20 to 80 bats fur to fur only cover 25 to 40 cm. A roost therefore puts up several groups (`m_iGroups`).

### Phase P1 — Dusk emergence VFX (no agents)
**Tasks:** colony manager with sun-altitude gate; VFX swarm emergence at cave mouths for 30-60 min after gate; audio envelope; despawn of swarm after dispersal.
**Done when:** at dusk, bats visibly stream out of cave mouths as VFX with sound; nothing else changed; user verdict.

### Phase P2 — Full agents, return flight, funnel behaviour
**Tasks:** `GZ_BatFlightAgent` (cap 10-30 near players), exit spline chains hugging walls, boids-lite layer, dawn return stream, staggered individual departures, despawn grid.
**Done when:** player inside/near a cave sees individual bats follow wall-hugging routes out and back at dawn; no collisions with tunnel geometry; perf stable; user verdict.

### Phase P3 — Startle, crawl, season gates
**Tasks:** danger-event startle (eruption, circling, calm re-entry), crawl scramble animation on landing/take-off and torpid winter disturbance, season gates (autumn swarming evenings, winter torpor).
**Done when:** gunfire under a roost fills the sky; landed bats scramble slowly; winter caves silent; user verdict.

> **Status 2026-12-29, startle:** built before P1 and P2 by agreement with the user, uncommitted. Scripts in `Scripts/Game/Bats`:
>
> - `GZ_BatRoom.c` measures the free space around a roost once, a few rays and balls per frame: places, connections, seven closed ways, and for every group ten curves off the ceiling and back. Every way is tested with a ball of 0.24 m radius (0.18 m where the roost sits in a niche), so nothing is steered around rock while flying.
> - `GZ_BatFlight.c` flies up to 60 bats per roost (`m_iFlyers`); if more hang there, each stands for several and touches the ceiling once for each. The place of a bat is calculated from its number, a seed and the clock of the server. Erratic part: a slow drift, sudden turns about every second and small twitches, all within the room measured beside the way.
> - `GZ_BatSenses.c` hears shots (`SCR_MuzzleEffectComponent`), thrown grenades, rockets, shells, and reads flashlights. It uses nothing from GRAD Birds.
> - `GZ_BatRoostEntity.c`: unrest from 0 to 1.5. From 0.35 a few let go, from 1 all of them. Settings in the category Startle.
>
> Models: `GZ_Bat_{Myotis,Horseshoe,Freetailed}_Fly` (six bones, own textures from the pictures above and below) and `GZ_Bats_*_Leave` (hanging groups with one bone per bat, only there to hide the ones that are away).
>
> Numbers behind it: turning flight and wing beat of [Hipposideros](https://pmc.ncbi.nlm.nih.gov/articles/PMC9174734), [landing upside down](https://journals.plos.org/plosbiology/article?id=10.1371/journal.pbio.1002297), [following each other](https://journals.plos.org/ploscompbiol/article?id=10.1371/journal.pcbi.1004089).
>
> Checked in our own test game on the real map, all six roosts: no body and no wing tip touched rock; script cost 1.3 to 2.2 ms per frame for 59 bats; standing person no reaction, running, rifle shot and grenade explosion send all off, the script reads a real flashlight. Not checked: a grenade thrown by a player, rockets, the sound by ear, multiplayer. Dodging people is not measured.
> **Note:** `Bats_EastCave_Travertine_02` hung behind the boulders of `Cave_Plug_Twin`, where nobody could see it; moved to (2036.6 -18.4 1382.6) on 2026-12-29 with the consent of the user.

> **Note:** torpid winter disturbance, winter torpor and "winter caves silent" are **dropped by the user 2026-12-29**.

**Each phase:** announce map edits before making them (user closes the world), commit only after verdict, `commit and push` means direct to main.

---

### Hits and explosions (built 2026-12-29)

- Scripts: `GZ_BatHits.c` (bodies, pieces, blood), `Shot` and `Blast` in `GZ_BatFlight.c`, detection in `GZ_BatSenses.c`.
- Bullets count at the moment of firing, as a straight line up to the first rock. A hit in the body kills, a hit in the wing makes the bat fall and struggle on the ground for 3 to 9 s, in bursts that get weaker. From 12.7 mm up it is torn to pieces.
- Explosions, hand grenade = radius 4 m, larger shells more: within the radius 93 % are hit and more than half torn, up to 1.6 radii 72 %, up to 2.8 radii 45 %, mostly wounded. Behind a rock the distance counts 1.5 times. The survivors all take off at once, faster and wilder.
- At most 90 bodies, 130 pieces and 60 blood stains per roost; new ones are built 9 per frame.
- Settings of the roost, category "Hits": hits on or off, dead bats stay away or not (until the end of the session).
- The blood spray is `GZ_Blood_Hit.ptc` from the addon GRAD Birds; without it only the spray is missing. The stains are the game's own decals.
- Tested in the lab: rifle fired by a soldier, simulated bullets, an M67 armed by script under roosts of all three kinds; survivors fly on without touching rock; the dead stay away after the player leaves and returns.
- Not tested: a grenade thrown by a player, rockets and artillery, multiplayer. The dead are not sent over the network: explosions use the same numbers on every machine, bullets on flying bats may differ.

### Materials underground

Every bat material has `DisableFog 1` and `DiffuseIBL`, `SpecularIBL`, `Ambient` at `0 0 0 1`, as the rock of the caves does. Without them the bats show as flat blue shapes in a dark cave. For the flight outside at dusk (P2) they need a second set of materials without these lines, otherwise they stay black in daylight and stand out of the haze.

## 7. Verification checklist (per phase)

- [ ] Console grepped for "Failed to load" / "Wrong GUID" before any visual debugging
- [ ] In-game verdict obtained (screenshot comparison) before tuning continues
- [ ] Perf sanity: mission with several roosts in range, check FPS + entity counts
- [ ] No weather state touched; emergence fires under the custom weather conf
- [ ] Audio not audible from impossible distance (occlusion through rock works)
- [ ] Startle does not fire from gunfire beyond config radius
- [ ] Winter gate: no emergence regardless of dusk timing
  - **Note:** **dropped by the user 2026-12-29**.

---

## 8. Open research items (blocking: none, but confirm when possible)

1. Exact Bamian-Province species records: gazetteer of Benda & Gaisler 2015 (PDF, 192 pp.) not yet extracted; shortlist in §9 is altitude/habitat-informed inference. If the PDF is downloaded locally, extract "Bamian"/"Band-e-Amir" localities and finalize the cast list (may change mesh/skin choices only, not architecture).
2. Confirm whether the vanilla bird system can be inherited cleanly or should be mirrored (Claude homework §5.1).
3. Winter behaviour in Bamiyan is by analogy to alpine/Central Asian populations; if a source contradicts, adjust the winter gate only.
   - **Note:** no longer needed, winter is **dropped by the user 2026-12-29**.

---

## 9. Research summary (evidence base, condensed)

- Afghanistan bat fauna: 40 species, 8 families, 224 records (Benda & Gaisler 2015, Acta Soc. Zool. Bohem. 79: 267-458). Shortlist for the 2,500 m valley: greater/lesser/Bokhara horseshoe bats, lesser mouse-eared myotis (14 records), pallid long-fingered bat, Strelkov's long-eared bat, serotines, noctules, European free-tailed bat, barbastelle, Savi's pipistrelle, desert long-eared bat. Lowland desert taxa excluded (mouse-tailed, leaf-nosed, false vampire).
- Emergence: light-gated, sun altitude 0 to -12 deg (nautical twilight) in predator environments; species-staggered ~10-45+ min after sunset; individual funnelled exits over 30-60+ min; peak activity first 2-3 h; two foraging bouts; dawn return compressed before first light. Sources: Santusht et al. 2026 (bioRxiv, 92-species meta-analysis); García-Ruiz et al. 2017 (Acta Chiropterologica, mixed colony: Miniopterus first ~34 min, Myotis myotis/blythii ~9 min later).
- Group flight: wall-hugging ~1 m (thigmotaxis); spacing increases with group size/obstacles; social repulsion strengthens near obstacles; interaction = attraction/repulsion/alignment, nearest-neighbour dominated (Aung & Abaid 2026, PLOS Comput Biol; Umadi 2025, bioRxiv: echo-timed nearest-neighbour tracking, stability-vs-reactivity tradeoff).
- Roosting: dense clusters vs free hangers; extreme roost fidelity/philopatry (cave colonies reuse sites for years).
- Crawling: slow forelimb shuffle for short bursts only; exceptional ground agility (vampire bat, Mystacina) not present in Afghanistan.
- Seasonality: summer maternity; autumn mating swarms at cave entrances (thousands, multiple species, matches hibernation sites); winter hibernation in caves.
- Reforger template: vanilla ambient birds (Environment Update 0.9.9.97): grid spawn points with despawn radius, stationed per tree, DangerEvent startle (engines, horns, gunfire, explosions, footsteps), predefined flight paths with randomized orientation, wind alters curvature, settle back after a while (Dev Report #19).
- Full annotated source table: see companion research document "Bats for GRAD Zuhak: Species, Behaviour, and Reforger Integration".

---

*Prepared 2026-12-29 from the GRAD Zuhak bat research pass. Update §2 numbers only from the research doc, never ad hoc.*

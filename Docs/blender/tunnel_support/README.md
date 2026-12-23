# Tunnel support kit (TT_Sup_) - review demo, 2026-12-05

Timber frames, explosion-only collapse states, wiring, wall detail and a new earth wall material for the standing tunnel ring
(1.6 x 2.2 m). Not yet tested in game.

## Where things are
- `Prefabs/Tunnels/TT/Support/TT_Sup_Demo.et` - drag into a world: 3 x Straight_4 + Turn90 with everything on
- `Prefabs/Tunnels/TT/Support/` - frames (two-stage, crawl-only, block-only, with lamp), fallen states, lamp, wires, detail
- `Assets/Tunnels/TT/Support/` - models, textures (see LICENSE.txt there), materials
- `preview/` - Blender renders (not engine screenshots)

## Rebuild
    blender --factory-startup -b --python ts_textures.py -- <Poly Haven jpg folder> staging/textures
    blender --factory-startup -b --python ts_build.py
    python ts_install.py textures && python ts_wb.py textures      (materials alone: ts_install.py materials)
    python ts_install.py models && python ts_wb.py models && python ts_wb.py prefabs
    blender --factory-startup -b --python ts_verify.py

Source jpgs: Poly Haven `rough_wood`, `brown_mud_dry`, `rocks_ground_08`, `rocky_trail`, 2k, `_diff / _nor` (DirectX) `/ _rough / _ao`.
`ts_render.py` also needs base game textures decoded to .dds (`ST_Soil_01_1m`, `ST_Metal_Rust_Coarse01_1m`, `ST_Wood_Ends_01`;
decoder in `../coalmine/vanilla_edds.py`).

## Frames and movement
- Frames follow the arch: about 1.47 m wide and 2.14 m high clear inside the 1.6 x 2.2 m ring.
- Their colliders are `FireGeo`: bullets and blasts hit them, players pass. The fallen earth (`BuildingFireView`) blocks.
- Place them 0.9 or 3.0 m into a 4 m straight (`ts_lib.STATIONS`). Nearer a joint the earth is exactly the ring and hides
  them; the straight cable is pinned at those two points so a lamp's feed meets it.
- Standard (S) tunnels only; they would not fit the crouch (C) pieces.

## Lamp
As the vanilla `LampIndustrial_01`: destructible, swaps to `TT_Sup_Lamp_Dst`. As the vanilla lit variants it has two
`LightEntity` children, deleted with it, each from its own prefab (tune there): `TT_Sup_Lamp_light_point` (shadowless,
LV 2, radius 7) and `TT_Sup_Lamp_light_spot` (downward, LV 6, radius 9, casts shadows). Both need `NearPlane 0.4`, the point also `CastShadow 0`, or the bulb and cage shadow the light away. No
`StreetLampComponent`, so it does not switch with the time of day. The feed wire to the main cable is part of the model.

## Wood detail
Three frames (A sound, B split cap with iron band and sister timber, C snapped post splinted and lashed). Each frame and
fallen state has three levels of detail and its own `MatPBRMulti` pair (`_WoodA` posts, `_WoodB` boards): four tiling
layers (rough wood, mud, damp, pale break) picked by a mask baked per model (`staging/masks`, written by `ts_build.py`).

## How the collapse works
`Scripts/Game/EoHTunnelGen/GZ_TunnelCollapseComponent.c` (a `SCR_DestructionMultiPhaseComponent`): **one blast, one state**,
however big the charge: intact -> `Collapse_Crouch` (stoop under the broken cap) -> `Collapse_Prone` (crawl) ->
`Collapse_Blocked`. The hit zone multiplies every damage type except EXPLOSIVE by 0 (TRUE damage, e.g. Game Master, ignores
multipliers by design). Per prefab: `m_fMinBlastDamage` (500, after the x10 explosive multiplier), `m_fSameBlastTime` (1 s),
`m_fSkipFirstChance` (0; raise it to let a first blast sometimes go straight to crawl). The engine swaps the colliders with
the model. A lamp that is a child of the frame is deleted with it.

**Effects of a step down** (2026-12-22, category "Tunnel Collapse FX" on the component, every machine, not on digging out):
rumble `Sounds/Tunnels/Collapse/GZ_Tunnel_Collapse.acp` (one of four takes at random, 300 m), `Blast_big_dirt`, with a
chance one of three breaking-wood effects, and dirt trickling (`Particles/Enviroment/Dirt/GZ_Ceiling_Dirt_Trickle.ptc`)
from ceiling points found by tracing up within 4 m along the tunnel. See `Docs/Handoff_Claude_2026-12-22_collapse_fx.md`.

**Digging out** (`GZ_TunnelDigUserAction.c`): in `Collapse_Blocked` an action "Dig out the collapse" shows on both sides.
It needs the entrenching tool in hand, takes 20 s (prefab `Duration`) and plays the vanilla building animation. It puts the
support back to `m_iDugPhase` (0 = rebuilt and standing; 2 = only a crawl hole). A lamp that fell with the frame stays gone.
The hand-placed `TT_Sup_State_Blocked` is not destructible and cannot be dug.

The roof lines of the two passable states are `ts_lib.BROKEN` (clear height across the tunnel); the colliders follow them.
Crouch: 1.65 m high on the left, 1.31 m at the sag. Crawl: 0.93 m left, 0.70 m right. Not yet tried with a character.

## Rollout to the standard-width pieces (`ts_rollout.py`)
    blender --factory-startup -b --python ts_rollout.py        staging/rollout + staging/rollout.json (stations, checks)
    python ts_rollout.py install                               models, and the prefabs in Prefabs/Tunnels/TT/Support/Pieces/
    python ts_rollout.py build                                 the running Workbench builds the models

29 shapes get `TT_<piece>_Sup` (frames, cable on the right wall seen from the piece's origin, wall detail, the new wall
material) and `TT_<piece>_SupL` (the same with the cable on the left). Where there is a frame there are also
`_SupLamp` / `_SupLampL` (one lamp, at the far frame). All inherit the base piece, which stays as it is.
- A left piece has its own cable model (`TT_Sup_WireL_<piece>`); its frames are the same frame models turned 180 degrees,
  so the lamp's feed turns with them. Frame B's sister timber is on the left post because the cable passes the right one.
- Frames stand 0.6 - 0.9 m in from each end, where the tunnel is close to the ring's width: so the wide (C) variants need no
  wider heap, and in the necks (A) the cable still passes the frames at its usual place on both walls. Each station is
  checked in the build: no seeing through the blocked state.
- `TT_Straight_1` is too short for a frame (cable and detail only). Junction, End and the entries have no single centre
  line and are **not covered**.

## Generator
Settings **Timbered** (off by default) and the lamp spacing next to it (default 3, 0 = none). The layout is planned with
the plain pieces; `GZ_TunnelTimber.c` swaps in the timbered prefab when placing and keeps the cable on one wall along each
run. **Rebuild catalog** once after installing, or the pieces stay plain (the log says so). The snap and hover tools do
not choose sides.

## Pieces already placed
    python swap_placed.py            dry run: counts per layer
    python swap_placed.py apply      world CLOSED in the Workbench; backups in staging/layer_backup/
Plain pieces in `worlds/gradzuhak_Layers` become timbered (every third along a run with a lamp) or `_Rock`; pieces that
are timbered already keep their lamp and change wall where the cable would cross over.

## Still open
- add the Poly Haven rows to `THIRD_PARTY_TEXTURES.md`

## No built-in cables any more (2026-12-21)

The cable MODELS are going away: the GZ Cave Wire plugin hangs the lines at runtime (traced along the wall of each
timbered piece, through the lamps of each room; see `Scripts/WorkbenchGame/GZ_CaveWire.c`, header, and
`Docs/Handoff_Mistral_2026-12-21_wires.md`). Consequences for this pipeline:

- `ts_install.py models`, `ts_rollout.py install` and `ts_rooms.py install` leave the cable models and cable children
  OUT unless `TS_CABLES=1` is set in the environment. The frames, wall detail, lamps, power box and collapse states
  are installed as before.
- A room's cable model (`TT_Pow_<room>`) also carries the iron rods the lamps hang from. Before removing it, give each
  room its arm model (a NEW file; removing the cable slot from the old FBX would open a Workbench modal dialog):
      blender --factory-startup -b --python-exit-code 1 -P lamp_arms.py -- <addon>\Assets\Tunnels\TT\Support\Rooms\TT_Pow_<room>.fbx TT_<room> <staging>\rooms\TT_Arms_<room>.fbx
  Check the `LAMP` lines: every lamp needs 2 arm parts (one Hall_Lake lamp sat 25 cm below its arm). Then
  `ts_rooms.py install` writes the `TT_Arms_<room>` child into `Room_<room>.et` together with the lamp children.
- The lamp positions in the prefabs were checked against `staging/rooms/rooms.json` on 2026-12-21: all 14 rooms match
  exactly (Room, Room_Aid .. Room_Sleeping, 21 lamps in total).

## Low-poly rebuild (2026-12-23)

`ts_lowpoly.py` builds the frames A-C and the three collapses at 17-41k triangles instead of 81-139k and bakes the fine wood and earth
relief into one normal map per model (`GlobalNMOMap` in the `_WoodA` / `_WoodB` materials). `ts_lowpoly_install.py` puts them into the
addon (steps in its header). Running `ts_install.py` again would undo this: it writes the wood materials without that line.

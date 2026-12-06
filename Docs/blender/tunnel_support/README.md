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

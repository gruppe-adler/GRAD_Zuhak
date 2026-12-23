# Karez kit (K_)

A traditional gravity-fed water gallery (karez / qanat) next to the fighter tunnels. Requested 2026-12-22 with the
"Underground Afghanistan" infographic: mother well where the groundwater seeps in, a gently falling gallery, air shafts with
spoil mounds every 30-60 m, the outlet where the water comes out to the village fields.

## User decisions (2026-12-22)

- Crouch height. Walls dug, no timber supports.
- Pieces: straight, meandering bend, air shaft (also a way in), mother well. Plus a connector to our tunnels and an outlet
  cliff where the water comes out and the canal kit joins.
- Water: two layers on the model, like the cave water plane: the MatRiver flow (`TT_Karez_Flow.emat`) and, since the evening of
  2026-12-23, the colour layer 1 cm ABOVE it (see "Dry channel"). No RiverEntity.
- The air shaft extends itself up to the terrain surface (placement adds shaft segments, the spoil-mound head sits on the
  ground).

## Section and joints

- The K ring (`mk_karez` in `Docs/blender/karez/karez_build.py`): 1.24 m wide at the floor, walls leaning out 5 cm, a pointed
  parabolic arch to 1.64 m (the crouch height). No flat crown: the diggers cut an arch that holds without supports.
- A U channel down the middle of the floor: 34 cm wide at the top, 14 cm at the bottom, 15.5 cm deep, with 6 cm of water.
  Its faces have their own slot `TT_KarezBed` (wet earth), kept free of noise so the water strips fit.
- Inside a piece the width, height and line wobble slightly (hand-dug by eye from shaft to shaft); the last 0.5 m at each
  end is exactly the ring.
- Because of the channel the K ring is not the crouch ring C, so karez pieces have their own socket size K
  (`GZ_TunnelSize.K` in `GZ_TunnelCatalog.c`). They join only each other; `Trans_K_C` leads into the crouch tunnels.
- Socket "1" is always UPSTREAM, "2" downstream: the flow layer's UV v runs from 1 to 2. Bends come as `_L` and `_R` so the
  water keeps running the same way. The snap tool does not enforce the direction: join "2" to "1".

## Script side (written 2026-12-22, not compiled)

- `GZ_TunnelSize.K = 4`, name "K"; `ClassifyTT`: prefix `K_` = size K; `K_Well*` = CAP, `K_Shaft*` = STRAIGHT,
  `K_Outlet*` = ENTRANCE; `Trans_K_C` through `TransSize` / `SizeOfLetter("K")`.
- `GZ_TunnelGrower`: karez pieces (size K or any K opening) are left out of generated networks: hand placement only. The
  cap / doorway / mask tables are guarded against sizes above P.
- Snap tool: a K passage moves like crouch.

## Pieces

| piece | state |
|---|---|
| `K_Straight_4`, `K_Curve_30_L` / `_R`, `Trans_K_C` (channel ends in a sump) | installed 2026-12-22, ray check clean |
| `K_Shaft` + `Karez_ShaftSeg_2` / `_4` | rebuilt 2026-12-23: no terrain material visible from inside, crown junction rounded |
| `Karez_ShaftCollar` (`_25`, `_17` for shallow galleries) | new 2026-12-23: the upright top of the shaft, telescopes into the top segment |
| `Karez_ShaftHead` | remodelled 2026-12-23: spoil heap about 10 m across (was 5.6), stones are debris prefab children |
| `K_Side_C_R` / `_L` | 2026-12-23: junction remeshed, no folded faces left |
| `K_Outlet` (+ `_Sandstone`, `_SandstoneGrey`) | rebuilt 2026-12-23 for its own cave mouth cliff `Cliff_Karez*`; second rebuild the same day (installed, engine look pending): 10.8 m long, socket "1" outside the back of the cliff, first metres in the cliff's rock (one emat per colour), floor of the mouth = own model `K_Outlet_Bed` (`Docs/blender/karez/karez_bed.py`), blended like the cliff tops: vertex colour R 1 = cliff scree at the foot of the walls, 0 = painted ground; `K_Outlet` itself has no vertex colours (they most likely stop the river flow). Front fitted to the rock: `outlet_rim.json` from `Docs/blender/cliffs/measure_karez_rim.py`. Behind y 3 `TT_EarthDeep` (no daylight). Joints: `karez_joint_check.py`. Build with `KZ_NMO_RES=4096 KZ_MASK_RES=2048` |
| `K_Well` (mother well, seeping wall, pool, well shaft) | to do |

## Files

- `Docs/blender/karez/karez_build.py`: the builder (execs `tunnelkit_build_clear.py`). Stages to `%TEMP%/karez_staging`
  unless `KZ_OUT_DIR` is set: never inside the addon.
- `Docs/blender/karez/karez_preview.py`: textured Cycles previews (two pieces joined).
- Materials: `TT_Earth`, `TT_Ground` (Assets/Tunnels/TT/Data, shared), `TT_KarezBed` (new emat, same textures, darker),
  `TT_WaterSurface` -> `Data/TT_Karez_Water.emat`, `TT_WaterFlow` -> `Data/TT_Karez_Flow.emat`.
- Install target: `Assets/Tunnels/Karez/`, prefabs `Prefabs/Tunnels/Karez/` (Building + UndergroundStructure, like
  `C_Straight_4.et`).

## Changes 2026-12-23

**Light leaks.** Three causes found by ray checks and material reading (none of them confirmed in the engine yet):
the flow layer used `UndergroundWater.emat`, which has `DisableInteriorProbes 1` and so reflects daylight underground (now our own
copy `TT_Karez_Flow.emat` with 0; the original is untouched); `TT_Ground`, a terrain material lit by the sky, was visible under the
shaft; the shaft's top was a sky-lit terrain material with a gap on steep ground, now closed by the collar.

**Probes never reach the surface.** A probe volume darkens the terrain inside it. The boxes end 0.35 m over the crown, the shaft's are
1.5 m wide, the head and collar have none. A gallery piece with less than 2.4 m of ground over its floor is logged as a warning.

**Air shaft.** `ExtendKarezShaftToSurface` stacks segments, then the collar with its lip on the ground, then the heap tilted with the
slope. It needs 3.4 m of ground over the gallery floor. The terrain still needs a small hole there (Terrain Tool, Hole): the log says where.

**Outlet.** `Docs/blender/cliffs/prep_karez_cliff.py` searches the Tripo ridges for a place and carves the cave mouth (ridge 07, 24 m),
`integrate_meshy_cliffs.py` (KAREZ_CLIFF_SRC) textures it, `install_dwelling_cliff.py ... --karez` installs it,
`check_karez_outlet.py` checks it: no rock in the gallery, no shell or gap visible, a crouching player gets in against both colliders.

**No modelled stones** (user rule): `karez_head.py` and `karez_install.py` place debris prefabs as children.

## Shaft rings and dry channel (2026-12-23, evening; not seen in the engine yet)

**Bright rings in the shaft.** The ring-shaped end faces of the segments and the top of `K_Shaft` were in slot `TT_Ground` (sky-lit terrain
material) and showed wherever two bores differ. They are `TT_Earth` now. The bright patch near the top was the throat of the tilted heap
coming through the collar's wall: throat 0.87 m, collar bore at most 0.545 m in its top metre, collar lip up to 14 cm wider.
Rule: no `TT_Ground` face may be visible from inside the shaft.

**Dry channel.** MatRiver's pixel shader writes alpha 1, so it painted over the colour layer lying below it, and in the dark it has nothing
to reflect. The colour layer now lies above the flow, with its own `TT_Karez_Water.emat`. The front of `K_Outlet` (daylight) has only the flow.

**Rebuilding.** The installed FBX were patched with `Docs/blender/karez/karez_patch_leaks.py <src> <out> <maps>`. `karez_build.py` and
`karez_head.py` have the same changes except the tapered end of the outlet's colour strip and the neutral mask UVs of the ring faces.
The changed builder has not been run as a whole.

## Deleting a K_Shaft (2026-12-23)
Deleting a `K_Shaft` in the editor also deletes the segments, collar and head over it, in the same undo step (`Scripts/Game/EoHTunnelGen/GZ_KarezShaft.c`, called by `GZ_TunnelExposureComponent._WB_OnDelete`). They are found by position: upright over the opening, within 0.3 m. Parts of a shaft that was moved by hand without its `K_Shaft` stay. Selected parts are left to the editor.

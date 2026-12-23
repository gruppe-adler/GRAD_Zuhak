# rooms_new result (2026-12-21/22, second pass): two rooms + 6 props, STAGED, NOT INSTALLED, NOT COMMITTED

Staging: C:\Users\nomisum\Documents\Shashpul_rooms_new\ (alcove\, dwelling\, props\, logs\). Scripts: Docs/blender/rooms_new/.
Run (headless, background): `RN_ROOM=dwelling|alcove blender --factory-startup -b --python-exit-code 1 --python rn_build.py`; props: `rn_props.py` (reads the
dwelling report for the flue, so build the dwelling first, then the props, then the dwelling again for the pictures); plastic: `rn_pack_plastic.py`.
Install: `rn_install.py` (stages tex, meta, fbx, prefab; only `list` and `--dry` were run). Install only after picture approval.

## Rooms
- **Dwelling** faces the outer cliff wall. Outside openings: door opening on wall 0 (1.3 x 2.25 m, rounded head, flat jambs/threshold, empty `door` at the
  threshold centre facing out, no door modelled), two windows on wall 1, the flue exit above. No probe/volume/portal, `m_bEntrance 1`.
  The facade is built from a base block plus ~40 angular rock blocks (slabs, tall fracture blocks, tilted, jittered) added after the room is cut;
  a stretch of plain face round the flue exit is left free for the soot streak. The noise relief on the outside is limited to 0.45 m (shell is 0.6 m).
- **Alcove**: Buddha-niche shelf, shady, 2 sockets, dark probe box only.
- Rock = tan sandstone cliff layers (Cliff_ErodedSandstoneWall_Sandstone). Tilings L1 22.5 (cliff 10), L4 24.0 (cliff 21.4) for >= 1024 px/m.

## Props
Room_BunkLog, Room_PitCover, Room_FireRing, Room_StovePipe, Room_TarpWindowA/B. Dropped: SackPile, door, canister, shoe, firewood, teapot, rifle.
Tarps: flat grid + planar UVs first, then sag/pleats; outline from a signed distance field with the boundary vertices snapped onto the outline (no stair steps);
a long tapering rip (two on B), a torn corner, ragged hem; double sheet; top batten in front of the sheet, nails at the top and the sides.
Each tarp is placed at the nearest inner wall plane round its window (measured by rays, in the report as `windows[].wall_offset_*`).

## Fixes in this pass
- Back-face hits in the fire bowl: the exterior relief (0.65 m) pushed the floor underside up through the floor. Capped at 0.45 m, underside left alone;
  fire bowl rebuilt as an outward-leaning bowl with a fan bottom; low faces turned against the kit surface are turned back (count in the log/report).
- The flue bore is frozen (not deformed, not decimated) within ~0.24 m of its axis, 16-sided; the pipe sits in it with a gap of about 1 cm.

## NOT verified
- Nothing seen in the engine. `DirtMaskMap` UV source (UV set 2?) unconfirmed. Prefab flags unconfirmed. Plastic gamemat GUID only seen in another addon.
- The pipe/bore gap is about 1-1.5 cm all round: light from outside can pass through it (the dwelling has no interior lighting, so only the engine's ambient matters).
- Collider = LOD1 copy. Catalogs need a rebuild after install. `TT_Sup_Timber` has no provenance row (pre-existing). The `Cave_Gravel` line in THIRD_PARTY_TEXTURES.md is not mine.

## Dwelling v2 (Claude, 2026-12-22): closer to the reference, STAGED, NOT INSTALLED, NOT COMMITTED

User asks: way closer to the Tripo reference and the user's photo; cliff like the tan sandstone cliffs; window covers a plastic-bag
look, attached not hanging; built by very poor people (wood and scrap, no metal, nothing custom-made); standing-Buddha niche.

- Room: `rooms_new/rn_dwelling2.py` (exec'd by rn_rooms.py). `RN_DWELL=v1` still builds the old room (rock windows + tarps).
  - One wide arch mouth (3.5 m, crown 2.75 m), flaring x1.15 to the face. Door gap in the screen, `door` empty at the threshold.
  - Cliff face = one displaced-grid slab, 11.1 x 11.6 m: Voronoi fracture blocks, strata lips, wandering cracks, chipped arch rim.
    Pipeline: `spec.crisp_exterior` keeps round_corners off the outer face; `spec.ext_scale` 0.4; `spec.pebbles` adds 4-7 cm
    conglomerate pebbles to the HIGH mesh only (baked).
  - Standing-Buddha niche (4.4 m wide, apex 9.4 m, 0.7 m deep), carved groove, broken rim, broken statue remnant.
  - Flue as v1. flue_test now also measures `face_d_riser`; the pipe clears the face over the riser's height (was clipping).
  - Soot plume from the pipe cap (`spec.streak_width`, height 4.2 m, blob over the cap).
  - Screen pin zone (`screen_w` in rn_build.py): the mouth reveal stays as cut round the screen plane.
- Prop `Room_FrontScreen` (rn_props.py `front_screen`), replaces TarpWindowA/B in v2:
  - Crooked bark poles (Room_Log), scrap boards, planks left of the door; mirrored automatically by the door side.
  - 5 sheets, each its own kind: blue tarp crumpled with holes; grey film hanging from its top edge (batten); clear film across
    the top under the arch; a small blue piece; a nailed patch. Cap nails.
  - Sheets are a flat grid with planar UVs, then a Blender CLOTH sim: pins at nails/battens/rock tuck, 3-12 % slack, a weak
    draught from the cave, frame as collider. Env: RN_SCREEN_SLACK / _WIND / _FRAMES / _GRID.
  - Slots: TarpGrey, TarpBlue, Plank, Log, TarpClear (new tint 0.86 0.88 0.87); LOD0 28.6k, every slot < 15k.
  - rn_install.py updated (FrontScreen, TarpClear), not run.
- Quick look at one prop: `rn_prop_preview.py` (RN_PROP).
- Films (2026-12-22, second round): fold-grid + crinkle rest shape instead of slack (slack made curtain swags); one BCR per film
  (`RoomProp_Plastic{Blue,Grey,Clear}_BCR`, rn_pack_plastic.py) with the film colour and scanned dust (ambientCG
  SurfaceImperfections017, CC0) baked in, emat Color 1 1 1; plastic roughness +0.2 (`RN_PLASTIC_ROUGH`).
  Preview bug fixed: BCR.A (roughness) had multiplied the colour in every earlier screen picture (3x too dark, 'scratches').
- Soot plume: `spec.streak_diffuse` (bell-shaped, thinning upwards). Mask: `spec.mask_inside` keeps the ceiling-soot layer off
  the outer face. The dark patches left on the face are the CliffBlocks base layer itself (as on the real cliffs).
- Lesson: a cloth collider copied before its normals were fixed pushed the film THROUGH the poles; recalc the collider's normals
  and start the cloth outside the collision shell.

Variant ideas (user, reserved for the two variants, NOT for this room): a loft/upper room with a window (inner height
differences); balconies and cells in the face like Bamiyan, every balcony with a real connection inside; a deep round-headed
niche; the niche as a yard with a tarp roof; a collapsed niche with a lean-to.

Not verified: anything in the engine; LOD1 keeps only ~1.8k triangles on the outer face (check the distant look); the plastic
gamemat; collider boxes of the screen.

### 2026-12-22 install for the film test (dwelling only, RN_ROOMS=dwelling; alcove NOT installed)
- Films as MatPBRBasicGlass (alpha blend, Cull none, Backscatterig; opacity RoomProp_PlasticFilm_A x AlphaMul: clear 0.75,
  grey 1.35, blue 1.45), modelled on vanilla LampFluorescent_02_cover / TapeRecorder_01_TransparentPlastic / Greenhouse_01_Glass.
  The screen has no film back side now (RN_SCREEN_GLASS=1); RN_FILM_GLASS=0 / RN_SCREEN_GLASS=0 = the opaque version.
- All five stages written into Assets/Tunnels/Rooms/, Prefabs/Tunnels/Rooms/Props/ and Prefabs/Tunnels/Rooms/Room_CliffDwelling.et
  while Workbench had another project open: nothing built yet. Next: open Shashpul, rebuild .tif -> .fbx -> .et, check console.log.
- 2026-12-22 14:00: Workbench (Shashpul open) had imported the FBXs but no .tif: "Wrong GUID" / missing .edds. Fixed by
  `wb_resources rebuild` on the 9 tifs, then the 4 prefabs; no new Rooms errors after 14:02:45. Materials loaded before their
  .edds existed stay wrong until a Workbench RESTART (not done yet). Engine verdict on the films (user screenshot): see-through.

### 2026-12-22 afternoon: user feedback round (STAGED, NOT INSTALLED yet, NOT COMMITTED)
- Preview bug: Blender multiplied the BCR alpha (roughness) into the colour unless `alpha_mode = 'CHANNEL_PACKED'`; every earlier
  prop/room preview was ~3x too dark with the roughness printed as scratches. Fixed in rn_prop_preview.py and rn_build.py.
- Skirt (user: integrate like the other cliffs): rn_dwelling2.py `SKIRT` / `_skirt_top` / `_skirt_d`: the slab runs u -9..10.2,
  the ends drop and recede asymmetrically (left: buttress step then drop; right: long slope), an apron flares out at the foot
  except in front of the mouth. Build d2_skirt.log: 32,000 tris, ray test 0 leaks / 0 back faces, flue clear.
- Face relief calmer (user: too bumpy): RN_FACE_RELIEF (default 1.0) scales the new, smaller terms; old values in a comment.
- UV stretch (stripes on terrace and bench sides): rn_build.py `uv_all` gives faces whose normal is < RN_UV_STRETCH (0.45) on the
  chart's axis their own dominant axis (4,353 faces moved).
- Mask: `spec.mask_inside` keeps the ceiling-soot (Scree) term off the outer face. Soot streak `streak_diffuse` (softer, wider).
- Bunk v2 (user: 'a joke'): rn_props.py `bunk()` rebuilt (leaning posts, splint, out-of-level decks, missing/short/broken boards,
  patch board, scrap headboard, ladder rungs, braces); RN_BUNK=v1 = the old one. 3,238 / 1,618 / 809 tris.
- Bunk micro detail (user: 'modelled first, bump mapped in the end'): `detail_bake()` in rn_props.py (RN_DETAIL=1, RN_DETAIL_RES):
  UVBake (UV set 2, unique) on the low; a 5 mm voxel remesh is displaced per part in the part's PCA frame (boards: fibre, eroded
  grain, end checks, knots, chipped edges, rough sawn ends; poles: bark fissures, dry checks, branch scars, end-grain rings and
  radial checks) and baked to props/Room_BunkLog/Room_BunkLog_NMO.tif (1.33M tri high, 23 s). Installed as DetailNormalMap on
  UV set 2 (layout of vanilla TentBig_02_window_farbic.emat) in own materials Room_BunkLog_Log / _Plank (RoughnessScale 1.35 / 1.4),
  mapped only in Room_BunkLog.xob.meta. The bunk belongs to the alcove, which is not installed.
- rn_install.py RN_UPDATE=1: staged .fbx/.tif that differ replace the installed ones (old file to <RN_OUT>/install_backup/<time>/);
  existing text files are kept unless their addon path matches the regex RN_UPDATE_PUT. Without RN_UPDATE: refuses as before.
- Reinstall order: tex -> rebuild each .tif -> meta -> fbx -> rebuild -> prefab -> rebuild -> RESTART Workbench.
- 14:31-14:36 reinstalled (RN_UPDATE=1, RN_UPDATE_PUT='Room_BunkLog\.xob\.meta$', RN_ROOMS=dwelling): dwelling FBX + NMO/MASK/DIRT
  (skirt, calmer relief, UV fix), bunk FBX + Room_BunkLog_NMO + Room_BunkLog_Log/_Plank emats + its xob.meta. Old files in
  Shashpul_rooms_new/install_backup/. Room prefab kept (only a 1 mm child offset differed). Every rebuild "Build successful"; one
  "Wrong GUID" for Room_BunkLog_Plank.emat at 14:34:31 was the xob.meta read before the new emat was indexed (GUIDs match; emats and
  bunk rebuilt after, no error). Bunk hard edges > 50 deg (RN_HARD_DEG); detail depth raised once; DetailNormalPower 1.3.
  The diagonal line on one deck board is a crack in the TT_Sup_Timber scan (A/B render with RN_NO_BAKED=1), not a bake fault.
  NOT verified: anything in the engine after a Workbench restart.

### 2026-12-22 evening: the dwelling inside a real ridge cliff (cliff mode); NOT COMMITTED
User: the room's hand-made outer face (trapezoid block, blotches, black slivers at the rims: the outer face's UV was split into
hundreds of tiny charts) does not integrate; make the surroundings a real cliff like the tunnel entry cliffs. Tunnel link chosen:
"straight back out" (the back socket stays at floor level, a straight cut runs out through the back of the cliff).
- Bunk added to the dwelling prefab beside the right-wall rock bench (rn_dwelling2.py props, pos 1.8/0.5).
- rn_dwelling2.py RN_DWELL_CLIFF=1 (default): the room is only its interior shell (0.6 m); no outer face, slab, terrace, outer arch;
  the mouth cut ends past the shell (scale 1.0 -> 1.04); report['cliff'] carries outline, mouth, niche, flue, walk ring for the cliff.
  RN_DWELL_CLIFF=0 = the old outer face. Backup of the pre-cliff script: Shashpul_rooms_new/rn_dwelling2.py.bak_precliff.
- Docs/blender/cliffs/prep_dwelling_cliff.py: searches the Tripo ridges (prepped) for a place where the room fits (rock all round,
  niche depth, ground under the mouth, a straight exit behind), then carves: room prism 0.12 m inside the shell, mouth (its floor
  MOUTH_FLOOR 2 cm over the room floor), the lancet Buddha niche (worn rings, rim chips, relief after the remesh), the flue bore
  (FLUE_EXTRA, from the room's cut up), the back tube (walk ring + 0.35 m, ends inside the tunnel pieces' walls). Only ridge 04 at
  40 m fits (2 places); used: heading 210, back exit 12.75 m. Writes dwelling_cliff/Dwelling.fbx + Dwelling.json (placement in the
  importer's frame, protected zones: mouth, back tube, flue).
- integrate_meshy_cliffs.py: spec Cliff_Dwelling when DWELL_CLIFF_SRC/Dwelling.json exists (same pipeline as the entry cliffs:
  D1 layers, 4K NMO/MASK, LODs, collider, colour variants); `apply_clean_macro_spikey_geometry(protect=...)` fades the macro
  displacement out round the protected segments.
- check_dwelling_cliff.py: rays (room + cliff as the prefab puts them): rock inside the room, the shell's outer skin seen from the
  niche/terrace (incl. the sill), rock inside the tunnel's clear space behind, the stove pipe in rock.
  First result: room/back clean; sill strip of shell skin in sight (fixed: MOUTH_FLOOR); the flue's vertical run above the room
  was never cut and the bore shrank to ~0.11 under a 0.125 pipe (fixed: cut from crown-0.2, FLUE_EXTRA 0.07, flue protected).
- rn_props.py: in cliff mode the stove pipe's outer bend stands in the niche (face at d_exit - 0.40).
- install_dwelling_cliff.py <dwelling_cliff> assets|prefabs: like install_tunnel_cliffs.py, into Prefabs/Rocks/Cliffs; drops loose
  stones where people walk and in the protected zones. rn_install.py adds Cliff_Dwelling_<colour>.et as a child of the room prefab
  (RN_DWELL_CLIFF_JSON, RN_DWELL_CLIFF_COLOUR, default _Sandstone).
- Placement rule: the first ~12.75 m of tunnel behind the room must be straight pieces; the cliff wants a hillside behind it.
- Gone with the old face: soot streak, niche plaster, terrace (the cliff's own texture and niche replace them).

## To do (user, 2026-12-22): rooms not on par with the tunnels

The rooms do not look as good as the tunnels. They need more variation in the wall geometry and bump mapping WITHOUT a
higher polygon count (detail baked into normal maps, as on the cave pieces and the karez), more asymmetry, more defects.
Applies to the 14 old TT rooms from 12-06 (Room, Aid, Ambush, Armory, Barracks, Cache, Cells, Commander, Crossroads,
Guardpost, Kitchen, Prayer, Shura, Sleeping) first; check Cliff dwelling and Alcove against the same bar. Not started.

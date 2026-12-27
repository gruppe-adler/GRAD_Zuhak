# Tunnel entries hidden in cliffs

Three entrances, each in a different ridge cliff. The mouth sits where the ridge's own rock stands in front of it, so it
cannot be seen head-on. Behind it the passage goes down under the ground and ends in the normal joint opening of its
size, so the tunnel generator and the snap tool treat it like any other TT entrance.

| Prefab (`Prefabs/Tunnels/TT/`) | Size | Cliff | Length x height above ground | Seen from | Socket below mouth | Terrain hole (entry-local z) |
|---|---|---|---|---|---|---|
| `TT_Entry_Cliff` | walk | ridge 09, long and low | 38 x 7 m | 20 % | 4.0 m | 0.3 to 6.7 m, 2.2 m wide |
| `TT_C_Entry_Cliff` | crouch | ridge 02, sharp peak | 22 x 11 m | 11 % | 3.5 m | 0.3 to 5.5 m, 2.0 m wide |
| `TT_P_Entry_Cliff` | prone | ridge 08, blade-like wall | 20 x 7 m | 7 % | 2.9 m | 0.3 to 3.8 m, 1.8 m wide |

"Seen from" is the share of standing viewpoints 10, 18 and 30 m away, all round, from which any part of the mouth shows.
Each prefab also exists as `_Sandstone` and `_SandstoneGrey`. The crouch cliff has no flat top, so it has no terrain
blend material.

## Placing one

1. Compile scripts (the catalog and the generator changed for these), then **Rebuild TT catalog**.
2. Place the entry prefab. Its pivot is the floor of the mouth and belongs **on the ground**; the cliff comes with it and
   reaches 0.9 to 1.4 m below the pivot. Use fairly level ground.
3. Cut the terrain hole with the Terrain Tool along the passage (table). It lies inside the rock.
4. Connect it: select it as the start (or as an end for connect mode) in the generator, or snap pieces onto opening "1".

Move and rotate the **entry** (the root). The cliff is its child, and it and its loose stones carry a `Hierarchy`
component so that they follow (the installer adds it, `cliffs/prefab_children_follow.py`). Pieces the generator has
already placed are separate entities and stay where they are. `Prefabs/Rocks/Cliffs/Cliff_Tunnel*.et` can be placed on
its own, but then there is no tunnel behind the mouth.

## The mouth

- The cliff's floor lies 6 cm under the pivot, so the passage floor starts 9 cm down and rises to 0 within 45 cm
  (`MOUTH_DROP`, `DROP_RUN`). The cut end of the shell there wears the mouth material, not `TT_Ground`, which glowed as
  a pale strip.
- The passage is 14 cm wider and higher than the joint ring for its first metre, so the rock rim (6 cm over the ring)
  hides its end face and first stretch of wall. What shows there is the cliff.
- The first 4 m use `Assets/Tunnels/TT/Data/TT_Earth_CliffMouth*.emat`: the cliff's rock layer in the prefab's colour,
  with less sky light than `TT_Earth_Entrance`. From 4 m on the passage takes no sky light (`TT_Earth`).
- The probe boxes start outside the mouth, get darker with depth and blend over 0.8 m (`BoxLerp`). The blend runs
  inward, so each box is that much larger than what it darkens. Strengths are in `probes()` in the installer.

## Rebuilding

    blender -b --factory-startup -P Docs/blender/cliffs/prep_entry_cliffs.py -- <prepped ridges> <src> [--only Walk] [--preview <dir>]
    ENTRY_CLIFF_SRC=<src> CLIFF_STAGE_DIR=<stage>/stage blender -b --factory-startup -P Docs/blender/cliffs/integrate_meshy_cliffs.py -- --only Cliff_TunnelWalk
    blender --factory-startup -b -P Docs/blender/tunnelkit_build_cliff_entry.py -- <stage>/pass
    TT_SRC=<stage>/pass blender --factory-startup -b -P Docs/blender/tt_lods.py -- <stage>/entry_lod TT_Entry_Cliff TT_C_Entry_Cliff TT_P_Entry_Cliff
    copy <src>/*.json to <stage>/entry
    python -I Docs/blender/cliffs/install_tunnel_cliffs.py <stage> assets     (then let Workbench build the .xob)
    python -I Docs/blender/cliffs/install_tunnel_cliffs.py <stage> prefabs

`<prepped ridges>` is the output of `prep_tripo_ridges.py`. `prep_entry_cliffs.py` picks the ridge, size and mouth for
each variant from the candidate list `SIZES`, and requires the view straight out of the mouth to be blocked.

If a cliff loses a material slot between two builds, delete its old `.fbx` and `.xob` before the assets step (keep the
`.meta`), or Workbench opens a modal dialog.

## Dug passage (2026-12-26/27, all three sizes)

The first 2 m are the cliff's own rock: one carve that narrows and bends, with uneven walls. The tunnel mesh starts 2.05 m in (`START`), wider than the
opening (`RIM_OUT`), behind a rock rim that runs in and out by up to 0.38 m (`LIP`), so no straight edge or flat dark ceiling shows. This replaces the
clean carve that `prep_entry_cliffs.py` makes; that script still chooses ridge, size and mouth (`<Size>.json`).

    blender -b --factory-startup --python-exit-code 1 -P Docs/blender/cliffs/prep_entry_cliff_dug.py -- ... --size Walk|Crouch|Prone
    integrate_meshy_cliffs.py, tunnelkit_build_cliff_entry.py and tt_lods.py as above

Checks before installing:

- `check_entry_cliff.py`: free height and width, back faces, gaps. "gap" counts rays that leave through the tunnel's far end; about 1 % is normal.
- `check_cliff_faults.py`: holes must be 1 (the passage), and few black faces.
- `check_see_through.py`: small channels through the rock. `plug_see_through.py` closes them without a new bake.
- `preview_entry_cliff.py` (Blender 5.2, `CLIFF_STAGE_DIR` set, or the mask does not match): views near, mouth, crawl, wall.

Free size in the rock part: walk 1.45 x 2.26 m, crouch 1.37 x 1.69 m, crawl 1.31 x 1.03 m at the narrowest place.

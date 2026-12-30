# Tunnel test kit (TT_) — plan

Goal: our own, very simple tunnel pieces that can't leak light, and a maze rule set so nobody can see further than
about 20 m underground (the engine culls what's below the terrain beyond that). The EoH Modular Tunnel Pack leaked sun
at its joints however we covered them (masks, light-blocker planes, dark probes).

## Pieces (one tunnel size: 1.4 m wide, 2.1 m high inside, flat floor)

| Piece | What it is |
|---|---|
| TT_Straight_4 | 4 m straight |
| TT_Turn90 | 90° turn, radius 2.5 m (entered from the other end it turns the other way) |
| TT_Dogleg_L / _R | 5 m long, 1.8 m sideways shift: breaks the line of sight without changing direction |
| TT_Slope | 1.2 m rise over 4 m, eased at both ends (reversed it goes down) |
| TT_Junction | small chamber, three openings, none in line with another |
| TT_Room | 6 x 6 m room, 2.6 m high, three staggered openings |
| TT_End | dead end |
| TT_Entry_Horizontal | mouth into a hillside: flared opening, then the tunnel |
| TT_Entry_Incline | 45° stair shaft, its top cut level with the ground |

## Light blocking, built into every piece

1. **Solid shells.** Every piece is a closed solid of earth: inner tunnel surface, outer surface 0.6 m further out, ends
   closed with rings. No single-sided faces; thick enough that shadow-map bias can't leak through.
2. **Sleeves over every joint.** Each opening carries a sleeve reaching 0.25 m past the joint over the neighbour's
   shell (and 0.25 m back over its own). Two joined pieces' sleeves overlap: there's no straight path from the earth to
   the inside at any joint. Both ends are identical, so any opening fits any opening.
3. **Timber frames at the joints.** 12 cm deep, 15 cm long, on each piece's own side of the joint: a seam that isn't
   quite perfect reads as two timbers meeting.
4. **Materials with no sky light.** The tunnel mod's EoH_Tunnel_Mud and EoH_Tunnel_Wood (image-based light 0, ambient
   0, double-sided, no fog).

## Sight lines under 20 m

- In the pieces: straights at most 4 m; doglegs; the junction's and the room's openings are never in line.
- In the generator: at most about 12 m of tunnel between view-breaking pieces (turn, dogleg, junction, room, slope with
  a full roof's rise). Anything else is refused once the run is used up.

## Pipeline

1. `Docs/blender/tunnelkit_build.py` builds every piece from a few numbers (profile, shell, sleeve, frame) and exports
   one FBX per piece to `Assets/Tunnels/TT/`: `<Name>_LOD0` + `UTM_<Name>` (collider = the same mesh), triangles only,
   materials `TT_Earth` and `TT_Wood`, memory points (empties) `1`, `2`, ... at each opening, 1 m above the floor.
2. Register in Workbench, patch each `.xob.meta`: materials -> the tunnel mod's emats, collider -> dirt gamemat.
3. Prefabs `Prefabs/Tunnels/TT/<Name>.et`: GenericEntity + MeshObject + RigidBody (BuildingFireView, static), like the
   Graben pieces.
4. The generator gets a kit switch (EoH pack / TT kit), the sight-line rule, and direct room attachment (TT rooms have
   the corridor profile at their openings, no doorways needed).
5. Test: generate in the test world, check at noon, low sun, and down the longest runs.

## Status 2026-11-22 (evening)

Done, not yet seen in Workbench:
- `Docs/blender/tunnelkit_build.py`: all 10 pieces build; every one is a closed solid (0 open edges, checked in Blender);
  room and junction checked hollow with clear openings by ray casts. Exported to `Assets/Tunnels/TT/*.fbx`, imported with
  `ExportFBXResource` (all Ok).
- `Docs/blender/tunnelkit_finish.py`: `Data/TT_Earth.emat` (the tunnel mod's mud: no sky light) and `TT_Wood.emat`,
  collider surface dirt, prefabs `Prefabs/Tunnels/TT/*.et`. Resource DB rebuilt; `TT_Turn90.et` resolves.
- Generator: "Kit" setting (EoH pack / TT test kit, separate catalogs `$profile:SP_TunnelCatalog_TT.txt`), TT rooms and
  the junction attach straight onto tunnels, "Longest straight run" rule (default 12 m: after that only a turn, dogleg,
  U-turn, climbing turn, ladder or room may follow). No light-blocking planes or dark probes for the TT kit.

Next:
1. Ctrl+Shift+R; generator Kit = TT test kit; Rebuild catalog; Verify catalog (every piece with a straight on each
   opening). Unknown until then: whether the FBX empties ("1", "2", ...) come through as bones (memory points). If not,
   the catalog reports "no sockets" and the sockets have to come from geometry instead.
2. Place TT_Entry_Horizontal or TT_Entry_Incline on the ground (pivot: mouth floor / hole centre on the ground), select it,
   Generate. Check light at noon and at a low sun; walk the longest runs.
3. Rebuild the kit after changing numbers: in Blender `TT_EXPORT=True; exec(open(...tunnelkit_build.py).read())`, then
   ExportFBXResource for each FBX, then `python Docs/blender/tunnelkit_finish.py`.

## Joints and mujahideen rooms (5 Dec 2026)

The installed kit is built by `Docs/blender/tunnelkit_build_asym.py` (which loads `tunnelkit_build_clear.py`).

**Joints** (a light arch line at the joints on slight bends):
- The asym corridor's ends were not the shared ring (up to 3.5 cm off): it now blends back to the ring towards each opening.
- Placed joints are not exact (world measured: 193 of 391 off by more than 2 cm or 1 degree). Every opening now has a
  *tongue*: the wall carries on 0.3 m past the joint, curving away into the neighbour (`TONGUE_LEN`, `TONGUE_DEEP`).
- Texture UVs run along and round the tunnel with a whole number of 2 m repeats per piece, mirrored left/right, so no
  jump at a joint in either direction.
- Not changed: cave pieces, `TT_Adapter_Cave`.

**Rooms** (`Docs/blender/tunnelkit_build_rooms.py`, structure only): TT_Room_Sleeping, _Armory (one door), _Shura,
_Prayer (turn so the mihrab faces about west-south-west), _Kitchen, _Cells, _Guardpost. Prefabs carry the hub dark probe.

Rebuild: run either builder headless with `CL_OUT_DIR=<staging>`, then copy the FBX into `Assets/Tunnels/TT`.
`CL_install.py` copies the older `full` staging set: do not run it for this.

## 2026-12-05, later round: angled rooms, mine adapter, fixes (not yet checked in game)

- **Angled rooms** (`Docs/blender/tunnelkit_build_rooms_skew.py`): TT_Room_Crossroads (4 openings), _Commander, _Barracks,
  _Ambush, _Cache, _Aid (3 each). Openings leave square to their wall, so headings are not multiples of 90.
  `GZ_TunnelCatalog.c` takes an angled heading from the memory point's local Y axis (outward on all TT XOBs).
- **TT_Adapter_Mine** (`Docs/blender/tunnelkit_build_mine_adapter.py`): funnel 1.5 x 2.5 to the tunnel ring, 3 m long,
  placed by hand on the side branch of `CoalMineShaft_USSR_01_junction` (floor about 0.16 m above the junction pivot).
  Taken out on 2026-12-20, back since 2026-12-29 together with **TT_Adapter_Mine_Ramp** (`MINE_RISE=0.50`: the tunnel lies half a metre above the mine).
  Both have a square collar that reaches 0.45 m back over the outside of the branch: the tunnel at the east mine meets it 3.7 degrees askew, and a slit of
  sky showed at one edge. Checked in our own game with the ramp in that gap: no ray gets out, nothing of the collar shows inside the mine.
- Cells: doorways 2.15 m, cells 2.25 m (were too low to walk through). Armory bays 2.2 m.
- Room and adapter prefabs carry their own dark probe: box over the model bounds, 1.8 m past every opening.
  Reason: suspected cause of the blue fog patch between two rooms (body outside both boxes). Unverified.
  Known uncovered spot, not fixed: TT_Turn90_Wide to the cave lake hall, cave side.
- Snap tool visuals are cleared when play starts (`Scripts/Game/EoHTunnelGen/GZ_TunnelPlayHook.c`).

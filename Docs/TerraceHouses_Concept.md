# Terrace houses (concept 2026-12-24, built 2026-12-25)

Prefabs: `Prefabs/Structures/TerraceHouses/`. Origin of every house: front left corner on the stable floor.

| Prefab | Use |
|---|---|
| `TerraceHouse_X.et` | front row: stable door or gate open to the yard, whole back wall, 7.4 m of rubble foundation below |
| `TerraceHouse_X_Upper.et` | with a row in front of it: stable openings bricked up, dark stable, same foundation |
| `..._NoBase.et` | the same without the foundation (`TerraceHouse_Base_X.et`): over a house whose tunnel leads into the slope |
| `..._Tunnel.et`, `_Upper_Tunnel.et` | A to D only: with the way into the tunnels, its ring sticks out at the back and must be under ground |
| `TerraceHouse_Front.et`, `_FrontR.et`, `_FrontCorner.et`, `_FrontWide.et` | four stairs to a front door of the lowest row: climbing to the right, to the left, round a corner, straight |
| `TerraceHouse_Lane.et`, `_LaneRest.et`, `_LaneGutter.et` | three stairs for a 2 m lane, one row up |
| `TerraceHouse_Kerb.et`, `_Pier.et` | low wall for an open roof edge, end of a parapet |
| `TerraceVillage_Sample.et` | eight houses with stairs: shows how it goes together |

## Ready-made compounds

`TerraceCompound_<n>_<name>.et`: each holds all eight houses once, with foundations, stairs to every door and low walls at the open roof ends.
Origin: front left corner of the first house, on the ground in front of it. Heights are above that point.

| Compound | Idea | Ground it wants |
|---|---|---|
| `1_Stairway` | narrow and high, four rows, the stair lane jumps from side to side | 24 m wide; 3.4 / 6.8 / 10.2 m high at 6.4 / 12.8 / 19.2 m back |
| `2_LongRow` | two long rows | 44 m wide; 3.4 m high at 6.4 m back |
| `3_Crown` | 4, 3 and 1 house, the timber house alone on top | 40 m wide; 3.4 / 6.8 m high at 6.4 / 12.8 m back |
| `4_Yard` | front row, a level yard 9 m deep behind it, two rows above the yard | 32 m wide; yard level 3.4 m from 6.4 to 15.4 m back, then 6.8 m high at 21.8 m |
| `5_Bend` | two terraces turned 28 degrees to each other, round the inside of a valley | two strips 20 m wide, 3.4 m high at 6.4 m back |
| `6_Split` | two terraces with a path of bare ground between them, the right one a floor higher | left 22 m wide, 3.4 / 6.8 m high at 6.4 / 12.8 m back; right starts 3.4 m high, 5 m back |

The layouts are in `th_compounds.py`; it also refuses a layout with a blocked stable, a door without a way to it or two pieces in each other. `th_compounds_view.py` renders them on a
fitting slope and walks up every stair on the finished models.

## Placing them

Plugin **Terrace Houses** (`Scripts/WorkbenchGame/GZ_TerracePlugin.c`, menu entry opens a window; Ctrl+Shift+H snaps at once).

- **Snap:** put the pieces roughly in place, select the house that stays first, then the others, run. They go to the nearest free place of the
  grid: beside it, in the row above or below, with or without a 2 m lane. One selected piece snaps to the houses that already stand around it.
- **Build** (in the window): select one house, turned the way the front should look, write the rows from front to back, e.g. `A F H / 2 D L G / E L B`
  (`L` = lane with stairs, a number = metres left free), press Build. "Build random rows" rolls the rows.
- The log then says which house hangs over the ground, where the slope behind is too low and where the `_Upper` version belongs. The plugin
  changes no terrain and deletes nothing.

The slope: front row on a flat strip (the foundation reaches 7.4 m below the floor), the ground 3.4 m higher 6.4 m behind it, and so on. Terrain holes for the
stables are cut by hand, as for the cellars of the compounds.

## Rebuilding

From `Docs/blender/clay_houses` with `CH_SET=terrace`: `ch_build.py` (CH_HOUSE=A..D with the tunnel, A_Closed..H_Closed without, 15-30 min), `ch_bake.py`, `ch_wood.py -- A` (wood only, keeps the clay and
its maps), `ch_check.py -- A`, `ch_cover.py -- A`, `ch_kitchen.py`; loose pieces `terrace_houses/th_parts.py`. Then `th_write.py` (stage) and `th_install.py House_A` (into the
running Workbench). Run `ch_kitchen.py` and `th_life.py` again after every rebuild of a house, before `th_write.py`. `th_blocks.py` shows the layout as plain blocks within seconds. Layout: `th_layout.py`; cameras: `th_views.py`. The concept's block model: `th_concept.py`, `th_sheet.py`.

## Wear and damage

Planned once per house in `th_layout.py` through `th_decay.py`, so the model, the surface, the wood and the prefab children all agree. Every mark has a cause:

- Parapets broken down in brick courses; some of the fallen mudbricks lie on the roof (prefab children, never mesh).
- Corners rounded off, step edges trodden away, the foot of the wall hollowed by splash water and salt.
- A gully below every rain spout, one spout snapped off, soot above the openings of rooms with a hearth.
- Holes smeared shut with darker mud, square holes of the builders' scaffold, grime from hands beside the doors.
- Dung cakes drying beside the stable door, with rings where some were taken off; broken window sticks; rope lashings.

`th_life.py -- A_Closed,...` finds the resting places of the loose things on the finished models and writes `life.json`; `th_write.py` puts them into the prefabs.
The `_Tunnel` versions of A to D were built before this and still have the older, cleaner look.

## The grid

- Every house is 6.4 m deep and has two floors of 3.4 m: a stable or store dug into the slope, living rooms above.
- The next row stands 6.4 m further back and 3.4 m higher (28 degrees). The roof below is its front yard, its stable lies behind the living rooms of the house below.
- Widths are multiples of 2 m. Any house fits beside, above or below any other; rows may be shifted sideways in 2 m steps.
- Fixed for all: floor and roof heights, front and back wall planes, and the rear 1.85 m of every roof, which stays free as the path in front of the next row. Everything else may be as crooked as the compounds.
- On a gentler slope the rows move apart and the ground between them is a yard.

## Pieces

| Piece | Width | What sets it apart |
|---|---|---|
| A Stable house | 10 m | plain front, one wide stable, living room with bench, kitchen |
| B Veranda house | 12 m | open veranda with posts and railing, living room and kitchen behind it, separate winter room |
| C Skylight house | 8 m | one tall room with five posts, benches and a stepped timber skylight in the roof |
| D Timber house | 10 m | rubble stone below, timber courses in the walls, own terrace cut out of the corner, shade roof on top |
| E Tower house | 6 m | narrow, a third floor over the front of the roof, its door opens on the roof path |
| F Courtyard house | 12 m | two wings round a small open court, winter room and kitchen in the wings |
| G Roof house | 10 m | own stair up the side to the roof, open summer room up there |
| H Round corner house | 8 m | front corner is a round tower that ends as a lookout on the roof |
| Lane | 2 m | trodden clay with flat stone slabs |
| LaneRest | 2 m | steps edged with poles, a rail, a seat half way |
| LaneGutter | 2 m | rough rubble steps, channel for the rain |
| Front | 6.3 m | pale clay, side wall |
| FrontR | 6.3 m | dark earth held by logs |
| FrontCorner | 4.7 m | red clay, turns a corner, pole rail |
| FrontWide | 2.6 m | big slabs, fans out at the foot, 5.6 m deep |

## Carried over from the compounds

Kitchen in every house, props only in the prefab, own plank doors, probes and overlapping light volumes, tunnel link optional (back wall of the
stable, straight into the hill; own `_Tunnel` prefabs, the others have no opening there), latrine placed by hand at the end of a row, layered materials with baked relief, no loose stones in the mesh.

## Learned while building

- Partition walls between two stable rooms need 0.5 m or more: the worn surface eats up to 0.17 m from either side.
- Ceiling matting and joists have to be cut out over a stair; a check on the clay alone does not see them (`ch_check.py` now tests everything visible).
- Stone foot: flat rubble in rough courses, joints filled with mud, mostly under the clay coat (user: the first, deeper version was too aggressive).

## References

- User's drawing "Terrassenfoermige Hangdoerfer" (roof as terrace, stable below, veranda, side stairs).
- B. A. Kazimee, Int. J. Design & Nature and Ecodynamics, 2009, https://iieta.org/download/file/fid/46481: Nuristan houses stacked so that one roof is the next house's terrace, timber frame with stone infill, verandas (read as a search extract, not in full).
- https://pamirs.org/about/the-pamiri-house: five posts and the stepped skylight of house C.

## Light and ceilings (reworked 2026-12-25)

- One light system per building: living rooms, stable, cellar and stairwell share one BSP hull and one probe. Separate dark probes for the
  basement did not work: seen from the living room the stairs were lit by daylight, with a hard edge in between.
- A door's light volume ends in the middle of the planks, so the leaf is dark inside and lit outside.
- Volumes stay inside the walls: each side is straight or slants by 9 degrees or more (Workbench drops volumes with faces 1 to 5 degrees off), leaning walls get a lower
  and an upper volume, deep niches and windows a box of their own, round corners five tangent planes.
  Workbench needs all six straight faces in every volume and takes at most eight slanting ones; `ch_lights.py` ensures both.
- `ch_cover.py` checks both ways: COVER = surface seen from indoors without a volume, OUTSIDE = surface seen from outdoors inside a volume.
  A to D with tunnel report about 2 m2 OUTSIDE: that is the buried neck to the tunnel.
- Ceilings and poles are tiling layers (reed and rush mats, bare stems, mud; four kinds of wood) mixed by a mask on UV set 1, with their detail
  in a relief map (`ch_ceiling.py`). Flat matting has few triangles.

## Colours (2026-12-27)

- Clay follows the new ground soils: the even clay of the ArmaTerrainCore houses (`ClayEven`), crack relief only on B, E and G, stone foot less yellow (`soil()` in `ch_layers.py`, both sets). The flat clay compounds use the same clay; on their walls the net of dark cracks became patches of even clay.
- `DirtWall_01` got the same tone (table `LOOK` in `Docs/blender/dirt_walls/write_wb.py`): the net of dark cracks became even clay patches, the coarse earth stayed.
- `DirtWall_01`, repeats along a wall: every piece started at the same spot of the earth texture, so one crack and one white pebble came back at each joint. Each piece now has its own offset (`shift` in `write_wb.py`; all damage states of a piece share it), the earth layer is `DirtWallLayer_MudSoft` (`Docs/blender/dirt_walls/make_mud_soft.py`) and the dirt streaks are weaker (`DIRT_OPACITY`).
- `DirtWall_01`, four surfaces per piece: the material and `_V1` to `_V3` differ in clay patches, dirt, straw, texture offset and how much of the stone foot shows (`Docs/blender/dirt_walls/wall_variants.py`). `GZ_WallVariantComponent` on the wall prefabs gives copies of a piece that stand near each other different ones; `Fixed Version` on a wall sets one by hand. Damaged states have one surface only. Straw tufts and holes that are modelled still repeat.

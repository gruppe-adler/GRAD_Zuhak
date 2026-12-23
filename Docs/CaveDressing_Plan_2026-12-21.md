# Cave dressing plan (2026-12-21) - plan only, nothing built from it

Written for the user and for Mistral/Claude sessions that pick it up. Request (user, 2026-12-21): the cave shells need more dressing; today only a few stalactites exist, stalagmites and "the other decorations we had before" are missing.

## 1. What exists today (checked)

- **Shells are bare.** `cave_shell_gen.py` stops before formations on purpose (`CaveModular_Plan.md`): no stalactites, stalagmites, straws, columns, curtains. 16 shells in the addon (11 after today's removal of five, plus four multi-level ones being built).
- **Only dressing piece family: islands** `Prefabs/Tunnels/Caves/Islands/Island_I1, I2, I3` (ceiling pad with 3-4 pendants, one smooth mesh). They hang on **flat roof slots**, and only `Cave_Shell_Hall_Lake` has slots (7, `cave_shell_slots.py`). Result: `Cave_Shell_Hall_Lake_Dressed.et`. None of the other shells has slots, so they have no dressing at all. Engine look of islands is still unverified (halo/seam work 2026-12-19).
- **What the old caves had** (parameters of the wave-2 generator, `W2_assets.BASE`): stalactites, stalagmites, stalactite/stalagmite `pairs` (grown together to columns), `columns`, `straws`, `curtains`, `hero` formations, `gours` + `pools` (rimstone terraces), `candles`, `boulders`, `cracks`, root mounds. They were welded into the room mesh (200-300k tris per room). The generator still produces the specs (`plan_specs`: Cascade planned 277 formation specs) but the shell run discards them.
- Rules that apply: no flat plane, nothing mirrored/copied (user: vary repeated elements), tiling MatPBRMulti plus generated mask, every slot under 65k tris at every LOD, no baked atlas, first-person close-up check. Formations may not block the walk/crouch/prone routes (route centrelines exist in `GZ_CaveRoutes.txt`).

## 2. Two ways, and the recommendation

**A. Dressing layer per shell (fast, keeps the old look).** Run the generator with formations on, but write them out as their own mesh instead of welding them: `<Shell>_Dressing` (LOD0-2, collider only for columns/large stalagmites), UV scheme and material of the islands (mask zones tip/body/root). It becomes one extra child of the shell prefab (one more entity, one or two draw sections). Same seed gives the same formations as the old caves, kept off the routes by the generator itself. Cost per shell: build time 2-4 min plus a reduction pass; triangles are the new budget (below). Seam rule from the island work: the formation root must be one smooth union with a buried pad, no flange.

**B. Library plus placement tool (variety, reuse).** About 8-10 unique meshes per kind (pendant cluster, stalagmite cluster, column, straw bunch, curtain, rimstone terrace, candle group, boulder cluster), instanced with yaw/scale/lift variation by a Workbench plugin that runs when a shell is placed (same hook as the wire generator, `GZ_CaveHook.s_OnPieceBuilt`). The plugin samples the ceiling and floor with traces, keeps clear of `GZ_CaveRoutes` centrelines and outlets, density per shell as a property, hide/rebuild switch like the wires. Floor pieces (stalagmite mounds) are the floor twin of the islands: a buried pad with the stalagmites on it. Needs per-kind slot-less placement, which only works when roof and floor have normals within ~25 degrees of vertical at the hit (reject steep spots).

**Recommendation:** A for the first pass on every shell (the caves look finished at once and the generator already knows the right places), B later for the repeated variety. Do not build B first: it needs the library, the tool and the placement rules before the first cave looks better.

## 3. Budgets to decide (my estimate, not measured)

- Island pieces today: not measured here; the earlier note is "a 2 m stalactite is about 5k tris at LOD0".
- Proposal: dressing layer at most **60k tris LOD0 per shell** (about 40 % of the shell mesh), LOD1 30 %, LOD2 17 %, one slot under 65k. A hall with 150 formations does not fit at 5k each; so formations must be graded: 5-10 hero pieces at 3-5k, the rest at 300-800 tris, straws and candles as bunches in one mesh.
- Argue the final numbers from the Bohemia pages "Model Performance" and "Level Of Detail", as the project rule says.

## 4. Steps (A first)

1. Pick one pilot shell (suggest `Cave_Shell_Cascade`: tall, existing specs, floor gours) and run the generator with formations kept separate (new switch `SHELL_DRESSING=1` in `cave_shell_gen.py`: build formations as before, subtract the shell surface, export `<name>_dressing.fbx`).
2. Reduce/UV with the island export scheme (`cave_island_export.py` charts), mask zones tip/body/root, one MatPBRMulti material shared with the shell layers.
3. Probe/lighting: dressing is inside the shell's probe box, nothing to do.
4. Install as child of the shell prefab (`cave_et5_install.py` style), check log and a first-person close-up (30-50 cm).
5. If the pilot is accepted: batch the rest, then decide about B.

## 5. Open questions for the user

- Budget per shell (proposal above: 60k)?
- Colliders: stalagmites and columns blocking walking are usually wanted; straws and curtains not. Agree?
- Pilot shell Cascade, or one of the new multi-level shells once they are installed?
- Is the island look (halo/seam) accepted in the engine? A reuses its mesh scheme; if not, A needs the seam work first.

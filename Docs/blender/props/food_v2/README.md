# Food props and tandoor oven, version 2 (2026-12-23)

Replaces the output of `build_bamiyan_food_props.py`, `build_bamiyan_kebab_grill_photogram.py` and the oven part of
`build_bamiyan_hero_photogram.py`. Do not run those for these assets again: they write straight into the addon and would overwrite version 2.

- `fetch_scans.py <dir>` downloads the CC0 Poly Haven scans.
- `fv2_lib.py` holds shapes, scan materials with weathering (cavity grime, settled dust, soot) and the bake.
- `fv2_build.py -- <asset>` builds one dish or prop. `oven_v2.py` builds the oven, `make_pale_plaster.py` its base layer.
- `fv2_install.py <staging> textures | models | prefabs | check` installs. Run the steps in that order and wait for the `.edds` after the first.
- `children.json` lists which loose props sit where in each dish prefab (Enfusion coordinates).

Environment: `FV2_SCANS` = scan folder, `FV2_OUT` = staging folder outside the addon. Blender 4.5, `--factory-startup --python-exit-code 1`.

A dish model holds only the food and the vessel it lies in. Spoon, cloth, cups, teapot, sweets, skewers, board, churn and pomegranates
are separate `Bamiyan_Food_Prop_*` prefabs, placed as children. The oven has no children.
The oven uses `MatPBRMulti`: pale plaster, cracked plaster (mask R), bare mud brick (G), ash (B), soot in the dirt layer.

# Task: one clay-look prototype room (`Room_Aid`), for review

Repository: this addon (GRAD Zuhak). Read `CLAUDE.md`, `AGENTS.md` and `Docs/TunnelKit_Plan.md` first.

**One room only. Nothing is installed into the addon.** The user judges the pictures first.

## Goal

A dug clay/earth room: rounded corners, uneven walls, no flat planes, no ruler-straight edges. The user's rule for all
current work: **we do not want to lose detail, we want to lose geometry and get the same detail another way**. That
means a low-polygon mesh with a normal map baked from a detailed one. Displaced geometry alone is not the answer.

## What exists

- Room geometry comes from `Docs/blender/tunnelkit_build_rooms.py` and `tunnelkit_build_rooms_skew.py`. The skew rooms
  already have irregular outlines. `tunnel_support/ts_rooms.py` only adds cables and lamps; it does not build rooms.
- Installed model: `Assets/Tunnels/TT/TT_Room_Aid.fbx`. Prefab: `Prefabs/Tunnels/Rooms/Room_Aid.et` (a `Building` with
  `UndergroundStructure`, probe volume and child entities).
- A working high-to-low normal bake: `Docs/blender/caves/cave_shell_bake.py` (output `_NMO.tif` and `_MASK.tif` on a
  unique second UV set). Use it as the model; do not edit it, copy what you need into your own script.
- The matching material setup: `Assets/Tunnels/Cave/Modular/TT_Cave_Shell.emat` (`MatPBRMulti`, tiling layers plus
  mask, baked normal on UV set 2).

Check these paths before relying on them: several older scripts still use the former `Prefabs/Tunnels/TT/` folder and
old prefab names.

## To build

1. A new script, `Docs/blender/tunnel_clay_room.py`, that takes the installed room FBX as input and leaves it unchanged.
2. **Only the earth shell** is reworked. Timber frames, supports and props stay exactly as they are.
3. **The openings must not move.** Every vertex within 0.5 m of an opening stays where it is, so the room still fits the
   tunnel pieces. Keep the sockets / memory points.
4. High mesh: rounded corners and irregular walls (bulges up to about 15 cm, finer clay relief on top).
   Low mesh: at most the current LOD0 triangle count, with LOD1, LOD2 and the `UTM_` collider.
5. Near the lamps and cables the low mesh moves at most 3 cm, otherwise they float or sink. Report the gaps.
6. UV1 for tiling textures at real-world density (at least 1024 px/m), without visible seams; UV2 as the unique atlas
   for the baked normal. Keep all material slots of the FBX.
7. Textures: use the layers the addon already has. Any new source goes into `THIRD_PARTY_TEXTURES.md`.
8. No light leaks: cast rays from inside the room and report every one that escapes anywhere but through an opening.

## Rules

- All output goes **outside** the addon folder (set `CL_OUT_DIR` if you reuse the room builders: their default is inside
  `Docs/`, and Workbench imports everything it finds there).
- Do not commit, do not touch prefabs, `.emat`, `.meta` or installed models.
- Do not touch anything under `Assets/Tunnels/Cave/`, `Prefabs/Tunnels/Caves/` or `Scripts/`.
- Headless Blender: `--factory-startup -b --python-exit-code 1`.

## Done when

Write `Docs/Handoff_Mistral_2026-12-21_clay_room_result.md` with: the output folder; triangle counts per LOD, before and
after; the ray test result; and pictures **with the normal map applied**: an overview from inside, a close-up from
30-50 cm, one of an opening with the neighbouring tunnel piece, and a before/after from the same camera. State what was
not verified (nothing has been seen in the engine).

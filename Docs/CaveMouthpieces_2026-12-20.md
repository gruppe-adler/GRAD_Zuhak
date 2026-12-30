# Cave mouthpieces (replace Adapter_Cave), 2026-12-20/21

A mouthpiece is a cave link end (lobed room end, exactly the link's end A) that narrows over 2.6 m to the exact tunnel-kit ring (S 1.6 x 2.2, C 1.4 x 1.64, P 1.2 x 0.965) with a 0.6 m sleeve. Per user decision 2026-12-19 each mouth type is its own piece, there is no universal adapter.

## Files
- `Docs/blender/caves/gen_ring_from_surface.py` writes `cave_mouth_ring.py` from `cave_mouth.py`'s `build_surface` by asserted text patches. `cave_mouth.py` is not changed. Edit the generator, then re-run it:
  `python -I gen_ring_from_surface.py cave_mouth.py cave_mouth_ring.py`
- Build one preset: `MOUTH_MODE=link MOUTH_INNER_KEEP=1.5 MOUTH_RENDER=1 blender --factory-startup -b --python-exit-code 1 --python cave_mouth_ring.py -- <out outside the addon> <preset 1..10>` (about 5 min; 3 in parallel is fine). Output: FBX, JSON (tris per slot, open edges, routes S/C/P, sockets), renders.
- `Docs/blender/caves/cave_mouthpiece_install.py <staging> list|meta|fbx|prefab [--dry] [--only 06,07] [--to <dir>]`: installs only pieces with 0 open/non-manifold edges, every slot < 65000 and a walk route for their own class.
- Model names `TT_Cave_Mouthpiece_<S|C|P>_<NN>_<Name>` in `Assets/Tunnels/Cave/Modular/` (material `TT_Cave_Shell_Day.emat`, 3 slots). Prefabs `Prefabs/Tunnels/Pieces/Adapters/Adapter_Mouth_<cls>_<NN>_<Name>.et` (`Building`, `UndergroundStructure 1`, `GZ_TunnelExposureComponent`; no probes yet).
- FBX memory points: `1` = kit ring end (out = +y), `2` = room end at the cave outlet (out = -y), the same convention as `Adapter_Cave` (the snap tool treats socket index 1 = bone "2" as the cave opening).

## Results (72,000 LOD0 triangles each; 8 from build `ring_v6`, Terraces and Blister from `ring_v7`)
All 10 installed: S 01 Fissure, S 06 Keyhole, C 02 Teardrop, C 03 TwinLobe, C 04 Terraces, C 07 Porch, C 08 DipLens, C 09 Skylight, P 05 Blister, P 10 UnderCutCrawl.
Terraces and Blister first failed the walk check 0.3 m before the ring: the sample lattice sat 8 cm off the ring axis and read 1 cm too little wall clearance. The lattice is now centred on the ring axis (hand measurement along the passage confirmed head and wall clearance were fine).
Verified: geometry reports, the route checks, renders (front close-up, inside along the passage); in Workbench (2026-12-21): all 10 xobs built, the prefabs load without Wrong GUID after a rebuild, and the user's tunnel catalog rebuild lists all 10 as kind 15 (transition) with sizes S/C/P.
Workbench note: FBX files that were already in the folder when Workbench started were NOT imported (log: `metafile without corresponding resource`); `wb_resources rebuild` on each FBX built the xob, then the prefab needed a rebuild too.
NOT verified: placing one with the snap tool, the seam to a real kit piece, lighting (no probes).

## Fixes on the way (all in the generator)
- Rock face moved from the link's ragged box wall (0.5 m short) to the end of the sleeve.
- LOD0 72,000 (110,000 gave 89,000 in the Earth slot).
- Ring opening 5 cm wider than the kit ring at the plane, 12 cm in the neck; neck roughness only widens; the joint section carried on along the neck (the link's own field closes up beyond the joint and dented the neck: ceiling 2.03 m, walls 0.71 m).
- Route goal: the last 0.15 m of the ring plane.

## Scripts
- `GZ_TunnelCatalog.c`: `Adapter_Mouth_*` = TRANSITION; piece size = class letter; socket "1" = class, socket "2" = S (the cave outlet).
- `GZ_TunnelSnapTool.c`: the adapter put in front of a cave opening is a random `Adapter_Mouth_S_*` (no more `Adapter_Cave`).
- Compile in the Script Editor, then rebuild the tunnel catalog (the cache was moved aside, so it rebuilds by itself).

## Rock lip against the pale sleeve face (2026-12-29)

Every tunnel piece reaches 0.3 m past its joint; the end face of that sleeve is not darkened underground and shows as a pale arc when the mouthpiece is wider there. `Docs/blender/caves/cave_mouth_lip.py` adds a lip of rock in the neck that covers it, for all levels of detail and the collision mesh. Done for `S_06_Keyhole`. `S_01_Fissure` has the same fault; the C and P pieces are not checked.

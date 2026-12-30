# Cave audio: echo and dripping water (2026-12-30)

## Why there was no echo

The engine decides for every sound and for the listener whether it is indoors and how large the room is (`GInterior`,
`GRoomSize`, in m3). All echo comes from these two values. All our caves, tunnels and rooms counted as outdoors (0 / 0).

Indoors needs both:

- a `Building` entity with a `WorldSubsceneComponent` (a `GenericEntity` does not work),
- a model with a `BSP_` hull and at least one `PRT_` opening, built with `GenerateBSP 1`.

## Sound rooms

Every piece has an invisible child `Building` with a model from `Assets/Tunnels/Sound/SND_*.xob` (about 2-6 KB, two tiny
triangles, no collision). The pieces with supports and lamps inherit it. Entrances and shafts open to the sky have none.

What the engine does, measured in our own game instance:

| Finding | Consequence |
|---|---|
| One room answers for each point. Around its space lies a margin of 0.5 m that answers "outdoors" | where two pieces meet, a strip of 0.3 to 0.5 m stays outdoors. `GZ_CaveEar` holds the last values there; rooms overlap as little as possible |
| Which room wins where two overlap cannot be controlled | the space must fill its own box: channels or side chambers make the neighbours fail |
| The size is the world aligned bounding box of the space | the depth of the box into the rock below sets the echo; turned pieces read somewhat larger |
| The value drops to 0.5 near an opening | the opening sits at the very bottom, far from any player |
| A `BSP_` hull without an opening is dropped by the importer | every room has one `PRT_` |

Echo in the game's mixer: small rooms up to about 1,500 m3, medium 1,500 to 3,500, large from 3,500, full at 18,000.
Sizes given: prone 600, crouch 900, standing and karez 1,200, rooms 1,500 to 2,700, links and plugs 2,500, caves 1.6 times their real
volume up to 18,000. The table is in `Docs/blender/cave_sound_jobs.py`.

New piece: `cave_sound_jobs.py` (list), `cave_sound_rooms.py` (Blender, FBX), `cave_sound_meta.py` (metas), build in
Workbench, `cave_sound_install.py` (child in the prefab).

Tools: the tunnel catalog skips the child (`IsScenery`). The names avoid `Cave_Shell_` and `Cave_Link_`, because the decoration
and wire tools look for these words.

Checked on the real map 2026-12-30: 1,760 of 1,898 points in 192 placed pieces indoors (0 before), all caves and rooms complete except
one point, 13 of 3,440 open air points indoors (at the cliff dwelling and one cave mouth). Pictures with and without the rooms are the same.

## Dripping water

`GZ_DripComponent` sits on the 24 stalactite and straw prefabs, nothing is placed by hand. The tips come from
`Docs/blender/cave_drip_tips.py`. Which tips are wet and how fast they drip follows from the position, so it is the same on all
machines. A drop swells for 1.6 s, falls to the floor below, and leaves a small ring and a sound where it lands.

- Runs only near the camera (35 m sound, 18 m drop), not on the server, nothing over the network.
- Heard only when the camera is below ground.
- Loudness: `Volume` of the bank in `Sounds/Tunnels/Drip/GZ_Cave_Drip.acp` (-18). Samples are the game's own coal mine drops.
- `m_fWet`, `m_fFast`, `m_fSlow` on the component: share of wet tips, fastest and slowest rhythm. `m_bLog` writes every drop.

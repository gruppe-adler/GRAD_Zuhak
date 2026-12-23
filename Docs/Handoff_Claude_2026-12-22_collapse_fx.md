# Handoff 2026-12-22: tunnel collapse sound and particles

Request: when a tunnel support is half destroyed or collapses, play a rumble (one of four takes) and particles
(Blast_big_dirt always, wood optional, plus dirt trickling from nearby ceilings).

## What was added

`Scripts/Game/EoHTunnelGen/GZ_TunnelCollapseComponent.c`, new attribute category **Tunnel Collapse FX**. All old
attributes and the code paths for one blast, one state and digging out are unchanged. The new code runs at every step
down. It does not run on DigOut or for players who join later (OnRplLoad).

- Server: `OnDamage` picks a seed, plays the effects itself (listen server / SP) and sends `RPC_CollapseFx(seed)`
  (Reliable, Broadcast) to all clients. The base state RPC only carries the base `m_DestroySpawnObjects` and
  `m_eMaterialSoundType`, which still play as before. Because of the seed, every machine picks the same wood effect and
  ceiling points. A dedicated server (`System.IsConsoleApp`) skips the effects.
- Sound: played the same way as the base `SCR_DestructionUtility.PlaySound`: `SCR_SoundManagerModule.CreateAudioSource`
  with its own `SCR_AudioSourceConfiguration` (flags Static | FinishWhenEntityDestroyed, the same value 5 as the base
  MPD manager), placed at `m_vCollapseFxOffset`.
- Particles: `ParticleEffectEntity.SpawnParticleEffect`, world-aligned at the same point. The wood effect uses the
  support's orientation.
- Ceiling dirt: `m_iCeilingDirtCount` points, at random up to `m_fCeilingDirtRadius` along the support's local Z (the
  tunnel axis) and `m_fCeilingDirtHalfWidth` across it, at `m_fCeilingDirtSearchFrom` height. A trace from the middle
  to each point pulls it back 0.3 m in front of any wall or bend it hits. A trace then goes straight up
  `m_fCeilingDirtSearchUp`. If it hits nothing (open sky) or hits a character, that point gets no dirt. Traces use
  TraceFlags.ENTS and exclude the support itself. Each point starts after 0 to `m_fCeilingDirtMaxDelay` s and stops
  emitting after `m_fCeilingDirtDuration` (each point varies by up to a third). The effect's own emitting time of 60 s
  is a fallback, so a trickle ends even if the stop call never comes. The destructor removes the calls still queued.
- `m_bCollapseFxLog` prints one line per step: phase, sound played or not, and the number of ceiling points found.

| Attribute | Default |
|---|---|
| m_bCollapseFx | 1 |
| m_bCollapseFxLog | 0 |
| m_vCollapseFxOffset | 0 0.5 0 |
| m_sCollapseSoundProject / m_sCollapseSoundEvent | `{830C9FF9A2B7E422}Sounds/Tunnels/Collapse/GZ_Tunnel_Collapse.acp` / `SOUND_GZ_TUNNEL_COLLAPSE` |
| m_sCollapseBlastParticle | `{3FB799A590B3F811}Particles/Blasts/Blast_big_dirt.ptc` |
| m_fCollapseWoodChance | 0.5 (one of the three below, at random) |
| m_sCollapseWoodParticle1/2/3 | Dest_Prop_Wood_Large / Dest_Prop_Wood_Medium / Dest_Wooden_Pole |
| m_sCeilingDirtParticle | `{AC973A683C5D033D}Particles/Enviroment/Dirt/GZ_Ceiling_Dirt_Trickle.ptc` |
| m_iCeilingDirtCount, m_fCeilingDirtRadius, m_fCeilingDirtHalfWidth | 5, 4 m, 0.45 m |
| m_fCeilingDirtSearchFrom, m_fCeilingDirtSearchUp | 1.2 m, 3 m |
| m_fCeilingDirtDuration, m_fCeilingDirtMaxDelay | 12 s, 1.5 s |

The support prefabs (`Prefabs/Tunnels/Support/Sup_Frame_*.et`) still have their old `m_DestroySpawnObjects`, which
already spawn Dest_Prop_Wood_Large and Dest_Prop_Default_Medium at every step. The new wood chance comes on top of that.
Set it to 0 there if it looks like too much.

**The dirt walls use the same component.** All 15 `Prefabs/Structures/DirtWall_01/*.et` (and their generator
`Docs/blender/dirt_walls/write_wb.py`) now set `m_fCollapseWoodChance 0`. They get the rumble and the dirt blast, and
ceiling dirt only where something is above them.

## Files

| File | GUID |
|---|---|
| `Sounds/Tunnels/Collapse/Samples/GZ_Tunnel_Collapse_Rumble_01.wav` (from `#3-1797956819114`, 2.5 s) | 35DFE582A9DFCB99 |
| `.../GZ_Tunnel_Collapse_Rumble_02.wav` (from `#4-1797956855031`, 5 s) | 43940EF34C802DF0 |
| `.../GZ_Tunnel_Collapse_Rumble_03.wav` (from `#3-1797956855029`, 5 s) | F96F82DE8DE2B05D |
| `.../GZ_Tunnel_Collapse_Rumble_04.wav` (from `#2-1797956855028`, 5 s) | 429917D5323C4773 |
| `Sounds/Tunnels/Collapse/GZ_Tunnel_Collapse.acp` | 830C9FF9A2B7E422 |
| `Particles/Enviroment/Dirt/GZ_Ceiling_Dirt_Trickle.ptc` | AC973A683C5D033D |

- WAVs: stereo averaged to mono (they are 3D point sources, as the base samples are) and level-matched to about
  -23 dBFS RMS. The originals in Downloads are untouched. Source: ElevenLabs (user 2026-12-22), recorded in `THIRD_PARTY_TEXTURES.md`
  section 7.
- `.acp`: modelled on the base `Particles_Debris_Wall_Concrete.acp` and `Destruction_Multiphase(_Vehicle).acp`. One
  sound, `SOUND_GZ_TUNNEL_COLLAPSE`, uses the parent `Sound_Destruction_Multiphase_Break.conf`, as the base MPD break
  sounds do (static, speed of sound). The chain is a bank of the 4 takes (random pick, volume variance 2, pitch
  variance 3) into a shader with spatiality, amplitude and frequency. Amplitude: parent `-25LUFS_to_-20LUFS`, inner
  4 m, outer **300 m**. Frequency is driven by `Props_Occlusion.sig`. Output goes to the FinalMix `Impacts` bus, the
  same bus and port as the base MPD sounds. There are also reverb sends (Reverb_Base.sig: small/medium/large/exterior),
  copied as they are in the vehicle MPD project. sourcesLimit 3.
- `.ptc`: built from `Water_Drops_Mines.ptc` (an ellipse patch emitting continuously, with gravity), with the water
  drop prefab taken out. It has four emitters: `dirt_trickle` (fine grains over a 0.7 m patch, Dirt_Base_01 sprites),
  `dirt_stream` (a thin stream), `dust_haze` (faint brown Smoke_Base_Debris_01 puffs sinking slowly) and `dirt_clods`
  (a few Explosion_Debris_Dirt prefab clods that collide and land). Grains live about 0.75 s, which is a fall of
  about 2.2 m.

Staging and the build script are outside the addon:
`C:\Users\nomisum\AppData\Local\Temp\claude\s\115210364594\scratchpad\collapse_fx\tools\build_stage.py`. It keeps
the GUIDs in `...\collapse_fx\stage\guids.json` when re-run.

## Verified, and how

- The running Workbench imported the four WAVs ("Build successful" in console.log, 17:51). `wb_resources getInfo` shows
  the acp and the ptc registered under the GUIDs above. The metas were not rewritten.
- The script has balanced braces and parentheses. Every engine call was checked against this build's scripts (core and
  data paks): ParticleEffectEntity, ParticleEffectEntitySpawnParams, RandomGenerator, TraceParam/TraceMove,
  SCR_SoundManagerModule/SCR_AudioSourceConfiguration, System.IsConsoleApp and Math.RandomInt. No new method name
  clashes with the base destruction classes.
- Expected log errors: Workbench reloaded the dirt-wall prefabs right away, before the compile, and logged
  `Unknown keyword/data 'm_fCollapseWoodChance'` 15 times.

## Not verified

- The script is **not compiled**.
- The acp has not been opened in the Audio Editor or heard. The ptc has not been seen. Particle sizes, colour, the
  300 m range and the loudness all still need tuning in the engine.
- Not tried in play mode, in multiplayer, or on a dedicated server.
- Whether the up-trace finds the ceiling of every tunnel piece type depends on their colliders. Turn on
  `m_bCollapseFxLog` to see the count.

## What to do

1. Compile in the Script Editor and check `script.log`.
2. **Do not save any DirtWall_01 prefab before compiling.** Workbench loaded them without the new key and would drop it.
   After the compile, rebuild or reload those 15 prefabs (`wb_resources rebuild`, one file at a time) so the key is read.
3. Optional: open `Sounds/Tunnels/Collapse/GZ_Tunnel_Collapse.acp` in the Audio Editor and play `SOUND_GZ_TUNNEL_COLLAPSE`.
4. In play mode, place a timbered piece, set `m_bCollapseFxLog 1` on a Sup_Frame prefab (or instance), blow the support
   up with an explosive charge twice (crouch, then prone, then blocked), and listen and look: rumble, dirt blast, wood,
   and dirt trickling down the ceiling for about 12 s. Dig out: no effects. Remove the test entities afterwards.

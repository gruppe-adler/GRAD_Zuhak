# GRAD Zuhak: instructions for Claude

Arma Reforger (Enfusion) terrain addon. Scripts are in `Scripts/`, models and materials in `Assets/` and `Prefabs/`,
generators and design notes in `Docs/` (`Docs/blender/` holds the asset pipelines). Read the matching note in `Docs/`
before working on an existing system.

The asset and texture quality rules are mandatory and live in AGENTS.md:

@AGENTS.md

## Working together

- Commit or push only when asked. The team commits straight to `main`.
- When reverting or simplifying, keep every setting, switch and log that someone has used, or name each one and ask first.
- Say what is verified and how. Script not compiled, asset not seen in the engine, cause not confirmed: say so.
- When the person describes what they see, test that first.
- While working on 3D assets with a Blender session open, show progress there.

## Workbench

- **Check the log first** for anything that looks wrong on a new asset: search the newest
  `Documents\My Games\ArmaReforgerWorkbench\logs\logs_<start time>\console.log` for `Failed to load` and `Wrong GUID`.
  A material loaded before its `.edds` exists stays white or wrong until Workbench is restarted.
- **A running Workbench imports new files by itself.** Write textures and their metas first, wait for the `.edds`, then
  the `.emat`s and `.xob.meta`, and the FBX last.
- **Never stage files inside the addon.** Every resource file in the addon folder is indexed, and copies of metas take
  over the real GUIDs. Stage outside; give backups inside the addon a non-resource extension (`.fbx.bak`).
- Use `wb_resources` action `rebuild`, not `register`: `register` opens a modal dialog that blocks the net API. If calls
  time out or do nothing, look for an open dialog.
- `rebuild` returns before the build is done: check for the output file. A rewritten `.et` stays stale until rebuilt.
- `wb_reload` does not compile scripts. Ask for a compile in the Script Editor and confirm it in `script.log`.
- Do not leave test entities in the open world.

## Building assets

- Texture models with `MatPBRMulti`: tiling layers plus a generated RGB mask, not a baked colour atlas. Reuse
  `Prefabs/Rocks/Cliffs/_Layers` where it fits.
- Triangle budgets: argue from the Bohemia wiki ("Model Performance", "Level Of Detail"), not from other assets here.
  Keep LOD0 detail and rely on the LOD chain.
- Keep every material slot under 65,000 triangles at every LOD; the XOB counter wraps silently. Split into more slots.
- Export triangles only; concave n-gons break in Enfusion.
- Removing a material slot from an existing FBX makes Workbench show a modal dialog. Keep all slots in use.
- For enclosed geometry, cast rays from inside to find back faces and slivers. Blender renders hide both.
- NEVER model or bake loose rocks into an asset. Place the debris prefabs (`Prefabs/Rocks/Debris/Rock_Debris_*`) as
  children in its prefab where stones are needed.
- Give separate elements their own, slightly different surface; vary repeated elements so none looks copied.
- Open-topped or open-sided structures get no interior lighting (no probes, box volumes or portals).
- Add every new texture source to `THIRD_PARTY_TEXTURES.md` in the same change.

## Long jobs and tooling

- Run long Blender builds in the background, never behind a foreground sleep loop. Check for a running build before
  starting it again.
- Run headless Blender with `--factory-startup`. It exits 0 after a Python error unless `--python-exit-code` is given.
- Write multi-line patch scripts to a file instead of a shell heredoc.

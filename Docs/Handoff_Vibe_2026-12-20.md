# Handoff Vibe → Claude Code (2026-12-20, abends)

Für den fortlaufenden Kontext: `Docs/CaveModular_Handoff.md` (§13 Hook-System, gen2-Anhang) und `Docs/CaveKit_Wave2.md`. Dieser Handoff deckt den Stand von heute 22:00 Uhr ab.

## Konventionen / harte Regeln (unverändert)
- Niemals committen/pushen. Staging immer AUSSERHALB des Addon (`C:\Users\nomisum\AppData\Local\Temp\shashpul_scratch\`).
- FBX-Importe immer ZULETZT und nur bei laufendem/idlem Workbench (Workbench baut .xob beim FBX-Import).
- <65k Tris pro Material-Slot. Modellnamen `TT_Cave_Shell_<Name>`. Produktion: `TT_Cave_Shell.emat` (ambient 0, Anker nur unter Lampenlicht sichtbar).
- Blender/PowerShell-Läufe macht der User selbst; Log-Auswertung/QA übernimmt der Agent. WSL fehlt auf dem Rechner (PowerShell-Funktionen statt bash).

## Stand: gen2-Batch KOMPLETT INSTALLIERT
1. **Alle 10 Assets generiert** (gen-Phase verschlossen, Details in CaveModular_Handoff.md): lake→Hall_Lake, crack→Crack, faultslot→FaultSlot, cascade→Cascade, collapse→Collapse (gen5, Guard-Fix final validiert), switchback→Switchback, nuttyputty→NuttyPutty, breakdown→Breakdown, hole→Hole, breakthrough→Breakthrough. Regeln: `Docs/blender/caves/wave2/W2_engine.py` (Throat mirror in `_rim_candidates`), `W2_overrides.py` (Headroom-Guard misst ab lokalem Void-Boden via SDF-Scan).
2. **Rebuilds**: alle 10 in `shashpul_scratch\engine_test4\shell2\<Modell>\`, Logs `shell2_<Modell>.log` (EXIT 0). QA grün: Tris matchen gen-DONE, alle Slots <65k, Floor-Repair-Boxen wurden als "small separate bodies" gedroppt (nicht verschifft). Bekanntes Rauschen: open boundary edges 2–130, area_stretch_max 1000.0. Notiert für Engine-Pass: NuttyPutty-Collider `vertex_to_full_surface max 1.694` (ein Ausreißer-Vertex), Breakthrough-N-Mund 0.09 m (vermutlich Bank-Artefakt, Recipe-Öffnungen laufen nicht durch den Guard), Hole-N 1.58 m.
3. **Installation fertig**:
   - 9 neue `.xob.meta` + 9 `.fbx` + 9 `.et/.et.meta` (GUID-Präfix `SP_ET5_`) via `Docs/blender/caves/cave_et5_install.py`. **Fix in et5**: `xob_meta()` filtert jetzt 0-Tris-Slots (TT_Wood) aus den MaterialAssigns (sonst "Deleted materials"-Modal im Workbench). `slots_in_fbx` in `shell_build.json` enthält nämlich ALLE Slots inkl. 0-Tris.
   - Hall_Lake FBX-Replace: Rebuild-FBX aus `shell2\` direkt über `Assets\Tunnels\Cave\Modular\TT_Cave_Shell_Hall_Lake.fbx` kopiert. **Meta-Fix**: `TT_Cave_Shell_Hall_Lake.xob.meta` hat jetzt 5 MaterialAssigns (neu `TT_Ground_2`, GUID `{48FC89ED86AE2192}`), weil die Rebuild-FBX 6 Slots führt (TT_Earth, TT_Ground, TT_Earth_2, TT_Earth_3, TT_Ground_2 + TT_Wood 0-Tris).
   - **Hook-System installiert**: `TT_Cave_Wire_Hook.fbx/.xob.meta` + `Prefabs/Tunnels/TT/TT_Cave_Wire_Hook.et` (MeshObject-only). `GZ_CaveWire.c` hat HOOK-Const `{7D4153F679F98D44}Prefabs/Tunnels/TT/TT_Cave_Wire_Hook.et`, `MakeHookMeshes()` in beiden MakeRun-Pfaden, cfg `m_bHookMeshes` (Plugin-Checkbox + TakeSettings), `m_iHooksMade` + Summary-Log. **User muss GZ_CaveWire neu kompilieren.**
4. **Catalog-Export gefixt** (`Docs/blender/caves/cave_catalog_export.py`): Gen2-Räume ergänzt (`GEN2_ROOMS`-Liste, scannt `shell_ring\regen_<key>\*_shellgen.json`). Die 4 Recipe-Räume (faultslot, breakdown, hole, breakthrough) haben kein `footprint` und keine `outlet_index`/`azimuth_deg` in den openings → Fallback: Footprint aus Socket-Spannweite + Öffnungsbreite (pf+1) geschätzt (nur für den Overlap-Warn des Tools relevant), Azimut aus `rot_z_deg` der Socket-Empty. Läuft: „16 rooms, 30 link variants, 9 plugs; 35 have a prefab; sources missing: none". Katalog geschrieben nach `$profile\GZ_CaveCatalog.txt` + `Documents\Shashpul_cave_grid\engine_test1\`.

## ERLEDIGT (Claude Code, 2026-12-20 nachts): alte Caves entfernt
Statt `deprecated`-Ordner wurden die 27 alten Einstück-Prefabs samt exklusiv genutzter Assets (452 Dateien) aus dem
Addon verschoben (nach `shashpul_scratch\removed_old_caves\`) und 36 Instanzen aus `tunnel.layer` entfernt.
Namenskollision gab es nicht (neu = `TT_Cave_Shell_*`). Details, Restore, offene Prüfungen: `Docs/CaveOldRemoval_2026-12-20.md`.
Der Text unten ist der alte Stand vor dieser Arbeit.

## (alt) OFFENE AUFGABE: alte Caves deprecate
User-Wunsch: „alle alten caves (noch nicht die tunnel/rooms) in jeweils einen eigenen Ordner (deprecated) schieben und aus der Map entfernen."
- **Klärung steht noch aus, welche Prefabs genau gemeint sind.** Gefahr von Namenskollisionen: Die Einstück-Caves und die NEUEN Raum-Prefabs teilen sich Namensräume. Neu (nicht anfassen!): alle `TT_Cave_Shell_*`, `TT_Cave_Link_*`, `TT_Cave_Plug_*`, `TT_Cave_Wire_Hook`, und die neuen Raum-Prefabs `TT_Cave_{Hall_Lake,Pass_Crack,Pass_FaultSlot,Ledge_*,Grotto_NuttyPutty,Chamber_Breakdown}`, `TT_Brk_{Hole,Breakthrough}`, `TT_Bamiyan_*`.
- User-Entscheidung per Rückfrage war: „TT_Cave_* Einstück-Caves (Hall_Lake, Grotto_Sump, Chamber_Bubble, Pass_Crack, Brk_Hole usw.)" — d.h. die alten Einstück-Caves, NICHT `TT_C_*` (das sind die aktiven Crouch-Tunnel des Tunnel-Kits, `GZ_TunnelCatalog.c:411` nutzt sie), NICHT `TT_Room_*`, NICHT `TT_P_*`/`TT_Trans_*`.
- Achtung: `TT_Cave_Hall_Lake.et`/`TT_Cave_Grotto_NuttyPutty.et`/`TT_Cave_Ledge_Cascade.et` usw. sind platzierbare RAUM-Prefabs der NEUEN Generation (gen2 trägt dieselben Namen!). Die "alten" Einstück-Caves müssen also per Alter/Inhalt identifiziert werden, nicht per Namenspräfix. Kandidaten für "echt alt" (aus tunnel.layer): `TT_Cave_Hall_ThreeTier`, `TT_Cave_Hall_TwoLevel`, `TT_Cave_Jct_Island`, `TT_Cave_Jct_Tri`, `TT_Cave_Crawl_Rubble`, `TT_Cave_Grotto_Crawl`, `TT_Cave_Grotto_Sump`, `TT_Cave_Pass_Flooded`, `TT_Cave_Pass_GalleryCrawl`, `TT_Cave_Pass_Meander`, `TT_Cave_Pass_SqueezeC/P`, `TT_Cave_Room_CrawlSlab/Grotto/Pillars/SwimThrough`, `TT_Cave_Chamber_Cleft` ... → VOR dem Verschieben mit dem User prüfen, welche genau.
- Fakten für die Ausführung:
  - `worlds/gradzuhak.ent` ist 0 Bytes; alle Entities leben in `worlds/gradzuhak_Layers/*.layer` (Textformat). Cave-Entities: 24 TT_Cave_*-Referenzen in `tunnel.layer` (grep `Prefabs/Tunnels/TT/TT_Cave_`). Entity-Blöcke sind flache `GenericEntity : "{GUID}Prefabs/..." { coords/angles }`-Blöcke.
  - `.et.meta`/`.xob.meta` enthalten den Pfad im `Name`-Feld: beim Verschieben MUSS der Pfad im meta aktualisiert werden, sonst bricht die Resource-Bindung (oder im Workbench verschieben und Referenzen updaten lassen). `resourceDatabase.rdb` ggf. neu generieren lassen.
  - Scratch: `engine_test4\run_shells2.sh` hat einen Pfad-Bug (`shell_ring\<key>` statt `shell_ring\regen_<key>`) — bei Wiederverwendung fixen.
  - Backups der .layer VOR dem Edit nach `shashpul_scratch` (außerhalb des Addon!).
  - "jeweils einen eigenen Ordner (deprecated)": pro Prefab ein eigener Unterordner, z.B. `Prefabs/Tunnels/TT/deprecated/<Name>/`.

## Danach (Reihenfolge)
1. Engine-Judgment-Pass (User): 9 neue Räume + Travertine + Wires/Hooks. Keyhole einzeln testen (nicht via TT_CaveTest1), „Rebuild wires", Log `$profile\GZ_CaveWire.txt` auf `hook meshes N`. Erwartung: Sump-ähnliche Werte statt 87 Spans/34 Wall-Hooks. Prüfpunkte: Breakthrough-N-Mund 0.09 m, Hole-N 1.58 m, NuttyPutty-Collider-max 1.694.
2. Wall-Modus Kabel (Augenhöhe, Decke nur an Kreuzungen) für alle 28 Assets; optional Sump-Standalone-Wire (User unentschieden).
3. Nichts committen.

# Coal Mine Expansion MVP Pack — Bauform A (`Shashpul` / GRAD Zuhak)

Modular 9-piece Bauform-A Soviet underground coal-mine and blind-shaft (*Blindschacht*) expansion pack matching vanilla `{3EBE41903E204283}Prefabs/Structures/Industrial/CoalMineShaft_01/CoalMineShaft_USSR_01_10m.et`, matching vanilla `{7DCCE188C2DF5777}Prefabs/Structures/Infrastructure/Railways/RailwayTrackRuin_01/RailwayTrackRuin_01_5m.et` rail gauge, and integrating natively with `Shashpul`'s `TT_` underground tunnel system (`GZ_TunnelSnapTool` / `GZ_TunnelCatalog`).

All materials use **per-piece multi-layer weathered `MatPBRMulti` shaders** driven by Cycles-baked UV2 cavity/AO (`*_MCR.tif`) and 3-channel weathering masks (`*_GLOBAL_MASK.tif` for damp/rust, coal dust, and vertical seepage streaks) blending recycled vanilla 1K–2K photo-scanned `.edds` layers at `>= 1024 px/m` UV0 density, paired with `ProbeHouse_Base` (`-16`) + `UndergroundStructure 1` + `GZ_TunnelExposureComponent` (`m_bKeepRendered 1`, `m_bExposureControl 0`).

---

## 1. Included Pieces & Prefabs (9-Piece Bauform-A Kit)

### Underground `TT_` Entrance Prefabs (`Prefabs/Tunnels/TT/`)
1. **`TT_Entry_CoalMine_ShaftBottom.et`** (`CoalMine_ShaftBottom_01.fbx`) — Pit-bottom cavern (`11.65 m × 14.25 m × 10.95 m`, extending to `Y = +8.000 m` vertical seam) with flooded sump (`Y = -2.25 m`) & safety grate, parked right-bay buffer stop, suspended counterweight, 16-step staircase to the east dewatering-pump & switchgear mezzanine (`Y = +3.10 m`), South coal-mine drift portal, **2 `TT_` sockets** (West `"1"` & North `"2"`), and **2 climbable ladder lifts**.
2. **`TT_Entry_CoalMine_ShaftMidLanding.et`** (`CoalMine_ShaftMidLanding_01.fbx`) — Pass-through intermediate shaft station (`8.000 m` vertical span `Y = -4.000 .. +4.000 m`) with intermediate landing at `Y = +0.153 m`, South coal-mine drift portal, twin-door switchgear cabinet, **1 West `TT_` socket (`"1"`)**, and **2 climbable ladder lifts**.
3. **`TT_Entry_CoalMine_Adapter.et`** (`CoalMine_Adapter_TT.fbx`) — `6.0 m` standalone transition piece: vanilla mine arch + double narrow-gauge tracks ending at oak/steel buffer stops -> concrete-block bulkhead with timber/steel doorway -> floor ramp (`0.153 m -> 0.000 m`) -> **1 `TT_` socket (`"1"`)**.

### Shaft, Cage & Drift Expansion Prefabs (`Prefabs/Structures/Industrial/CoalMineShaft_01/`)
4. **`CoalMineShaft_USSR_01_BlindShaftTop.et`** (`CoalMine_BlindShaftTop_01.fbx`) — Top hoist machine room (`4.000 m` lower neck `Y = -4.000 .. 0.000 m` + vaulted upper headframe `Y = 0.000 .. +6.30 m`) featuring twin grooved sheave wheels (`R = 0.72 m`), helical Koepe/drum winch + brake wheel + operator control stand in the east winch alcove, South coal-mine haulage exit, and **1 climbable ladder lift**.
5. **`CoalMineShaft_USSR_01_ShaftTube_4m.et`** (`CoalMine_ShaftTube_4m.fbx`) — Stackable `4.000 m` concrete shaft lining ring (`Y = -4.000 .. 0.000 m`) with steel guide buntons, T-section cage guide rails, pipework, overlap collars, and **1 climbable ladder lift**.
6. **`Mine_Cage_01.et`** (`Mine_Cage_01.fbx`) — Standalone movable/scriptable steel mine cage (`GenericEntity` with `MeshObject` + `RigidBody` + `RplComponent`), X-braced safety sides, interior narrow-gauge rail bed, slipper guide shoes, and top cable clevis.
7. **`CoalMineShaft_USSR_01_curve30.et`** (`CoalMine_Curve30_01.fbx`) — `30°` right curved drift (`R = 20.0 m`, `~10.47 m` arc) with H-beam arches, corrugated lagging, slotted drainage curbs, cable trays, air duct, and continuous double tracks.
8. **`CoalMineShaft_USSR_01_switch.et`** (`CoalMine_TrackSwitch_01.fbx`) — `10.0 m` (`-5 .. +5 m`) straight drift with double-track S-crossover, forged switch blades, frog/guard plates, full-width switch timbers, and weighted tripod throw stand.
9. **`CoalMineShaft_USSR_01_airlock.et`** (`CoalMine_Airlock_01.fbx`) — `10.0 m` (`-5 .. +5 m`) straight drift with twin masonry ventilation bulkheads, open riveted double steel blast doors, piercing ventilation duct, and recessed bypass alcove.

---

## 2. Exact `4.000 m` Vertical Stacking & `Mine_Cage_01` Coordinates (Enfusion World)

Every vertical shaft module aligns on exact `4.000 m` Enfusion `Y` increments at shared shaft `(X, Z)`:

| Piece | Example World `Y` Origin | Vertical Coverage (`Y`) | Role |
|---|---|---|---|
| `TT_Entry_CoalMine_ShaftBottom.et` | `0.000` | `-2.950 .. +8.000` | Bottom cavern (`floor Y = +0.153`) |
| `CoalMineShaft_USSR_01_ShaftTube_4m.et` | `8.000` | `+8.000 .. +12.000` | 4 m shaft spacer ring (`Y = 0 .. +4`) |
| `TT_Entry_CoalMine_ShaftMidLanding.et` | `16.000` | `+12.000 .. +20.000` | Mid landing (`floor Y = +16.153`) |
| `CoalMineShaft_USSR_01_ShaftTube_4m.et` | `20.000` | `+20.000 .. +24.000` | 4 m shaft spacer ring (`Y = 0 .. +4`) |
| `CoalMineShaft_USSR_01_BlindShaftTop.et` | `28.000` | `+24.000 .. +34.300` | Top landing & hoist room (`floor Y = +28.153`) |
| **`Mine_Cage_01.et`** (scriptable Y stops) | `0.000` / `16.000` / `28.000` | At **`(X = -0.950, Z = 5.400)`** | Aligns flush with landing apron rails |

---

## 3. Track Parity, `TT_` Sockets & Climbable Ladders

- **Vanilla Track & Arch Parity:**
  - Ballast floor: `Y = 0.153 m`
  - Double narrow-gauge track centers: **`X = ±0.735 m`**
  - Gauge (rail center-to-center): **`0.735 m`**, rail head width **`0.065 m`**, rail top **`Y = 0.216 m`** (verified against `CoalMineShaft_01_10m.xob` and `RailwayTrackRuin_01_5m.xob`).
  - South drift entry on `ShaftBottom`, `ShaftMidLanding`, and `BlindShaftTop`: local `(0, 0, -5.000)`. `TT_Entry_CoalMine_Adapter` entry: `(0, 0, 0)`. `Curve30` exit: `(2.6795, 0, 10.0000)` rotated `±30°`.
- **Climbable Emergency Ladderway:**
  - Child entities of vanilla `{F21F12BF163D66F7}Prefabs/Structures/BuildingParts/Ladders/Ladder_CoalSilo_01/Ladder_CoalSilo_01_358.et` are mounted on every `4.0 m` ladderway lift (`X = -2.95, Z = 6.74, angles 0 180 0`) across `ShaftBottom`, `ShaftTube_4m`, `ShaftMidLanding`, and `BlindShaftTop`.
- **`TT_` Sockets (`1.60 × 2.20 m` standing ring, bone `Y = 1.000 m`):**
  - `TT_Entry_CoalMine_ShaftBottom.et`: `"1"` at `(-6.55, 1.00, 1.50)` (`-X`), `"2"` at `(0.00, 1.00, 11.20)` (`+Z`)
  - `TT_Entry_CoalMine_ShaftMidLanding.et`: `"1"` at `(-6.55, 1.00, 1.50)` (`-X`)
  - `TT_Entry_CoalMine_Adapter.et`: `"1"` at `(0.00, 1.00, 6.00)` (`+Z`)

---

## 4. Per-Piece `MatPBRMulti` + UV2 Weathering (`Assets/Structures/Industrial/CoalMineShaft_01/Data/`)

- **UV Set 1 (`UVMap`):** True metric UVs (`>= 1024 px/m` for 1024/2048 vanilla `.edds` layers; wood grained along each piece's axis).
- **UV Set 2 (`UVMap_Global`):** 1024×1024 Cycles-baked `<Piece>_MCR.tif` (`AO >= 0.35`, `TextureColorMap.conf`) + `<Piece>_GLOBAL_MASK.tif` (`R = damp/rust`, `G = coal dust`, `B = vertical seepage streaks`, `TextureMask.conf`).
- **46 per-piece `MatPBRMulti` `.emat`s** blend vanilla `_SharedData`, `Surfaces`, `DetailMask`, and `Granite` layers, plus shared `CM_SumpWater.emat` (`MatPBRBasic`) and existing `TT_Earth.emat`.

---

## 5. Workbench Registration & Rebuild Workflow

1. **In Arma Reforger Workbench:** Press **`Ctrl+Shift+R`** (or right-click `Assets/Structures/Industrial/CoalMineShaft_01/`) so Workbench builds:
   - the 18 UV2 `.tif` -> `.edds` (`_MCR` & `_GLOBAL_MASK`), and
   - the 9 `.fbx` -> `.xob` binaries + 47 `.emat` material bindings.
2. **In World Editor → Tunnel Generator (`GZ_TunnelSnapTool`):** Click **Rebuild catalog** so `TT_Entry_CoalMine_ShaftBottom`, `TT_Entry_CoalMine_ShaftMidLanding`, and `TT_Entry_CoalMine_Adapter` register their sockets cleanly.
3. **Full Blender Rebuild + Preview + Install Commands:**
   ```powershell
   & "C:\Program Files\Blender Foundation\Blender 4.5\blender.exe" --factory-startup -b --python Docs/blender/coalmine/coalmine_build.py
   & "C:\Program Files\Blender Foundation\Blender 4.5\blender.exe" --factory-startup -b --python Docs/blender/coalmine/coalmine_preview.py
   & "C:\Program Files\Blender Foundation\Blender 4.5\4.5\python\bin\python.exe" Docs/blender/coalmine/coalmine_install.py
   ```

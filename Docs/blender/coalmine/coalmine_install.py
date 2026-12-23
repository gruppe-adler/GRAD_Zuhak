"""Install 9-piece Bauform-A Coal Mine Expansion MVP Pack into Shashpul.

Installs:
  - Baked UV2 _MCR.tif & _GLOBAL_MASK.tif (18 textures) + .edds.meta
  - Per-piece multi-layer MatPBRMulti .emat & .emat.meta + shared CM_SumpWater.emat
  - 9 .fbx meshes + .xob.meta (MaterialAssigns + SurfaceProperties)
  - 9 .et prefabs + .et.meta (with TT_ entrance exposure/probes & climbable ladders)

Run after coalmine_build.py:
  "C:/Program Files/Blender Foundation/Blender 4.5/4.5/python/bin/python.exe" Docs/blender/coalmine/coalmine_install.py
"""
import hashlib
import json
import os
import re
import shutil

ADDON = r"C:\Users\nomisum\Documents\My Games\ArmaReforgerWorkbench\addons\Shashpul"
HERE = os.path.dirname(os.path.abspath(__file__))
STAGING = os.path.join(HERE, "staging")
TEX_STAGING = os.path.join(STAGING, "textures")
MANIFEST_PATH = os.path.join(STAGING, "coalmine_manifest.json")

ASSETS_REL = "Assets/Structures/Industrial/CoalMineShaft_01"
DATA_REL = f"{ASSETS_REL}/Data"
ASSETS_DIR = os.path.join(ADDON, *ASSETS_REL.split("/"))
DATA_DIR = os.path.join(ADDON, *DATA_REL.split("/"))
PREFAB_MINE_DIR = os.path.join(ADDON, "Prefabs", "Structures", "Industrial", "CoalMineShaft_01")
PREFAB_TT_DIR = os.path.join(ADDON, "Prefabs", "Tunnels", "Entries")  # prefab rename 2026-12-20
TT_EARTH_META = os.path.join(ADDON, "Assets", "Tunnels", "TT", "Data", "TT_Earth.emat.meta")

LADDER_PREFAB = "{F21F12BF163D66F7}Prefabs/Structures/BuildingParts/Ladders/Ladder_CoalSilo_01/Ladder_CoalSilo_01_358.et"
PROBE_HOUSE_ET = "{565470F7BA530E0D}Prefabs/Structures/Core/ProbeHouse_Base.et"
PROBE_VOL_ET = "{CD5BB05FBEEBAE01}Prefabs/Structures/Core/ProbeVolume_Base.et"
SND_SHAFT = "{2D22FFF694E4914F}Sounds/Structures/Industrial/CoalMineShaft_01/Structures_CoalMineShaft_01.acp"
SND_WATER = "{D3F695C98C85D1B1}Sounds/Structures/Industrial/CoalMineShaft_01/Structures_CoalMineShaft_01_WaterDrop.acp"

# Verified vanilla Bohemia prop prefabs (extracted from data*.pak)
LAMP_MINE = "{FAE17A12E0729D56}Prefabs/Structures/BuildingParts/Lights/LampIndustrial_01_on_mine.et"
ELEC_CAB1 = "{A99A323CB706AF22}Prefabs/Structures/BuildingParts/Eletrical/ElectricCabinetInterior_01.et"
ELEC_CAB2 = "{D6EA45FE51108ADC}Prefabs/Structures/BuildingParts/Eletrical/ElectricCabinetInterior_02.et"
SIGN_ELEC = "{00E174830EAAA1A1}Prefabs/Props/Signs/Industrial/SignIndustrial_30x20_1_Electricity.et"
SIGN_WARN = "{1B9105B9ADB513CB}Prefabs/Props/Signs/Industrial/SignIndustrial_USSR_02_warnings_entryforbidden.et"
SIGN_NOCLIMB = "{B34C1D2BE84A8001}Prefabs/Props/Signs/Industrial/SignIndustrial_50x70_1_NoClimbing.et"
GAS_TANK = "{47E258BBC8968F11}Prefabs/Props/Industrial/GasTank_01_rusty.et"
BARREL_RUST = "{DF3EF41CE4D441DE}Prefabs/Props/Industrial/BarrelMetal_01_rust.et"
PICK_PILE = "{C1686BEC82BCE823}Prefabs/Props/Industrial/Mine/MiningPick_01/MiningPick_01_Pile.et"
LANTERN = "{53B76331BB3E6024}Prefabs/Props/Industrial/Mine/MiningLantern_01/MiningLantern_01.et"
WATER_DRIP = "{F783C1D09963E530}Prefabs/Particles/Water/Water_Drip_Small.et"
DUST_MOTES = "{7208B70C20155076}Prefabs/Particles/Dust/Dust_Motes_Short.et"

GAMEMATS = {
    "CM_Concrete": "{1A05231C3FD1627A}Common/Materials/Game/concrete.gamemat",
    "CM_ConcreteBlock": "{1A05231C3FD1627A}Common/Materials/Game/concrete.gamemat",
    "CM_MetalRust": "{CE9253778DD8FBDE}Common/Materials/Game/metal.gamemat",
    "CM_MetalRail": "{CE9253778DD8FBDE}Common/Materials/Game/metal.gamemat",
    "CM_Wood": "{EA270CE454C419FD}Common/Materials/Game/wood.gamemat",
    "CM_GroundCoal": "{C3691F2D8FE0234F}Common/Materials/Game/dirt.gamemat",
    "CM_Rock": "{D745FD8FC67DB26A}Common/Materials/Game/stone.gamemat",
    "CM_SumpWater": "{C3691F2D8FE0234F}Common/Materials/Game/dirt.gamemat",
    "TT_Earth": "{C3691F2D8FE0234F}Common/Materials/Game/dirt.gamemat",
}

# Verified vanilla .edds GUIDs from Arma Reforger data*.pak
V = {
    "CONC_WOOD_BCR": "{A2A79511EE59A8AD}Assets/_SharedData/Concrete/ST_Concrete_Wood_01_BCR.edds",
    "CONC_WOOD_NMO": "{9A7F2E83372EFA33}Assets/_SharedData/Concrete/ST_Concrete_Wood_01_NMO.edds",
    "CONC_BLK_BCR": "{F2B5D16765F3C932}Assets/_SharedData/Concrete/ST_Concrete_Blocks_02_BCR.edds",
    "CONC_BLK_NMO": "{F49963674458DCBB}Assets/_SharedData/Concrete/ST_concrete_blocks_bare_NMO.edds",
    "CONC_WALL_BCR": "{42FB832888DDAAFB}Assets/_SharedData/Concrete/ST_Concrete_Wall_01_BCR.edds",
    "CONC_BARE_BCR": "{1624A684A875CD76}Assets/_SharedData/Concrete/ST_Concrete_Bare_01_BCR.edds",
    "METAL_RUST_BCR": "{C5EEAF752073C75C}Assets/_SharedData/Metal/ST_Metal_Rust_Coarse01_1m_BCR.edds",
    "METAL_RUST_NMO": "{FD3614E7F90495C2}Assets/_SharedData/Metal/ST_Metal_Rust_Coarse01_1m_NMO.edds",
    "METAL_RROUGH_BCR": "{8CE83192FC9A6EBD}Assets/_SharedData/Metal/ST_Metal_Rust_Rough01_1m_BCR.edds",
    "METAL_RROUGH_NMO": "{B4308A0025ED3C23}Assets/_SharedData/Metal/ST_Metal_Rust_Rough01_1m_NMO.edds",
    "METAL_WORN_BCR": "{884C38B4DD0DD84A}Assets/_SharedData/Metal/ST_Metal_Worn_01_BCR.edds",
    "METAL_BARE_NMO": "{0470164F98BC8DD2}Assets/_SharedData/Metal/ST_MetalBare_01_NMO.edds",
    "METAL_PEEL_BCR": "{EE0847E3FCCEFBDA}Assets/_SharedData/Metal/ST_Metal_Peel_01_BCR.edds",
    "METAL_PEEL_NMO": "{D6D0FC7125B9A944}Assets/_SharedData/Metal/ST_Metal_Peel_01_NMO.edds",
    "WOOD_BCR": "{12F7DB7333E60620}Assets/_SharedData/Wood/ST_WoodPlain_Rough_01_BCR.edds",
    "WOOD_NMO": "{6E8CE1807D694599}Assets/_SharedData/Wood/ST_WoodPlain_Rough_01_NMO.edds",
    "COAL_BCR": "{44316D34D8321BC8}Terrains/Common/Surfaces/Data/Debris_Coal_02_BCR.edds",
    "COAL_NHO": "{63062670DB745DDF}Terrains/Common/Surfaces/Data/Debris_Coal_02_NHO.edds",
    "ROCK_BCR": "{A63E46947BDE99D5}Terrains/Common/Surfaces/Data/Debris_Rock_01_BCR.edds",
    "ROCK_NHO": "{81090DD07898DFC2}Terrains/Common/Surfaces/Data/Debris_Rock_01_NHO.edds",
    "MUD_BCR": "{AE37874A11911124}Assets/_SharedData/Dirt/ST_Mud_01_BCR.edds",
    "MUD_NMO": "{96EF3CD8C8E643BA}Assets/_SharedData/Dirt/ST_Mud_01_NMO.edds",
    "GRAN_BCR": "{C1B825901DFF5ACA}Assets/Rocks/Granite/Data/Granite_08_BCR.edds",
    "GRAN_NMO": "{F9609E02C4880854}Assets/Rocks/Granite/Data/Granite_08_NMO.edds",
    "MSK_DIRT": "{490DFFF4475F7EC7}Assets/_SharedData/DetailMask/ST_Dirt_09_Mask1.edds",
    "MSK_LEAKS": "{68CF530039E6EFAD}Assets/_SharedData/DetailMask/ST_Leaks_02_Mask1.edds",
    "MSK_PEEL": "{A3B4218CCE57A275}Assets/_SharedData/DetailMask/ST_Paint_peeling_03_Mask1.edds",
    "MSK_SCRATCH": "{AF3EED70E19D46AB}Assets/_SharedData/DetailMask/ST_Scratches_02_MASK1.edds",
    "MSK_NOISE": "{AB46D26F5C81B5A4}Assets/_SharedData/DetailMask/ST_Noise_01_Mask1.edds",
    "MSK_CONC": "{CBD042945A4747A5}Assets/_SharedData/DetailMask/ST_Concrete_03_Mask1.edds",
}

MULTI_RECIPES = {
    "CM_Concrete": {
        "surf": GAMEMATS["CM_Concrete"],
        "layers": [
            {"color": "0.58 0.56 0.53 1", "bcr": V["CONC_WOOD_BCR"], "nmo": V["CONC_WOOD_NMO"], "metal": 0, "rough": 1.0, "uv": (0.85, 0.85)},
            {"color": "0.38 0.33 0.27 1", "bcr": V["MUD_BCR"], "nmo": V["MUD_NMO"], "mask": V["MSK_DIRT"], "sharp": 1.1, "off": 0.22, "det": 1.25, "metal": 0, "rough": 0.72, "uv": (1.4, 1.4)},
            {"color": "0.22 0.22 0.22 1", "bcr": V["COAL_BCR"], "nmo": V["COAL_NHO"], "mask": V["MSK_NOISE"], "sharp": 1.2, "off": 0.25, "det": 1.2, "metal": 0, "rough": 1.15, "uv": (1.8, 1.8)},
            {"color": "0.46 0.44 0.41 1", "bcr": V["CONC_BARE_BCR"], "nmo": V["CONC_WOOD_NMO"], "mask": V["MSK_LEAKS"], "sharp": 1.35, "off": 0.28, "det": 1.3, "metal": 0, "rough": 0.85, "uv": (1.1, 1.1)},
        ],
    },
    "CM_ConcreteBlock": {
        "surf": GAMEMATS["CM_ConcreteBlock"],
        "layers": [
            {"color": "0.66 0.62 0.56 1", "bcr": V["CONC_BLK_BCR"], "nmo": V["CONC_BLK_NMO"], "metal": 0, "rough": 1.0},
            {"color": "0.40 0.36 0.30 1", "bcr": V["MUD_BCR"], "nmo": V["MUD_NMO"], "mask": V["MSK_DIRT"], "sharp": 1.05, "off": 0.22, "det": 1.25, "metal": 0, "rough": 0.78},
            {"color": "0.24 0.24 0.24 1", "bcr": V["COAL_BCR"], "nmo": V["COAL_NHO"], "mask": V["MSK_CONC"], "sharp": 1.15, "off": 0.24, "det": 1.15, "metal": 0, "rough": 1.1},
            {"color": "0.48 0.45 0.41 1", "bcr": V["CONC_WALL_BCR"], "nmo": V["CONC_BLK_NMO"], "mask": V["MSK_LEAKS"], "sharp": 1.3, "off": 0.26, "det": 1.2, "metal": 0, "rough": 0.9},
        ],
    },
    "CM_MetalRust": {
        "surf": GAMEMATS["CM_MetalRust"],
        "layers": [
            {"color": "0.50 0.44 0.39 1", "bcr": V["METAL_RUST_BCR"], "nmo": V["METAL_RUST_NMO"], "metal": 0.78, "rough": 0.88},
            {"color": "0.42 0.33 0.26 1", "bcr": V["METAL_RROUGH_BCR"], "nmo": V["METAL_RROUGH_NMO"], "mask": V["MSK_SCRATCH"], "sharp": 1.15, "off": 0.18, "det": 1.3, "metal": 0.35, "rough": 1.0},
            {"color": "0.16 0.16 0.16 1", "bcr": V["COAL_BCR"], "nmo": V["COAL_NHO"], "mask": V["MSK_DIRT"], "sharp": 1.0, "off": 0.25, "det": 1.1, "metal": 0, "rough": 1.2},
            {"color": "0.24 0.19 0.15 1", "bcr": V["MUD_BCR"], "nmo": V["MUD_NMO"], "mask": V["MSK_LEAKS"], "sharp": 1.1, "off": 0.24, "det": 1.15, "metal": 0.15, "rough": 0.75},
        ],
    },
    "CM_MetalRail": {
        "surf": GAMEMATS["CM_MetalRail"],
        "layers": [
            {"color": "0.44 0.43 0.42 1", "bcr": V["METAL_WORN_BCR"], "nmo": V["METAL_BARE_NMO"], "metal": 0.95, "rough": 0.48},
            {"color": "0.42 0.33 0.26 1", "bcr": V["METAL_RUST_BCR"], "nmo": V["METAL_RUST_NMO"], "mask": V["MSK_SCRATCH"], "sharp": 1.2, "off": 0.22, "det": 1.25, "metal": 0.45, "rough": 0.92},
            {"color": "0.16 0.16 0.16 1", "bcr": V["COAL_BCR"], "nmo": V["COAL_NHO"], "mask": V["MSK_DIRT"], "sharp": 1.1, "off": 0.28, "det": 1.1, "metal": 0, "rough": 1.2},
        ],
    },
    "CM_Wood": {
        "surf": GAMEMATS["CM_Wood"],
        "layers": [
            {"color": "0.38 0.29 0.21 1", "bcr": V["WOOD_BCR"], "nmo": V["WOOD_NMO"], "metal": 0, "rough": 1.0},
            {"color": "0.24 0.19 0.15 1", "bcr": V["MUD_BCR"], "nmo": V["MUD_NMO"], "mask": V["MSK_DIRT"], "sharp": 1.0, "off": 0.22, "det": 1.2, "metal": 0, "rough": 0.85},
            {"color": "0.16 0.16 0.16 1", "bcr": V["COAL_BCR"], "nmo": V["COAL_NHO"], "mask": V["MSK_NOISE"], "sharp": 1.1, "off": 0.26, "det": 1.1, "metal": 0, "rough": 1.15},
        ],
    },
    "CM_GroundCoal": {
        "surf": GAMEMATS["CM_GroundCoal"],
        "layers": [
            {"color": "0.46 0.45 0.44 1", "bcr": V["COAL_BCR"], "nmo": V["COAL_NHO"], "metal": 0, "rough": 0.95, "uv": (1.35, 1.35)},
            {"color": "0.24 0.21 0.18 1", "bcr": V["MUD_BCR"], "nmo": V["MUD_NMO"], "mask": V["MSK_DIRT"], "sharp": 1.0, "off": 0.22, "det": 1.25, "metal": 0, "rough": 0.65, "uv": (1.6, 1.6)},
            {"color": "0.28 0.27 0.26 1", "bcr": V["ROCK_BCR"], "nmo": V["ROCK_NHO"], "mask": V["MSK_NOISE"], "sharp": 1.05, "off": 0.32, "det": 1.25, "metal": 0, "rough": 1.05, "uv": (1.8, 1.8)},
        ],
    },
    "CM_Rock": {
        "surf": GAMEMATS["CM_Rock"],
        "layers": [
            {"color": "0.48 0.48 0.48 1", "bcr": V["GRAN_BCR"], "nmo": V["GRAN_NMO"], "metal": 0, "rough": 1.0},
            {"color": "0.34 0.30 0.25 1", "bcr": V["MUD_BCR"], "nmo": V["MUD_NMO"], "mask": V["MSK_LEAKS"], "sharp": 1.1, "off": 0.22, "det": 1.25, "metal": 0, "rough": 0.75},
            {"color": "0.22 0.22 0.22 1", "bcr": V["COAL_BCR"], "nmo": V["COAL_NHO"], "mask": V["MSK_DIRT"], "sharp": 1.15, "off": 0.26, "det": 1.15, "metal": 0, "rough": 1.15},
        ],
    },
}

SUMPWATER_EMAT = f"""MatPBRBasic {{
 Color 0.03 0.035 0.03 1
 ReceiveShadow 1
 RoughnessScale 0.18
 MetalnessScale 0
 SurfaceProperties "{GAMEMATS['CM_SumpWater']}"
 BCRMap "{V['MUD_BCR']}"
 NormalPower 0.6
 NMOMap "{V['MUD_NMO']}"
}}
"""

TEX_COLOR_META_TMPL = """MetaFileClass {{
 Name "{{{guid}}}{res_path}"
 Configurations {{
  TIFFResourceClass PC : "{{EAB5DE3219F9CBA8}}Configs/System/ResourceTypes/PC/TextureColorMap.conf" {{
  }}
  TIFFResourceClass XBOX_ONE : "{{91D862F89991BFBE}}Configs/System/ResourceTypes/XBOX_ONE/TextureColorMap.conf" {{
  }}
  TIFFResourceClass XBOX_SERIES : "{{5FEAED1642ECE679}}Configs/System/ResourceTypes/XBOX_SERIES/TextureColorMap.conf" {{
  }}
  TIFFResourceClass PS4 : "{{12273E1A0928F0C4}}Configs/System/ResourceTypes/PS4/TextureColorMap.conf" {{
  }}
  TIFFResourceClass PS5 : "{{531A0D167B1ABD97}}Configs/System/ResourceTypes/PS5/TextureColorMap.conf" {{
  }}
  TIFFResourceClass HEADLESS : "{{BEAF5CD0C438676E}}Configs/System/ResourceTypes/HEADLESS/TextureColorMap.conf" {{
  }}
  TIFFResourceClass Xbox : PC {{
  }}
 }}
}}
"""

TEX_MASK_META_TMPL = """MetaFileClass {{
 Name "{{{guid}}}{res_path}"
 Configurations {{
  TIFFResourceClass PC : "{{2231C67ACC4BB0AC}}Configs/System/ResourceTypes/PC/TextureMask.conf" {{
  }}
  TIFFResourceClass XBOX_ONE : "{{3B78A666261DD8B4}}Configs/System/ResourceTypes/XBOX_ONE/TextureMask.conf" {{
  }}
  TIFFResourceClass XBOX_SERIES : "{{9A79E1F659B378E7}}Configs/System/ResourceTypes/XBOX_SERIES/TextureMask.conf" {{
  }}
  TIFFResourceClass PS4 : "{{5CB64ED6EEBDE368}}Configs/System/ResourceTypes/PS4/TextureMask.conf" {{
  }}
  TIFFResourceClass PS5 : "{{64796311C22F7B3C}}Configs/System/ResourceTypes/PS5/TextureMask.conf" {{
  }}
  TIFFResourceClass HEADLESS : "{{0B025DFAF55852CD}}Configs/System/ResourceTypes/HEADLESS/TextureMask.conf" {{
  }}
  TIFFResourceClass Xbox : PC {{
  }}
 }}
}}
"""

EMAT_META_TMPL = """MetaFileClass {{
 Name "{{{guid}}}{res_path}"
 Configurations {{
  EMATResourceClass PC {{
  }}
  EMATResourceClass XBOX_ONE : PC {{
  }}
  EMATResourceClass XBOX_SERIES : PC {{
  }}
  EMATResourceClass PS4 : PC {{
  }}
  EMATResourceClass PS5 : PC {{
  }}
  EMATResourceClass HEADLESS : PC {{
  }}
  EMATResourceClass Xbox : PC {{
  }}
 }}
}}
"""

PREFAB_META_TMPL = """MetaFileClass {{
 Name "{{{guid}}}{res_path}"
 Configurations {{
  EntityTemplateResourceClass PC {{
  }}
  EntityTemplateResourceClass XBOX_ONE : PC {{
  }}
  EntityTemplateResourceClass XBOX_SERIES : PC {{
  }}
  EntityTemplateResourceClass PS4 : PC {{
  }}
  EntityTemplateResourceClass PS5 : PC {{
  }}
  EntityTemplateResourceClass HEADLESS : PC {{
  }}
  EntityTemplateResourceClass Xbox : PC {{
  }}
 }}
}}
"""

# (model_name, prefab_dir, prefab_filename, kind, probe_center, probe_size, sound_block, ladder_coords, props)
# Note coords = Enfusion (X, Y_up, Z_fwd) matching Blender (X, Z_up, Y_fwd)
PREFAB_SPECS = [
    (
        "CoalMine_ShaftBottom_01",
        PREFAB_TT_DIR,
        "Entry_CoalMine_ShaftBottom.et",
        "entrance",
        "0 3.6 3.0",
        "12.5 11.5 16.5",
        True,
        ["-2.95 4.153 6.74", "-2.95 8.153 6.74"],
        [
            ("GenericEntity", ELEC_CAB1, "4.72 3.10 5.30", "0 -90 0"),
            ("GenericEntity", ELEC_CAB2, "4.72 3.10 6.80", "0 -90 0"),
            ("GenericEntity", SIGN_ELEC, "4.68 4.45 5.30", "0 -90 0"),
            ("GenericEntity", SIGN_NOCLIMB, "-2.10 1.85 3.70", "0 180 0"),
            ("GenericEntity", GAS_TANK, "3.20 0.153 0.20", "0 25 0"),
            ("GenericEntity", BARREL_RUST, "-4.35 0.153 -2.70", "0 15 0"),
            ("GenericEntity", PICK_PILE, "-3.85 0.153 -1.55", "0 -35 0"),
            ("GenericEntity", LANTERN, "-3.10 0.65 -1.10", "0 0 0"),
            ("GameEntity", LAMP_MINE, "0.0 7.10 1.40", "0 0 0"),
            ("GameEntity", LAMP_MINE, "-5.05 2.40 2.85", "0 90 0"),
            ("GameEntity", LAMP_MINE, "4.65 4.90 5.50", "0 -90 0"),
            ("ParticleEffectEntity", WATER_DRIP, "-0.80 6.50 5.20", "0 0 0"),
            ("ParticleEffectEntity", DUST_MOTES, "0.0 2.40 0.60", "0 0 0"),
        ],
    ),
    (
        "CoalMine_ShaftMidLanding_01",
        PREFAB_TT_DIR,
        "Entry_CoalMine_ShaftMidLanding.et",
        "entrance",
        "-0.5 1.8 1.5",
        "11.5 9.0 13.5",
        True,
        ["-2.95 0.153 6.74", "-2.95 4.153 6.74"],
        [
            ("GenericEntity", ELEC_CAB1, "3.36 0.153 2.45", "0 -90 0"),
            ("GenericEntity", ELEC_CAB2, "3.36 0.153 3.75", "0 -90 0"),
            ("GenericEntity", SIGN_ELEC, "3.32 1.50 2.45", "0 -90 0"),
            ("GenericEntity", SIGN_NOCLIMB, "-2.10 1.85 3.70", "0 180 0"),
            ("GenericEntity", BARREL_RUST, "2.85 0.153 -2.85", "0 40 0"),
            ("GameEntity", LAMP_MINE, "3.30 2.30 0.80", "0 -90 0"),
            ("GameEntity", LAMP_MINE, "-5.05 2.30 2.95", "0 90 0"),
            ("ParticleEffectEntity", WATER_DRIP, "-0.80 3.60 5.20", "0 0 0"),
        ],
    ),
    (
        "CoalMine_Adapter_TT",
        PREFAB_TT_DIR,
        "Entry_CoalMine_Adapter.et",
        "entrance",
        "0 1.6 3.0",
        "6.8 4.2 6.8",
        False,
        [],
        [
            ("GenericEntity", SIGN_WARN, "-1.45 1.85 2.34", "0 180 0"),
            ("GenericEntity", PICK_PILE, "1.85 0.153 1.45", "0 20 0"),
            ("GameEntity", LAMP_MINE, "-2.15 2.20 1.15", "0 90 0"),
            ("ParticleEffectEntity", DUST_MOTES, "0.0 1.60 2.00", "0 0 0"),
        ],
    ),
    (
        "CoalMine_BlindShaftTop_01",
        PREFAB_MINE_DIR,
        "CoalMineShaft_USSR_01_BlindShaftTop.et",
        "building",
        "0.8 2.4 2.5",
        "14.5 10.5 13.0",
        True,
        ["-2.95 0.153 6.74"],
        [
            ("GenericEntity", ELEC_CAB1, "5.56 0.153 3.15", "0 -90 0"),
            ("GenericEntity", ELEC_CAB2, "5.56 0.153 4.35", "0 -90 0"),
            ("GenericEntity", SIGN_ELEC, "5.52 1.50 3.15", "0 -90 0"),
            ("GenericEntity", SIGN_NOCLIMB, "-2.10 1.85 3.70", "0 180 0"),
            ("GenericEntity", LANTERN, "3.60 1.14 2.70", "0 15 0"),
            ("GenericEntity", GAS_TANK, "5.25 0.153 7.20", "0 -45 0"),
            ("GameEntity", LAMP_MINE, "-3.85 2.40 1.80", "0 90 0"),
            ("GameEntity", LAMP_MINE, "5.55 2.75 5.40", "0 -90 0"),
            ("ParticleEffectEntity", DUST_MOTES, "1.20 2.60 3.20", "0 0 0"),
        ],
    ),
    (
        "CoalMine_ShaftTube_4m",
        PREFAB_MINE_DIR,
        "CoalMineShaft_USSR_01_ShaftTube_4m.et",
        "building",
        "-0.8 2.0 5.4",
        "6.8 4.4 4.4",
        False,
        ["-2.95 4.153 6.74"],
        [
            ("GameEntity", LAMP_MINE, "-3.55 2.20 5.40", "0 90 0"),
        ],
    ),
    (
        "Mine_Cage_01",
        PREFAB_MINE_DIR,
        "Mine_Cage_01.et",
        "cage",
        "",
        "",
        False,
        [],
        [],
    ),
    (
        "CoalMine_Curve30_01",
        PREFAB_MINE_DIR,
        "CoalMineShaft_USSR_01_curve30.et",
        "building",
        "2.5 1.6 9.5",
        "10.5 4.4 14.5",
        False,
        [],
        [
            ("GameEntity", LAMP_MINE, "-2.05 2.18 2.60", "0 90 0"),
            ("GameEntity", LAMP_MINE, "0.60 2.18 7.50", "0 105 0"),
            ("ParticleEffectEntity", WATER_DRIP, "-0.40 2.95 5.10", "0 0 0"),
        ],
    ),
    (
        "CoalMine_TrackSwitch_01",
        PREFAB_MINE_DIR,
        "CoalMineShaft_USSR_01_switch.et",
        "building",
        "0 1.6 0",
        "6.8 4.4 11.2",
        False,
        [],
        [
            ("GameEntity", LAMP_MINE, "-2.15 2.18 -2.50", "0 90 0"),
            ("GameEntity", LAMP_MINE, "-2.15 2.18 2.50", "0 90 0"),
            ("ParticleEffectEntity", DUST_MOTES, "0.0 1.70 0.0", "0 0 0"),
        ],
    ),
    (
        "CoalMine_Airlock_01",
        PREFAB_MINE_DIR,
        "CoalMineShaft_USSR_01_airlock.et",
        "building",
        "-0.4 1.6 0",
        "9.0 4.4 11.2",
        False,
        [],
        [
            ("GenericEntity", ELEC_CAB1, "-3.45 0.153 0.0", "0 90 0"),
            ("GenericEntity", SIGN_WARN, "-2.15 1.85 -2.62", "0 180 0"),
            ("GenericEntity", LANTERN, "-3.15 0.66 0.65", "0 -25 0"),
            ("GenericEntity", PICK_PILE, "2.05 0.153 -1.35", "0 -15 0"),
            ("GameEntity", LAMP_MINE, "-3.45 2.18 0.0", "0 90 0"),
            ("GameEntity", LAMP_MINE, "-2.15 2.18 3.70", "0 90 0"),
        ],
    ),
]


def guid(key):
    return hashlib.md5(("SP_CM_BA_" + key).encode("utf-8")).hexdigest()[:16].upper()


def write_utf8(path, text):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", newline="\n", encoding="utf-8") as f:
        f.write(text)


def remove_if_exists(path):
    if os.path.isfile(path):
        os.remove(path)
        print("REMOVED:", path)


def cleanup_legacy_v1():
    for ext in (".fbx", ".txo", ".xob", ".xob.meta"):
        remove_if_exists(os.path.join(ASSETS_DIR, "CoalMine_ShaftStation_01" + ext))
    remove_if_exists(os.path.join(PREFAB_TT_DIR, "Entry_CoalMine_ShaftStation.et"))
    remove_if_exists(os.path.join(PREFAB_TT_DIR, "Entry_CoalMine_ShaftStation.et.meta"))
    if os.path.isdir(DATA_DIR):
        remove_if_exists(os.path.join(DATA_DIR, "TT_Earth.emat"))
        remove_if_exists(os.path.join(DATA_DIR, "TT_Earth.emat.meta"))
        for fn in os.listdir(DATA_DIR):
            if fn.endswith(".emat") or fn.endswith(".emat.meta"):
                remove_if_exists(os.path.join(DATA_DIR, fn))


def build_multi_emat(recipe, mcr_res, mask_res):
    lines = [
        "MatPBRMulti {",
        f' SurfaceProperties "{recipe["surf"]}"',
        f' GlobalMCRMap "{mcr_res}"',
        ' UVSrcGlobalMaps "UV set 2"',
        f' MaskMap "{mask_res}"',
    ]
    layers = recipe["layers"]
    for idx in range(len(layers), 0, -1):
        ly = layers[idx - 1]
        if idx > 1:
            lines.append(f" Enabled_{idx} 1")
        lines.append(f' Color_{idx} {ly["color"]}')
        lines.append(f' BCR_{idx} "{ly["bcr"]}"')
        lines.append(f' NMO_{idx} "{ly["nmo"]}"')
        if idx > 1:
            lines.append(f' MaskSharpness_{idx} {ly["sharp"]}')
            lines.append(f' MaskOffset_{idx} {ly["off"]}')
            lines.append(f' Mask_{idx} "{ly["mask"]}"')
            lines.append(f' DetNormal_{idx} {ly["det"]}')
        lines.append(f' Roughness_{idx} {ly["rough"]}')
        lines.append(f' Metalness_{idx} {ly["metal"]}')
        if "uv" in ly:
            uv_key = f"uv_{idx}_{ly['bcr']}"
            lines += [
                f' UVTransform_{idx} MatUVTransform "{{{guid(uv_key)}}}" {{',
                f'  TilingU {ly["uv"][0]}',
                f'  TilingV {ly["uv"][1]}',
                " }",
            ]
    lines.append("}")
    return "\n".join(lines) + "\n"


def build_xob_meta(name, materials, emat_res):
    assigns = []
    surfs = []
    for mat in materials:
        assigns.append(
            f'    MaterialAssignClass "{{{guid(name + ".ma." + mat)}}}" {{\n'
            f'     SourceMaterial "{mat}"\n'
            f'     AssignedMaterial "{emat_res[mat]}"\n'
            f'    }}'
        )
        surfs.append(f'      "{GAMEMATS[mat]}"')

    return (
        f'MetaFileClass {{\n'
        f' Name "{{{guid(name + ".xob")}}}{ASSETS_REL}/{name}.xob"\n'
        f' Configurations {{\n'
        f'  FBXResourceClass PC {{\n'
        f'   ExportSceneHierarchy 1\n'
        f'   MaterialAssigns {{\n' + "\n".join(assigns) + "\n   }\n"
        f'   MeshParams {{\n'
        f'    MeshParam {name} {{\n'
        f'    }}\n'
        f'   }}\n'
        f'   GeometryParams {{\n'
        f'    GeometryParam UTM_{name} {{\n'
        f'     SurfaceProperties {{\n' + "\n".join(surfs) + "\n     }\n"
        f'     Mass 0\n'
        f'     Margin 0\n'
        f'    }}\n'
        f'   }}\n'
        f'   Common TXOCommonClass "{{{guid(name + ".c0")}}}" : "{{0877E7C4BB2B2C9A}}Configs/System/ResourceTypes/PC/MeshObjectCommon.conf" {{\n'
        f'   }}\n'
        f'   ApplicationVendor "Blender Foundation"\n'
        f'   ApplicationName "Blender (stable FBX IO)"\n'
        f'   ApplicationVersion "4.5.14 LTS"\n'
        f'  }}\n'
        f'  FBXResourceClass XBOX_ONE : PC {{\n'
        f'   Common TXOCommonClass "{{{guid(name + ".c1")}}}" : "{{9D5B6207F7628CE2}}Configs/System/ResourceTypes/XBOX_ONE/MeshObjectCommon.conf" {{\n'
        f'   }}\n'
        f'  }}\n'
        f'  FBXResourceClass XBOX_SERIES : PC {{\n'
        f'   Common TXOCommonClass "{{{guid(name + ".c2")}}}" : "{{DD9F02115C764647}}Configs/System/ResourceTypes/XBOX_SERIES/MeshObjectCommon.conf" {{\n'
        f'   }}\n'
        f'  }}\n'
        f'  FBXResourceClass PS4 : PC {{\n'
        f'   Common TXOCommonClass "{{{guid(name + ".c3")}}}" : "{{53EC476BC921D99A}}Configs/System/ResourceTypes/PS4/MeshObjectCommon.conf" {{\n'
        f'   }}\n'
        f'  }}\n'
        f'  FBXResourceClass PS5 : PC {{\n'
        f'   Common TXOCommonClass "{{{guid(name + ".c4")}}}" : "{{F62AA8E7B8EA9D26}}Configs/System/ResourceTypes/PS5/MeshObjectCommon.conf" {{\n'
        f'   }}\n'
        f'  }}\n'
        f'  FBXResourceClass HEADLESS : PC {{\n'
        f'   Common TXOCommonClass "{{{guid(name + ".c5")}}}" : "{{3A5B3356978039E8}}Configs/System/ResourceTypes/HEADLESS/MeshObjectCommon.conf" {{\n'
        f'   }}\n'
        f'  }}\n'
        f'  FBXResourceClass Xbox : PC {{\n'
        f'   Common TXOCommonClass "{{{guid(name + ".c6")}}}" {{\n'
        f'   }}\n'
        f'  }}\n'
        f' }}\n'
        f'}}\n'
    )


def build_prefab_et(model_name, prefab_name, kind, probe_center, probe_size, with_sound, ladder_coords, props):
    xob_res = f"{{{guid(model_name + '.xob')}}}{ASSETS_REL}/{model_name}.xob"
    if kind == "cage":
        return (
            f'GenericEntity {{\n'
            f' ID "{guid(prefab_name + ".root")}"\n'
            f' components {{\n'
            f'  MeshObject "{guid(prefab_name + ".mesh")}" {{\n'
            f'   Object "{xob_res}"\n'
            f'  }}\n'
            f'  RigidBody "{guid(prefab_name + ".rb")}" {{\n'
            f'   LayerPreset "BuildingFireView"\n'
            f'   SimState Collision\n'
            f'   ModelGeometry 1\n'
            f'  }}\n'
            f'  RplComponent "{guid(prefab_name + ".rpl")}" {{\n'
            f'  }}\n'
            f' }}\n'
            f'}}\n'
        )

    ent_line = "   m_bEntrance 1\n" if kind == "entrance" else ""
    sound_comps = ""
    if with_sound:
        sound_comps = (
            f'  SignalsManagerComponent "{{{guid(prefab_name + ".sig")}}}" {{\n'
            f'  }}\n'
            f'  SCR_BuildingSoundComponent "{{{guid(prefab_name + ".snd")}}}" {{\n'
            f'   Filenames {{\n'
            f'    "{SND_SHAFT}" "{SND_WATER}"\n'
            f'   }}\n'
            f'   IncludeInactive 1\n'
            f'   m_eSpawnType POINTS\n'
            f'   m_iTimeIntervalMin 2\n'
            f'   m_iTimeIntervalMax 5\n'
            f'   m_aSpawnPoints {{\n'
            f'    PointInfo "{{{guid(prefab_name + ".sp1")}}}" {{\n'
            f'     Offset 0 0.5 5.4\n'
            f'    }}\n'
            f'   }}\n'
            f'  }}\n'
        )

    children = [
        f'  GameEnvironmentProbeEntity : "{PROBE_HOUSE_ET}" {{\n'
        f'   ID "{guid(prefab_name + ".probe")}"\n'
        f'   coords {probe_center}\n'
        f'   LVReflectionBrightness -16\n'
        f'   ReflectionColor 1 1 1 1\n'
        f'   LVDiffuseBrightness -16\n'
        f'   DiffuseColor 1 1 1 1\n'
        f'   VisiblePercentBlack 90\n'
        f'   VisiblePercentWhite 55\n'
        f'   {{\n'
        f'    ProbeVolume : "{PROBE_VOL_ET}" {{\n'
        f'     ID "{guid(prefab_name + ".pvol")}"\n'
        f'     Box BoundingVolume "{{{guid(prefab_name + ".pbbox")}}}" {{\n'
        f'      Size {probe_size}\n'
        f'     }}\n'
        f'    }}\n'
        f'   }}\n'
        f'  }}'
    ]
    for idx, lc in enumerate(ladder_coords):
        children.append(
            f'  GameEntity : "{LADDER_PREFAB}" {{\n'
            f'   ID "{guid(prefab_name + f".lad{idx}")}"\n'
            f'   coords {lc}\n'
            f'   angles 0 180 0\n'
            f'  }}'
        )
    for idx, (cls, res, pcoords, pangles) in enumerate(props):
        children.append(
            f'  {cls} : "{res}" {{\n'
            f'   ID "{guid(prefab_name + f".prop{idx}")}"\n'
            f'   coords {pcoords}\n'
            f'   angles {pangles}\n'
            f'  }}'
        )

    children_block = "\n".join(children)
    return (
        f'Building {{\n'
        f' ID "{guid(prefab_name + ".root")}"\n'
        f' UndergroundStructure 1\n'
        f' components {{\n'
        f'{sound_comps}'
        f'  MeshObject "{{{guid(prefab_name + ".mesh")}}}" {{\n'
        f'   Object "{xob_res}"\n'
        f'  }}\n'
        f'  RigidBody "{{{guid(prefab_name + ".rb")}}}" {{\n'
        f'   LayerPreset "BuildingFireView"\n'
        f'   SimState Collision\n'
        f'   ModelGeometry 1\n'
        f'  }}\n'
        f'  GZ_TunnelExposureComponent "{{{guid(prefab_name + ".exp")}}}" {{\n'
        f'{ent_line}'
        f'   m_bKeepRendered 1\n'
        f'   m_bExposureControl 0\n'
        f'  }}\n'
        f' }}\n'
        f' {{\n'
        f'{children_block}\n'
        f' }}\n'
        f'}}\n'
    )


def main():
    cleanup_legacy_v1()
    manifest = json.load(open(MANIFEST_PATH, encoding="utf-8"))
    by_name = {item["name"]: item for item in manifest}

    # Read existing Shashpul TT_Earth.emat resource GUID
    tt_meta_txt = open(TT_EARTH_META, encoding="utf-8").read()
    m_tt = re.search(r'Name "(\{[0-9A-F]{16}\}Assets/Tunnels/TT/Data/TT_Earth\.emat)"', tt_meta_txt)
    if not m_tt:
        raise RuntimeError(f"Could not find TT_Earth.emat GUID in {TT_EARTH_META}")
    tt_earth_res = m_tt.group(1)

    # Shared CM_SumpWater.emat (MatPBRBasic)
    sump_rel = f"{DATA_REL}/CM_SumpWater.emat"
    sump_guid = guid(sump_rel)
    sump_path = os.path.join(DATA_DIR, "CM_SumpWater.emat")
    write_utf8(sump_path, SUMPWATER_EMAT)
    write_utf8(sump_path + ".meta", EMAT_META_TMPL.format(guid=sump_guid, res_path=sump_rel))
    sump_res = f"{{{sump_guid}}}{sump_rel}"

    os.makedirs(DATA_DIR, exist_ok=True)
    os.makedirs(ASSETS_DIR, exist_ok=True)

    tex_count = 0
    emat_count = 1  # CM_SumpWater
    for name, item in by_name.items():
        # 1. Copy baked _MCR.tif & _GLOBAL_MASK.tif + write .edds.meta
        mcr_src = os.path.join(TEX_STAGING, f"{name}_MCR.tif")
        mask_src = os.path.join(TEX_STAGING, f"{name}_GLOBAL_MASK.tif")
        if not os.path.isfile(mcr_src) or not os.path.isfile(mask_src):
            raise FileNotFoundError(f"Missing baked textures for {name} in {TEX_STAGING}")

        mcr_dst = os.path.join(DATA_DIR, f"{name}_MCR.tif")
        mask_dst = os.path.join(DATA_DIR, f"{name}_GLOBAL_MASK.tif")
        shutil.copy2(mcr_src, mcr_dst)
        shutil.copy2(mask_src, mask_dst)

        mcr_res_path = f"{DATA_REL}/{name}_MCR.edds"
        mask_res_path = f"{DATA_REL}/{name}_GLOBAL_MASK.edds"
        mcr_guid = guid(mcr_res_path)
        mask_guid = guid(mask_res_path)
        write_utf8(os.path.join(DATA_DIR, f"{name}_MCR.edds.meta"), TEX_MASK_META_TMPL.format(guid=mcr_guid, res_path=mcr_res_path))
        write_utf8(os.path.join(DATA_DIR, f"{name}_GLOBAL_MASK.edds.meta"), TEX_MASK_META_TMPL.format(guid=mask_guid, res_path=mask_res_path))
        tex_count += 2

        mcr_res = f"{{{mcr_guid}}}{mcr_res_path}"
        mask_res = f"{{{mask_guid}}}{mask_res_path}"

        # 2. Write per-piece MatPBRMulti .emat + .emat.meta
        piece_emats = {
            "TT_Earth": tt_earth_res,
            "CM_SumpWater": sump_res,
        }
        for mat in item["materials"]:
            if mat in ("TT_Earth", "CM_SumpWater"):
                continue
            if mat not in MULTI_RECIPES:
                raise KeyError(f"No MatPBRMulti recipe for material '{mat}' on {name}")
            emat_name = f"{name}_{mat}"
            emat_rel = f"{DATA_REL}/{emat_name}.emat"
            emat_guid = guid(emat_rel)
            emat_path = os.path.join(DATA_DIR, f"{emat_name}.emat")
            write_utf8(emat_path, build_multi_emat(MULTI_RECIPES[mat], mcr_res, mask_res))
            write_utf8(emat_path + ".meta", EMAT_META_TMPL.format(guid=emat_guid, res_path=emat_rel))
            piece_emats[mat] = f"{{{emat_guid}}}{emat_rel}"
            emat_count += 1

        # 3. Copy FBX + write .xob.meta
        shutil.copy2(item["fbx"], os.path.join(ASSETS_DIR, f"{name}.fbx"))
        write_utf8(os.path.join(ASSETS_DIR, f"{name}.xob.meta"), build_xob_meta(name, item["materials"], piece_emats))

    # 4. Write 9 .et + .et.meta prefabs
    for model_name, pdir, pfile, kind, pcenter, psize, w_snd, ladders, props in PREFAB_SPECS:
        rel_dir = os.path.relpath(pdir, ADDON).replace("\\", "/")
        res_path = f"{rel_dir}/{pfile}"
        et_path = os.path.join(pdir, pfile)
        write_utf8(et_path, build_prefab_et(model_name, pfile, kind, pcenter, psize, w_snd, ladders, props))
        write_utf8(et_path + ".meta", PREFAB_META_TMPL.format(guid=guid(res_path), res_path=res_path))

    print(
        f"INSTALLED BAUFORM-A: {tex_count} .tif/.edds.meta, {emat_count} .emat/.emat.meta, "
        f"{len(by_name)} .fbx/.xob.meta, {len(PREFAB_SPECS)} .et/.et.meta into {ADDON}",
        flush=True,
    )


if __name__ == "__main__":
    main()

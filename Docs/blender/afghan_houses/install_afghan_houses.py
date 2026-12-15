"""Afghan Houses Installer: install all verified staged textures, materials, FBX models,
Enforce trapdoor script, and Building/Door/Trapdoor/TT_Entrance prefabs into Shashpul.

    python Docs/blender/afghan_houses/install_afghan_houses.py
"""
import filecmp
import hashlib
import json
import os
import re
import shutil

HERE = os.path.dirname(os.path.abspath(__file__))
ADDON = os.path.normpath(os.path.join(HERE, "..", "..", ".."))
STAGE = r"C:\Users\nomisum\.gemini\antigravity\brain\11642a47-fa60-4fec-9c58-5e6725ac4f8b\staging\afghan_houses"
STAGE_ENGINE = os.path.join(STAGE, "engine")

REL = "Prefabs/Structures/AfghanHouses"
DATA_REL = f"{REL}/Data"
TEX_REL = f"{REL}/textures"
LAYERS_REL = f"{REL}/_Layers"
TT_PREFAB_REL = "Prefabs/Tunnels/TT"
SCRIPT_REL = "Scripts/Game/EoHTunnelGen/GZ_TrapdoorComponent.c"

DIRT_MAT = "{C3691F2D8FE0234F}Common/Materials/Game/dirt.gamemat"
WOOD_MAT = "{EA270CE454C419FD}Common/Materials/Game/wood.gamemat"
STONE_MAT = "{D745FD8FC67DB26A}Common/Materials/Game/stone.gamemat"
METAL_MAT = "{CE9253778DD8FBDE}Common/Materials/Game/metal.gamemat"

DOOR_BASE = "{F1793FE006FDF888}Prefabs/Structures/BuildingParts/Doors/Door_Base.et"
DOOR_SOUND = "{167024357EF80532}Sounds/Structures/_ShaderData/Doors/Structures_Gate_Wooden_Large_Old_NoHandle.acp"
LADDER_PREFAB = "{F21F12BF163D66F7}Prefabs/Structures/BuildingParts/Ladders/Ladder_CoalSilo_01/Ladder_CoalSilo_01_358.et"
PROBE_HOUSE_ET = "{565470F7BA530E0D}Prefabs/Structures/Core/ProbeHouse_Base.et"
PROBE_VOL_ET = "{CD5BB05FBEEBAE01}Prefabs/Structures/Core/ProbeVolume_Base.et"

TEMPLATE_BCR = "Prefabs/Rocks/Cliffs/_Layers/CliffLayer_RockPorous_BCR.edds.meta"
TEMPLATE_NMO = "Prefabs/Rocks/Cliffs/_Layers/CliffLayer_RockPorous_NMO.edds.meta"
TEMPLATE_MASK = "Prefabs/Rocks/Cliffs/Stairs_DesertStone_01/Stairs_DesertStone_01_MASK.edds.meta"
TEMPLATE_GLOBAL_NMO = "Prefabs/Rocks/Cliffs/Stairs_DesertStone_01/Stairs_DesertStone_01_NMO.edds.meta"
TEMPLATE_EMAT = "Prefabs/Rocks/Cliffs/Stairs_DesertStone_01/Data/Stairs_DesertStone_01.emat.meta"
TEMPLATE_XOB = "Assets/Tunnels/TT/TT_Entry_Incline.xob.meta"
TEMPLATE_ET = "Prefabs/Tunnels/TT/TT_Entry_Incline.et.meta"

GUID_FILE = os.path.join(HERE, "guids.json")
guids = json.load(open(GUID_FILE, encoding="utf-8")) if os.path.exists(GUID_FILE) else {}


def guid(key: str) -> str:
    if key not in guids:
        guids[key] = hashlib.md5(("SP_AFGHAN_HOUSES_" + key).encode("utf-8")).hexdigest()[:16].upper()
    return guids[key]


def ref(rel: str) -> str:
    return f"{{{guid(rel)}}}{rel}"


def full(rel: str) -> str:
    return os.path.join(ADDON, *rel.split("/"))


def read(rel: str) -> str:
    with open(full(rel), encoding="utf-8") as f:
        return f.read()


def write(rel: str, text: str, keep: bool = False):
    dst = full(rel)
    if keep and os.path.exists(dst):
        return
    if os.path.exists(dst):
        with open(dst, encoding="utf-8") as f:
            if f.read() == text:
                return
    os.makedirs(os.path.dirname(dst), exist_ok=True)
    with open(dst, "w", encoding="utf-8", newline="\n") as f:
        f.write(text)
    print("written", rel)


def copy_file(src: str, rel: str):
    dst = full(rel)
    os.makedirs(os.path.dirname(dst), exist_ok=True)
    if not (os.path.exists(dst) and filecmp.cmp(src, dst, shallow=False)):
        shutil.copyfile(src, dst)
        print("copied ", rel)


def renamed(template_rel: str, target_rel: str) -> str:
    return re.sub(r'Name "\{[0-9A-F]+\}[^"]*"', lambda _m: f'Name "{ref(target_rel)}"', read(template_rel), count=1)


def existing(rel: str) -> str:
    m = re.search(r'Name "(\{[0-9A-F]{16}\}[^"]+)"', read(rel + ".meta"))
    if not m:
        raise RuntimeError(f"Could not find resource Name in {rel}.meta")
    return m.group(1)


def num(v: float) -> str:
    return f"{v:.4f}".rstrip("0").rstrip(".") or "0"


# ------------------------------------------------------------------------------
# 1. Textures (.tif source + .edds.meta) — 16 layer + 14 baked/utility = 30 pairs
# ------------------------------------------------------------------------------
ACTIVE_LAYERS = (
    "ClayPlaster",
    "MudBrick",
    "CrackedPlaster",
    "RubbleStone",
    "WeatheredPlanks",
    "PoplarBark",
    "ReedCeiling",
    "ForgedIron",
)


def install_textures() -> int:
    count = 0
    for layer in ACTIVE_LAYERS:
        for kind, tmpl in (("BCR", TEMPLATE_BCR), ("NMO", TEMPLATE_NMO)):
            stem = f"HouseLayer_{layer}_{kind}"
            src = os.path.join(STAGE, "_Layers", f"{stem}.tif")
            assert os.path.isfile(src), src
            copy_file(src, f"{LAYERS_REL}/{stem}.tif")
            edds_rel = f"{LAYERS_REL}/{stem}.edds"
            write(edds_rel + ".meta", renamed(tmpl, edds_rel))
            count += 1

    for hnum in ("01", "02", "03", "04"):
        hname = f"AfghanHouse_{hnum}"
        for tag, tmpl in (
            ("MASK", TEMPLATE_MASK),
            ("DirtMASK", TEMPLATE_MASK),
            ("NMO", TEMPLATE_GLOBAL_NMO),
        ):
            stem = f"{hname}_Wall_{tag}"
            src = os.path.join(STAGE, "textures", f"{stem}.tif")
            assert os.path.isfile(src), src
            copy_file(src, f"{TEX_REL}/{stem}.tif")
            edds_rel = f"{TEX_REL}/{stem}.edds"
            write(edds_rel + ".meta", renamed(tmpl, edds_rel))
            count += 1

    for stem, tmpl in (("AfghanHouse_Flat_VFX", TEMPLATE_MASK), ("AfghanHouse_Dirt_BCR", TEMPLATE_BCR)):
        src = os.path.join(STAGE, "textures", f"{stem}.tif")
        assert os.path.isfile(src), src
        copy_file(src, f"{TEX_REL}/{stem}.tif")
        edds_rel = f"{TEX_REL}/{stem}.edds"
        write(edds_rel + ".meta", renamed(tmpl, edds_rel))
        count += 1
    return count


# ------------------------------------------------------------------------------
# 2. Materials (11 .emat + .emat.meta)
# ------------------------------------------------------------------------------
def install_materials(bake_report: dict) -> int:
    count = 0
    dcol = " ".join(num(c) for c in bake_report["dirt_color_linear"])
    dop = num(bake_report["dirt_opacity"])

    for house_name, h_info in bake_report["houses"].items():
        emat_rel = f"{DATA_REL}/{house_name}_Wall.emat"
        lines = [
            "MatPBRMulti {",
            f' SurfaceProperties "{DIRT_MAT}"',
            f' MaskMap "{ref(f"{TEX_REL}/{house_name}_Wall_MASK.edds")}"',
            f' GlobalNMOMap "{ref(f"{TEX_REL}/{house_name}_Wall_NMO.edds")}"',
            f' VFXMap "{ref(f"{TEX_REL}/AfghanHouse_Flat_VFX.edds")}"',
            f" DirtOpacity {dop}",
            " DirtLayerSharpness 1",
            f" DirtColor {dcol} 1",
            " DirtRoughness 0.96",
            f' DirtBCRMap "{ref(f"{TEX_REL}/AfghanHouse_Dirt_BCR.edds")}"',
            f' DirtMaskMap "{ref(f"{TEX_REL}/{house_name}_Wall_DirtMASK.edds")}"',
            f' DirtUVTransform MatUVTransform "{{{guid(emat_rel + ":dirtuv")}}}" {{',
            "  TilingU 1",
            "  TilingV 1",
            " }",
        ]
        for i, layer in enumerate(bake_report["wall_layers"], 1):
            tiling = num(h_info["tiling"][i - 1])
            tint = " ".join(num(c) for c in layer["tint"])
            stem = layer["stem"]
            if i > 1:
                lines.append(f" Enabled_{i} 1")
            lines += [
                f" Color_{i} {tint} 1",
                f' BCR_{i} "{ref(f"{LAYERS_REL}/{stem}_BCR.edds")}"',
                f' NMO_{i} "{ref(f"{LAYERS_REL}/{stem}_NMO.edds")}"',
                f" DetNormal_{i} 1.15",
                f' UVTransform_{i} MatUVTransform "{{{guid(f"{emat_rel}:uv{i}")}}}" {{',
                f"  TilingU {tiling}",
                f"  TilingV {tiling}",
                " }",
            ]
        lines.append("}")
        write(emat_rel, "\n".join(lines) + "\n")
        write(emat_rel + ".meta", renamed(TEMPLATE_EMAT, emat_rel))
        count += 1

    basic_specs = (
        ("AfghanHouse_WoodPlanks", "HouseLayer_WeatheredPlanks", WOOD_MAT, False),
        ("AfghanHouse_WoodLogs", "HouseLayer_PoplarBark", WOOD_MAT, False),
        ("AfghanHouse_InteriorClay", "HouseLayer_ClayPlaster", DIRT_MAT, False),
        ("AfghanHouse_InteriorBrick", "HouseLayer_MudBrick", DIRT_MAT, False),
        ("AfghanHouse_InteriorStone", "HouseLayer_RubbleStone", STONE_MAT, False),
        ("AfghanHouse_ReedCeiling", "HouseLayer_ReedCeiling", WOOD_MAT, False),
        ("AfghanHouse_ForgedIron", "HouseLayer_ForgedIron", METAL_MAT, True),
    )
    for emat_name, stem, surf, metal in basic_specs:
        emat_rel = f"{DATA_REL}/{emat_name}.emat"
        lines = [
            "MatPBRBasic {",
            f' SurfaceProperties "{surf}"',
            " NormalPower 1.15",
            " CavityFromAO 1",
        ]
        if metal:
            lines.append(" MetalnessScale 1")
        lines += [
            f' BCRMap "{ref(f"{LAYERS_REL}/{stem}_BCR.edds")}"',
            f' NMOMap "{ref(f"{LAYERS_REL}/{stem}_NMO.edds")}"',
            "}",
        ]
        write(emat_rel, "\n".join(lines) + "\n")
        write(emat_rel + ".meta", renamed(TEMPLATE_EMAT, emat_rel))
        count += 1
    return count


# ------------------------------------------------------------------------------
# 3. Models (10 .fbx + .xob.meta)
# ------------------------------------------------------------------------------
def slot_to_emat_ref(slot: str, tt_earth_ref: str, tt_ground_ref: str) -> str:
    m_wall = re.match(r"^(AfghanHouse_0[1-4])_WallB?$", slot)
    if m_wall:
        return ref(f"{DATA_REL}/{m_wall.group(1)}_Wall.emat")
    if slot.endswith("_WoodPlanks"):
        return ref(f"{DATA_REL}/AfghanHouse_WoodPlanks.emat")
    if slot.endswith("_WoodLogs"):
        return ref(f"{DATA_REL}/AfghanHouse_WoodLogs.emat")
    if slot == "TT_Earth":
        return tt_earth_ref
    if slot == "TT_Ground":
        return tt_ground_ref
    return ref(f"{DATA_REL}/{slot}.emat")


def build_xob_meta(model_name: str, slots: list[str], col_name: str, col_surf: str,
                   tt_earth_ref: str, tt_ground_ref: str) -> str:
    xob_rel = f"{REL}/{model_name}.xob"
    x = renamed(TEMPLATE_XOB, xob_rel)
    assigns = []
    for slot in slots:
        emat_r = slot_to_emat_ref(slot, tt_earth_ref, tt_ground_ref)
        assigns.append(
            f'    MaterialAssignClass "{{{guid(f"{xob_rel}:ma:{slot}")}}}" {{\n'
            f'     SourceMaterial "{slot}"\n'
            f'     AssignedMaterial "{emat_r}"\n'
            f'    }}'
        )
    a, b = x.index("   MaterialAssigns {"), x.index("   Common TXOCommonClass")
    mid = (
        f'   MaterialAssigns {{\n' + "\n".join(assigns) + "\n   }\n"
        f'   MeshParams {{\n    MeshParam {model_name} {{\n    }}\n   }}\n'
        f'   GeometryParams {{\n    GeometryParam {col_name} {{\n'
        f'     LayerPreset "BuildingFireView"\n'
        f'     SurfaceProperties {{\n      "{col_surf}"\n     }}\n'
        f'     Mass 0\n'
        f'     Margin 0\n'
        f'    }}\n   }}\n'
    )
    x = x[:a] + mid + x[b:]
    cnt = iter(range(20))
    x = re.sub(
        r'(TXOCommonClass )"\{[0-9A-F]+\}"',
        lambda m: f'{m.group(1)}"{{{guid(f"{xob_rel}:txo{next(cnt)}")}}}"',
        x,
    )
    assert "TT_Entry_Incline" not in x and "TT_Earth_Entrance" not in x or tt_earth_ref in x
    return x


def install_models(export_report: dict) -> int:
    tt_earth_ref = existing("Assets/Tunnels/TT/Data/TT_Earth_Entrance.emat")
    tt_ground_ref = existing("Assets/Tunnels/TT/Data/TT_Ground.emat")

    specs = []
    for hnum in ("01", "02", "03", "04"):
        mname = f"AfghanHouse_{hnum}"
        specs.append((mname, export_report[mname]["slots"], f"UTM_{mname}_Wall", DIRT_MAT))
    for hnum in ("02", "04"):
        mname = f"TT_Entry_AfghanHouse_{hnum}"
        specs.append((mname, export_report[mname]["slots"], f"UTM_{mname}", DIRT_MAT))
        fd = f"AfghanHouse_{hnum}_FrontDoor"
        specs.append((fd, [f"AfghanHouse_{hnum}_WoodPlanks", "AfghanHouse_ForgedIron"], f"UCX_{fd}", WOOD_MAT))
        td = f"AfghanHouse_{hnum}_Trapdoor"
        specs.append((td, [f"AfghanHouse_{hnum}_WoodPlanks", "AfghanHouse_ForgedIron"], f"UCX_{td}", WOOD_MAT))

    for mname, slots, col_name, col_surf in specs:
        src_fbx = os.path.join(STAGE_ENGINE, f"{mname}.fbx")
        assert os.path.isfile(src_fbx), src_fbx
        copy_file(src_fbx, f"{REL}/{mname}.fbx")
        xob_rel = f"{REL}/{mname}.xob"
        write(xob_rel + ".meta", build_xob_meta(mname, slots, col_name, col_surf, tt_earth_ref, tt_ground_ref))
    return len(specs)


# ------------------------------------------------------------------------------
# 4. Enforce Script + 10 Prefabs (.et + .et.meta)
# ------------------------------------------------------------------------------
def install_script_and_prefabs() -> int:
    src_cs = os.path.join(STAGE_ENGINE, "Scripts", "Game", "EoHTunnelGen", "GZ_TrapdoorComponent.c")
    assert os.path.isfile(src_cs), src_cs
    copy_file(src_cs, SCRIPT_REL)

    count = 0

    # 4 base houses
    for hnum in ("01", "02", "03", "04"):
        mname = f"AfghanHouse_{hnum}"
        et_rel = f"{REL}/{mname}.et"
        xob_r = ref(f"{REL}/{mname}.xob")
        body = f'''Building {{
 ID "{guid(et_rel + ":root")}"
 components {{
  MeshObject "{{{guid(et_rel + ":mesh")}}}" {{
   Object "{xob_r}"
  }}
  RigidBody "{{{guid(et_rel + ":rb")}}}" {{
   LayerPreset "BuildingFireView"
   SimState Collision
   ModelGeometry 1
  }}
 }}
}}
'''
        write(et_rel, body)
        write(et_rel + ".meta", renamed(TEMPLATE_ET, et_rel))
        count += 1

    # 2 standalone FrontDoor prefabs
    for hnum, off_str in (("02", "0.72 0.95 0"), ("04", "0.85 0.95 0")):
        fd = f"AfghanHouse_{hnum}_FrontDoor"
        et_rel = f"{REL}/{fd}.et"
        xob_r = ref(f"{REL}/{fd}.xob")
        body = f'''GenericEntity : "{DOOR_BASE}" {{
 ID "{guid(et_rel + ":root")}"
 components {{
  DoorComponent "{{221C667A9F7D4B69}}" {{
   SoundFilename "{DOOR_SOUND}"
   TestContacts 1
   TestCollider "UCX_{fd}"
  }}
  MeshObject "{{309366462BDAFB24}}" {{
   Object "{xob_r}"
  }}
  ActionsManagerComponent "{{F32B667C3C823800}}" {{
   ActionContexts {{
    UserActionContext "{{50888D37F529F720}}" {{
     Position PointInfo "{{50888D37F0EB77E0}}" {{
      Offset {off_str}
     }}
    }}
   }}
  }}
 }}
}}
'''
        write(et_rel, body)
        write(et_rel + ".meta", renamed(TEMPLATE_ET, et_rel))
        count += 1

    # 2 standalone Trapdoor lid prefabs (extra articulated/mechanical objects)
    for hnum, axis_str, off_str in (("02", "1 0 0", "0 0.05 -0.80"), ("04", "0 0 -1", "-0.85 0.05 0")):
        td = f"AfghanHouse_{hnum}_Trapdoor"
        et_rel = f"{REL}/{td}.et"
        xob_r = ref(f"{REL}/{td}.xob")
        body = f'''GenericEntity {{
 ID "{guid(et_rel + ":root")}"
 components {{
  MeshObject "{{{guid(et_rel + ":mesh")}}}" {{
   Object "{xob_r}"
  }}
  RigidBody "{{{guid(et_rel + ":rb")}}}" {{
   LayerPreset "BuildingFireView"
   SimState Collision
   ModelGeometry 1
  }}
  RplComponent "{{{guid(et_rel + ":rpl")}}}" {{
  }}
  GZ_TrapdoorComponent "{{{guid(et_rel + ":trap")}}}" {{
   m_fOpenAngleDeg 98
   m_vHingeAxis "{axis_str}"
  }}
  ActionsManagerComponent "{{{guid(et_rel + ":acts")}}}" {{
   ActionContexts {{
    UserActionContext "{{{guid(et_rel + ":ctx")}}}" {{
     Position PointInfo "{{{guid(et_rel + ":pt")}}}" {{
      Offset {off_str}
     }}
    }}
   }}
   additionalActions {{
    GZ_TrapdoorUserAction "{{{guid(et_rel + ":uact")}}}" {{
     ParentContextList {{
      "default"
     }}
     UIInfo UIInfo "{{{guid(et_rel + ":ui")}}}" {{
      Name "Open trapdoor"
     }}
    }}
   }}
  }}
 }}
}}
'''
        write(et_rel, body)
        write(et_rel + ".meta", renamed(TEMPLATE_ET, et_rel))
        count += 1

    # 2 TT_ Tunnel-Entry Building prefabs in Prefabs/Tunnels/TT/
    tt_specs = (
        {
            "hnum": "04",
            "has_ladder": False,
            "door_coords": "-2.82 0.16 -4.05",
            "trap_coords": "1.55 0.165 2.00",
            "probes": (
                ("1.00 -0.95 1.95", -4, "1.8 2.4 2.8", False),
                ("0.30 -2.65 -1.40", -10, "3.2 2.6 3.6", False),
                ("-2.10 -2.85 -2.25", -16, "4.6 2.8 3.2", True),
            ),
        },
        {
            "hnum": "02",
            "has_ladder": True,
            "door_coords": "-1.05 0.14 -1.80",
            "trap_coords": "0.76 0.145 1.80",
            "ladder": ("1.16 -4.95 1.26", "0 -90 0"),
            "probes": (
                ("0.76 -1.10 1.26", -4, "1.8 2.4 1.8", False),
                ("0.76 -2.60 1.26", -10, "1.8 2.0 1.8", False),
                ("0.70 -3.80 1.30", -16, "3.2 2.8 5.6", True),
            ),
        },
    )
    for spec in tt_specs:
        hnum = spec["hnum"]
        mname = f"TT_Entry_AfghanHouse_{hnum}"
        et_rel = f"{TT_PREFAB_REL}/{mname}.et"
        xob_r = ref(f"{REL}/{mname}.xob")
        fd_r = ref(f"{REL}/AfghanHouse_{hnum}_FrontDoor.et")
        td_r = ref(f"{REL}/AfghanHouse_{hnum}_Trapdoor.et")

        lad_comp = f'  LadderComponent "{{{guid(et_rel + ":ladcomp")}}}" {{\n  }}\n' if spec["has_ladder"] else ""
        children = [
            f'  GenericEntity : "{fd_r}" {{\n   ID "{guid(et_rel + ":fdoor")}"\n   coords {spec["door_coords"]}\n  }}',
            f'  GenericEntity : "{td_r}" {{\n   ID "{guid(et_rel + ":tdoor")}"\n   coords {spec["trap_coords"]}\n  }}',
        ]
        if spec["has_ladder"]:
            lc, la = spec["ladder"]
            children.append(
                f'  GenericEntity : "{LADDER_PREFAB}" {{\n'
                f'   ID "{guid(et_rel + ":ladder")}"\n'
                f'   coords {lc}\n'
                f'   angles {la}\n'
                f'  }}'
            )
        for pi, (pcoords, bright, psize, dark_cfg) in enumerate(spec["probes"]):
            vis_cfg = "   VisiblePercentBlack 90\n   VisiblePercentWhite 55\n" if dark_cfg else ""
            children.append(
                f'  GameEnvironmentProbeEntity : "{PROBE_HOUSE_ET}" {{\n'
                f'   ID "{guid(et_rel + f":prb{pi}")}"\n'
                f'   coords {pcoords}\n'
                f'   LVReflectionBrightness {bright}\n'
                f'   ReflectionColor 1 1 1 1\n'
                f'   LVDiffuseBrightness {bright}\n'
                f'   DiffuseColor 1 1 1 1\n'
                f'{vis_cfg}'
                f'   {{\n'
                f'    ProbeVolume : "{PROBE_VOL_ET}" {{\n'
                f'     ID "{guid(et_rel + f":pvol{pi}")}"\n'
                f'     Box BoundingVolume "{{{guid(et_rel + f":pbbox{pi}")}}}" {{\n'
                f'      Size {psize}\n'
                f'     }}\n'
                f'    }}\n'
                f'   }}\n'
                f'  }}'
            )

        body = (
            f'Building {{\n'
            f' ID "{guid(et_rel + ":root")}"\n'
            f' UndergroundStructure 1\n'
            f' components {{\n'
            f'  MeshObject "{{{guid(et_rel + ":mesh")}}}" {{\n'
            f'   Object "{xob_r}"\n'
            f'  }}\n'
            f'  RigidBody "{{{guid(et_rel + ":rb")}}}" {{\n'
            f'   LayerPreset "BuildingFireView"\n'
            f'   SimState Collision\n'
            f'   ModelGeometry 1\n'
            f'  }}\n'
            f'{lad_comp}'
            f'  GZ_TunnelExposureComponent "{{{guid(et_rel + ":exp")}}}" {{\n'
            f'   m_bEntrance 1\n'
            f'   m_bKeepRendered 1\n'
            f'   m_bExposureControl 0\n'
            f'  }}\n'
            f' }}\n'
            f' {{\n'
            + "\n".join(children)
            + "\n }\n}\n"
        )
        write(et_rel, body)
        write(et_rel + ".meta", renamed(TEMPLATE_ET, et_rel))
        count += 1

    return count


def main():
    bake_report = json.load(open(os.path.join(STAGE, "bake_report.json"), encoding="utf-8"))
    export_report = json.load(open(os.path.join(STAGE_ENGINE, "export_report.json"), encoding="utf-8"))

    n_tex = install_textures()
    n_emat = install_materials(bake_report)
    n_mod = install_models(export_report)
    n_et = install_script_and_prefabs()

    with open(GUID_FILE, "w", encoding="utf-8", newline="\n") as f:
        json.dump(guids, f, indent=1)
        f.write("\n")

    print(
        f"INSTALLED AFGHAN HOUSES: {n_tex} .tif/.edds.meta, {n_emat} .emat/.emat.meta, "
        f"{n_mod} .fbx/.xob.meta, 1 Enforce script, {n_et} .et/.et.meta -> {ADDON}",
        flush=True,
    )


if __name__ == "__main__":
    main()

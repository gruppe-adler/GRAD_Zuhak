"""Engine files for FarewellGate_01: texture .edds.meta, MatPBRMulti & MatPBRBasic .emat, .xob.meta, and prefabs.

    blender_python -I write_wb.py textures     # Step 1: write .edds.meta before building .tif -> .edds in Workbench
    blender_python -I write_wb.py materials    # Step 2: write .emat, .xob.meta, FarewellGate_01.et, and update Gate/gate.et
"""
import json, os, random, re, sys

NAME = "FarewellGate_01"
HERE = os.path.dirname(os.path.abspath(__file__))
ADDON = os.path.normpath(os.path.join(HERE, "..", "..", ".."))
REL = f"Prefabs/Structures/{NAME}"
DEST = os.path.join(ADDON, *REL.split("/"))

STONE = "{D745FD8FC67DB26A}Common/Materials/Game/stone.gamemat"
WOOD  = "{EA270CE454C419FD}Common/Materials/Game/wood.gamemat"
METAL = "{CE9253778DD8FBDE}Common/Materials/Game/metal.gamemat"   # the reference used everywhere else in this addon (the old GUID/path did not exist)

TEMPLATES = {
    "colour": "Prefabs/Rocks/Cliffs/_Layers/CliffLayer_RockPorous_BCR.edds.meta",
    "normal": "Prefabs/Rocks/Cliffs/Stairs_DesertStone_01/Stairs_DesertStone_01_NMO.edds.meta",
    "mask":   "Prefabs/Rocks/Cliffs/Stairs_DesertStone_01/Stairs_DesertStone_01_MASK.edds.meta",
    "emat":   "Prefabs/Rocks/Cliffs/Stairs_DesertStone_01/Data/Stairs_DesertStone_01.emat.meta",
    "xob":    "Prefabs/Rocks/Cliffs/Stairs_DesertStone_01/Stairs_DesertStone_01.xob.meta",
    "et":     "Prefabs/Structures/Mosque_01.et.meta",
}

EXTERNAL_LAYERS = {
    "PlasterOld":   "Prefabs/Structures/Mosque_01/_Layers/MosqueV5Layer_PlasterOld",
    "Sand":         "Prefabs/Rocks/Cliffs/_Layers/CliffLayer_Sand",
    "Joint":        "Prefabs/Structures/Mosque_01/_Layers/MosqueV5Layer_Joint",
    "Trim":         "Prefabs/Structures/Mosque_01/_Layers/MosqueV5Layer_Trim",
    "Marble":       "Prefabs/Structures/Mosque_01/_Layers/MosqueLayer_Marble",
    "Concrete":     "Prefabs/Structures/Mosque_01/_Layers/MosqueV5Layer_Concrete",
    "ConcreteDark": "Prefabs/Structures/Mosque_01/_Layers/MosqueV5Layer_ConcreteDark",
    "Glass":        "Prefabs/Structures/Mosque_01/_Layers/MosqueLayer_Glass",
}

OWN_LAYERS = {
    "BrickTan":     f"{REL}/_Layers/GateLayer_BrickTan",
    "BrickWarm":    f"{REL}/_Layers/GateLayer_BrickWarm",
    "WoodYellow":   f"{REL}/_Layers/GateLayer_WoodYellow",
    "MetalGalv":    f"{REL}/_Layers/GateLayer_MetalGalv",
}

guid_file = os.path.join(HERE, "guids.json")
guids = json.load(open(guid_file)) if os.path.exists(guid_file) else {}


def new_guid():
    return "%016X" % random.getrandbits(64)


def disk(rel):
    return os.path.join(ADDON, *rel.split("/"))


def read_rel(rel):
    return open(disk(rel), encoding="utf-8").read()


def write_rel(rel, text, keep=False):
    p = disk(rel)
    if keep and os.path.exists(p):
        return
    os.makedirs(os.path.dirname(p), exist_ok=True)
    open(p, "w", encoding="utf-8", newline="\n").write(text)
    print("written", rel)


def ref_of(rel):
    if os.path.exists(disk(rel + ".meta")):
        m = re.search(r'Name "(\{[0-9A-F]+\}[^"]*)"', read_rel(rel + ".meta"))
        if m:
            return m.group(1)
    if rel not in guids:
        guids[rel] = new_guid()
    return "{%s}%s" % (guids[rel], rel)


def write_meta(rel, kind):
    if os.path.exists(disk(rel + ".meta")):
        return ref_of(rel)
    name = ref_of(rel)
    body = re.sub(r'Name "\{[0-9A-F]+\}[^"]*"', lambda _: f'Name "{name}"', read_rel(TEMPLATES[kind]), count=1)
    write_rel(rel + ".meta", body, keep=True)
    return name


def num(v):
    return ("%.3f" % v).rstrip("0").rstrip(".")


def stage_textures():
    wanted = [
        (f"{REL}/{NAME}_Flat_VFX", "mask"),
        (f"{REL}/{NAME}_Dirt_BCR", "colour"),
        (f"{REL}/{NAME}_Plaques_BCR", "colour"),
        (f"{REL}/{NAME}_Plaques_NMO", "normal"),
    ]
    for sec in ("Brick", "Trim", "Plinth"):
        wanted += [
            (f"{REL}/{NAME}_{sec}_MASK", "mask"),
            (f"{REL}/{NAME}_{sec}_DirtMASK", "mask"),
            (f"{REL}/{NAME}_{sec}_NMO", "normal"),
        ]
    for stem in OWN_LAYERS.values():
        wanted += [(f"{stem}_BCR", "colour"), (f"{stem}_NMO", "normal")]

    for stem, kind in wanted:
        assert os.path.exists(disk(stem + ".tif")), f"Missing .tif: {stem}.tif"
        write_meta(stem + ".edds", kind)
    json.dump(guids, open(guid_file, "w"), indent=2)
    print(f"Prepared {len(wanted)} texture .edds.meta files.")


def layer_pair(lname):
    stem = OWN_LAYERS.get(lname) or EXTERNAL_LAYERS[lname]
    return ref_of(stem + "_BCR.edds"), ref_of(stem + "_NMO.edds")


def build_multi_emat(sec, bake_rep):
    m_uv = bake_rep["uv_metres_per_uv"][sec]
    rec = bake_rep["multi_recipes"][sec]
    dcol = " ".join(num(c) for c in rec["dirt_color"])
    lines = [
        "MatPBRMulti {",
        f' SurfaceProperties "{STONE}"',
        f' MaskMap "{ref_of(f"{REL}/{NAME}_{sec}_MASK.edds")}"',
        f' GlobalNMOMap "{ref_of(f"{REL}/{NAME}_{sec}_NMO.edds")}"',
        f' VFXMap "{ref_of(f"{REL}/{NAME}_Flat_VFX.edds")}"',
        f' DirtOpacity {num(rec["dirt_opacity"])}',
        " DirtLayerSharpness 1",
        f" DirtColor {dcol} 1",
        " DirtRoughness 0.95",
        f' DirtBCRMap "{ref_of(f"{REL}/{NAME}_Dirt_BCR.edds")}"',
        f' DirtMaskMap "{ref_of(f"{REL}/{NAME}_{sec}_DirtMASK.edds")}"',
        " DirtUVTransform MatUVTransform {",
        "  TilingU 1",
        "  TilingV 1",
        " }",
    ]
    for i, (lname, tint, rep_m) in enumerate(rec["layers"], 1):
        bcr_ref, nmo_ref = layer_pair(lname)
        tiling = num(m_uv / rep_m)
        t_str = " ".join(num(c) for c in tint)
        if i > 1:
            lines.append(f" Enabled_{i} 1")
        lines += [
            f" Color_{i} {t_str} 1",
            f' BCR_{i} "{bcr_ref}"',
            f' NMO_{i} "{nmo_ref}"',
            f" DetNormal_{i} 1.15",
            f" UVTransform_{i} MatUVTransform {{",
            f"  TilingU {tiling}",
            f"  TilingV {tiling}",
            " }",
        ]
    lines.append("}")
    return "\n".join(lines)


def build_basic_emat(bcr_edds, nmo_edds, surf=STONE, metal_scale=0.0, cavity=True, normal_pow=1.20, blend_alpha=False):
    lines = ["MatPBRBasic {"]
    if blend_alpha:
        lines.append(" BlendMode AlphaBlend")
    lines += [
        f' SurfaceProperties "{surf}"',
        f" MetalnessScale {num(metal_scale)}",
        f" NormalPower {num(normal_pow)}",
    ]
    if cavity:
        lines.append(" CavityFromAO 1")
    lines += [
        f' BCRMap "{ref_of(bcr_edds)}"',
        f' NMOMap "{ref_of(nmo_edds)}"',
        "}",
    ]
    return "\n".join(lines)


WIN_REL = f"{REL}/Windows"
GLASS_EMAT = "{0A11BCBCE1D63AB2}Assets/Structures/BuildingsParts/Windows/Data/window_glass_uneven_EXT.emat"   # vanilla window glass, as on the mosque
GLASS_GAMEMAT = "{3DC7C8A918E3F4A5}Common/Materials/Game/glass.gamemat"
WIN_GLASS_BASE = "{86834A0D5920F32F}Prefabs/Structures/Core/DestructibleGlass_Base.et"
FROM_SOURCE = {"Mosque_01_PaneFrame": f"{NAME}_WoodYellow", "Mosque_01_Glass": f"{NAME}_WinGlass"}   # material names inside the window FBXs
# the four arched windows: Blender (x, y, z) of the pivot -> Enfusion (x, z, y), see export_windows.py
WINDOW_SPOTS = [(sx * 8.21, 4.22, sy * 1.46) for sx in (-1, 1) for sy in (-1, 1)]


def gid(key):
    if key not in guids:
        guids[key] = new_guid()
    return guids[key]


def stage_windows():
    """xob.meta + prefabs for the breakable windows (frame, glass, shattered glass), after the mosque windows."""
    mosque = "Prefabs/Structures/Mosque_01/Windows"
    jobs = [  # base name, template, source material in the template, assigned material, collider layer, collider surface
        (f"Win_{NAME}", f"{mosque}/Win_Mosque_Body.xob.meta", "Mosque_01_PaneFrame", ref_of(f"{REL}/Data/{NAME}_WoodYellow.emat"), "FireGeo", WOOD),
        (f"Glass_{NAME}", f"{mosque}/Glass_Mosque_Body.xob.meta", "Mosque_01_Glass", GLASS_EMAT, "GlassFire", GLASS_GAMEMAT),
        (f"Glass_{NAME}_dst", f"{mosque}/Glass_Mosque_Body.xob.meta", "Mosque_01_Glass", GLASS_EMAT, "GlassFire", GLASS_GAMEMAT),
    ]
    for base, tmpl_rel, src_mat, emat, layer, surf in jobs:
        t = read_rel(tmpl_rel)
        t = re.sub(r'Name "\{[0-9A-F]+\}[^"]*"', lambda _: 'Name "%s"' % ref_of(f"{WIN_REL}/{base}.xob"), t, count=1)
        t = re.sub(r'MaterialAssignClass "\{[0-9A-F]+\}"', lambda _: 'MaterialAssignClass "{%s}"' % gid(base + ".ma"), t)
        t = t.replace(src_mat, FROM_SOURCE[src_mat])
        t = re.sub(r'AssignedMaterial "[^"]*"', lambda _: 'AssignedMaterial "%s"' % emat, t)
        t = re.sub(r"MeshParam \w+", "MeshParam " + base, t)
        t = re.sub(r"GeometryParam UTM_\w+", "GeometryParam UTM_" + base, t)
        t = re.sub(r'LayerPreset "[^"]*"', 'LayerPreset "%s"' % layer, t)
        t = re.sub(r'"\{[0-9A-F]+\}Common/Materials/Game/\w+\.gamemat"', lambda _: '"%s"' % surf, t)
        for n, m in enumerate(re.findall(r'TXOCommonClass "\{([0-9A-F]+)\}"', t)):
            t = t.replace('TXOCommonClass "{%s}"' % m, 'TXOCommonClass "{%s}"' % gid(f"{base}.tx{n}"))
        write_rel(f"{WIN_REL}/{base}.xob.meta", t, keep=False)

    glass_rel, frame_rel = f"{WIN_REL}/Glass_{NAME}.et", f"{WIN_REL}/Win_{NAME}.et"
    glass_et = "\n".join([
        f'GenericEntity : "{WIN_GLASS_BASE}" {{',
        f' ID "{gid("win_glass_id")}"',
        " components {",
        '  MeshObject "{51C4DA208DB0E200}" {',
        f'   Object "{ref_of(f"{WIN_REL}/Glass_{NAME}.xob")}"',
        "  }",
        '  RigidBody "{51C4DA2091875CD5}" {',
        '   ResponseIndex "TinyDestructible"',
        "  }",
        '  SCR_DestructionMultiPhaseComponent "{51C4DA20F6C21A24}" {',
        "   m_aDamagePhases {",
        '    SCR_DamagePhaseData "{52B6E4A66D596523}" {',
        f'     m_PhaseModel "{ref_of(f"{WIN_REL}/Glass_{NAME}_dst.xob")}"',
        "    }",
        "   }",
        "  }",
        " }",
        "}",
    ])
    write_rel(glass_rel, glass_et, keep=False)
    write_meta(glass_rel, "et")
    frame_et = "\n".join([
        "Building {",
        f' ID "{gid("win_frame_id")}"',
        " components {",
        f'  MeshObject "{{{gid("win_frame_mo")}}}" {{',
        f'   Object "{ref_of(f"{WIN_REL}/Win_{NAME}.xob")}"',
        "  }",
        f'  RigidBody "{{{gid("win_frame_rb")}}}" {{',
        "   ModelGeometry 1",
        "   Static 1",
        "  }",
        " }",
        " {",
        f'  GenericEntity : "{ref_of(glass_rel)}" {{',
        f'   ID "{gid("win_frame_child")}"',
        "  }",
        " }",
        "}",
    ])
    write_rel(frame_rel, frame_et, keep=False)
    write_meta(frame_rel, "et")


def window_children():
    """the four window instances, as children of the gate prefab (after its ' coords' line)"""
    frame = ref_of(f"{WIN_REL}/Win_{NAME}.et")
    out = [" {"]
    for n, (x, y, z) in enumerate(WINDOW_SPOTS):
        out += [f'  Building : "{frame}" {{', f'   ID "{gid("win_inst_%d" % n)}"', f"   coords {num(x)} {num(y)} {num(z)}", "  }"]
    return "\n".join(out + [" }"]) + "\n"


def stage_materials():
    bake_rep = json.load(open(os.path.join(DEST, f"{NAME}_bake_report.json")))
    exp_rep = json.load(open(os.path.join(DEST, f"{NAME}_export_report.json")))

    emats = {
        f"{NAME}_Brick":        build_multi_emat("Brick", bake_rep),
        f"{NAME}_Trim":         build_multi_emat("Trim", bake_rep),
        f"{NAME}_Plinth":       build_multi_emat("Plinth", bake_rep),
        f"{NAME}_WoodYellow":   build_basic_emat(f"{OWN_LAYERS['WoodYellow']}_BCR.edds",
                                                 f"{OWN_LAYERS['WoodYellow']}_NMO.edds", surf=WOOD, normal_pow=1.15),
        f"{NAME}_Glass":        build_basic_emat(f"{EXTERNAL_LAYERS['Glass']}_BCR.edds",
                                                 f"{EXTERNAL_LAYERS['Glass']}_NMO.edds", surf=STONE, normal_pow=1.0, cavity=False, blend_alpha=True),
        f"{NAME}_Metal":        build_basic_emat(f"{OWN_LAYERS['MetalGalv']}_BCR.edds",
                                                 f"{OWN_LAYERS['MetalGalv']}_NMO.edds", surf=METAL, metal_scale=1.0, normal_pow=1.0),
        f"{NAME}_Plaques":      build_basic_emat(f"{REL}/{NAME}_Plaques_BCR.edds",
                                                 f"{REL}/{NAME}_Plaques_NMO.edds", surf=STONE, normal_pow=1.30, cavity=True),
    }

    # Any 16-bit split slots (e.g. FarewellGate_01_TrimB) share their parent .emat!
    slot_to_emat_rel = {}
    for base_slot, body in emats.items():
        erel = f"{REL}/Data/{base_slot}.emat"
        write_rel(erel, body, keep=False)
        write_meta(erel, "emat")
        slot_to_emat_rel[base_slot] = erel

    for extra_slot, parent_slot in exp_rep.get("extra_slots", {}).items():
        slot_to_emat_rel[extra_slot] = slot_to_emat_rel[parent_slot]

    # Write FarewellGate_01.xob.meta
    xob_rel = f"{REL}/{NAME}.xob"
    xob_name = ref_of(xob_rel)
    tmpl = re.sub(r'Name "\{[0-9A-F]+\}[^"]*"', lambda _: f'Name "{xob_name}"', read_rel(TEMPLATES["xob"]), count=1)

    assigns = "".join(
        f'    MaterialAssignClass "{{{new_guid()}}}" {{\n'
        f'     SourceMaterial "{slot}"\n'
        f'     AssignedMaterial "{ref_of(slot_to_emat_rel[slot])}"\n'
        f'    }}\n'
        for slot in exp_rep["materials"]
    )

    def geom_block(cname, surf):
        return (
            f'    GeometryParam {cname} {{\n'
            f'     LayerPreset "BuildingFireView"\n'
            f'     SurfaceProperties {{\n'
            f'      "{surf}"\n'
            f'     }}\n'
            f'     Mass 0\n'
            f'     Margin 0\n'
            f'    }}\n'
        )

    shapes = ""
    for cname in exp_rep["colliders"]:
        surf = WOOD if "Win" in cname else STONE
        shapes += geom_block(cname, surf)

    a, b = tmpl.index("   MaterialAssigns {"), tmpl.index("   Common TXOCommonClass")
    xob_meta = (
        tmpl[:a]
        + "   MaterialAssigns {\n" + assigns + "   }\n"
        + f"   MeshParams {{\n    MeshParam {NAME} {{\n    }}\n   }}\n"
        + "   GeometryParams {\n" + shapes + "   }\n"
        + tmpl[b:]
    )
    xob_meta = re.sub(r'(TXOCommonClass )"\{[0-9A-F]+\}"', lambda m: f'{m.group(1)}"{{{new_guid()}}}"', xob_meta)
    write_rel(xob_rel + ".meta", xob_meta, keep=False)

    # Write Prefabs/Structures/FarewellGate_01.et
    et_rel = f"Prefabs/Structures/{NAME}.et"
    if "et_id" not in guids:
        guids["et_id"], guids["et_mesh"], guids["et_rb"] = new_guid(), new_guid(), new_guid()
    et_body = (
        f'GenericEntity {{\n'
        f' ID "{guids["et_id"]}"\n'
        f' components {{\n'
        f'  MeshObject "{{{guids["et_mesh"]}}}" {{\n'
        f'   Object "{xob_name}"\n'
        f'  }}\n'
        f'  RigidBody "{{{guids["et_rb"]}}}" {{\n'
        f'   LayerPreset "BuildingFireView"\n'
        f'   SimState Collision\n'
        f'   ModelGeometry 1\n'
        f'  }}\n'
        f' }}\n'
        f' coords 0 0 0\n'
        + window_children() +
        f'}}\n'
    )
    write_rel(et_rel, et_body, keep=False)
    write_meta(et_rel, "et")

    # Also update Assets/Structures/Gate/gate.et (preserving existing entity/component IDs & gate.et.meta GUID!)
    # so the gate placed on the highway in worlds/gradzuhak_Layers/fields.layer upgrades seamlessly in-place!
    legacy_et_body = (
        'GenericEntity {\n'
        ' ID "6A773DCA8B5D7F53"\n'
        ' components {\n'
        '  MeshObject "{6A773DCA4F559A3D}" {\n'
        f'   Object "{xob_name}"\n'
        '  }\n'
        '  RigidBody "{6A773DCA9F08457A}" {\n'
        '   LayerPreset "BuildingFireView"\n'
        '   SimState Collision\n'
        '   ModelGeometry 1\n'
        '  }\n'
        ' }\n'
        + window_children() +
        '}\n'
    )
    write_rel("Assets/Structures/Gate/gate.et", legacy_et_body, keep=False)

    json.dump(guids, open(guid_file, "w"), indent=2)
    print("Prefab ready:", ref_of(et_rel), "and legacy Assets/Structures/Gate/gate.et linked!")


if __name__ == "__main__":
    mode = sys.argv[1] if len(sys.argv) > 1 else "all"
    if mode in ("textures", "all"):
        stage_textures()
    if mode in ("windows", "materials", "all"):
        stage_windows()
    if mode in ("materials", "all"):
        stage_materials()

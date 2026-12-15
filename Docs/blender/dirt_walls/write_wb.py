"""Dirt walls, step 4: put the textures, materials, models and prefabs into the addon.

    python write_wb.py <work_dir> <tex_dir> <textures|check|materials|models|prefabs>

Run the stages in that order, after export_dirt_walls.py. A running Workbench imports new files by itself, so:
textures first, wait until `check` finds every .edds, then materials (emats and xob.meta), then models (FBX),
then prefabs. GUIDs are kept in guids.json, so a rerun does not break references. Emats and FBX are rewritten
on every run; metas and prefabs only when missing.
"""
import json
import os
import random
import re
import shutil
import struct
import sys
import zlib

NAME = "DirtWall_01"
HERE = os.path.dirname(os.path.abspath(__file__))
ADDON = os.path.normpath(os.path.join(HERE, "..", "..", ".."))
REL = "Prefabs/Structures/" + NAME
CLIFF = "Prefabs/Rocks/Cliffs"
STAIRS = CLIFF + "/Stairs_DesertStone_01"
DIRT_MAT = "{C3691F2D8FE0234F}Common/Materials/Game/dirt.gamemat"
WOOD_MAT = "{EA270CE454C419FD}Common/Materials/Game/wood.gamemat"
PARTICLE = "{8BF4300C0BD96ED7}Particles/Props/Dest_ConcreteWall.ptc"
DOORS = {                                   # prefab, width of the leaf
    "Gate": ("{8CAFE83BA58B4B6A}Prefabs/Structures/BuildingParts/Doors/Door_MetalGate_04_small_LEFT_EXT_ST_B.et", 1.36),
    "Gate_USSR": ("{0828B7651DDBBA06}Prefabs/Structures/BuildingParts/Doors/Door_MetalGate_USSR_02/"
                  "Door_MetalGate_USSR_02_small_LEFT_EXT_COV_B_base.et", 1.29),
}
WALLS = ("Long", "Short", "XS", "Round")

WORK, TEX, STAGE = sys.argv[1], sys.argv[2], sys.argv[3]
export = json.load(open(f"{WORK}/engine/export.json"))
guid_file = os.path.join(HERE, "guids.json")
guids = json.load(open(guid_file)) if os.path.exists(guid_file) else {}


def guid(key):
    if key not in guids:
        guids[key] = "%016X" % random.getrandbits(64)
    return guids[key]


def ref(rel):
    return "{%s}%s" % (guid(rel), rel)


def full(rel):
    return os.path.join(ADDON, *rel.split("/"))


def read(rel):
    return open(full(rel), encoding="utf-8").read()


def write(rel, text, keep=False):
    if keep and os.path.exists(full(rel)):
        return
    os.makedirs(os.path.dirname(full(rel)), exist_ok=True)
    open(full(rel), "w", encoding="utf-8", newline="\n").write(text)
    print("written", rel)


def renamed(template, rel):
    """A meta file copied from an existing one, pointing at a new resource."""
    return re.sub(r'Name "\{[0-9A-F]+\}[^"]*"', lambda m: 'Name "%s"' % ref(rel), read(template), count=1)


def existing(rel):
    """Reference to a resource that is already in the addon, taken from its meta."""
    return re.search(r'Name "(\{[0-9A-F]+\}[^"]*)"', read(rel + ".meta")).group(1)


# ---------------------------------------------------------------- textures
TEMPLATE = {"BCR": CLIFF + "/_Layers/CliffLayer_RockPorous_BCR.edds.meta",
            "NMO": CLIFF + "/_Layers/CliffLayer_RockPorous_NMO.edds.meta",
            "MASK": STAIRS + "/Stairs_DesertStone_01_MASK.edds.meta",
            "GLOBAL": STAIRS + "/Stairs_DesertStone_01_NMO.edds.meta"}


def textures():
    """(resource path, source file or None for a flat colour, meta template, flat colour)"""
    out = []
    for layer, kinds in (("Mud", ("BCR", "NMO")), ("Plates", ("BCR", "NMO")), ("Broken", ("BCR", "NMO")),
                         ("Straw", ("BCR", "NMO")), ("Stone", ("BCR",))):
        for kind in kinds:
            stem = f"DirtWallLayer_{layer}_{kind}"
            out.append((f"{REL}/_Layers/{stem}.edds", f"{TEX}/{stem}.tif", TEMPLATE[kind], None))
    for key in export["models"]:
        for tag, template in (("MASK", "MASK"), ("DIRT", "MASK"), ("NMO", "GLOBAL")):
            out.append((f"{REL}/{NAME}_{key}_{tag}.edds", f"{WORK}/DirtWall_{key}_{tag}.tif", TEMPLATE[template], None))
    # dirt colour comes from DirtColor alone; VFX red 0.5 with sharpness 1 leaves the painted mask as it is
    out.append((f"{REL}/{NAME}_Flat_VFX.edds", None, TEMPLATE["MASK"], (128, 0, 0, 255)))
    out.append((f"{REL}/{NAME}_Dirt_BCR.edds", None, TEMPLATE["BCR"], (255, 255, 255, 255)))
    return out


def flat_tif(path, rgba, size=16):
    """A small uncompressed RGBA TIFF."""
    pixels = bytes(rgba) * size * size
    tags = [(256, 3, 1, size), (257, 3, 1, size), (258, 3, 4, None), (259, 3, 1, 1), (262, 3, 1, 2),
            (273, 4, 1, None), (277, 3, 1, 4), (278, 3, 1, size), (279, 4, 1, len(pixels)), (338, 3, 1, 2)]
    bits_at = 8 + 2 + 12 * len(tags) + 4
    data_at = bits_at + 8
    ifd = struct.pack("<H", len(tags))
    for tag, kind, count, value in tags:
        value = bits_at if tag == 258 else data_at if tag == 273 else value
        ifd += struct.pack("<HHI", tag, kind, count)
        ifd += struct.pack("<HH", value, 0) if kind == 3 and count == 1 else struct.pack("<I", value)
    open(path, "wb").write(b"II*\0" + struct.pack("<I", 8) + ifd + bytes(4) + struct.pack("<4H", 8, 8, 8, 8) + pixels)


def stage_textures():
    for rel, source, template, colour in textures():
        tif = full(rel)[:-5] + ".tif"
        write(rel + ".meta", renamed(template, rel), keep=True)
        os.makedirs(os.path.dirname(tif), exist_ok=True)
        if source:
            shutil.copyfile(source, tif)
        else:
            flat_tif(tif, colour)
    print(len(textures()), "textures in place")


def stage_check():
    missing = [rel for rel, *_ in textures() if not os.path.exists(full(rel))]
    print(f"{len(textures()) - len(missing)} of {len(textures())} .edds built")
    for rel in missing:
        print("missing", rel)
    xobs = [f"{REL}/{NAME}_{key}.xob" for key in export["models"]]
    print(f"{sum(os.path.exists(full(x)) for x in xobs)} of {len(xobs)} .xob built")


# ---------------------------------------------------------------- materials and model settings
def number(v):
    return ("%.4f" % v).rstrip("0").rstrip(".")


def wood():
    return existing(STAIRS + "/Data/Stairs_DesertStone_01_Wood.emat")


FACE_LAYERS = ("Mud", "Plates", "Stone", "Straw")
BROKEN_LAYERS = ("Broken", None, "Stone", "Straw")


def emat(key, layers):
    """Wall face and broken earth share the mask and the global maps, only the layers differ."""
    model = export["models"][key]
    lines = ["MatPBRMulti {", ' SurfaceProperties "%s"' % DIRT_MAT,
             ' MaskMap "%s"' % ref(f"{REL}/{NAME}_{key}_MASK.edds"),
             ' GlobalNMOMap "%s"' % ref(f"{REL}/{NAME}_{key}_NMO.edds"),
             ' VFXMap "%s"' % ref(f"{REL}/{NAME}_Flat_VFX.edds"),
             " DirtOpacity %s" % number(export["dirt_opacity"]),
             " DirtLayerSharpness 1",
             " DirtColor %s 1" % " ".join(number(c) for c in export["dirt_color"]),
             " DirtRoughness 0.95",
             ' DirtBCRMap "%s"' % ref(f"{REL}/{NAME}_Dirt_BCR.edds"),
             ' DirtMaskMap "%s"' % ref(f"{REL}/{NAME}_{key}_DIRT.edds"),
             " DirtUVTransform MatUVTransform {", "  TilingU 1", "  TilingV 1", " }"]
    for i, layer in enumerate(layers, 1):
        if layer is None:
            continue
        nmo = (existing(CLIFF + "/_Layers/CliffLayer_StoneDark_NMO.edds") if layer == "Stone"
               else ref(f"{REL}/_Layers/DirtWallLayer_{layer}_NMO.edds"))
        if i > 1:
            lines.append(" Enabled_%d 1" % i)
        tiling = number(model["atlas_m"] / export["tile_m"][layer])
        lines += [" Color_%d 1 1 1 1" % i,
                  ' BCR_%d "%s"' % (i, ref(f"{REL}/_Layers/DirtWallLayer_{layer}_BCR.edds")),
                  ' NMO_%d "%s"' % (i, nmo),
                  " UVTransform_%d MatUVTransform {" % i, "  TilingU " + tiling, "  TilingV " + tiling, " }"]
    return "\n".join(lines + ["}"])


def xob_meta(key):
    model = export["models"][key]
    rel = f"{REL}/{NAME}_{key}.xob"
    x = renamed(STAIRS + "/Stairs_DesertStone_01.xob.meta", rel)
    assigns = ""
    for slot in model["slots"]:
        kind = slot.rstrip("0123456789")
        material = wood() if kind == "Timber" else ref(f"{REL}/Data/{NAME}_{key}{'_Broken' if kind == 'Broken' else ''}.emat")
        assigns += ('    MaterialAssignClass "{%s}" {\n     SourceMaterial "%s_%s_%s"\n     AssignedMaterial "%s"\n'
                    "    }\n" % (guid(f"{rel}:{slot}"), NAME, key, slot, material))
    shapes = ""
    for name in list(model["colliders"]) + [f"UCX_{NAME}_{key}_Timber{i:02d}" for i in range(model["timber_boxes"])]:
        shapes += ('    GeometryParam %s {\n     LayerPreset "BuildingFireView"\n     SurfaceProperties {\n      "%s"\n'
                   "     }\n     Mass 0\n     Margin 0\n    }\n" % (name, WOOD_MAT if name.startswith("UCX") else DIRT_MAT))
    a, b = x.index("   MaterialAssigns {"), x.index("   Common TXOCommonClass")
    x = (x[:a] + "   MaterialAssigns {\n" + assigns + "   }\n   MeshParams {\n    MeshParam %s_%s {\n    }\n   }\n"
         % (NAME, key) + "   GeometryParams {\n" + shapes + "   }\n" + x[b:])
    count = iter(range(20))
    x = re.sub(r'(TXOCommonClass )"\{[0-9A-F]+\}"',
               lambda m: '%s"{%s}"' % (m.group(1), guid(f"{rel}:txo{next(count)}")), x)
    assert "Stairs_DesertStone_01.xob" not in x and "UTM_Stairs" not in x
    return rel, x


def stage_materials():
    for rel, *_ in textures():
        assert os.path.exists(full(rel)), "texture not built yet: " + rel
    meta_template = STAIRS + "/Data/Stairs_DesertStone_01.emat.meta"
    for key in export["models"]:
        wanted = [("", FACE_LAYERS)]
        if any(slot.startswith("Broken") for slot in export["models"][key]["slots"]):
            wanted.append(("_Broken", BROKEN_LAYERS))
        for suffix, layers in wanted:
            rel = f"{REL}/Data/{NAME}_{key}{suffix}.emat"
            write(rel, emat(key, layers))
            write(rel + ".meta", renamed(meta_template, rel), keep=True)
        xob, text = xob_meta(key)
        write(xob + ".meta", text, keep=True)


def stage_models():
    for key in export["models"]:
        assert os.path.exists(full(f"{REL}/{NAME}_{key}.xob.meta")), "run materials first"
        shutil.copyfile(f"{WORK}/engine/{NAME}_{key}.fbx", full(f"{REL}/{NAME}_{key}.fbx"))
    print(len(export["models"]), "FBX copied")


# ---------------------------------------------------------------- prefabs
def prefab(name, key, extra="", child=""):
    rel = f"{REL}/{NAME}_{name}.et"
    body = """GenericEntity {
 ID "%s"
 components {
  MeshObject "{%s}" {
   Object "%s"
  }
  RigidBody "{%s}" {
   LayerPreset "BuildingFireView"
   SimState Collision
   ModelGeometry 1
   Static 1
  }
%s  RplComponent "{%s}" {
   Enabled 1
  }
  Hierarchy "{%s}" {
  }
 }
 coords 0 0 0
%s}
""" % (guid(rel + ":entity"), guid(rel + ":mesh"), ref(f"{REL}/{NAME}_{key}.xob"), guid(rel + ":body"), extra,
       guid(rel + ":rpl"), guid(rel + ":hierarchy"), child)
    write(rel, body, keep=True)
    write(rel + ".meta", renamed("Prefabs/Structures/Mosque_01.et.meta", rel), keep=True)
    print("prefab:", ref(rel))


def destruction(name):
    """One blast, one state: standing -> breached -> rubble. Only explosives count."""
    rel = f"{REL}/{NAME}_{name}.et"
    phases = "".join("""    SCR_DamagePhaseData "{%s}" {
     m_fPhaseHealth 100000
     m_PhaseModel "%s"
    }
""" % (guid(f"{rel}:phase{state}"), ref(f"{REL}/{NAME}_{name}_{state}.xob")) for state in ("Breached", "Rubble"))
    return """  GZ_TunnelCollapseComponent "{%s}" {
   Enabled 1
   "Additional hit zones" {
    SCR_HitZone Default {
     HZDefault 1
     DamageThreshold 50
     "Collision multiplier" 0
     "Melee multiplier" 0
     "Kinetic multiplier" 0
     "Fragmentation multiplier" 0
     "Explosive multiplier" 10
     "Incendiary multiplier" 0
    }
   }
   m_fBaseHealth 100000
   m_fDamageThresholdMaximum 5000000
   m_bDigWhenLast 0
   m_DestroySpawnObjects {
    SCR_ParticleSpawnable "{%s}" {
     m_Particle "%s"
     m_bDirectional 0
    }
   }
   m_bDeleteAfterFinalPhase 0
   m_aDamagePhases {
%s   }
   m_eMaterialSoundType BREAK_ROCK
  }
""" % (guid(rel + ":destruction"), guid(rel + ":particle"), PARTICLE, phases)


def stage_prefabs():
    for key in export["models"]:
        assert os.path.exists(full(f"{REL}/{NAME}_{key}.xob")), "model not built yet: " + key
    for name in WALLS:
        prefab(name, name, extra=destruction(name))
    for name, (door, width) in DOORS.items():
        rel = f"{REL}/{NAME}_{name}.et"
        child = """ {
  GenericEntity : "%s" {
   ID "%s"
   components {
    Hierarchy "{7642683606C70747}" {
    }
   }
   coords %s 0 0
  }
 }
""" % (door, guid(rel + ":door"), number(export["gate_centre_x"] - width / 2))
        prefab(name, "Gate", child=child)


{"textures": stage_textures, "check": stage_check, "materials": stage_materials,
 "models": stage_models, "prefabs": stage_prefabs}[STAGE]()
json.dump(guids, open(guid_file, "w"), indent=1)

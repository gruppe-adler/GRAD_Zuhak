"""Dirt walls, step 4: put the textures, materials, models and prefabs into the addon.

    python write_wb.py <work_dir> <tex_dir> <textures|check|materials|models|prefabs|generator>

Run the stages in that order, after export_dirt_walls.py. A running Workbench imports new files by itself, so:
textures first, wait until `check` finds every .edds, then materials (emats and xob.meta), then models (FBX),
then prefabs, then the wall generator. GUIDs are kept in guids.json, so a rerun does not break references. Emats and FBX are rewritten
on every run; metas and prefabs only when missing.
"""
import filecmp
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
DOORS = {                                   # gate prefab: door, its frame model (gate_frame.py)
    "Gate": ("{8CAFE83BA58B4B6A}Prefabs/Structures/BuildingParts/Doors/Door_MetalGate_04_small_LEFT_EXT_ST_B.et",
             "GateFrame_Metal04"),
    "Gate_Wood": (None, "GateFrame_Wood"),     # our own wooden door (gate_door.py), prefab made in stage_prefabs
    "Gate_USSR": ("{0828B7651DDBBA06}Prefabs/Structures/BuildingParts/Doors/Door_MetalGate_USSR_02/"
                  "Door_MetalGate_USSR_02_small_LEFT_EXT_COV_B_base.et", "GateFrame_USSR"),
}
RUST_MAT = "Assets/Props/Bamiyan/Data/Bamiyan_Rust.emat"
HALF_FAMILIES = ("Long", "LongB", "Round", "Short", "ShortB")   # each is built as a left and a right piece (the "halves")
HALVES = tuple(f + side for f in HALF_FAMILIES for side in "LR")  # ... and used as separate wall pieces, no parent prefab
WALLS = (*HALVES, "XS", "XSB", "XSC", "XXS")      # Plaster / PlasterS: discarded 2026-12-15, files in staging/dirt_walls/discarded_plaster

STANDING = (*HALVES, "XS", "XSB", "XSC", "XXS")   # pieces with more surface versions (wall_variants.py, GZ_WallVariantComponent)
VERSIONS = (1, 2, 3)                              # version 0 is the piece's own material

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


def copy(source, target):
    """Only when different: a touched file makes Workbench import it again."""
    if not (os.path.exists(target) and filecmp.cmp(source, target, shallow=False)):
        shutil.copyfile(source, target)


def read(rel):
    return open(full(rel), encoding="utf-8").read()


def write(rel, text, keep=False):
    if keep and os.path.exists(full(rel)):
        return
    if os.path.exists(full(rel)) and open(full(rel), encoding="utf-8").read() == text:
        return                                  # unchanged: a touched file would be imported again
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
    for layer, kinds in (("Mud", ("BCR", "NMO")), ("MudSoft", ("BCR", "NMO")), ("Plates", ("BCR", "NMO")), ("Broken", ("BCR", "NMO")),
                         ("Straw", ("BCR", "NMO")), ("Stone", ("BCR",)), ("Wood", ("BCR", "NMO")),
                         ("WoodEnd", ("BCR", "NMO"))):      # the Plaster layer went with the plaster walls
        for kind in kinds:
            stem = f"DirtWallLayer_{layer}_{kind}"
            out.append((f"{REL}/_Layers/{stem}.edds", f"{TEX}/{stem}.tif", TEMPLATE[kind], None))
    for key in STANDING:
        for v in VERSIONS:
            for tag in ("MASK", "DIRT"):
                out.append((f"{REL}/{NAME}_{key}_V{v}_{tag}.edds", f"{WORK}/DirtWall_{key}_V{v}_{tag}.tif", TEMPLATE["MASK"], None))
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
            copy(source, tif)
        else:
            flat_tif(tif, colour)
    print(len(textures()), "textures in place")


def stage_check():
    missing = [rel for rel, *_ in textures() if not os.path.exists(full(rel))]
    print(f"{len(textures()) - len(missing)} of {len(textures())} .edds built")
    for rel in missing:
        print("missing", rel)
    xobs = [f"{REL}/{NAME}_{key}.xob" for key in all_models()]
    print(f"{sum(os.path.exists(full(x)) for x in xobs)} of {len(xobs)} .xob built")


# ---------------------------------------------------------------- materials and model settings
def number(v):
    return ("%.4f" % v).rstrip("0").rstrip(".")


def all_models():
    """The walls and the gate frames."""
    return {**export["models"], **export["variants"], **export["frames"], **export.get("chunks", {})}


def wood(layer="Wood"):
    return ref(f"{REL}/Data/{NAME}_Gate{layer}.emat")


def wood_emat(layer="Wood"):
    """The gate timber: `Wood` is the tiling side grain, `WoodEnd` the sawn ends (two unique cells, not tiling)."""
    return "\n".join(["MatPBRBasic {", ' SurfaceProperties "%s"' % WOOD_MAT,
                      ' BCRMap "%s"' % ref(f"{REL}/_Layers/DirtWallLayer_{layer}_BCR.edds"),
                      ' NMOMap "%s"' % ref(f"{REL}/_Layers/DirtWallLayer_{layer}_NMO.edds"),
                      " MetalnessScale 1.0", "}"])


# Base game scan "Metal_Rust_Coarse01": a real rusted-steel BCR and an NMO with pitting that carries metalness and AO.
IRON_BCR = "{C5EEAF752073C75C}Assets/_SharedData/Metal/ST_Metal_Rust_Coarse01_1m_BCR.edds"
IRON_NMO = "{FD3614E7F90495C2}Assets/_SharedData/Metal/ST_Metal_Rust_Coarse01_1m_NMO.edds"
IRON_TILING = 2.0      # the iron UVs repeat every 0.5 m and the scan covers 1 m: tiling 2 shows it 1:1 over 0.25 m
IRON_NORMAL = 1.8      # relief of the pitting and scale; the scan's own normal is shallow at this size


def iron():
    return ref(f"{REL}/Data/{NAME}_GateIron.emat")


IRON_BCR_2 = "{8CE83192FC9A6EBD}Assets/_SharedData/Metal/ST_Metal_Rust_Rough01_1m_BCR.edds"     # the weathering layer:
IRON_NMO_2 = "{B4308A0025ED3C23}Assets/_SharedData/Metal/ST_Metal_Rust_Rough01_1m_NMO.edds"     # deep red-brown pitted rust
IRON_MASK = "{2563D86FF583B1EF}Assets/_SharedData/DetailMask/ST_Metal_Rust_01_Mask1.edds"       # where it takes over
IRON_BREAKUP = "{AB46D26F5C81B5A4}Assets/_SharedData/DetailMask/ST_Noise_01_Mask1.edds"         # fine break-up of that edge


def iron_emat():
    """Forged iron on the gates: a coarse rust scan with one weathering layer (heavier rust) over it, blended by a
    tiling rust mask, so no two straps are rusted alike. MatPBR2Layers, the way the base game's rusted props do it."""
    tiling = ["  TilingU %s" % number(IRON_TILING), "  TilingV %s" % number(IRON_TILING), " }"]
    return "\n".join(["MatPBR2Layers {", ' BCRMap "%s"' % IRON_BCR, ' NMOMap "%s"' % IRON_NMO,
                      " NormalPower %s" % number(IRON_NORMAL), " Color 0.62 0.58 0.55 1", " MetalnessScale 1.0",
                      " RoughnessScale 1.0", " CavityFromAO 1",
                      " GlobalMapsUVTransform MatUVTransform {", *tiling,
                      ' MaskMap "%s"' % IRON_MASK, " MaskMapUVTransform MatUVTransform {", "  TilingU 1.3", "  TilingV 1.3", " }",
                      " MaskScale 1.0",
                      ' DetailMask "%s"' % IRON_BREAKUP, " DetailMaskSharpness 2", " DetailMaskOffset 0.1", " DetailMaskUVScale 4",
                      " Color2 0.85 0.72 0.65 1", ' BCRMap2 "%s"' % IRON_BCR_2, " NormalPower2 %s" % number(IRON_NORMAL),
                      ' NMOMap2 "%s"' % IRON_NMO_2, " RoughnessScale2 1.0", " MetalnessScale2 0.6",
                      " BCRMap2UVTransform MatUVTransform {", *tiling, "}"])


FACE_LAYERS = ("Mud", "Plates", "Stone", "Straw")
BROKEN_LAYERS = ("Broken", None, "Stone", "Straw")
PLASTER_LAYERS = ("Plaster", "Mud", "Stone", None)     # new render; the earth only shows where it is worn through


# 2026-12-27: colours of the new ground. The coarse earth stays (it hides the facets of the model). The net of dark crack lines
# (Plates, every 1 m) gave way to the even clay of the houses. The earth itself is the calmer MudSoft (make_mud_soft.py): in the
# engine the same crack and pebble showed at every joint, and the even patches stood out so much that every copy of a piece was seen.
# layer: (colour file, relief file, metres or None = as exported, colour factor, strength of the relief)
HOUSE = "Prefabs/Structures/AfghanHouses/_Layers/HouseLayer_"
SOFT = REL + "/_Layers/DirtWallLayer_MudSoft"
LOOK = {"Mud": (SOFT, SOFT, 2.0, (0.869, 0.902, 1.0), 0.6),
        "Plates": (HOUSE + "ClayEven", HOUSE + "ClayEven", 4.0, (0.835, 0.812, 0.792), 1.6),
        "Broken": (None, None, None, (0.884, 0.914, 1.0), 0.6),
        "Stone": (None, None, None, (1.0, 0.958, 0.969), 1.0),
        "Straw": (None, None, None, (0.845, 0.811, 1.0), 1.0)}

CRACK_STRENGTH = 0.6   # DetNormal_1/2: strength of the cracked-clay relief of the Mud and Plates layers (2026-12-15: toned down)


DIRT_OPACITY = 0.5     # was 0.8 (export.json): the dark runs sit at the same place on every copy of a piece
PIECES = ("LongL", "LongR", "LongBL", "LongBR", "ShortL", "ShortR", "ShortBL", "ShortBR", "RoundL", "RoundR", "XS", "XSB", "XSC", "XXS",
          "XXSF", "Gate", "GateWide")


def shift(key, version=0):
    """Every kind of piece starts its tiling layers at another spot, otherwise all joints show the same cut-out of the texture. The states
    of a piece (cracked, breached, rubble) share the spot, so nothing jumps when it is hit. V keeps to the courses of the earth (9 a tile)."""
    base = key.split("_")[0]
    n = PIECES.index(base) if base in PIECES else len(PIECES) + zlib.crc32(base.encode()) % 97
    return (0.17 + n * 0.381966 + version * 0.27) % 1, ((n * 4 + version * 2) % 9) / 9


def emat(key, layers, version=0):
    """Wall face and broken earth share the mask and the global maps, only the layers differ. `version`: another surface for the
    same model, with its own mask, dirt and offsets; the relief map stays."""
    own = f"{key}_V{version}" if version else key
    model = export["models"][key]
    lines = ["MatPBRMulti {", ' SurfaceProperties "%s"' % DIRT_MAT,
             ' MaskMap "%s"' % ref(f"{REL}/{NAME}_{own}_MASK.edds"),
             ' GlobalNMOMap "%s"' % ref(f"{REL}/{NAME}_{key}_NMO.edds"),
             ' VFXMap "%s"' % ref(f"{REL}/{NAME}_Flat_VFX.edds"),
             " DirtOpacity %s" % number(min(DIRT_OPACITY, export["dirt_opacity"])),
             " DirtLayerSharpness 1",
             " DirtColor %s 1" % " ".join(number(c) for c in export["dirt_color"]),
             " DirtRoughness 0.95",
             ' DirtBCRMap "%s"' % ref(f"{REL}/{NAME}_Dirt_BCR.edds"),
             ' DirtMaskMap "%s"' % ref(f"{REL}/{NAME}_{own}_DIRT.edds"),
             " DirtUVTransform MatUVTransform {", "  TilingU 1", "  TilingV 1", " }"]
    for i, layer in enumerate(layers, 1):
        if layer is None:
            continue
        nmo = (existing(CLIFF + "/_Layers/CliffLayer_StoneDark_NMO.edds") if layer == "Stone"
               else ref(f"{REL}/_Layers/DirtWallLayer_{layer}_NMO.edds"))
        if i > 1:
            lines.append(" Enabled_%d 1" % i)
        bcr = ref(f"{REL}/_Layers/DirtWallLayer_{layer}_BCR.edds")
        look = LOOK.get(layer, (None, None, None, (1, 1, 1), CRACK_STRENGTH if i <= 2 else 1.0))
        if look[0]:
            bcr, nmo = existing(look[0] + "_BCR.edds"), existing(look[1] + "_NMO.edds")
        tiling = number(model["atlas_m"] / (look[2] or export["tile_m"][layer]))
        lines += [" Color_%d %s 1" % (i, " ".join(number(c) for c in look[3]))]
        if look[4] != 1:
            lines.append(" DetNormal_%d %s" % (i, number(look[4])))
        lines += [
                  ' BCR_%d "%s"' % (i, bcr),
                  ' NMO_%d "%s"' % (i, nmo),
                  " UVTransform_%d MatUVTransform {" % i, "  TilingU " + tiling, "  TilingV " + tiling,
                  "  OffsetU " + number((shift(key, version)[0] + 0.29 * i) % 1), "  OffsetV " + number(shift(key, version)[1]), " }"]
    return "\n".join(lines + ["}"])


def xob_meta(key):
    model = all_models()[key]
    rel = f"{REL}/{NAME}_{key}.xob"
    x = renamed(STAIRS + "/Stairs_DesertStone_01.xob.meta", rel)
    assigns = ""
    for slot in model["slots"]:
        kind = slot.rstrip("0123456789")
        if kind == "Timber":
            material = wood()
        elif kind == "TimberEnd":
            material = wood("WoodEnd")
        elif kind == "Iron":
            material = iron()
        else:
            material = ref(f"{REL}/Data/{NAME}_{model.get('base', key)}{'_Broken' if kind == 'Broken' else ''}.emat")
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


def write_model_meta(key):
    """Written once, and again when a rebuild changed the model's slots: an FBX that lost a slot its meta still
    names makes Workbench stop in a dialog."""
    xob, text = xob_meta(key)
    named = lambda t: sorted(re.findall(r'SourceMaterial "([^"]+)"', t))
    write(xob + ".meta", text, keep=os.path.exists(full(xob + ".meta")) and named(read(xob + ".meta")) == named(text))


def stage_materials():
    for rel, *_ in textures():
        assert os.path.exists(full(rel)), "texture not built yet: " + rel
    meta_template = STAIRS + "/Data/Stairs_DesertStone_01.emat.meta"
    for layer in ("Wood", "WoodEnd"):
        rel = f"{REL}/Data/{NAME}_Gate{layer}.emat"
        write(rel, wood_emat(layer))
        write(rel + ".meta", renamed(meta_template, rel), keep=True)
    rel = f"{REL}/Data/{NAME}_GateIron.emat"
    write(rel, iron_emat())
    write(rel + ".meta", renamed(meta_template, rel), keep=True)
    for key in [*export["frames"], *export["variants"]]:
        write_model_meta(key)
    for key in export["models"]:
        wanted = [("", PLASTER_LAYERS if key.startswith("Plaster") else FACE_LAYERS)]
        if any(slot.startswith("Broken") for slot in export["models"][key]["slots"]):
            wanted.append(("_Broken", BROKEN_LAYERS))
        for suffix, layers in wanted:
            rel = f"{REL}/Data/{NAME}_{key}{suffix}.emat"
            write(rel, emat(key, layers))
            write(rel + ".meta", renamed(meta_template, rel), keep=True)
        for v in VERSIONS if key in STANDING else ():
            rel = f"{REL}/Data/{NAME}_{key}_V{v}.emat"
            write(rel, emat(key, FACE_LAYERS, v))
            write(rel + ".meta", renamed(meta_template, rel), keep=True)
        write_model_meta(key)
    # the gate's lintel used the stairs' brown wood before it had its own
    gate = f"{REL}/{NAME}_Gate.xob.meta"
    old = read(gate)
    new = re.sub(r'AssignedMaterial "[^"]*Stairs_DesertStone_01_Wood\.emat"', 'AssignedMaterial "%s"' % wood(), old)
    if new != old:
        write(gate, new)


def fallen_model(key):
    """The model of the fallen door: the leaf's FBX under another name, with its colliders on the dynamic layer
    (the leaf itself is a static building part, and a static layer does not fall onto the terrain)."""
    xob, text = xob_meta(key)
    new = xob.replace(f"{NAME}_{key}.xob", f"{NAME}_{key}_Fallen.xob")
    text = re.sub(r'(Name )"\{[0-9A-F]+\}[^"]*"', lambda m: '%s"{%s}%s"' % (m.group(1), guid(new), new), text, count=1)
    text = text.replace('LayerPreset "BuildingFireView"', 'LayerPreset "PropFireView"')
    count = iter(range(40))
    text = re.sub(r'(TXOCommonClass )"\{[0-9A-F]+\}"', lambda m: '%s"{%s}"' % (m.group(1), guid(f"{new}:txo{next(count)}")), text)
    text = re.sub(r'MaterialAssignClass "\{[0-9A-F]+\}" \{\n(\s+)SourceMaterial "([^"]+)"',
                  lambda m: 'MaterialAssignClass "{%s}" {\n%sSourceMaterial "%s"' % (guid(f"{new}:{m.group(2)}"), m.group(1), m.group(2)), text)
    write(new + ".meta", text, keep=False)
    src = f"{WORK}/engine/{NAME}_{key}_Fallen.fbx"      # export_gates.py: the same leaf, collider inset at the side edges
    if not os.path.exists(src):
        src = f"{WORK}/engine/{NAME}_{key}.fbx"
    copy(src, full(f"{REL}/{NAME}_{key}_Fallen.fbx"))


def chunk_prefab(ckey, model, width):
    """One piece of a broken leaf: a free rigid body, the mass its share of the leaf's mass."""
    rel = f"{REL}/{NAME}_{ckey}.et"
    xob = ref(f"{REL}/{NAME}_{ckey}.xob")
    mass = max(6, round(DOOR_KG_PER_M * width * model["share"]))
    body = """GenericEntity {
 ID "0000000000000001"
 components {
  MeshObject "{%s}" {
   Object "%s"
  }
  RigidBody "{%s}" {
   Mass %d
   ResponseIndex "MediumDestructible"
   ModelGeometry 1
   Static 0
  }
  RplComponent "{%s}" {
   Enabled 1
  }
 }
}
""" % (guid(rel + ":mesh"), xob, guid(rel + ":body"), mass, guid(rel + ":rpl"))
    write(rel, body, keep=False)
    write(rel + ".meta", renamed("Prefabs/Structures/Mosque_01.et.meta", rel), keep=True)
    print("piece prefab:", ref(rel), mass, "kg")


def stage_chunks():
    """The pieces of the three leaves: metas and prefabs first, then the door prefabs that spawn them, the FBX last."""
    for ckey, model in export["chunks"].items():
        xob, text = xob_meta(ckey)
        write(xob + ".meta", text.replace('LayerPreset "BuildingFireView"', 'LayerPreset "PropFireView"'), keep=False)
        chunk_prefab(ckey, model, export["doors"][model["door"]]["width"])
    for key in export["doors"]:
        door_prefab(key)
    for ckey in export["chunks"]:
        copy(f"{WORK}/engine/{NAME}_{ckey}.fbx", full(f"{REL}/{NAME}_{ckey}.fbx"))


def stage_doors():
    for key in export["doors"]:
        fallen_model(key)          # metas first, the FBX last (it is imported as soon as it is there)
        door_prefab(key)


def stage_iron():
    """Only the gate iron: its material, and every xob.meta whose Iron slot still points to another material."""
    meta_template = STAIRS + "/Data/Stairs_DesertStone_01.emat.meta"
    rel = f"{REL}/Data/{NAME}_GateIron.emat"
    write(rel, iron_emat())
    write(rel + ".meta", renamed(meta_template, rel), keep=True)
    for key in all_models():
        path = full(f"{REL}/{NAME}_{key}.xob.meta")
        if not os.path.exists(path):
            continue
        old = read(f"{REL}/{NAME}_{key}.xob.meta")
        new = re.sub(r'(SourceMaterial "[^"]*_Iron"\n\s*AssignedMaterial ")[^"]*"', lambda m: m.group(1) + iron() + '"', old)
        if new != old:
            write(f"{REL}/{NAME}_{key}.xob.meta", new)
            print("iron material set:", key)


def stage_models():
    for key in all_models():
        assert os.path.exists(full(f"{REL}/{NAME}_{key}.xob.meta")), "run materials first"
        copy(f"{WORK}/engine/{NAME}_{key}.fbx", full(f"{REL}/{NAME}_{key}.fbx"))
    print(len(all_models()), "FBX in place")


# ---------------------------------------------------------------- prefabs
def prefab(name, key, extra="", child="", keep=True):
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
    write(rel, body, keep=keep)
    write(rel + ".meta", renamed("Prefabs/Structures/Mosque_01.et.meta", rel), keep=True)
    print("prefab:", ref(rel))


def gate_children(name, frame, centre, leaves):
    """The frame model and the door leaves of a gate as child entities. `leaves`: (prefab ref, x, yaw degrees)."""
    rel = f"{REL}/{NAME}_{name}.et"
    text = """ {
  GenericEntity : "%s" {
   ID "%s"
   components {
    Hierarchy "{%s}" {
    }
   }
   coords %s 0 0
  }
""" % (ref(f"{REL}/{NAME}_{frame}.et"), guid(rel + ":frame"), guid(f"{REL}/{NAME}_{frame}.et:hierarchy"), number(centre))
    for i, (door, x, yaw) in enumerate(leaves):
        suffix = ":door" if i == 0 else f":door{i}"
        text += """  GenericEntity : "%s" {
   ID "%s"
   components {
    Hierarchy "{7642683606C70747}" {
    }
   }
   coords %s 0 0
%s  }
""" % (door, guid(rel + suffix), number(x), ("   angles 0 %d 0\n" % yaw) if yaw else "")
    return text + " }\n"


DOOR_BASE = "{F1793FE006FDF888}Prefabs/Structures/BuildingParts/Doors/Door_Base.et"
DESTRUCTION_BASE = "{76DA308CC9E2AB84}Prefabs/Props/Core/DestructionMultiPhase_Base.ct"
DOOR_SOUND = "{D64CF85EF22F639F}Sounds/Structures/_ShaderData/Doors/Structures_Gate_Wooden_Large_MetalHandle.acp"


def door_prefab(key):
    """A wooden leaf on the base game's door prefab: DoorComponent turns the whole entity about its origin (the
    hinge), AngleRange -90 for a leaf that runs to +X; the right leaf of the vehicle gate is turned round in the gate
    prefab and opens the other way round (+90), as the base game's DoorSets do."""
    rel = f"{REL}/{NAME}_{key}.et"
    xob = ref(f"{REL}/{NAME}_{key}.xob")
    rel_fallen = f"{REL}/{NAME}_{key}_Fallen.et"
    fallen = ref(rel_fallen)
    width = export["doors"][key]["width"]
    angle = 90 if key == "Door_WideR" else -90
    handle = number(width - 0.12)
    points = "".join("""    SoundPointEventInfo "{%s}" {
     Offset %s 1.2 0
%s    }
""" % (guid(f"{rel}:sound{i}"), handle, ev) for i, ev in enumerate(
        ("", "     Event SOUND_OPEN_FINISH\n", "     Event SOUND_CLOSE_START\n", "     Event SOUND_CLOSE_FINISH\n")))
    points += """    SoundPointEventInfo "{%s}" {
     Offset 0 1.2 0
     Event SOUND_MOVEMENT
    }
""" % guid(f"{rel}:sound4")
    body = """GenericEntity : "%s" {
 ID "0000000000000001"
 components {
  DoorComponent "{221C667A9F7D4B69}" {
   SoundFilename "%s"
   SoundPoints {
%s   }
   AngleRange %d
  }
  MeshObject "{309366462BDAFB24}" {
   Object "%s"
  }
  NavmeshCustomLinkComponent "{559E7AC91AFA25BA}" {
   LinkType NavmeshDoorLink "{559E7AC9151D5867}" {
    "Navmesh setting presets" {
     NavmeshCustomLinkSetting "{5C90F7CD794C3D21}" {
      BeginPoint %s 0 -1.5
      EndPoint %s 0 1.5
     }
    }
   }
  }
  RigidBody "{309366462BDAFB2D}" {
   ResponseIndex "SmallDestructible"
  }
  SCR_DestructionMultiPhaseComponent "{%s}" : "%s" {
   Enabled 1
   m_fBaseHealth 3000
   m_fDamageThresholdMaximum 30000
   m_DestroySpawnObjects {
    GZ_FallenDoorSpawnable "{%s}" {
     m_Prefabs {
      "%s"
     }
     m_fDamageToImpulse 0.05
     m_fRandomVelocityLinear 0.25
     m_fRandomVelocityAngular 20
    }
   }
   m_eMaterialSoundType BREAK_WOOD_SOLID
  }
  ActionsManagerComponent "{F32B667C3C823800}" {
   ActionContexts {
    UserActionContext "{50888D37F529F720}" {
     Position PointInfo "{50888D37F0EB77E0}" {
      Offset %s 1.2 0
     }
    }
   }
  }
 }
}
""" % (DOOR_BASE, DOOR_SOUND, points, angle, xob, number(width / 2), number(width / 2), guid(rel + ":destruction"),
       DESTRUCTION_BASE, guid(rel + ":debris"), fallen, handle)
    pieces = chunk_keys(key)
    if pieces:                  # the leaf breaks into its pieces (export_door_chunks.py)
        entries = "".join('      "%s"\n' % ref(f"{REL}/{NAME}_{c}.et") for c in pieces)
        assert '      "%s"\n' % fallen in body
        body = body.replace('      "%s"\n' % fallen, entries)
        offsets = "".join('      "%s"\n' % " ".join(number(v) for v in export["chunks"][c]["offset"]) for c in pieces)
        body = body.replace("     m_fRandomVelocityAngular 20\n",
                            "     m_fRandomVelocityAngular 20\n     m_bChunks 1\n     m_PieceOffsets {\n%s     }\n" % offsets)
    elif key in SCRIPTED_FALL:
        body = body.replace("     m_fRandomVelocityAngular 20\n", "     m_fRandomVelocityAngular 20\n     m_bScriptedFall 1\n")
    write(rel, body, keep=False)
    write(rel + ".meta", renamed("Prefabs/Structures/Mosque_01.et.meta", rel), keep=True)
    print("door prefab:", ref(rel))
    fallen_prefab(key, rel_fallen, ref(f"{REL}/{NAME}_{key}_Fallen.xob"), width)


def chunk_keys(door):
    """The pieces a leaf breaks into: Door_Wood -> Wood_Chunk0..."""
    return [k for k, m in export.get("chunks", {}).items() if m["door"] == door]


# the wide gate's leaves jammed against the frame when simulated: GZ_FallenDoorFall tips them over by script, so
# their fallen model is a static body
SCRIPTED_FALL = ("Door_WideL", "Door_WideR")
DOOR_KG_PER_M = 74      # 4.4 cm of weathered oak planks over 2.3 m (650 kg/m3), plus battens, brace and iron


def fallen_prefab(key, rel, xob, width):
    """What is left when a leaf is destroyed: the same model as a free rigid body that falls to the ground and stays
    there (the debris of the base game is deleted after 5-10 s). Mass from the real volume of the planks, so it
    topples and lands like a door would; the centre of mass comes from the collider boxes."""
    body = """GenericEntity {
 ID "0000000000000001"
 components {
  MeshObject "{%s}" {
   Object "%s"
  }
  RigidBody "{%s}" {
   Mass %d
   ResponseIndex "MediumDestructible"
   ModelGeometry 1
   Static %d
  }
  RplComponent "{%s}" {
   Enabled 1
  }
 }
}
""" % (guid(rel + ":mesh"), xob, guid(rel + ":body"), round(DOOR_KG_PER_M * width), 1 if key in SCRIPTED_FALL else 0, guid(rel + ":rpl"))
    write(rel, body, keep=False)
    write(rel + ".meta", renamed("Prefabs/Structures/Mosque_01.et.meta", rel), keep=True)
    print("fallen door prefab:", ref(rel))


PLAIN_STATES = ("Breached", "Rubble")           # models of the walls that have no damage ladder: base_<state>
HALF_STATES = ("Cracked", "BreachedA", "BreachedB", "Rubble")   # the halves: standing -> cracked -> breached (A or B) -> rubble
SPLIT_STATES = ("Cracked", "BreachedA", "BreachedB", "Rubble")   # the columns: two crumbled states instead of the old Breached
SKIP_FIRST = 0.4                                # chance that the first blast skips Cracked and opens a breach at once
ALT_PHASE = 3                                   # phase index of the alternative breach (B), see GZ_TunnelCollapseComponent


def destruction(name, models, alternative=False):
    """One blast, one state: standing -> (cracked) -> breached -> rubble. Only explosives count.
    `models` are the model keys of the phases in order; with `alternative`, the third one is a second breach that
    the component picks at random instead of the second."""
    rel = f"{REL}/{NAME}_{name}.et"
    phases = "".join("""    SCR_DamagePhaseData "{%s}" {
     m_fPhaseHealth 100000
     m_PhaseModel "%s"
    }
""" % (guid(f"{rel}:phase{i}:{key}"), ref(f"{REL}/{NAME}_{key}.xob")) for i, key in enumerate(models, 1))
    branch = "   m_iAlternativePhase %d\n   m_fAlternativeChance 0.5\n" % ALT_PHASE if alternative else ""
    if alternative:                                 # breaches together with its neighbours: BreachedA/B are picked by side
        from refine_rubble import foot_of
        base = models[0].split("_")[0]
        body, stub = export["models"][base]["body_m"], base == "XXS"
        branch += "   m_fWallLength %s\n   m_fWallSlopeFoot %s\n   m_fWallOverlap %s\n" % (
            number(body), number(round(foot_of(body, 0.05 if stub else 0.25), 3)), number(0.1 if stub else 0.5))
    first = "   m_fSkipFirstChance %s\n" % number(SKIP_FIRST) if len(models) > 2 else ""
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
%s%s   m_fDamageThresholdMaximum 5000000
   m_bDigWhenLast 0
   m_fCollapseWoodChance 0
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
""" % (guid(rel + ":destruction"), first, branch, guid(rel + ":particle"), PARTICLE, phases)


def versions(name, key):
    """Copies of the piece in one wall get different surfaces (GZ_WallVariantComponent; compile it before this prefab is loaded,
    Workbench drops components it does not know)."""
    if key not in STANDING:
        return ""
    data = f"{REL}/Data/{NAME}_{key}"
    listed = "".join('    "%s"\n' % ref(f"{data}_V{v}.emat") for v in VERSIONS)
    return """  GZ_WallVariantComponent "{%s}" {
   m_sMaterial "%s"
   m_aVersions {
%s   }
  }
""" % (guid(f"{REL}/{NAME}_{name}.et:versions"), ref(data + ".emat"), listed)


SPLIT = ("XS", "XSB", "XSC", "XXS")                     # one piece, cracked + two crumbled states


def stage_prefabs():
    for key in all_models():
        assert os.path.exists(full(f"{REL}/{NAME}_{key}.xob")), "model not built yet: " + key
    for name in WALLS:
        if name in HALVES:
            states = HALF_STATES
        elif name in SPLIT:
            states = SPLIT_STATES
        else:
            states = None
        extra = (destruction(name, [f"{name}_{s}" for s in states], True) if states
                 else destruction(name, [f"{name}_{s}" for s in PLAIN_STATES]))
        prefab(name, name, extra=extra + versions(name, name), keep=False)
    for name, model in export["variants"].items():       # turned walls blow open like the wall they came from
        base = model["base"]
        states = SPLIT_STATES if base in SPLIT else PLAIN_STATES
        prefab(name, name, extra=destruction(name, [f"{base}_{s}" for s in states], base in SPLIT) + versions(name, base),
               keep=False)
    for key in export["frames"]:
        if key.startswith("Door_"):
            door_prefab(key)
        elif not key.endswith("_Bounds"):
            prefab(key, key)
    for name, (door, frame) in DOORS.items():
        if door is None:                                  # our own wooden door
            door = ref(f"{REL}/{NAME}_Door_Wood.et")
        centre = export["gate_centre_x"]
        prefab(name, "Gate", child=gate_children(name, frame, centre, [(door, centre + export["door_x"][name], 0)]))
    if "GateWide" in export["models"]:                    # the vehicle gate: two leaves hinged on the posts
        centre = export["gate_centre"]["GateWide"]
        pivot = export["wide_pivot"]
        leaves = [(ref(f"{REL}/{NAME}_Door_WideL.et"), centre + pivot, 0),
                  (ref(f"{REL}/{NAME}_Door_WideR.et"), centre - pivot, 180)]
        prefab("GateWide", "GateWide", child=gate_children("GateWide", "GateFrame_Wide", centre, leaves))


# ---------------------------------------------------------------- wall generator
GENERATOR = "Prefabs/WEGenerators/Walls/GZ_WG_DirtWall.et"
GENERATOR_PLASTER = "Prefabs/WEGenerators/Walls/GZ_WG_DirtWallPlaster.et"
# LongC (brick top, stepped like battlements) was dropped for good: its files are in staging/dirt_walls/discarded/
GROUPS = (                              # the longest group that still fits is used, then a wall by weight
    (("LongL", 1), ("LongR", 1), ("LongBL", 1), ("LongBR", 1), ("RoundL", 1), ("RoundR", 1)),
    (("ShortL", 1), ("ShortR", 1), ("ShortBL", 1), ("ShortBR", 1)),
    (("XS", 1), ("XSB", 1), ("XSC", 1)),
    (("XXS", 1), ("XXSF", 1)))           # the filler for the last gap
JOINT = 0.5            # m neighbouring walls run into each other
OVERSHOOT = 1.0        # m of length a segment may be given beyond its end, so no big gap stays at the corner


def stage_generator():
    write_generator(GENERATOR, GROUPS)


def write_generator(path, wall_groups):
    GENERATOR = path
    groups = ""
    for i, group in enumerate(wall_groups):
        pairs = ""
        for name, weight in group:
            model = all_models()[name]
            joint = 0.1 if name.startswith("XXS") else JOINT      # the stub fills the last gap: it must not sink into its neighbours
            padding = model["body_m"] - joint - (model["max"][0] - model["min"][0])   # step = body - joint
            pairs += ('    WallWeightPair "{%s}" {\n     m_sWallAsset "%s"\n     m_fWeight %s\n     m_fPostPadding %s\n    }\n'
                      % (guid(f"{GENERATOR}:{name}"), ref(f"{REL}/{NAME}_{name}.et"), weight, number(padding)))
        groups += ('  WallLengthGroup "{%s}" {\n   m_aWallPrefabs {\n%s   }\n  }\n' % (guid(f"{GENERATOR}:group{i}"), pairs))
    write(GENERATOR, """WallGeneratorEntity : "{679C24CA52C90674}Prefabs/WEGenerators/Walls/WG_WallGenerator_base.et" {
 ID "62D953462FF83896"
 m_bEnableMiddleObject 0
 m_bEnableFirstObject 0
 m_bEnableLastObject 0
 m_aWallGroups {
%s }
 m_fOvershoot %s
}
""" % (groups, number(OVERSHOOT)), keep=True)
    write(GENERATOR + ".meta", renamed("Prefabs/WEGenerators/Walls/GZ_WG_ClayWall.et.meta", GENERATOR), keep=True)
    print("generator:", ref(GENERATOR))


{"textures": stage_textures, "check": stage_check, "materials": stage_materials, "iron": stage_iron, "doors": stage_doors, "chunks": stage_chunks,
 "models": stage_models, "prefabs": stage_prefabs,
 "generator": stage_generator}[STAGE]()
json.dump(guids, open(guid_file, "w"), indent=1)

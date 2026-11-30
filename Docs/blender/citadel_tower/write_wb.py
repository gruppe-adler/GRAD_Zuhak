"""Engine files for CitadelTower_01: texture metas, emats, xob.meta and the prefab.

    python write_wb.py

Run after export_engine.py. GUIDs are kept in guids.json, so a rerun does not break references.
Emats are rewritten from the build report on every run (tune them there, or stop rerunning this once
they are tuned in Workbench); metas and the prefab are only written when missing.
Afterwards build the .tif and .fbx resources in Workbench (Resource Manager, or wb_resources rebuild).
"""
import json, os, random, re

import numpy as np
from PIL import Image

NAME = "CitadelTower_01"
HERE = os.path.dirname(os.path.abspath(__file__))
ADDON = os.path.normpath(os.path.join(HERE, "..", "..", ".."))
REL = "Prefabs/Structures/" + NAME
DIR = os.path.join(ADDON, *REL.split("/"))
CLIFF_LAYERS = "Prefabs/Rocks/Cliffs/_Layers"
OWN_LAYER_META = {"BCR": CLIFF_LAYERS + "/CliffLayer_RockPorous_BCR.edds.meta",
                  "NMO": CLIFF_LAYERS + "/CliffLayer_RockPorous_NMO.edds.meta"}
# Switches, for testing. Both were turned off while chasing faults that turned out to come from textures
# that had failed to load (Workbench opened before they were built, 2026-11-30).
DIRT = True
GLOBAL_NMO = True
AO_FLOOR = 0.3          # lifts the few bake misses that came out black
STONE = "{D745FD8FC67DB26A}Common/Materials/Game/stone.gamemat"
WOOD = "{EA270CE454C419FD}Common/Materials/Game/wood.gamemat"

guid_file = os.path.join(HERE, "guids.json")
guids = json.load(open(guid_file)) if os.path.exists(guid_file) else {}


def new_guid():
    return "%016X" % random.getrandbits(64)


def guid(key):
    if key not in guids:
        guids[key] = new_guid()
    return guids[key]


def ref(rel):
    return "{%s}%s" % (guid(rel), rel)


def read(rel):
    return open(os.path.join(ADDON, *rel.split("/")), encoding="utf-8").read()


def write(rel, text, keep=False):
    path = os.path.join(ADDON, *rel.split("/"))
    if keep and os.path.exists(path):
        print("kept   ", rel)
        return
    os.makedirs(os.path.dirname(path), exist_ok=True)
    open(path, "w", encoding="utf-8", newline="\n").write(text)
    print("written", rel)


def renamed(template, rel):
    """A meta file copied from an existing one, pointing at a new resource."""
    return re.sub(r'Name "\{[0-9A-F]+\}[^"]*"', lambda m: 'Name "%s"' % ref(rel), read(template), count=1)


def layer(stem, kind):
    if stem.startswith("CitadelTower"):               # own layer: meta written on first use
        rel = "%s/_Layers/%s_%s.edds" % (REL, stem, kind)
        assert os.path.exists(os.path.join(ADDON, *rel.split("/"))[:-5] + ".tif"), rel
        write(rel + ".meta", renamed(OWN_LAYER_META[kind], rel), keep=True)
        return ref(rel)
    rel = "%s/%s_%s.edds" % (CLIFF_LAYERS, stem, kind)
    return re.search(r'Name "(\{[0-9A-F]+\}[^"]*)"', read(rel + ".meta")).group(1)


# ---------------------------------------------------------------- two flat helper maps for the dirt layer
# dirt colour comes from DirtColor alone; VFX red = 0.5 with sharpness 1 makes the dirt mask exactly
# DirtOpacity x DirtMaskMap (shader: clamp((lerp(-S, 1, VFX.r) + S * mask) * opacity))
def flat(tag, rgba, size=16):
    path = os.path.join(DIR, "%s_%s.tif" % (NAME, tag))
    Image.fromarray(np.full((size, size, 4), rgba, np.uint8), "RGBA").save(path, compression="tiff_lzw")


def occlusion(part):
    """The bake's occlusion (NMO alpha) as a map of its own; the engine reads the red channel."""
    source = Image.open(os.path.join(DIR, "%s_%s_NMO.tif" % (NAME, part))).getchannel("A")
    ao = np.array(source.resize((2048, 2048), Image.LANCZOS), np.float32) / 255.0
    ao = (np.maximum(ao, AO_FLOOR) * 255 + 0.5).astype(np.uint8)
    Image.fromarray(np.dstack([ao, ao, ao]), "RGB").save(os.path.join(DIR, "%s_%s_AO.tif" % (NAME, part)),
                                                        compression="tiff_lzw")


Image.MAX_IMAGE_PIXELS = None
occlusion("Wall")
occlusion("Base")
flat("Dirt_BCR", (255, 255, 255, 255))
flat("Flat_VFX", (128, 0, 0, 255))

# ---------------------------------------------------------------- texture metas
TEMPLATES = {
    "colour": CLIFF_LAYERS + "/CliffLayer_RockPorous_BCR.edds.meta",
    "normal": "Prefabs/Rocks/Cliffs/Stairs_DesertStone_01/Stairs_DesertStone_01_NMO.edds.meta",
    "mask": "Prefabs/Rocks/Cliffs/Stairs_DesertStone_01/Stairs_DesertStone_01_MASK.edds.meta",
}
TEXTURES = {"Wall_NMO": "normal", "Base_NMO": "normal", "Bark_NMO": "normal", "WoodEnd_NMO": "normal",
            "Wall_MASK": "mask", "Base_MASK": "mask", "Wall_DirtMASK": "mask", "Base_DirtMASK": "mask",
            "Flat_VFX": "mask", "Wall_AO": "mask", "Base_AO": "mask", "Bark_BCR": "colour", "WoodEnd_BCR": "colour", "Dirt_BCR": "colour"}


def tex(tag):
    return ref("%s/%s_%s.edds" % (REL, NAME, tag))


for tag, kind in TEXTURES.items():
    assert os.path.exists(os.path.join(DIR, "%s_%s.tif" % (NAME, tag))), tag
    rel = "%s/%s_%s.edds" % (REL, NAME, tag)
    write(rel + ".meta", renamed(TEMPLATES[kind], rel), keep=True)

# ---------------------------------------------------------------- materials
report = json.load(open(os.path.join(DIR, NAME + "_report.json")))
EMAT_META = "Prefabs/Rocks/Cliffs/Stairs_DesertStone_01/Data/Stairs_DesertStone_01.emat.meta"


def number(v):
    return ("%.3f" % v).rstrip("0").rstrip(".")


def multi(part):
    dirt = report["dirt"]
    lines = ["MatPBRMulti {", ' SurfaceProperties "%s"' % STONE, ' MaskMap "%s"' % tex(part + "_MASK")]
    if GLOBAL_NMO:
        lines.append(' GlobalNMOMap "%s"' % tex(part + "_NMO"))
    else:
        lines += [" UseGlobAOOnly 1", ' GlobalAOMap "%s"' % tex(part + "_AO")]
    if DIRT:
        lines += [' VFXMap "%s"' % tex("Flat_VFX"),
                  " DirtOpacity %s" % number(dirt["DirtOpacity"]),
                  " DirtLayerSharpness 1",
                  " DirtColor %s 1" % " ".join(number(c) for c in dirt["DirtColor_linear"]),
                  " DirtRoughness 0.95",
                  ' DirtBCRMap "%s"' % tex("Dirt_BCR"),
                  ' DirtMaskMap "%s"' % tex(part + "_DirtMASK"),
                  " DirtUVTransform MatUVTransform {", "  TilingU 1", "  TilingV 1", " }"]
    for i, l in enumerate(report["tiling"][part], 1):
        if i > 1:
            lines.append(" Enabled_%d 1" % i)
        lines += [" Color_%d %s 1" % (i, " ".join(number(c) for c in l["tint_linear"])),
                  ' BCR_%d "%s"' % (i, layer(l["layer"], "BCR")),
                  ' NMO_%d "%s"' % (i, layer(l["layer"], "NMO")),
                  " DetNormal_%d %s" % (i, number(report["det_normal"])),
                  " UVTransform_%d MatUVTransform {" % i,
                  "  TilingU %s" % number(l["tiling"]), "  TilingV %s" % number(l["tiling"])]
        if l["rotation"]:
            lines.append("  Rotation %s" % number(l["rotation"]))
        lines.append(" }")
    return "\n".join(lines + ["}"])


def wood(part):
    return "\n".join(["MatPBRBasic {", ' SurfaceProperties "%s"' % WOOD,
                      ' BCRMap "%s"' % tex(part + "_BCR"),
                      ' NMOMap "%s"' % tex(part + "_NMO"), "}"])


MATERIALS = {"Wall": multi("Wall"), "Base": multi("Base"), "Bark": wood("Bark"), "WoodEnd": wood("WoodEnd")}
# the wall is split into three material slots for the engine's 16-bit section size; B and C are copies
for part in ("WallB", "WallC"):
    MATERIALS[part] = MATERIALS["Wall"]
for part, text in MATERIALS.items():
    rel = "%s/Data/%s_%s.emat" % (REL, NAME, part)
    write(rel, text)
    write(rel + ".meta", renamed(EMAT_META, rel), keep=True)

# ---------------------------------------------------------------- model import settings
xob_rel = "%s/%s.xob" % (REL, NAME)
template = "Prefabs/Rocks/Cliffs/Stairs_DesertStone_01/Stairs_DesertStone_01.xob.meta"
x = renamed(template, xob_rel)
assigns = "".join('    MaterialAssignClass "{%s}" {\n     SourceMaterial "%s_%s"\n     AssignedMaterial "%s"\n    }\n'
                  % (new_guid(), NAME, part, ref("%s/Data/%s_%s.emat" % (REL, NAME, part))) for part in MATERIALS)


def geometry(name, surface):
    return ('    GeometryParam %s {\n     LayerPreset "BuildingFireView"\n     SurfaceProperties {\n      "%s"\n'
            "     }\n     Mass 0\n     Margin 0\n    }\n" % (name, surface))


shapes = geometry("UTM_%s_Wall" % NAME, STONE) + geometry("UTM_%s_Base" % NAME, STONE) \
    + "".join(geometry("UCX_%s_Beam%02d" % (NAME, i), WOOD) for i in range(9))
a, b = x.index("   MaterialAssigns {"), x.index("   Common TXOCommonClass")
x = x[:a] + "   MaterialAssigns {\n" + assigns + "   }\n   MeshParams {\n    MeshParam %s {\n    }\n   }\n" % NAME \
    + "   GeometryParams {\n" + shapes + "   }\n" + x[b:]
x = re.sub(r'(TXOCommonClass )"\{[0-9A-F]+\}"', lambda m: '%s"{%s}"' % (m.group(1), new_guid()), x)
assert "Stairs" not in x
write(xob_rel + ".meta", x, keep=True)

# an existing xob.meta (Workbench may have changed it) only gets the material slots it is missing
current = read(xob_rel + ".meta")
missing = "".join(
    '    MaterialAssignClass "{%s}" {\n     SourceMaterial "%s_%s"\n     AssignedMaterial "%s"\n    }\n'
    % (new_guid(), NAME, part, ref("%s/Data/%s_%s.emat" % (REL, NAME, part)))
    for part in MATERIALS if 'SourceMaterial "%s_%s"' % (NAME, part) not in current)
if missing:
    at = current.index("   }\n   MeshParams {")
    write(xob_rel + ".meta", current[:at] + missing + current[at:])

# ---------------------------------------------------------------- prefab
et_rel = "Prefabs/Structures/%s.et" % NAME
write(et_rel, """GenericEntity {
 ID "%s"
 components {
  MeshObject "{%s}" {
   Object "%s"
  }
  RigidBody "{%s}" {
   LayerPreset "BuildingFireView"
   SimState Collision
   ModelGeometry 1
  }
 }
 coords 0 0 0
}""" % (guid("et-entity"), guid("et-mesh"), ref(xob_rel), guid("et-body")), keep=True)
write(et_rel + ".meta", renamed("Prefabs/Structures/Mosque_01.et.meta", et_rel), keep=True)

json.dump(guids, open(guid_file, "w"), indent=1)
print("prefab:", ref(et_rel))

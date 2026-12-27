"""Engine files for Mosque_01 v5: texture metas, emats and the new material slots in Mosque_01.xob.meta.

    python mosque_v5_write_wb.py textures     # then build every listed .tif in Workbench
    python mosque_v5_write_wb.py materials    # only once all .edds exist: a failed load stays white for the session

GUIDs are kept in mosque_v5_guids.json; existing metas are never overwritten. Emats are rewritten on every run.
"""
import json, os, random, re, sys

from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
ADDON = os.path.normpath(os.path.join(HERE, "..", ".."))
REL = "Prefabs/Structures/Mosque_01"
STONE = "{D745FD8FC67DB26A}Common/Materials/Game/stone.gamemat"
TEMPLATES = {"colour": REL + "/_Layers/MosqueV5Layer_Plaster_BCR.edds.meta",
             "normal": REL + "/Mosque_01_v5_Plaster_NMO.edds.meta",
             "layer_normal": REL + "/_Layers/MosqueV5Layer_Plaster_NMO.edds.meta",
             "mask": REL + "/Mosque_01_v5_Plaster_MASK.edds.meta"}
EMAT_META = REL + "/Data/Mosque_01_Plaster.emat.meta"
SHARP_BANDS = ("Plaster", "Trim", "Interior")          # mask red is a painted course with a hard edge there
NO_DIRT = ("Interior", "Floor")

guid_file = os.path.join(HERE, "mosque_v5_guids.json")
guids = json.load(open(guid_file)) if os.path.exists(guid_file) else {}
report = json.load(open(os.path.join(ADDON, REL, "Mosque_01_v5_report.json")))


def path(rel):
    return os.path.join(ADDON, *rel.split("/"))


def read(rel):
    return open(path(rel), encoding="utf-8").read()


def write(rel, text):
    open(path(rel), "w", encoding="utf-8", newline="\n").write(text)


def new_guid():
    return "%016X" % random.getrandbits(64)


def ref(rel):
    """{GUID}path of a resource: from its meta if it has one, else a GUID kept in the json."""
    if os.path.exists(path(rel + ".meta")):
        return re.search(r'Name "(\{[0-9A-F]+\}[^"]*)"', read(rel + ".meta")).group(1)
    if rel not in guids:
        guids[rel] = new_guid()
    return "{%s}%s" % (guids[rel], rel)


def meta(rel, template):
    if os.path.exists(path(rel + ".meta")):
        return False
    name = ref(rel)
    write(rel + ".meta", re.sub(r'Name "\{[0-9A-F]+\}[^"]*"', lambda m: 'Name "%s"' % name, read(template), count=1))
    return True


SHARED = {"PlasterOld": "Prefabs/Structures/AfghanHouses/_Layers/HouseLayer_PlasterWorn"}          # since 2026-12-26: covers 4 m, the old one repeated every 2 m


def textures():
    for tag, rgba in (("Flat_VFX", (128, 0, 0, 255)), ("Dirt_BCR", (255, 255, 255, 255))):
        Image.new("RGBA", (16, 16), rgba).save(path("%s/Mosque_01_v5_%s.tif" % (REL, tag)), compression="tiff_lzw")
    wanted = [(REL + "/Mosque_01_v5_Flat_VFX", "mask"), (REL + "/Mosque_01_v5_Dirt_BCR", "colour")]
    for section in report["sections"]:
        wanted += [("%s/Mosque_01_v5_%s_MASK" % (REL, section), "mask"),
                   ("%s/Mosque_01_v5_%s_NMO" % (REL, section), "normal")]
        if section not in NO_DIRT:
            wanted.append(("%s/Mosque_01_v5_%s_DirtMASK" % (REL, section), "mask"))
    for layer in sorted({l for s in report["sections"].values() for l, _ in s["layers"]} - set(SHARED)):
        wanted += [("%s/_Layers/MosqueV5Layer_%s_BCR" % (REL, layer), "colour"),
                   ("%s/_Layers/MosqueV5Layer_%s_NMO" % (REL, layer), "layer_normal")]
    for stem, kind in wanted:
        assert os.path.exists(path(stem + ".tif")), stem
        meta(stem + ".edds", TEMPLATES[kind])
        print(stem + ".tif")


def number(v):
    return ("%.3f" % v).rstrip("0").rstrip(".")


def built(rel):
    assert os.path.exists(path(rel)), "not built yet: " + rel
    return ref(rel)


def emat(section):
    data = report["sections"][section]
    own = REL + "/Mosque_01_v5_" + section
    lines = ["MatPBRMulti {", ' SurfaceProperties "%s"' % STONE,
             ' MaskMap "%s"' % built(own + "_MASK.edds"),
             ' GlobalNMOMap "%s"' % built(own + "_NMO.edds")]
    if section not in NO_DIRT:
        lines += [' VFXMap "%s"' % built(REL + "/Mosque_01_v5_Flat_VFX.edds"),
                  " DirtOpacity %s" % number(report["dirt"]["opacity"]),
                  " DirtLayerSharpness 1",
                  " DirtColor %s 1" % " ".join(number(c) for c in report["dirt"]["color_linear"]),
                  " DirtRoughness 0.95",
                  ' DirtBCRMap "%s"' % built(REL + "/Mosque_01_v5_Dirt_BCR.edds"),
                  ' DirtMaskMap "%s"' % built(own + "_DirtMASK.edds"),
                  " DirtUVTransform MatUVTransform {", "  TilingU 1", "  TilingV 1", " }"]
    for i, (layer, tint) in enumerate(data["layers"], 1):
        stem = SHARED.get(layer) or "%s/_Layers/MosqueV5Layer_%s" % (REL, layer)
        tiling = number(data["metres_per_uv"] / report["repeat_m"][layer])
        if i > 1:
            lines.append(" Enabled_%d 1" % i)
        lines += [" Color_%d %s %s %s 1" % (i, number(tint), number(tint), number(tint)),
                  ' BCR_%d "%s"' % (i, built(stem + "_BCR.edds")),
                  ' NMO_%d "%s"' % (i, built(stem + "_NMO.edds"))]
        if i == 2 and section in SHARP_BANDS:
            lines.append(" MaskSharpness_2 6")
        lines += [" UVTransform_%d MatUVTransform {" % i, "  TilingU " + tiling, "  TilingV " + tiling, " }"]
    return "\n".join(lines + ["}"])


def materials():
    xob = REL + "/Mosque_01.xob.meta"
    text = read(xob)
    added = ""
    for section in report["sections"]:
        rel = "%s/Data/Mosque_01_%s.emat" % (REL, section)
        write(rel, emat(section))
        meta(rel, EMAT_META)
        slot = "Mosque_01_" + section
        found = re.search(r'SourceMaterial "%s"\n\s+AssignedMaterial "([^"]*)"' % slot, text)
        if found:
            assert found.group(1) == ref(rel), (slot, found.group(1), ref(rel))
        else:
            added += ('    MaterialAssignClass "{%s}" {\n     SourceMaterial "%s"\n     AssignedMaterial "%s"\n    }\n'
                      % (new_guid(), slot, ref(rel)))
        print("emat", section)
    if added:
        at = text.index("   }\n   VolumeParams {")
        write(xob, text[:at] + added + text[at:])
        print("xob.meta: slots added")


{"textures": textures, "materials": materials}[sys.argv[1]]()
json.dump(guids, open(guid_file, "w"), indent=1)

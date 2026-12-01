"""Engine files for ZohakCastle_01: layer textures, texture metas, emats, xob.meta, prefab.

    python write_wb.py            (needs Pillow and numpy)

Run after build_game.py and export_engine.py. GUIDs are kept in guids.json so a
rerun does not break references. Emats are rewritten from the reports on every
run (tune them there, or stop rerunning this once they are tuned in Workbench);
metas and the prefab are only written when missing.
Afterwards build the .tif and .fbx resources in Workbench.
"""
import json, os, random, re, sys

import numpy as np
from PIL import Image

Image.MAX_IMAGE_PIXELS = None
NAME = "ZohakCastle_01"
HERE = os.path.dirname(os.path.abspath(__file__))
ADDON = os.path.normpath(os.path.join(HERE, "..", "..", ".."))
REL = "Prefabs/Structures/" + NAME
DIR = os.path.join(ADDON, *REL.split("/"))
TEX = os.path.join(HERE, "_scratch", "tex")
CLIFF = "Prefabs/Rocks/Cliffs/_Layers"
SECTIONS = "ABCD"
STONE = "{D745FD8FC67DB26A}Common/Materials/Game/stone.gamemat"
DUMMY = "dummyvolume_D3975B51F51E6BD5"
DUMMY_EMAT = "{D3975B51F51E6BD5}Common/Materials/dummyvolume.emat"
# dim fixed cave ambient from the base game, no sky capture
PROBE = "{94B6B47CDA125A62}Prefabs/Structures/Core/ProbeEnvCave_base.et"
# overrides on the probe: how dark the caves are (base game cave probe: -5 diffuse, -8 reflection)
PROBE_DIFFUSE, PROBE_REFLECTION = -7, -10

# layer: (source, tile size in m, target mean colour sRGB, strength of the tint)
# source "ref:<path stem>" = textures already in the project, tinted in the emat exactly as on the
#                           citadel tower, so castle and tower share one look
# source "ph:<id>"         = Poly Haven download, tinted into an own BCR (target, strength)
CLIFF_L = "Prefabs/Rocks/Cliffs/_Layers/CliffLayer_"
LAYERS = {
    "Porous": ("ref:" + CLIFF_L + "RockPorous", 1.9, None, 0),
    "MudBrick": ("ref:Prefabs/Structures/CitadelTower_01/_Layers/CitadelTowerLayer_MudBrick", 1.4, None, 0),
    "Sand": ("ref:" + CLIFF_L + "Sand", 1.5, None, 0),
    "Scree": ("ref:" + CLIFF_L + "Scree", 1.1, None, 0),
    "PaleRock": ("ref:" + CLIFF_L + "SandstonePale", 1.7, None, 0),
    "Strata": ("ph:cliff_side_4k", 4.0, (156, 106, 76), 0.9),
}
# material kind: four (layer, colour) pairs (1 = base, 2-4 = mask R, G, B), dirt colour (linear), dirt opacity.
# Colours of the project layers are those of CitadelTower_01 (Wall and Base materials).
DIRT = (0.050, 0.024, 0.017)
BASE = (0.70, 0.68, 0.68)          # the same base on every material, so their borders do not show
KINDS = {
    "Wall": ((("Porous", BASE), ("MudBrick", (1.0, 1.0, 1.0)),
              ("Sand", (0.84, 0.68, 0.60)), ("MudBrick", (0.74, 0.66, 0.72))), DIRT, 0.8),
    "Ground": ((("Porous", BASE), ("Scree", (0.95, 0.85, 0.80)),
                ("Strata", (1.0, 1.0, 1.0)), ("PaleRock", (0.72, 0.66, 0.64))), DIRT, 0.8),
    "Cave": ((("Porous", BASE), ("Scree", (0.95, 0.85, 0.80)),
              ("Sand", (0.74, 0.60, 0.54)), ("MudBrick", (0.72, 0.64, 0.68))), DIRT, 0.8),
}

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
        return
    os.makedirs(os.path.dirname(path), exist_ok=True)
    open(path, "w", encoding="utf-8", newline="\n").write(text)
    print("written", rel)


def renamed(template, rel):
    """A meta file copied from an existing one, pointing at a new resource."""
    return re.sub(r'Name "\{[0-9A-F]+\}[^"]*"', lambda m: 'Name "%s"' % ref(rel), read(template), count=1)


TEMPLATES = {
    "colour": CLIFF + "/CliffLayer_RockPorous_BCR.edds.meta",
    "normal": "Prefabs/Rocks/Cliffs/Stairs_DesertStone_01/Stairs_DesertStone_01_NMO.edds.meta",
    "mask": "Prefabs/Rocks/Cliffs/Stairs_DesertStone_01/Stairs_DesertStone_01_MASK.edds.meta",
}


def texture(rel_tif_stem, kind):
    """Meta for REL-relative <stem>.tif; returns the resource reference."""
    assert os.path.exists(os.path.join(ADDON, *rel_tif_stem.split("/")) + ".tif"), rel_tif_stem
    rel = rel_tif_stem + ".edds"
    write(rel + ".meta", renamed(TEMPLATES[kind], rel), keep=True)
    return ref(rel)


def existing(rel_edds):
    return re.search(r'Name "(\{[0-9A-F]+\}[^"]*)"', read(rel_edds + ".meta")).group(1)


# ---------------------------------------------------------------- tiling layers
def to_linear(a):
    return np.where(a <= 0.04045, a / 12.92, ((a + 0.055) / 1.055) ** 2.4)


def to_srgb(a):
    return np.where(a <= 0.0031308, a * 12.92, 1.055 * np.power(a, 1 / 2.4) - 0.055)


def channel(path, mode="L"):
    return np.asarray(Image.open(path).convert(mode), np.float32) / 255.0


def save(path, a):
    mode = "RGBA" if a.shape[2] == 4 else "RGB"
    Image.fromarray((np.clip(a, 0, 1) * 255 + 0.5).astype(np.uint8), mode).save(path, compression="tiff_lzw")


def build_layer(name):
    source, tile, target, strength = LAYERS[name]
    kind, key = source.split(":")
    if kind == "ref":
        return existing(key + "_BCR.edds"), existing(key + "_NMO.edds"), tile
    out = os.path.join(DIR, "_Layers")
    os.makedirs(out, exist_ok=True)
    folder = os.path.join(TEX, key)
    linear = to_linear(channel(os.path.join(folder, "diff.jpg"), "RGB"))
    rough = channel(os.path.join(folder, "rough.jpg"))
    gain = 1 + strength * (to_linear(np.array(target) / 255.0) / linear.reshape(-1, 3).mean(0) - 1)
    save(os.path.join(out, "ZohakLayer_%s_BCR.tif" % name), np.dstack([to_srgb(np.clip(linear * gain, 0, 1)), rough]))
    n = channel(os.path.join(folder, "nor_gl.jpg"), "RGB")
    ao = channel(os.path.join(folder, "ao.jpg")) if os.path.exists(os.path.join(folder, "ao.jpg")) else np.ones(n.shape[:2])
    save(os.path.join(out, "ZohakLayer_%s_NMO.tif" % name),
         np.dstack([n[..., 0], 1 - n[..., 1], np.zeros_like(ao), ao]))       # DirectX green, no metal
    print("layer", name, "gain", [round(float(g), 2) for g in gain])
    return (texture("%s/_Layers/ZohakLayer_%s_BCR" % (REL, name), "colour"),
            texture("%s/_Layers/ZohakLayer_%s_NMO" % (REL, name), "normal"), tile)


def main():
    layers = {name: build_layer(name) for name in LAYERS}

    # flat helper maps for the dirt layer (see the CitadelTower pipeline)
    save(os.path.join(DIR, NAME + "_Dirt_BCR.tif"), np.ones((16, 16, 4)))
    save(os.path.join(DIR, NAME + "_Flat_VFX.tif"), np.tile(np.array([128 / 255, 0, 0, 1.0]), (16, 16, 1)))
    dirt_bcr = texture("%s/%s_Dirt_BCR" % (REL, NAME), "colour")
    flat_vfx = texture("%s/%s_Flat_VFX" % (REL, NAME), "mask")

    geometry = json.load(open(os.path.join(HERE, "_scratch", "game_report.json")))["sections"]
    export = json.load(open(os.path.join(HERE, "export_report.json")))["sections"]
    emat_meta = "Prefabs/Rocks/Cliffs/Stairs_DesertStone_01/Data/Stairs_DesertStone_01.emat.meta"

    def number(v):
        return ("%.3f" % v).rstrip("0").rstrip(".")

    emats = {}
    for letter in SECTIONS:
        for kind, (names, dirt_colour, opacity) in KINDS.items():
            stem = "%s_%s_%s" % (NAME, letter, kind)
            metres = geometry[letter][kind]["metres_per_uv"]
            base = "%s/%s" % (REL, stem)
            # tunnel interiors take no world fog, like the TT tunnel and cave kits (DisableFog 1 on their materials);
            # without it the fog fills the tunnels with blue haze
            lines = ["MatPBRMulti {"] + ([" DisableFog 1"] if kind == "Cave" else []) + [' SurfaceProperties "%s"' % STONE,
                     ' MaskMap "%s"' % texture(base + "_MASK", "mask"),
                     ' GlobalNMOMap "%s"' % texture(base + "_NMO", "normal"),
                     ' VFXMap "%s"' % flat_vfx,
                     " DirtOpacity %s" % number(opacity), " DirtLayerSharpness 1",
                     " DirtColor %s 1" % " ".join(number(c) for c in dirt_colour),
                     " DirtRoughness 0.95", ' DirtBCRMap "%s"' % dirt_bcr,
                     ' DirtMaskMap "%s"' % texture(base + "_DirtMASK", "mask"),
                     " DirtUVTransform MatUVTransform {", "  TilingU 1", "  TilingV 1", " }"]
            for i, (layer_name, colour) in enumerate(names, 1):
                bcr, nmo, tile = layers[layer_name]
                if i > 1:
                    lines.append(" Enabled_%d 1" % i)
                lines += [" Color_%d %s 1" % (i, " ".join(number(c) for c in colour)), ' BCR_%d "%s"' % (i, bcr),
                          ' NMO_%d "%s"' % (i, nmo),
                          " DetNormal_%d 0.9" % i, " UVTransform_%d MatUVTransform {" % i,
                          "  TilingU %s" % number(metres / tile), "  TilingV %s" % number(metres / tile), " }"]
            rel = "%s/Data/%s.emat" % (REL, stem)
            write(rel, "\n".join(lines + ["}"]))
            write(rel + ".meta", renamed(emat_meta, rel), keep=True)
            emats[stem] = ref(rel)

    # ------------------------------------------------------------ model import settings
    template = "Prefabs/Rocks/Cliffs/Stairs_DesertStone_01/Stairs_DesertStone_01.xob.meta"
    xobs = {}
    for letter in SECTIONS:
        xob_rel = "%s/%s_%s.xob" % (REL, NAME, letter)
        x = renamed(template, xob_rel)
        assigns = ""
        for source in export[letter]["materials"]:
            stem = source[:-1] if source[-1].isdigit() else source       # extra slots share the emat
            assigns += ('    MaterialAssignClass "{%s}" {\n     SourceMaterial "%s"\n     AssignedMaterial "%s"\n    }\n'
                        % (guid("assign/" + source), source, emats[stem]))
        shapes = ('    GeometryParam UTM_%s_%s {\n     LayerPreset "BuildingFireView"\n     SurfaceProperties {\n      "%s"\n'
                  "     }\n     Mass 0\n     Margin 0\n    }\n") % (NAME, letter, STONE)
        a, b = x.index("   MaterialAssigns {"), x.index("   Common TXOCommonClass")
        x = (x[:a] + "   MaterialAssigns {\n" + assigns + "   }\n   MeshParams {\n    MeshParam %s_%s {\n    }\n   }\n" % (NAME, letter)
             + "   GeometryParams {\n" + shapes + "   }\n" + x[b:])
        x = re.sub(r'(TXOCommonClass )"\{[0-9A-F]+\}"', lambda m: '%s"{%s}"' % (m.group(1), new_guid()), x)
        assert "Stairs" not in x
        write(xob_rel + ".meta", x, keep=True)
        # an existing meta keeps its settings, but the slot list must follow the model: a slot that is
        # not assigned here gets a blank white material from Workbench
        current = read(xob_rel + ".meta")
        full = assigns + ('    MaterialAssignClass "{%s}" {\n     SourceMaterial "%s"\n     AssignedMaterial "%s"\n    }\n'
                          % (guid("assign/%s/%s" % (letter, DUMMY)), DUMMY, DUMMY_EMAT))
        a = current.index("   MaterialAssigns {\n") + len("   MaterialAssigns {\n")
        b = current.index("\n   }\n", a - 1) + 1
        write(xob_rel + ".meta", current[:a] + full + current[b:])
        xobs[letter] = ref(xob_rel)

    # ------------------------------------------------------------ probe volumes in the model settings
    volumes = json.load(open(os.path.join(HERE, "volumes.json")))["sections"]
    for letter in SECTIONS:
        meta = "%s/%s_%s.xob.meta" % (REL, NAME, letter)
        x = read(meta)
        x = re.sub(r"   VolumeParams \{\n(?:    VolumeParam \w+ \{\n(?:     [^\n]*\n)*?    \}\n)*   \}\n", "", x)
        block = "".join("    VolumeParam BOXVOL_%02d {\n     Lerp %s\n     Ev %s\n     FarEvBias %s\n    }\n"
                        % (i, number(b["lerp"]), number(b["ev"]), number(b["far_ev"]))
                        for i, b in enumerate(volumes[letter]["boxes"], 1))
        at = x.index("   MeshParams {")
        x = x[:at] + "   VolumeParams {\n" + block + "   }\n" + x[at:]
        write(meta, x)

    # ------------------------------------------------------------ prefab: one root, four sections
    children = ""
    for letter in SECTIONS:
        children += """  GenericEntity {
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
   {
    GameEnvironmentProbeEntity : "%s" {
     ID "%s"
     coords %s
     LVReflectionBrightness %s
     LVDiffuseBrightness %s
    }
   }
  }
""" % (guid("et-child-" + letter), guid("et-mesh-" + letter), xobs[letter], guid("et-body-" + letter),
       PROBE, guid("et-probe-" + letter),
       " ".join(number(volumes[letter]["probe"][i]) for i in (0, 2, 1)),      # engine (x, up, y)
       PROBE_REFLECTION, PROBE_DIFFUSE)
    et_rel = "Prefabs/Structures/%s.et" % NAME
    write(et_rel, 'GenericEntity {\n ID "%s"\n coords 0 0 0\n {\n%s }\n}' % (guid("et-root"), children))
    write(et_rel + ".meta", renamed("Prefabs/Structures/Mosque_01.et.meta", et_rel), keep=True)

    json.dump(guids, open(guid_file, "w"), indent=1)
    print("prefab:", ref(et_rel))


main()

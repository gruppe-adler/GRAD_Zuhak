"""Poplar 6: engine files (texture metas, emats, xob.meta, prefab), then copy textures and FBX into the addon.

    python p6_wb.py [GZ_Poplar_8m ...]

Run after p6_textures.py, p6_mips.py and p6_build.py. Metas go first, so a running Workbench does not auto-import without
settings. GUIDs are taken from existing metas; metas are only written when missing, emats and prefab every run.
"""
import filecmp
import json
import os
import random
import re
import shutil
import sys

import p6_barkset

HERE = os.path.dirname(os.path.abspath(__file__))
ADDON = os.path.normpath(os.path.join(HERE, "..", "..", ".."))
STAGE = "C:/Users/nomisum/Documents/GZ_Poplar_work/stage"
REL = "Prefabs/Vegetation/Tree/GZ_Poplar"
NAMES = sys.argv[1:] or ["GZ_Poplar_8m"]
guids = {}


def path_of(rel):
    return os.path.join(ADDON, *rel.split("/"))


def new_guid():
    return "%016X" % random.getrandbits(64)


def ref(rel):
    if rel not in guids:
        meta = path_of(rel + ".meta")
        found = os.path.exists(meta) and re.search(r'Name "\{([0-9A-F]+)\}', open(meta, encoding="utf-8").read())
        guids[rel] = found.group(1) if found else new_guid()
    return "{%s}%s" % (guids[rel], rel)


def read(rel):
    return open(path_of(rel), encoding="utf-8").read()


def write(rel, text, keep=False):
    path = path_of(rel)
    if keep and os.path.exists(path):
        print("kept   ", rel)
        return
    if os.path.exists(path) and open(path, encoding="utf-8").read() == text:
        return  # a running Workbench reimports whatever is rewritten
    os.makedirs(os.path.dirname(path), exist_ok=True)
    open(path, "w", encoding="utf-8", newline="\n").write(text)
    print("written", rel)


def renamed(template, rel):
    return re.sub(r'Name "\{[0-9A-F]+\}[^"]*"', lambda m: 'Name "%s"' % ref(rel), read(template), count=1)


def fmt(v):
    return ("%.3f" % v).rstrip("0").rstrip(".")


# ------------------------------------------------------------------ texture metas
TEMPLATES = {"colour": "Prefabs/Rocks/Cliffs/_Layers/CliffLayer_RockPorous_BCR.edds.meta",
             "normal": "Prefabs/Rocks/Cliffs/Stairs_DesertStone_01/Stairs_DesertStone_01_NMO.edds.meta",
             "onechannel": "worlds/raw_textures/lehm3_AO.edds.meta"}
TEXTURES = {"%s_%s" % (v["file"], kind): form for v in p6_barkset.VARIANTS.values()
            for kind, form in (("BCR", "colour"), ("NMO", "normal"))}
TEXTURES |= {"Crown_BCR": "colour", "Crown_NTC": "normal",
            "Crown_A": "onechannel", "Impostor_BCR": "colour", "Impostor_NTC": "normal", "Impostor_A": "onechannel"}
# the opacity maps are DDS sources with their own mip chain (p6_mips.py), the others are tif
SOURCE = {tag: "dds" if kind == "onechannel" else "tif" for tag, kind in TEXTURES.items()}
for tag, kind in TEXTURES.items():
    rel = "%s/GZ_Poplar_%s.edds" % (REL, tag)
    meta = renamed(TEMPLATES[kind], rel)
    if SOURCE[tag] == "dds":
        # every platform block with a config gets the two settings; "Xbox : PC" inherits them
        meta = re.sub(r'(?m)^(  PNGResourceClass \w+ : "[^"]*" \{\n)', r'\1   ContainsMips 1\n   GenerateMips 0\n', meta)
        meta = meta.replace("PNGResourceClass", "DDSResourceClass")
        assert "ContainsMips" in meta
    old = os.path.exists(path_of(rel + ".meta")) and read(rel + ".meta")
    write(rel + ".meta", meta, keep=not (old and SOURCE[tag] == "dds" and "DDSResourceClass" not in old))


def tex(tag):
    return ref("%s/GZ_Poplar_%s.edds" % (REL, tag))


# ------------------------------------------------------------------ materials
# the vanilla AO volumes are absolute metres, so they are scaled to this tree (one set per tree size)
BARK = """MatPBRTreeTrunk : "{A68AAB1ACF2741E8}Assets/Vegetation/_Data/trunk_base.emat" {
 Color %s 1
 DielectricReflectance 0.02
 CavityFromAO 0.3
 GlobalAOPower 0.7
 BCRMap "%s"
 NTCMap "%s"
 WindSmoothness 1
 WindObjectScale 0.8
 GeometryAOCenter 0 %s 0
 GeometryAOWidth %s
 GeometryAODistance 6
 GeometryAOIntensity 0
 EllipsoidAOCenter 0 %s 0
 EllipsoidAOHeight %s
 EllipsoidAOWidth %s
 EllipsoidAOIntensity 0.04
}
"""

CROWN = """MatPBRTreeCrown : "{43AE18CB72CB7084}Assets/Vegetation/_Data/crown_base.emat" {
 SpecularIBL 0.433 0.456 0.346 1
 SpecularMul 0.5
 GlobalAOPower 0
 BCRMap "%s"
 OpacityMap "%s"
 NormalPower 1.5
 NTCMap "%s"
 WindSmoothness 1
 WindLocalBranchLength 0.05
 WindObjectScale 0.8
 GeometryAOCenter 0 %s 0
 GeometryAOHeight %s
 GeometryAOWidth %s
 GeometryAODistance 0.1
 GeometryAOOffset 0.7
 GeometryAOIntensity 1
 EllipsoidAOCenter 0 %s 0
 EllipsoidAOHeight %s
 EllipsoidAOWidth %s
 EllipsoidAOBottomScale -0.18
 EllipsoidAOIntensity 0.15
 EllipsoidAOPower 0.2
 FadeFaces 0.3
 ThicknessScale 0.7
 SSSIndirectionIntensity 0.9
 SSSColor 0.471 0.471 0.471 1
 SSSColorMultiply 1
}
"""

# last LOD, modelled on the vanilla t_populus_nigra_atlas_MLOD.emat: cards turn towards the camera
IMPOSTOR = """MatPBRTreeCrown {
 SpecularIBL 0.196 0.196 0.196 1
 CastShadow 1
 ReceiveShadow 1
 SpecularMul 0
 WetnessScale 0
 PorosityScale 0.3
 AOScale 0.75
 DielectricReflectance 0.02
 GlobalAOPower 0.7
 BCRMap "%s"
 OpacityMap "%s"
 NTCMap "%s"
 MacroMapLV 0.6
 WindSmoothness 1
 WindObjectScale 0.8
 GeometryAOIntensity 0
 NormalsToCamera 1
 FarLODDistanceOffset 40
 ThicknessScale 0.4
 SSSBackScattering 0.05
 SSSColor 0.137 0.137 0.137 1
 SSSColorMultiply 1
}
""" % (tex("Impostor_BCR"), tex("Impostor_A"), tex("Impostor_NTC"))

FOLIAGE = "{30CA27C8D1F3DE2D}Common/Materials/Game/foliage.gamemat"
TREEMAT = "{E9C9247A11FB9ED0}Common/Materials/Game/Tree/tree_populus_nigra.gamemat"
CUT_WOOD = "{FE7EE432803A7BBE}Assets/Vegetation/Tree/Data/Tree_cut_01.emat"  # vanilla splintered wood


def geometry(name, preset, surface):
    return ('    GeometryParam %s {\n     LayerPreset "%s"\n     SurfaceProperties {\n      "%s"\n     }\n'
            "     Mass 0\n     Margin 0\n    }\n" % (name, preset, surface))


# one per LOD: multiplies its triangle count to decide how long THAT LOD stays (higher = the next one comes sooner; BI
# wiki "Level Of Detail"). So the 7th (LOD6) sets when the billboard takes over. triangles x factor must fall from LOD to LOD,
# or a LOD is skipped and another overstays: the earlier 44 4.4 0.5 1.25 kept the 3000-tri LOD2 very far out.
LOD_FACTORS = "33 3.2 2.3 2.9 4.1 6.3 4.4 0.25"  # 8 LODs: LOD0..6 end at .05 .21 .35 .44 .52 .59 1 of the billboard distance

PREFAB = """Tree : "{8146D5DE15931232}Prefabs/Vegetation/Tree/Tree_Leafy_Base.et" {
 ID "%s"
 components {
  MeshObject "{66A2B262FF2447EF}" {
   Object "%s"
   LODFactors {
    %s
   }
   CastFarShadow 1
  }
  RigidBody "{66A2B262FB4A3A28}" {
   ResponseIndex "Normal"
   ModelGeometry 1
   Static 1
  }
 }
 MaxHealth %d
 "Collision multiplier" 4
 "Melee multiplier" 0.3
 "Fragmentation multiplier" 0.04
 "Explosive multiplier" 1.7
 "Incendiary multiplier" 9
 DamageReduction 2.36
 DamageThreshold 51.33
 FirstDestructionPhase SCR_BaseDestructionPhase "{5EA30A303A8696D4}" {
  m_sPhaseModel "%s"
  m_aPhaseDestroySpawnObjects {
   SCR_PrefabSpawnable "{6308EB177862FBD3}" {
    m_Prefabs {
     "%s"
    }
   }
  }
 }
 LastDestructionPhase SCR_BaseDestructionPhase "{5EA30A2E369EFD7F}" {
  m_sPhaseModel "%s"
 }
 m_iFoliageHeight 3
}
"""
EMAT_META = "Prefabs/Rocks/Cliffs/Stairs_DesertStone_01/Data/Stairs_DesertStone_01.emat.meta"


def xob_meta(xob_rel, model, materials, colliders):
    """Model import settings: material per FBX slot, layer and surface per collider. Written when missing. Of an existing
    one only the collider block is replaced, and only when it no longer fits the model: a trunk that becomes bent gets
    three pieces, and Workbench fills the new names with a surface that does not exist."""
    kinds = (("UCX_Fol_", "Foliage", FOLIAGE), ("UCX_Trunk_C_", "Tree", TREEMAT), ("UCX_Trunk_F_", "FireGeo", TREEMAT),
             ("UCX_TreePart_", "TreePart", TREEMAT))
    shapes = "".join(geometry(name, preset, surface) for name in colliders
                     for start, preset, surface in kinds if name.startswith(start))
    block = "   GeometryParams {\n" + shapes + "   }\n"
    if os.path.exists(path_of(xob_rel + ".meta")):
        old = read(xob_rel + ".meta")
        if sorted(re.findall(r"GeometryParam (\S+) \{", old)) == sorted(colliders) and "Wood.gamemat" not in old:
            return
        new, count = re.subn(r"(?ms)^   GeometryParams \{\n.*?^   \}\n", lambda m: block, old, count=1)
        assert count == 1, xob_rel
        write(xob_rel + ".meta", new)
        return
    x = renamed("Prefabs/Rocks/Cliffs/Stairs_DesertStone_01/Stairs_DesertStone_01.xob.meta", xob_rel)
    assigns = "".join('    MaterialAssignClass "{%s}" {\n     SourceMaterial "%s"\n     AssignedMaterial "%s"\n    }\n'
                      % (new_guid(), source, emat) for source, emat in materials)
    a, b = x.index("   MaterialAssigns {"), x.index("   Common TXOCommonClass")
    x = (x[:a] + "   MaterialAssigns {\n" + assigns + "   }\n   MeshParams {\n    MeshParam %s {\n    }\n   }\n" % model
         + block + x[b:])
    x = re.sub(r'(TXOCommonClass )"\{[0-9A-F]+\}"', lambda m: '%s"{%s}"' % (m.group(1), new_guid()), x)
    assert "Stairs" not in x
    write(xob_rel + ".meta", x)


# ------------------------------------------------------------------ destruction: stump and felled top (p6_destruct.py)
# a felled tree: the vanilla debris base brings damping, physics, sounds and despawning
DEBRIS = """SCR_TreeDebrisSmallEntity : "{A4FE86D58CCB42AF}Prefabs/Vegetation/Tree/Dst/TreeDebris_Leafy_Large_base.et" {
 ID "%s"
 components {
  MeshObject "{6308EB1589E945A6}" {
   Object "%s"
   LODFactors {
    %s
   }
  }
  RigidBody "{6308EB15B2E60CA7}" {
   Mass %d
  }
 }
 coords 0 0 0
}
"""


def destruction(name, emats):
    """Files of the two pieces; returns (top prefab, stump model) for the tree prefab, or None without them."""
    report = "%s/%s_dst.json" % (STAGE, name)
    if not os.path.exists(report):
        return None
    dst = json.load(open(report))
    broken = {}
    for part, kind in (("Bark", "MatPBRTreeTrunk"), ("Crown", "MatPBRTreeCrown"), ("Impostor", "MatPBRTreeCrown")):
        rel = "%s/Data/%s_%s_dst.emat" % (REL, name, part)
        write(rel, '%s : "%s" {\n WindStiffness 0.002\n}\n' % (kind, emats[part]))  # as vanilla: it hardly sways
        write(rel + ".meta", renamed(EMAT_META, rel), keep=True)
        broken[part] = ref(rel)
    broken["Cut"] = CUT_WOOD
    stump = "%s/Dst/%s_stump.xob" % (REL, name)
    top = "%s/Dst/%s_top.xob" % (REL, name)
    xob_meta(stump, name + "_stump", [(m, broken[m.split("_")[-1]]) for m in dst["stump_materials"]],
             dst["stump_colliders"])
    # the impostor material is only on the last LOD, so it is not in the list of the first one
    parts = [m.split("_")[-1] for m in dst["top_materials"]] + ["Impostor"]
    xob_meta(top, name + "_top", [("GZ_Poplar_" + p, broken[p]) for p in parts], dst["top_colliders"])
    et = "%s/Dst/%s_top.et" % (REL, name)
    tree = json.load(open("%s/%s.json" % (STAGE, name)))
    height = tree["height"]
    # the top has more triangles per LOD (the broken wood), so the tree's factors would not fall from LOD to LOD; its
    # own ones keep triangles x factor, and so the switch distances, equal to the standing tree's
    factors = [float(f) for f in LOD_FACTORS.split()]
    own = [f * a / b for f, a, b in zip(factors[:-1], tree["lods"], dst["top_lods"])] + factors[-1:]
    old =os.path.exists(path_of(et)) and re.search(r'^ ID "([0-9A-F]+)"', read(et), re.M)
    mass = max(25, int(1800 * 3.1416 * dst["radius"] ** 2 * height * 0.6))
    write(et, DEBRIS % (old.group(1) if old else new_guid(), ref(top), " ".join(map(fmt, own)), mass))
    write(et + ".meta", renamed("Prefabs/Structures/Mosque_01.et.meta", et), keep=True)
    return ref(et), ref(stump)


for NAME in NAMES:
    info = json.load(open("%s/%s.json" % (STAGE, NAME)))
    H, zb, rad = info["height"], info["crown_base"], info["crown_radius"]
    span = H - zb
    cen = zb + 0.52 * span
    w = max(0.6, 1.5 * rad / 2.2)
    sheet, tint = p6_barkset.TREES[NAME]
    sheet = p6_barkset.VARIANTS[sheet]["file"]
    bark = BARK % (" ".join(map(fmt, tint)), tex(sheet + "_BCR"), tex(sheet + "_NMO"), fmt(0.08 * H), fmt(max(0.8, 2.7 * rad / 2.2)),
               fmt(zb + 0.6 * span), fmt(0.48 * span), fmt(max(1.0, 4 * rad / 2.2)))
    crown = CROWN % (tex("Crown_BCR"), tex("Crown_A"), tex("Crown_NTC"), fmt(cen), fmt(0.60 * span), fmt(w),
               fmt(cen), fmt(0.43 * span), fmt(w))
    emats = {}
    for part, text in (("Bark", bark), ("Crown", crown), ("Impostor", IMPOSTOR)):
        rel = "%s/Data/%s_%s.emat" % (REL, NAME, part)
        write(rel, text)
        write(rel + ".meta", renamed(EMAT_META, rel), keep=True)
        emats[part] = ref(rel)

    xob_rel = "%s/%s.xob" % (REL, NAME)
    xob_meta(xob_rel, NAME, [("GZ_Poplar_" + part, emats[part]) for part in ("Bark", "Crown", "Impostor")],
             info["collider_names"])
    pieces = destruction(NAME, emats)

    # ------------------------------------------------------------------ prefab (health scaled from the 25 m vanilla poplar)
    et_rel = "%s/%s.et" % (REL, NAME)
    old = os.path.exists(path_of(et_rel)) and re.search(r'^ ID "([0-9A-F]+)"', read(et_rel), re.M)
    write(et_rel, PREFAB % (old.group(1) if old else new_guid(), ref(xob_rel), LOD_FACTORS, int(7451 * (H / 25.0) ** 2), ref(xob_rel), *pieces))
    write(et_rel + ".meta", renamed("Prefabs/Structures/Mosque_01.et.meta", et_rel), keep=True)
    print("prefab", ref(et_rel))

# ------------------------------------------------------------------ plantation clump: a prefab of seven of the trees
# tree, x, z (m), turn (degrees): two staggered rows along x, about 7 x 2 m
CLUMP = (("6m_Stem40", -3.6, -0.6, 20), ("5m", -2.5, 0.7, 145), ("8m_Stem50", -1.2, -0.5, 260), ("4m", -0.1, 0.8, 75),
         ("7m_Stem45", 1.1, -0.7, 310), ("6m_Bent", 2.4, 0.6, 200), ("7m", 3.5, -0.4, 100))
if all(os.path.exists(path_of("%s/GZ_Poplar_%s.et" % (REL, c[0]))) for c in CLUMP):
    rel = "%s/GZ_Poplar_Clump.et" % REL
    child = """  Tree : "%s" {
   ID "%s"
   components {
    Hierarchy "{%s}" {
    }
   }
   coords %s -0.05 %s
   angles 0 %d 0
  }
"""
    parent = """GenericEntity {
 ID "%s"
 components {
  Hierarchy "{%s}" {
  }
 }
 {
%s }
}
"""
    children = "".join(child % (ref("%s/GZ_Poplar_%s.et" % (REL, name)), new_guid(), new_guid(), fmt(x), fmt(z), yaw)
                       for name, x, z, yaw in CLUMP)
    write(rel, parent % (new_guid(), new_guid(), children), keep=True)
    write(rel + ".meta", renamed("Prefabs/Structures/Mosque_01.et.meta", rel), keep=True)
    print("prefab", ref(rel))

# ------------------------------------------------------------------ now copy the staged sources in (metas exist)
for tag, ext in SOURCE.items():
    png = path_of("%s/GZ_Poplar_%s.png" % (REL, tag))  # the source before the DDS one
    if ext == "dds" and os.path.exists(png):
        os.remove(png)
        print("removed", os.path.basename(png))
files = [("GZ_Poplar_%s.%s" % item, "") for item in SOURCE.items()] + [(n + ".fbx", "") for n in NAMES]
files += [("%s_%s.fbx" % (n, piece), "Dst/") for n in NAMES for piece in ("stump", "top")]
os.makedirs(path_of(REL + "/Dst"), exist_ok=True)
for f, folder in files:
    target = path_of("%s/%s%s" % (REL, folder, f))
    if os.path.exists(target) and filecmp.cmp(os.path.join(STAGE, f), target, shallow=False):
        continue
    shutil.copy2(os.path.join(STAGE, f), target)
    print("copied ", folder + f)

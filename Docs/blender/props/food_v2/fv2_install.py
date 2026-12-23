"""Install the staged food props and the oven: python fv2_install.py <staging> <textures|models|prefabs|check> [asset ...]
textures: tif + metas, then wait for the .edds. models: emats, xob metas, FBX last. prefabs: .et (existing GUIDs are kept)."""
import sys, os, re, hashlib, shutil, json, glob
ST, STEP = sys.argv[1:3]; HERE = os.path.dirname(os.path.abspath(__file__)); AD = os.path.normpath(os.path.join(HERE, *[".."]*4)); OV = "Bamiyan_Tandoor_Oven"; F = "Bamiyan_Food_"
A = "Assets/Props/Bamiyan/"; T = A+"Textures/Baked/"; PF = "Prefabs/Props/Bamiyan/Food/"; CF = ("PC", "XBOX_ONE", "XBOX_SERIES", "PS4", "PS5", "HEADLESS", "Xbox")
def g(k): return hashlib.md5(("GZ_FOOD_V2_"+k).encode()).hexdigest()[:16].upper()
def full(r): return os.path.join(AD, r)
def rd(r): return open(full(r), encoding="utf-8").read()
def wr(r, t): os.makedirs(os.path.dirname(full(r)), exist_ok=True); open(full(r), "w", newline="\n", encoding="utf-8").write(t)
def ref(r):
    """{GUID}path from the meta; a new GUID when there is no meta yet"""
    if os.path.exists(full(r+".meta")):
        m = re.search(r'Name "\{([0-9A-F]{16})\}', rd(r+".meta")); return "{%s}%s" % (m.group(1), r)
    return "{%s}%s" % (g(r), r)
def simple(r, cls):
    if not os.path.exists(full(r+".meta")): wr(r+".meta", "MetaFileClass {\n Name \"%s\"\n Configurations {\n" % ref(r)+"".join("  %s %s {\n  }\n" % (cls, c if c == "PC" else c+" : PC") for c in CF)+" }\n}\n")
names = sorted(n for n in (os.path.basename(p)[:-4] for p in glob.glob(ST+"/*.fbx")) if not sys.argv[3:] or n.replace("Bamiyan_Food_", "") in sys.argv[3:]); food = [n for n in names if n != OV]
TPL = {"BCR": T+OV+"_BCR.edds.meta", "NMO": T+OV+"_NMO.edds.meta", "EM": T+F+"Kebab_Skewers_Grill_EM.edds.meta", "MASK": "Prefabs/Structures/DirtWall_01/DirtWall_01_LongBL_MASK.edds.meta", "DIRT": "Prefabs/Structures/DirtWall_01/DirtWall_01_LongBL_MASK.edds.meta"}
def texs(n): return [k for k in TPL if os.path.exists(f"{ST}/{n}_{k}.tif")]
METAL = ("Kebab_Skewers_Grill", "Tea_And_Sweets_Tray", "Bolani_Platter", "Kabuli_Pulao_Platter", "Mantu_Steamer", "Prop_KebabSkewer_01", "Prop_KebabSkewer_02", "Prop_SweetsDish"); WOOD = ("Melons_And_Pomegranates", "Prop_ServingBoard", "Prop_ButterChurn"); GM = {"stone": "D745FD8FC67DB26A", "metal": "CE9253778DD8FBDE", "wood": "EA270CE454C419FD", "dirt": "C3691F2D8FE0234F"}
def gm(n): k = n.replace(F, ""); return "metal" if k in METAL else "wood" if k in WOOD else "dirt" if n == OV else "stone"
if STEP == "textures":
    for n in names:
        for k in texs(n):
            r = f"{T}{n}_{k}.edds"
            if not os.path.exists(full(r+".meta")): wr(r+".meta", re.sub(r'Name "\{[^"]+"', 'Name "%s"' % ref(r).replace("\\", "/"), rd(TPL[k]), count=1))
            shutil.copyfile(f"{ST}/{n}_{k}.tif", full(f"{T}{n}_{k}.tif"))
    r = A+"Textures/Bamiyan_ClayPlasterPale_BCR.edds"
    if not os.path.exists(full(r+".meta")): wr(r+".meta", re.sub(r'Name "\{[^"]+"', 'Name "%s"' % ref(r), rd(TPL["BCR"]), count=1))
    shutil.copyfile(ST+"/../Bamiyan_ClayPlasterPale_BCR.tif", full(r[:-4]+"tif"))
    print(len(names), "models: textures copied")
if STEP == "models":
    for n in names:
        e = f"{A}Data/{n}_Baked.emat"; simple(e, "EMATResourceClass"); tr = {k: ref(f"{T}{n}_{k}.edds") for k in texs(n)}
        if n == OV:
            at = float(open(f"{ST}/{n}.atlas").read()); D = "Prefabs/Structures/DirtWall_01/"; P = A+"Textures/Bamiyan_"
            L = [(P+"ClayPlasterPale", 1.0, "1 1 1", .8), (D+"_Layers/DirtWallLayer_Plates", 1.2, "0.95 0.94 0.92", .8), (D+"_Layers/DirtWallLayer_Mud", 2.0, "0.82 0.78 0.74", .8), (P+"AshGround", 1.0, "1 0.93 0.85", .6)]
            t = f'MatPBRMulti {{\n SurfaceProperties "{{{GM["dirt"]}}}Common/Materials/Game/dirt.gamemat"\n MaskMap "{tr["MASK"]}"\n GlobalNMOMap "{tr["NMO"]}"\n VFXMap "{ref(D+"DirtWall_01_Flat_VFX.edds")}"\n DirtOpacity 0.95\n DirtLayerSharpness 1\n DirtColor 0.02 0.016 0.013 1\n DirtRoughness 0.95\n DirtBCRMap "{ref(D+"DirtWall_01_Dirt_BCR.edds")}"\n DirtMaskMap "{tr["DIRT"]}"\n DirtUVTransform MatUVTransform "{{{g("oven.dirt")}}}" {{\n  TilingU 1\n  TilingV 1\n }}\n'
            for i, (p, tile, c, dn) in enumerate(L, 1): t += (f" Enabled_{i} 1\n" if i > 1 else "")+f' Color_{i} {c} 1\n DetNormal_{i} {dn}\n BCR_{i} "{ref(p+"_BCR.edds")}"\n NMO_{i} "{ref(p.replace("Pale", "")+"_NMO.edds")}"\n UVTransform_{i} MatUVTransform "{{{g("oven.uv%d" % i)}}}" {{\n  TilingU {at/tile:.4f}\n  TilingV {at/tile:.4f}\n }}\n'
            t += "}\n"
        else:
            t = f'MatPBRBasic {{\n Color 1 1 1 1\n MetalnessScale 1.0\n RoughnessScale 1.0\n BCRMap "{tr["BCR"]}"\n NMOMap "{tr["NMO"]}"\n CavityFromAO 1\n'
            if "EM" in tr: t += f' Emissive 1 0.24 0.04 1\n EmissiveLV 5\n EmissiveMap "{tr["EM"]}"\n ApplyAlbedoToEmissive 0\n'
            t += "}\n"
        wr(e, t); x = f"{A}{n}.xob"; k = gm(n); tpl = rd(A+"Bamiyan_CookingPot_Spoon.xob.meta"); a, b = tpl.index("   MaterialAssigns {"), tpl.index("   Common TXOCommonClass")
        m = f'   MaterialAssigns {{\n    MaterialAssignClass "{{{g(n+".ma")}}}" {{\n     SourceMaterial "{n}_Baked"\n     AssignedMaterial "{ref(e)}"\n    }}\n   }}\n   MeshParams {{\n    MeshParam {n} {{\n    }}\n   }}\n   GeometryParams {{\n    GeometryParam UTM_{n} {{\n     SurfaceProperties {{\n      "{{{GM[k]}}}Common/Materials/Game/{k}.gamemat"\n     }}\n     Mass 0\n     Margin 0\n    }}\n   }}\n'
        t = re.sub(r'Name "\{[^"]+"', 'Name "%s"' % ref(x), tpl[:a], count=1)+m+tpl[b:]; i = [0]
        def sub(_): i[0] += 1; return 'TXOCommonClass "{%s}"' % g(f"{n}.txo{i[0]}")
        wr(x+".meta", re.sub(r'TXOCommonClass "\{[0-9A-F]{16}\}"', sub, t))
    for n in names: shutil.copyfile(f"{ST}/{n}.fbx", full(f"{A}{n}.fbx"))
    print(len(names), "models copied")
CH = json.load(open(os.path.join(HERE, "children.json")))
if STEP == "prefabs":
    for n in food+[OV]:
        r = (PF+n if n != OV else "Prefabs/Props/Bamiyan/"+n)+".et"; old = rd(r) if os.path.exists(full(r)) else ""; ids = re.findall(r'"\{?([0-9A-F]{16})\}?"', old) or [g(n+".id"), g(n+".mesh"), g(n+".body")]; simple(r, "EntityTemplateResourceClass")
        t = f'GenericEntity {{\n ID "{ids[0]}"\n components {{\n  MeshObject "{{{ids[1]}}}" {{\n   Object "{ref(A+n+".xob")}"\n  }}\n'
        if "Dastarkhan" not in n: t += f'  RigidBody "{{{ids[2]}}}" {{\n   LayerPreset "{"BuildingFireView" if n == OV else "PropFireView"}"\n   SimState Collision\n   ModelGeometry 1\n  }}\n'
        kids = CH.get(n.replace(F, ""), [])
        if kids: t += f'  Hierarchy "{{{g(n+".h")}}}" {{\n  }}\n'
        t += " }\n"
        if kids:
            t += " coords 0 0 0\n {\n"
            for i, (c, pos, ang) in enumerate(kids):
                cr = c if "/" in c else f"{PF}{F}{c}.et"; t += f'  GenericEntity : "{ref(cr)}" {{\n   ID "{g(f"{n}.c{i}")}"\n   components {{\n    Hierarchy "{{{g(f"{n}.ch{i}")}}}" {{\n    }}\n   }}\n   coords {" ".join(f"{v:g}" for v in pos)}\n'+(f'   angles {" ".join(f"{v:g}" for v in ang)}\n' if any(ang) else "")+"  }\n"
            t += " }\n"
        wr(r, t+"}\n")
    print("prefabs written")
if STEP == "check":
    bad = 0   # Workbench stamps a built file with the time of its source
    for n in names:
        fx = os.path.getmtime(full(f"{A}{n}.fbx"))
        for r in [f"{T}{n}_{k}.edds" for k in texs(n)]:
            if not os.path.exists(full(r)) or os.path.getmtime(full(r)) < os.path.getmtime(full(r[:-4]+"tif"))-2: print("STALE", r); bad += 1
        x = full(f"{A}{n}.xob")
        if not os.path.exists(x) or os.path.getmtime(x) < fx-2: print("STALE", x); bad += 1
        elif (n+"_Baked.emat").encode() not in open(x, "rb").read(): print("no material path in", n)
    print("stale:", bad, "of", len(names), "models")

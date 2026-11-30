"""Write emats, metas and prefab for Stairs_DesertStone_01. usage: python i_wb.py <Cliffs dir>"""
import json, os, random, re, sys
root = sys.argv[1]
N = "Stairs_DesertStone_01"; OLD = "Stairs_RedStone_01"
rel = f"Prefabs/Rocks/Cliffs/{N}"
d = os.path.join(root, N)
if os.path.exists(os.path.join(root, N + ".et")):
    sys.exit("prefab already exists, not overwriting")
h = lambda: "".join(random.choice("0123456789ABCDEF") for _ in range(16))
G = {k: h() for k in ("emat", "wood", "mask", "nmo", "xob", "et")}
rd = lambda p: open(p, encoding="utf-8").read()
def wr(p, s):
    open(p, "w", encoding="utf-8", newline="\n").write(s)
def meta(src, dst, guid, path):
    s = rd(src)
    wr(dst, re.sub(r'Name "\{[0-9A-F]+\}[^"]*"', f'Name "{{{guid}}}{path}"', s, count=1))
mpu = json.load(open(os.path.join(d, f"{N}_report.json")))["m_per_uv_unit"]
layers = [("CliffLayer_RockPorous", "456F9AC41EC2E1CA", "7DB72156C7B5B354", 2.0, 0),
          ("CliffLayer_SandstonePale", "0A95F13AD8712A95", "324D4AA80106780B", 2.7, 90),
          ("CliffLayer_StoneTan", "88C99B64B7A637E7", "B01120F66ED16579", 1.6, 0),
          ("CliffLayer_StoneDark", "695F589A45B69C59", "5187E3089CC1CEC7", 1.6, 0)]
L = ["MatPBRMulti {", ' SurfaceProperties "{D745FD8FC67DB26A}Common/Materials/Game/stone.gamemat"',
     f' MaskMap "{{{G["mask"]}}}{rel}/{N}_MASK.edds"', f' GlobalNMOMap "{{{G["nmo"]}}}{rel}/{N}_NMO.edds"']
for i, (name, gb, gn, rep, rot) in enumerate(layers, 1):
    t = round(mpu / rep, 2)
    if i > 1:
        L.append(f" Enabled_{i} 1")
    L += [f' BCR_{i} "{{{gb}}}Prefabs/Rocks/Cliffs/_Layers/{name}_BCR.edds"',
          f' NMO_{i} "{{{gn}}}Prefabs/Rocks/Cliffs/_Layers/{name}_NMO.edds"',
          f" UVTransform_{i} MatUVTransform {{", f"  TilingU {t}", f"  TilingV {t}"]
    if rot:
        L.append(f"  Rotation {rot}")
    L.append(" }")
L.append("}")
os.makedirs(os.path.join(d, "Data"), exist_ok=True)
wr(os.path.join(d, "Data", f"{N}.emat"), "\n".join(L))
wr(os.path.join(d, "Data", f"{N}_Wood.emat"), "\n".join([
    "MatPBRBasic {", " Color 0.75 0.73 0.7 1", " RoughnessScale 1.15",
    ' BCRMap "{ABB8EA1F813BED6C}Assets/Props/Bamiyan/Textures/Bamiyan_WeatheredPlanks_BCR.edds"',
    ' NMOMap "{9360518D584CBFF2}Assets/Props/Bamiyan/Textures/Bamiyan_WeatheredPlanks_NMO.edds"',
    " CavityFromAO 1", "}"]))
o = os.path.join(root, OLD)
em = os.path.join(o, "Data", f"{OLD}.emat.meta")
meta(em, os.path.join(d, "Data", f"{N}.emat.meta"), G["emat"], f"{rel}/Data/{N}.emat")
meta(em, os.path.join(d, "Data", f"{N}_Wood.emat.meta"), G["wood"], f"{rel}/Data/{N}_Wood.emat")
meta(os.path.join(o, f"{OLD}_MASK.edds.meta"), os.path.join(d, f"{N}_MASK.edds.meta"), G["mask"], f"{rel}/{N}_MASK.edds")
meta(os.path.join(o, f"{OLD}_NMO.edds.meta"), os.path.join(d, f"{N}_NMO.edds.meta"), G["nmo"], f"{rel}/{N}_NMO.edds")
x = rd(os.path.join(o, f"{OLD}.xob.meta"))
x = re.sub(r'Name "\{[0-9A-F]+\}[^"]*\.xob"', f'Name "{{{G["xob"]}}}{rel}/{N}.xob"', x, count=1)
a = x.index("   MaterialAssigns {"); b = x.index("   MeshParams {")
assign = "".join(f'    MaterialAssignClass "{{{h()}}}" {{\n     SourceMaterial "{src}"\n     AssignedMaterial "{{{G[k]}}}{rel}/Data/{src}.emat"\n    }}\n'
                 for src, k in ((N, "emat"), (N + "_Wood", "wood")))
x = x[:a] + "   MaterialAssigns {\n" + assign + "   }\n" + x[b:]
x = x.replace(OLD, N)
x = re.sub(r'(TXOCommonClass )"\{[0-9A-F]+\}"', lambda m: f'{m.group(1)}"{{{h()}}}"', x)
wr(os.path.join(d, f"{N}.xob.meta"), x)
wr(os.path.join(root, f"{N}.et"), f'''GenericEntity {{
 ID "{h()}"
 components {{
  MeshObject "{{{h()}}}" {{
   Object "{{{G["xob"]}}}{rel}/{N}.xob"
  }}
  RigidBody "{{{h()}}}" {{
   LayerPreset "BuildingFireView"
   SimState Collision
   ModelGeometry 1
  }}
 }}
}}''')
meta(os.path.join(root, f"{OLD}.et.meta"), os.path.join(root, f"{N}.et.meta"), G["et"], f"Prefabs/Rocks/Cliffs/{N}.et")
print("wrote", N, G)

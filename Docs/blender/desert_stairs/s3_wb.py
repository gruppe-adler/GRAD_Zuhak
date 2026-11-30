"""Materials, metas, prefabs (3 colours x 8 stones) and the generator prefab. usage: python s3_wb.py <addon root>"""
import json, os, random, re, sys

root = sys.argv[1]
REL = "Prefabs/Rocks/StairStones"
d = os.path.join(root, REL)
gen_script = open(os.path.join(root, "Scripts/Game/Generators/SP_StoneStairGeneratorEntity.c"), encoding="utf-8").read()
old_dir = os.path.join(root, "Prefabs/Rocks/Cliffs")
OLD = "Stairs_RedStone_01"
random.seed()
h = lambda: "".join(random.choice("0123456789ABCDEF") for _ in range(16))
rd = lambda p: open(p, encoding="utf-8").read()


def wr(p, s):
    if os.path.exists(p):
        sys.exit("refusing to overwrite " + p)
    os.makedirs(os.path.dirname(p), exist_ok=True)
    open(p, "w", encoding="utf-8", newline="\n").write(s)


def meta(src, dst, guid, path):
    wr(dst, re.sub(r'Name "\{[0-9A-F]+\}[^"]*"', f'Name "{{{guid}}}{path}"', rd(src), count=1))


rep = json.load(open(os.path.join(d, "Data", "SP_StairStones_report.json")))
mpu = rep["m_per_uv"]
mask, nmo = h(), h()
meta(os.path.join(old_dir, OLD, f"{OLD}_NMO.edds.meta"), os.path.join(d, "Data", "SP_StairStones_NMO.edds.meta"), nmo, f"{REL}/Data/SP_StairStones_NMO.edds")

L = "Prefabs/Rocks/Cliffs/_Layers"


def guid_of(path):
    return re.search(r'Name "\{([0-9A-F]+)\}', rd(os.path.join(root, path + ".meta"))).group(1)


def tex(name):
    p = f"{L}/{name}.edds"
    return f"{{{guid_of(p)}}}{p}"


emats = {}
for key, layer, repeat in (("Tan", "CliffLayer_StoneTan", 1.6), ("Grey", "CliffLayer_StoneDark", 1.6), ("Red", "CliffLayer_SandstonePale", 2.0)):
    g = h()
    name = f"SP_StairStone_{key}"
    t1, t2 = round(mpu / repeat, 2), round(mpu / 2.0, 2)
    wr(os.path.join(d, "Data", name + ".emat"), "\n".join([
        "MatPBRMulti {",
        ' SurfaceProperties "{D745FD8FC67DB26A}Common/Materials/Game/stone.gamemat"',
        f' GlobalNMOMap "{{{nmo}}}{REL}/Data/SP_StairStones_NMO.edds"',
        f' BCR_1 "{tex(layer + "_BCR")}"', f' NMO_1 "{tex(layer + "_NMO")}"',
        " UVTransform_1 MatUVTransform {", f"  TilingU {t1}", f"  TilingV {t1}", " }",
        "}"]))
    meta(os.path.join(old_dir, OLD, "Data", f"{OLD}.emat.meta"), os.path.join(d, "Data", name + ".emat.meta"), g, f"{REL}/Data/{name}.emat")
    emats[key] = f"{{{g}}}{REL}/Data/{name}.emat"

template = rd(os.path.join(old_dir, OLD, f"{OLD}.xob.meta"))
for n, name in enumerate(sorted(rep["stones"]), 1):
    xob = h()
    x = re.sub(r'Name "\{[0-9A-F]+\}[^"]*\.xob"', f'Name "{{{xob}}}{REL}/Data/{name}.xob"', template, count=1)
    a, b = x.index("   MaterialAssigns {"), x.index("   MeshParams {")
    x = (x[:a] + f'   MaterialAssigns {{\n    MaterialAssignClass "{{{h()}}}" {{\n     SourceMaterial "SP_StairStone"\n     AssignedMaterial "{emats["Tan"]}"\n    }}\n   }}\n' + x[b:])
    x = x.replace(OLD, name)
    x = re.sub(r'(TXOCommonClass )"\{[0-9A-F]+\}"', lambda m: f'{m.group(1)}"{{{h()}}}"', x)
    wr(os.path.join(d, "Data", name + ".xob.meta"), x)

    mesh_id, body_id = h(), h()
    base_guid = f"5A100000000{n:03d}01"[:16]
    guids = {k: f"5A10000000000{n}0{c}" for k, c in (("Tan", 1), ("Grey", 2), ("Red", 3))}
    for g in guids.values():
        if "{" + g + "}" not in gen_script:
            sys.exit("GUID missing from generator script: " + g)
    wr(os.path.join(d, name + ".et"), f'''GenericEntity {{
 ID "{h()}"
 components {{
  MeshObject "{{{mesh_id}}}" {{
   Object "{{{xob}}}{REL}/Data/{name}.xob"
   LODFactors {{
    4 4 4 4
   }}
   PixelSizeScale 4
   ObjectHeightmapBias 1
  }}
  RigidBody "{{{body_id}}}" {{
   LayerPreset "BuildingFireView"
   SimState Collision
   ModelGeometry 1
  }}
 }}
}}''')
    et_meta = os.path.join(old_dir, f"{OLD}.et.meta")
    meta(et_meta, os.path.join(d, name + ".et.meta"), guids["Tan"], f"{REL}/{name}.et")
    for key in ("Grey", "Red"):
        vn = f"{name}_{key}"
        wr(os.path.join(d, vn + ".et"), f'''GenericEntity : "{{{guids["Tan"]}}}{REL}/{name}.et" {{
 ID "{h()}"
 components {{
  MeshObject "{{{mesh_id}}}" {{
   Materials {{
    MaterialAssignClass "{{{h()}}}" {{
     SourceMaterial "SP_StairStone"
     AssignedMaterial "{emats[key]}"
    }}
   }}
  }}
 }}
}}''')
        meta(et_meta, os.path.join(d, vn + ".et.meta"), guids[key], f"{REL}/{vn}.et")

gen = h()
gp = "Prefabs/Generators/SP_StoneStairGenerator.et"
wr(os.path.join(root, gp), f'SP_StoneStairGeneratorEntity {{\n ID "{h()}"\n}}')
meta(os.path.join(old_dir, f"{OLD}.et.meta"), os.path.join(root, gp + ".meta"), gen, gp)
print("wrote materials, 24 stone prefabs, generator prefab")

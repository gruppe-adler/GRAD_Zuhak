"""Materials, xob metas and prefabs for the earth step pieces. usage: python s10_earth_wb.py <addon root>"""
import json
import os
import random
import re
import sys

root = sys.argv[1]
REL = "Prefabs/Rocks/StairStones/Earth"
d = os.path.join(root, REL)
old_dir = os.path.join(root, "Prefabs/Rocks/Cliffs")
OLD = "Stairs_RedStone_01"
DIRT = "{C3691F2D8FE0234F}Common/Materials/Game/dirt.gamemat"
h = lambda: "".join(random.choice("0123456789ABCDEF") for _ in range(16))
rd = lambda p: open(p, encoding="utf-8").read()


def wr(p, s):
    if os.path.exists(p):
        sys.exit("refusing to overwrite " + p)
    open(p, "w", encoding="utf-8", newline="\n").write(s)


def meta(src, dst, guid, path):
    wr(dst, re.sub(r'Name "\{[0-9A-F]+\}[^"]*"', f'Name "{{{guid}}}{path}"', rd(src), count=1))


def tex(name):
    p = f"Prefabs/Rocks/Cliffs/_Layers/{name}.edds"
    g = re.search(r'Name "\{([0-9A-F]+)\}', rd(os.path.join(root, p + ".meta"))).group(1)
    return f"{{{g}}}{p}"


emat_meta = os.path.join(old_dir, OLD, "Data", f"{OLD}.emat.meta")
top_guid, face_guid = h(), h()
# top: shows the painted terrain (vertex colour R = 0), own dirt at the front lip (R = 1); set up as the cliff tops
wr(os.path.join(d, "Data", "SP_StairEarth_Top.emat"), "\n".join([
    'MatTerrainObject : "{003244BB00581E06}Common/Materials/default_MatTerrainObj_TerrShadows.emat" {',
    " Color 1 1 1 1",
    f' BCRMap "{tex("CliffLayer_ScreeWarm_BCR")}"',
    f' NMOMap "{tex("CliffLayer_Scree_NMO")}"',
    " ClutterThresholdAngle 20",
    " UseOnTerrainHeightmapShadows 0",
    " MaterialBlendUseVertexColor R",
    " MaterialBlendUseTerrainDistance 0",
    "}"]))
wr(os.path.join(d, "Data", "SP_StairEarth_Face.emat"), "\n".join([
    "MatPBRMulti {",
    f' SurfaceProperties "{DIRT}"',
    f' BCR_1 "{tex("CliffLayer_ScreeWarm_BCR")}"',
    f' NMO_1 "{tex("CliffLayer_Scree_NMO")}"',
    "}"]))
for name, g in (("SP_StairEarth_Top", top_guid), ("SP_StairEarth_Face", face_guid)):
    meta(emat_meta, os.path.join(d, "Data", name + ".emat.meta"), g, f"{REL}/Data/{name}.emat")

report = json.load(open(os.path.join(d, "Data", "SP_StairEarth_report.json")))
template = rd(os.path.join(old_dir, OLD, f"{OLD}.xob.meta"))
kinds = {"Mid": 1, "Left": 2, "Right": 3}
for name in sorted(report):
    kind, num = name.split("_")[2], int(name.split("_")[3])
    guid = f"5A1E00000000{kinds[kind]:02d}{num:02d}"
    xob = h()
    x = re.sub(r'Name "\{[0-9A-F]+\}[^"]*\.xob"', f'Name "{{{xob}}}{REL}/Data/{name}.xob"', template, count=1)
    a, b = x.index("   MaterialAssigns {"), x.index("   MeshParams {")
    assign = "".join(f'    MaterialAssignClass "{{{h()}}}" {{\n     SourceMaterial "{m}"\n     AssignedMaterial "{{{g}}}{REL}/Data/{m}.emat"\n    }}\n'
                     for m, g in (("SP_StairEarth_Top", top_guid), ("SP_StairEarth_Face", face_guid)))
    x = x[:a] + "   MaterialAssigns {\n" + assign + "   }\n" + x[b:]
    x = x.replace(OLD, name).replace("{D745FD8FC67DB26A}Common/Materials/Game/stone.gamemat", DIRT)
    x = re.sub(r'(TXOCommonClass )"\{[0-9A-F]+\}"', lambda m: f'{m.group(1)}"{{{h()}}}"', x)
    wr(os.path.join(d, "Data", name + ".xob.meta"), x)
    wr(os.path.join(d, name + ".et"), f'''GenericEntity {{
 ID "{h()}"
 components {{
  MeshObject "{{{h()}}}" {{
   Object "{{{xob}}}{REL}/Data/{name}.xob"
   LODFactors {{
    4 4
   }}
   PixelSizeScale 4
   ObjectHeightmapBias 1
  }}
  RigidBody "{{{h()}}}" {{
   LayerPreset "BuildingFireView"
   SimState Collision
   ModelGeometry 1
  }}
 }}
}}''')
    meta(os.path.join(old_dir, f"{OLD}.et.meta"), os.path.join(d, name + ".et.meta"), guid, f"{REL}/{name}.et")
    print(name, guid)

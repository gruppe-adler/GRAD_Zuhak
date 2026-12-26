"""Surface GZ_TanSandstoneDirt_01 (soft tan soil with real relief) and its stones: writes materials, clutter settings and metas -> ~/Documents/Shashpul_ground/engine. The textures come from gz_ground_sand.py, the stones from gz_stones_tan.py.
How the terrain shader mixes (read from ps_enfterrain_detail): near = Color * (detail + MiddleBCRBlend * MiddleColor * (middle map - its mean)), far = Color * MiddleColor * middle map.
So MiddleColor * mean of the middle map has to equal the mean of the detail map, or the ground changes colour with the distance; and a middle map with stones in it draws those stones enlarged over everything.
NHO: R, G = normal (DirectX), B = height for parallax and blending (not the normal's Z), A = occlusion"""
import hashlib, os, re
ADDON = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', '..')); EN = os.path.join(os.path.expanduser('~'), 'Documents', 'Shashpul_ground', 'engine')
gid = lambda p: hashlib.sha1(('gzground:' + p).encode()).hexdigest()[:16].upper(); ref = lambda p: '{%s}%s' % (gid(p), p); rd = lambda p: open(os.path.join(ADDON, p), encoding='utf-8').read()


def put(p, t, like=None, sub=()):
    f = os.path.join(EN, p); os.makedirs(os.path.dirname(f), exist_ok=True)
    if t is not None: open(f, 'w', newline='\n', encoding='utf-8').write(t)
    if like:
        m = re.sub(r'Name "[^"]+"', lambda _: 'Name "%s"' % ref(p), rd(like + '.meta'), count=1)
        for a, b in sub: assert re.search(a, m), a; m = re.sub(a, lambda _: b, m)
        open(f + '.meta', 'w', newline='\n', encoding='utf-8').write(m)


SF = 'Terrains/Common/Surfaces/'; T = SF + 'Data/GZ_TanSandstoneSand_'; L = 'Prefabs/Rocks/Cliffs/_Layers/CliffLayer_'; ST = 'Assets/Clutter/Rocks/'; CC = 'Configs/Clutter/'; RED = 'c_stones_sharp_small_01_red'
put(T + 'BCR.edds', None, L + 'SandCream_BCR.edds'); put(T + 'NHO.edds', None, L + 'Sand_NHO.edds')
MEAN, MID = (0.399, 0.223, 0.133), (0.518, 0.489, 0.467)          # linear means: our detail map, the game's Dirt_03 middle map (soft clouds, no stones)
SET = CC + 'Sets/c_set_Dirt_01_tan.conf'; COL = CC + 'Collections/c_collection_Dirt_01_tan.conf'
put(SF + 'GZ_TanSandstoneDirt_01.emat', """TerrainMaterial {
 Color 0.8 0.8 0.8 1
 SurfaceProperties "{C3691F2D8FE0234F}Common/Materials/Game/dirt.gamemat"
 BCRMap "%s"
 NHOMap "%s"
 ScaleUV 4
 ParallaxScale 0.03
 SatMapBlend 0
 LocalShadowBias 0.3
 CavityFromAO 0.5
 DetailMaxDistance 150
 DetailBlendDistance 150
 ClutterConfig "%s"
 DebugColor 0.397 0.352 0.279 1
 MiddleColor %.3f %.3f %.3f 1
 BCRMiddleMap "{94CACD2D0DE2C3D5}Terrains/Common/Surfaces/Data/Dirt_03_Middle_BCR.edds"
 NHOMiddleMap "{AC1276BFD495914B}Terrains/Common/Surfaces/Data/Dirt_03_Middle_NHO.edds"
 MiddleScaleUV 40
 MiddleNOBlend 0.5
 MiddleNOPower 0.7
 MiddleBCRBlend 1
 WetnessScale 0.85
 WaterAccumDetail 0.9
 WaterAccumMiddle 1.5
 WetnessFadeSize 250
}
""" % ((ref(T + 'BCR.edds'), ref(T + 'NHO.edds'), ref(SET)) + tuple(a / b for a, b in zip(MEAN, MID))))          # keeps its own meta and GUID: the terrain finds it by that
guid = lambda p: re.search(r'Name "([^"]+)"', rd(p + '.edds.meta')).group(1)


def stones(kind, color):
    """stone material, three clutter entries, collection and set in one colour. chance = percent per spot, whole numbers only: 0.5 breaks the whole file"""
    e = ST + 'Data/c_stones_sandstone_%s.emat' % kind; rows = []; col, st = CC + 'Collections/c_collection_Dirt_01_%s.conf' % kind, CC + 'Sets/c_set_Dirt_01_%s.conf' % kind
    put(e, 'MatPBRBasic {\n SurfaceProperties "{78A2340C9A594A54}Prefabs/Rocks/_Shared/Rock_Hard.gamemat"\n Color %s 1\n BCRMap "%s"\n NMOMap "%s"\n}\n' % (color, guid(L + 'SandstonePaleCream_BCR'), guid(L + 'SandstonePale_NMO')), ST + 'Data/%s.emat' % RED)
    for i, (chance, lo, hi, dense) in enumerate(((2, 0.7, 1.2, 0.7), (2, 0.6, 1.1, 0.7), (1, 0.6, 1.0, 0.5)), 1):
        n = 'c_stones_sandstone_%s_0%d' % (kind, i); x = ST + n + '.xob'; c = CC + n + '.conf'
        put(x, None, ST + RED + '.xob', ((r'SourceMaterial "[^"]+"', 'SourceMaterial "c_stones_sandstone_tan"'), (r'AssignedMaterial "[^"]+"', 'AssignedMaterial "%s"' % ref(e)), (r'   MeshParams \{\n(?:.*\n)*?   \}\n', '')))
        put(c, 'ClutterConfig : "{AB8D546E6C0FE8D1}Configs/Clutter/c_stones_sharp_small_01.conf" {\n Model "%s"\n MinScale %g\n MaxScale %g\n ZenithAngle 3\n Overlap 0\n Density %g\n}\n' % (ref(x), lo, hi, dense), CC + RED + '.conf'); rows.append('  ClutterDefinition "{%s}" {\n   ClutterConfig "%s"\n   Occurrence %d\n  }\n' % ('5486882E3D81C1C0' if i == 1 else gid('def%s%d' % (kind, i)), ref(c), chance))
    put(col, 'ClutterCollection : "{B23DA4857A5677A8}Configs/Clutter/Collections/c_collection_Dirt_01.conf" {\n Clutter {\n%s }\n}\n' % ''.join(rows), CC + 'Collections/c_collection_Dirt_01_red.conf')
    put(st, 'ClutterSet : "{B724D485F688074D}Configs/Clutter/Sets/c_set_Dirt_01.conf" {\n ClutterSet {\n  "%s"\n }\n}\n' % ref(col), CC + 'Sets/c_set_Dirt_01_red.conf')


stones('tan', '0.33 0.203 0.142'); stones('grey', '0.21 0.155 0.13')          # each a little darker than its ground
# grey surface: its own stones, and the same grey near and far. It uses one sand photo for both maps, so MiddleColor has to be 1 (0.23 made it four times darker in the distance); the near variation stays as weak as it was
t = rd(SF + 'GZ_GreySandstoneDirt_01.emat')
for a, b in ((r'ClutterConfig "[^"]+"', 'ClutterConfig "%s"' % ref(CC + 'Sets/c_set_Dirt_01_grey.conf')), (r'MiddleColor .*', 'MiddleColor 1 1 1 1'), (r'MiddleScaleUV .*', 'MiddleScaleUV 40'), (r'MiddleBCRBlend .*', 'MiddleBCRBlend 0.22')): t, n = re.subn(a, b, t, count=1); assert n == 1, a
put(SF + 'GZ_GreySandstoneDirt_01.emat', t)
print(sum(len(f) for _, _, f in os.walk(EN)), 'files in', EN)

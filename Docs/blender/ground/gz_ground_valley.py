"""Green valley floor and sparse stones on the dark soil -> ~/Documents/Shashpul_ground/valley (install from there: metas, then .conf, .emat).
GrassTakistan_Light lies almost only in the irrigated valley (96 % of its paint), so it is a lush meadow: the game's lawn as ground, our own blades (short fresh tufts, a few seed heads and leafy stems) and the game's clover, dandelion and plantain.
Those three plants are the ones Grass_01 already uses: the engine draws at most 32 different clutter models at a time, and procedural blades (PlantMat) do not count."""
import hashlib, os, re
ADDON = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', '..')); OUT = os.path.join(os.path.expanduser('~'), 'Documents', 'Shashpul_ground', 'valley')
gid = lambda p: hashlib.sha1(('gzground:' + p).encode()).hexdigest()[:16].upper(); ref = lambda p: '{%s}%s' % (gid(p), p); rd = lambda p: open(os.path.join(ADDON, p), encoding='utf-8').read()


def put(p, t, like=None):
    f = os.path.join(OUT, p); os.makedirs(os.path.dirname(f), exist_ok=True); open(f, 'w', newline='\n', encoding='utf-8').write(t)
    if like: open(f + '.meta', 'w', newline='\n', encoding='utf-8').write(re.sub(r'Name "[^"]+"', lambda _: 'Name "%s"' % ref(p), rd(like + '.meta'), count=1))


SF, PL, CC = 'Terrains/Common/Surfaces/', 'Assets/Clutter/Procedural/', 'Configs/Clutter/'; BL = PL + 'GZ_cp_grass_valley.emat'; COL = CC + 'Collections/c_collection_Dirt_01_tan_sparse.conf'; SET = CC + 'Sets/c_set_Dirt_01_tan_sparse.conf'
put(BL, '''Grass : "{88FEC87334161DE1}Assets/Clutter/Procedural/cp_grass_01.emat" {
 Color 0.8 1 0.7 1
 SatMapLerp 0
 Plants 16
 BladesCount 3
 Height 0.34
 HeightRandomOffset 0.14
 Zenith 12
 Overlap 0.1
 Distribution "6 5 4 1 1"
 ScaleDistribution "1 0.75 0.9 1.7 1.4"
 ZenithDistribution "5 0 0 0 0"
 DistributionAtlasUVs {
  0 0.65 0.68 0.98
  0 0.31 0.68 0.98
  0.345 0.65 0.68 0.98
  0.68 0.99 0.02 0.47
  0.7 0.97 0.52 0.98
 }
}
''', PL + 'GZ_cp_grass_dry.emat')
put(SF + 'GrassTakistan_Light.emat', '''TerrainMaterial : "{5E80F5F438B08C00}Terrains/Common/Surfaces/Grass_01.emat" {
 Color 0.85 1 0.8 1
 SatMapBlend 0
 PlantMat "%s"
}
''' % ref(BL))          # keeps its own meta and GUID: the terrain finds it by that
rows = [('5486882E3D81C1C0', 1), (gid('deftan2'), 2), (gid('deftan3'), 3)]
stone = {n: re.search(r'Name "([^"]+)"', rd(CC + 'c_stones_sandstone_tan_0%d.conf.meta' % n)).group(1) for n in (1, 2, 3)}
put(COL, 'ClutterCollection : "{B23DA4857A5677A8}Configs/Clutter/Collections/c_collection_Dirt_01.conf" {\n Clutter {\n%s }\n}\n' % ''.join('  ClutterDefinition "{%s}" {\n   ClutterConfig "%s"\n   Occurrence 1\n  }\n' % (g, stone[n]) for g, n in rows), CC + 'Collections/c_collection_Dirt_01_tan.conf')
put(SET, 'ClutterSet : "{B724D485F688074D}Configs/Clutter/Sets/c_set_Dirt_01.conf" {\n ClutterSet {\n  "%s"\n }\n}\n' % ref(COL), CC + 'Sets/c_set_Dirt_01_tan.conf')
print('written to', OUT)

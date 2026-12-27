"""Dry steppe for the hills (GZ_DrySteppe_01) and a second short green grass for the valley (GZ_Grass_Green_02_Short) -> ~/Documents/Shashpul_ground/hill. They took the places of Grass_02_aut and Grass_03_coastal in the terrain's surface list; Grass_03 became GZ_Grass_Green_01_Short.
Textures: gz_ground_steppe.py. Plants: procedural straw tufts, a little wormwood (Artemisia, the usual steppe plant there), a few tan stones: one new clutter model only (the engine draws at most 32)."""
import os, re, shutil
import gz_ground_valley as v
v.OUT = os.path.join(os.path.expanduser('~'), 'Documents', 'Shashpul_ground', 'hill'); put, ref, gid, rd, SF, PL, CC = v.put, v.ref, v.gid, v.rd, v.SF, v.PL, v.CC
T = SF + 'Data/GZ_DrySteppe_'; SRC = os.path.join(os.path.expanduser('~'), 'Documents', 'Shashpul_ground', 'steppe'); MEAN, MID = (0.367, 0.233, 0.139), (0.518, 0.489, 0.467)
for k in ('BCR', 'NHO'):
    put(T + k + '.edds', '', SF + 'Data/GZ_TanSandstoneSand_%s.edds' % k); os.remove(os.path.join(v.OUT, T + k + '.edds')); shutil.copyfile(os.path.join(SRC, T + k + '.tif'), os.path.join(v.OUT, T + k + '.tif'))
    m = os.path.join(v.OUT, T + k + '.edds.meta'); s = open(m, encoding='utf-8').read(); s = s.replace('GZ_TanSandstoneSand_', 'GZ_DrySteppe_'); open(m, 'w', newline='\n', encoding='utf-8').write(s)
BL, WW = PL + 'GZ_cp_grass_steppe.emat', CC + 'c_wormwood_steppe_01.conf'; COL, SET = CC + 'Collections/c_collection_steppe_01.conf', CC + 'Sets/c_set_steppe_01.conf'
put(BL, '''Grass : "{88FEC87334161DE1}Assets/Clutter/Procedural/cp_grass_01.emat" {
 Color 1 0.92 0.72 1
 SatMapLerp 0
 Plants 7
 BladesCount 2
 Height 0.24
 HeightRandomOffset 0.12
 Zenith 14
 Distribution "5 4 2 1 1"
 ScaleDistribution "0.8 0.7 1 1.2 0.6"
 ZenithDistribution "8 0 0 0 0"
 DistributionAtlasUVs {
  0 0.65 0.33 0.65
  0 0.37 0.37 0.65
  0.38 0.65 0.37 0.65
  0.68 0.99 0.02 0.47
  0 0.3 0.37 0.65
 }
}
''', PL + 'GZ_cp_grass_dry.emat')
put(WW, 'ClutterConfig {\n Model "{5178AE2988466024}Assets/Clutter/Vegetation/Plant/Artemisia_vulgaris/c_Artemisia_vulgaris_01.xob"\n MinScale 0.35\n MaxScale 0.7\n UseTerrainNormal 1\n ZenithAngle 10\n Overlap 0.8\n Density 0.05\n ThinningDistance 0.25\n LodBias 3.5\n}\n', CC + 'c_stones_sandstone_tan_01.conf')
rows = [('5486882E3D81C1C0', ref(WW), 3), (gid('defst1'), v.stone[2], 1), (gid('defst2'), v.stone[3], 1)]
put(COL, 'ClutterCollection : "{B23DA4857A5677A8}Configs/Clutter/Collections/c_collection_Dirt_01.conf" {\n Clutter {\n%s }\n}\n' % ''.join('  ClutterDefinition "{%s}" {\n   ClutterConfig "%s"\n   Occurrence %d\n  }\n' % r for r in rows), CC + 'Collections/c_collection_Dirt_01_tan.conf')
put(SET, 'ClutterSet : "{B724D485F688074D}Configs/Clutter/Sets/c_set_Dirt_01.conf" {\n ClutterSet {\n  "%s"\n }\n}\n' % ref(COL), CC + 'Sets/c_set_Dirt_01_tan.conf')
s = rd(SF + 'GZ_TanSandstoneDirt_01.emat')
for a, b in ((r'(?m)^ Color .*', ' Color 0.78 0.86 0.9 1'), (r'BCRMap "[^"]+TanSandstoneSand_BCR.edds"', 'BCRMap "%s"' % ref(T + 'BCR.edds')), (r'NHOMap "[^"]+TanSandstoneSand_NHO.edds"', 'NHOMap "%s"' % ref(T + 'NHO.edds')), (r'ClutterConfig "[^"]+"', 'PlantMat "%s"\n ClutterConfig "%s"' % (ref(BL), ref(SET))), (r'MiddleColor .*', 'MiddleColor %.3f %.3f %.3f 1' % tuple(a / b for a, b in zip(MEAN, MID))), (r'DebugColor .*', 'DebugColor 0.62 0.52 0.25 1')): s, n = re.subn(a, lambda _: b, s, count=1); assert n == 1, a
put(SF + 'GZ_DrySteppe_01.emat', s, SF + 'GZ_TanSandstoneDirt_01.emat')
put(SF + 'GZ_Grass_Green_02_Short.emat', 'TerrainMaterial : "{5E80F5F438B08C00}Terrains/Common/Surfaces/Grass_01.emat" {\n Color 0.9 1 0.6 1\n SatMapBlend 0\n PlantMat "{5628036192A4CC5A}Assets/Clutter/Procedural/cp_grass_01_short.emat"\n}\n', SF + 'GZ_Grass_Green_01_Short.emat')
print('written to', v.OUT)

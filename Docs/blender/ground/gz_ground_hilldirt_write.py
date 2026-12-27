"""Material, stones and metas of GZ_HillDirt_01 -> ~/Documents/Shashpul_ground/hilldirt. Textures: gz_ground_hilldirt.py, stone models: gz_stones_tan.py (tan 04 to 06) into <staging>/stones.
Two collections and one of the game's patch masks: thin scatter nearly everywhere, stony patches in between, no plants: those come from the scrub generator, clutter cannot be kept off steep slopes. The base-game surface stamped one ready-made group of 11 stones on 30 % of all spots."""
import os, re, shutil
import gz_ground_valley as v
W = os.path.join(os.path.expanduser('~'), 'Documents', 'Shashpul_ground'); v.OUT = W + '/hilldirt'; put, ref, gid, rd, SF, CC = v.put, v.ref, v.gid, v.rd, v.SF, v.CC; T, ST = SF + 'Data/GZ_HillDirt_', 'Assets/Clutter/Rocks/'
MEAN, MID = [[float(x) for x in l.split()] for l in open(W + '/hilldirt_means.txt')]
for k in ('BCR', 'NHO', 'Middle_BCR', 'Middle_NHO'):
    put(T + k + '.edds', '', SF + 'Data/GZ_TanSandstoneSand_%s.edds' % k[-3:]); os.remove(os.path.join(v.OUT, T + k + '.edds'))
emat = re.search(r'AssignedMaterial "([^"]+)"', rd(ST + 'c_stones_sandstone_tan_01.xob.meta')).group(1); C = {i: v.stone[i] for i in (1, 2, 3)}
for i, (lo, hi, dense) in {4: (.8, 1.3, .7), 5: (.6, 1.25, .5), 6: (.75, 1.2, .6)}.items():
    n = 'c_stones_sandstone_tan_0%d' % i; x = ST + n + '.xob'; c = CC + n + '.conf'; f = os.path.join(v.OUT, x); os.makedirs(os.path.dirname(f), exist_ok=True); shutil.copyfile(W + '/stones/%s.fbx' % n, f[:-4] + '.fbx')
    m = re.sub(r'Name "[^"]+"', lambda _: 'Name "%s"' % ref(x), rd(ST + 'c_stones_sandstone_tan_01.xob.meta'), count=1); m = re.sub(r'   MeshParams \{\n(?:.*\n)*?   \}\n', '', m); assert emat in m; open(f + '.meta', 'w', newline='\n', encoding='utf-8').write(m); C[i] = ref(c)
    put(c, 'ClutterConfig : "{AB8D546E6C0FE8D1}Configs/Clutter/c_stones_sharp_small_01.conf" {\n Model "%s"\n MinScale %g\n MaxScale %g\n ZenithAngle 3\n Overlap 0\n Density %g\n}\n' % (ref(x), lo, hi, dense), CC + 'c_stones_sandstone_tan_01.conf')
K = []
for kind, rows in (('thin', ((4, 3), (5, 2), (6, 2))), ('stony', ((4, 8), (5, 6), (6, 6), (1, 3), (2, 3), (3, 2)))):
    c = CC + 'Collections/c_collection_hill_%s_01.conf' % kind; K.append(ref(c)); put(c, 'ClutterCollection : "{B23DA4857A5677A8}Configs/Clutter/Collections/c_collection_Dirt_01.conf" {\n Clutter {\n%s }\n}\n' % ''.join('  ClutterDefinition "{%s}" {\n   ClutterConfig "%s"\n   Occurrence %d\n  }\n' % ('5486882E3D81C1C0' if j == 0 else gid('hill%s%d' % (kind, j)), C[i], o) for j, (i, o) in enumerate(rows)), CC + 'Collections/c_collection_Dirt_01_tan.conf')
SET = CC + 'Sets/c_set_hill_01.conf'; put(SET, 'ClutterSet {\n DistributionMap "{6FD6E8D733AFB3BA}Assets/Clutter/Masks/c_set_MountainGrass_01_CMASK.edds"\n DistributionMapUvScale 90\n ClutterSet {\n  "%s"\n  "%s"\n }\n}\n' % tuple(K), CC + 'Sets/c_set_Dirt_01_tan.conf')
s = """TerrainMaterial {
 Color 0.593 0.647 0.671 1
 SurfaceProperties "{92113D135268D329}Common/Materials/Game/soil.gamemat"
 BCRMap "%s"
 NHOMap "%s"
 ScaleUV 4
 ParallaxScale 0.04
 SatMapBlend 0
 LocalShadowBias 0.3
 CavityFromAO 0.5
 DetailMaxDistance 150
 DetailBlendDistance 150
 ClutterConfig "%s"
 DebugColor 0.502 0.376 0 1
 MiddleColor %.3f %.3f %.3f 1
 BCRMiddleMap "%s"
 NHOMiddleMap "%s"
 MiddleScaleUV 57
 MiddleNOBlend 0.7
 MiddleNOPower 1
 MiddleBCRBlend 0.45
 WetnessScale 0.85
 WaterAccumDetail 0.75
 WaterAccumMiddle 0.5
}
""" % ((ref(T + 'BCR.edds'), ref(T + 'NHO.edds'), ref(SET)) + tuple(a / b for a, b in zip(MEAN, MID)) + (ref(T + 'Middle_BCR.edds'), ref(T + 'Middle_NHO.edds'))); put(SF + 'GZ_HillDirt_01.emat', s, SF + 'GZ_TanSandstoneDirt_01.emat'); print('written to', v.OUT)

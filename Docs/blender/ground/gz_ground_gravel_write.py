"""Material GZ_GravelDirt_01, which takes the place of DirtTakistan_Dark: the pale gravel of gz_ground_gravel.py, few stones -> ~/Documents/Shashpul_ground/gravel.
Imports gz_ground_hilldirt_write.py for the stone configs and helpers (that rewrites its staging folder, nothing in the addon)."""
import os
import gz_ground_hilldirt_write as h
v = h.v; v.OUT = h.W + '/gravel'; put, ref, gid, SF, CC, C = h.put, h.ref, h.gid, h.SF, h.CC, h.C; T = SF + 'Data/GZ_GravelDirt_'
MEAN, MID = [[float(x) for x in l.split()] for l in open(h.W + '/graveldirt_means.txt')]
for k in ('BCR', 'NHO', 'Middle_BCR', 'Middle_NHO'):
    put(T + k + '.edds', '', SF + 'Data/GZ_TanSandstoneSand_%s.edds' % k[-3:]); os.remove(os.path.join(v.OUT, T + k + '.edds'))
c = CC + 'Collections/c_collection_gravel_stony_01.conf'
put(c, 'ClutterCollection : "{B23DA4857A5677A8}Configs/Clutter/Collections/c_collection_Dirt_01.conf" {\n Clutter {\n%s }\n}\n' % ''.join('  ClutterDefinition "{%s}" {\n   ClutterConfig "%s"\n   Occurrence %d\n  }\n' % ('5486882E3D81C1C0' if j == 0 else gid('gravelstony%d' % j), C[i], o) for j, (i, o) in enumerate(((1, 2), (2, 1), (3, 2)))), CC + 'Collections/c_collection_Dirt_01_tan.conf')
SET = CC + 'Sets/c_set_gravel_01.conf'; put(SET, 'ClutterSet {\n DistributionMap "{6FD6E8D733AFB3BA}Assets/Clutter/Masks/c_set_MountainGrass_01_CMASK.edds"\n DistributionMapUvScale 70\n ClutterSet {\n  "%s"\n  "%s"\n }\n}\n' % (ref(CC + 'Collections/c_collection_Dirt_01_tan_sparse.conf'), ref(c)), CC + 'Sets/c_set_Dirt_01_tan.conf')
s = """TerrainMaterial {
 Color 0.530 0.530 0.515 1
 SurfaceProperties "{C3691F2D8FE0234F}Common/Materials/Game/dirt.gamemat"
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
 DebugColor 0.34 0.27 0.24 1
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
""" % ((ref(T + 'BCR.edds'), ref(T + 'NHO.edds'), ref(SET)) + tuple(a / b for a, b in zip(MEAN, MID)) + (ref(T + 'Middle_BCR.edds'), ref(T + 'Middle_NHO.edds')))
put(SF + 'GZ_GravelDirt_01.emat', s, SF + 'GZ_TanSandstoneDirt_01.emat'); print('written to', v.OUT)

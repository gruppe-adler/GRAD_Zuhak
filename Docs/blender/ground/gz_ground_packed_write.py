"""Material and scatter of GZ_PackedEarth_01, which takes the place of Dirt_03 -> ~/Documents/Shashpul_ground/packed. Textures: gz_ground_packed.py; middle map: the hill soil's.
Imports gz_ground_hilldirt_write.py for the stone and scrub configs and helpers (that rewrites its staging folder, nothing in the addon)."""
import os
import gz_ground_hilldirt_write as h
v = h.v; v.OUT = h.W + '/packed'; put, ref, gid, SF, CC, C = h.put, h.ref, h.gid, h.SF, h.CC, h.C; T, M = SF + 'Data/GZ_PackedEarth_', SF + 'Data/GZ_HillDirt_Middle_'
MEAN = [float(x) for x in open(h.W + '/packedearth_means.txt').read().split()[:3]]
for k in ('BCR', 'NHO'):
    put(T + k + '.edds', '', SF + 'Data/GZ_TanSandstoneSand_%s.edds' % k); os.remove(os.path.join(v.OUT, T + k + '.edds'))
K = []
for kind, rows in (('bare', ((5, 1),)), ('stony', ((5, 2), (6, 1)))):          # beaten ground: next to no stones; two ready models of the hill soil, so no further models
    c = CC + 'Collections/c_collection_packed_%s_01.conf' % kind; K.append(ref(c)); put(c, 'ClutterCollection : "{B23DA4857A5677A8}Configs/Clutter/Collections/c_collection_Dirt_01.conf" {\n Clutter {\n%s }\n}\n' % ''.join('  ClutterDefinition "{%s}" {\n   ClutterConfig "%s"\n   Occurrence %d\n  }\n' % ('5486882E3D81C1C0' if j == 0 else gid('packed%s%d' % (kind, j)), C[i], o) for j, (i, o) in enumerate(rows)), CC + 'Collections/c_collection_Dirt_01_tan.conf')
SET = CC + 'Sets/c_set_packed_01.conf'; put(SET, 'ClutterSet {\n DistributionMap "{6FD6E8D733AFB3BA}Assets/Clutter/Masks/c_set_MountainGrass_01_CMASK.edds"\n DistributionMapUvScale 80\n ClutterSet {\n  "%s"\n  "%s"\n }\n}\n' % tuple(K), CC + 'Sets/c_set_Dirt_01_tan.conf')
s = """TerrainMaterial {
 Color 0.593 0.593 0.593 1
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
 DebugColor 0.447 0.41 0.3 1
 MiddleColor %.3f %.3f %.3f 1
 BCRMiddleMap "%s"
 NHOMiddleMap "%s"
 MiddleScaleUV 49
 MiddleNOBlend 0.7
 MiddleNOPower 1
 MiddleBCRBlend 0.45
 WetnessScale 0.85
 WaterAccumDetail 0.75
 WaterAccumMiddle 0.5
}
""" % ((ref(T + 'BCR.edds'), ref(T + 'NHO.edds'), ref(SET)) + tuple(a / b for a, b in zip(MEAN, h.MID)) + (ref(M + 'BCR.edds'), ref(M + 'NHO.edds')))
put(SF + 'GZ_PackedEarth_01.emat', s, SF + 'GZ_TanSandstoneDirt_01.emat'); print('written to', v.OUT)

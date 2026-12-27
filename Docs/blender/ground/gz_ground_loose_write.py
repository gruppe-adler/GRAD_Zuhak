"""Material and stones of GZ_LooseEarth_01, which takes the place of Dirt_01 -> ~/Documents/Shashpul_ground/loose. Textures: gz_ground_loose.py; middle map: the gravel's.
Few stones and no plants: a third of this ground lies under the river. Imports gz_ground_hilldirt_write.py for the stone configs and helpers (that rewrites its staging folder, nothing in the addon)."""
import os
import gz_ground_hilldirt_write as h
v = h.v; v.OUT = h.W + '/loose'; put, ref, gid, SF, CC, C = h.put, h.ref, h.gid, h.SF, h.CC, h.C; T, M = SF + 'Data/GZ_LooseEarth_', SF + 'Data/GZ_GravelDirt_Middle_'
MEAN = [float(x) for x in open(h.W + '/looseearth_means.txt').read().split()[:3]]; MID = [float(x) for x in open(h.W + '/graveldirt_means.txt').read().split()[3:6]]
for k in ('BCR', 'NHO'):
    put(T + k + '.edds', '', SF + 'Data/GZ_TanSandstoneSand_%s.edds' % k); os.remove(os.path.join(v.OUT, T + k + '.edds'))
c = CC + 'Collections/c_collection_loose_01.conf'; put(c, 'ClutterCollection : "{B23DA4857A5677A8}Configs/Clutter/Collections/c_collection_Dirt_01.conf" {\n Clutter {\n%s }\n}\n' % ''.join('  ClutterDefinition "{%s}" {\n   ClutterConfig "%s"\n   Occurrence %d\n  }\n' % ('5486882E3D81C1C0' if j == 0 else gid('loose%d' % j), C[i], o) for j, (i, o) in enumerate(((4, 1), (5, 2), (6, 1)))), CC + 'Collections/c_collection_Dirt_01_tan.conf')
SET = CC + 'Sets/c_set_loose_01.conf'; put(SET, 'ClutterSet {\n ClutterSet {\n  "%s"\n }\n}\n' % ref(c), CC + 'Sets/c_set_Dirt_01_tan.conf')
s = """TerrainMaterial {
 Color 0.554 0.546 0.538 1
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
 DebugColor 0.40 0.36 0.27 1
 MiddleColor %.3f %.3f %.3f 1
 BCRMiddleMap "%s"
 NHOMiddleMap "%s"
 MiddleScaleUV 53
 MiddleNOBlend 0.7
 MiddleNOPower 1
 MiddleBCRBlend 0.45
 WetnessScale 0.85
 WaterAccumDetail 0.75
 WaterAccumMiddle 0.5
}
""" % ((ref(T + 'BCR.edds'), ref(T + 'NHO.edds'), ref(SET)) + tuple(a / b for a, b in zip(MEAN, MID)) + (ref(M + 'BCR.edds'), ref(M + 'NHO.edds')))
put(SF + 'GZ_LooseEarth_01.emat', s, SF + 'GZ_TanSandstoneDirt_01.emat'); print('written to', v.OUT)

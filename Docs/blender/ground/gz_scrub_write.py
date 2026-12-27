"""Scrub generator prefab (GZ_ScrubGenerator.et) and its small plant prefabs -> <out>. Run from the addon folder: python gz_scrub_write.py <out>
The plants are the game's own models and prefabs, referenced by GUID only. Script: Scripts/Game/Generators/GZ_ScrubGeneratorEntity.c.
Compile the script before the prefab is loaded: Workbench drops classes it does not know. Change the table K, not the prefab."""
import os, random, sys
O = sys.argv[1] + '/'; r = random.Random(20261227); hx = lambda: '%016X' % r.getrandbits(64); P = 'Prefabs/Vegetation/Scrub/'; f = lambda v: '%g' % v
V='Prefabs/Vegetation/'; B={ # vanilla prefabs, referenced only
'art0':'{CA75EC62F90F5614}'+V+'Plant/p_artemisia_vulgaris_0s.et','art1a':'{072D3BEC39CCBB3C}'+V+'Plant/Artemisia_Vulgaris/p_artemisia_vulgaris_1s_aut.et','art1':'{865A1A42EE051619}'+V+'Plant/Artemisia_Vulgaris/p_artemisia_vulgaris_1s.et',
'oat':'{BDDE8955EB4A271E}'+V+'Plant/c_arrhenatherum_elatius_01.et','burdock':'{E917C0F068623E43}'+V+'Plant/Arctium_Lappa/p_arctium_lappa_0s.et','dwarfa':'{A9DDD5CB86DF8982}'+V+'Plant/c_Vaccinium_myrtillus_01_aut.et','dwarf':'{E65C10367DE0C08B}'+V+'Plant/c_vaccinium_myrtillus_01.et',
'rose0':'{D9DF1D13919F19A0}'+V+'Bush/b_rosa_canina_0s.et','rose1':'{AED5759B653DF6D0}'+V+'Bush/b_rosa_canina_1s.et','juniper':'{81EE8FAE7539DAA1}'+V+'Bush/b_juniperus_communis_0.et','echium':'{80C2B17EB509D6CF}'+V+'Plant/p_echium_vulgare_0s.et',
'carda':'{942F2D04C3A1B287}'+V+'Plant/p_carduus_acanthoides_0s_aut.et','card':'{B3B8F051A298B68E}'+V+'Plant/p_carduus_acanthoides_0s.et','sal0':'{124518D13290A687}'+V+'Bush/b_salix_cinerea_0.et','sal1':'{BA785041AC632123}'+V+'Bush/b_salix_cinerea_1.et',
'reedgr':'{F10E2D0423AC5D19}'+V+'Bush/Calamagrostis_epigejos/B_Calamagrostis_epigejos_1.et','reedgra':'{3146C9F63A4FB19A}'+V+'Bush/Calamagrostis_epigejos/B_Calamagrostis_epigejos_1_aut.et','reedgr2':'{9D5A19E49F68D237}'+V+'Bush/Calamagrostis_epigejos/B_Calamagrostis_epigejos_2.et',
'yarrow':'{4FF419BB8794F0AE}'+V+'Plant/c_achillea_millefolium_01.et','nettle':'{3042375F6C45AF68}'+V+'Plant/p_urtica_dioica_0s.et','reed':'{938E2F2C01769971}'+V+'Bush/b_phragmites_australis_1b.et',
'cushion':'{8525F20E52D86818}'+V+'Scrub/GZ_Scrub_Cushion_dry_01.et','thistle':'{0E2849622335250D}'+V+'Scrub/GZ_Scrub_Thistle_dry_01.et'}
C='Assets/Clutter/Vegetation/Plant/'; OWN={ # own prefabs: only a reference to the vanilla model
'thistle2':('GZ_Scrub_Thistle_dry_02','{A9AD8DAAE262890F}'+C+'Carduus_acanthoides/c_Carduus_acanthoides_dry_01_aut.xob'),
'wormwood':('GZ_Scrub_Wormwood_01','{5178AE2988466024}'+C+'Artemisia_vulgaris/c_Artemisia_vulgaris_01.xob'),
'saltbush':('GZ_Scrub_Saltbush_01','{E68BFF6A0F15A64E}'+C+'Calluna_vulgaris/c_calluna_vulgaris_03.xob'),
'dock':('GZ_Scrub_Dock_01','{DB5E86D8F2F9FE55}'+C+'Rumex_crispus/c_Rumex_crispus_01.xob'),
'docka':('GZ_Scrub_Dock_dry_01','{FC26148E806F82FC}'+C+'Rumex_crispus/c_Rumex_crispus_01_aut.xob'),
'clover':('GZ_Scrub_Clover_01','{0F7E9E02E26442F2}'+C+'Trifolium_pratense/c_Trifolium_pratense_01.xob')}
# name, moisture from, to, open water, colonies per ha (min,max), radius min,max, spacing, companion share, species [(key,weight,smin,smax,distance)], companions
K=[
('Reeds',0,1,.72,(170,210),1.5,4.5,.95,.06,[('reed',1,.65,1.1,.35)],[('reedgr',1,.5,.85,.3)]),
('Willows',.6,1,0,(70,90),1.5,5,1.8,.25,[('sal0',4,.6,1.1,.7),('sal1',1,.6,.85,1.1)],[('reedgr',2,.5,.9,.3),('nettle',1,.7,1.1,.3)]),
('GreenGrass',.5,1,0,(100,125),1.5,6,1.1,.15,[('reedgr',4,.5,.95,.4),('reedgr2',1,.4,.6,.55)],[('dock',2,.7,1.1,.3),('echium',1,.7,1,.3)]),
('MeadowHerbs',.55,1,0,(95,120),1.5,5,.95,.2,[('clover',3,.75,1.2,.35),('yarrow',2,.6,1,.35)],[('dock',1,.6,1,.3),('reedgr',1,.35,.6,.3)]),
('Docks',.45,1,0,(45,60),1,3.5,.9,.15,[('dock',1,.7,1.15,.33)],[('clover',1,.7,1.1,.33)]),
('Nettles',.65,1,0,(35,50),1,3.5,.8,.1,[('nettle',1,.7,1.15,.33)],[('dock',1,.7,1,.3)]),
('WildRoses',.28,.85,0,(34,44),1.5,5,1.7,.25,[('rose0',4,.65,1.15,.55),('rose1',1,.45,.75,.9)],[('reedgra',2,.4,.75,.35),('wormwood',1,.55,.85,.3)]),
('TallWormwood',.22,.7,0,(38,50),2,6.5,1.1,.12,[('art0',3,.55,.9,.4),('art1a',1,.4,.65,.5)],[('oat',2,.5,.8,.33),('echium',1,.7,1,.3)]),
('GoldenGrass',.2,.65,0,(38,50),2,7,1.1,.1,[('reedgra',2,.45,.8,.4),('oat',2,.5,.85,.35)],[('thistle2',1,.7,1,.33),('dwarfa',1,.5,.85,.33)]),
('Ephedra',.12,.6,0,(20,28),1.5,4.5,1.3,.15,[('juniper',1,.28,.52,.45)],[('cushion',1,.5,.85,.35)]),
('ThornCushions',0,.4,0,(62,76),2.5,9,1.25,.1,[('cushion',3,.65,1.3,.45),('dwarfa',1,.6,1.05,.42)],[('wormwood',2,.45,.75,.3),('thistle',1,.6,.95,.33)]),
('WormwoodSteppe',0,.45,0,(52,64),2.5,8.5,1.1,.12,[('wormwood',3,.62,1,.38),('art0',2,.42,.72,.36)],[('cushion',2,.5,.9,.35),('oat',1,.45,.7,.3)]),
('Thistles',0,.5,0,(24,32),1.5,4.5,.95,.1,[('thistle',3,.65,1.1,.33),('thistle2',2,.65,1.1,.33),('carda',1,.5,.85,.38)],[('cushion',1,.5,.85,.35)]),
('WildRhubarb',0,.5,0,(16,22),2,6,1.5,.15,[('burdock',1,.3,.58,.55)],[('cushion',2,.5,.9,.35),('thistle',1,.6,.95,.33)]),
('DryGrass',0,.45,0,(36,46),1.5,6.5,.95,.1,[('oat',1,.5,.88,.35)],[('wormwood',1,.45,.7,.3),('dwarfa',1,.45,.8,.33)]),
('Saltbush',0,.35,0,(20,27),2.5,7,1.5,.1,[('saltbush',1,.7,1.3,.5)],[('oat',1,.45,.7,.3)]),
]
DRY=.7

HEAD = """GZ_ScrubGeneratorEntity {
 ID "E5CF70FE62DF73BC"
 Flags 0x100003 0
 coords 0 0 0
 m_fRockAmount 1
 m_fDebrisAmount 0
 m_fTerrainNormalFactor 0
 m_fSinkFactor 1
 m_fErosionFactor 0
 m_fLayDownRatio 0
 m_iSeed 2203
 m_bRandomiseSeedOnUse 1
 m_bEntitiesFollowTerrainOnShapeMove 0
 m_bAvoidObjects 1
 m_bAvoidRoads 1
 m_bAvoidRivers 1
 m_bAvoidPowerLines 1
 m_bAvoidTracks 1
 m_bAvoidLakes 1
"""
like = '{8525F20E52D86818}' + P + 'GZ_Scrub_Cushion_dry_01.et'; meta = open(P + 'GZ_Scrub_Cushion_dry_01.et.meta', newline='').read(); assert like in meta
G = dict(B); os.makedirs(O + P, exist_ok=True); os.makedirs(O + 'Prefabs/WEGenerators/Vegetation', exist_ok=True)
for k, (n, x) in OWN.items():
    g = hx(); G[k] = '{%s}%s%s.et' % (g, P, n)
    open(O + P + n + '.et', 'w', newline='\n').write('GenericEntity {\n ID "%s"\n components {\n  MeshObject "{%s}" {\n   Object "%s"\n  }\n }\n}\n' % (hx(), hx(), x))
    open(O + P + n + '.et.meta', 'w', newline='').write(meta.replace(like, G[k]))
t = HEAD + ' m_fDryGroundShare %s\n m_aClusters {\n' % f(DRY)
for name, mf, mt, ow, d, r0, r1, sp, cs, own, mates in K:
    t += '  GZ_ScrubColonyCluster %s {\n   m_aObjects {\n' % name
    for i, (l, c) in enumerate([(p, 0) for p in own] + [(p, 1) for p in mates]):
        t += '    GZ_ScrubPlant %s_%d {\n     m_fMinScale %s\n     m_fMaxScale %s\n     m_Prefab "%s"\n     m_fBotDistance %s\n     m_fRandomPitchAngle 4\n     m_fRandomRollAngle 4\n     m_fMaxRadius %s\n     m_fWeight %s\n%s    }\n' % (name, i, f(l[2]), f(l[3]), G[l[0]], f(l[4]), f(r1), f(l[1]), '     m_bCompanion 1\n' if c else '')
    t += '   }\n   m_fMinCDENSHA %s\n   m_fMaxCDENSHA %s\n   m_iPlacementArea 0\n   m_fMoistureFrom %s\n   m_fMoistureTo %s\n   m_fOpenWater %s\n   m_fColonyRadiusMin %s\n   m_fColonyRadiusMax %s\n   m_fSpacing %s\n   m_fCompanionShare %s\n  }\n' % tuple(f(v) for v in (d[0], d[1], mf, mt, ow, r0, r1, sp, cs))
open(O + 'Prefabs/WEGenerators/Vegetation/GZ_ScrubGenerator.et', 'w', newline='\n').write(t + ' }\n}\n')

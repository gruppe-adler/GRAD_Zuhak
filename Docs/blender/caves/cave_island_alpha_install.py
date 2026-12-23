"""Installs the alpha-blend variant of the island test (export with ISL_UV=alpha) into the addon, in the order a running Workbench needs.

  python -I cave_island_alpha_install.py <export folder> stage1 [--dry]   the two opacity TIFFs + metas (then rebuild both in Workbench, wait for the .edds)
  python -I cave_island_alpha_install.py <export folder> stage2 [--dry]   MatPBRBasic emats + metas, the island xob.metas point at them, FBX files last

The islands then use ONE MatPBRBasic material (BCR + NMO from the existing Cave_Dripstone textures, plus the island's own opacity map,
BlendMode AlphaBlend). Opacity map suffix _A, one channel (wiki: Arma_Reforger:Textures, Texture Properties). The slab keeps its Day emat.

Two slots per island: TT_Island (opaque MatPBRBasic, shared) and TT_IslandRim (alpha-blended, per-island opacity map): a translucent pass writes no depth,
so only the single-layer rim is blended.
Back up of the previous (MatPBRMulti) FBX and xob.metas: Documents/cave_island_backup_multi (outside the addon).
"""
import hashlib, os, re, shutil, sys

HERE = os.path.dirname(os.path.abspath(__file__))
ADDON = os.path.abspath(os.path.join(HERE, '..', '..', '..'))
ISL = os.path.join(ADDON, 'Assets', 'Tunnels', 'Cave', 'Islands')
REL = 'Assets/Tunnels/Cave/Islands/'
exp, stage = sys.argv[1], sys.argv[2]
dry = '--dry' in sys.argv
KEYS = ('I1', 'I2')
BCR = '{4ADAB51B95D40BDF}Assets/Tunnels/Cave/Textures/Cave_Dripstone_BCR.edds'
NMO = '{72020E894CA35941}Assets/Tunnels/Cave/Textures/Cave_Dripstone_NMO.edds'


def guid(key):
    return hashlib.md5(('SP_ISLAND_ALPHA_' + key).encode()).hexdigest()[:16].upper()


def put(path, text):
    print('write', os.path.relpath(path, ADDON))
    if not dry:
        with open(path, 'w', encoding='utf-8', newline='\n') as f:
            f.write(text)


def copy(src, dst):
    print('copy ', os.path.relpath(dst, ADDON))
    if not dry:
        shutil.copy2(src, dst)


def tex_meta(res):
    plat = ('PC', 'XBOX_ONE', 'XBOX_SERIES', 'PS4', 'PS5', 'HEADLESS')
    t = 'MetaFileClass {\n Name "%s"\n Configurations {\n' % res
    for p in plat:
        t += '  TIFFResourceClass %s : "{%s}Configs/System/ResourceTypes/%s/TextureOneChannel.conf" {\n  }\n' % (p, CONF[p], p)
    return t + '  TIFFResourceClass Xbox : PC {\n  }\n }\n}\n'


CONF = {'PC': '6B149ECE3A72EF45', 'XBOX_ONE': 'DC95471339A9BC2B', 'XBOX_SERIES': 'C2F053ADC70F3804', 'PS4': '19FBA5E0ACB1C98E',
        'PS5': 'EE57BA009CACD0D1', 'HEADLESS': '6866463573917E52'}          # TextureOneChannel.conf guids, as in GZ_Poplar_Crown_A.edds.meta


def a_res(k):
    return '{%s}%sTT_Island_%s_A.edds' % (guid('a.' + k), REL, k)


OPAQUE = '{%s}%sTT_Cave_Island_Opaque.emat' % (guid('emat.opaque'), REL)


def e_res(k):
    return '{%s}%sTT_Cave_Island_Alpha_%s.emat' % (guid('emat.' + k), REL, k)


if stage == 'stage1':
    for k in KEYS:
        copy(os.path.join(exp, 'TT_Island_%s_A.tif' % k), os.path.join(ISL, 'TT_Island_%s_A.tif' % k))
        put(os.path.join(ISL, 'TT_Island_%s_A.edds.meta' % k), tex_meta(a_res(k)))
    print('next: wb_resources rebuild on both Assets/Tunnels/Cave/Islands/TT_Island_I?_A.tif and wait for the .edds')
elif stage == 'stage2':
    for k in KEYS:
        if not dry and not os.path.exists(os.path.join(ISL, 'TT_Island_%s_A.edds' % k)):
            sys.exit('opacity .edds not built yet for ' + k)
    day_meta = open(os.path.join(ISL, 'TT_Cave_Island_Day.emat.meta'), encoding='utf-8').read()
    for k in KEYS:
        if os.path.exists(os.path.join(ISL, 'TT_Cave_Island_Alpha_%s.emat' % k)):
            continue                                   # already installed, unchanged: do not rewrite (guid race)
        emat = ('MatPBRBasic {\n DielectricReflectance 0.045\n Color 1 0.93 0.82 1\n Sort translucent\n CastShadow 0\n BlendMode AlphaBlend\n'
                ' RoughnessScale 0.5\n MetalnessScale 0\n BCRMap "%s"\n NMOMap "%s"\n OpacityMap "%s"\n}\n' % (BCR, NMO, a_res(k)))
        put(os.path.join(ISL, 'TT_Cave_Island_Alpha_%s.emat' % k), emat)
        put(os.path.join(ISL, 'TT_Cave_Island_Alpha_%s.emat.meta' % k), re.sub(r' Name "[^"]*"', ' Name "%s"' % e_res(k), day_meta, count=1))
    emat = ('MatPBRBasic {\n DielectricReflectance 0.045\n Color 1 0.93 0.82 1\n RoughnessScale 0.5\n MetalnessScale 0\n'
            ' BCRMap "%s"\n NMOMap "%s"\n}\n' % (BCR, NMO))
    put(os.path.join(ISL, 'TT_Cave_Island_Opaque.emat'), emat)
    put(os.path.join(ISL, 'TT_Cave_Island_Opaque.emat.meta'), re.sub(r' Name "[^"]*"', ' Name "%s"' % OPAQUE, day_meta, count=1))
    print('next: wb_resources rebuild on the Opaque emat and both Alpha emats, wait ~5 s, rebuild them once more (guid race), then rerun stage3')
elif stage == 'stage3':
    for k in KEYS:
        p = os.path.join(ISL, 'TT_Island_%s.xob.meta' % k)
        t = open(p, encoding='utf-8').read()
        a, b = t.index('   MaterialAssigns {'), t.index('   MeshParams {')
        blk = ('   MaterialAssigns {\n    MaterialAssignClass "{%s}" {\n     SourceMaterial "TT_Island"\n     AssignedMaterial "%s"\n    }\n'
               '    MaterialAssignClass "{%s}" {\n     SourceMaterial "TT_IslandRim"\n     AssignedMaterial "%s"\n    }\n   }\n'
               % (guid('ma0.' + k), OPAQUE, guid('ma1.' + k), e_res(k)))
        put(p, t[:a] + blk + t[b:])
    for n in ('TT_Island_I1', 'TT_Island_I2', 'TT_IslandTest_Slab'):
        copy(os.path.join(exp, n + '.fbx'), os.path.join(ISL, n + '.fbx'))
else:
    sys.exit('stage1, stage2 or stage3')

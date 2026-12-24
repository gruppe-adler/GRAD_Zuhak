"""Writes the engine files of the clay compounds into <staging>/engine (same tree as the addon): textures' metas, .emat, .xob.meta, prefabs.
  python ch_write.py            stage only
  python ch_write.py install textures | materials | models | prefabs     copies one step into the addon (in this order; wait for the .edds in between)"""
import hashlib, json, math, os, re, shutil, sys
HERE = os.path.dirname(os.path.abspath(__file__)); sys.dont_write_bytecode = True; sys.path.insert(0, HERE)
from ch_layout import *
from ch_layers import layers, SIMPLE, DOOR_LAYERS
ADDON = os.path.abspath(os.path.join(HERE, '..', '..', '..')); ST = os.path.join(os.path.expanduser('~'), 'Documents', 'Shashpul_clay_houses'); EN = os.path.join(ST, 'engine')
BASE = 'Prefabs/Structures/ClayCompounds/'
gid = lambda s: hashlib.sha1(('claycompound:' + s).encode()).hexdigest()[:16].upper()
ref = lambda p: '{%s}%s' % (gid(p), p)
PLAT = ('PC', 'XBOX_ONE', 'XBOX_SERIES', 'PS4', 'PS5', 'HEADLESS')
DIRT, WOODG = '{C3691F2D8FE0234F}Common/Materials/Game/dirt.gamemat', '{EA270CE454C419FD}Common/Materials/Game/wood.gamemat'
EXIST = {'TT_Ground': '{21C9EDC5B7985B58}Assets/Tunnels/TT/Data/TT_Ground.emat'}


def put(p, t):
    f = os.path.join(EN, p); os.makedirs(os.path.dirname(f), exist_ok=True); open(f, 'w', newline='\n', encoding='utf-8').write(t)


def meta(p, cls):
    put(p + '.meta', 'MetaFileClass {\n Name "%s"\n Configurations {\n  %s PC {\n  }\n%s }\n}' % (ref(p), cls, ''.join('  %s %s : PC {\n  }\n' % (cls, x) for x in PLAT[1:] + ('Xbox',))))


def guid_of(tif):                                              # an existing layer: its GUID stands in the .edds.meta
    return re.search(r'Name "([^"]+)"', open(os.path.join(ADDON, tif + '.edds.meta'), encoding='utf-8').read()).group(1)


def texture(src, p, kind):
    t = open(os.path.join(ADDON, 'Assets/Tunnels/TT/Data/TT_Room_Shura_%s.edds.meta' % kind), encoding='utf-8').read()
    put(p + '.edds.meta', re.sub(r'Name "[^"]+"', 'Name "%s"' % ref(p + '.edds'), t, count=1)); shutil.copyfile(src, os.path.join(EN, p + '.tif'))


def multi(i, slot, d, n):
    s = 'MatPBRMulti {\n SurfaceProperties "%s"\n' % DIRT
    if slot == 'Cellar': s += ' DielectricReflectance 0.05\n DiffuseIBL 0 0 0 1\n SpecularIBL 0 0 0 1\n Ambient 0 0 0 1\n DisableFog 1\n'
    s += ' UVSrcGlobalMaps "UV set 2"\n MaskMap "%s"\n GlobalNMOMap "%s"\n GlobalLayerGlobalAO 0.7\n DirtOpacity 0\n' % (ref(d + n + '_MASK.edds'), ref(d + n + '_NMO.edds'))
    for k, l in enumerate(DOOR_LAYERS if slot == 'Door' else layers(i, slot), 1):
        if k > 1: s += ' Enabled_%d 1\n' % k
        s += ' Color_%d %s 1\n BCR_%d "%s"\n NMO_%d "%s"\n UVTransform_%d MatUVTransform "{%s}" {\n  TilingU %g\n  TilingV %g\n }\n Roughness_%d 1\n Metalness_%d 0\n' % (k, ' '.join('%g' % c for c in l['color']), k, guid_of(l['tif'] + '_BCR'), k, guid_of(l.get('nmo', l['tif']) + '_NMO'), k, gid(n + str(k)), l['tile'], l['tile'], k, k)
    return s + '}'


def basic(tif, color, gm, extra=''):
    return 'MatPBRBasic {\n SurfaceProperties "%s"\n%s Color %s 1\n CavityFromAO 1\n BCRMap "%s"\n NMOMap "%s"\n MetalnessScale 0\n}' % (gm, extra, ' '.join('%g' % c for c in color), guid_of(tif + '_BCR'), guid_of(tif + '_NMO'))


def xob_meta(p, name, assigns, colliders, nbox, bsp):
    s = 'MetaFileClass {\n Name "%s"\n Configurations {\n  FBXResourceClass PC {\n   ExportSceneHierarchy 1\n   MaterialAssigns {\n' % ref(p)
    for a, b in assigns: s += '    MaterialAssignClass "{%s}" {\n     SourceMaterial "%s"\n     AssignedMaterial "%s"\n    }\n' % (gid(name + a), a, b)
    s += '   }\n   MeshParams {\n    MeshParam %s {\n    }\n   }\n   GeometryParams {\n' % name
    for g, mats in colliders: s += '    GeometryParam %s {\n     LayerPreset "BuildingFireView"\n     SurfaceProperties {\n%s     }\n     Mass 0\n     Margin 0\n    }\n' % (g, ''.join('      "%s"\n' % m for m in mats))
    s += '   }\n'
    if nbox: s += '   VolumeParams {\n' + ''.join('    VolumeParam BOXVOL_%02d {\n     Lerp 0\n     Ev 0\n     FarEvBias 0\n    }\n' % (i + 1) for i in range(nbox)) + '   }\n'
    cf = {'PC': '0877E7C4BB2B2C9A', 'XBOX_ONE': '9D5B6207F7628CE2', 'XBOX_SERIES': 'DD9F02115C764647', 'PS4': '53EC476BC921D99A', 'PS5': 'F62AA8E7B8EA9D26', 'HEADLESS': '3A5B3356978039E8'}
    com = lambda x: '   Common TXOCommonClass "{%s}" : "{%s}Configs/System/ResourceTypes/%s/MeshObjectCommon.conf" {\n%s   }\n' % (gid(name + x), cf[x], x, '    GenerateBSP 1\n' if bsp else '')
    s += com('PC') + '   ApplicationVendor "Blender Foundation"\n   ApplicationName "Blender (stable FBX IO)"\n   ApplicationVersion "4.5.14 LTS"\n  }\n'
    for x in PLAT[1:]: s += '  FBXResourceClass %s : PC {\n%s  }\n' % (x, com(x))
    s += '  FBXResourceClass Xbox : PC {\n   Common TXOCommonClass "{%s}" {\n%s   }\n  }\n }\n}' % (gid(name + 'x'), '    GenerateBSP 1\n' if bsp else ''); put(p + '.meta', s)


num = lambda *a: ' '.join('%g' % round(v, 4) for v in a)


def probe(n, b, dark):                                         # Blender box -> engine x, z(up), y
    c = [(b[2 * k] + b[2 * k + 1]) / 2 for k in range(3)]; s = [b[2 * k + 1] - b[2 * k] for k in range(3)]
    return ('  GameEnvironmentProbeEntity : "{565470F7BA530E0D}Prefabs/Structures/Core/ProbeHouse_Base.et" {\n   ID "%s"\n   coords %s\n   LVReflectionBrightness %d\n   ReflectionColor 1 1 1 1\n   LVDiffuseBrightness %d\n   DiffuseColor 1 1 1 1\n%s   {\n'
            '    ProbeVolume : "{CD5BB05FBEEBAE01}Prefabs/Structures/Core/ProbeVolume_Base.et" {\n     ID "%s"\n     Box BoundingVolume "{%s}" {\n      Size %s\n     }\n    }\n   }\n  }\n') % (gid(n), num(c[0], c[2], c[1]), dark, dark, '   VisiblePercentBlack 90\n   VisiblePercentWhite 55\n' if dark < -12 else '', gid(n + 'v'), gid(n + 'b'), num(s[0], s[2], s[1]))


def stage():
    shutil.rmtree(EN, ignore_errors=True); d = BASE + 'Data/'
    for m, gm, ex in (('ClayCompound_Wood', WOODG, ''), ('ClayCompound_Mat', WOODG, ' Cull none\n')):
        s = SIMPLE[m]; put(d + m + '.emat', basic(s['tif'], s['color'], gm, ex)); meta(d + m + '.emat', 'EMATResourceClass')
    put(d + 'ClayCompound_Brick.emat', basic('Prefabs/Structures/DirtWall_01/_Layers/DirtWallLayer_Mud', (0.72, 0.62, 0.50), DIRT, ' DiffuseIBL 0 0 0 1\n SpecularIBL 0 0 0 1\n Ambient 0 0 0 1\n DisableFog 1\n')); meta(d + 'ClayCompound_Brick.emat', 'EMATResourceClass')
    for m, t in (('PRT_ClayCompound_Door', ' BlockSound 0\n FadeInRange 20\n ProjectionMap ""\n'), ('PRT_ClayCompound_Window', '')):
        put(d + m + '.emat', 'MatLightPortal : "{956AF4DDF2A8C917}Assets/_SharedMaterials/Portals/PRT_Parent.emat" {\n%s}' % t); meta(d + m + '.emat', 'EMATResourceClass')
    plug = BASE + 'ClayCompound_TunnelPlug.xob'; xob_meta(plug, 'ClayCompound_TunnelPlug', [('ClayCompound_Brick', ref(d + 'ClayCompound_Brick.emat'))], [('UBX_ClayCompound_TunnelPlug', [DIRT])], 0, False)
    shutil.copyfile(os.path.join(ST, 'build', 'ClayCompound_TunnelPlug.fbx'), os.path.join(EN, plug[:-4] + '.fbx')); pe = plug[:-4] + '.et'
    body = lambda x, ex='', under=1: 'Building {\n ID "%s"\n%s components {\n  MeshObject "{%s}" {\n   Object "%s"\n  }\n  RigidBody "{%s}" {\n   LayerPreset "BuildingFireView"\n   SimState Collision\n   ModelGeometry 1\n  }\n  Hierarchy "{%s}" {\n  }\n%s }\n' % (gid(x + 'id'), ' UndergroundStructure 1\n' if under else '', gid(x + 'mo'), ref(x), gid(x + 'rb'), gid(x + 'hi'), ex)
    put(pe, body(plug) + '}'); meta(pe, 'EntityTemplateResourceClass')
    for k in ('DoorFrame', 'Door_A', 'Door_B'):                 # own doors on the engine's shed door logic: hinge at the origin, opens outwards
        t = 'ClayCompound_' + k; [texture(os.path.join(ST, 'build', t + '_%s.tif' % q), d + t + '_' + q, q) for q in ('MASK', 'NMO')]; put(d + t + '.emat', multi('01', 'Door', d, t).replace(DIRT, WOODG)); meta(d + t + '.emat', 'EMATResourceClass')
        xob_meta(BASE + t + '.xob', t, [(t, ref(d + t + '.emat'))], [('UBX_%s_%02d' % (t, q), [WOODG]) for q in range(3 if k == 'DoorFrame' else 1)], 0, False); shutil.copyfile(os.path.join(ST, 'build', t + '.fbx'), os.path.join(EN, BASE + t + '.fbx'))
    for k in 'AB':
        t = BASE + 'ClayCompound_Door_%s' % k; put(t + '.et', 'GenericEntity : "{F11BBC07A36F3C43}Prefabs/Structures/BuildingParts/Doors/Door_Shed_02_EXT_COV_base.et" {\n ID "%s"\n components {\n  MeshObject "{309366462BDAFB24}" {\n   Object "%s"\n  }\n }\n}' % (gid(t), ref(t + '.xob'))); meta(t + '.et', 'EntityTemplateResourceClass')
        u = BASE + 'ClayCompound_DoorSet_%s.et' % k; put(u, 'GenericEntity : "{87CADB5ADC989993}Prefabs/Structures/BuildingParts/Doors/DoorSet_Base.et" {\n ID "%s"\n components {\n  MeshObject "{61B367470698533A}" {\n   Object "%s"\n  }\n }\n {\n  GenericEntity : "%s" {\n   ID "%s"\n   coords -0.4725 0 0\n  }\n }\n}' % (gid(u), ref(BASE + 'ClayCompound_DoorFrame.xob'), ref(t + '.et'), gid(u + 'leaf'))); meta(u, 'EntityTemplateResourceClass')
    for i, H in HOUSES.items():
        if not os.path.exists(os.path.join(ST, 'build', 'ClayCompound_' + i, 'ClayCompound_%s_Cellar_MASK.tif' % i)): print('not baked yet:', i); continue
        n = 'ClayCompound_' + i; b = os.path.join(ST, 'build', n); rep = json.load(open(os.path.join(b, 'report.json'))); x = BASE + n + '.xob'; assigns = []
        for sl in ('Outside', 'Inside', 'Cellar'):
            t = n + '_' + sl; [texture(os.path.join(b, t + '_%s.tif' % k), d + t + '_' + k, k) for k in ('MASK', 'NMO')]
            put(d + t + '.emat', multi(i, sl, d, t)); meta(d + t + '.emat', 'EMATResourceClass'); assigns.append((t, ref(d + t + '.emat')))
        assigns += [('TT_Ground', EXIST['TT_Ground'])] + [(m, ref(d + m + '.emat')) for m in ('ClayCompound_Wood', 'ClayCompound_Mat', 'PRT_ClayCompound_Door', 'PRT_ClayCompound_Window')]
        xob_meta(x, n, assigns, [('UTM_%s_Clay' % n, [DIRT] * 4), ('UTM_%s_Wood' % n, [WOODG])], rep['box_volumes'], True); shutil.copyfile(os.path.join(b, n + '.fbx'), os.path.join(EN, x[:-4] + '.fbx'))
        kids = ''; q = 0
        for ox, oy, dd, w, h, z, k in H['openings']:
            if k != 'door': continue
            q += 1; kids += '  GenericEntity : "%s" {\n   ID "%s"\n   coords %s\n   angles 0 %s 0\n  }\n' % (ref(BASE + 'ClayCompound_DoorSet_%s.et' % 'BA'[(q - 1) % 2]), gid(n + 'door%d' % q), num(ox + dd[0] * 0.15, z, oy + dd[1] * 0.15), num(math.degrees(math.atan2(dd[0], dd[1])) % 360))
        r = [v for v in H['rooms'].values() if v[6] == 'flat'][0]
        kids += '  GameEnvironmentProbeEntity : "{565470F7BA530E0D}Prefabs/Structures/Core/ProbeHouse_Base.et" {\n   ID "%s"\n   coords %s\n  }\n' % (gid(n + 'house'), num((r[0] + r[1]) / 2, 1.6, (r[2] + r[3]) / 2))
        for v, c in [(k, c) for k, c in H['rooms'].items() if c[6] == 'cellar']:   # each cellar room its own dark probe; the one at the tunnel reaches 1.8 m past the joint
            bx = [c[0] - 0.42, c[1] + 0.42, c[2] - 0.42, c[3] + 0.42, c[4] - 0.25, c[5] + 0.25]; s = H['socket']
            k = 0 if s[2][0] else 1; g = s[2][k]; o = 1 - k         # k: the axis the tunnel leaves along
            if (s[k] - (c[2 * k] + c[2 * k + 1]) / 2) * g > 0 and abs(s[k] - c[2 * k + (g > 0)]) < 1.6 and c[2 * o] < s[o] < c[2 * o + 1]: bx[2 * k + (g > 0)] = s[k] + 1.8 * g
            kids += probe(n + v, bx, -16)
        s = H['stairs'][0]; ak = 0 if s['dir'][0] else 1; a, e = s['start'][ak], s['start'][ak] + s['dir'][ak] * s['n'] * s['run']; y = s['start'][1 - ak]; m = (a + e) / 2 + s['dir'][ak] * 0.3
        for k, (p, t, lo, hi, dk) in enumerate(((a, m, -2.35, 0.05, -6), (m, e, -3.85, -0.9, -11))): r_ = (min(p, t), max(p, t)); w_ = (y - 0.62, y + 0.62); kids += probe(n + 'stair%d' % k, (*(r_ + w_ if ak == 0 else w_ + r_), lo, hi), dk)
        exp = '  GZ_TunnelExposureComponent "{%s}" {\n   m_bEntrance 1\n   m_bKeepRendered 1\n   m_bExposureControl 0\n  }\n' % gid(n + 'exp')
        tn = BASE + n + '_Tunnel.et'; put(tn, body(x, exp) + ' {\n' + kids + ' }\n}'); meta(tn, 'EntityTemplateResourceClass')
        sx, sy, sd = H['socket']; cl = BASE + n + '.et'
        put(cl, 'Building : "%s" {\n ID "%s"\n {\n  Building : "%s" {\n   ID "%s"\n   coords %s\n   angles 0 %s 0\n  }\n }\n}' % (ref(tn), gid(x + 'id'), ref(pe), gid(n + 'plug'), num(sx - sd[0] * 0.75, FLOOR_C, sy - sd[1] * 0.75), num(math.degrees(math.atan2(sd[0], sd[1])) % 360))); meta(cl, 'EntityTemplateResourceClass')
    fs = [os.path.relpath(os.path.join(a, f), EN).replace('\\', '/') for a, _, c in os.walk(EN) for f in c]; ids = [re.search(r'Name "\{(\w+)', open(os.path.join(EN, f)).read()).group(1) for f in fs if f.endswith('.meta')]
    assert len(set(ids)) == len(ids); print('staged', len(fs), 'files,', round(sum(os.path.getsize(os.path.join(EN, f)) for f in fs) / 1e6), 'MB')


STEP = {'textures': lambda f: '.edds.meta' in f or f.endswith('.tif'), 'materials': lambda f: '.emat' in f or f.endswith('.xob.meta'), 'models': lambda f: f.endswith('.fbx'), 'prefabs': lambda f: f.endswith(('.et', '.et.meta'))}
if len(sys.argv) > 2 and sys.argv[1] == 'install':
    fs = [os.path.relpath(os.path.join(a, f), EN).replace('\\', '/') for a, _, c in os.walk(EN) for f in c]
    for f in sorted([f for f in fs if STEP[sys.argv[2]](f)], key=lambda f: (not f.endswith('.meta'), f)):
        t = os.path.join(ADDON, f); os.makedirs(os.path.dirname(t), exist_ok=True); shutil.copyfile(os.path.join(EN, f), t); print(f)
else: stage()

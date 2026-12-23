"""Copies the support kit into the addon. Writes only under Assets/Tunnels/TT/Support and Prefabs/Tunnels/Support (prefab rename 2026-12-20).
  python ts_install.py textures   texture TIFFs and wood masks + metas, emats (run ts_build.py first; let the Workbench make .edds)
  python ts_install.py models     .xob.meta, then the FBX, then the prefabs
Existing .meta files are kept (the Workbench's GUIDs stay)."""
import hashlib, json, os, re, shutil, sys

ADDON = r"C:\Users\nomisum\Documents\my games\ArmaReforgerWorkbench\addons\Shashpul"
STAGE = os.path.join(ADDON, 'Docs', 'blender', 'tunnel_support', 'staging')
ASSET_REL = 'Assets/Tunnels/TT/Support'
PREFAB_REL = 'Prefabs/Tunnels/Support'
ASSETS = os.path.join(ADDON, *ASSET_REL.split('/'))
PREFABS = os.path.join(ADDON, *PREFAB_REL.split('/'))
PLATFORMS = ['PC', 'XBOX_ONE', 'XBOX_SERIES', 'PS4', 'PS5', 'HEADLESS']


def guid(key):
    return hashlib.md5(('GZ_TT_SUP_' + key).encode()).hexdigest()[:16].upper()


def write(path, text, keep=False):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    if keep and os.path.exists(path):
        return
    with open(path, 'w', newline='\n', encoding='utf-8') as f:
        f.write(text)


def ref(rel):
    """{GUID}path of a resource of this kit: from its meta if the Workbench has one, else the GUID this script gives it"""
    meta = os.path.join(ADDON, *rel.split('/')) + '.meta'
    if os.path.exists(meta):
        m = re.search(r'Name "(\{[0-9A-F]{16}\}[^"]+)"', open(meta, encoding='utf-8').read())
        if m:
            return m.group(1)
    return '{%s}%s' % (guid(rel), rel)


def meta(rel, cls, confs=None):
    out = ['MetaFileClass {', ' Name "%s"' % ('{%s}%s' % (guid(rel), rel)), ' Configurations {']
    for i, p in enumerate(PLATFORMS):
        if confs:
            out += ['  %s %s : "%s" {' % (cls, p, confs[p]), '  }']
        else:
            out += ['  %s %s%s {' % (cls, p, '' if i == 0 else ' : PC'), '  }']
    out += ['  %s Xbox : PC {' % cls, '  }', ' }', '}', '']
    return '\n'.join(out)


def texture_confs(kind):
    ids = {'TextureColorMap': ['EAB5DE3219F9CBA8', '91D862F89991BFBE', '5FEAED1642ECE679', '12273E1A0928F0C4', '531A0D167B1ABD97', 'BEAF5CD0C438676E'],
           'TextureNType': ['A968DA7F9A1E3A3E', '7F6A4D372443A88D', '065D289C7FF8B20D', '29DF4A6CBBABE916', 'DED3C8CA8494EA99', 'AFD658E4D0EB5FBC']}[kind]
    return {p: '{%s}Configs/System/ResourceTypes/%s/%s.conf' % (i, p, kind) for p, i in zip(PLATFORMS, ids)}


# ---------------------------------------------------------------------------------------------------------------------
# materials

def own(stem):
    return ref('%s/Textures/%s.edds' % (ASSET_REL, stem))


REFLECTANCE = ' DielectricReflectance 0.05'      # engine default 0.04: a touch more lamp highlight on the dry surfaces


def emats():
    dark = ['DiffuseIBL 0 0 0 1', 'SpecularIBL 0 0 0 1', 'Ambient 0 0 0 1', 'DisableFog 1']      # as TT_Earth: underground
    iron = ('{C5EEAF752073C75C}Assets/_SharedData/Metal/ST_Metal_Rust_Coarse01_1m_BCR.edds',
            '{FD3614E7F90495C2}Assets/_SharedData/Metal/ST_Metal_Rust_Coarse01_1m_NMO.edds')
    ends = ('{38C1CFD352601073}Assets/_SharedData/Wood/ST_Wood_Ends_01_BCR.edds',
            '{001974418B1742ED}Assets/_SharedData/Wood/ST_Wood_Ends_01_NMO.edds')
    rubber = (ref('Assets/Props/Bamiyan/Textures/Bamiyan_Rubber_BCR.edds'), ref('Assets/Props/Bamiyan/Textures/Bamiyan_Rubber_NMO.edds'))
    bark = ('{F6E3C973E0AF3334}Assets/_SharedData/Wood/ST_Wood_Bark_01_BCR.edds',
            '{CE3B72E139D861AA}Assets/_SharedData/Wood/ST_Wood_Bark_01_NMO.edds')
    rope = ('{6D8FCF72B491F7C5}Assets/_SharedData/Fabric/ST_Rope_BW_BCR.edds',
            '{555774E06DE6A55B}Assets/_SharedData/Fabric/ST_Rope_BW_NMO.edds')
    t = lambda s: (own(s + '_BCR'), own(s + '_NMO'))
    table = {   # name: (colour, maps, metalness scale, UV tiling)
        'TT_Sup_EndGrain': ((0.46, 0.34, 0.21), ends, 0, 1),
        'TT_Sup_Iron': ((0.30, 0.22, 0.17), iron, 1, 1),
        'TT_Sup_Bark': ((0.72, 0.62, 0.50), bark, 0, 1),
        'TT_Sup_Rope': ((0.95, 0.76, 0.48), rope, 0, 1),
        'TT_Sup_Rubble': ((0.84, 0.64, 0.44), t('TT_Sup_Rubble'), 0, 1),
        'TT_Sup_Stone': ((0.64, 0.52, 0.40), t('TT_Sup_Stone'), 0, 1),
        'TT_Sup_Cable': ((0.06, 0.055, 0.05), rubber, 0, 1),
        # for the TT_Earth slot of a tunnel piece: its UVs are 2 m per repeat / 16, so 24 gives 1.33 m per repeat
        'TT_Sup_Wall': ((0.80, 0.68, 0.54), t('TT_Sup_Wall'), 0, 24),
    }
    out = {}
    for name, (col, maps, metal, tiling) in table.items():
        lines = ['MatPBRBasic {'] + [' ' + d for d in dark] + [' Color %g %g %g 1' % col, ' MetalnessScale %d' % metal,
                                                              REFLECTANCE]
        if name == 'TT_Sup_Wall':
            lines.append(' Cull none')
        lines += [' BCRMap "%s"' % maps[0], ' NMOMap "%s"' % maps[1]]
        if tiling != 1:
            lines += [' GlobalMapsUVTransform MatUVTransform "{%s}" {' % guid(name + '.uv'), '  TilingU %d' % tiling, '  TilingV %d' % tiling, ' }']
        out[name] = '\n'.join(lines + ['}', ''])
    out['TT_Sup_Glass'] = '\n'.join(['MatPBRBasic {', ' Color 1 0.75 0.45 1', ' Emissive 1 0.62 0.28 1', ' EmissiveLV 3', ' DisableFog 1', '}', ''])
    out['TT_Sup_GlassOff'] = '\n'.join(['MatPBRBasic {'] + [' ' + d for d in dark] + [' Color 0.22 0.2 0.17 1', '}', ''])
    return out


def wood_emats():
    """One MatPBRMulti per model and per wood look (A posts and caps, B boards): four tiling layers over the model's atlas,
    picked by the mask the build baked (layers and tints: ts_wood.LAYERS)"""
    manifest = json.load(open(os.path.join(STAGE, 'manifest.json')))
    layers = json.load(open(os.path.join(STAGE, 'layers.json')))
    maps = {'rough_wood': (own('TT_Sup_Timber_BCR'), own('TT_Sup_Timber_NMO')), 'mud': (own('TT_Sup_Wall_BCR'), own('TT_Sup_Wall_NMO')),
            'dead': ('{040679B0D92CF05F}Assets/Vegetation/_Barks/bark_dead_BCR.edds', '{3CDEC222005BA2C1}Assets/Vegetation/_Barks/bark_dead_NMO.edds'),
            'fresh': ('{12F7DB7333E60620}Assets/_SharedData/Wood/ST_WoodPlain_Rough_01_BCR.edds',
                      '{6E8CE1807D694599}Assets/_SharedData/Wood/ST_WoodPlain_Rough_01_NMO.edds')}
    out = {}
    for info in manifest.values():
        for name in info['materials']:
            if not name.endswith(('_WoodA', '_WoodB')):
                continue
            lines = ['MatPBRMulti {', ' DiffuseIBL 0 0 0 1', ' SpecularIBL 0 0 0 1', ' Ambient 0 0 0 1', ' DisableFog 1', REFLECTANCE,
                     ' MaskMap "%s"' % own('TT_Sup_%s_MASK' % info['mask'])]
            for i, (key, ru, rv, rot, tint_a, tint_b) in enumerate(layers, 1):
                if i > 1:
                    lines.append(' Enabled_%d 1' % i)
                lines += [' BCR_%d "%s"' % (i, maps[key][0]), ' NMO_%d "%s"' % (i, maps[key][1]),
                          ' Color_%d %g %g %g 1' % ((i,) + tuple(tint_b if name.endswith('_WoodB') else tint_a)),
                          ' UVTransform_%d MatUVTransform "{%s}" {' % (i, guid('%s.uv%d' % (name, i))),
                          '  TilingU %.3f' % (info['atlas'] / ru), '  TilingV %.3f' % (info['atlas'] / rv)]
                if rot:
                    lines.append('  Rotation %d' % rot)
                lines.append(' }')
            out[name] = '\n'.join(lines + ['}', ''])
    return out


def masks():
    manifest = json.load(open(os.path.join(STAGE, 'manifest.json')))
    confs = {p: '{%s}Configs/System/ResourceTypes/%s/TextureMask.conf' % (i, p) for p, i in
             zip(PLATFORMS, ['2231C67ACC4BB0AC', '3B78A666261DD8B4', '9A79E1F659B378E7', '5CB64ED6EEBDE368', '64796311C22F7B3C',
                             '0B025DFAF55852CD'])}
    for key in sorted({i['mask'] for i in manifest.values() if i['mask']}):
        stem = 'TT_Sup_%s_MASK' % key
        write(os.path.join(ASSETS, 'Textures', stem + '.edds.meta'),
              meta('%s/Textures/%s.edds' % (ASSET_REL, stem), 'PNGResourceClass', confs), keep=True)
        shutil.copy2(os.path.join(STAGE, 'masks', stem + '.png'), os.path.join(ASSETS, 'Textures', stem + '.png'))
        print('mask', stem)


def textures():
    src = os.path.join(STAGE, 'textures')
    tex = os.path.join(ASSETS, 'Textures')
    os.makedirs(tex, exist_ok=True)
    for f in sorted(os.listdir(src)) if os.path.isdir(src) else []:      # staged TIFFs only after ts_textures.py
        stem = f[:-4]
        rel = '%s/Textures/%s.edds' % (ASSET_REL, stem)
        write(os.path.join(tex, stem + '.edds.meta'),
              meta(rel, 'TIFFResourceClass', texture_confs('TextureNType' if stem.endswith('_NMO') else 'TextureColorMap')), keep=True)
        shutil.copy2(os.path.join(src, f), os.path.join(tex, f))
        print('texture', stem)
    write(os.path.join(tex, 'LICENSE.txt'),
          'Poly Haven (https://polyhaven.com), CC0 1.0. Re-packed to BCR / NMO by Docs/blender/tunnel_support/ts_textures.py.\n'
          'TT_Sup_Timber: rough_wood\nTT_Sup_Wall: brown_mud_dry\nTT_Sup_Rubble: rocks_ground_08\nTT_Sup_Stone: rocky_trail\n')
    masks()
    materials()


def materials():
    for name, text in list(emats().items()) + list(wood_emats().items()):
        rel = '%s/Data/%s.emat' % (ASSET_REL, name)
        write(os.path.join(ASSETS, 'Data', name + '.emat'), text)
        write(os.path.join(ASSETS, 'Data', name + '.emat.meta'), meta(rel, 'EMATResourceClass'), keep=True)
        print('emat', name)


# ---------------------------------------------------------------------------------------------------------------------
# models

GAMEMAT = {'wood': '{EA270CE454C419FD}Common/Materials/Game/wood.gamemat', 'dirt': '{C3691F2D8FE0234F}Common/Materials/Game/dirt.gamemat',
           'stone': '{D745FD8FC67DB26A}Common/Materials/Game/stone.gamemat',
           'glass': '{3DC7C8A918E3F4A5}Common/Materials/Game/glass.gamemat',
           'metal': '{CE9253778DD8FBDE}Common/Materials/Game/metal.gamemat'}


def layer_preset(model):
    """Frames and lamps are hit by bullets and blasts only, never walked into; the fallen earth blocks movement too"""
    return 'FireGeo' if model.startswith(('TT_Sup_Frame', 'TT_Sup_Lamp')) else 'BuildingFireView'


def xob_meta(name, info):
    rel = '%s/%s.xob' % (ASSET_REL, name)
    o = ['MetaFileClass {', ' Name "{%s}%s"' % (guid(rel), rel), ' Configurations {', '  FBXResourceClass PC {', '   ExportSceneHierarchy 1',
         '   MaterialAssigns {']
    for mat in info['materials']:
        o += ['    MaterialAssignClass "{%s}" {' % guid(name + '.slot.' + mat), '     SourceMaterial "%s"' % mat,
              '     AssignedMaterial "%s"' % ref('%s/Data/%s.emat' % (ASSET_REL, mat)), '    }']
    o += ['   }', '   MeshParams {']
    for i in range(len(info['lods'])):
        o += ['    MeshParam %s_LOD%d {' % (name, i), '    }']
    o.append('   }')
    if info['colliders']:
        o.append('   GeometryParams {')
        for col, kind in info['colliders']:
            o += ['    GeometryParam %s {' % col, '     LayerPreset "%s"' % layer_preset(name), '     SurfaceProperties {', '      "%s"' % GAMEMAT[kind], '     }', '     Mass 0',
                  '     Margin 0', '    }']
        o.append('   }')
    o += ['   Common TXOCommonClass "{%s}" : "{0877E7C4BB2B2C9A}Configs/System/ResourceTypes/PC/MeshObjectCommon.conf" {' % guid(name + '.c0'),
          '   }', '  }']
    commons = {'XBOX_ONE': '9D5B6207F7628CE2', 'XBOX_SERIES': 'DD9F02115C764647', 'PS4': '53EC476BC921D99A', 'PS5': 'F62AA8E7B8EA9D26',
               'HEADLESS': '3A5B3356978039E8'}
    for p, g in commons.items():
        o += ['  FBXResourceClass %s : PC {' % p,
              '   Common TXOCommonClass "{%s}" : "{%s}Configs/System/ResourceTypes/%s/MeshObjectCommon.conf" {' % (guid(name + p), g, p),
              '   }', '  }']
    o += ['  FBXResourceClass Xbox : PC {', '   Common TXOCommonClass "{%s}" {' % guid(name + 'Xbox'), '   }', '  }', ' }', '}', '']
    return '\n'.join(o)


def xob(name):
    return ref('%s/%s.xob' % (ASSET_REL, name))


def prefab(name, text):
    rel = '%s/%s.et' % (PREFAB_REL, name)
    write(os.path.join(PREFABS, name + '.et'), text)
    write(os.path.join(PREFABS, name + '.et.meta'), meta(rel, 'EntityTemplateResourceClass'), keep=True)
    print('prefab', name)


def pref(name):
    return ref('%s/%s.et' % (PREFAB_REL, name))


def mesh_block(name, model, collide=True):
    t = ['  MeshObject "{%s}" {' % guid(name + '.mesh'), '   Object "%s"' % xob(model), '  }']
    if collide:
        # no LayerPreset here: each collider in the model carries its own (see layer_preset)
        t += ['  RigidBody "{%s}" {' % guid(name + '.body'), '   SimState Collision', '   ModelGeometry 1', '   Static 1', '  }']
    return t


def static_prefab(name, model, collide):
    prefab(name, '\n'.join(['GenericEntity {', ' ID "%s"' % guid(name + '.id'), ' components {'] + mesh_block(name, model, collide) +
                           [' }', '}', '']))


def dig_actions(name):
    """The shovel action, once on each side of the fall (engine z runs along the tunnel)"""
    t = ['  ActionsManagerComponent "{%s}" {' % guid(name + '.actions'), '   ActionContexts {']
    for side, z in (('dig_entry', -1.15), ('dig_exit', 1.15)):
        t += ['    UserActionContext "{%s}" {' % guid(name + '.' + side), '     ContextName "%s"' % side,
              '     Position PointInfo "{%s}" {' % guid(name + '.' + side + '.at'), '      Offset 0 1 %g' % z, '     }',
              '     Radius 1.3', '    }']
    t += ['   }', '   additionalActions {']
    for side in ('dig_entry', 'dig_exit'):
        t += ['    GZ_TunnelDigUserAction "{%s}" {' % guid(name + '.' + side + '.action'), '     ParentContextList {',
              '      "%s"' % side, '     }', '     UIInfo UIInfo "{%s}" {' % guid(name + '.' + side + '.ui'),
              '      Name "Dig out the collapse"', '     }', '     Duration 20', '     VisibilityRange 3', '    }']
    return t + ['   }', '  }']


def frame_prefab(name, model, phases, dig=True):
    """Explosion-only multi-phase destruction, every other damage type multiplied by 0. GZ_TunnelCollapseComponent moves
    one phase per blast (the health values only keep the zone from ever running out)"""
    t = ['GenericEntity {', ' ID "%s"' % guid(name + '.id'), ' components {'] + mesh_block(name, model)
    t += ['  GZ_TunnelCollapseComponent "{%s}" {' % guid(name + '.collapse'),
          '   Enabled 1', '   "Additional hit zones" {', '    SCR_HitZone Default {', '     HZDefault 1', '     DamageThreshold 50',
          '     "Collision multiplier" 0', '     "Melee multiplier" 0', '     "Kinetic multiplier" 0', '     "Fragmentation multiplier" 0',
          '     "Explosive multiplier" 10', '     "Incendiary multiplier" 0', '    }', '   }',
          '   m_fBaseHealth 100000', '   m_fDamageThresholdMaximum 5000000', '   m_bDestroyChildrenWhenDestroyed 1',
          '   m_bDigWhenLast %d' % dig,
          '   m_DestroySpawnObjects {',
          '    SCR_ParticleSpawnable "{%s}" {' % guid(name + '.p1'), '     m_Particle "{3648A5EB119BD17C}Particles/Props/Dest_Prop_Wood_Large.ptc"', '    }',
          '    SCR_ParticleSpawnable "{%s}" {' % guid(name + '.p2'), '     m_Particle "{59420DC7DC55F76C}Particles/Props/Dest_Prop_Default_Medium.ptc"', '    }',
          '   }', '   m_bDeleteAfterFinalPhase 0', '   m_aDamagePhases {']
    for i, phase_model in enumerate(phases):
        t += ['    SCR_DamagePhaseData "{%s}" {' % guid(name + '.ph%d' % i), '     m_fPhaseHealth 100000',
              '     m_PhaseModel "%s"' % xob(phase_model), '    }']
    t += ['   }', '   m_eMaterialSoundType BREAK_WOOD_SOLID', '  }',
          '  RplComponent "{%s}" {' % guid(name + '.rpl'), '   Enabled 1', '  }',
          '  Hierarchy "{%s}" {' % guid(name + '.hier'), '  }']
    if dig:
        t += dig_actions(name)
    t += [' }', '}', '']
    prefab(name, '\n'.join(t))


NL = chr(10)


def lamp_prefab():
    """As the vanilla LampIndustrial_01: a destructible lamp, and its LightEntity a destructible child that goes with it"""
    name = 'TT_Sup_Lamp'
    t = ['GenericEntity {', ' ID "%s"' % guid(name + '.id'), ' components {',
         '  MeshObject "{%s}" {' % guid(name + '.mesh'), '   Object "%s"' % xob(name), '  }',
         '  RigidBody "{%s}" {' % guid(name + '.body'), '   ModelGeometry 1', '   Static 1', '   ResponseIndex "SmallDestructible"', '  }',
         '  SCR_DestructionMultiPhaseComponent "{%s}" : "{76DA308CC9E2AB84}Prefabs/Props/Core/DestructionMultiPhase_Base.ct" {' % guid(name + '.dst'),
         '   Enabled 1', '   "Additional hit zones" {', '    SCR_HitZone Default {', '     "Kinetic multiplier" 3', '    }', '   }',
         '   m_fBaseHealth 50', '   m_fDamageThresholdMaximum 10000', '   m_bDestroyChildrenWhenDestroyed 1', '   m_bDeleteAfterFinalPhase 0',
         '   m_aDamagePhases {', '    SCR_DamagePhaseData "{%s}" {' % guid(name + '.ph0'), '     m_fPhaseHealth 500',
         '     m_PhaseModel "%s"' % xob(name + '_Dst'), '    }', '   }', '   m_eMaterialSoundType BREAK_GLASS', '  }',
         '  RplComponent "{%s}" {' % guid(name + '.rpl'), '   Enabled 1', '  }',
         '  GZ_PowerLampComponent "{B2CC0488DE5523C2}" {', '   m_sGlassOn "%s"' % ref('%s/Data/TT_Sup_Glass.emat' % ASSET_REL),
         '   m_sGlassOff "%s"' % ref('%s/Data/TT_Sup_GlassOff.emat' % ASSET_REL), '  }',
         '  Hierarchy "{%s}" {' % guid(name + '.hier'), '  }', ' }', ' {']
    # As the vanilla lit lamps: a soft shadowless point round the bulb and a stronger spot that does the lighting. Without
    # CastShadow 0 / NearPlane 0.4 the lamp's own bulb and cage shadow the light away. No StreetLampComponent: it would
    # switch the lamp by time of day, and underground it is always on
    light_prefab('TT_Sup_Lamp_light_point', ['LV 2', 'CastShadow 0', 'Type Point', 'Radius 7', 'NearPlane 0.4'])
    light_prefab('TT_Sup_Lamp_light_spot', ['LV 6', 'Type Spot', 'Radius 9', 'NearPlane 0.4', 'SpotAngle 130'])
    # stands in for the light the walls would throw back (the engine has no bounce light): wide, very faint, shadowless.
    # Shadowless lights pass through earth: keep the radius small
    light_prefab('TT_Sup_Lamp_light_fill', ['LV 0', 'CastShadow 0', 'Type Point', 'Radius 10', 'NearPlane 0.4'])
    t += lamp_light(name, 'light', 'TT_Sup_Lamp_light_point', -0.215)
    t += lamp_light(name, 'spot', 'TT_Sup_Lamp_light_spot', -0.25, pitch=-90)
    t += lamp_light(name, 'fill', 'TT_Sup_Lamp_light_fill', -0.215)
    prefab(name, NL.join(t + [' }', '}', '']))


def light_prefab(name, props):
    """The light alone, as vanilla's Lights/LightPrefabs: brightness and reach are tuned here"""
    prefab(name, NL.join(['LightEntity : "{C274EE54AB618B04}Prefabs/Structures/Core/Lamp_LightEntity_base.et" {',
                          ' ID "%s"' % guid(name + '.id'), ' components {',
                          '  StreetLampComponent "{55A0954A909C9109}" {', '   Enabled 0', '  }',
                          '  RplComponent "{585699AC653DD54C}" {', '   Enabled 1', '  }', ' }', ' Color 1 0.64 0.34 1'] +
                         [' ' + p for p in props] + ['}', '']))


def lamp_light(lamp, key, light, height, pitch=None):
    t = ['  LightEntity : "%s" {' % pref(light), '   ID "%s"' % guid(lamp + '.' + key), '   components {',
         '    SCR_DestructionMultiPhaseComponent "{55AAFED3CA70E245}" {', '     Enabled 1', '    }', '   }',
         '   coords 0 %g 0' % height]
    if pitch is not None:
        t.append('   angles %g 0 0' % pitch)
    return t + ['  }']


def child(parent, key, prefab_ref, cls='GenericEntity', coords=None, yaw=None, extra=None, children=None, indent='  '):
    t = ['%s%s : "%s" {' % (indent, cls, prefab_ref), '%s ID "%s"' % (indent, guid(parent + '.' + key))]
    if extra:
        t += [indent + ' ' + line for line in extra]
    if coords:
        t.append('%s coords %g %g %g' % ((indent,) + tuple(coords)))
    if yaw is not None:
        t.append('%s angleY %g' % (indent, yaw))
    if children:
        t += [indent + ' {'] + children + [indent + ' }']
    t.append(indent + '}')
    return t


def models():
    # TS_CABLES=1 puts the built-in cable models back (2026-12-21: off by default, the wire generator hangs the
    # lines at runtime instead; see Docs/Handoff_Mistral_2026-12-21_wires.md)
    cables = os.environ.get('TS_CABLES') == '1'
    manifest = json.load(open(os.path.join(STAGE, 'manifest.json')))
    if not cables:
        manifest = {k: v for k, v in manifest.items() if not k.startswith('TT_Sup_Wire')}
    for name, info in manifest.items():
        path = os.path.join(ASSETS, name + '.xob.meta')
        text = xob_meta(name, info)
        if os.path.exists(path):            # rewritten (colliders may have changed), keeping the resource's GUID
            old = re.search(r'Name "([^"]+)"', open(path, encoding='utf-8').read()).group(1)
            text = re.sub(r'Name "[^"]+"', 'Name "%s"' % old, text, count=1)
        write(path, text)
    for name in manifest:
        shutil.copy2(os.path.join(STAGE, name + '.fbx'), os.path.join(ASSETS, name + '.fbx'))
        print('model', name, manifest[name]['tris'], 'tris')

    stages = ['TT_Sup_Collapse_Crouch', 'TT_Sup_Collapse_Prone', 'TT_Sup_Collapse_Blocked']        # one per blast
    frame_prefab('TT_Sup_Frame_A', 'TT_Sup_Frame_A', stages)
    frame_prefab('TT_Sup_Frame_B', 'TT_Sup_Frame_B', stages)
    frame_prefab('TT_Sup_Frame_C', 'TT_Sup_Frame_C', stages)
    frame_prefab('TT_Sup_Frame_A_Crawl', 'TT_Sup_Frame_A', ['TT_Sup_Collapse_Prone'], dig=False)      # passable: nothing to dig
    frame_prefab('TT_Sup_Frame_A_Blocks', 'TT_Sup_Frame_A', ['TT_Sup_Collapse_Blocked'])
    static_prefab('TT_Sup_State_Crouch', 'TT_Sup_Collapse_Crouch', True)      # already fallen, for placing by hand
    static_prefab('TT_Sup_State_Prone', 'TT_Sup_Collapse_Prone', True)
    static_prefab('TT_Sup_State_Blocked', 'TT_Sup_Collapse_Blocked', True)
    lamp_prefab()
    wire_prefabs = ('TT_Sup_Wire_Straight_4', 'TT_Sup_Wire_Turn90') if cables else ()
    for n in wire_prefabs + ('TT_Sup_Detail_Straight_4', 'TT_Sup_Detail_Turn90'):
        static_prefab(n, n, False)

    # frames with a lamp hanging from the cap
    for base in ('TT_Sup_Frame_A', 'TT_Sup_Frame_C'):
        name = base + '_Lamp'
        prefab(name, '\n'.join(['GenericEntity : "%s" {' % pref(base), ' ID "%s"' % guid(base + '.id'), ' {'] +
                               child(name, 'lamp', pref('TT_Sup_Lamp'), coords=(0.40, 2.155, 0)) + [' }', '}', '']))

    # the demo: three Straight_4 and a Turn90 with everything on
    name = 'Sup_Demo'
    wall = ref('%s/Data/TT_Sup_Wall.emat' % ASSET_REL)
    tt = os.path.join(ADDON, 'Prefabs', 'Tunnels', 'Pieces', 'Standing')

    def piece(key, piece_name, coords):
        text = open(os.path.join(tt, piece_name[3:] + '.et'), encoding='utf-8').read()
        comp = re.search(r'MeshObject "(\{[0-9A-F]{16}\})"', text).group(1)
        piece_ref = ref('Prefabs/Tunnels/Pieces/Standing/%s.et' % piece_name[3:])
        extra = ['components {', ' MeshObject "%s" {' % comp, '  Materials {',
                 '   MaterialAssignClass "{%s}" {' % guid(name + '.' + key + '.wall'), '    SourceMaterial "TT_Earth"',
                 '    AssignedMaterial "%s"' % wall, '   }', '  }', ' }', '}']
        return child(name, key, piece_ref, cls='Building', coords=coords, extra=extra)

    t = ['GenericEntity {', ' ID "%s"' % guid(name + '.id'), ' {']
    layout = [('s0', 'TT_Straight_4', (0, 0, 0), 'Straight_4'), ('s1', 'TT_Straight_4', (0, 0, 4), 'Straight_4'),
              ('s2', 'TT_Straight_4', (0, 0, 8), 'Straight_4'), ('t3', 'TT_Turn90', (0, 0, 12), 'Turn90')]
    for key, piece_name, at, shape in layout:
        t += piece(key, piece_name, at)
        if cables:
            t += child(name, key + '.wire', pref('Sup_Wire_' + shape), coords=at)
        t += child(name, key + '.detail', pref('Sup_Detail_' + shape), coords=at)
    # frame stations as in ts_lib.STATIONS: 0.9 and 3.0 m into a 4 m straight, where the cable is pinned
    for key, frame, z in (('f0', 'Sup_Frame_A', 0.9), ('f1', 'Sup_Frame_A_Lamp', 4.9), ('f2', 'Sup_Frame_B', 8.9),
                          ('f3', 'Sup_Frame_C_Lamp', 11.0)):
        t += child(name, key, pref(frame), coords=(0, 0, z))
    t += [' }', '}', '']
    prefab(name, '\n'.join(t))


if __name__ == '__main__':
    {'textures': textures, 'materials': materials, 'models': models}[sys.argv[1]]()

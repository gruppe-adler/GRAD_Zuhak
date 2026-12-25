"""Stage Task 2 (TT_Arms_* extraction + Room*.et de-cabled drafts) and Task 3 (Storage Niche Plug metas/emats/prefab)
into C:\\Users\\nomisum\\Documents\\Shashpul_rooms_opt_niche\\ without modifying any existing addon files.

Usage (plain Python or Blender Python):
  & "C:\\Program Files\\Blender Foundation\\Blender 4.5\\4.5\\python\\bin\\python.exe" Docs\\blender\\rooms_rework\\stage_wires_and_niche_prefabs.py
"""
import hashlib, os, re, subprocess, sys, json

HERE = os.path.dirname(os.path.abspath(__file__))
ADDON = os.path.abspath(os.path.join(HERE, '..', '..', '..'))
STAGE_ROOT = r'C:\Users\nomisum\Documents\Shashpul_rooms_opt_niche'
BLENDER = r'C:\Program Files\Blender Foundation\Blender 4.5\blender.exe'

ROOMS = [
    ('TT_Room', 'Room'),
    ('TT_Room_Aid', 'Room_Aid'),
    ('TT_Room_Ambush', 'Room_Ambush'),
    ('TT_Room_Armory', 'Room_Armory'),
    ('TT_Room_Barracks', 'Room_Barracks'),
    ('TT_Room_Cache', 'Room_Cache'),
    ('TT_Room_Cells', 'Room_Cells'),
    ('TT_Room_Commander', 'Room_Commander'),
    ('TT_Room_Crossroads', 'Room_Crossroads'),
    ('TT_Room_Guardpost', 'Room_Guardpost'),
    ('TT_Room_Kitchen', 'Room_Kitchen'),
    ('TT_Room_Prayer', 'Room_Prayer'),
    ('TT_Room_Shura', 'Room_Shura'),
    ('TT_Room_Sleeping', 'Room_Sleeping'),
]

PLATFORMS = ('XBOX_ONE', 'XBOX_SERIES', 'PS4', 'PS5', 'HEADLESS')
COMMON_GUIDS = {
    'PC': '0877E7C4BB2B2C9A',
    'XBOX_ONE': '9D5B6207F7628CE2',
    'XBOX_SERIES': 'DD9F02115C764647',
    'PS4': '53EC476BC921D99A',
    'PS5': 'F62AA8E7B8EA9D26',
    'HEADLESS': '3A5B3356978039E8',
}
TEX_CONF_GUIDS = {
    'TextureNType': {'PC': 'A968DA7F9A1E3A3E', 'XBOX_ONE': '7F6A4D372443A88D', 'XBOX_SERIES': '065D289C7FF8B20D',
                     'PS4': '29DF4A6CBBABE916', 'PS5': 'DED3C8CA8494EA99', 'HEADLESS': 'AFD658E4D0EB5FBC'},
    'TextureMask': {'PC': '2231C67ACC4BB0AC', 'XBOX_ONE': '3B78A666261DD8B4', 'XBOX_SERIES': '9A79E1F659B378E7',
                    'PS4': '5CB64ED6EEBDE368', 'PS5': '64796311C22F7B3C', 'HEADLESS': '0B025DFAF55852CD'},
}

def guid(key):
    return hashlib.md5(key.encode('utf-8')).hexdigest()[:16].upper()

def write_text(path, text):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, 'w', encoding='utf-8', newline='\n') as f:
        f.write(text)

# ---------------------------------------------------------------------------------------------------------------------
# TASK 2: Extract TT_Arms_Room*.fbx via lamp_arms.py + write .xob.meta + stage de-cabled Room*.et drafts

ARMS_DIR = os.path.join(STAGE_ROOT, 'arms')
PREFABS_DIR = os.path.join(STAGE_ROOT, 'prefabs_rooms')
os.makedirs(ARMS_DIR, exist_ok=True)
os.makedirs(PREFABS_DIR, exist_ok=True)

lamp_arms_script = os.path.join(ADDON, 'Docs', 'blender', 'tunnel_support', 'lamp_arms.py')
IRON_EMAT = '{FDA869C8BF86C186}Assets/Tunnels/TT/Support/Data/TT_Sup_Iron.emat'

arms_summary = []
for tt_name, et_name in ROOMS:
    pow_fbx = os.path.join(ADDON, 'Assets', 'Tunnels', 'TT', 'Support', 'Rooms', 'TT_Pow_' + et_name + '.fbx')
    arms_name = 'TT_Arms_' + et_name
    arms_fbx = os.path.join(ARMS_DIR, arms_name + '.fbx')
    cmd = [BLENDER, '--factory-startup', '-b', '--python-exit-code', '1', '-P', lamp_arms_script, '--', pow_fbx, tt_name, arms_fbx]
    proc = subprocess.run(cmd, capture_output=True, text=True)
    if proc.returncode != 0:
        print('FAILED lamp_arms for', tt_name, proc.stderr[-500:])
        sys.exit(1)
    lamp_lines = [ln.strip() for ln in proc.stdout.splitlines() if ln.startswith('LAMP ') or ln.startswith('RESULT ')]
    arms_rel = 'Assets/Tunnels/TT/Support/Rooms/%s.xob' % arms_name
    arms_guid = guid('ts_arms:' + arms_rel)
    # Write TT_Arms_<room>.xob.meta
    meta = [
        'MetaFileClass {',
        ' Name "{%s}%s"' % (arms_guid, arms_rel),
        ' Configurations {',
        '  FBXResourceClass PC {',
        '   ExportSceneHierarchy 1',
        '   MaterialAssigns {',
        '    MaterialAssignClass "{%s}" {' % guid('mat:' + arms_name),
        '     SourceMaterial "TT_Sup_Iron"',
        '     AssignedMaterial "%s"' % IRON_EMAT,
        '    }',
        '   }',
        '   MeshParams {',
        '    MeshParam %s {' % arms_name,
        '    }',
        '   }',
        '   Common TXOCommonClass "{%s}" : "{%s}Configs/System/ResourceTypes/PC/MeshObjectCommon.conf" {' % (guid('cPC:' + arms_name), COMMON_GUIDS['PC']),
        '   }',
        '   ApplicationVendor "Blender Foundation"',
        '   ApplicationName "Blender (stable FBX IO)"',
        '   ApplicationVersion "4.5.14 LTS"',
        '  }',
    ]
    for p in PLATFORMS:
        meta += [
            '  FBXResourceClass %s : PC {' % p,
            '   Common TXOCommonClass "{%s}" : "{%s}Configs/System/ResourceTypes/%s/MeshObjectCommon.conf" {' % (guid('c' + p + ':' + arms_name), COMMON_GUIDS[p], p),
            '   }',
            '  }',
        ]
    meta += [
        '  FBXResourceClass Xbox : PC {',
        '   Common TXOCommonClass "{%s}" {' % guid('cXbox:' + arms_name),
        '   }',
        '  }',
        ' }',
        '}',
    ]
    write_text(os.path.join(ARMS_DIR, arms_name + '.xob.meta'), '\n'.join(meta) + '\n')

    # Stage updated Room*.et replacing TT_Pow_<room>.xob with TT_Arms_<room>.xob
    src_et = os.path.join(ADDON, 'Prefabs', 'Tunnels', 'Rooms', et_name + '.et')
    txt = open(src_et, encoding='utf-8').read()
    pat = re.compile(r'Object "\{[0-9A-F]{16}\}Assets/Tunnels/TT/Support/Rooms/TT_Pow_' + re.escape(et_name) + r'\.xob"')
    assert len(pat.findall(txt)) == 1, 'Expected 1 TT_Pow ref in ' + src_et
    new_txt = pat.sub('Object "{%s}%s"' % (arms_guid, arms_rel), txt)
    write_text(os.path.join(PREFABS_DIR, et_name + '.et'), new_txt)
    arms_summary.append(dict(room=et_name, arms_xob='{%s}%s' % (arms_guid, arms_rel), lines=lamp_lines))
    print('OK', et_name, '->', ' | '.join(lamp_lines))

write_text(os.path.join(ARMS_DIR, 'arms_summary.json'), json.dumps(arms_summary, indent=2))

# ---------------------------------------------------------------------------------------------------------------------
# TASK 3: Stage Storage Niche Plug materials, metas, and Prefab draft (with GZ_NicheShelfRandomizerComponent)

NICHE_DIR = os.path.join(STAGE_ROOT, 'niche_plugs')
os.makedirs(NICHE_DIR, exist_ok=True)
NAME = 'TT_Plug_StorageNiche'
REL_DATA = 'Assets/Tunnels/TT/Data'

exec(compile(open(os.path.join(HERE, 'rw_layers.py'), encoding='utf-8').read(), 'rw_layers.py', 'exec'))

# Texture metas (NMO + MASK)
for kind, conf in (('NMO', 'TextureNType'), ('MASK', 'TextureMask')):
    rel = '%s/%s_%s.edds' % (REL_DATA, NAME, kind)
    g = guid('niche:' + rel)
    L = ['MetaFileClass {', ' Name "{%s}%s"' % (g, rel), ' Configurations {']
    for p in ('PC',) + PLATFORMS:
        L += ['  TIFFResourceClass %s : "{%s}Configs/System/ResourceTypes/%s/%s.conf" {' % (p, TEX_CONF_GUIDS[conf][p], p, conf), '  }']
    L += ['  TIFFResourceClass Xbox : PC {', '  }', ' }', '}']
    write_text(os.path.join(NICHE_DIR, '%s_%s.edds.meta' % (NAME, kind)), '\n'.join(L) + '\n')

# Earth MatPBRMulti emat + meta
earth_emat_rel = '%s/%s.emat' % (REL_DATA, NAME)
earth_emat_guid = guid('niche:' + earth_emat_rel)
nmo_rel = '%s/%s_NMO.edds' % (REL_DATA, NAME)
msk_rel = '%s/%s_MASK.edds' % (REL_DATA, NAME)
L = [
    'MatPBRMulti {',
    ' DielectricReflectance 0.05',
    ' DiffuseIBL 0 0 0 1',
    ' SpecularIBL 0 0 0 1',
    ' Ambient 0 0 0 1',
    ' Cull none',
    ' DisableFog 1',
    ' UVSrcGlobalMaps "UV set 2"', ' UVSrcGlobNormal "UV set 2"',
    ' MaskMap "{%s}%s"' % (guid('niche:' + msk_rel), msk_rel),
    ' GlobalNMOMap "{%s}%s"' % (guid('niche:' + nmo_rel), nmo_rel),
    ' GlobalLayerGlobalAO 0.7',
    ' DirtOpacity 0',
]
for i, ly in enumerate(LAYERS['default'], 1):
    if i > 1:
        L.append(' Enabled_%d 1' % i)
    L += [' Color_%d %g %g %g 1' % ((i,) + tuple(ly['color'])), ' BCR_%d "%s"' % (i, ly['bcr'])]
    if ly.get('nmo'):
        L.append(' NMO_%d "%s"' % (i, ly['nmo']))
    L += [' UVTransform_%d MatUVTransform "{%s}" {' % (i, guid('niche_uv%d' % i)), '  TilingU %d' % ly['tiling'],
          '  TilingV %d' % ly['tiling'], ' }', ' Roughness_%d %g' % (i, ly['rough']), ' Metalness_%d 0' % i]
L.append('}')
write_text(os.path.join(NICHE_DIR, NAME + '.emat'), '\n'.join(L) + '\n')

def emat_meta_text(g, rel):
    M = ['MetaFileClass {', ' Name "{%s}%s"' % (g, rel), ' Configurations {', '  EMATResourceClass PC {', '  }']
    for p in PLATFORMS + ('Xbox',):
        M += ['  EMATResourceClass %s : PC {' % p, '  }']
    return '\n'.join(M + [' }', '}']) + '\n'

write_text(os.path.join(NICHE_DIR, NAME + '.emat.meta'), emat_meta_text(earth_emat_guid, earth_emat_rel))

# Timber shelf MatPBRBasic emat + meta (reusing existing scanned TT_Sup_Timber_BCR/NMO at >= 2048 px/m!)
wood_emat_rel = '%s/TT_Niche_Wood.emat' % REL_DATA
wood_emat_guid = guid('niche:' + wood_emat_rel)
wood_emat = '\n'.join([
    'MatPBRBasic {',
    ' Color 0.72 0.56 0.40 1',
    ' RoughnessScale 1',
    ' MetalnessScale 1',
    ' DielectricReflectance 0.04',
    ' DiffuseIBL 0 0 0 1',
    ' SpecularIBL 0 0 0 1',
    ' Ambient 0 0 0 1',
    ' DisableFog 1',
    ' BCRMap "{9AF7D5373034A6C0}Assets/Tunnels/TT/Support/Textures/TT_Sup_Timber_BCR.edds"',
    ' NMOMap "{3234C791B4AE2531}Assets/Tunnels/TT/Support/Textures/TT_Sup_Timber_NMO.edds"',
    '}',
]) + '\n'
write_text(os.path.join(NICHE_DIR, 'TT_Niche_Wood.emat'), wood_emat)
write_text(os.path.join(NICHE_DIR, 'TT_Niche_Wood.emat.meta'), emat_meta_text(wood_emat_guid, wood_emat_rel))

# Find TT_Ground emat GUID from TT_End.xob.meta
end_meta = open(os.path.join(ADDON, 'Assets', 'Tunnels', 'TT', 'TT_End.xob.meta'), encoding='utf-8').read()
m_gnd = re.search(r'SourceMaterial "TT_Ground"\s*\n\s*AssignedMaterial "([^"]+)"', end_meta)
TT_GROUND_EMAT = m_gnd.group(1) if m_gnd else '{7F6A4D372443A88D}Assets/Tunnels/TT/Data/TT_Ground.emat'

# XOB meta for TT_Plug_StorageNiche
niche_xob_rel = 'Assets/Tunnels/TT/%s.xob' % NAME
niche_xob_guid = guid('niche:' + niche_xob_rel)
xob_meta = [
    'MetaFileClass {',
    ' Name "{%s}%s"' % (niche_xob_guid, niche_xob_rel),
    ' Configurations {',
    '  FBXResourceClass PC {',
    '   ExportSceneHierarchy 1',
    '   MaterialAssigns {',
    '    MaterialAssignClass "{%s}" {' % guid('nmat:earth'),
    '     SourceMaterial "TT_Earth"',
    '     AssignedMaterial "{%s}%s"' % (earth_emat_guid, earth_emat_rel),
    '    }',
    '    MaterialAssignClass "{%s}" {' % guid('nmat:ground'),
    '     SourceMaterial "TT_Ground"',
    '     AssignedMaterial "%s"' % TT_GROUND_EMAT,
    '    }',
    '    MaterialAssignClass "{%s}" {' % guid('nmat:wood'),
    '     SourceMaterial "TT_Niche_Wood"',
    '     AssignedMaterial "{%s}%s"' % (wood_emat_guid, wood_emat_rel),
    '    }',
    '   }',
    '   Common TXOCommonClass "{%s}" : "{%s}Configs/System/ResourceTypes/PC/MeshObjectCommon.conf" {' % (guid('ncPC'), COMMON_GUIDS['PC']),
    '   }',
    '   ApplicationVendor "Blender Foundation"',
    '   ApplicationName "Blender (stable FBX IO)"',
    '   ApplicationVersion "4.5.14 LTS"',
    '  }',
]
for p in PLATFORMS:
    xob_meta += [
        '  FBXResourceClass %s : PC {' % p,
        '   Common TXOCommonClass "{%s}" : "{%s}Configs/System/ResourceTypes/%s/MeshObjectCommon.conf" {' % (guid('nc' + p), COMMON_GUIDS[p], p),
        '   }',
        '  }',
    ]
xob_meta += [
    '  FBXResourceClass Xbox : PC {',
    '   Common TXOCommonClass "{%s}" {' % guid('ncXbox'),
    '   }',
    '  }',
    ' }',
    '}',
]
write_text(os.path.join(NICHE_DIR, NAME + '.xob.meta'), '\n'.join(xob_meta) + '\n')

# Prefab draft: Prefabs/Tunnels/Pieces/Standing/Plug_StorageNiche.et
# Curated standalone shelf prop prefabs from Prefabs/Props/Bamiyan/
SHELF_PROPS = [
    '{81DF9ACCBF2F948B}Prefabs/Props/Bamiyan/Bamiyan_CookingPot_Kettle.et',
    '{203A49DD72BF3D0C}Prefabs/Props/Bamiyan/Bamiyan_CookingPot_Deg.et',
    '{5A7363B2BE51D0FC}Prefabs/Props/Bamiyan/Bamiyan_CookingPot_Basin.et',
    '{FCDD298431A0645B}Prefabs/Props/Bamiyan/Bamiyan_CookingPot_Spoon.et',
    '{51ECEB003E23B076}Prefabs/Props/Bamiyan/Fields/Bamiyan_Field_WovenBaskets.et',
    '{9668964C01E747F2}Prefabs/Props/Bamiyan/Food/Bamiyan_Food_Prop_ClayCup.et',
    '{253E56A0C0637A02}Prefabs/Props/Bamiyan/Food/Bamiyan_Food_Prop_ChutneyBowl.et',
    '{AAF78BD4F5F91868}Prefabs/Props/Bamiyan/Food/Bamiyan_Food_Prop_Teapot.et',
    '{366338AA61C491B0}Prefabs/Props/Bamiyan/Food/Bamiyan_Food_Prop_TeaCup.et',
    '{9EC02B6551A291F2}Prefabs/Props/Bamiyan/Food/Bamiyan_Food_Prop_SweetsDish.et',
    '{AFA77C9D2D7EC3AD}Prefabs/Props/Bamiyan/Food/Bamiyan_Food_Prop_Pomegranate.et',
    '{BD5F39501B0520F4}Prefabs/Props/Bamiyan/Food/Bamiyan_Food_Prop_ServingBoard.et',
    '{C92C5C56EE06BA92}Prefabs/Props/Bamiyan/Food/Bamiyan_Food_Yogurt_And_Lassi_Jars.et',
    '{B977E877AB0023D0}Prefabs/Props/Bamiyan/Food/Bamiyan_Food_DriedFruit_Nuts_Bowls.et',
]
et_lines = [
    'Building {',
    ' ID "%s"' % guid('et:Plug_StorageNiche'),
    ' UndergroundStructure 1',
    ' components {',
    '  MeshObject "{%s}" {' % guid('et:mesh:Plug_StorageNiche'),
    '   Object "{%s}%s"' % (niche_xob_guid, niche_xob_rel),
    '  }',
    '  RigidBody "{%s}" {' % guid('et:rb:Plug_StorageNiche'),
    '   LayerPreset "BuildingFireView"',
    '   SimState Collision',
    '   ModelGeometry 1',
    '  }',
    '  GZ_TunnelExposureComponent "{%s}" {' % guid('et:exp:Plug_StorageNiche'),
    '   m_bKeepRendered 1',
    '   m_bExposureControl 0',
    '  }',
    '  GZ_NicheShelfRandomizerComponent "{%s}" {' % guid('et:rand:Plug_StorageNiche'),
    '   m_aPropPrefabs {',
]
for p in SHELF_PROPS:
    et_lines.append('    "%s"' % p)
et_lines += [
    '   }',
    '   m_aShelves {',
    '    GZ_NicheShelfDef "{%s}" {' % guid('shelf:0'),
    '     m_fShelfY 0.675',
    '     m_fMinX -0.56',
    '     m_fMaxX 0.56',
    '     m_fCenterZ 0.90',
    '     m_fJitterZ 0.08',
    '     m_fJitterX 0.04',
    '     m_iSlots 3',
    '     m_fFillChance 0.78',
    '    }',
    '    GZ_NicheShelfDef "{%s}" {' % guid('shelf:1'),
    '     m_fShelfY 1.175',
    '     m_fMinX -0.56',
    '     m_fMaxX 0.56',
    '     m_fCenterZ 0.90',
    '     m_fJitterZ 0.08',
    '     m_fJitterX 0.04',
    '     m_iSlots 4',
    '     m_fFillChance 0.72',
    '    }',
    '    GZ_NicheShelfDef "{%s}" {' % guid('shelf:2'),
    '     m_fShelfY 1.675',
    '     m_fMinX -0.46',
    '     m_fMaxX 0.46',
    '     m_fCenterZ 0.90',
    '     m_fJitterZ 0.07',
    '     m_fJitterX 0.03',
    '     m_iSlots 3',
    '     m_fFillChance 0.65',
    '    }',
    '   }',
    '   m_bAvoidAdjacentDuplicates 1',
    '   m_fVerticalOffset 0.002',
    '  }',
    ' }',
    ' {',
    '  GameEnvironmentProbeEntity : "{352949EEDBDE3131}Prefabs/Tunnels/Probes/TunnelProbe.et" {',
    '   ID "%s"' % guid('et:probe:Plug_StorageNiche'),
    '   coords 0 1.1 0.65',
    '   {',
    '    ProbeVolume : "{CD5BB05FBEEBAE01}Prefabs/Structures/Core/ProbeVolume_Base.et" {',
    '     ID "%s"' % guid('et:pvol:Plug_StorageNiche'),
    '     Box BoundingVolume "{%s}" {' % guid('et:pbox:Plug_StorageNiche'),
    '      Size 2.8 3.2 2.4',
    '     }',
    '    }',
    '   }',
    '  }',
    ' }',
    '}',
]
write_text(os.path.join(NICHE_DIR, 'Plug_StorageNiche.et'), '\n'.join(et_lines) + '\n')
print('DONE staging arms, Room*.et drafts, and Plug_StorageNiche prefab/metas!')

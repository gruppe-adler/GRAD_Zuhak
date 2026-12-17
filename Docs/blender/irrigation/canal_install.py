"""Install the canal pieces listed in canal_pieces.json into the addon.

    python canal_install.py <staging dir> model     the xob meta (kept if there), then the FBX
    python canal_install.py <staging dir> prefab    the prefabs and their metas, once the .xobs are built
    python canal_install.py <staging dir> script    the prefab list of the placement tool (GZ_CanalPrefabs.c)

With names after 'model' or 'prefab' only the pieces whose name contains one of them are touched.

GUIDs are made once and read back from the metas after that.
"""
import json
import os
import re
import secrets
import shutil
import sys

ADDON = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', '..'))
MUD = '{12363E81A173F35C}Assets/Structures/Irrigation/Graben/Data/Graben_Ground.emat'
# the user's choice. MatRiver didn't draw on these meshes in the first test; Data/Canal_Water.emat is an opaque stand-in
WATER = '{18FB447FA0C7B8BB}Terrains/Common/Water/River/IrrigationWater.emat'
DATA = 'Assets/Structures/Irrigation/Canal/Data/'
MATERIALS = {'Graben_Ground': MUD, 'Canal_Water': WATER,
             'Canal_PipeShade': '{%s}' + DATA + 'Canal_PipeShade.emat', 'Canal_Dark': '{%s}' + DATA + 'Canal_Dark.emat',
             'Canal_Pipe': '{A34C5A65B8D0BA1E}Assets/Props/Bamiyan/Data/Bamiyan_Rust.emat'}


def guid():
    return secrets.token_hex(8).upper()


def path(rel):
    full = os.path.join(ADDON, rel)
    os.makedirs(os.path.dirname(full), exist_ok=True)
    return full


def meta_guid(rel):
    if not os.path.exists(path(rel)):
        return None
    return re.search(r'Name "\{(\w+)\}', open(path(rel), encoding='utf-8').read()).group(1)


def write(rel, text):
    with open(path(rel), 'w', encoding='utf-8', newline='\n') as f:
        f.write(text)


def assign(source):
    """the material of a slot; the canal's own ones take their GUID from their meta"""
    material = MATERIALS[source]
    if '{%s}' in material:
        material = material % meta_guid(material[4:] + '.meta')
    return '    MaterialAssignClass "{%s}" {\n     SourceMaterial "%s"\n     AssignedMaterial "%s"\n    }\n' % (guid(), source, material)


def xob_meta(g, name, model, materials):
    text = open(path('Assets/Structures/Irrigation/Graben/Graben_BERM_R.xob.meta'), encoding='utf-8').read()
    text = re.sub(r'Name "\{\w+\}[^"]+"', 'Name "{%s}%s.xob"' % (g, model), text)
    assigns = ''.join(assign(s) for s in materials)
    text = re.sub(r'(MaterialAssigns \{\n).*?(\n   \}\n   MeshParams)', lambda m: m.group(1) + assigns.rstrip('\n') + m.group(2), text, flags=re.S)
    return text.replace('Graben_BERM_R', name)


def component(name):
    """GZ_CanalPieceComponent as the prefab of GZ_Canal_<width>_<kind> carries it"""
    kind = name.split('_', 3)[3]
    shape = 1 if kind == 'T' else 2 if kind in ('Start', 'End') else 0
    curve = re.match(r'Curve_(\d+)_([LR])', kind)
    turn = int(curve.group(1)) * (1 if curve.group(2) == 'R' else -1) if curve else 0
    length = 3 if kind == 'CarBridge' else 0        # 0: the component's default, 1 m
    values = ''.join('   %s %d\n' % (key, v) for key, v in (('m_iShape', shape), ('m_fTurn', turn), ('m_fLength', length)) if v)
    return '  GZ_CanalPieceComponent "{%s}" {\n%s  }\n' % (guid(), values)


def install(piece, step, staging):
    name = piece['name']
    model = 'Assets/Structures/Irrigation/Canal/' + name
    prefab = 'Prefabs/Structures/Irrigation/Canal/' + name + '.et'
    if step == 'model':
        if not meta_guid(model + '.xob.meta'):
            write(model + '.xob.meta', xob_meta(guid(), name, model, piece['materials']))
        text = open(path(model + '.xob.meta'), encoding='utf-8').read()
        new = re.sub(r'(SourceMaterial "Canal_Water"\s*AssignedMaterial ")[^"]*(")', lambda m: m.group(1) + WATER + m.group(2), text)
        for source in piece['materials']:        # a slot the model has got since
            if 'SourceMaterial "%s"' % source not in new:
                new = new.replace('MaterialAssigns {\n', 'MaterialAssigns {\n' + assign(source), 1)
        if new != text:
            write(model + '.xob.meta', new)
        shutil.copyfile(os.path.join(staging, name + '.fbx'), path(model + '.fbx'))
        return
    model_guid = meta_guid(model + '.xob.meta')
    assert os.path.exists(path(model + '.xob')), 'build the model first: ' + name
    if os.path.exists(path(prefab)):
        text = open(path(prefab), encoding='utf-8').read()
        if 'GZ_CanalPieceComponent' not in text:    # otherwise kept: it may have been edited in Workbench
            write(prefab, text.replace(' components {\n', ' components {\n' + component(name), 1))
        return
    g = meta_guid(prefab + '.meta') or guid()
    write(prefab, 'GenericEntity {\n ID "%s"\n components {\n%s  MeshObject "{%s}" {\n   Object "{%s}%s.xob"\n   Materials {\n    MaterialAssignClass "{%s}" {\n'
                  '     SourceMaterial "Canal_Water"\n     AssignedMaterial "%s"\n    }\n   }\n  }\n'
                  '  RigidBody "{%s}" {\n   LayerPreset "BuildingFireView"\n   SimState Collision\n   ModelGeometry 1\n  }\n }\n}\n'
          % (guid(), component(name), guid(), model_guid, model, guid(), WATER, guid()))
    meta = open(path('Prefabs/Structures/Irrigation/Graben/Graben_BERM_R.et.meta'), encoding='utf-8').read()
    write(prefab + '.meta', re.sub(r'Name "\{\w+\}[^"]+"', 'Name "{%s}%s"' % (g, prefab), meta))


# the order of GZ_CanalKit's kinds in Scripts/WorkbenchGame/Canal/GZ_CanalTool.c
KINDS = ['Straight_1', 'Curve_5_L', 'Curve_5_R', 'Curve_10_L', 'Curve_10_R', 'Curve_15_L', 'Curve_15_R',
         'Outlet_L', 'Outlet_R', 'T', 'Start', 'End', 'Bridge_1', 'Widen', 'Narrow', 'CarBridge',
         'Curve_30_L', 'Curve_30_R']
MISSING = [('L', 'Widen'), ('S', 'Narrow')]     # nothing wider than L, nothing narrower than S


def script():
    lines = []
    for width in 'SML':
        for kind in KINDS:
            rel = 'Prefabs/Structures/Irrigation/Canal/GZ_Canal_%s_%s.et' % (width, kind)
            if (width, kind) in MISSING:
                lines.append('\t\tprefabs.Insert(ResourceName.Empty);\n')
                continue
            g = meta_guid(rel + '.meta')
            assert g, 'no prefab yet: ' + rel
            lines.append('\t\tprefabs.Insert("{%s}%s");\n' % (g, rel))
    write('Scripts/WorkbenchGame/Canal/GZ_CanalPrefabs.c',
          '#ifdef WORKBENCH\n'
          '// Written by Docs/blender/irrigation/canal_install.py (script step): don\'t edit by hand\n'
          'class GZ_CanalPrefabs\n{\n'
          '\t//! The canal prefabs, at width * GZ_CanalKit.COUNT + kind\n'
          '\tstatic void Fill(notnull array<ResourceName> prefabs)\n\t{\n%s\t}\n}\n#endif\n' % ''.join(lines))
    print('script:', len(lines), 'prefabs')


def main():
    staging, step = sys.argv[1], sys.argv[2]
    if step == 'script':
        return script()
    listing = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'canal_pieces.json')
    pieces = json.load(open(listing))
    if len(sys.argv) > 3:
        pieces = [p for p in pieces if any(part in p['name'] for part in sys.argv[3:])]
    for piece in pieces:
        install(piece, step, staging)
    print(step, len(pieces), 'pieces')


main()

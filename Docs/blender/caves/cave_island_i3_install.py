"""Installs one more island (I3, built for roof slots that tilt about 10 degrees) by cloning the files of I2, in the order a running Workbench needs.
  python -I cave_island_i3_install.py <export folder> stage1 [--dry]   opacity TIFF + meta (rebuild the TIFF in Workbench, wait for the .edds)
  python -I cave_island_i3_install.py <export folder> stage2 [--dry]   alpha emat + meta, xob.meta, prefab + meta (rebuild the emat twice, 5 s apart)
  python -I cave_island_i3_install.py <export folder> stage3 [--dry]   the FBX, last
Export first:  ISL_UV=alpha ISL_DISH=0.04 ISL_W=0.9 ISL_ONLY=I3 blender --factory-startup -b --python-exit-code 1 --python cave_island_export.py -- <export folder>
Nothing existing is overwritten (it stops if a target exists). GUIDs come from the same md5 scheme as cave_island_alpha_install.py."""
import hashlib, os, re, shutil, sys

HERE = os.path.dirname(os.path.abspath(__file__))
ADDON = os.path.abspath(os.path.join(HERE, '..', '..', '..'))
ISL = os.path.join(ADDON, 'Assets', 'Tunnels', 'Cave', 'Islands')
PREF = os.path.join(ADDON, 'Prefabs', 'Tunnels', 'TT')
REL = 'Assets/Tunnels/Cave/Islands/'
exp, stage = sys.argv[1], sys.argv[2]
dry = '--dry' in sys.argv
K, T = 'I3', 'I2'


def guid(key):
    return hashlib.md5(('SP_ISLAND_ALPHA_' + key).encode()).hexdigest()[:16].upper()


def rd(p):
    return open(p, encoding='utf-8').read()


def put(path, text):
    print('write', os.path.relpath(path, ADDON))
    if os.path.exists(path):
        sys.exit('exists already, not overwriting: ' + path)
    if not dry:
        with open(path, 'w', encoding='utf-8', newline='\n') as f:
            f.write(text)


def name_line(t, new):
    return re.sub(r' Name "[^"]*"', ' Name "%s"' % new, t, count=1)


a_g, e_g, x_g, p_g = guid('a.I3'), guid('emat.I3'), guid('xob.I3'), guid('et.I3')
if stage == 'stage1':
    src = os.path.join(exp, 'TT_Island_I3_A.tif')
    dst = os.path.join(ISL, 'TT_Island_I3_A.tif')
    if os.path.exists(dst):
        sys.exit('exists: ' + dst)
    print('copy', dst)
    if not dry:
        shutil.copy2(src, dst)
    put(os.path.join(ISL, 'TT_Island_I3_A.edds.meta'), name_line(rd(os.path.join(ISL, 'TT_Island_I2_A.edds.meta')), '{%s}%sTT_Island_I3_A.edds' % (a_g, REL)))
    print('next: wb_resources rebuild on TT_Island_I3_A.tif, wait for the .edds')
elif stage == 'stage2':
    if not dry and not os.path.exists(os.path.join(ISL, 'TT_Island_I3_A.edds')):
        sys.exit('opacity .edds not built yet')
    em = rd(os.path.join(ISL, 'TT_Cave_Island_Alpha_I2.emat'))
    em = re.sub(r'OpacityMap "[^"]*"', 'OpacityMap "{%s}%sTT_Island_I3_A.edds"' % (a_g, REL), em)
    put(os.path.join(ISL, 'TT_Cave_Island_Alpha_I3.emat'), em)
    put(os.path.join(ISL, 'TT_Cave_Island_Alpha_I3.emat.meta'), name_line(rd(os.path.join(ISL, 'TT_Cave_Island_Alpha_I2.emat.meta')), '{%s}%sTT_Cave_Island_Alpha_I3.emat' % (e_g, REL)))
    x = rd(os.path.join(ISL, 'TT_Island_I2.xob.meta'))
    x = name_line(x, '{%s}%sTT_Island_I3.xob' % (x_g, REL))
    x = x.replace('TT_Island_I2', 'TT_Island_I3').replace('TT_Cave_Island_Alpha_I2', 'TT_Cave_Island_Alpha_I3')
    x = re.sub(r'AssignedMaterial "\{[0-9A-F]+\}(Assets/Tunnels/Cave/Islands/TT_Cave_Island_Alpha_I3.emat)"', lambda m: 'AssignedMaterial "{%s}%s"' % (e_g, m.group(1)), x)
    ids = iter([guid('ma0.I3'), guid('ma1.I3')])
    x = re.sub(r'MaterialAssignClass "\{[0-9A-F]+\}"', lambda m: 'MaterialAssignClass "{%s}"' % next(ids), x)
    x = re.sub(r'Common TXOCommonClass "\{([0-9A-F]+)\}"', lambda m: 'Common TXOCommonClass "{%s}"' % guid('txo.I3.' + m.group(1)), x)
    put(os.path.join(ISL, 'TT_Island_I3.xob.meta'), x)
    et = rd(os.path.join(PREF, 'TT_Island_I2.et'))
    et = re.sub(r'GenericEntity \{\n ID "[0-9A-F]+"', 'GenericEntity {\n ID "%s"' % guid('et.id.I3'), et)
    et = re.sub(r'MeshObject "\{[0-9A-F]+\}"', 'MeshObject "{%s}"' % guid('et.mesh.I3'), et)
    et = re.sub(r'RigidBody "\{[0-9A-F]+\}"', 'RigidBody "{%s}"' % guid('et.rb.I3'), et)
    et = re.sub(r'Object "\{[0-9A-F]+\}Assets/Tunnels/Cave/Islands/TT_Island_I2.xob"', 'Object "{%s}Assets/Tunnels/Cave/Islands/TT_Island_I3.xob"' % x_g, et)
    put(os.path.join(PREF, 'TT_Island_I3.et'), et)
    put(os.path.join(PREF, 'TT_Island_I3.et.meta'), name_line(rd(os.path.join(PREF, 'TT_Island_I2.et.meta')), '{%s}Prefabs/Tunnels/Caves/Islands/Island_I3.et' % p_g))
    print('next: rebuild the emat twice (~5 s apart), then stage3')
elif stage == 'stage3':
    dst = os.path.join(ISL, 'TT_Island_I3.fbx')
    if os.path.exists(dst):
        sys.exit('exists: ' + dst)
    print('copy', dst)
    if not dry:
        shutil.copy2(os.path.join(exp, 'TT_Island_I3.fbx'), dst)
else:
    sys.exit('stage1, stage2 or stage3')
print('guids: opacity {%s} emat {%s} xob {%s} prefab {%s}' % (a_g, e_g, x_g, p_g))

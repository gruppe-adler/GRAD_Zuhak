"""Cycles preview of the cliff round the dwelling with its real .emat layers (preview_platforms.build_mat), the room put in as the
prefab puts it (flat tan: only seen through the mouth here) and the stove pipe. Views: overview, front, niche, mouth rim close-up
(first person, 0.4 m), sill close-up, back exit.

  CLIFF_STAGE_DIR=<dwelling_cliff>/stage "C:/Program Files/Blender Foundation/Blender 5.2/blender.exe" -b --factory-startup
      --python-exit-code 1 -P Docs/blender/cliffs/preview_dwelling_cliff.py -- <Dwelling.json> <room report> <room fbx> <pipe fbx>
      <out dir> [variant=Sandstone]
"""
import json, math, os, sys
import bpy
from mathutils import Vector, Matrix

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import preview_platforms as pp  # noqa: E402

info_p, rep_p, room_fbx, pipe_fbx, out = sys.argv[sys.argv.index('--') + 1:][:5]
rest = sys.argv[sys.argv.index('--') + 6:]
var = rest[0] if rest else 'Sandstone'
info = json.load(open(info_p))
rep = json.load(open(rep_p))
cl = rep['cliff']
os.makedirs(out, exist_ok=True)
pp.d2.imc.clear_scene()
scene, cam = pp.d2._setup_cycles(1280, 800, 48)


def imp(path):
    before = set(bpy.data.objects)
    bpy.ops.import_scene.fbx(filepath=path)
    new = [o for o in bpy.data.objects if o not in before]
    keep = next(o for o in new if o.type == 'MESH' and o.name.endswith('LOD0'))
    for o in new:
        if o is not keep:
            bpy.data.objects.remove(o, do_unlink=True)
    keep.parent = None
    return keep


cliff = imp(os.path.join(pp.CLIFFS_DIR, 'Cliff_Dwelling', 'Cliff_Dwelling.fbx'))
mat = pp.build_mat('Cliff_Dwelling', var, cliff.data.uv_layers[0].name)
for i in range(len(cliff.data.materials)):
    cliff.data.materials[i] = mat
a = math.radians(info['room_yaw_deg'])
R2C = Matrix.Translation(Vector(info['room_t'])) @ Matrix.Rotation(a, 4, 'Z')      # room frame -> cliff (importer) frame


def P(x, y, z):
    return R2C @ Vector((x, y, z))


room = imp(room_fbx)
room.matrix_world = R2C @ room.matrix_world
tan = bpy.data.materials.new('room_tan')
tan.use_nodes = True
b = next(n for n in tan.node_tree.nodes if n.type == 'BSDF_PRINCIPLED')
b.inputs['Base Color'].default_value = (0.42, 0.33, 0.22, 1)
b.inputs['Roughness'].default_value = 0.9
for i in range(len(room.data.materials)):
    room.data.materials[i] = tan
pipe = imp(pipe_fbx)
fl = [Vector(q) for q in cl['flue']]
run = Vector((fl[-1].x - fl[0].x, fl[-1].y - fl[0].y, 0)).normalized()
pipe.matrix_world = R2C @ Matrix.Translation(fl[0]) @ Matrix.Rotation(math.atan2(-run.x, run.y), 4, 'Z') @ pipe.matrix_world
steel = bpy.data.materials.new('pipe')
steel.use_nodes = True
b = next(n for n in steel.node_tree.nodes if n.type == 'BSDF_PRINCIPLED')
b.inputs['Base Color'].default_value = (0.12, 0.1, 0.09, 1)
b.inputs['Roughness'].default_value = 0.7
for i in range(len(pipe.data.materials)):
    pipe.data.materials[i] = steel

c = Vector((cl['c'][0], cl['c'][1], 0))
o = Vector((cl['out'][0], cl['out'][1], 0))
al = Vector((cl['along'][0], cl['along'][1], 0))
hw = abs(cl['mouth'][0][0])
nb = cl['niche_back']
s0 = rep['sockets'][0]
sd = Vector((s0[3], s0[4], 0)).normalized()
exit_ = Vector(s0[:3]) + sd * info['back_exit_m']
q = lambda v: P(v.x, v.y, v.z)
cams = {
    'overview': (q(c + o * 30 + al * 14 + Vector((0, 0, 12))), q(c + Vector((0, 0, 4))), 30),
    'front': (q(c + o * 11 + al * -3 + Vector((0, 0, 1.7))), q(c + Vector((0, 0, 3.5))), 28),
    'niche': (q(c + o * 3.2 + al * 1.2 + Vector((0, 0, 1.7))), q(c + o * nb + Vector((0, 0, 4.0))), 18),
    'rim_close': (q(c + o * (nb + 0.4) + al * (hw + 0.2) + Vector((0, 0, 1.5))), q(c + o * nb + al * (hw + 0.2) + Vector((0, 0, 1.5))), 28),
    'sill_close': (q(c + o * (nb + 0.45) + al * (hw - 0.3) + Vector((0, 0, 0.45))), q(c + o * (cl['shell'] + 0.1) + al * (hw - 0.1)), 24),
    'flue_close': (q(fl[-1] + o * 0.9 + Vector((0, 0, -0.5))), q(fl[-1] + o * 0.2), 24),
    'back_exit': (q(exit_ + sd * 6 + Vector((0, 0, 1.7))), q(exit_ + Vector((0, 0, 1.0))), 28),
}
only = [v for v in os.environ.get('DWELL_VIEWS', '').split(',') if v]
for k, (eye, look, lens) in cams.items():
    if only and k not in only:
        continue
    cam.location = eye
    cam.rotation_euler = (look - eye).to_track_quat('-Z', 'Y').to_euler()
    cam.data.lens = lens
    cam.data.clip_start = 0.02
    scene.render.filepath = os.path.join(out, f'dwelling_{k}_{var}.png')
    bpy.ops.render.render(write_still=True)
print('PREVIEW_DWELLING_DONE', flush=True)

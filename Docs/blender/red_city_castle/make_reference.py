"""First pipeline step: the scaled Meshy shell as _scratch/00_reference.blend.

    blender --background --factory-startup --python make_reference.py -- <path to the Meshy FBX>

Source file: Meshy_AI_Desert_Cliffside_Ruins_20261201_generate.fbx (70 MB, not in
the repository). Scaled to 110 m along X, centred in plan, lowest point at z = 0.
All coordinates in tunnel_plan.py and the build scripts refer to this space.
"""
import bpy, mathutils, os, sys
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "_scratch", "00_reference.blend")
source = sys.argv[sys.argv.index("--") + 1]

for o in list(bpy.data.objects):
    bpy.data.objects.remove(o)
bpy.ops.import_scene.fbx(filepath=source)
ob = next(o for o in bpy.context.scene.objects if o.type == "MESH")
ob.name = "REF_Meshy_Castle"
bpy.context.view_layer.update()
me = ob.data
me.transform(ob.matrix_world)
ob.matrix_world = mathutils.Matrix.Identity(4)

co = np.empty(len(me.vertices) * 3, np.float32)
me.vertices.foreach_get("co", co)
co = co.reshape(-1, 3)
co *= 110.0 / (co[:, 0].max() - co[:, 0].min())
co[:, 0] -= (co[:, 0].max() + co[:, 0].min()) / 2
co[:, 1] -= (co[:, 1].max() + co[:, 1].min()) / 2
co[:, 2] -= co[:, 2].min()
me.vertices.foreach_set("co", co.ravel())
me.update()
print("reference bounds", np.round(co.min(0), 3), np.round(co.max(0), 3), "faces", len(me.polygons))

os.makedirs(os.path.dirname(OUT), exist_ok=True)
bpy.data.libraries.write(os.environ.get("REFERENCE_OUT", OUT), {ob}, fake_user=True, compress=True)
print("written")

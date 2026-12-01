"""Full high-poly build without the UI.

blender --background --factory-startup --python run_headless.py

Loads the scaled reference from _scratch/00_reference.blend and writes
_scratch/HI_Castle.blend containing only HI_Castle.
"""
import bpy, os

HERE = os.path.dirname(os.path.abspath(__file__))
SCRATCH = os.path.join(HERE, "_scratch")

with bpy.data.libraries.load(os.path.join(SCRATCH, "00_reference.blend")) as (src, dst):
    dst.objects = ["REF_Meshy_Castle"]
bpy.context.scene.collection.objects.link(bpy.data.objects["REF_Meshy_Castle"])


def load(name):
    path = os.path.join(HERE, name)
    ns = {"__file__": path, "__name__": "x"}
    exec(compile(open(path).read(), path, "exec"), ns)
    return ns


load("build_geometry.py")["build"]()
bpy.data.libraries.write(os.path.join(SCRATCH, "HI_Castle.blend"), {bpy.data.objects["HI_Castle"]}, fake_user=True, compress=False)
print("written", flush=True)

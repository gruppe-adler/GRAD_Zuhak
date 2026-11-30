# import FBX, scale x2.5, pivot at base centre, save HIGH and a 600k working mesh
import bpy, sys, time
import numpy as np
from mathutils import Matrix, Vector
src, outdir = sys.argv[sys.argv.index("--")+1:]
def log(*a): print("S", *a, flush=True)
for o in list(bpy.data.objects): bpy.data.objects.remove(o)
t=time.time(); bpy.ops.import_scene.fbx(filepath=src); log("import", round(time.time()-t,1))
o=next(o for o in bpy.data.objects if o.type=='MESH'); o.name=o.data.name="HIGH"
o.data.transform(o.matrix_world); o.matrix_world=Matrix()
co=np.empty(len(o.data.vertices)*3, np.float32); o.data.vertices.foreach_get("co",co); co=co.reshape(-1,3)*2.5
lo,hi=co.min(0),co.max(0)
co-=np.array([(lo[0]+hi[0])/2,(lo[1]+hi[1])/2,lo[2]],np.float32)
o.data.vertices.foreach_set("co",co.ravel()); o.data.update(); o.data.materials.clear()
log("dims",[round(float(v),3) for v in (hi-lo)])
bpy.ops.wm.save_as_mainfile(filepath=outdir+"/high.blend", compress=False); log("saved high")
bpy.ops.object.select_all(action='DESELECT'); o.select_set(True); bpy.context.view_layer.objects.active=o
o.name=o.data.name="WORK"
m=o.modifiers.new("d",'DECIMATE'); m.ratio=600000/len(o.data.polygons)
t=time.time(); bpy.ops.object.modifier_apply(modifier="d")
log("work",len(o.data.vertices),len(o.data.polygons),round(time.time()-t,1))
bpy.ops.wm.save_as_mainfile(filepath=outdir+"/work.blend", compress=False); log("done")

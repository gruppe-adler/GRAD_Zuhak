# LOD1-6, smooth walkable trimesh collider, FBX, report
import bpy, bmesh, sys, json
import numpy as np
outdir, dest = sys.argv[sys.argv.index("--")+1:]
NAME="Stairs_DesertStone_01"; sc=bpy.context.scene
def activate(o):
    bpy.ops.object.select_all(action='DESELECT'); o.select_set(True); bpy.context.view_layer.objects.active=o
def decimate(o,tris):
    activate(o); m=o.modifiers.new("d",'DECIMATE'); m.ratio=tris/len(o.data.polygons); m.use_collapse_triangulate=True
    bpy.ops.object.modifier_apply(modifier="d")
lod0=bpy.data.objects["LOD0"]; mpu=lod0["m_per_uv"]; del lod0["m_per_uv"]
lod0.name=lod0.data.name=NAME+"_LOD0"
lods=[lod0]; prev=lod0
for i,t in enumerate((35000,17500,8800,4400,2200,1100),1):
    o=prev.copy(); o.data=prev.data.copy(); o.name=o.data.name=f"{NAME}_LOD{i}"; sc.collection.objects.link(o)
    decimate(o,t); lods.append(o); prev=o
# collider: smoothed working mesh (no pebbles to snag on), then decimated
with bpy.data.libraries.load(outdir+"/work.blend") as (src,dst): dst.objects=["WORK"]
col=dst.objects[0]; sc.collection.objects.link(col); me=col.data
n=len(me.vertices); P=np.empty(n*3,np.float32); me.vertices.foreach_get("co",P); P=P.reshape(-1,3).astype(float); P0=P.copy()
E=np.empty(len(me.edges)*2,np.int32); me.edges.foreach_get("vertices",E); E=E.reshape(-1,2)
I=np.concatenate([E[:,0],E[:,1]]); J=np.concatenate([E[:,1],E[:,0]]); deg=np.bincount(I,minlength=n)[:,None]
for it in range(30):
    P=0.5*P+0.5*np.stack([np.bincount(I,P[J,k],n) for k in range(3)],1)/deg
flat=P0[:,2]<0.01; P[flat,2]=P0[flat,2]
me.vertices.foreach_set("co",P.astype(np.float32).ravel()); me.update()
decimate(col,8000)
col.name=col.data.name="UTM_"+NAME
bm=bmesh.new(); bm.from_mesh(col.data)
bmesh.ops.dissolve_degenerate(bm,dist=1e-4,edges=bm.edges[:]); bmesh.ops.triangulate(bm,faces=bm.faces[:])
for attempt in range(5):
    bad=[e for e in bm.edges if not e.is_manifold]
    if not bad: break
    verts={v for e in bad for v in e.verts}
    bmesh.ops.delete(bm,geom=list({f for v in verts for f in v.link_faces}),context='FACES')
    bmesh.ops.delete(bm,geom=[e for e in bm.edges if not e.link_faces],context='EDGES')
    bmesh.ops.delete(bm,geom=[v for v in bm.verts if not v.link_faces],context='VERTS')
    bmesh.ops.holes_fill(bm,edges=[e for e in bm.edges if e.is_boundary],sides=0)
    bmesh.ops.triangulate(bm,faces=bm.faces[:])
bmesh.ops.recalc_face_normals(bm,faces=bm.faces[:])
stats=dict(tris=len(bm.faces),boundary_edges=sum(e.is_boundary for e in bm.edges),nonmanifold_edges=sum(not e.is_manifold for e in bm.edges))
bm.to_mesh(col.data); bm.free()
for a in list(col.data.color_attributes): col.data.color_attributes.remove(a)
while col.data.uv_layers: col.data.uv_layers.remove(col.data.uv_layers[0])
col.data.materials.clear(); rm=bpy.data.materials.new("Rock"); col.data.materials.append(rm)
col["usage"]="RockFireView"
from mathutils.bvhtree import BVHTree
bvh=BVHTree.FromObject(lod0,bpy.context.evaluated_depsgraph_get())
dev=np.array([bvh.find_nearest(v.co)[3] for v in col.data.vertices])
stats["deviation_from_LOD0_m"]=dict(mean=round(float(dev.mean()),3),p95=round(float(np.quantile(dev,.95)),3),max=round(float(dev.max()),3))
for o in list(sc.collection.all_objects):
    if o not in lods and o!=col: bpy.data.objects.remove(o)
bpy.ops.object.select_all(action='DESELECT')
for o in lods+[col]: o.hide_set(False); o.hide_render=False; o.select_set(True)
bpy.context.view_layer.objects.active=lod0
bpy.ops.export_scene.fbx(filepath=f"{dest}/{NAME}.fbx",use_selection=True,object_types={'MESH'},use_mesh_modifiers=True,
                         mesh_smooth_type='EDGE',add_leaf_bones=False,bake_anim=False,path_mode='AUTO',use_custom_props=True)
rep=dict(asset=NAME,source="Meshy_AI_Desert_Stone_Stairway_20261130_generate.fbx (3.2M tris), scaled x2.5",
    dimensions_m=[round(float(v),2) for v in lod0.dimensions], m_per_uv_unit=round(float(mpu),3), mask_px_per_m=round(4096/mpu),
    lods={o.name:len(o.data.polygons) for o in lods}, collider=stats)
json.dump(rep,open(f"{dest}/{NAME}_report.json","w"),indent=1)
bpy.ops.wm.save_as_mainfile(filepath=outdir+"/export.blend",compress=False)
print("S",json.dumps(rep))

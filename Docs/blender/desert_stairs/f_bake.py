import bpy, bmesh, sys, time
import numpy as np
outdir=sys.argv[sys.argv.index("--")+1]; RES=4096
sc=bpy.context.scene
lod=bpy.data.objects["LOD0"]
def append(path,name):
    with bpy.data.libraries.load(path) as (src,dst): dst.objects=[name]
    o=dst.objects[0]; sc.collection.objects.link(o); return o
high=append(outdir+"/high.blend","HIGH"); work=append(outdir+"/work.blend","WORK")
# bake target: the rock faces only (timbers have their own material and UVs)
tgt=lod.copy(); tgt.data=lod.data.copy(); tgt.name="BAKE"; sc.collection.objects.link(tgt)
bm=bmesh.new(); bm.from_mesh(tgt.data)
bm.normal_update()
full_n={v.index:v.normal.copy() for v in bm.verts}
bmesh.ops.delete(bm,geom=[f for f in bm.faces if f.material_index==1],context='FACES')
bm.to_mesh(tgt.data); bm.free()
lod.hide_render=True
sc.render.engine='CYCLES'
pr=bpy.context.preferences.addons["cycles"].preferences
dev="CPU"
for t in ("OPTIX","CUDA","HIP","ONEAPI"):
    try: pr.compute_device_type=t
    except TypeError: continue
    pr.get_devices()
    if any(d.type==t for d in pr.devices):
        for d in pr.devices: d.use = d.type==t
        sc.cycles.device='GPU'; dev=t; break
print("S device",dev,flush=True)
sc.cycles.use_denoising=False
def image(name,fill=(0,0,0,0)):
    im=bpy.data.images.new(name,RES,RES,alpha=True,float_buffer=True); im.colorspace_settings.name='Non-Color'
    im.generated_color=fill; return im
def read(im):
    px=np.empty(RES*RES*4,np.float32); im.pixels.foreach_get(px); return px.reshape(RES,RES,4)
def target_mat(im):
    mat=bpy.data.materials.new("T"); mat.use_nodes=True
    tn=mat.node_tree.nodes.new("ShaderNodeTexImage"); tn.image=im; mat.node_tree.nodes.active=tn
    tgt.data.materials.clear(); tgt.data.materials.append(mat)
    for p in tgt.data.polygons: p.material_index=0
def emit_mat(o,build):
    mat=bpy.data.materials.new("E"); mat.use_nodes=True; nt=mat.node_tree; nt.nodes.clear()
    em=nt.nodes.new("ShaderNodeEmission"); out=nt.nodes.new("ShaderNodeOutputMaterial")
    nt.links.new(build(nt),em.inputs["Color"]); nt.links.new(em.outputs[0],out.inputs["Surface"])
    o.data.materials.clear(); o.data.materials.append(mat)
def bake(src,im,kind,samples,ext,**kw):
    for o in (high,work): o.hide_render=o!=src; o.hide_set(o!=src)
    target_mat(im)
    bpy.ops.object.select_all(action='DESELECT'); src.select_set(True); tgt.select_set(True); bpy.context.view_layer.objects.active=tgt
    sc.cycles.samples=samples; t=time.time()
    bpy.ops.object.bake(type=kind,use_selected_to_active=True,cage_extrusion=ext,max_ray_distance=ext*2.5,margin=16,use_clear=False,**kw)
    print("S baked",im.name,round(time.time()-t,1),flush=True)
    a=read(im); return a
MASKONLY="maskonly" in sys.argv
if not MASKONLY:
    # normal
    high.data.shade_smooth()
    nim=image("n",(0.5,0.5,1.0,0.0))
    nrm=bake(high,nim,'NORMAL',8,0.025,normal_space='TANGENT',normal_r='POS_X',normal_g='NEG_Y',normal_b='POS_Z')
    # ambient occlusion, from the full-detail source
    def ao(nt):
        n=nt.nodes.new("ShaderNodeAmbientOcclusion"); n.samples=16; n.inputs["Distance"].default_value=0.5; return n.outputs["Color"]
    emit_mat(high,ao)
    aim=image("ao",(1,1,1,0.0))
    aoa=bake(high,aim,'EMIT',32,0.025)
    ao_=np.clip(aoa[...,0],0,1)
    np.save(outdir+"/nmo.npy",np.dstack([nrm[...,0],nrm[...,1],np.zeros_like(ao_),ao_]).astype(np.float16))
# material mask from the working mesh
W=np.load(outdir+"/cls.npz")["W"]
a=work.data.color_attributes.new("w",'FLOAT_COLOR','POINT'); a.data.foreach_set("color",np.c_[W,np.ones(len(W))].astype(np.float32).ravel())
def attr(nt):
    n=nt.nodes.new("ShaderNodeAttribute"); n.attribute_name="w"; return n.outputs["Color"]
emit_mat(work,attr)
mim=image("m")
msk=bake(work,mim,'EMIT',4,0.025)
np.save(outdir+"/mask.npy",np.clip(msk[...,:3],0,1).astype(np.float16))
print("S mask mean",np.round(msk[...,:3][msk[...,3]>0.5].mean(0),3))

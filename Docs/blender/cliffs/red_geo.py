"""LOD0 geometry of the cliffs for zuhak_masks.py and red_materials.py: blender -b --factory-startup -P red_geo.py -- <out folder> <cliff> ..."""
import bpy,sys,os,numpy as np
A=sys.argv[sys.argv.index('--')+1:]
for n in A[1:]:
    f=n if n.endswith('.fbx') else f'Prefabs/Rocks/Cliffs/{n}/{n}.fbx'; b=os.path.basename(f)[:-4]
    bpy.ops.wm.read_factory_settings(use_empty=True); bpy.ops.import_scene.fbx(filepath=f)
    M=[o for o in bpy.data.objects if o.type=='MESH']; K=[o for o in M if 'LOD0' in o.name]; K=K or [max(M,key=lambda o:len(o.data.polygons))]
    P,U,N,I=[],[],[],[]
    for o in K:
        me=o.data; me.calc_loop_triangles(); L=np.zeros(len(me.loop_triangles)*3,'i4'); me.loop_triangles.foreach_get('loops',L); mi=np.zeros(len(me.loop_triangles),'i4'); me.loop_triangles.foreach_get('material_index',mi)
        vi=np.zeros(len(me.loops),'i4'); me.loops.foreach_get('vertex_index',vi); co=np.zeros(len(me.vertices)*3,'f4'); me.vertices.foreach_get('co',co); uv=np.zeros(len(me.loops)*2,'f4'); me.uv_layers[0].uv.foreach_get('vector',uv); vn=np.zeros(len(me.vertices)*3,'f4'); me.vertices.foreach_get('normal',vn)
        R=np.array(o.matrix_world,'f4'); P.append((co.reshape(-1,3)@R[:3,:3].T+R[:3,3])[vi[L]].reshape(-1,3,3)); q=vn.reshape(-1,3)@R[:3,:3].T; q/=np.linalg.norm(q,axis=1,keepdims=True)+1e-9; N.append(q[vi[L]].reshape(-1,3,3)); U.append(uv.reshape(-1,2)[L].reshape(-1,3,2)); names=[m.name for m in me.materials]; I.append(np.array([names[i] for i in mi]))
    np.savez(f'{A[0]}/{b}.npz',P=np.concatenate(P),N=np.concatenate(N),U=np.concatenate(U),M=np.concatenate(I)); print('GEO',b,len(P[0]),names)

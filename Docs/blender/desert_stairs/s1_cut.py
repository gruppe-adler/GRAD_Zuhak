# cut candidate stones out of the 3.2M source and close them
import bpy, bmesh, sys, time
import numpy as np
from mathutils import Vector, Matrix
from mathutils.kdtree import KDTree
from mathutils.bvhtree import BVHTree
work_dir, out = sys.argv[sys.argv.index("--")+1:]
f=np.load(work_dir+"/feat.npz"); P,E,hm,c=f["P"],f["E"],f["h_mid"],f["c"]
s=np.load(work_dir+"/seg.npz"); ids,cen,ext,cnt=s["ids"].copy(),s["cen"],s["ext"],s["cnt"]
I=np.concatenate([E[:,0],E[:,1]]); J=np.concatenate([E[:,1],E[:,0]])
for _ in range(1):                                      # a little more of each stone's foot
    sel=(ids[I]<0)&(ids[J]>=0)&(hm[I]>-0.006)&(c[I]<0.10); ids[I[sel]]=ids[J[sel]]
size=np.maximum(ext[:,0],ext[:,1]); small=np.minimum(ext[:,0],ext[:,1])
fill=cnt*0.0096**2/(ext[:,0]*ext[:,1]+1e-9)             # surface vs bounding rectangle: low = ragged or bitten
cand=(np.abs(cen[:,0])<1.45)&(cnt>=250)&(size>=0.18)&(size<0.55)&(small/size>0.4)&(fill>0.55); cand[0]=False
score=np.where(cand,fill.clip(0,1.3)+small/size,-1)
picks=[]
for lo,hi,n in ((0.18,0.26,8),(0.26,0.36,16),(0.36,0.55,8)):
    order=[k for k in np.argsort(-score) if score[k]>0 and lo<=size[k]<hi]
    picks+=order[:n]
print("S candidates",int(cand.sum()),"picked",len(picks),flush=True)
kd=KDTree(len(P))
for i,p in enumerate(P): kd.insert(p,i)
kd.balance()
high=bpy.data.objects["HIGH"]; me=high.data
n=len(me.vertices); V=np.empty(n*3,np.float32); me.vertices.foreach_get("co",V); V=V.reshape(-1,3)
F=np.empty(len(me.polygons)*3,np.int32); me.polygons.foreach_get("vertices",F); F=F.reshape(-1,3)
lab=np.full(n,-1); t=time.time()
lo=np.array([P[ids==k].min(0)-0.03 for k in picks]); hi=np.array([P[ids==k].max(0)+0.03 for k in picks])
near=np.zeros(n,bool)
for a,b in zip(lo,hi): near|=np.all((V>a)&(V<b),axis=1)
for i in np.where(near)[0]: lab[i]=ids[kd.find(V[i])[1]]
print("S labelled",int(near.sum()),round(time.time()-t,1),flush=True)
col=bpy.data.collections.new("Stones"); bpy.context.scene.collection.children.link(col)
stats=[]
for num,k in enumerate(picks):
    faces=F[np.all(lab[F]==k,axis=1)]
    # trim thin tabs and crumbs: open the plan-view outline with a 2 cm disc and keep the biggest blob
    RES=0.004; R=5
    fc=V[faces].mean(1); lo2=fc[:,:2].min(0)-0.04
    ij=((fc[:,:2]-lo2)/RES).astype(int); W_,H_=ij.max(0)+12
    img=np.zeros((W_,H_),bool); img[ij[:,0],ij[:,1]]=True
    def morph(a,r,grow):
        b=a if grow else ~a
        for it in range(r):
            c_=b.copy()
            c_[1:]|=b[:-1]; c_[:-1]|=b[1:]; c_[:,1:]|=b[:,:-1]; c_[:,:-1]|=b[:,1:]
            if it%2: c_[1:,1:]|=b[:-1,:-1]; c_[:-1,:-1]|=b[1:,1:]; c_[1:,:-1]|=b[:-1,1:]; c_[:-1,1:]|=b[1:,:-1]
            b=c_
        return b if grow else ~b
    img=morph(morph(img,2,True),2,False)                 # close pin holes
    op=morph(morph(img,R,False),R,True)&img              # opening
    seen_=np.zeros_like(op); best=[]
    for start in zip(*np.nonzero(op)):
        if seen_[start]: continue
        st=[start]; seen_[start]=True; m_=[start]
        while st:
            a,b_=st.pop()
            for q in ((a+1,b_),(a-1,b_),(a,b_+1),(a,b_-1)):
                if 0<=q[0]<W_ and 0<=q[1]<H_ and op[q] and not seen_[q]: seen_[q]=True; st.append(q); m_.append(q)
        if len(m_)>len(best): best=m_
    keepimg=np.zeros_like(op)
    for q in best: keepimg[q]=True
    faces=faces[keepimg[ij[:,0],ij[:,1]]]
    used,inv=np.unique(faces,return_inverse=True)
    bm=bmesh.new()
    vs=[bm.verts.new(V[i]) for i in used]
    for tri in inv.reshape(-1,3):
        try: bm.faces.new([vs[t_] for t_ in tri])
        except ValueError: pass
    # keep the largest piece
    seen=set(); comps=[]
    for v in bm.verts:
        if v in seen: continue
        st=[v]; seen.add(v); m=[v]
        while st:
            a=st.pop()
            for e in a.link_edges:
                b=e.other_vert(a)
                if b not in seen: seen.add(b); st.append(b); m.append(b)
        comps.append(m)
    comps.sort(key=len,reverse=True)
    bmesh.ops.delete(bm,geom=[v for m in comps[1:] for v in m],context='VERTS')
    # ---- one smooth closed surface through the scanned top, rounded underneath; scan detail laid back on top
    pts=np.array([v.co for v in bm.verts])
    boundary=[e for e in bm.edges if e.is_boundary]
    rim=np.array([v.co for v in {v for e in boundary for v in e.verts}])
    zcut=float(np.percentile(rim[:,2],25))
    centre=np.array(((pts[:,0].min()+pts[:,0].max())/2,(pts[:,1].min()+pts[:,1].max())/2,zcut))
    bvh=BVHTree.FromBMesh(bm)
    ico=bmesh.new(); bmesh.ops.create_icosphere(ico,subdivisions=6,radius=1.0)
    D=np.array([v.co for v in ico.verts]); D/=np.linalg.norm(D,axis=1)[:,None]
    T=np.full(len(D),np.nan)
    for i,d in enumerate(D):
        hit=bvh.ray_cast(Vector(centre),Vector(d))
        if hit[0] is not None: T[i]=hit[3]
    rimk=KDTree(len(rim))
    for i,q in enumerate(rim): rimk.insert(q,i)
    rimk.balance()
    hitp=centre+D*np.nan_to_num(T)[:,None]
    edge=np.array([rimk.find(p_)[2] for p_ in hitp])
    top=np.isfinite(T)&(D[:,2]>-0.05)
    use=top&(edge>0.012)
    P_=hitp[use]
    mir=P_[P_[:,2]>zcut+0.008].copy(); mir[:,2]=zcut-0.72*(mir[:,2]-zcut)   # the underside mirrors the top, flatter
    S_=np.concatenate([P_,mir])-centre
    rs=np.linalg.norm(S_,axis=1); ds=S_/rs[:,None]
    DEG=6
    powers=[(i,j,k) for i in range(DEG+1) for j in range(DEG+1) for k in range(DEG+1) if i+j+k<=DEG]
    def basis(u): return np.stack([u[:,0]**i*u[:,1]**j*u[:,2]**k for i,j,k in powers],1)
    A=basis(ds); pen=np.array([2e-3*(i+j+k)**3 for i,j,k in powers])
    coef=np.linalg.solve(A.T@A+np.diag(pen+1e-6),A.T@rs)
    fit=basis(D)@coef
    fit=np.clip(fit,rs.min()*0.85,rs.max()*1.05)
    t=np.clip((edge-0.008)/0.035,0,1); t=t*t*(3-2*t)
    w=np.where(top,t*np.clip((D[:,2]+0.05)/0.25,0,1),0.0)
    delta=np.clip(np.nan_to_num(T,nan=0.0)-fit,-0.02,0.02)
    r=fit+w*np.where(top,delta,0.0)
    for v,d,rr in zip(ico.verts,D,r): v.co=Vector(centre+d*rr)
    bm.free()
    ico.normal_update()
    pts=np.array([v.co for v in ico.verts])
    origin=Vector(((pts[:,0].min()+pts[:,0].max())/2,(pts[:,1].min()+pts[:,1].max())/2,pts[:,2].min()))
    zline=zcut+0.012                                     # earth line: the equator and underside are buried
    bmesh.ops.translate(ico,verts=ico.verts[:],vec=-origin)
    m_=bpy.data.meshes.new(f"C{num:02d}"); ico.to_mesh(m_); ico.free()
    o=bpy.data.objects.new(f"C{num:02d}",m_); col.objects.link(o)
    bpy.ops.object.select_all(action='DESELECT'); o.select_set(True); bpy.context.view_layer.objects.active=o
    mod=o.modifiers.new("sm",'SMOOTH'); mod.iterations=2; mod.factor=0.5; bpy.ops.object.modifier_apply(modifier="sm")
    o.data.shade_smooth()
    o["comp"]=int(k); o["ground"]=zline-float(origin.z)
    d=o.dimensions
    stats.append((o.name,round(d.x,2),round(d.y,2),round(d.z,2)))
    o.location=((num%8)*0.65,-(num//8)*0.65,0)
for s_ in stats: print("S",s_)
for o in list(bpy.context.scene.collection.all_objects):
    if o.name=="HIGH" or o.type!='MESH': bpy.data.objects.remove(o)
bpy.ops.wm.save_as_mainfile(filepath=out,compress=False)

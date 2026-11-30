# LOD0 (decimated), material slots, UVs
import bpy, bmesh, sys, json, math
import numpy as np
from mathutils import Vector
from mathutils.kdtree import KDTree
outdir=sys.argv[sys.argv.index("--")+1]
NAME="Stairs_DesertStone_01"; LOD0_TRIS=70000
d=np.load(outdir+"/cls.npz"); wood=d["wood"]
work=bpy.data.objects["WORK"]; sc=bpy.context.scene
def activate(o):
    bpy.ops.object.select_all(action='DESELECT'); o.select_set(True); bpy.context.view_layer.objects.active=o
lod=work.copy(); lod.data=work.data.copy(); lod.name=lod.data.name="LOD0"; sc.collection.objects.link(lod)
activate(lod)
m=lod.modifiers.new("d",'DECIMATE'); m.ratio=LOD0_TRIS/len(lod.data.polygons); m.use_collapse_triangulate=True
bpy.ops.object.modifier_apply(modifier="d")
me=lod.data
bm=bmesh.new(); bm.from_mesh(me)
bmesh.ops.dissolve_degenerate(bm,dist=1e-5,edges=bm.edges[:]); bmesh.ops.triangulate(bm,faces=bm.faces[:])
print("S nonmanifold",sum(not e.is_manifold for e in bm.edges),"tris",len(bm.faces))
bm.faces.ensure_lookup_table(); bm.normal_update()
F=len(bm.faces)
cen=np.array([f.calc_center_median() for f in bm.faces]); nrm=np.array([f.normal for f in bm.faces]); area=np.array([f.calc_area() for f in bm.faces])
# wood faces via nearest working-mesh vertex
kd=KDTree(len(work.data.vertices))
for v in work.data.vertices: kd.insert(v.co,v.index)
kd.balance()
iswood=np.array([wood[kd.find(Vector(c))[1]] for c in cen])
r_log=np.hypot(cen[:,1]+0.22,cen[:,2]-1.075)
near=(cen[:,0]>1.5)&(np.hypot(cen[:,1]+0.22,cen[:,2]-1.075)<0.4)          # around the log: only whole triangles of the log
inlog=np.array([all(v.co.x>1.73 and math.hypot(v.co.y+0.22,v.co.z-1.075)<0.15 for v in f.verts) for f in bm.faces])
iswood[near]=inlog[near]
for flag in (False,True):                      # patches under 20 faces take the surrounding material
    seen_=np.zeros(F,bool)
    for f0 in bm.faces:
        if seen_[f0.index] or iswood[f0.index]!=flag: continue
        st=[f0]; seen_[f0.index]=True; mem=[]
        while st:
            a_=st.pop(); mem.append(a_.index)
            for e_ in a_.edges:
                for b_ in e_.link_faces:
                    if not seen_[b_.index] and iswood[b_.index]==flag: seen_[b_.index]=True; st.append(b_)
        if len(mem)<20: iswood[mem]=not flag
# ---- charts: smoothed face normal -> a few projection directions
adj=np.array([(e.link_faces[0].index,e.link_faces[1].index) for e in bm.edges if len(e.link_faces)==2])
A=np.concatenate([adj[:,0],adj[:,1]]); B=np.concatenate([adj[:,1],adj[:,0]])
sn=nrm*area[:,None]
for _ in range(60):
    sn=sn*0.5+0.5*np.stack([np.bincount(A,sn[B,k],F) for k in range(3)],1)/3.0
sn/=np.linalg.norm(sn,axis=1)[:,None]+1e-12
DIRS=np.array([(0,-0.45,0.89),(1,0,0.15),(-1,0,0.15),(0,-1,0),(0,1,0),(0,0,-1)],float); DIRS/=np.linalg.norm(DIRS,axis=1)[:,None]
score=sn@DIRS.T; score[:,0]+=0.08
lab=np.argmax(score,1)
lab[(nrm[:,2]<-0.9)&(cen[:,2]<0.03)]=5
for _ in range(12):
    votes=np.stack([np.bincount(A,(lab[B]==k).astype(float),F) for k in range(6)],1)
    votes[np.arange(F),lab]+=0.5
    lab=np.argmax(votes,1)
lab[iswood]=6
def regions():
    seen=np.full(F,-1); regs=[]
    for f in bm.faces:
        if seen[f.index]>=0: continue
        k=len(regs); st=[f]; seen[f.index]=k; mem=[]
        while st:
            a=st.pop(); mem.append(a.index)
            for e in a.edges:
                for b in e.link_faces:
                    if seen[b.index]<0 and lab[b.index]==lab[f.index]: seen[b.index]=k; st.append(b)
        regs.append(mem)
    return regs,seen
for it in range(4):
    regs,seen=regions()
    for mem in regs:
        if len(mem)<250 and lab[mem[0]]!=6:
            nb={}
            for i in mem:
                for e in bm.faces[i].edges:
                    for g in e.link_faces:
                        if lab[g.index]!=lab[i] and lab[g.index]!=6: nb[lab[g.index]]=nb.get(lab[g.index],0)+1
            if nb: lab[mem]=max(nb,key=nb.get)
regs,seen=regions()
print("S charts",len(regs))
for f in bm.faces:
    f.smooth=True; f.material_index=1 if iswood[f.index] else 0
bm.to_mesh(me); bm.free()
me.materials.clear()
for n in (NAME,NAME+"_Wood"):
    mat=bpy.data.materials.get(n) or bpy.data.materials.new(n); me.materials.append(mat)
while me.uv_layers: me.uv_layers.remove(me.uv_layers[0])
for a in list(me.color_attributes): me.color_attributes.remove(a)
me.uv_layers.new(name="UVMap")
me.polygons.foreach_set("material_index",iswood.astype(np.int32)); me.update()
activate(lod)
chart=seen.copy()                      # chart id per face
bottom=lab==5
tri=np.array([p.vertices[:] for p in me.polygons])
V3=np.array([v.co for v in me.vertices])
q0,q1,q2=V3[tri[:,0]],V3[tri[:,1]],V3[tri[:,2]]
e1=q1-q0; l1=np.linalg.norm(e1,axis=1); t=e1/l1[:,None]
e2=q2-q0; x2=(e2*t).sum(1); y2=np.linalg.norm(e2-x2[:,None]*t,axis=1)
ek=np.array([e.vertices[:] for e in me.edges]); ei={tuple(sorted(k)):i for i,k in enumerate(ek.tolist())}
pair={}
for p in me.polygons:
    for k in p.edge_keys: pair.setdefault(ei[k],[]).append(p.index)
def get_uv():
    uv=np.empty(len(me.loops)*2,np.float32); me.uv_layers[0].data.foreach_get("uv",uv); return uv.reshape(-1,3,2).astype(float)
def metrics(U):
    d1=U[:,1]-U[:,0]; d2=U[:,2]-U[:,0]
    # J maps the face's local 2D frame to UV
    j11=d1[:,0]/l1; j21=d1[:,1]/l1
    j12=(d2[:,0]-j11*x2)/(y2+1e-12); j22=(d2[:,1]-j21*x2)/(y2+1e-12)
    E=(j11+j22)/2; Fv=(j11-j22)/2; G=(j21+j12)/2; H=(j21-j12)/2
    Q=np.hypot(E,H); R=np.hypot(Fv,G)
    return Q+R, np.abs(Q-R), j11*j22-j12*j21
def unwrap(sel):
    seam=np.zeros(len(me.edges),bool)
    for i,fs in pair.items():
        if len(fs)==2 and chart[fs[0]]!=chart[fs[1]]: seam[i]=True
    me.edges.foreach_set("use_seam",seam)
    bpy.ops.object.mode_set(mode='EDIT'); bpy.context.tool_settings.mesh_select_mode=(False,False,True)
    bpy.ops.mesh.select_all(action='DESELECT'); bpy.ops.object.mode_set(mode='OBJECT')
    me.polygons.foreach_set("select",sel.astype(bool))
    bpy.ops.object.mode_set(mode='EDIT')
    bpy.ops.uv.unwrap(method='MINIMUM_STRETCH',iterations=40,margin=0.002,fill_holes=True)
    bpy.ops.object.mode_set(mode='OBJECT')
def split(ids):
    """cut one chart in two, by position and normal, keeping each part connected"""
    X=np.concatenate([cen[ids]-cen[ids].mean(0), nrm[ids]*0.6],1)
    X=X-X.mean(0); _,_,vt=np.linalg.svd(X,full_matrices=False); pr=X@vt[0]
    side=pr>np.median(pr)
    cur=chart.max()+1
    inset=dict(zip(ids.tolist(),side.tolist())); done={}
    nbr={i:[] for i in ids.tolist()}
    for fs in pair.values():
        if len(fs)==2 and fs[0] in nbr and fs[1] in nbr: nbr[fs[0]].append(fs[1]); nbr[fs[1]].append(fs[0])
    comps=[]
    for i in nbr:
        if i in done: continue
        st=[i]; done[i]=len(comps); mem=[]
        while st:
            a=st.pop(); mem.append(a)
            for b in nbr[a]:
                if b not in done and inset[b]==inset[i]: done[b]=len(comps); st.append(b)
        comps.append(mem)
    big=[k for k,m in enumerate(comps) if len(m)>=60]
    for k,m in enumerate(comps):                       # crumbs join a big neighbour
        if k in big: continue
        for a in m:
            for b in nbr[a]:
                if done[b] in big: 
                    for q in m: done[q]=done[b]
                    break
            if done[a] in big: break
    for i,k in done.items(): chart[i]=cur+k
sel=~iswood
for rnd in range(9):
    unwrap(sel)
    U=get_uv(); s1,s2,det=metrics(U)
    # scale of each chart relative to its own 3D area
    ids_all=np.unique(chart[~iswood]); bad_ids=[]; tot_bad=0.0
    for c in ids_all:
        ids=np.where(chart==c)[0]
        k=math.sqrt(np.abs(det[ids]*area[ids]).sum()/area[ids].sum())+1e-12
        sc_=np.sqrt(s1[ids]*s2[ids])/k; an=s1[ids]/(s2[ids]+1e-12)
        sg=np.sign(np.median(det[ids]))
        bad=(sc_<0.6)|(sc_>1.7)|(an>2.2)|(det[ids]*sg<0)
        frac=area[ids][bad].sum()/area[ids].sum(); tot_bad+=area[ids][bad].sum()
        if frac>0.06 and len(ids)>250: bad_ids.append(ids)
    print("S round",rnd,"charts",len(ids_all),"bad area pct",round(float(tot_bad/area[~iswood].sum()*100),2),"to split",len(bad_ids),flush=True)
    if not bad_ids or rnd==8: break
    sel=np.zeros(F,bool)
    for ids in bad_ids: split(ids); sel[ids]=True
bpy.ops.object.mode_set(mode='EDIT'); bpy.ops.mesh.select_all(action='DESELECT'); bpy.ops.object.mode_set(mode='OBJECT')
me.polygons.foreach_set("select",(~iswood).astype(bool))
bpy.ops.object.mode_set(mode='EDIT'); bpy.ops.uv.select_all(action='SELECT')
bpy.ops.uv.average_islands_scale()
bpy.ops.object.mode_set(mode='OBJECT')
# after equalising island scale, an island far longer than its surface allows is a failed unwrap
U=get_uv(); _,_,det=metrics(U)
k=math.sqrt(np.abs(det[~iswood]*area[~iswood]).sum()/area[~iswood].sum())    # UV units per metre
for c in np.unique(chart[~iswood]):
    ids=np.where(chart==c)[0]; pts=U[ids].reshape(-1,2)
    ratio=float(np.ptp(pts,axis=0).max()) / (k*math.sqrt(area[ids].sum())+1e-9) if np.isfinite(pts).all() else 1e9
    if ratio>5:
        ax=(nrm[ids]*area[ids][:,None]).sum(0); ax/=np.linalg.norm(ax)+1e-12
        a1=np.cross(ax,(0,0,1.0) if abs(ax[2])<0.9 else (1.0,0,0)); a1/=np.linalg.norm(a1); a2=np.cross(ax,a1)
        Q=V3[tri[ids]]; U[ids]=np.stack([Q@a1,Q@a2],-1)*k
        print("S runaway island: chart",int(c),"faces",len(ids),"ratio",round(ratio,1))
me.uv_layers[0].data.foreach_set("uv",U.astype(np.float32).ravel())
U=get_uv()
for c in np.unique(chart[bottom]):
    ids=np.where(chart==c)[0]; m=U[ids].reshape(-1,2).mean(0); U[ids]=m+(U[ids]-m)*0.25
me.uv_layers[0].data.foreach_set("uv",U.astype(np.float32).ravel())
bpy.ops.object.mode_set(mode='EDIT'); bpy.ops.uv.select_all(action='SELECT')
bpy.ops.uv.pack_islands(rotate=True,margin=0.0016,margin_method='FRACTION')
bpy.ops.object.mode_set(mode='OBJECT')
U=get_uv(); uv=U.reshape(-1,2)
s1,s2,det=metrics(U)
rock=(~iswood)&(~bottom)
mpu=math.sqrt(area[rock].sum()/(np.abs(det[rock])*area[rock]).sum())
dens=np.sqrt(s1*s2)[rock]*mpu; an=(s1/(s2+1e-12))[rock]
def wq(v,w,qs):
    o=np.argsort(v); c=np.cumsum(w[o])/w.sum(); return [round(float(v[o][min(np.searchsorted(c,q/100),len(v)-1)]),2) for q in qs]
print("S m_per_uv",round(mpu,3),"coverage",round(float((np.abs(det)*area)[~iswood].sum()),3),"flipped_area_pct",round(float(area[rock][det[rock]<0].sum()/area[rock].sum()*100),3))
print("S density(area weighted) p1/5/50/95/99",wq(dens,area[rock],[1,5,50,95,99]),"aniso p50/95/99",wq(an,area[rock],[50,95,99]))
# ---- wood UVs: grain along each timber, kept inside one plank of the plank texture
U0,U1,REPEAT=220/2048,585/2048,2.0
sw=U1-U0
def ping(t): t=t%(2*sw); return U0+(t if t<sw else 2*sw-t)
cw=cen[iswood]; wi=np.where(iswood)[0]
groups=[wi[(cw[:,0]>1.72)&(cw[:,2]>0.9)], wi[(cw[:,2]<=0.9)&(cw[:,1]>-1.30)|((cw[:,2]>0.9)&(cw[:,0]<=1.72))], wi[(cw[:,2]<=0.9)&(cw[:,1]<=-1.30)]]
uvl=me.uv_layers[0].data
done=set()
for gi,g in enumerate(groups):
    g=[int(i) for i in g if int(i) not in done]; done.update(g)
    if not g: continue
    V=np.array([me.vertices[v].co for i in g for v in me.polygons[i].vertices])
    c0=V.mean(0); _,_,vt=np.linalg.svd(V-c0,full_matrices=False); ax=vt[0]
    if gi==0: ax=np.array((1.0,0,0))
    e1=np.cross(ax,(0,0,1.0)); e1/=np.linalg.norm(e1); e2=np.cross(ax,e1)
    radius=float(np.median(np.linalg.norm(np.cross(V-c0,ax),axis=1)))
    offs=0.137+0.31*gi
    for i in g:
        p=me.polygons[i]; pts=[np.array(me.vertices[v].co)-c0 for v in p.vertices]
        end=abs(np.dot(p.normal,ax))>0.65
        th=[math.atan2(q@e2,q@e1) for q in pts]
        if max(th)-min(th)>math.pi: th=[t+2*math.pi if t<0 else t for t in th]
        for k,li in enumerate(p.loop_indices):
            q=pts[k]
            if end: u=(U0+U1)/2+(q@e1)/REPEAT; v=offs+(q@e2)/REPEAT
            else:   u=ping(th[k]*radius/REPEAT); v=offs+(q@ax)/REPEAT
            uvl[li].uv=(float(u),float(v))
    print("S timber",gi,"faces",len(g),"radius",round(radius,3))
left=[int(i) for i in wi if int(i) not in done]
print("S wood faces",len(wi),"unmapped",len(left))
col=me.color_attributes.new("Col",'BYTE_COLOR','CORNER'); col.data.foreach_set("color",np.ones(len(me.loops)*4,np.float32))
lod["m_per_uv"]=mpu
bm=bmesh.new(); bm.from_mesh(me); nsharp=0
for e in bm.edges:
    e.smooth=True
    if len(e.link_faces)==2:
        a=e.calc_face_angle(0.0); z=(e.verts[0].co.z+e.verts[1].co.z)/2
        if (e.seam and a>math.radians(50)) or (z<0.02 and a>math.radians(40)): e.smooth=False; nsharp+=1
bm.to_mesh(me); bm.free()
print("S sharp edges",nsharp)
bpy.data.objects.remove(work)
bpy.ops.wm.save_as_mainfile(filepath=outdir+"/lod.blend",compress=False)
print("S wood material faces",sum(p.material_index==1 for p in me.polygons))
print("S done", round(float(area.sum()),1),"m2")

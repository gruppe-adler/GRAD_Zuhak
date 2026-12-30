"""lip.py <S_06_Keyhole> : a rock lip in the neck of a tunnel mouthpiece that hides the end face of the tunnel's 0.3 m sleeve
(TT_Ground, not darkened underground, glows pale). FBX axes: y = along the piece (engine z), tunnel joint at y 3.4, sleeve end at y 3.1"""
import bpy,sys,math,os
from mathutils import Vector
from mathutils.bvhtree import BVHTree
from mathutils.geometry import barycentric_transform
N=sys.argv[-1]; W='C:/Users/nomisum/Documents/shashpul_scratch/mouthlip/'; K='c:/Users/nomisum/Documents/my games/ArmaReforgerWorkbench/addons/Shashpul/Assets/Tunnels/TT/TT_Straight_Narrow.fbx'
CX,CZ={'S_06_Keyhole':(0,.1187),'S_01_Fissure':(-.04,.18)}[N]; YR=3.4
def tree(o):
    o.data.calc_loop_triangles(); V=[o.matrix_world@v.co for v in o.data.vertices]; T=[tuple(t.vertices) for t in o.data.loop_triangles]; return V,T,BVHTree.FromPolygons(V,T)
bpy.ops.wm.read_factory_settings(use_empty=True); bpy.ops.import_scene.fbx(filepath=K)
_,_,KT=tree(next(o for o in bpy.data.objects if o.name.endswith('LOD0')))
AX=1.1    # height of the axis over the tunnel floor
ang=lambda i,n:Vector((math.cos(2*math.pi*i/n),0,math.sin(2*math.pi*i/n)))
def sleeve(i,n):   # inner outline of the sleeve 1 cm before its end (joint at y 0, sleeve to y -0.3)
    r=KT.ray_cast(Vector((0,-.29,AX)),ang(i,n)); assert r[0]; return r[3]
SL={n:[sleeve(i,n) for i in range(n)] for n in (72,36,20)}
print('sleeve half width',round(SL[72][0],3),'up',round(SL[72][18],3),'down',round(SL[72][54],3))
bpy.ops.wm.read_factory_settings(use_empty=True); bpy.ops.import_scene.fbx(filepath=W+'bk/TT_Cave_Mouthpiece_%s.fbx'%N)
def lip(o,n,rows):
    V,T,B=tree(o); me=o.data; uvs=[u.data for u in me.uv_layers]; LT=me.loop_triangles; c=Vector((CX,0,CZ+AX))
    IN=lambda i:SL[n][i%n]-(.01 if n==72 else .016 if n==36 else .03)                       # a touch inside the opening: no slit
    def wall(i,y):
        h=B.ray_cast(Vector((CX,y,CZ+AX)),ang(i,n)); return h if h[0] is not None else None
    y1=YR-.3-.015; grid=[]; info=[]
    for i in range(n):
        # the lip leaves the neck where its slope is about 45 degrees, at least 6 cm before the sleeve
        best=None
        for k in range(6,60):
            h=wall(i,y1-k*.01)
            if h and h[3]-IN(i)<=k*.01*1.15: best=(k*.01,h[3]); break
        if not best: h=wall(i,y1-.6); best=(.6,h[3])
        info.append(best)
    dep=[b[0] for b in info]; g=.035*72/n; far=lambda a,b:min((a-b)%n,(b-a)%n); dep=[max(dep[k]-g*far(i,k) for k in range(n)) for i in range(n)]; dep=[(dep[i-1]+2*dep[i]+dep[(i+1)%n])/4 for i in range(n)]      # no jumps from one segment to the next: they shear the texture
    for i in range(n):
        d=dep[i]; ro=wall(i,y1-d)[3]+.02; col=[]
        for r in range(rows+1):
            t=r/rows; s=t*t*(3-2*t)*.5+t*.5; bump=0 if r in (0,rows) or n<72 else .008*math.sin(i*2.3+r*1.7)*math.sin(i*.9+r)
            col.append(c+Vector((0,y1-d*(1-t),0))+ang(i,n)*(ro+(IN(i)-ro)*s+bump))
        col.append(c+Vector((0,YR-.3+.03,0))+ang(i,n)*IN(i)); grid.append(col)      # wraps round the edge of the sleeve
    # tiling texture: metres round the ring and along the lip, at the density of the piece; the seam lies in the floor
    ua=wa=0
    if len(uvs):
        for q in LT:
            a,b,c3=[uvs[0][k].uv for k in q.loops]; ua+=abs((b-a).cross(c3-a))/2; wa+=q.area
    dens=math.sqrt(ua/wa) if wa else 1
    along=[[0]*len(col) for col in grid]
    for i in range(n):
        for r in range(1,len(grid[i])): along[i][r]=along[i][r-1]+(grid[i][r]-grid[i][r-1]).length
    rad=sum(SL[n])/n+.05; st=3*n//4; turn=lambda i:2*math.pi*rad*((i-st)%n)/n
    import bmesh
    bm=bmesh.new(); bm.from_mesh(me); L=[bm.loops.layers.uv[u.name] for u in me.uv_layers]; vv=[[bm.verts.new(o.matrix_world.inverted()@p) for p in col] for col in grid]
    ax=Vector((0,1,0)); bad=0; mi_count={}
    for i in range(n):
        j=(i+1)%n; d=(dep[i]+dep[j])/2; a=ang(i+.5,n)
        for r in range(rows+1):
            q=[(i,r),(j,r),(j,r+1),(i,r+1)]
            # texture: the neck folded back towards the cave, one triangle per quad so no seam runs through it
            fold=lambda i2,r2:(ang(i2,n),y1-dep[i2]-(grid[i2][r2]-grid[i2][0]).length)
            am,ym=(ang(i,n)+ang(j,n)).normalized(),(fold(i,r)[1]+fold(i,r+1)[1])/2
            h=B.ray_cast(Vector((CX,ym,CZ+AX)),am); tri=LT[h[2]] if h[0] is not None else None
            for f in (((0,1,2)),((0,2,3))):
                fv=[vv[q[k][0]][q[k][1]] for k in f]; e=bm.faces.new(fv); e.normal_update(); mid=sum((x.co for x in fv),Vector())/3
                cen=o.matrix_world.inverted()@Vector((CX,y1-2,CZ+AX))
                e.smooth=True
                if e.normal.dot(cen-mid)<0: e.normal_flip()
                if tri is None: bad+=1; continue
                e.material_index=tri.material_index; mi_count[tri.material_index]=mi_count.get(tri.material_index,0)+1
                P=[V[k] for k in tri.vertices]; nrm=(P[1]-P[0]).cross(P[2]-P[0]).normalized()
                pt={}
                for k in f:
                    i2,r2=q[k]; aa,yy=fold(i2,r2); c0=Vector((CX,yy,CZ+AX)); den=aa.dot(nrm); s=(P[0]-c0).dot(nrm)/den if abs(den)>.2 else h[3]; s=min(max(s,h[3]-.15),h[3]+.15); pt[vv[i2][r2]]=c0+aa*s
                for lo in e.loops:
                    i2,r2=next(z for z in q if vv[z[0]][z[1]]==lo.vert); tu=turn(i)+(2*math.pi*rad/n if i2==j else 0)
                    for u,ul in zip(uvs,L):
                        U=[u[k].uv.to_3d() for k in tri.loops]; lo[ul].uv=(tu*dens,along[i2][r2]*dens) if ul==L[0] else barycentric_transform(pt[lo.vert],P[0],P[1],P[2],U[0],U[1],U[2]).to_2d()
    bm.to_mesh(me); bm.free(); me.update(); print('uv per metre',round(dens,3)); print(o.name,'lip',n,'x',rows,'depth',round(min(dep),2),round(max(dep),2),'no texture',bad,'materials',mi_count,'tris now',sum(len(p.vertices)-2 for p in me.polygons))
for o in list(bpy.data.objects):
    if o.type!='MESH': continue
    kind=o.name.split('_')[-1]
    if o.name.startswith('UTM_'): lip(o,20,1)
    else: lip(o,*{'LOD0':(72,4),'LOD1':(36,2),'LOD2':(20,1)}[kind])
    for m in o.data.materials: m.name=m.name.split('.')[0]
for m in bpy.data.materials: print('mat',m.name,m.users)
bpy.ops.wm.save_as_mainfile(filepath=W+'out/%s.blend'%N)
bpy.ops.export_scene.fbx(filepath=W+'out/TT_Cave_Mouthpiece_%s.fbx'%N,use_selection=False,**eval(open(W+'opts.txt').read()))

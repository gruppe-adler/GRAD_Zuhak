import bpy,glob,json,os,sys
from mathutils import kdtree
A="C:/Users/nomisum/Documents/my games/ArmaReforgerWorkbench/addons/Shashpul/Assets/Tunnels/Cave/Deco/"; R={}
for p in sorted(glob.glob(A+'TT_Deco_Stalactite*.fbx')+glob.glob(A+'TT_Deco_Straws*.fbx')):
    n=os.path.basename(p)[8:-4]; bpy.ops.wm.read_factory_settings(use_empty=True); bpy.ops.import_scene.fbx(filepath=p)
    o=[x for x in bpy.data.objects if x.type=='MESH' and not any(k in x.name.upper() for k in ('LOD1','LOD2','LOD3','LOD4','UCX','UTM','COL'))]
    V=[m.matrix_world@v.co for m in o for v in m.data.vertices]
    if not V: print('EMPTY',n,[x.name for x in bpy.data.objects]); continue
    lo=min(v.z for v in V); rad=.07 if 'Straws' in n else .16; k=kdtree.KDTree(len(V)); [k.insert(v,i) for i,v in enumerate(V)]; k.balance(); T=[]
    for v in sorted(V,key=lambda v:v.z):
        if v.z>lo*.35 or len(T)>=6: break
        if any((v.xy-t.xy).length<rad*1.6 for t in T): continue
        # a tip: nothing nearby hangs lower
        if any(c.z<v.z-1e-4 for c,i,d in k.find_range(v,rad)): continue
        T.append(v)
    R[n]=[[round(t.x,3),round(t.z,3),round(t.y,3)] for t in T]; b=[round(f(getattr(v,a) for v in V),2) for f in (min,max) for a in 'xzy']; print('TIPS',n,len(V),b,R[n])
json.dump(R,open('drip/tips.json','w'))

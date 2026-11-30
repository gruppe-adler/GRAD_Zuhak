import bpy, sys, time
import numpy as np
outdir=sys.argv[sys.argv.index("--")+1]
me=bpy.data.objects["WORK"].data
n=len(me.vertices)
P=np.empty(n*3,np.float32); me.vertices.foreach_get("co",P); P=P.reshape(-1,3).astype(np.float64)
E=np.empty(len(me.edges)*2,np.int32); me.edges.foreach_get("vertices",E); E=E.reshape(-1,2)
N=np.empty(n*3,np.float32); me.vertices.foreach_get("normal",N); N=N.reshape(-1,3).astype(np.float64)
I=np.concatenate([E[:,0],E[:,1]]); J=np.concatenate([E[:,1],E[:,0]])
deg=np.bincount(I,minlength=n).astype(np.float64)
def smooth(X,it):
    X=X.copy()
    for _ in range(it):
        X=0.5*X+0.5*np.stack([np.bincount(I,X[J,k],n) for k in range(X.shape[1])],1)/deg[:,None]
    return X
def height(it):
    Ps=smooth(P,it); Ns=smooth(N,it); Ns/=np.linalg.norm(Ns,axis=1)[:,None]+1e-12
    return ((P-Ps)*Ns).sum(1)
t=time.time()
h_small=height(12); h_mid=height(60); h_big=height(250)
# mean-curvature style concavity, lightly smoothed
d=P[J]-P[I]; d/=np.linalg.norm(d,axis=1)[:,None]+1e-12
c=np.bincount(I,(d*N[I]).sum(1),n)/deg       # >0 concave
c=smooth(c[:,None],4)[:,0]
np.savez(outdir+"/feat.npz",P=P,N=N,E=E,h_small=h_small,h_mid=h_mid,h_big=h_big,c=c)
for k,v in (("h_small",h_small),("h_mid",h_mid),("h_big",h_big),("c",c)):
    print("S",k,np.round(np.percentile(v,[1,10,50,90,99]),4))
print("S edge len", float(np.median(np.linalg.norm(P[E[:,0]]-P[E[:,1]],axis=1))), "t", round(time.time()-t,1))

import numpy as np, sys, time
outdir=sys.argv[sys.argv.index("--")+1]
f=np.load(outdir+"/feat.npz"); P,N,E=f["P"],f["N"],f["E"]; hs,hm,hb,c=f["h_small"],f["h_mid"],f["h_big"],f["c"]
n=len(P)
def components(mask):
    parent=np.arange(n)
    e=E[mask[E[:,0]]&mask[E[:,1]]]
    a,b=e[:,0],e[:,1]
    while True:                                  # pointer-jumping connected components
        pa,pb=parent[a],parent[b]
        lo=np.minimum(pa,pb); new=parent.copy()
        np.minimum.at(new,pa,lo); np.minimum.at(new,pb,lo)
        while True:
            nn=new[new]
            if np.array_equal(nn,new): break
            new=nn
        if np.array_equal(new,parent): break
        parent=new
    lab=np.where(mask,parent,-1)
    return lab
core=((hm>0.014)&(c<0.05)) | ((hs>0.0055)&(c<0.0)&(hm>0.004))
lab=components(core)
u,cnt=np.unique(lab[lab>=0],return_counts=True)
keep=u[cnt>=25]
lab=np.where(np.isin(lab,keep),lab,-1)
# grow each stone outwards to its crease
I=np.concatenate([E[:,0],E[:,1]]); J=np.concatenate([E[:,1],E[:,0]])
allow=(hm>-0.002)&(c<0.07)
for it in range(5):
    sel=(lab[I]<0)&(lab[J]>=0)&allow[I]
    lab[I[sel]]=lab[J[sel]]
u,inv=np.unique(lab[lab>=0],return_inverse=True)
ids=np.full(n,-1); ids[lab>=0]=inv; K=len(u)
cnt=np.bincount(inv,minlength=K)
cen=np.stack([np.bincount(inv,P[lab>=0,k],K) for k in range(3)],1)/cnt[:,None]
nm=np.stack([np.bincount(inv,N[lab>=0,k],K) for k in range(3)],1)/cnt[:,None]
lo=np.full((K,3),1e9); hi=np.full((K,3),-1e9)
np.minimum.at(lo,inv,P[lab>=0]); np.maximum.at(hi,inv,P[lab>=0])
np.savez(outdir+"/seg.npz",ids=ids,cen=cen,ext=hi-lo,cnt=cnt,nm=nm)
print("S comps",K,"share",round(float((ids>=0).mean()),3))
order=np.argsort(-cnt)[:30]
for k in order: print("S big",k,int(cnt[k]),np.round(cen[k],2),np.round(hi[k]-lo[k],2),np.round(nm[k],2))

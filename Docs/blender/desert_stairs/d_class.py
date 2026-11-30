# per-vertex material weights on WORK: R = pale red rock, G = tan stone, B = grey stone (rest = red soil); wood flag
import numpy as np, sys
outdir=sys.argv[sys.argv.index("--")+1]
f=np.load(outdir+"/feat.npz"); P,N=f["P"],f["N"]; hs,hm,c=f["h_small"],f["h_mid"],f["c"]
s=np.load(outdir+"/seg.npz"); ids,cen,cnt,nm=s["ids"],s["cen"],s["cnt"],s["nm"]
n=len(P); x,y,z=P.T
rng=np.random.default_rng(11)
def sm(a,b,v):
    t=np.clip((v-a)/(b-a),0,1); return t*t*(3-2*t)
def vnoise(P,scale,seed):
    q=P*scale; i=np.floor(q).astype(np.int64); fr=q-i; fr=fr*fr*(3-2*fr)
    def h(a,b,c_):
        v=(a*73856093)^(b*19349663)^(c_*83492791)^(seed*2654435761)
        v=(v^(v>>13))*1274126177
        return ((v&0xffffff).astype(np.float64))/0xffffff
    r=0
    for dx in (0,1):
        for dy in (0,1):
            for dz in (0,1):
                w=(fr[:,0] if dx else 1-fr[:,0])*(fr[:,1] if dy else 1-fr[:,1])*(fr[:,2] if dz else 1-fr[:,2])
                r=r+w*h(i[:,0]+dx,i[:,1]+dy,i[:,2]+dz)
    return r
# ---- one palette per detected stone: (red, tan, grey)
K=len(cnt); pal=np.zeros((K,3))
for k in range(K):
    u=rng.uniform(); v=rng.uniform()
    if u<0.68:   pal[k]=(0.0+0.45*v*(rng.uniform()<0.4), 1.0, 0)          # tan, some warmed with red
    elif u<0.86: pal[k]=(0, 1.0, 0.45+0.45*v)               # grey
    else:        pal[k]=(0.9, 0.25*v, 0)                                  # reddish sandstone
W=np.zeros((n,3))
# earth ridges along the block edges are not stones: long components, and anything big on the right-hand rim
ext=s["ext"]
for k in range(1,K):
    if (cen[k,0]>1.55 and ext[k].max()>0.4) or (ext[k].max()>1.0): pal[k]=0
# stone coverage fades into the dust at the foot of each stone
cover=sm(0.002,0.012,np.maximum(hm,hs*1.5))
st=ids>0
W[st]=pal[ids[st]]*cover[st,None]
def nearest_comp(pt,minc=150):
    d=np.linalg.norm(cen-np.array(pt),axis=1); d[(cnt<minc)]=1e9; d[0]=1e9
    return int(np.argmin(d))
def inbox(x0,x1,y0,y1): return (x>x0)&(x<x1)&(y>y0)&(y<y1)
dust=sm(-0.012,0.004,hm)*(1-sm(0.09,0.16,c))      # 0 in deep creases
def setw(sel,rgb,w): W[sel]=np.array(rgb)[None,:]*w[sel,None]
# hero rocks
slab=inbox(0.50,1.16,0.60,1.56)&(N[:,2]>-0.2)&(hm>-0.006); setw(slab,(1,0,0),dust)
boulder=inbox(-1.68,-1.22,-0.18,0.82)&(hm>-0.008)&(N[:,2]>-0.2); setw(boulder,(0.75,0,0.2),dust)
greyrock=inbox(0.18,0.57,1.28,1.72)&(hm>0.0); setw(greyrock,(0,1,0.85),cover)
stake=inbox(0.74,0.93,1.56,1.93)&(hm>0.0); setw(stake,(0,1,0.6),cover)
# left side: upper part is bedrock, lower part is a stacked cobble wall
left=(x<-1.52)&(N[:,2]>-0.3)&(N[:,0]>-0.85)
bed=left&(y>-0.2)&~boulder; setw(bed,(0.85,0,0),dust*(0.75+0.25*vnoise(P,3.0,5)))
cob=left&(y<=-0.2); W[cob&~st]=0
c0=cob&(ids==0); setw(c0,(0.15,0.85,0),cover)
# right side face: only the two rock outcrops are stone, the rest is compacted earth
def poly(px):
    pts=np.array([((a-500)/200.0, 1.3+(500-b)/200.0) for a,b in px])
    inside=np.zeros(n,bool); j=len(pts)-1
    for i in range(len(pts)):
        yi,zi=pts[i]; yj,zj=pts[j]
        cross=((zi>z)!=(zj>z))&(y<(yj-yi)*(z-zi)/(zj-zi+1e-12)+yi)
        inside^=cross; j=i
    return inside
side=(x>1.62)&(N[:,0]>0.15)
side_all=(x>1.70)&((N[:,0]>0.45)|((x>1.9)&(z<1.5)))
W[side_all]=0
out=side&(poly([(350,722),(425,655),(560,578),(690,545),(735,560),(728,700),(640,750),(385,760)])|
          poly([(742,515),(830,462),(942,480),(975,560),(970,692),(820,690),(748,600)]))
setw(out,(0.9,0,0),dust*(0.7+0.3*vnoise(P,2.5,7)))
back=(y>2.30)&(N[:,1]>0.5); W[back]=0
# soil: patches of paler dust and a scatter of grit
soil=1-np.clip(W.sum(1),0,1)
patch=sm(0.52,0.80,vnoise(P,1.7,1)*0.65+vnoise(P,5.0,2)*0.35)
W[:,0]+=soil*patch*0.30*sm(0.1,0.7,N[:,2])
W=np.clip(W,0,1)
# ---- wood: protruding log end (axis X), a stick along Y, a broken shard
def capsule(a,b,r):
    a=np.array(a); b=np.array(b); ab=b-a
    t=np.clip(((P-a)@ab)/(ab@ab),0,1)
    return np.linalg.norm(P-(a+t[:,None]*ab),axis=1)<r
def seg2(a_,b_):                                  # distance in plan view to a line segment
    a_=np.array(a_); ab=np.array(b_)-a_; q=P[:,:2]-a_
    t=np.clip((q@ab)/(ab@ab),0,1); return np.linalg.norm(q-t[:,None]*ab,axis=1)
wood=(x>1.745)&((y+0.22)**2+(z-1.075)**2<0.14**2)
stickbox=(seg2((1.70,-0.69),(1.65,-1.28))<0.06)&(hm>-0.006)&(x<1.80)&(z>0.2)&(N[:,2]>-0.2)
shardbox=(seg2((1.61,-1.31),(1.76,-1.60))<0.05)&(hm>0.0)&(N[:,2]>-0.2)
wood|=stickbox|shardbox
W[wood]=0
np.savez(outdir+"/cls.npz",W=W.astype(np.float32),wood=wood)
print("S mean weights",np.round(W.mean(0),3),"wood verts",int(wood.sum()),"stick",int(stickbox.sum()),"shard",int(shardbox.sum()))

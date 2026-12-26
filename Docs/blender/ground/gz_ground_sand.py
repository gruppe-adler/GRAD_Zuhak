"""4 x 4 m of dusty sandstone soil at 1024 px/m from two CC0 scans: warm trodden earth, laid twice in different directions so that no repeat shows, with a few patches of coarser sand. NHO as the game has it: normal, height in blue, occlusion in alpha.
  python gz_ground_sand.py      about 90 s; wants the scans dirt_floor, dry_mud_field_001 (4K) and gravelly_sand (2K) of Poly Haven as <staging>/scans/<name>/{Diffuse,nor_dx,Rough,AO,Displacement}.png"""
import os,glob,sys,numpy as np
from PIL import Image,ImageFilter
Image.MAX_IMAGE_PIXELS=None
W=os.path.join(os.path.expanduser('~'),'Documents','Shashpul_ground'); S=os.path.join(W,'scans'); O=os.path.join(W,'engine','Terrains','Common','Surfaces','Data',''); os.makedirs(O,exist_ok=True)
def ld(n,k,g=False):
    im=Image.open(glob.glob(S+'/%s/%s.*'%(n,k))[0]); a=np.asarray(im,np.float32); a=a/(65535 if im.mode.startswith('I') else 255); a=a[...,:3] if a.ndim==3 else a
    return a[...,0] if g and a.ndim==3 else a
def blur(a,r):                       # wraps round, so the tile stays seamless
    n=a.shape[0]; f=np.fft.fftfreq(n)[:,None]**2+np.fft.rfftfreq(n)[None]**2; K=np.exp(-2*np.pi**2*r*r*f); g=lambda x:np.fft.irfft2(np.fft.rfft2(x)*K,x.shape).astype(np.float32); return np.dstack([g(a[...,i]) for i in range(a.shape[2])]) if a.ndim==3 else g(a)
lin=lambda a:np.where(a<=.04045,a/12.92,((a+.055)/1.055)**2.4); srgb=lambda a:np.where(a<=.0031308,a*12.92,1.055*np.clip(a,0,None)**(1/2.4)-.055)
def save(n,c,r,nx,ny,ao,want):
    l=lin(np.clip(c,0,1)); l=np.clip(l*(np.asarray(want)/l.reshape(-1,3).mean(0)),0,1); c=srgb(l); q=lambda a:np.clip(a*255+.5,0,255).astype(np.uint8)
    Image.fromarray(q(np.dstack([c,r]))).save(O+n+'_BCR.tif',compression='tiff_adobe_deflate'); Image.fromarray(q(np.dstack([nx,ny,np.zeros_like(nx),ao]))).save(O+n+'_NMO.tif',compression='tiff_adobe_deflate')
    a=lin(q(c)/255.).reshape(-1,3); print(n,c.shape,'linear mean',a.mean(0).round(3),'std',q(c).reshape(-1,3).std(0).round(1),'rough %.2f ao %.2f'%(r.mean(),ao.mean()))
R=4096; H=R//2; PATCH,LONE=0.55,2.3          # smaller = more pebbles
mn=lambda a:a.reshape(-1,3).mean(0,dtype=np.float64).astype(np.float32)
def rs(a,n): 
    f=lambda x:np.asarray(Image.fromarray(x).resize((n,n),Image.BOX if x.shape[0]>=n else Image.LANCZOS)); return np.dstack([f(a[...,i]) for i in range(a.shape[2])]) if a.ndim==3 else f(a)
def scan(n):
    c=rs(ld(n,'Diffuse'),H); N=rs(ld(n,'nor_dx'),H); h=rs(ld(n,'Displacement',1),H); r=rs(ld(n,'Rough',1),H); a=rs(ld(n,'AO',1),H); return np.dstack([c,N[...,0]*2-1,1-N[...,1]*2,h,r,a]).astype(np.float32)      # nx right, ny up
D,G,Q=scan('dirt_floor'),scan('gravelly_sand'),scan('dry_mud_field_001')
# leaves, bark and splinters out: whatever is much darker or lighter than what is around it gets a piece of clean ground from elsewhere in the same scan
def clean(D,lo,hi,shift):
    for s in shift:
        g=D[...,:3].mean(2); d=blur(g,2.0)-blur(g,40); red=blur(D[...,0]-D[...,2],2.0); red=red-blur(red,40); m=((d<-lo)|(d>hi)|(red>0.075)).astype(np.float32); m=np.clip(blur(m,6)*9,0,1); m=np.clip(blur(m,3)*1.3,0,1)[...,None]
        E=np.roll(D,s,(0,1)); mE=np.roll(m,s,(0,1)); w=m*(1-mE); w=blur(w[...,0],1.5)[...,None]; low=lambda X:blur(X[...,:3],60); E=E.copy(); E[...,:3]+=low(D)-low(E); D=D*(1-w)+E*w; print('replaced %.1f%%'%(100*w.mean()))
    return D
D=clean(D,0.050,0.055,((700,430),(-520,900),(310,-760)))
G=clean(G,0.16,0.10,((640,-510),(-830,370)))          # a pale plant and some white pebbles
turn=lambda A:(lambda B:np.dstack([B[...,:3],-B[...,4],B[...,3],B[...,5:]]))(np.rot90(A,1))          # picture a quarter turn anticlockwise, normals with it: right becomes up
def noise(cells,seed,oct=4):
    r=np.random.default_rng(seed); o=np.zeros((R,R),np.float32); amp=1
    for k in range(oct): n=cells*2**k; g=np.fft.irfft2(np.fft.rfft2(r.standard_normal((R//4,R//4)))*np.exp(-(np.hypot(np.fft.fftfreq(R//4)[:,None]*R/4,np.fft.rfftfreq(R//4)[None]*R/4)/n)**2),(R//4,R//4)); o+=amp*np.asarray(Image.fromarray((g/g.std()).astype(np.float32)).resize((R,R),Image.BICUBIC)); amp*=.5
    return o/o.std()
tile=lambda A,s:np.roll(np.tile(A,(2,2,1)),s,(0,1)); A,B,C=tile(D,(0,0)),tile(turn(D),(613,1290)),tile(G,(377,911))
flat=lambda X:(lambda l:np.dstack([X[...,:3]*(0.35+0.65*mn(l)/l),X[...,3:]]))(blur(X[...,:3],150)); A,B,C=flat(A),flat(B),flat(C); hs=lambda X:(lambda h:np.clip(h/(3*h.std()),-1,1))(X[...,5]-blur(X[...,5],220)); hA,hB,hC=hs(A),hs(B),hs(C)
# sand grains take the colour of the ground they lie in, a rest of their own stays
M=mn(A[...,:3]); g=C[...,:3].mean(2,keepdims=True); C[...,:3]=0.75*(g/g.mean(dtype=np.float64))*M+0.25*C[...,:3]*M/mn(C[...,:3])
w=1/(1+np.exp(-(noise(3,11)*2.2+(hB-hA)*1.6)*2.2)); X=A*(1-w[...,None])+B*w[...,None]; h=hA*(1-w)+hB*w; n3=noise(4,23); v=1/(1+np.exp(-((n3-1.25)*2.4+(hC-h)*1.0)*1.7)); X=X*(1-v[...,None])+C*v[...,None]; h=h*(1-v)+hC*v; print('coarse sand on %.0f%%'%(100*v.mean()))
# pebbles: loose patches with soft edges, and single larger stones between them, picked by the scan's own height. Not a closed layer of gravel (too stony), not none either (user, 2026-12-26)
E=flat(np.roll(np.tile(Q,(2,2,1)),(150,1700),(0,1))); hE=hs(E); g=E[...,:3].mean(2,keepdims=True); E[...,:3]=0.8*(g/g.mean(dtype=np.float64))*M+0.2*E[...,:3]*M/mn(E[...,:3]); top=E[...,5]-blur(E[...,5],26); top=top/top.std()
n4=noise(3,57,5); p=1/(1+np.exp(-((n4-PATCH)*2.0+(top-0.2)*0.75)*2.4)); lone=1/(1+np.exp(-(top+0.35*n4-LONE)*5)); p=np.maximum(p,blur(lone,1.2)); X=X*(1-p[...,None])+E*p[...,None]; h=h*(1-p)+(hE+0.25*np.clip(top,0,3))*p; print('pebbles on %.0f%%, in patches %.0f%%'%(100*p.mean(),100*(n4>PATCH).mean()))
dune=noise(3,41,3)*0.5+noise(8,43,3)*0.28; H_=np.clip(0.5+0.17*(h+0.55*dune),0,1)          # trodden hollows and rises, 5 to 40 cm wide, on top of the scan's own relief
sl=lambda ax:(np.roll(dune,-3,ax)-np.roll(dune,3,ax))/(6/1024)*0.011; k=1.5; nx=X[...,3]*k-sl(1); ny=X[...,4]*k+sl(0); L=np.sqrt(nx*nx+ny*ny+1); s=np.minimum(1,.95/np.maximum(np.hypot(nx/L,ny/L),1e-6)); nx,ny=nx/L*s,ny/L*s
cav=np.clip((h-blur(h,10))*0.9,-1,.5); ao=np.clip(X[...,7]*(1+0.30*np.minimum(cav,0))-0.05*np.clip(-dune,0,2),0,1); c=X[...,:3]*(1+0.10*cav+0.045*np.clip(dune,-1.5,1.5))[...,None]      # dust on the rises lighter, hollows darker
want=np.array((.319,.178,.106)); l=lin(np.clip(c,0,1)); l*=want/mn(l); S2=1/0.80; l=np.clip(l*S2,0,1); c=srgb(l); q=lambda a:np.clip(a*255+.5,0,255).astype(np.uint8); r=np.clip(0.93+0.06*(X[...,6]-X[...,6].mean())-0.05*cav*0,0,1)
Image.fromarray(q(np.dstack([c,r]))).save(O+'GZ_TanSandstoneSand_BCR.tif',compression='tiff_adobe_deflate'); Image.fromarray(q(np.dstack([nx*.5+.5,.5-.5*ny,H_,ao]))).save(O+'GZ_TanSandstoneSand_NHO.tif',compression='tiff_adobe_deflate')
a=q(np.dstack([nx*.5+.5,.5-.5*ny,H_,ao])).reshape(-1,4); print('BCR std',q(c).reshape(-1,3).std(0).round(1),'mean lin',lin(q(c)/255.).reshape(-1,3).mean(0).round(3),'NHO mean',a.mean(0).round(),'std',a.std(0).round(1))

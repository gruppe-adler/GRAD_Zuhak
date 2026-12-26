"""Sun-dried mud brick and pale fired brick as layers for the houses, from two CC0 scans of Poly Haven (slumped_mortar_brick, brown_brick_02): BCR (alpha roughness) + NMO (DirectX normal, alpha occlusion), with their metas, into the staging folder.
  python ah_bricks.py [plaster]      (plaster: only the worn plaster and concrete, which need no scans) wants the scans as <staging>/scans/<name>/{Diffuse,nor_dx,Rough,AO,Displacement}.png"""
import os,glob,sys,numpy as np
from PIL import Image,ImageFilter
Image.MAX_IMAGE_PIXELS=None
from ah_write import W, EN, ADDON, gid
import re
S=os.path.join(W,'scans'); LAY='Prefabs/Structures/AfghanHouses/_Layers/'; O=os.path.join(EN,LAY); os.makedirs(O,exist_ok=True)
def ld(n,k,g=False):
    im=Image.open(glob.glob(S+'/%s/%s.*'%(n,k))[0]); a=np.asarray(im,np.float32); a=a/(65535 if im.mode.startswith('I') else 255); a=a[...,:3] if a.ndim==3 else a
    return a[...,0] if g and a.ndim==3 else a
def blur(a,r):                       # wraps round, so the tile stays seamless
    n=a.shape[0]; f=np.fft.fftfreq(n)[:,None]**2+np.fft.rfftfreq(n)[None]**2; K=np.exp(-2*np.pi**2*r*r*f); g=lambda x:np.fft.irfft2(np.fft.rfft2(x)*K,x.shape).astype(np.float32); return np.dstack([g(a[...,i]) for i in range(a.shape[2])]) if a.ndim==3 else g(a)
lin=lambda a:np.where(a<=.04045,a/12.92,((a+.055)/1.055)**2.4); srgb=lambda a:np.where(a<=.0031308,a*12.92,1.055*np.clip(a,0,None)**(1/2.4)-.055)
def save(n,c,r,nx,ny,ao,want):
    l=lin(np.clip(c,0,1)); l=np.clip(l*(np.asarray(want)/l.reshape(-1,3).mean(0,dtype=np.float64)),0,1); c=srgb(l); q=lambda a:np.clip(a*255+.5,0,255).astype(np.uint8)
    Image.fromarray(q(np.dstack([c,r]))).save(O+n+'_BCR.tif',compression='tiff_adobe_deflate'); Image.fromarray(q(np.dstack([nx,ny,np.zeros_like(nx),ao]))).save(O+n+'_NMO.tif',compression='tiff_adobe_deflate')
    a=lin(q(c)/255.).reshape(-1,3); print(n,c.shape,'linear mean',a.mean(0,dtype=np.float64).round(3),'std',q(c).reshape(-1,3).std(0).round(1),'rough %.2f ao %.2f'%(r.mean(),ao.mean()))
if 'plaster' not in sys.argv[1:]:
    want=(0.40,0.285,0.180)
    # mud brick: the scan nearly as it is, stains of the red paint taken out, joints a little darker by the scan's own height
    n='slumped_mortar_brick'; c=ld(n,'Diffuse'); g=c.mean(2,keepdims=True); m=c/np.maximum(g,1e-3); c=g*(m.reshape(-1,3).mean(0)+0.35*(m-m.reshape(-1,3).mean(0))); h=ld(n,'Displacement',1); h=h-blur(h,60); h=np.clip(h/(h.std()*3),-1,1)
    low=blur(c,120); c=c*(0.4+0.6*low.reshape(-1,3).mean(0)/low); c=(c-c.mean((0,1)))*1.35+c.mean((0,1)); c*=(1+0.10*np.clip(h,-1,.4))[...,None]
    N=ld(n,'nor_dx'); save('HouseLayer_MudCourses',c,np.clip(ld(n,'Rough',1)*0+0.93+0.05*(ld(n,'Rough',1)-ld(n,'Rough',1).mean()),0,1),N[...,0],N[...,1],np.clip(ld(n,'AO',1),0,1),want)
    # fired brick: yellow and red bricks brought close to one sandy buff with a rest of difference, joints earthy
    n='brown_brick_02'; c=ld(n,'Diffuse'); g=c.mean(2,keepdims=True); m=c/np.maximum(g,1e-3); lo=blur(m,9); M=m.reshape(-1,3).mean(0); c=g*(M+0.42*(lo-M)+0.6*(m-lo)); lg=blur(g[...,0],22)[...,None]; c=c*(0.45+0.55*lg.mean()/lg)
    h=ld(n,'Displacement',1); j=np.clip((h.mean()-h)/(h.std()*1.2)+.2,0,1)[...,None]; c=c*(1-j)+(c*0.25+g*np.array((1.23,1.0,0.73))*0.58)*j; c=(c-c.mean((0,1)))*0.85+c.mean((0,1))
    N=ld(n,'nor_dx'); save('HouseLayer_FiredBrickPale',c,np.clip(ld(n,'Rough',1),.75,1),N[...,0],N[...,1],np.clip(ld(n,'AO',1),0,1),(0.44,0.30,0.185))
# worn plaster for roofs, plinths and walls: 4 m a repeat, three layings of two quiet scans, no seam and no stain with a shape one could recognise (the scan before had both and showed on every roof)
R=4096; P2='Prefabs/Structures/'; op=lambda p:np.asarray(Image.open(os.path.join(ADDON,p)).convert('RGBA').resize((2048,2048),Image.BOX),np.float32)/255
def heal(X,k=3):                    # single dark chips and scratches show as a repeat: the k strongest spots get quiet surface from elsewhere
    g=X[...,:3].mean(2); d=abs(blur(g,6)-blur(g,60)); yy,xx=np.mgrid[:2048,:2048]; quiet=blur(d,60)
    for _ in range(k):
        y,x=np.unravel_index(d.argmax(),d.shape); q=np.unravel_index(quiet.argmin(),d.shape); dy,dx=(yy-y+1024)%2048-1024,(xx-x+1024)%2048-1024; a=np.clip(1.6-np.hypot(dy,dx)/45,0,1); a=(a*a*(3-2*a))[...,None]; X=X*(1-a)+np.roll(X,(y-q[0],x-q[1]),(0,1))*a; print('  healed',y,x,'%.3f'%d.max()); d=d*(a[...,0]<=0)
    return X.astype(np.float32)
def pair(b): a,m=op(b+'_BCR.tif'),op(b+'_NMO.tif'); l=blur(a[...,:3],70); c=a[...,:3]*(0.25+0.75*l.reshape(-1,3).mean(0,dtype=np.float64).astype(np.float32)/l); return heal(np.dstack([c,a[...,3],m[...,0]*2-1,1-m[...,1]*2,m[...,3]]).astype(np.float32))
def lay(X,s,turn):
    if turn: X=np.rot90(X,1); X=np.dstack([X[...,:4],-X[...,5],X[...,4],X[...,6]])
    return np.roll(np.tile(X,(2,2,1)),s,(0,1))
def field(cells,seed,o=4):
    r=np.random.default_rng(seed); n=R//4; out=np.zeros((n,n),np.float32); f=np.hypot(np.fft.fftfreq(n)[:,None]*n,np.fft.rfftfreq(n)[None]*n)
    for k in range(o): g=np.fft.irfft2(np.fft.rfft2(r.standard_normal((n,n)))*np.exp(-(f/(cells*2**k))**2),(n,n)); out+=0.6**k*(g/g.std()).astype(np.float32)
    big=np.asarray(Image.fromarray(np.pad(out/out.std(),2,mode='wrap')).resize((R+16,R+16),Image.BICUBIC)); return big[8:-8,8:-8]
clay,conc=pair(P2+'AfghanHouses/_Layers/HouseLayer_ClayPlaster'),pair(P2+'Mosque_01/_Layers/MosqueV5Layer_Concrete'); mc=clay[...,:3].reshape(-1,3).mean(0,dtype=np.float64); g=conc[...,:3].mean(2,keepdims=True); conc[...,:3]=(g/g.mean(dtype=np.float64)*mc).astype(np.float32)
A,B,C=lay(clay,(0,0),0),lay(clay,(911,1503),1),lay(conc,(1277,389),1); w=1/(1+np.exp(-field(3,5)*3)); X=A*(1-w[...,None])+B*w[...,None]; v=1/(1+np.exp(-(field(4,9)-0.5)*3)); X=X*(1-0.75*v[...,None])+C*0.75*v[...,None]
tone=1+0.012*np.clip(field(2,13,3),-2,2)+0.03*np.clip(field(9,17,3),-2,2); save('HouseLayer_PlasterWorn',X[...,:3]*tone[...,None],np.clip(X[...,3],.8,1),X[...,4]*.5+.5,.5-.5*X[...,5],np.clip(X[...,6],0,1),(0.399,0.311,0.214))
# worn grey concrete for flat roofs, the same way (the game's bare concrete repeats its scars every 2 m)
A,B,C=lay(conc,(0,0),0),lay(conc,(1277,389),1),lay(conc,(611,1730),0); w=1/(1+np.exp(-field(4,21)*4)); X=A*(1-w[...,None])+B*w[...,None]; v=1/(1+np.exp(-field(4,23)*4)); X=X*(1-v[...,None])+C*v[...,None]; tone=1+0.012*np.clip(field(3,25,3),-2,2)
save('HouseLayer_ConcreteWorn',X[...,:3].mean(2,keepdims=True)*np.array((1.,.99,.97),np.float32)*tone[...,None],np.clip(X[...,3],.8,1),X[...,4]*.5+.5,.5-.5*X[...,5],np.clip(X[...,6],0,1),(0.390,0.385,0.376))
for n in ('HouseLayer_MudCourses','HouseLayer_FiredBrickPale','HouseLayer_PlasterWorn','HouseLayer_ConcreteWorn'):
    for k in ('BCR','NMO'): p=LAY+'%s_%s.edds'%(n,k); t=open(os.path.join(ADDON,LAY,'HouseLayer_ClayPlaster_%s.edds.meta'%k),encoding='utf-8').read(); open(os.path.join(EN,p+'.meta'),'w',encoding='utf-8',newline='\n').write(re.sub(r'Name "[^"]+"','Name "{%s}%s"'%(gid(p),p),t,count=1))

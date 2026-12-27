import re,glob,struct,sys,math,collections,numpy as np
from PIL import Image,ImageDraw,ImageFont
def chunks(d):
    o=12
    while o+8<=len(d):
        s=struct.unpack('>I',d[o+4:o+8])[0]; yield d[o:o+4],d[o+8:o+8+s]; o+=8+s
T='worlds/Terrain/'; mats=[m.decode().split('/')[-1][:-5] for m in re.findall(rb'\{[0-9A-F]{16}\}[^\x00]+',dict(chunks(open(T+'Terrain.terr','rb').read()))[b'MATS'])]
B={}
for p in glob.glob(T+'.Data/*.ttile'):
    d=dict(chunks(open(p,'rb').read())).get(b'LRS2',b''); o=0
    while o+6<=len(d):
        i,n=struct.unpack_from('<IH',d,o); B[i]=struct.unpack_from('<%dH'%n,d,o+6); o+=6+2*n
print('global order',list(enumerate(mats)))
X0,Z0,X1,Z1=1408,640,2048,1152; ppm=4
W=np.zeros((len(mats),(Z1-Z0)*ppm,(X1-X0)*ppm),np.float32)
for tz in range(Z0//128,Z1//128):
    for tx in range(X0//128,X1//128):
        try: r=np.frombuffer(open(T+f'.EditorData/Terrain_{tx+16*tz}_layer.dds','rb').read()[-512*512*4:],np.uint32).reshape(512,512)
        except FileNotFoundError: r=np.zeros((512,512),np.uint32)
        for bz in range(4):
            for bx in range(4):
                L=B.get(tx*4+bx+64*(tz*4+bz),()); v=r[bz*128:bz*128+128,bx*128:bx*128+128]; rest=np.full(v.shape,31.)
                oz,ox=(tz*128-Z0)*4+bz*128,(tx*128-X0)*4+bx*128
                for k,m in enumerate(L[1:]):
                    w=((v>>(5*k))&31).astype(float); rest=rest-w; W[m,oz:oz+128,ox:ox+128]+=w/31
                if L: W[L[0],oz:oz+128,ox:ox+128]+=rest/31
np.save(sys.argv[1]+'/footW.npy',W.astype(np.float16))
c=collections.Counter(len(B.get(x//32+64*(z//32),())) for x in range(X0,X1,32) for z in range(Z0,Z1,32)); print('surfaces per block',sorted(c.items()),'max anywhere',max(map(len,B.values())))
s=W.mean((1,2)); U=[i for i in np.argsort(-s) if s[i]>.004]; print([(mats[i],round(float(s[i])*100,1)) for i in U])
import colorsys; C=np.array([[int(255*c) for c in colorsys.hsv_to_rgb(k*.618%1,.75,.95 if k%2 else .7)] for k in range(len(U))],float)
im=np.einsum('kzx,kc->zxc',W[U],C).clip(0,255).astype(np.uint8)[::-1]; I=Image.fromarray(im).resize((1280,1024)); I=I.convert('RGB'); d=ImageDraw.Draw(I); f=ImageFont.truetype('arialbd.ttf',17); q=lambda x,z:((x-X0)*2,(Z1-z)*2)
g=open(sys.argv[1]+'/near.py').read().split('V=[]')[0]; g=g.replace("C=(","C_=("); exec(g)
for n,x,y,z,l in R:
    if n.startswith('Cliff_') and X0<x<X1 and Z0<z<Z1: a,b=q(x,z); d.ellipse((a-6,b-6,a+6,b+6),outline='white',width=2)
a,b=q(1512.6,1112); d.ellipse((a-8,b-8,a+8,b+8),fill='white')
for e in (92,172): d.line((a,b,a+700*math.sin(math.radians(e)),b-700*math.cos(math.radians(e))),fill='white')
for k,i in enumerate(U): d.rectangle((6,6+k*21,300,26+k*21),fill=(0,0,0)); d.rectangle((8,8+k*21,24,24+k*21),fill=tuple(C[k].astype(int))); d.text((30,6+k*21),mats[i]+' %.1f%%'%(s[i]*100),fill='white',font=f)
I.save(sys.argv[1]+'/pictures/foot_map.png')
# ground in a ring around the red cliff pivots, inside the view
print([r for r in R if 1500<r[1]<1800 and 850<r[3]<1080][:12]); red=set(open(sys.argv[1]+'/red21.txt').read().split()); Z,X=np.mgrid[Z0:Z1:.25,X0:X1:.25]; M=np.zeros(Z.shape,bool); n_=0; bl=set()
for n,x,y,z,l in R:
    if any(n==c or n.startswith(c+'_') for c in red) and 'Sandstone_' not in n+'_'.replace('Weathered','') and 1450<x<1900 and 740<z<1110:
        n_+=1; M|=(X-x)**2+(Z-z)**2<45**2
        for a in range(-1,2):
            for b in range(-1,2): bl.add((int(x//32)+a,int(z//32)+b))
t=[(mats[i],round(float(W[i][M].mean())*100,1)) for i in range(len(mats))]; print(n_,'red cliffs; ground within 45 m of pivots',sorted([v for v in t if v[1]>.5],key=lambda v:-v[1]))
L=[B.get(x+64*z,()) for x,z in bl]; dt=mats.index('CliffDustyTransition'),mats.index('CliffFootDebris'),mats.index('DirtTakistan_Dark'),mats.index('RedClay_01')
print(len(L),'blocks there; full (7):',sum(len(v)==7 for v in L),'full without any reddish surface:',sum(len(v)==7 and not set(v)&set(dt) for v in L),'have',[(mats[k],sum(k in v for v in L)) for k in dt])
m=W[:,M]; top=np.sort(m,0)[-1]; print('hard-edged share (one surface >95%%): %.0f%%'%((top>.95).mean()*100))

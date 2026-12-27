"""satmap v7 from the original photo: valley = the photo, calmer and warmer; outside = the painted surfaces (read correctly this time) with a little relief of the photo"""
import sys,numpy as np,cv2; S=sys.argv[1]; D='C:/QGIS/ArmaTerrainExport/bamiyanhighway/2200/'; cv2.setNumThreads(6)
o=cv2.imread(D+'archive/satmap_20260913_221958.png',cv2.IMREAD_UNCHANGED); alpha=o[...,3:] if o.shape[2]==4 else None; o=o[...,:3]; v4=cv2.imread(sys.argv[2],cv2.IMREAD_COLOR); v6=cv2.imread(D+'satmap_v6_current_paint.png',cv2.IMREAD_COLOR)
sm=lambda a,n=2048:cv2.resize(a,(n,n),interpolation=cv2.INTER_AREA); lab=lambda a:cv2.cvtColor(a.astype(np.float32)/255,cv2.COLOR_BGR2LAB)
W=np.load(S+'/fullW.npy').astype(np.float32)[:,::-1]; mats=open(S+'/mats.txt').read().split('\n'); ix=mats.index
PAL={'DirtTakistan_Dark':(54,14,65),'GZ_GravelDirt_01':(54,14,65),'GZ_HillDirt_01':(55,14,67),'GZ_PackedEarth_01':(53,13,66),'GZ_LooseEarth_01':(54,13,66),'Dirt_02':(55,14,67),'Dirt_01':(54,13,66),'Dirt_03':(53,13,66),'GZ_GreySandstoneDirt_01':(56,11,69),'GZ_TanSandstoneDirt_01':(58,16,67),'GrassTakistan_Light':(58,17,75),'GZ_RockDesert_01':(55,13,66),'GZ_DebrisRock_01':(52,14,65),'CliffDustyTransition':(52,18,54),'CliffFootDebris':(50,20,50),'clay_without_bricks_terrain_01':(50,20,50),'clay_without_bricks_terrain_02':(49,20,50),'default':(55,13,67)}
used=np.zeros((1024,1024),np.float32); P=np.zeros((1024,1024,3),np.float32)
for m,(L,C,h) in PAL.items(): w=W[ix(m)]; used+=w; P+=w[...,None]*np.float32([L,C*np.cos(np.radians(h)),C*np.sin(np.radians(h))])
b=lambda a,s:cv2.GaussianBlur(a,(0,0),s); P=b(P,3)/np.maximum(b(used,3),1e-3)[...,None]; dry=b((used>.6).astype(np.float32),2)
red=b(sum(W[ix(m)] for m in PAL if m.startswith(('Cliff','clay'))),3).clip(0,1)
rec=(np.abs(lab(sm(v4))-lab(sm(o))).sum(2)>8).astype(np.uint8); k=lambda n:cv2.getStructuringElement(cv2.MORPH_ELLIPSE,(n,n)); rec=cv2.morphologyEx(cv2.morphologyEx(rec,cv2.MORPH_CLOSE,k(25)),cv2.MORPH_OPEN,k(61)); out_=b(rec.astype(np.float32),9)*cv2.resize(dry,(2048,2048)); print('outside the valley %.0f%%'%(out_.mean()*100))
q4=lab(sm(o,4096)); C=np.hypot(q4[...,1],q4[...,2]); h=np.degrees(np.arctan2(q4[...,2],q4[...,1]))%360; veg=np.clip((h-105)/20,0,1)*np.clip((262-h)/20,0,1)*np.clip((C-3)/3,0,1)*np.clip((66-q4[...,0])/12,0,1); veg=b(veg.astype(np.float32),1.5); low=b(sm(o,2048).astype(np.float32),14); Ll=lab(low)[...,0]
# the valley is irrigated: fields and meadows are really green there (user's photo). A field counts as ploughed or fallow only if it is clearly light in the photo; decided on a smoothed copy, so whole fields change and not single pixels
v=np.load(S+'/valley.npy').astype(np.uint8); cn,_=cv2.findContours(v,cv2.RETR_EXTERNAL,cv2.CHAIN_APPROX_NONE); cv2.drawContours(v,cn,-1,1,-1); V=b(v.astype(np.float32),6)*(1-out_)*(1-cv2.resize(red,(2048,2048)))
sg=cv2.pyrMeanShiftFiltering(cv2.medianBlur(sm(o),5),9,14); ls=lab(sg); g1=b(sm(veg,2048),2)
soft=np.clip((57-ls[...,0])/7,0,1)*np.clip((ls[...,1]*-1+4.5)/3,0,1); field=(cv2.medianBlur((np.maximum(soft,g1)*255).astype(np.uint8),7)/255).astype(np.float32)*V; crop=field*np.clip((ls[...,0]-27)/8,0,1)
inside=V>.5; print('valley green now %.0f%%, photo %.0f%%'%((field[inside]>.5).mean()*100,(g1[inside]>.5).mean()*100))
def up(m,y0,y1): return cv2.remap(m,*np.meshgrid(((np.arange(8192)+.5)*m.shape[1]/8192-.5).astype(np.float32),((np.arange(y0,y1)+.5)*m.shape[0]/8192-.5).astype(np.float32)),cv2.INTER_LINEAR,borderMode=cv2.BORDER_REPLICATE)
R=np.empty_like(o)
for y in range(0,8192,1024):
    q=lab(o[y:y+1024]); L=q[...,0]; C=np.hypot(q[...,1],q[...,2]); g,r,w,ll,f,cr=[up(m,y,y+1024) for m in(veg,red,out_,Ll,field,crop)]; g=np.maximum(g,f); p=up(P,y,y+1024)
    road=np.clip((q[...,2]*-1-1)/3,0,1)*(L>45)*(1-f)                                              # bluish grey: asphalt, stays grey
    Lb=np.where(L>30,61+.78*(L-68),L+1.4)*(1-.0*r); lift=np.clip((38-Lb)/38,0,1)*14*r; Lb=Lb+lift; hb=np.radians(68-18*r); Cb=np.clip(C,10,16)*(1-r)+18*r; ab=np.stack([Lb,Cb*np.cos(hb),Cb*np.sin(hb)],-1); gy=np.stack([Lb,q[...,1]*.4,q[...,2]*.4],-1); ab=ab*(1-(road*(1-r))[...,None])+gy*(road*(1-r))[...,None]
    hv=np.radians(124-6*cr); Lg=np.where(cr>0,L+cr*(42+.45*(L-40)-L)*.8+(1-cr)*4,L+4); Cv=(13+15*cr)*np.clip(Lg/30,.35,1); ag=np.stack([Lg,Cv*np.cos(hv),Cv*np.sin(hv)],-1); t=ab*(1-g[...,None])+ag*g[...,None]
    d=np.clip(.38*(L-ll),-6,5); po=p.copy(); po[...,0]+=d; t=t*(1-w[...,None])+po*w[...,None]
    R[y:y+1024]=(cv2.cvtColor(t.astype(np.float32),cv2.COLOR_LAB2BGR).clip(0,1)*255+.5).astype(np.uint8)
cv2.imwrite(D+'satmap_v7_lighter.png',R if alpha is None else np.dstack([R,alpha]),[cv2.IMWRITE_PNG_COMPRESSION,2])
A={'Whole map':(0,0,2048,2048),'East town':(1380,980,2048,1400),'Red cliff':(1400,760,2020,1150),'West city':(0,600,760,1078)}; rows=[]
for n,(x0,z0,x1,z1) in A.items():
    ims=[]
    for l,a in(('NOW v6',v6),('NEW v7',R)): c=cv2.resize(a[8192-z1*4:8192-z0*4,x0*4:x1*4],(1000,int(1000*(z1-z0)/(x1-x0))),interpolation=cv2.INTER_AREA); cv2.rectangle(c,(0,0),(300,34),(0,0,0),-1); cv2.putText(c,n+' '+l,(8,24),cv2.FONT_HERSHEY_SIMPLEX,.7,(255,255,255),2); ims+=[c,np.full((c.shape[0],8,3),20,np.uint8)]
    w=np.hstack(ims[:3])
    if n=='Whole map': cv2.imwrite(S+'/pictures/satmap_whole.jpg',w,[1,90])
    else: rows+=[w,np.full((8,w.shape[1],3),20,np.uint8)]
cv2.imwrite(S+'/pictures/satmap_areas.jpg',np.vstack(rows),[1,90])

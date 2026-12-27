import numpy as np,cv2
D='C:/QGIS/ArmaTerrainExport/bamiyanhighway/2200/'; o=cv2.imread(D+'archive/satmap_20260913_221958.png',cv2.IMREAD_REDUCED_COLOR_4)   # 1 px = 1 m
q=cv2.cvtColor(o.astype(np.float32)/255,cv2.COLOR_BGR2LAB); C=np.hypot(q[...,1],q[...,2]); h=np.degrees(np.arctan2(q[...,2],q[...,1]))%360
green=((h>110)&(h<255)&(C>4)&(q[...,0]<62)).astype(np.float32); dens=cv2.GaussianBlur(green,(0,0),22); 
v=(dens>.3).astype(np.uint8); k=cv2.getStructuringElement(cv2.MORPH_ELLIPSE,(61,61)); v=cv2.morphologyEx(cv2.morphologyEx(v,cv2.MORPH_CLOSE,k),cv2.MORPH_OPEN,k)
n,l,s,_=cv2.connectedComponentsWithStats(v); v=np.isin(l,[i for i in range(1,n) if s[i,4]>60000]); np.save('valley.npy',v); print('valley share of map %.1f%%'%(v.mean()*100),'green in valley %.0f%%'%(green[v].mean()*100))
W=np.load('fullW.npy').astype(np.float32)[:,::-1]; m=open('mats.txt').read().split('\n'); v2=cv2.resize(v.astype(np.float32),(1024,1024),interpolation=cv2.INTER_AREA); g2=cv2.resize(green,(1024,1024),interpolation=cv2.INTER_AREA)
print('surface            share of valley | share of its paint lying in valley | green in photo there')
for i in np.argsort([-(W[i]*v2).sum() for i in range(len(W))])[:18]: a=(W[i]*v2).sum(); print('%-32s %5.1f%% | %4.0f%% | %3.0f%%'%(m[i],a/v2.sum()*100,a/max(W[i].sum(),1e-6)*100,(W[i]*v2*g2).sum()/max(a,1e-6)*100))
lab=q[v&(green>0)]; print('green Lab median',np.median(lab,0)); b=q[v&(green==0)]; print('other Lab median',np.median(b,0))
i=m.index('GrassTakistan_Light'); c=o.copy(); lay=cv2.resize(W[i],(2048,2048)); c[lay>.3]=(c[lay>.3]*.3+np.array([255,0,255])*.7); d2=cv2.resize(sum(W[m.index(x)] for x in('Dirt_02','DirtTakistan_Dark','default','Dirt_01','Dirt_03')),(2048,2048)); e=(d2>.5)&v; c[e]=c[e]*.4+np.array([0,140,255])*.6
ed=cv2.morphologyEx(v.astype(np.uint8),cv2.MORPH_GRADIENT,np.ones((5,5),np.uint8))>0; c[ed]=(255,255,0); cv2.imwrite('pictures/valley.jpg',cv2.resize(c,(1400,1400),interpolation=cv2.INTER_AREA))

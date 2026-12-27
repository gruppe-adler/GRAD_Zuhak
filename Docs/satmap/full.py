# whole map at 1 m: strongest surface, plus the share per surface in 2 m cells
import sys,numpy as np
S=sys.argv[1]; s=open(S+'/foot.py').read().split("W=np.zeros")[0].replace("print('global","0 and print('global"); exec(s)
n=len(mats); W=np.zeros((n,1024,1024),np.float16)
for tz in range(16):
    for tx in range(16):
        try: r=np.frombuffer(open(T+f'.EditorData/Terrain_{tx+16*tz}_layer.dds','rb').read()[-512*512*4:],np.uint32).reshape(512,512)[2::8,2::8]
        except FileNotFoundError: r=np.zeros((64,64),np.uint32)
        for bz in range(4):
            for bx in range(4):
                L=B.get(tx*4+bx+64*(tz*4+bz),()); v=r[bz*16:bz*16+16,bx*16:bx*16+16]; q=(slice(tz*64+bz*16,tz*64+bz*16+16),slice(tx*64+bx*16,tx*64+bx*16+16)); rest=np.full(v.shape,31.)
                for k,m in enumerate(L[1:]): w=((v>>(5*k))&31).astype(float); rest-=w; W[(m,)+q]+=w/31
                if L: W[(L[0],)+q]+=rest/31
np.save(S+'/fullW.npy',W); open(S+'/mats.txt','w').write('\n'.join(mats)); print(W.sum(0).min(),W.sum(0).max())
A={'east town':(1500,1100,2000,1320),'red cliff':(1420,800,1860,1100),'west city':(0,640,820,1000)}
sh=lambda x0,z0,x1,z1:W[:,z0//2:z1//2,x0//2:x1//2].astype(float).mean((1,2))*100
C=[sh(*a) for a in A.values()]+[sh(0,0,2048,2048)]
print('%-32s'%'surface',*['%10s'%k for k in A],'       map')
for i in np.argsort(-C[3]): print('%-32s'%mats[i],*['%10.1f'%c[i] for c in C])

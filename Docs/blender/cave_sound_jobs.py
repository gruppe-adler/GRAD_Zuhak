"""which piece gets which sound room: size of the box from the model, echo size from the table"""
import re,glob,os,struct,json
A='C:/Users/nomisum/Documents/my games/ArmaReforgerWorkbench/addons/Shashpul/'; os.chdir(A)
def h(p):
    b=open(p,'rb').read(); i=b.find(b'HEAD'); return struct.unpack('<7f',b[i+8:i+36])[1:]
J={}; use={}; skip=[]
for d in ('Caves','Rooms','Pieces','Karez','Entries'):
    for p in sorted(glob.glob(f'Prefabs/Tunnels/{d}/**/*.et',recursive=True)):
        s=open(p,encoding='utf8').read(); p=p.replace('\\','/'); n=os.path.basename(p)[:-3]
        if not s.startswith('Building'): continue
        # what stands open to the sky or reaches out of the ground keeps the sound of the open air
        if d=='Entries' or 'Entry_' in n or 'ShaftCollar' in n or n.startswith('K_Outlet') or n=='K_Shaft' or 'ShaftSeg' in n: skip.append(n); continue
        o=re.search(r'\n  MeshObject "\{\w+\}" \{\n   Object "\{\w+\}([^"]+)"',s).group(1); b=h(o); real=(b[3]-b[0])*(b[4]-b[1])*(b[5]-b[2])
        if d=='Caves': v=max(2500,min(18000,real*1.6)) if '/Shells/' in p else 2500
        elif d=='Rooms': v=max(1500,real*5)
        elif d=='Karez': v=1200
        else: v={'Standing':1200,'Crouch':900,'Prone':600,'Transitions':900,'Adapters':2000}[p.split('/')[3]]
        k=tuple(round(x*2)/2 for x in b)      # pieces of the same size share a box, 0.5 m grid
        k=tuple([k[0],k[1],k[2],k[3],k[4],k[5]]); v=round(v/100)*100; nm='SND_%s'%os.path.basename(o)[:-4].replace('TT_','').replace('Cave_Shell_','CS_').replace('Cave_Link_','CL_').replace('Cave_','C').replace('Adapter_Mouth_','AM_').replace('Room_','R_')
        key=(k,v)
        if key not in J: J[key]=nm
        use[p]=J[key]
jobs=[]
for (k,v),nm in J.items():
    # a full box from the ceiling of the piece straight down into the rock; the depth makes the room size, the opening is at the very bottom
    x0,y0,z0,x1,y1,z1=k; e=.1; w=(x1-x0+2*e)*(z1-z0+2*e); top=y1; h=min(60,max(v/w,top-y0+4)); zb=top-h; m=(z0+z1)/2
    jobs.append({'name':nm,'inner':[round(q,3) for q in (x0-e,z0-e,zb,x1+e,z1+e,top)],'wall':.1,'portals':[['x',1,round(m-.6,3),round(m+.6,3),round(zb+.2,3),round(zb+1.6,3)]],
        'mesh':[round(q,3) for q in (x0,z0,y0,x1,z1,y1)],'size':v})
S='C:/Users/nomisum/Documents/shashpul_scratch/caveaudio/all/'
json.dump(jobs,open(S+'jobs.json','w')); json.dump(use,open(S+'use.json','w'),indent=0)
print(len(use),'prefabs,',len(jobs),'sound rooms; left out:',skip); import collections; print(sorted(collections.Counter(j['size'] for j in jobs).items()))

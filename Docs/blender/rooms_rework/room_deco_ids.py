"""Reads the prefab IDs and model sizes for room_deco_data.py's assets (addon files and the game's archives) into room_deco_assets.json,
with the walking lines from rw_recipes.py. Only needed after adding an asset or changing a walking line; run in the addon folder:
  python Docs/blender/rooms_rework/room_deco_ids.py   then   python Docs/blender/rooms_rework/room_deco.py"""
import struct,zlib,glob,re,sys,pickle,os,tempfile
D='C:/SteamLibrary/steamapps/common/Arma Reforger/addons/data/';SP=tempfile.gettempdir()
def index():
    c=SP+'/pak.idx'
    if os.path.exists(c):return pickle.load(open(c,'rb'))
    X={}
    for p in sorted(glob.glob(D+'data*.pak')):
        f=open(p,'rb');f.read(12);
        while True:
            h=f.read(8)
            if len(h)<8:break
            t,n=h[:4],struct.unpack('>I',h[4:])[0]
            if t!=b'FILE':f.seek(n+(0),1);continue
            b=f.read(n);i=0
            def rd(i,pre):
                k,l=b[i],b[i+1];nm=b[i+2:i+2+l].decode('utf-8','replace');i+=2+l
                if k==0:
                    c=struct.unpack_from('<I',b,i)[0];i+=4;q=pre+nm+'/' if nm else pre
                    for _ in range(c):i=rd(i,q)
                    return i
                o,ps,s=struct.unpack_from('<III',b,i);X[pre+nm]=(p,o,ps,s);return i+24
            rd(0,'')
    pickle.dump(X,open(c,'wb'));return X
def get(X,n):
    p,o,ps,s=X[n];f=open(p,'rb');f.seek(o);d=f.read(ps);return zlib.decompress(d) if ps!=s else d

X=index()
def text(ref):
    p=ref.split('}')[-1]
    if p in X:return get(X,p).decode('utf-8','replace')
    if os.path.exists(p):return open(p,encoding='utf-8',errors='replace').read()
    return ''
def model(ref,d=0):
    t=text(ref);m=re.search(r'^\s+Object "([^"]+\.xob)"',t,re.M)
    if m:return m.group(1)
    m=re.match(r'\s*\w+\s*:\s*"([^"]+)"',t)
    return model(m.group(1),d+1) if m and d<8 else None
def raw(p):
    p=p.split('}')[-1]
    return open(p,'rb').read() if os.path.exists(p) else get(X,p) if p in X else None
import json
sys.path.insert(0,'Docs/blender/rooms_rework')
import room_deco_data as D
out='Docs/blender/rooms_rework/room_deco_assets.json'
b=open('C:/SteamLibrary/steamapps/common/Arma Reforger/addons/data/resourceDatabase.rdb','rb').read()
R={}
for k,(p,s) in D.ASSETS.items():
    n=p+'.et'
    if os.path.exists(n+'.meta'):g=re.search(r'\{[0-9A-F]{16}\}',open(n+'.meta',encoding='utf-8').read()).group(0)
    else:
        i=b.find(n.encode()+b'\0');assert i>0,n
        i+=len(n)+7;g='{%s}'%b[i:i+8][::-1].hex().upper()
    v=[round(x,3) for x in struct.unpack_from('<6f',raw(model(n)),24)]
    R[k]=dict(prefab=g+n,scale=s,lo=v[:3],hi=v[3:])
paths={};src=open('Docs/blender/rooms_rework/rw_recipes.py',encoding='utf-8').read().split('def ')
pre=dict(TT_Room='rm',TT_Room_Aid='aid',TT_Room_Ambush='amb',TT_Room_Armory='arm',TT_Room_Kitchen='k',TT_Room_Guardpost='gp')
heads={'TT_Room_'+m:m for m in 'Barracks Cache Cells Commander Crossroads Prayer Shura Sleeping'.split()}
full=open('Docs/blender/rooms_rework/rw_recipes.py',encoding='utf-8').read()
def grab(t):
    r=[]
    for m in re.finditer(r'path_d\(p, (\[.*?\])\)',t):
        q=eval(m.group(1))
        if q not in r:r.append(q)
    return r
for r in D.ROOMS:
    if r in pre:t=next(x for x in src if x.startswith(pre[r]+'_warp'))
    else:
        i=full.index('# '+r+':');t=full[i:];t=t[:t.index('\ndef ',t.index('\ndef ')+5)]
    paths[r]=grab(t);assert paths[r],r
old=json.load(open(out)) if os.path.exists(out) else {}
json.dump(dict(assets=R,paths=paths,niches=old.get('niches',{}),doors=old.get('doors',{})),open(out,'w'),indent=1)
print(len(R),{k:len(v) for k,v in paths.items()},R['SackPile'],R['LampGreen']['prefab'],R['Bench']['prefab'])

import json,os,sys,urllib.request
from concurrent.futures import ThreadPoolExecutor
R=sys.argv[1]
H={"User-Agent":"asset-fetch/1.0"}
def get(u): return urllib.request.urlopen(urllib.request.Request(u,headers=H),timeout=60).read()
def one(a):
    k,n,res=a
    try:
        f=json.loads(get("https://api.polyhaven.com/files/"+n)); d=os.path.join(R,n); os.makedirs(d,exist_ok=True); out=[]
        if k=="m":
            g=f["gltf"][res]["gltf"]; out=[(n+".gltf",g["url"])]+[(p,v["url"]) for p,v in g["include"].items()]
        else:
            for m in f:
                if m in("Diffuse","nor_gl","Rough","AO","Displacement","Metal"):
                    out.append((m+".jpg",f[m][res]["jpg"]["url"]))
        for p,u in out:
            t=os.path.join(d,p)
            if not os.path.abspath(t).startswith(os.path.abspath(d)): continue
            if os.path.exists(t):continue
            os.makedirs(os.path.dirname(t),exist_ok=True); open(t,"wb").write(get(u))
        return n,len(out)
    except Exception as e: return n,repr(e)
M="food_pomegranate_01 wooden_bowl_01 wooden_bowl_02 tea_set_01 brass_pan_01".split()
T="macro_flour flour rough_linen gingham_check metal_plate_02 rusty_metal_02 rusty_metal_04 brown_mud_dry burned_ground_01 clay_plaster mud_cracked_dry_03 leather_white brown_leather wood_table_worn rough_wood oak_veneer_01".split()
with ThreadPoolExecutor(8) as p:
    for r in p.map(one,[("m",m,"2k") for m in M]+[("t",t,"2k") for t in T]): print(r)

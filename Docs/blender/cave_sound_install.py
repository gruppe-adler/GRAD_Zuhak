"""python all/install.py <addon folder> : adds the sound room as a child to every prefab of all/use.json (source: the addon's own prefabs)"""
import json,re,sys,os,hashlib
T=sys.argv[1].rstrip('/')+'/'; A='C:/Users/nomisum/Documents/my games/ArmaReforgerWorkbench/addons/Shashpul/'; use=json.load(open('all/use.json')); done=0
for p,n in use.items():
    t=open(A+p,encoding='utf8',newline='').read(); assert '\r' not in t,p
    if 'Assets/Tunnels/Sound/' in t: print('has one already',p); continue
    g=re.search(r'Name "([^"]+)"',open(f'build/Shashpul/Assets/Tunnels/Sound/{n}.xob.meta').read()).group(1); i='6B34'+hashlib.sha1(('sndroom'+p).encode()).hexdigest()[:12].upper()
    c='  Building {\n   ID "%s"\n   components {\n    MeshObject "{0F582BBB6A98577F}" {\n     Object "%s"\n    }\n    WorldSubsceneComponent "{615AB127D70A45EE}" {\n    }\n   }\n  }\n'%(i,g)
    s=t.rstrip('\n')
    if re.search(r'\n \{\n',s): assert s.endswith('\n }\n}'),p; s=s[:-len(' }\n}')]+c+' }\n}\n'
    else: assert s.endswith('\n}'),p; s=s[:-1]+' {\n'+c+' }\n}\n'
    d=0
    for l in s.split('\n'): d+=l.count('{')-l.count('}')
    q=re.sub(r'\{[0-9A-F]{16}\}','',s); assert q.count('{')==q.count('}'),p
    open(T+p,'w',encoding='utf8',newline='').write(s); done+=1
print(done,'prefabs written to',T)

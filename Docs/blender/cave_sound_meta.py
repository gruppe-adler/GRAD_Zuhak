import sys,json,os,hashlib,re
jobs,adir,path=sys.argv[1:4]   # adir = addon folder, path = folder in the addon
src=open('C:/Users/nomisum/Documents/my games/ArmaReforgerWorkbench/addons/Shashpul/Prefabs/Structures/ClayCompounds/ClayCompound_01.xob.meta').read()
g=lambda s: hashlib.sha1(('gzsnd'+s).encode()).hexdigest()[:16].upper()
tail=src[src.index('   Common TXOCommonClass'):]
def guid(n): return '6B33'+g(path+'/'+n)[4:]
for j in json.load(open(jobs)):
    n=j['name']; A=[('TT_Ground','{21C9EDC5B7985B58}Assets/Tunnels/TT/Data/TT_Ground.emat'),('dummyvolume_D3975B51F51E6BD5','{D3975B51F51E6BD5}Common/Materials/dummyvolume.emat')]
    if j.get('portals'): A.append(('PRT_ClayCompound_Door','{123E84DEFAB5D0C8}Prefabs/Structures/ClayCompounds/Data/PRT_ClayCompound_Door.emat'))
    t='MetaFileClass {\n Name "{%s}%s/%s.xob"\n Configurations {\n  FBXResourceClass PC {\n   ExportSceneHierarchy 1\n   MaterialAssigns {\n'%(guid(n),path,n)
    for i,(a,b) in enumerate(A): t+='    MaterialAssignClass "{%s}" {\n     SourceMaterial "%s"\n     AssignedMaterial "%s"\n    }\n'%(g(n+a),a,b)
    t+='   }\n'+re.sub(r'(TXOCommonClass ")\{\w+\}',lambda m,c=iter(range(99)): m.group(1)+'{%s}'%g(n+'c%d'%next(c)),tail)
    open(f'{adir}/{path}/{n}.xob.meta','w',newline='\n').write(t)
print('metas ok')

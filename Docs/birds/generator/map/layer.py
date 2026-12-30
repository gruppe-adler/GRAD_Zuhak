import os
import re
A=os.environ['GZ_ADDON']+'/'
H={}
for l in open('map/heights.txt'):
    a=l.split()
    if len(a)==3: H[a[0],a[1]]=float(a[2])
n={}; o=''
for l in open('map/places.txt'):
    if l[0]=='#': continue
    k,x,z,_=l.split(None,3); n[k]=n.get(k,0)+1; e=f'Prefabs/Animals/Birds/GZ_BirdFlock_{k}.et'
    g=re.search(r'Name "(\{\w+\})',open(A+e+'.meta').read()).group(1)
    o+='GZ_BirdFlock Birds_%s_%02d : "%s%s" {\n coords %s %s %s\n}\n'%(k,n[k],g,e,x,round(H[x,z],3),z)
open(A+'worlds/gradzuhak_Layers/birds.layer','w',newline='\n').write(o)
p=A+'worlds/gm_gradzuhak_Layers/default.layer'; s=open(p,newline='',encoding='utf8').read(); nl='\r\n' if '\r\n' in s else '\n'
a='SCR_AIWorld SCR_AIWorld : "{E0A05C76552E7F58}Prefabs/AI/SCR_AIWorld.et" {'+nl; assert s.count(a)==1
if 'AIBirdManagerComponent' not in s:
    s=s.replace(a,a+nl.join([' components {','  AIBirdManagerComponent "{5CC2D99CC5111D80}" {','   MaxActiveAnimals 0','  }',' }',''])); open(p,'w',newline='',encoding='utf8').write(s)
print(sum(n.values()),n); print(sorted(H.values())[:4],sorted(H.values())[-4:])

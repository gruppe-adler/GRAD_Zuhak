"""Takes the tunnel kit's joint (flange, collar, last 0.30 m of the doorway tube) out of an installed one-door room and saves it in
socket coordinates (t outwards, l sideways, z above the floor), so every cellar opening is the kit's own to the vertex.
  blender --factory-startup -b --python-exit-code 1 --python ch_kit.py -- <out.npz>"""
import os, sys, re
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__))
src = open(os.path.join(HERE, '..', 'rooms_rework', 'rq_build.py'), encoding='utf-8').read()
src = src[:src.index('# what must stay put on the walls')]
os.environ['RQ_ROOM'] = sys.argv[sys.argv.index('--') + 2] if len(sys.argv) > sys.argv.index('--') + 2 else 'TT_Room_Armory'
os.environ['RQ_OUT'] = os.path.join(os.path.dirname(sys.argv[sys.argv.index('--') + 1]), 'kit_tmp')
g = dict(__file__=os.path.join(HERE, '..', 'rooms_rework', 'rq_build.py'), __name__='kit')
exec(compile(src, 'rq_build', 'exec'), g)
sp, u = g['SOCK'][0]
lat = np.array([-u[1], u[0], 0])
R = np.stack([u, lat, [0, 0, 1]])
co = (g['K_CO'] - np.array([sp[0], sp[1], 0])) @ R.T
near = np.zeros(len(co), bool); near[(np.abs(co[:, 0]) < 0.8) & (np.abs(co[:, 1]) < 2.2)] = True
fk = near[g['K_F']].all(1)
used = np.unique(g['K_F'][fk]); rm = -np.ones(len(co), int); rm[used] = np.arange(len(used))
np.savez(sys.argv[sys.argv.index('--') + 1], co=co[used], F=rm[g['K_F'][fk]], uv=g['K_UV'][fk], mat=g['K_MAT'][fk], n=g['K_N'][fk] @ R.T, ring=rm[np.array(g['RINGS'][0])],
         names=np.array(g['MATN']), sock_h=sp[2])
print('KIT', len(used), 'verts', fk.sum(), 'faces of', len(fk), 'socket height', sp[2], 'sockets', len(g['SOCK']), g['MATN'], 't', co[used][:, 0].min(), co[used][:, 0].max(), 'floor', co[used][:, 2].min())
print('SOCKET MATRIX', g['EMP'])

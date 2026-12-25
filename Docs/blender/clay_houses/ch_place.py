"""Where the latrine leans on each compound: python ch_place.py -> latrine.json {house: [x, y, yaw]} (yaw as in the engine: the way its steps look).
Side wall against an outer wall; steps and emptying port stay free; clear of doors, windows, pole ends and outside stairs; as far from the kitchen as it gets."""
import json, math, os, sys
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); sys.dont_write_bytecode = True; sys.path.insert(0, HERE)
from ch_layout import *
ST = os.path.join(os.path.expanduser('~'), 'Documents', 'Shashpul_clay_houses', 'build'); PORCH = {('04', 3)}; KIT = {'03': 'tower'}; OUT = {}
for ID, H in HOUSES.items():
    B = [b[:4] for b in H['bodies']] + [w[:4] for w in H.get('walls', [])] + [w[:4] for w in H.get('kerb', [])] + [H['landing'][:4]] + [q[:4] for q in H['steps']]
    for s in H['stairs']:
        a = s['start']; e = [a[k] + s['dir'][k] * s['n'] * s['run'] for k in (0, 1)]; w = s['w'] / 2; B.append((min(a[0], e[0]) - w * abs(s['dir'][1]), max(a[0], e[0]) + w * abs(s['dir'][1]), min(a[1], e[1]) - w * abs(s['dir'][0]), max(a[1], e[1]) + w * abs(s['dir'][0])))
    ends = [e[:2] for e in json.load(open(os.path.join(ST, 'ClayCompound_' + ID, 'report.json')))['open_ends'] if 0 < e[2] < 2.36]; k = H['rooms'][KIT.get(ID, 'kitchen')]; kc = np.array([(k[0] + k[1]) / 2, (k[2] + k[3]) / 2]); C = np.array([np.mean([(b[0] + b[1]) / 2 for b in H['bodies']]), np.mean([(b[2] + b[3]) / 2 for b in H['bodies']])]); best = None
    hit = lambda r, q, m=0.0: r[0] < q[1] + m and r[1] > q[0] - m and r[2] < q[3] + m and r[3] > q[2] - m
    for n_, b in enumerate(H['bodies']):
        if (ID, n_) in PORCH: continue                           # open front, nobody builds a latrine there
        for ax, face, sg in ((0, b[0], -1), (0, b[1], 1), (1, b[2], -1), (1, b[3], 1)):
            o = 1 - ax
            for u in np.arange(b[2 * o] + 1.0, b[2 * o + 1] - 0.9, 0.1):
                for look in (1, -1):                             # the steps look along the wall
                    c = np.zeros(2); c[ax] = face + sg * 0.90; c[o] = u; f = np.zeros(2); f[o] = look
                    def box(y0, y1, x=0.93): lo_, hi_ = np.zeros(2), np.zeros(2); lo_[ax], hi_[ax] = c[ax] - x, c[ax] + x; e_ = sorted((u + look * y0, u + look * y1)); lo_[o], hi_[o] = e_; return (lo_[0], hi_[0], lo_[1], hi_[1])
                    core, whole = box(-0.95, 0.95), box(-2.0, 3.3, 0.80)
                    if any(hit(core, q, -0.12) or hit(whole, q, -0.12) for q in B): continue
                    if any(core[0] - .15 < e[0] < core[1] + .15 and core[2] - .15 < e[1] < core[3] + .15 for e in ends) or any(core[0] - .9 < q[0] < core[1] + .9 and core[2] - .9 < q[1] < core[3] + .9 for q in H['openings'] if q[5] > -1): continue
                    cover = min(u + 0.95, b[2 * o + 1]) - max(u - 0.95, b[2 * o]); sc = np.linalg.norm(c - kc) + 0.8 * (c - C)[ax] * sg / 4 - 0.6 * (f @ (c - C) > 0) + 2 * cover      # the port looks away from the yard's middle
                    if best is None or sc > best[0]: best = (sc, c, f)
    _, c, f = best; OUT[ID] = [round(float(c[0]), 3), round(float(c[1]), 3), round(math.degrees(math.atan2(f[0], f[1])) % 360, 1)]; print(ID, OUT[ID], 'to the kitchen %.1f m' % np.linalg.norm(c - kc))
json.dump(OUT, open(os.path.join(HERE, 'latrine.json'), 'w'))

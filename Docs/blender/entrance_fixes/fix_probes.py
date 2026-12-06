"""The breakthroughs and the mine adapter carry their own probe: give it the darker bottom colour the tunnel probes have
(TT_TunnelProbe*.et). The surface entries and TT_Earth_Entrance.emat stay as they are: daylight falls into them.
    python fix_probes.py        -> staging/Prefabs/Tunnels/TT"""
import os, re, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from lib import *

for name in ('TT_Brk_Breakthrough', 'TT_Brk_Cutting', 'TT_Brk_Hole', 'TT_Adapter_Mine'):
    rel = 'Prefabs/Tunnels/TT/%s.et' % name
    text = open(src(rel), 'rb').read().decode('utf-8')
    if 'BottomColorEV' not in text:
        text, n = re.subn(r'^( +)VisiblePercentWhite 55(\r?\n)',
                          lambda m: '%sVisiblePercentWhite 55%s%sBottomColorEV -20%s%sBottomColor 0 0 0 1%s' % (m.group(1), m.group(2), m.group(1), m.group(2), m.group(1), m.group(2)),
                          text, flags=re.M)
        assert n == 1, (name, n)
    with open(stage(rel), 'wb') as f:
        f.write(text.encode('utf-8'))
    print('PROBE', name)

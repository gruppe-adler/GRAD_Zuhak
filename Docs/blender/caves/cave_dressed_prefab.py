"""Writes Prefabs/Tunnels/Caves/Shells/Cave_Shell_Hall_Lake_Dressed.et (+ .meta): a copy of TT_Cave_Shell_Hall_Lake.et with one island child per roof slot.
  python -I cave_dressed_prefab.py <placements.json> [--dry]
placements.json: list of {slot, island ('I1'|'I2'|'I3'), yaw_blender (deg, CCW seen from above in Blender), lift (m), at [x, y, z] (Blender, roof at the slot centre)}.
Child coords are Blender x, z, y (as in cave_island_install.py). The Enfusion yaw is the negative of the Blender yaw: the x,z,y mapping reverses the handedness
and Enfusion yaw turns +Z toward +X. Refuses to overwrite. GUIDs derive from names."""
import hashlib, json, os, re, sys
HERE = os.path.dirname(os.path.abspath(__file__))
ADDON = os.path.abspath(os.path.join(HERE, '..', '..', '..'))
PREF = os.path.join(ADDON, 'Prefabs', 'Tunnels', 'TT')
pl = json.load(open(sys.argv[1]))
dry = '--dry' in sys.argv
NAME = 'TT_Cave_Shell_Hall_Lake_Dressed'
ET = {'I1': '{E8670E2FE4C0ED40}Prefabs/Tunnels/Caves/Islands/Island_I1.et', 'I2': '{4F2DBBE3438A616D}Prefabs/Tunnels/Caves/Islands/Island_I2.et',
      'I3': '{BFF03FDC4AB13A35}Prefabs/Tunnels/Caves/Islands/Island_I3.et'}


def guid(k):
    return hashlib.md5(('SP_DRESSED_' + k).encode()).hexdigest()[:16].upper()


src = open(os.path.join(PREF, 'TT_Cave_Shell_Hall_Lake.et'), encoding='utf-8').read()
src = src.replace('ID "EFB5277C64D4BC93"', 'ID "%s"' % guid('root'), 1)
kids = []
for p in pl:
    x, y, z = p['at']
    yaw = -p['yaw_blender']
    yaw = (yaw + 180.0) % 360.0 - 180.0
    kids.append('  GenericEntity : "%s" {\n   ID "%s"\n   components {\n    Hierarchy "{%s}" {\n    }\n   }\n   coords %.3f %.3f %.3f\n   angleY %.1f\n  }'
                % (ET[p['island']], guid('isl.' + p['slot']), guid('hier.' + p['slot']), x, z + p['lift'], y, yaw))
assert src.rstrip().endswith(' }\n}'), 'unexpected prefab tail'
body = src.rstrip()[:-len('\n }\n}')] + '\n' + '\n'.join(kids) + '\n }\n}\n'
meta = re.sub(r' Name "[^"]*"', ' Name "{%s}Prefabs/Tunnels/TT/%s.et"' % (guid('et'), NAME), open(os.path.join(PREF, 'TT_Cave_Shell_Hall_Lake.et.meta'), encoding='utf-8').read(), count=1)
for fn, txt in ((NAME + '.et', body), (NAME + '.et.meta', meta)):
    path = os.path.join(PREF, fn)
    if fn.endswith('.meta') and os.path.exists(path):
        print('keep existing', fn)
        continue
    print('write', os.path.relpath(path, ADDON))
    if os.path.exists(path):
        sys.exit('exists already: ' + path)
    if not dry:
        with open(path, 'w', encoding='utf-8', newline='\n') as f:
            f.write(txt)

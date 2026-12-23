"""Engine test 1: turns the layout's placements_rooms_links.json (Blender frame: translation + yaw about z per model) into placements.json for cave_et1_install.py (prefab children).
  python -I cave_et1_placements.py <layout out dir> <staging folder>
Children are listed room by room; the first room (A) sits at the prefab origin, so the prefab pivot = the Bubble A model origin. Blender (x, y, z) -> Enfusion coords (x, z, y); angleY = -yaw is applied by the installer."""
import json, os, sys
lay, stg = sys.argv[1], sys.argv[2]
pl = json.load(open(os.path.join(lay, 'placements_rooms_links.json')))
kids = []
for r in pl['rooms']:
    kids.append(dict(kind='room', name='room_' + r['room'], model=r['model'], x=r['x'], y=r['y'], z=r['z'], yaw=r['yaw']))
for l in pl['links']:
    kids.append(dict(kind='link', name='link_%d_%s_%s' % (l['n'], l['roomX'], l['roomY']), model=l['model'], x=l['x'], y=l['y'], z=l['z'], yaw=l['yaw'], residual_yaw_deg=round(l['res'], 2)))
for p in pl['plugs']:
    kids.append(dict(kind='plug', name='plug_%s_o%d' % (p['room'], p['outlet']), model='TT_Cave_Plug_' + p['variant'].capitalize(), x=p['x'], y=p['y'], z=p['z'], yaw=p['yaw']))
json.dump(dict(children=kids), open(os.path.join(stg, 'placements.json'), 'w'), indent=1)
for k in kids:
    print('%-18s %-26s x=%8.2f y=%8.2f z=%6.2f yaw=%7.1f' % (k['name'], k['model'], k['x'], k['y'], k['z'], k['yaw']))

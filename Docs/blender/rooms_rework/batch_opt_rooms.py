"""Batch runner for Task 1: Curvature-aware / planar-weighted decimation + aggressive bump baking on TT rooms.
Runs rw_room.py + rw_check.py across rooms in parallel, writes a summary JSON + markdown table to
C:\\Users\\nomisum\\Documents\\Shashpul_rooms_opt_niche\\rooms\\summary.json.
"""
import concurrent.futures, json, os, subprocess, sys, time

HERE = os.path.dirname(os.path.abspath(__file__))
ADDON = os.path.abspath(os.path.join(HERE, '..', '..', '..'))
BLENDER = r'C:\Program Files\Blender Foundation\Blender 4.5\blender.exe'
OUT_ROOT = r'C:\Users\nomisum\Documents\Shashpul_rooms_opt_niche\rooms'
os.makedirs(OUT_ROOT, exist_ok=True)

ALL_ROOMS = [
    ('TT_Room_Kitchen', 'kitchen'),
    ('TT_Room', 'room'),
    ('TT_Room_Aid', 'aid'),
    ('TT_Room_Ambush', 'ambush'),
    ('TT_Room_Armory', 'armory'),
    ('TT_Room_Barracks', 'barracks'),
    ('TT_Room_Cache', 'cache'),
    ('TT_Room_Cells', 'cells'),
    ('TT_Room_Commander', 'commander'),
    ('TT_Room_Crossroads', 'crossroads'),
    ('TT_Room_Prayer', 'prayer'),
    ('TT_Room_Shura', 'shura'),
    ('TT_Room_Sleeping', 'sleeping'),
]

# Render before/after previews on representative rooms (plus Guardpost which renders separately)
PREVIEW_ROOMS = {'TT_Room_Kitchen', 'TT_Room_Crossroads', 'TT_Room_Shura'}

def run_room(item):
    room, folder = item
    t0 = time.time()
    out_dir = os.path.join(OUT_ROOT, folder)
    os.makedirs(out_dir, exist_ok=True)
    src_fbx = os.path.join(ADDON, 'Assets', 'Tunnels', 'TT', room + '.fbx')
    new_fbx = os.path.join(out_dir, room + '.fbx')

    env = os.environ.copy()
    env.update({
        'RW_ROOM': room,
        'RW_FROM_REWORKED': '1',
        'RW_LOD0_OPT': '1',
        'RW_LOD0_RATIO': '0.38',
        'RW_LOD0_PLANAR_DEG': '4.5',
        'RW_LOD0_CURV_DEG': '15.0',
        'RW_BUMP_BOOST': '1.35',
        'RW_HP_EDGE': '0.045',
        'RW_NMO_RES': '2048',
        'RW_MASK_RES': '2048',
        'RW_AO_SAMPLES': '8',
        'RW_OUT': out_dir,
    })

    # 1. rw_room.py
    p1 = subprocess.run([BLENDER, '--factory-startup', '-b', '--python-exit-code', '1', '--python',
                         os.path.join(HERE, 'rw_room.py')], env=env, capture_output=True, text=True)
    if p1.returncode != 0:
        return dict(room=room, folder=folder, ok=False, stage='rw_room', err=p1.stderr[-600:], sec=round(time.time() - t0, 1))

    # 2. rw_check.py
    p2 = subprocess.run([BLENDER, '--factory-startup', '-b', '--python-exit-code', '1', '--python',
                         os.path.join(HERE, 'rw_check.py'), '--', src_fbx, new_fbx], env=env, capture_output=True, text=True)
    if p2.returncode != 0:
        return dict(room=room, folder=folder, ok=False, stage='rw_check', err=p2.stderr[-600:], sec=round(time.time() - t0, 1))

    # 3. Optional preview renders
    if room in PREVIEW_ROOMS:
        env['RW_SHOTS'] = 'overview,close_0,close_1'
        env['RW_SAMPLES'] = '24'
        p3 = subprocess.run([BLENDER, '--factory-startup', '-b', '--python-exit-code', '1', '--python',
                             os.path.join(HERE, 'rw_preview.py'), '--', out_dir, src_fbx], env=env, capture_output=True, text=True)
        if p3.returncode != 0:
            print('WARN preview failed for', room, p3.stderr[-300:], flush=True)

    rep = json.load(open(os.path.join(out_dir, room + '_report.json')))
    chk = json.load(open(os.path.join(out_dir, room + '_check.json')))
    lod0_old = rep['before'][room + '_LOD0']['tris']
    lod0_new = rep['after'][room + '_LOD0']['tris']
    lod1_new = rep['after'][room + '_LOD1']['tris']
    lod2_new = rep['after'][room + '_LOD2']['tris']
    res = dict(
        room=room, folder=folder, ok=True, sec=round(time.time() - t0, 1),
        lod0_old=lod0_old, lod0_new=lod0_new, saved_pct=round(100.0 * (1.0 - lod0_new / lod0_old), 1),
        lod1_old=rep['before'][room + '_LOD1']['tris'], lod1_new=lod1_new,
        lod2_old=rep['before'][room + '_LOD2']['tris'], lod2_new=lod2_new,
        utm_new=rep['after']['UTM_' + room]['tris'],
        holes=[chk['rays_new_' + room + '_LOD0']['holes'], chk['rays_new_' + room + '_LOD1']['holes'],
               chk['rays_new_' + room + '_LOD2']['holes'], chk['rays_new_UTM_' + room]['holes']],
        back=[chk['rays_new_' + room + '_LOD0']['back'], chk['rays_new_' + room + '_LOD1']['back'],
              chk['rays_new_' + room + '_LOD2']['back'], chk['rays_new_UTM_' + room]['back']],
        openings=chk['openings_' + room + '_LOD0'],
        tilt_deg=rep.get('bake', {}).get('normal_tilt_mean_deg', 0),
    )
    print(f"DONE {room:20s} LOD0 {lod0_old:5d}->{lod0_new:5d} (-{res['saved_pct']:4.1f}%) LOD1 {lod1_new:5d} LOD2 {lod2_new:4d} holes={res['holes']} {res['openings']} ({res['sec']}s)", flush=True)
    return res

workers = int(sys.argv[1]) if len(sys.argv) > 1 else 3
results = []
with concurrent.futures.ThreadPoolExecutor(max_workers=workers) as ex:
    for r in ex.map(run_room, ALL_ROOMS):
        results.append(r)

with open(os.path.join(OUT_ROOT, 'batch_summary.json'), 'w') as f:
    json.dump(results, f, indent=2)
ok_cnt = sum(1 for r in results if r['ok'])
print(f"BATCH COMPLETE: {ok_cnt}/{len(results)} succeeded", flush=True)
if ok_cnt < len(results):
    for r in results:
        if not r['ok']:
            print('FAILED:', r)
    sys.exit(1)

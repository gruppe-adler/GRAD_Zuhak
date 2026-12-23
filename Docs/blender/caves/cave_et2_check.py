"""Engine test 2 staging check: every staged FBX (shells, links, plugs) re-imported and measured.
  blender --factory-startup -b --python-exit-code 1 --python cave_et2_check.py -- <engine_test2 staging folder> <out.json>
Per FBX and per mesh (LOD0 / LOD1 / LOD2 / UTM_ collider): triangles, non-triangle faces, open edges, non-manifold edges, triangles per material slot (limit 65,000), UV layers, colour attributes
(the generator's cyan 'Col' tag must be gone from shells, see cave_shell_build.py SHELL_KEEP_COL), bounding box, empties (sockets).
Edges are counted on the index buffer of the imported mesh (edge used once = open, more than twice = non-manifold), the same method as engine test 1 (edges.py)."""
import bpy, os, sys, json
import numpy as np

stg, out = sys.argv[sys.argv.index('--') + 1:][:2]
files = []
for sub in ('shell', 'pieces'):
    d = os.path.join(stg, sub)
    if os.path.isdir(d):
        for m in sorted(os.listdir(d)):
            f = os.path.join(d, m, m + '.fbx')
            if os.path.exists(f):
                files.append((m, f))
rep = {}
for m, f in files:
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.fbx(filepath=f)
    r = {'meshes': {}, 'empties': []}
    for o in bpy.data.objects:
        if o.type == 'EMPTY':
            r['empties'].append(o.name)
        if o.type != 'MESH':
            continue
        me = o.data
        n = len(me.polygons)
        nontri = sum(1 for p in me.polygons if len(p.vertices) != 3)
        L = np.empty(len(me.loops), np.int64)
        me.loops.foreach_get('vertex_index', L)
        pv = np.array([len(p.vertices) for p in me.polygons])
        if (pv == 3).all():
            T = L.reshape(-1, 3)
            ek = np.sort(np.concatenate([T[:, [0, 1]], T[:, [1, 2]], T[:, [2, 0]]]), axis=1)
            key = ek[:, 0] * len(me.vertices) + ek[:, 1]
            u, c = np.unique(key, return_counts=True)
            op, nm = int((c == 1).sum()), int((c > 2).sum())
            # where are the open edges? distance of their midpoints to the nearest socket empty (a shell's outlet tubes are open at the outer end by design: a link / plug covers them)
            near = None
            if op and any(e_.type == 'EMPTY' for e_ in bpy.data.objects):
                emp = np.array([list(e_.matrix_world.translation) for e_ in bpy.data.objects if e_.type == 'EMPTY'])
                co_ = np.empty(len(me.vertices) * 3, np.float32)
                me.vertices.foreach_get('co', co_)
                co_ = co_.reshape(-1, 3)
                oe = u[c == 1]
                a_, b_ = oe // len(me.vertices), oe % len(me.vertices)
                mid = (co_[a_] + co_[b_]) * 0.5
                dd = np.sqrt(((mid[:, None, :] - emp[None, :, :]) ** 2).sum(-1)).min(1)
                near = [round(float(dd.min()), 1), round(float(dd.max()), 1)]
        else:
            op = nm = -1
            near = None
        mats = [mm.name if mm else None for mm in me.materials]
        pm = np.zeros(max(len(mats), 1), np.int64)
        idx = np.array([p.material_index for p in me.polygons])
        for i in range(len(mats)):
            pm[i] = int((idx == i).sum())
        co = np.empty(len(me.vertices) * 3, np.float32)
        me.vertices.foreach_get('co', co)
        co = co.reshape(-1, 3)
        r['meshes'][o.name] = dict(tris=n, non_tri_faces=nontri, open_edges=op, open_edge_dist_to_nearest_socket_m=near, nonmanifold_edges=nm, slots={mats[i]: int(pm[i]) for i in range(len(mats))},
                                   uv_layers=[u_.name for u_ in me.uv_layers], colour_attributes=[c_.name for c_ in me.color_attributes],
                                   bbox_min=[round(float(v), 2) for v in co.min(0)], bbox_max=[round(float(v), 2) for v in co.max(0)])
    rep[m] = r
    bad = []
    for k, v in r['meshes'].items():
        if v['non_tri_faces']:
            bad.append('%s non-triangles %d' % (k, v['non_tri_faces']))
        if v['open_edges'] > 0:
            bad.append('%s open edges %d' % (k, v['open_edges']))
        if v['nonmanifold_edges'] > 0:
            bad.append('%s non-manifold %d' % (k, v['nonmanifold_edges']))
        if any(s > 65000 for s in v['slots'].values()):
            bad.append('%s slot over 65k %s' % (k, v['slots']))
        if v['colour_attributes']:
            bad.append('%s colour attributes %s' % (k, v['colour_attributes']))
        if len(v['uv_layers']) != 2 and not k.startswith('UTM_'):
            bad.append('%s uv layers %s' % (k, v['uv_layers']))
    print('CHECK %-30s %s  %s' % (m, ' '.join('%s=%d' % (k.split('_')[-1] if not k.startswith('UTM') else 'UTM', v['tris']) for k, v in r['meshes'].items()), 'OK' if not bad else 'PROBLEMS: ' + '; '.join(bad)), flush=True)
    r['problems'] = bad
json.dump(rep, open(out, 'w'), indent=1)
print('DONE', len(files), 'files')

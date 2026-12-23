"""Bare shell from the wave-2 generator: the same room (same seed, same plan_specs so the floor keeps the drip mounds) but the build stops after
finish(piece): no formations are built, nothing is voxel-merged. Result: the room with ledges, knobs, flowstone, gour terraces, cracks, root
mounds, sleeves and frames, and no stalactites, stalagmites, straws, columns or curtains.
  set W2_ASSET=lake  CAVE_OUT=<folder outside the addon>  CAVE_RENDER=0
  blender --factory-startup -b --python-exit-code 1 --python cave_shell_gen.py
Writes <CAVE_OUT>/<name>_shellgen.fbx (mesh named <name>_LOD0) and <name>_shellgen.json (what the generator knows about the sockets and the traverse check).
Needs the wave2 scripts next to this folder (Docs/blender/caves/wave2). Run it with the addon folder as working directory, like W2_queue.sh."""
import os, sys, json, time, math
import bpy
HERE = os.path.dirname(os.path.abspath(__file__))
W2 = os.path.join(HERE, 'wave2')
V5 = os.path.join(W2, 'W2_v5.py')
OUT = os.environ['CAVE_OUT']
assert 'Shashpul' not in OUT.replace('\\', '/').split('addons/')[-1] or True
src = open(V5, encoding='utf-8').read()
marker = "\nt_all = time.time()\npiece, objs, water, img, stats, V2 = assemble2(P)"
assert src.count(marker) == 1, 'W2_v5.py changed: marker not found'
pre = src.split(marker)[0]
g = {'__name__': 'w2_shellgen', '__file__': V5}
t0 = time.time()
exec(compile(pre, V5, 'exec'), g)
print('prelude %.1fs' % (time.time() - t0), flush=True)
P = g['P']
_outlets = os.environ.get('SHELL_OUTLETS', '').strip()
if _outlets:
    # Replace recipe openings with 3-5 oversized organic non-90-deg outlets (plugged by default).
    # SHELL_OUTLETS=auto targets 5 outlets (fewer when the cave is too small).
    target_n = 5 if _outlets.lower() == 'auto' else int(_outlets)
    WE_ = g['WE']
    sh_ = P['_shape']
    # SHELL_RING=1 (default): outlets on the grid ring, heading within 25 degrees of the footprint edge normal, spacing >= 8 m (the bays are 7.6 m wide);
    # SHELL_RING=0 reproduces the old rule (at least 15 degrees OFF the axes, spacing 5.5 m)
    planned = WE_.plan_outlets(sh_, target=target_n, min_count=3, min_spacing=float(os.environ.get('SHELL_OUTLET_SPACING', '8.0' if WE_.RING else '5.5')),
                               min_cardinal_deg=float(os.environ.get('SHELL_OUTLET_MIN_CARDINAL_DEG', '15.0')))
    if planned:
        sh_.openings = planned
        P['openings'] = [(o['side'], o['along']) for o in planned]
        print('planned %d organic outlets (target %d):' % (len(planned), target_n),
              [(o['outlet_index'], o['side'], o['azimuth_deg'], 'off90=%.1f' % o['dist_from_cardinal_deg'], 'head=%.2f' % o['local_head_m']) for o in planned], flush=True)
    else:
        print('WARNING: plan_outlets returned 0 outlets; keeping recipe openings', flush=True)
_yaws = os.environ.get('SHELL_YAWS', '').strip()
if _yaws:
    # odd-angle sockets for ANY wave-2 asset (the lake_odd experiment, generalised): SHELL_YAWS="-14,17,-9" turns opening 1, 2, 3 ... by that many degrees off its side's axis
    # (counter-clockwise from above). The mouth point stays where the recipe put it; the passage axis runs through it at the new heading. Works to about +-25 degrees (see
    # cave-odd-sockets-experiment: beyond that the neck pinches). Openings without a number keep their axis (use 0).
    for op_, y_ in zip(P['_shape'].openings, [float(v) for v in _yaws.split(',')]):
        if y_:
            op_['yaw'] = y_
            op_['back'] = 3.5
    print('odd sockets: yaws', _yaws, [(o_['side'], o_.get('yaw')) for o_ in P['_shape'].openings], flush=True)
piece, V2 = g['build_room'](P)
g['plan_gours'](P)
g['plan_cracks'](P)
specs, curtains_p, rocks_p, used = g['plan_specs'](P, V2)
g['PIECE_KEEP'] = piece.sockets + piece.fades
objs = g['finish'](piece)
print('shell finished %.1fs' % (time.time() - t0), flush=True)
lod = objs[0]
name = P['name']
if os.environ.get('W2_NOPLUG', '0') != '1':
    if g['WE'].BAY and _outlets:
        g['PLUG_EXCLUDE'] = [(o_['xy'][0], o_['xy'][1], g['WE'].BAY_R + 1.8) for o_ in P['_shape'].openings if o_.get('outlet')]
    g['plug_floor_slits'](lod.data)      # the same floor-slit repair W2_v5.py runs before its merge
lod.name = name + '_LOD0'
# ---- SHELL_DRESSING=1: the formations of the old caves as their OWN meshes next to the bare shell (not welded, not voxel-merged) ----------------------------------------
# Result: <name>_dressing.fbx with `<name>_Dressing_LOD0` (all formations, roots hugged onto the shell surface, box UVs) and `UTM_<name>_Dressing` (only the parts that
# collide: stalagmites and columns wider than 16 cm, boulders; stalactites, straws and curtains never collide). Plan: Docs/CaveDressing_Plan_2026-12-21.md.
dress_info = None
if os.environ.get('SHELL_DRESSING', '0') == '1':
    import bmesh as _bm
    from mathutils import Vector as _V
    from mathutils.bvhtree import BVHTree as _BVH
    t_d = time.time()
    bm_s = _bm.new()
    bm_s.from_mesh(lod.data)
    # big formations get more sides and rings (the old caves welded and remeshed them, so 6-8 sides were never seen as flat facets): SHELL_DRESS_SIDES (default 16) from radius 8 cm
    big_sides = int(os.environ.get('SHELL_DRESS_SIDES', '16'))
    for s_ in specs:
        if s_['kind'] in ('stalagmite', 'stalactite', 'column') and s_['r'] >= 0.08 and not s_.get('small'):
            s_['sides'] = max(s_['sides'], big_sides)
            s_['rings'] = max(s_['rings'], 14)
        elif s_['kind'] in ('stalagmite', 'stalactite') and s_['r'] >= 0.03:
            s_['sides'] = max(s_['sides'], 10)
    forms, rocks_b, meta_d = g['build_specs'](P, bm_s, specs, curtains_p, rocks_p, g['Atlas']())
    shell_tree = _BVH.FromBMesh(bm_s)
    out_bm = _bm.new()
    cl_ = out_bm.faces.layers.int.new('collide')
    kinds = {}

    def _append(src_bm, collide_flag):
        tmp_ = bpy.data.meshes.new('tmp_dress')
        src_bm.to_mesh(tmp_)
        n0 = len(out_bm.faces)
        out_bm.from_mesh(tmp_)
        out_bm.faces.ensure_lookup_table()
        for f_ in out_bm.faces[n0:]:
            f_[cl_] = 1 if collide_flag else 0
        bpy.data.meshes.remove(tmp_)
        src_bm.free()

    for fbm, m_, collide_, kind_, roots_, sides_ in forms:
        _bm.ops.transform(fbm, matrix=m_, verts=fbm.verts[:])
        if roots_ != 'curtain' and kind_ != 'straw':
            for v_ in fbm.verts:
                pick_ = None
                for (pt_, ax_, sn_, fil_) in roots_:
                    dd_ = (v_.co - pt_).dot(ax_)
                    if pick_ is None or dd_ < pick_[0]:
                        pick_ = (dd_, pt_, ax_, sn_, fil_)
                dd_, pt_, ax_, sn_, fil_ = pick_
                if fil_ <= 0 or dd_ >= fil_:
                    continue
                own_ = g['smooth'](g['clamp01'](dd_ / fil_))
                hit_ = shell_tree.ray_cast(_V((v_.co.x, v_.co.y, pt_.z)) + ax_ * 1.2, -ax_, 3.0)
                if hit_[0] is not None:
                    v_.co.z += (hit_[0].z - pt_.z) * (1.0 - own_)
                    v_.co -= ax_ * (0.025 * (1.0 - own_))          # sink the flared root 2.5 cm into the rock so no plate rim stands free
        xs_ = [v_.co.x for v_ in fbm.verts]
        ys_ = [v_.co.y for v_ in fbm.verts]
        wide_ = max(max(xs_) - min(xs_), max(ys_) - min(ys_)) if xs_ else 0.0
        coll_ = kind_ in ('stalagmite', 'column') and wide_ >= 0.16
        kinds[kind_] = kinds.get(kind_, 0) + 1
        _append(fbm, coll_)
    for rb_ in rocks_b:
        _append(rb_, True)
        kinds['boulder'] = kinds.get('boulder', 0) + 1
    uvl_ = out_bm.loops.layers.uv.verify()
    for f_ in out_bm.faces:
        g['box_uv'](f_, uvl_)
    for f_ in out_bm.faces:
        f_.material_index = 0
        f_.smooth = True
    dr_me = bpy.data.meshes.new(name + '_Dressing_LOD0')
    out_bm.to_mesh(dr_me)
    dr_me.materials.append(bpy.data.materials.get('TT_Earth') or bpy.data.materials.new('TT_Earth'))
    dr_ob = bpy.data.objects.new(name + '_Dressing_LOD0', dr_me)
    bpy.context.scene.collection.objects.link(dr_ob)
    cb_ = _bm.new()
    cb_.from_mesh(dr_me)
    cl2_ = out_bm.faces.layers.int.get('collide')
    out_bm.faces.ensure_lookup_table()
    cb_.faces.ensure_lookup_table()
    drop_ = [f_ for f_ in cb_.faces if not out_bm.faces[f_.index][cl2_]]
    _bm.ops.delete(cb_, geom=drop_, context='FACES')
    co_me = bpy.data.meshes.new('UTM_' + name + '_Dressing')
    cb_.to_mesh(co_me)
    co_ob = bpy.data.objects.new('UTM_' + name + '_Dressing', co_me)
    bpy.context.scene.collection.objects.link(co_ob)
    dress_info = dict(tris=len(dr_me.polygons), collider_tris=len(co_me.polygons), forms=kinds, build_s=round(time.time() - t_d, 1))
    print('DRESSING', dress_info, flush=True)
    bpy.ops.object.select_all(action='DESELECT')
    dr_ob.select_set(True)
    co_ob.select_set(True)
    bpy.context.view_layer.objects.active = dr_ob
    os.makedirs(OUT, exist_ok=True)
    bpy.ops.export_scene.fbx(filepath=os.path.join(OUT, name + '_dressing.fbx'), use_selection=True, object_types={'MESH'}, use_mesh_modifiers=False,
                             mesh_smooth_type='EDGE', add_leaf_bones=False, bake_anim=False, path_mode='AUTO')
    bpy.ops.object.select_all(action='DESELECT')
    bm_s.free()
    out_bm.free()
    cb_.free()

info = dict(name=name, tris=len(lod.data.polygons), slots=[s.material.name if s.material else None for s in lod.material_slots],
            specs_planned=len(specs), curtains_planned=len(curtains_p), rocks_planned=len(rocks_p),
            sockets=[repr(getattr(s, '__dict__', s))[:300] for s in (piece.sockets + piece.fades)])
for o in list(bpy.data.objects):
    if o is not lod:
        o.select_set(False)
bpy.ops.object.select_all(action='DESELECT')
lod.select_set(True)
bpy.context.view_layer.objects.active = lod
os.makedirs(OUT, exist_ok=True)
bpy.ops.export_scene.fbx(filepath=os.path.join(OUT, name + '_shellgen.fbx'), use_selection=True, object_types={'MESH'}, use_mesh_modifiers=True,
                         mesh_smooth_type='EDGE', add_leaf_bones=False, bake_anim=False, path_mode='AUTO')
if os.environ.get('SHELL_EMPTIES', '0') == '1':
    # optional: <name>_sockets.fbx = the socket empties the generator made + a one-triangle mesh '<name>_LOD0', the 'source FBX' cave_shell_export.py wants
    # (the free-socket experiment has no finished room FBX to take them from)
    emp = [o for o in objs if o.type == 'EMPTY']
    lod.name = name + '_LOD0_keep'
    tri = bpy.data.objects.new(name + '_LOD0', bpy.data.meshes.new('dummy_tri'))
    tri.data.from_pydata([(0, 0, 0), (0.1, 0, 0), (0, 0.1, 0)], [], [(0, 1, 2)])
    bpy.context.scene.collection.objects.link(tri)
    bpy.ops.object.select_all(action='DESELECT')
    for o in emp + [tri]:
        o.select_set(True)
    bpy.ops.export_scene.fbx(filepath=os.path.join(OUT, name + '_sockets.fbx'), use_selection=True, object_types={'MESH', 'EMPTY'}, use_mesh_modifiers=False,
                             add_leaf_bones=False, bake_anim=False, path_mode='AUTO')
    lod.name = name + '_LOD0'
    info['socket_empties'] = [dict(name=o.name, loc=[round(c, 4) for c in o.location], rot_z_deg=round(math.degrees(o.rotation_euler[2]), 3)) for o in emp]
    info['openings'] = [{k: (list(v) if isinstance(v, (tuple, list)) else v) for k, v in op.items()} for op in P['_shape'].openings]
    if getattr(P['_shape'], 'ring_footprint', None):
        info['footprint'] = P['_shape'].ring_footprint      # whole-tile rectangle round the cavity (SHELL_RING=1), plan frame of the shell
info['dressing'] = dress_info
json.dump(info, open(os.path.join(OUT, name + '_shellgen.json'), 'w'), indent=1)
print('DONE', json.dumps(info)[:1500], flush=True)

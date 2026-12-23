"""Writes Docs/blender/caves/cave_mouth_ring.py: the tunnel-ring mouthpiece (room end of a link, exact kit ring at the other end),
derived from cave_mouth.py's build_surface by text patches (every patch asserts that it matched exactly once).
cave_mouth.py itself is not touched: the new file runs it up to its dispatcher (exec) and adds build_ring."""
import re, sys

SRC = sys.argv[1]
OUT = sys.argv[2]
t = open(SRC, encoding="utf-8").read()
a = t.index("def build_surface(n=1):")
b = t.index("def _surface_route(tree, xm, y_lo, y_hi, Yo):")
fn = t[a:b]
rt_a = b
rt_b = t.index("def _terrain_proxy(")
route = t[rt_a:rt_b]


def sub(s, old, new, cnt=1):
    assert s.count(old) == cnt, (old, s.count(old))
    return s.replace(old, new)


fn = sub(fn, "def build_surface(n=1):", "def build_ring(n=1):")
fn = sub(fn, "name = 'TT_Cave_Surface_%02d_%s' % (n, P['name'])", "name = 'TT_Cave_Mouthpiece_%s_%02d_%s' % (P['cls'], n, P['name'])")
fn = sub(fn, "    Yo = Hf + L\n    _SF.update(Yo=Yo)\n", "    Yr = Hf + RING_NECK\n    Yo = Yr\n    _SF.update(Yo=Yo)\n    _RG.clear()\n    _RG.update(Yr=Yr, cls=P['cls'])\n")
fn = sub(fn, "(surface) bulge %.1f half %.1f L %.1f opening at y %.1f slope %.0f voxel %.2f' % (name, Bm, Hf, L, Yo, SURF_SLOPE, H))",
         "(ring mouthpiece, class %s) bulge %.1f half %.1f L %.1f ring plane at y %.1f voxel %.2f' % (name, P['cls'], Bm, Hf, L, Yr, H))")
fn = sub(fn, "y_lo_, y_hi_ = -Bm - 0.45, Yo + SURF_FORE", "y_lo_, y_hi_ = -Bm - 0.45 - float(E('LINK_END_PAD', '0')), Yr + RING_SLEEVE")
fn = sub(fn, "zs = np.arange(-2.8, SURF_ZTOP + H / 2, H, dtype=np.float32)", "zs = np.arange(-2.8, RING_ZTOP + H / 2, H, dtype=np.float32)")
fn = sub(fn, "airS, FS = _surface_end(X, Y, Z, vn)\n    log('surface end done')", "airS, FS = _ring_end(X, Y, Z, vn, airA)\n    log('ring end done, ring centre x %.3f floor z %.3f' % (_RG['xr'], _RG['floor']))")
fn = sub(fn, "cap = (roof_a + (SURF_ZTOP - 0.8 - roof_a) * sstep(2.5, 5.5, Yg) + 0.5 * n2 - 0.055 * d2 ** 2).astype(np.float32)",
         "ring_roof = _RG['floor'] + CLASSES[P['cls']]['H'] + RING_ROOF_ROCK\n    cap = (roof_a + (ring_roof - roof_a) * sstep(Hf, Hf + RING_NECK, Yg) + 0.5 * n2 - 0.055 * d2 ** 2).astype(np.float32)")
fn = sub(fn, "# the rounded roof of the room end (as the link) rising to the mound over the surface end; the keel under everything", "# the rounded roof of the room end (as the link) coming down to a thin rock skin over the ring neck; the keel under everything")
# rock of the room end only needs 'mound' slot naming: the earth slot B covers the neck
fn = sub(fn, "mat = np.where(floor_m, 1, np.where(cen[:, 1] > Hf, 2, 0)).astype(np.int32)", "mat = np.where(floor_m, 1, np.where(cen[:, 1] > Hf + 0.5 * RING_NECK, 2, 0)).astype(np.int32)")
fn = sub(fn, "tris_t = int(E('SURF_TRIS', _LK['cfg'].get('stris', 140000)))", "tris_t = int(E('RING_TRIS', 72000))")
# 2026-12-21: density by zone instead of the MOUTH_INNER_KEEP reduction; the full resolution mesh is written out as the high poly for the normal bake (CAVE_ZONED=0 = the old way)
fn = sub(fn, "    lod0 = decimate(ob, tris_t / float(len(T)), name + '_LOD0x', vgroup='inner')\n",
         "    if E('CAVE_ZONED', '1') == '1':\n"
         "        sys.path.insert(0, _here)\n"
         "        import cave_zone_reduce as zr\n"
         "        bpy.ops.object.select_all(action='DESELECT')\n"
         "        ob.select_set(True)\n"
         "        bpy.context.view_layer.objects.active = ob\n"
         "        bpy.ops.export_scene.fbx(filepath=os.path.join(OUT, name + '_high.fbx'), use_selection=True, object_types={'MESH'}, mesh_smooth_type='FACE', add_leaf_bones=False, bake_anim=False)\n"
         "        lod0 = zr.reduce_by_zone(ob, name + '_LOD0x', lambda c: c.y < RING_COLLAR, log)\n"
         "        log('zoned LOD0 %s' % zr.stats(lod0.data, lambda c: c.y < RING_COLLAR))\n"
         "    else:\n"
         "        lod0 = decimate(ob, tris_t / float(len(T)), name + '_LOD0x', vgroup='inner')\n")

# sockets
old_socks = fn[fn.index("    zfo = float("):fn.index("    emps = []")]
new_socks = ("    C_ = CLASSES[P['cls']]\n"
             "    socks = [dict(id='A', pos=[0.0, 0.0, 0.0], into=[0.0, 1.0, 0.0], yaw_deg=90.0),\n"
             "             dict(id='B', pos=[round(_RG['xr'], 3), round(Yr, 3), round(_RG['floor'], 3)], into=[0.0, -1.0, 0.0], yaw_deg=-90.0, ring=P['cls'], ring_hw=C_['hw'], ring_h=C_['H'],\n"
             "                  sleeve_m=RING_SLEEVE)]\n"
             "    terrain = None\n")
fn = fn.replace(old_socks, new_socks)
# empties: add the tunnel kit's numbered memory points (1 = ring end, 2 = room end) after the socket_ empties
fn = sub(fn, "        sc.collection.objects.link(em)\n        emps.append(em)\n",
         "        sc.collection.objects.link(em)\n        emps.append(em)\n"
         "    for nm_, loc_, outz_ in (('1', (_RG['xr'], Yr, _RG['floor'] + C_['mp']), 0.0), ('2', (0.0, 0.0, 1.0), math.pi)):\n"
         "        em = bpy.data.objects.new(nm_, None)\n"
         "        em.empty_display_type = 'SINGLE_ARROW'\n"
         "        em.empty_display_size = 0.5\n"
         "        em.location = loc_\n"
         "        em.rotation_euler = (math.radians(-90), 0, outz_)       # the kit's memory point: location at ring floor + mp, rotation (-90, 0, atan2(-out.x, out.y)), out = away from the piece\n"
         "        sc.collection.objects.link(em)\n"
         "        emps.append(em)\n")
fn = sub(fn, "routes = _surface_route(tree, xm, y_lo, y_hi, Yo)", "routes = _ring_route(tree, xm + _RG['xr'], y_lo, y_hi, Yr)      # the sample lattice is centred on the ring axis (off-axis by 8 cm it read 1 cm too little wall clearance for C and P)")
fn = sub(fn, "mode='surface'", "mode='ring'")
fn = sub(fn, "note='surface piece: socket A as the link (room end, lobed); socket B = the surface opening (surface true, out_normal = terrain side), same frame and placement as the links; '\n                    'forecourt y_opening..y_hi; terrain plane in \"terrain\". Material slots: TT_Earth (room end + passage), TT_Ground, TT_Earth_B (mound / surface end).')",
         "note='ring mouthpiece: socket A as the link (room end, lobed); socket B = the exact kit ring (class in sockets[B].ring) at y = Yr with a 0.6 m sleeve beyond it; tunnel-catalog memory points: 1 = ring end, 2 = room end. '\n                    'Material slots: TT_Earth (room end + passage), TT_Ground, TT_Earth_B (neck).')")
fn = sub(fn, "surface_renders(name, lod0, [lod1, lod2, col], tree, routes, Yo, xm)", "ring_renders(name, lod0, [lod1, lod2, col], tree, routes, Yr, xm)")
fn = sub(fn, "    log('rock field done')", "    log('rock field done')")
# the terrain key no longer exists
fn = sub(fn, "sockets=socks, terrain=terrain, box=box", "sockets=socks, box=box")

route = sub(route, "def _surface_route(tree, xm, y_lo, y_hi, Yo):", "def _ring_route(tree, xm, y_lo, y_hi, Yo):")
route = sub(route, "apron = (y <= -Bm + 0.9) or (y >= Yo + 0.3)", "apron = (y <= -Bm + 0.9)")
route = sub(route, "if ys[cj] >= Yo + 1.2:", "if ys[cj] >= Yo + 0.1:")
# the flat rock face stands at the end of the sleeve (it used to be the link's ragged box wall, 0.5 m short of the ring plane)
fn = sub(fn, "F_by = np.broadcast_to((y_hi_ - 1.0 + 0.5 * n2 - Yg).astype(np.float32), F_bx.shape)", "F_by = np.broadcast_to((y_hi_ - 0.12 - Yg).astype(np.float32), F_bx.shape)")

head = '''"""cave_mouth_ring.py - the tunnel mouthpiece: lobed room end (exactly the link's end A) -> short neck -> the exact kit ring (S 1.6 x 2.2, C 1.4 x 1.64, P 1.2 x 0.965) with a 0.6 m sleeve.
  blender --factory-startup -b --python-exit-code 1 --python cave_mouth_ring.py -- <out folder OUTSIDE the addon> <preset 1..10>
env: as cave_mouth.py (MOUTH_H voxel, LINK_* for the room end, MOUTH_INNER_KEEP=1.5 recommended) plus RING_NECK (2.6 m, joint to ring plane), RING_SLEEVE (0.6), RING_ZTOP (7.0), RING_ROOF_ROCK (1.9 m of rock over the ring roof), RING_TRIS (72000 LOD0, keeps TT_Earth under 65000).
Output: TT_Cave_Mouthpiece_<class>_<NN>_<Name>.fbx / .json (link contract: sockets A and B; B has ring = class), route checks S / C / P, renders.
Frame = the link frame: socket A plane at y = 0, floor point (0, 0, 0), room at y < 0, the piece runs along +y, straight. FBX empties: socket_A, socket_B (cave kit) and 1 / 2 (the tunnel catalog's memory points: 1 = ring end, 2 = room end).
GENERATED by Docs/blender/caves/gen_ring_from_surface.py from cave_mouth.py's build_surface: edit that generator or this file, not cave_mouth.py. cave_mouth.py is executed here up to its dispatcher."""
import os, sys
_here = os.path.dirname(os.path.abspath(__file__))
RING_COLLAR = float(os.environ.get('RING_COLLAR', '2.0'))     # outer skin up to this far from the room end is seen from the shell it joins
_src = open(os.path.join(_here, 'cave_mouth.py'), encoding='utf-8').read()
_cut = _src.index("if E('MOUTH_MODE', 'mouth') == 'surface':")
exec(compile(_src[:_cut], os.path.join(_here, 'cave_mouth.py'), 'exec'), globals())

from mathutils import Matrix
RING_NECK = float(E('RING_NECK', '2.6'))
RING_SLEEVE = float(E('RING_SLEEVE', '0.6'))
RING_ZTOP = float(E('RING_ZTOP', '7.0'))
RING_ROOF_ROCK = float(E('RING_ROOF_ROCK', '1.9'))
RING_MARGIN_R = float(E('RING_MARGIN_R', '-0.05'))
_RG = {}


def _ring_air(dx, dz, cls, margin):
    """signed 'air' field of the exact kit ring (rounded rectangle, positive inside): dx lateral from the ring centre, dz above the ring floor"""
    C = CLASSES[cls]
    hw, Ht, r = C['hw'], C['H'], C['r']
    qx = np.abs(dx) - (hw - r)
    qz = np.abs(dz - Ht / 2.0) - (Ht / 2.0 - r)
    d = np.hypot(np.maximum(qx, 0.0), np.maximum(qz, 0.0)) + np.minimum(np.maximum(qx, qz), 0.0) - r
    return (-d - margin).astype(np.float32)


def _ring_end(X, Y, Z, vn, airA):
    """(air, rock) of the ring end in the piece frame: the room end's section at the joint (the design's inner end, extruded) narrows over RING_NECK m to the exact kit ring, then a sleeve of the exact ring"""
    Hf, L, P = _LK['half'], _LK['L'], _LK['P']
    cls = P['cls']
    Yr = _RG['Yr']
    floor_z = float(np.asarray(P['zf'](np.array([L], np.float32)))[0]) - _LK['zref']
    xs_ = X[:, 0, 0]
    j = int(np.argmin(np.abs(Y[0, :, 0] - Hf)))
    k = int(np.argmin(np.abs(Z[0, 0, :] - (floor_z + 0.8))))
    row = airA[:, j, k] > 0
    best, cur0, bw = None, None, 0
    for i in range(len(xs_) + 1):
        on = i < len(xs_) and row[i]
        if on and cur0 is None:
            cur0 = i
        if (not on) and cur0 is not None:
            if i - cur0 > bw:
                bw, best = i - cur0, (cur0, i - 1)
            cur0 = None
    xr = float(0.5 * (xs_[best[0]] + xs_[best[1]])) if best else 0.0
    _RG.update(xr=xr, floor=floor_z)
    ny = Y.shape[1]
    j0 = int(np.searchsorted(Y[0, :, 0], Hf - 3.0))
    Ys = Y[:, j0:, :]
    w = sstep(Hf, Yr, Ys).astype(np.float32)                                   # 0 at the joint, 1 at the ring plane (and in the sleeve)
    ring = _ring_air(X - xr, Z - floor_z, cls, RING_MARGIN_R - 0.07 * (1.0 - sstep(Yr - 1.4, Yr - 0.6, Ys)))      # 5 cm wider than the kit ring all round at the plane, 12 cm in the neck (the smooth union with the rock takes ~5 cm off the passage): the marching-cubes surface wanders by a few cm and the S / C / P walk check needs the full clearance
    nzr = fbm(vn, X / 0.9 + 51.0, Ys / 0.9, Z / 0.9) + 0.4 * vn(X / 0.28, Ys / 0.28, Z / 0.28)
    rough = 0.07 * (1.0 - sstep(Yr - 1.0, Yr - 0.2, Ys)) * (1.0 - 0.5 * w)       # rough walls in the neck, the last 0.2 m before the ring plane and the sleeve are exact
    air_r = ring + rough * np.abs(nzr) * sstep(0.0, 0.25, ring + 0.25)      # roughness only ever widens the passage: the neck never drops below the kit ring (S walks through)
    sec_A = np.broadcast_to(airA[:, j:j + 1, :], airA[:, j0:, :].shape)
    airA_e = np.where(Ys >= Hf, sec_A, airA[:, j0:, :])                       # the joint section carried on along the neck (the link's own field beyond the joint closes up and dented the neck)
    air_n = ((1.0 - w) * airA_e + w * air_r).astype(np.float32)
    Tn = 0.5 + 0.5 * fbm(vn, X / 2.6 + 9, Ys / 2.6, Z / 2.6, 3)
    F_env = LINK_GUARD * (0.8 + 0.7 * np.clip(Tn, 0, 1)) + air_n
    F_s = F_env - 6.0 * (1.0 - sstep(Hf - 1.6, Hf - 0.2, Ys))
    airF = np.full((X.shape[0], ny, Z.shape[2]), -9.0, np.float32)
    airF[:, j0:, :] = air_n
    FF = np.full(airF.shape, -9.0, np.float32)
    FF[:, j0:, :] = F_s.astype(np.float32)
    return airF, FF


'''

tail = '''

def ring_renders(name, lod0, others, tree, routes, Yr, xm):
    """review renders of the mouthpiece (reuses the surface renders: the overview and the two close-ups at the room end; plus a look into the ring from the sleeve side)"""
    try:
        surface_renders(name, lod0, others, tree, routes, Yr, xm)
    except Exception as ex:
        log('surface_renders failed: %r' % (ex,))


if __name__ == '__main__' or True:
    build_ring(int(WHICH) if WHICH.isdigit() else 6)
    log('DONE ring')
    sys.exit(0)
'''
open(OUT, "w", encoding="utf-8", newline="\n").write(head + fn + route + tail)
print("written", OUT, len(head + fn + route + tail))

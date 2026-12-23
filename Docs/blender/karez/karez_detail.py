"""Karez detail pass (exec'd by karez_build.py after its own code): the wall relief of a hand-dug gallery in conglomerate
(user reference 2026-12-22: pocked walls with cavities and embedded cobbles, horizontal ledges, pale crusty patches, a wide
wet floor with pebbles), split the way the caves do it:
  * the big forms (lumps up to ~17 cm, strata ledges) are geometry on the engine model (k_roughen, replaces the kit's roughen
    for class K)
  * the small forms (pockmarks, cobbles, floor pebbles, micro grain) only on a dense copy (the high poly) and baked into the
    piece's own global normal map + cavity AO (<name>_NMO.tif, UV set 2 = an atlas of the inside)
  * the layers of a MatPBRMulti (LAYERS) are blended by a generated RGB mask (<name>_MASK.tif): R pale crust, G wet floor,
    B pebbly conglomerate bands, over the earth base
Env: KZ_BAKE 1 (0: no bake, the old single-material look), KZ_NMO_RES 2048, KZ_MASK_RES 1024, KZ_HP_EDGE 0.028"""
import numpy as np
from mathutils import noise as mnoise

KZ_BAKE = os.environ.get('KZ_BAKE', '1') == '1'
NMO_RES = int(os.environ.get('KZ_NMO_RES', '2048'))
MASK_RES = int(os.environ.get('KZ_MASK_RES', '1024'))
HP_EDGE = float(os.environ.get('KZ_HP_EDGE', '0.028'))
CAGE, RAY = 0.05, 0.11

# The material: earth base + three tiling layers. Tiling is on UV set 1 (the kit's tunnel UVs: 1/32 per metre), so a tiling of T
# repeats T/32 times per metre: earth 24 (1536 px/m on 2K), crust 22 (~2.8 K px/m on its 4K), sand 34, scree 40.
# Colours multiply the layer (linear), measured from the textures' means so every layer sits in the earth's brown.
L_DIR = 'Prefabs/Rocks/Cliffs/_Layers/'
LAYERS = [
    dict(bcr='{4633A465D4B012AE}Assets/Tunnels/TT/Support/Textures/TT_Sup_Wall_BCR.edds',
         nmo='{6FBB352C15E3D3B9}Assets/Tunnels/TT/Support/Textures/TT_Sup_Wall_NMO.edds',
         tif=('Assets/Tunnels/TT/Support/Textures/TT_Sup_Wall_BCR.tif', 'Assets/Tunnels/TT/Support/Textures/TT_Sup_Wall_NMO.tif'),
         tiling=24, color=(0.8, 0.68, 0.54), rough=1.0),
    dict(name='StoneTan', tiling=22, color=(0.42, 0.33, 0.23), rough=1.0),       # R: pale crust
    dict(name='Sand', tiling=34, color=(0.33, 0.32, 0.30), rough=0.55),          # G: wet floor, stream margin
    dict(name='Scree', tiling=40, color=(0.68, 0.92, 1.0), rough=0.9),            # B: pebbly conglomerate bands
]


def layer_paths(L):
    if 'tif' in L:
        return L['tif']
    return (L_DIR + 'CliffLayer_%s_BCR.tif' % L['name'], L_DIR + 'CliffLayer_%s_NMO.tif' % L['name'])


def smoothstep(a, b, x):
    t = clamp01((x - a) / (b - a))
    return t * t * (3 - 2 * t)


def strata(p):
    """0..1: the pebbly conglomerate bands, horizontal ledges warped by a slow noise"""
    return smoothstep(0.45, 0.8, 0.5 + 0.5 * math.sin(p.z * 6.3 + 2.4 * mnoise.noise(p * 0.55 + Vector((3.1, 0.7, 5.2)))))


def cell_rand(pt):
    return (math.sin(pt.x * 127.1 + pt.y * 311.7 + pt.z * 74.7) * 43758.5453) % 1.0


def k_big(p):
    """Metres into the earth (negative: into the void) of the big forms, before the wall / floor weighting"""
    h = (0.55 * mnoise.noise(p * 0.55) + 0.3 * mnoise.noise(p * 1.4 + Vector((5.3, 1.7, 9.1)))
         + 0.15 * mnoise.noise(p * 3.2 + Vector((2.9, 7.7, 3.1))))
    return clamp01(0.5 + 0.5 * h / 0.7) * 1.35 - 0.35


_roughen_kit = roughen


def roughen(bm, keep, cls, scale=1.0):
    if cls != 'K':
        return _roughen_kit(bm, keep, cls, scale)
    bm.normal_update()
    moves = []
    for v in bm.verts:
        inside = [f for f in v.link_faces if f.material_index == MAT_EARTH]
        if not inside or any(f.material_index == MAT_STEP for f in v.link_faces):
            continue
        w = keep_exact(v.co, keep)
        if K_WEIGHT:
            w *= K_WEIGHT(v.co)
        if w <= 0:
            continue
        n = Vector()
        for f in inside:
            n += f.normal * f.calc_area()
        if n.length < 1e-9:
            continue
        n.normalize()
        wall = 1.0 - smoothstep(0.55, 0.85, n.z)          # floor faces (normal up) get little
        amp = 0.03 + 0.14 * wall
        h = amp * k_big(v.co) + 0.035 * wall * strata(v.co)
        moves.append((v, -n * (h * w * scale)))           # n points into the void
    for v, d in moves:
        v.co += d
    bm.normal_update()


def fine(p, n, near_water):
    """Metres along the normal INTO THE VOID (negative: a pocket into the earth) of the small forms on the high poly"""
    wall = 1.0 - smoothstep(0.55, 0.85, n.z)
    h = 0.004 * mnoise.noise(p * 30.0) + 0.0022 * mnoise.noise(p * 71.0 + Vector((1.3, 4.1, 2.2)))
    if wall > 0.01:
        band = strata(p)
        patch = smoothstep(-0.2, 0.45, mnoise.noise(p * 0.9 + Vector((8.2, 2.2, 1.4))))
        d, pts = mnoise.voronoi(p * 11.0, distance_metric='DISTANCE', exponent=2.5)
        r = cell_rand(pts[0])
        if r < 0.55 * patch + 0.12:                        # pockmarks: little cups, deeper in the pocked patches
            k = max(0.0, 1.0 - d[0] / (0.45 + 0.2 * r))
            h -= wall * (0.015 + 0.035 * r) * k ** 1.6
        d2, pts2 = mnoise.voronoi(p * 6.5 + Vector((4.4, 9.1, 0.3)), distance_metric='DISTANCE', exponent=2.0)
        r2 = cell_rand(pts2[0])
        if r2 < 0.12 + 0.5 * band:                         # cobbles sitting in the conglomerate, round, standing out
            k = max(0.0, 1.0 - (d2[0] / (0.38 + 0.12 * r2)) ** 2)
            h += wall * (0.014 + 0.026 * r2) * math.sqrt(k)
    floor = 1.0 - wall
    if floor > 0.01:
        d3, pts3 = mnoise.voronoi(p * 17.0 + Vector((2.7, 0.4, 6.6)), distance_metric='DISTANCE', exponent=2.0)
        r3 = cell_rand(pts3[0])
        if r3 < 0.25 + 0.45 * near_water:                  # pebbles, thicker along the stream
            k = max(0.0, 1.0 - (d3[0] / (0.35 + 0.15 * r3)) ** 2)
            h += floor * (0.005 + 0.011 * r3) * math.sqrt(k)
    return h


def mask_rgb(piece, co, n, bed):
    """The layer weights at a vertex of the engine model: R pale crust, G wet floor, B pebbly bands"""
    i = nearest_sample(piece, co)
    z = co.z - piece.path[i][0].z
    wall = 1.0 - smoothstep(0.55, 0.85, n.z)
    lat = lateral(piece, co)
    if bed:
        return (0.0, 1.0, 0.0)
    wet = (1.0 - smoothstep(0.05, 0.42, lat - CH_TOP)) * (1.0 - smoothstep(0.02, 0.25, z))
    seep = smoothstep(0.35, 0.75, mnoise.noise(Vector((co.x * 0.4, co.y * 2.6, 0.0)) + Vector((1.1, 0.0, 3.3))))
    g = clamp01(max(wet, (1 - wall) * 0.55 + 0.25 * mnoise.noise(co * 1.7)) + seep * (1.0 - smoothstep(0.1, 0.9, z)) * 0.6)
    crust = smoothstep(0.1, 0.6, mnoise.noise(co * 0.8 + Vector((4.0, 1.0, 7.0))) + 0.35 * smoothstep(0.9, 1.5, z))
    r = clamp01(crust * wall * (1 - g))
    b = clamp01(strata(co) * wall * (0.55 + 0.45 * mnoise.noise(co * 2.1 + Vector((0.5, 6.0, 2.0)))) * (1 - g))
    r_, g_, b_ = r, g, b
    if piece.name == 'K_Outlet':        # behind the cave mouth the gallery starts in the cliff's stone and goes over into earth, raggedly
        k = 1 - smoothstep(0.6, 2.2, co.y + 0.5 * mnoise.noise(co * 1.7) + 0.25 * mnoise.noise(co * 5.0))
        end = smoothstep(2.4, 2.75, co.y) * (1 - smoothstep(3.3, 3.9, co.y))      # plain earth where the two materials meet (y 3)
        r_, b_ = r_ * (1 - end), b_ * (1 - end)
        r_, g_, b_ = max(r_, k), g_ * (1 - 0.9 * k), b_ * (1 - k) + 0.57 * k       # 0.57: the scree over the cliff's stone, measured round the opening
    return (r_, g_, b_)


# ---------------------------------------------------------------------------------------------------------------------
# Atlas, high poly, bake

def is_inner(me, p):
    return me.materials[p.material_index].name in ('TT_Earth', 'TT_KarezBed')


def visible_faces(piece, lod):
    """Inside faces a player can see: a ray from an eye point on the gallery's line (three heights, nearby samples) reaches the
    face's centre first. The buried ones (sleeves, the backs of the tongues) get no atlas space and no high poly"""
    from mathutils.bvhtree import BVHTree
    me = lod.data
    tree = BVHTree.FromPolygons([v.co for v in me.vertices], [p.vertices for p in me.polygons])
    path = getattr(piece, 'path', ())
    eyes = []
    for i, (pos, tan) in enumerate(path):
        p0, right = frame_at(pos, tan)
        c = p0 + right * piece.var[i][2]
        eyes.append([c + Z * h for h in (0.15, 0.8, 1.35)] + [c + right * sx + Z * 0.5 for sx in (-0.3, 0.3)])
    for sp, sd, _ in piece.sockets:           # also from just outside each opening, for the tongues
        eyes.append([sp + sd * 0.4 + Z * h for h in (0.2, 0.8, 1.3)])
    if getattr(piece, 'eyes', None):            # side passages (K_Side_*): eye points down their middle
        eyes.append(list(piece.eyes))
    vis = set()
    for p in me.polygons:
        if not is_inner(me, p):
            continue
        c = p.center
        if path:
            i = nearest_sample(piece, c)
            cand = [e for k in range(max(0, i - 3), min(len(path), i + 4)) for e in eyes[k]] + [e for e in eyes[len(path):] for e in e]
        else:
            cand = [e for grp in eyes for e in grp]
        for e in cand:
            d = c - e
            L = d.length
            if L < 1e-6:
                continue
            hit = tree.ray_cast(e, d / L, L + 0.01)
            if hit[2] == p.index or (hit[0] is not None and (hit[0] - c).length < 0.01):
                vis.add(p.index)
                break
    n_in = sum(1 for p in me.polygons if is_inner(me, p))
    print('visible inside faces: %d of %d' % (len(vis), n_in), flush=True)
    return vis


def add_atlas(lod, vis):
    """UV set 2 'Atlas': the inside unwrapped (smart project) and packed; everything else on one corner pixel"""
    me = lod.data
    me.uv_layers[0].name = 'UVMap'           # the kit's tunnel UVs (bmesh gave the layer no name of ours)
    me.uv_layers.new(name='Atlas')
    me.uv_layers.active = me.uv_layers['Atlas']
    for o in bpy.context.view_layer.objects:
        o.select_set(o is lod)
    bpy.context.view_layer.objects.active = lod
    bpy.ops.object.mode_set(mode='EDIT')
    bpy.ops.mesh.select_mode(type='FACE')
    ebm = bmesh.from_edit_mesh(me)
    for f in ebm.faces:
        f.select_set(f.index in vis)
    ebm.select_flush_mode()
    bmesh.update_edit_mesh(me)
    bpy.ops.uv.smart_project(angle_limit=math.radians(70), island_margin=0.004, area_weight=0.0, scale_to_bounds=False)
    bpy.ops.uv.pack_islands(rotate=True, margin_method='FRACTION', margin=0.004)
    bpy.ops.object.mode_set(mode='OBJECT')
    uv = me.uv_layers['Atlas'].data
    area_uv = area_3d = 0.0
    for p in me.polygons:
        if p.index not in vis:
            for li in p.loop_indices:
                uv[li].uv = (0.999, 0.999)
            continue
        a, b, c = [uv[li].uv for li in p.loop_indices[:3]]
        area_uv += abs((b.x - a.x) * (c.y - a.y) - (c.x - a.x) * (b.y - a.y)) / 2
        area_3d += p.area
    me.uv_layers['UVMap'].active_render = True
    dens = math.sqrt(area_uv / max(area_3d, 1e-9)) * NMO_RES
    print('atlas: coverage %.1f%%, %.0f px/m at %d' % (100 * area_uv, dens, NMO_RES), flush=True)
    return dens


def set_mask_colours(piece, lod):
    me = lod.data
    for name in [a.name for a in me.color_attributes]:
        me.color_attributes.remove(me.color_attributes[name])
    col = me.color_attributes.new('KMask', 'FLOAT_COLOR', 'CORNER')
    me.calc_loop_triangles()
    vn = {}
    for p in me.polygons:
        if is_inner(me, p):
            for vi in p.vertices:
                vn.setdefault(vi, Vector())
                vn[vi] += p.normal * p.area
    for p in me.polygons:
        bed = me.materials[p.material_index].name == 'TT_KarezBed'
        for li, vi in zip(p.loop_indices, p.vertices):
            if not is_inner(me, p):
                col.data[li].color = (0, 0, 0, 1)
                continue
            n = vn[vi].normalized() if vn[vi].length > 1e-9 else Vector((0, 0, 1))
            r, g, b = mask_rgb(piece, me.vertices[vi].co, n, bed)
            col.data[li].color = (r, g, b, 1)


def make_hp(piece, lod, vis):
    """The inside of the engine model, subdivided to HP_EDGE and given the small forms"""
    me = lod.data
    bm = bmesh.new()
    bm.from_mesh(me)
    bm.faces.ensure_lookup_table()
    keep = set()
    for i in vis:                                  # the visible faces and a ring of neighbours (the bake rays need a margin)
        f = bm.faces[i]
        keep.add(f)
        for v in f.verts:
            keep.update(v.link_faces)
    inner = {i for i, m in enumerate(me.materials) if m.name in ('TT_Earth', 'TT_KarezBed')}
    bmesh.ops.delete(bm, geom=[f for f in bm.faces if f not in keep or f.material_index not in inner], context='FACES')
    for _ in range(12):
        long = [e for e in bm.edges if e.calc_length() > HP_EDGE]
        if not long:
            break
        bmesh.ops.subdivide_edges(bm, edges=long, cuts=1, use_grid_fill=False)
        bmesh.ops.triangulate(bm, faces=[f for f in bm.faces if len(f.verts) > 3])
    bm.normal_update()
    moves = []
    for v in bm.verts:
        n = v.normal
        lat = lateral(piece, v.co)
        near = 1.0 - smoothstep(0.0, 0.35, lat - 0.15)
        fw = getattr(piece, 'fine_weight', None)
        moves.append((v, n * (fine(v.co, n, near) * (fw(v.co) if fw else 1.0))))     # vertex normals point into the void (finish() made them so)
    for v, d in moves:
        v.co += d
    hme = bpy.data.meshes.new(piece.name + '_HP')
    bm.to_mesh(hme)
    bm.free()
    hp = bpy.data.objects.new(piece.name + '_HP', hme)
    bpy.context.scene.collection.objects.link(hp)
    print('high poly: %d triangles' % len(hme.polygons), flush=True)
    return hp


def _img(name, res, fill):
    im = bpy.data.images.new(name, res, res, alpha=True, float_buffer=True)
    im.colorspace_settings.name = 'Non-Color'
    im.pixels.foreach_set(np.tile(np.array(fill, dtype=np.float32), res * res))
    return im


def _bake_target(lod, hp, kind, res, fill, from_hp, **kw):
    """Bakes onto a copy of the engine model with one plain material, through UV set 2"""
    bk = lod.copy()
    bk.data = lod.data.copy()
    bpy.context.scene.collection.objects.link(bk)
    bk.data.materials.clear()
    m = bpy.data.materials.new('_kz_bake')
    m.use_nodes = True
    nt = m.node_tree
    tex = nt.nodes.new('ShaderNodeTexImage')
    im = _img('_kz_' + kind, res, fill)
    tex.image = im
    nt.nodes.active = tex
    if kind == 'EMIT' and not from_hp:
        out = next(n for n in nt.nodes if n.type == 'OUTPUT_MATERIAL')
        attr = nt.nodes.new('ShaderNodeVertexColor')
        attr.layer_name = 'KMask'
        em = nt.nodes.new('ShaderNodeEmission')
        nt.links.new(attr.outputs['Color'], em.inputs['Color'])
        nt.links.new(em.outputs['Emission'], out.inputs['Surface'])
    bk.data.materials.append(m)
    bk.data.uv_layers.active = bk.data.uv_layers['Atlas']
    bk.data.uv_layers['Atlas'].active_render = True
    for o in bpy.context.view_layer.objects:
        o.select_set(False)
    if from_hp:
        hp.select_set(True)
    bk.select_set(True)
    bpy.context.view_layer.objects.active = bk
    bpy.ops.object.bake(type=kind, use_selected_to_active=from_hp, use_clear=False, margin=8, margin_type='EXTEND', **kw)
    a = np.empty(res * res * 4, dtype=np.float32)
    im.pixels.foreach_get(a)
    bpy.data.images.remove(im)
    me_ = bk.data
    bpy.data.objects.remove(bk)
    bpy.data.meshes.remove(me_)
    return a.reshape(res, res, 4)


def hp_ao_material(hp):
    m = bpy.data.materials.new('_kz_hp_ao')
    m.use_nodes = True
    nt = m.node_tree
    out = next(n for n in nt.nodes if n.type == 'OUTPUT_MATERIAL')
    ao = nt.nodes.new('ShaderNodeAmbientOcclusion')
    ao.samples = 12
    ao.only_local = True
    ao.inputs['Distance'].default_value = 0.25
    em = nt.nodes.new('ShaderNodeEmission')
    nt.links.new(ao.outputs['AO'], em.inputs['Color'])
    nt.links.new(em.outputs['Emission'], out.inputs['Surface'])
    hp.data.materials.clear()
    hp.data.materials.append(m)


def save_tif(arr, path, alpha):
    h, w = arr.shape[:2]
    rgba = np.ones((h, w, 4), dtype=np.float32)
    rgba[..., :arr.shape[2]] = np.round(np.clip(arr, 0, 1) * 255) / 255
    im = bpy.data.images.new('_kz_save', w, h, alpha=alpha, float_buffer=False)
    im.colorspace_settings.name = 'Non-Color'
    if alpha:
        im.alpha_mode = 'CHANNEL_PACKED'
    im.pixels.foreach_set(rgba.ravel())
    s = bpy.context.scene
    s.view_settings.view_transform = 'Standard'
    s.render.image_settings.file_format = 'TIFF'
    s.render.image_settings.color_mode = 'RGBA' if alpha else 'RGB'
    s.render.image_settings.color_depth = '8'
    s.render.image_settings.tiff_codec = 'LZW'
    im.save_render(path, scene=s)
    bpy.data.images.remove(im)
    print('wrote', path, flush=True)


def bake_piece(piece, lod, out_dir):
    sc = bpy.context.scene
    try:
        sc.render.engine = 'CYCLES'
    except TypeError:
        pass
    sc.cycles.samples = 8
    vis = visible_faces(piece, lod)
    dens = add_atlas(lod, vis)
    set_mask_colours(piece, lod)
    hp = make_hp(piece, lod, vis)
    nrm = _bake_target(lod, hp, 'NORMAL', NMO_RES, (0.5, 0.5, 1.0, 1.0), True, normal_space='TANGENT', normal_r='POS_X',
                       normal_g='NEG_Y', normal_b='POS_Z', cage_extrusion=CAGE, max_ray_distance=RAY)
    nx, ny = nrm[..., 0] * 2 - 1, nrm[..., 1] * 2 - 1
    rad = np.hypot(nx, ny)
    k = np.minimum(1.0, 0.85 / np.maximum(rad, 1e-6))
    nmo = np.zeros((NMO_RES, NMO_RES, 4), dtype=np.float32)
    nmo[..., 0] = 0.5 + 0.5 * nx * k
    nmo[..., 1] = 0.5 + 0.5 * ny * k
    tilt = float(np.degrees(np.arcsin(np.clip(rad, 0, 1))).mean())
    hp_ao_material(hp)
    sc.cycles.samples = 16
    ao = _bake_target(lod, hp, 'EMIT', NMO_RES, (1.0, 1.0, 1.0, 1.0), True, cage_extrusion=CAGE, max_ray_distance=RAY)
    nmo[..., 3] = 0.35 + 0.65 * np.clip(ao[..., 0], 0, 1) ** 2.2     # the cups and cobble feet read dark
    msk = _bake_target(lod, hp, 'EMIT', MASK_RES, (0.0, 0.0, 0.0, 1.0), False)
    if getattr(piece, 'ao_mul', None):
        for i, c in enumerate(lod.data.color_attributes['KMask'].data):
            a = piece.ao_mul(lod.data.vertices[lod.data.loops[i].vertex_index].co)
            c.color = (a, a, a, 1.0)
        nmo[..., 3] *= _bake_target(lod, hp, 'EMIT', NMO_RES, (1.0, 1.0, 1.0, 1.0), False)[..., 0]
    if getattr(piece, 'ao_fade', None):                                # (z where the sky light is full, z where it is gone)
        z1, z0 = piece.ao_fade
        cols = lod.data.color_attributes['KMask'].data
        uvz = np.zeros(len(lod.data.loops), dtype=np.float32)
        for l in lod.data.loops:
            uvz[l.index] = clamp01((lod.data.vertices[l.vertex_index].co.z - z0) / (z1 - z0)) ** 1.5
        for i, c in enumerate(cols):
            c.color = (uvz[i], uvz[i], uvz[i], 1.0)
        fade = _bake_target(lod, hp, 'EMIT', NMO_RES, (1.0, 1.0, 1.0, 1.0), False)
        nmo[..., 3] *= fade[..., 0]
    sc.cycles.samples = 1
    save_tif(nmo, os.path.join(out_dir, piece.name + '_NMO.tif'), True)
    save_tif(msk[..., :3], os.path.join(out_dir, piece.name + '_MASK.tif'), False)
    print('bake %s: atlas %.0f px/m, mean normal tilt %.1f deg, AO mean %.2f' % (piece.name, dens, tilt, float(nmo[..., 3].mean())), flush=True)
    hme = hp.data
    bpy.data.objects.remove(hp)
    bpy.data.meshes.remove(hme)
    # the engine model keeps the mask only in the texture
    for name in [a.name for a in lod.data.color_attributes]:
        lod.data.color_attributes.remove(lod.data.color_attributes[name])

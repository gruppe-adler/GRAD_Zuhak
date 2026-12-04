"""Poplar 6: render 12 real leaf sprays of the source tree into atlas cells (colour, normal, data).

Run inside Blender after p6_analyze.py. Cells and cells.json go to WORK (outside the repo); p6_textures.py packs them.
"""
import bpy
import json
import math
import os
import numpy as np
from mathutils import Vector

# 'sprays' (default): the leaf sprites all trees share, rendered from the 8 m tree.
# 'impostor': the two far views of the analysed tree, into atlas/impostor/<p6_name>.
PART = bpy.app.driver_namespace.get('p6_part', 'sprays')
NAME = bpy.app.driver_namespace.get('p6_name', 'GZ_Poplar_8m')
WORK = "C:/Users/nomisum/Documents/GZ_Poplar_work/atlas" + ("" if PART == 'sprays' else "/impostor/" + NAME)
COLS, ROWS, CELL_W, CELL_H, PAD = 4, 3, 512, 682, 8
SAMPLES = 24
TRANSLUCENT_SHARE = 0.1
os.makedirs(WORK, exist_ok=True)

d = bpy.app.driver_namespace['p6']
comp_mat = bpy.app.driver_namespace['p6']['comp_mat']
co, comp, sprays, twigs, base, parent = d['co'], d['comp'], d['sprays'], d['twigs'], d['base'], d['parent']
verts_of = d['verts_of']
loop_vert, loop_start, face_mat = d['loop_vert'], d['loop_start'], d['face_mat']
source = bpy.data.objects[d['tree']].data
loop_total = np.empty(len(source.polygons), np.int32); source.polygons.foreach_get('loop_total', loop_total)
uv = np.empty(len(source.loops) * 2, np.float32); source.uv_layers[0].data.foreach_get('uv', uv); uv = uv.reshape(-1, 2)
face_comp = comp[loop_vert[loop_start]]
face_centre = np.add.reduceat(co[loop_vert], loop_start, axis=0) / loop_total[:, None]


# ---------------------------------------------------------------- which sprays become sprites
def choose(n):
    """Sprites that differ: three small, four middle and three large sprays, each far from the others in shape."""
    def features(i):
        s = sprays[i]
        pts = np.concatenate([co[verts_of(c)] for r in s['twigs'] for c in twigs[r]['leaves']]) - s['origin']
        lean = float((pts @ s['side']).mean()) / max(s['width'], 1e-3)
        height = float(np.median(pts @ s['up'])) / max(s['length'], 1e-3)
        return np.array((2.0 * math.log(s['width'] / s['length']), 4.0 * lean, 3.0 * height))

    picks = []
    for (low, high), count in (((14, 28), 3), ((32, 48), 4), ((52, 80), 3)):
        # only sprays whose twigs sit on one thin branch
        pool = [i for i, s in enumerate(sprays) if low <= s['leaves'] <= high and comp_mat[s['branch']] in (2, 3)]
        feats = np.array([features(i) for i in pool])
        usual = np.linalg.norm(feats - np.median(feats, 0), axis=1)
        keep = usual <= np.percentile(usual, 92)  # varied, but no freaks: they would repeat all over the tree
        chosen = [int(np.where(keep)[0][np.argmin(usual[keep])])]
        while len(chosen) < count:
            dist = np.min([np.linalg.norm(feats - feats[c], axis=1) for c in chosen], axis=0)
            chosen.append(int(np.argmax(np.where(keep, dist, -1))))
        picks += [pool[c] for c in chosen]
    assert len(picks) == n
    return picks


def turned(s, roll, lean):
    """The same spray looked at from another side (roll about its axis) with the shoot leaning in the picture."""
    r, a = math.radians(roll), math.radians(lean)
    side = s['side'] * math.cos(r) + s['normal'] * math.sin(r)
    normal = np.cross(side, s['up'])
    up = s['up'] * math.cos(a) + side * math.sin(a)
    side = side * math.cos(a) - s['up'] * math.sin(a)
    return dict(s, side=side, up=up, normal=normal)


# per sprite: roll and lean (degrees), share of the yellow-green translucency photo, brightness
VARIANTS = ((0, -24, 0.06, 0.95), (50, 16, 0.18, 1.08), (-35, 34, 0.10, 1.00),
            (25, -8, 0.04, 0.88), (-60, 22, 0.14, 1.04), (40, -32, 0.09, 0.98), (-15, 8, 0.20, 1.10),
            (60, 12, 0.07, 0.93), (-45, -18, 0.12, 1.00), (15, 28, 0.15, 1.05))


def spray_faces(s):
    """Faces of a spray: its twigs, leaf stalks and leaves, without the branch they hang on.

    The branches are modelled in 3D. A stretch painted into the sprite never lines up with them, because the cards
    are tilted and rolled, and shows in game as loose sticks."""
    comps = [c for r in s['twigs'] for key in ('stems', 'stalks', 'leaves') for c in twigs[r][key]]
    return np.where(np.isin(face_comp, comps))[0], co


def sprite_object(name, s, faces, coords):
    frame = np.stack([s['side'], s['up'], s['normal']])
    loops = np.concatenate([np.arange(loop_start[f], loop_start[f] + loop_total[f]) for f in faces])
    verts, local = np.unique(loop_vert[loops], return_inverse=True)
    pos = (coords[verts] - s['origin']) @ frame.T
    polys, k = [], 0
    for f in faces:
        n = loop_total[f]
        polys.append(local[k:k + n].tolist())
        k += n
    me = bpy.data.meshes.new(name)
    me.from_pydata(pos.tolist(), [], polys)
    me.uv_layers.new(name='UVChannel_1')
    me.uv_layers[0].data.foreach_set('uv', uv[loops].ravel())
    used = sorted(set(face_mat[faces].tolist()))
    for m in used:
        me.materials.append(source.materials[m])
    me.polygons.foreach_set('material_index', np.searchsorted(used, face_mat[faces]).astype(np.int32))
    me.update()
    return bpy.data.objects.new(name, me), pos


# ---------------------------------------------------------------- pass materials
def image_node(nt, image, data=False):
    n = nt.nodes.new('ShaderNodeTexImage')
    n.image = image
    return n


def find_image(mat, ending):
    for n in mat.node_tree.nodes:
        if n.type == 'TEX_IMAGE' and n.image and n.image.name.endswith(ending):
            return n.image
    raise KeyError((mat.name, ending))


def pass_material(src, kind, share=TRANSLUCENT_SHARE, value=1.0):
    name = "p6_%s_%s" % (kind, src.name)
    old = bpy.data.materials.get(name)
    if old:
        bpy.data.materials.remove(old)
    leaf = src.name.startswith('Leaves')
    mat = src.copy()
    mat.name = name
    nt = mat.node_tree
    out = next(n for n in nt.nodes if n.type == 'OUTPUT_MATERIAL' and n.is_active_output)
    principled = next((n for n in nt.nodes if n.type == 'BSDF_PRINCIPLED'), None)
    emit = nt.nodes.new('ShaderNodeEmission')

    def math(op, a, b):
        n = nt.nodes.new('ShaderNodeMath' if op != 'VADD' else 'ShaderNodeVectorMath')
        n.operation = op if op != 'VADD' else 'ADD'
        for i, v in enumerate((a, b)):
            if hasattr(v, 'is_linked'):
                nt.links.new(v, n.inputs[i])
            else:
                n.inputs[i].default_value = v
        return n.outputs[0]

    if kind == 'albedo':
        if leaf:
            number = src.name[len('Leaves'):len('Leaves') + 2].lstrip('0')
            front = image_node(nt, find_image(src, "leaf%s diff.jpg" % number))
            back = image_node(nt, find_image(src, "leaf%s diff back.jpg" % number))
            geo = nt.nodes.new('ShaderNodeNewGeometry')
            mix = nt.nodes.new('ShaderNodeMixRGB')
            nt.links.new(geo.outputs['Backfacing'], mix.inputs['Fac'])
            nt.links.new(front.outputs['Color'], mix.inputs['Color1'])
            nt.links.new(back.outputs['Color'], mix.inputs['Color2'])
            transl = image_node(nt, find_image(src, "leaf%s transl.jpg" % number))
            warm = nt.nodes.new('ShaderNodeMixRGB')
            warm.inputs['Fac'].default_value = share
            nt.links.new(mix.outputs['Color'], warm.inputs['Color1'])
            nt.links.new(transl.outputs['Color'], warm.inputs['Color2'])
            tone = nt.nodes.new('ShaderNodeHueSaturation')
            tone.inputs['Value'].default_value = value
            nt.links.new(warm.outputs['Color'], tone.inputs['Color'])
            nt.links.new(tone.outputs['Color'], emit.inputs['Color'])
        else:
            sock = principled.inputs['Base Color']
            if sock.is_linked:
                nt.links.new(sock.links[0].from_socket, emit.inputs['Color'])
            else:
                emit.inputs['Color'].default_value = sock.default_value
    elif kind == 'normal':
        if leaf:
            number = src.name[len('Leaves'):len('Leaves') + 2].lstrip('0')
            tex = image_node(nt, find_image(src, "leaf%s normal.jpg" % number))
            tex.image.colorspace_settings.name = 'Non-Color'
            nmap = nt.nodes.new('ShaderNodeNormalMap')
            nmap.uv_map = 'UVChannel_1'
            nt.links.new(tex.outputs['Color'], nmap.inputs['Color'])
            normal = nmap.outputs['Normal']
        else:
            normal = nt.nodes.new('ShaderNodeNewGeometry').outputs['Normal']
        half = nt.nodes.new('ShaderNodeVectorMath'); half.operation = 'MULTIPLY_ADD'
        nt.links.new(normal, half.inputs[0])
        half.inputs[1].default_value = (0.5, 0.5, 0.5)
        half.inputs[2].default_value = (0.5, 0.5, 0.5)
        nt.links.new(half.outputs['Vector'], emit.inputs['Color'])
    else:  # data: R thickness (wood 1), G roughness, B ambient occlusion
        comb = nt.nodes.new('ShaderNodeCombineColor')
        comb.inputs[0].default_value = 0.0 if leaf else 1.0
        if leaf:
            number = src.name[len('Leaves'):len('Leaves') + 2].lstrip('0')
            gloss = image_node(nt, find_image(src, "leaf%s gloss.jpg" % number))
            gloss.image.colorspace_settings.name = 'Non-Color'
            rough = math('SUBTRACT', 0.82, math('MULTIPLY', gloss.outputs['Color'], 0.45))
            nt.links.new(rough, comb.inputs[1])
        else:
            comb.inputs[1].default_value = 0.85
        ao = nt.nodes.new('ShaderNodeAmbientOcclusion')
        ao.samples = 16
        ao.inputs['Distance'].default_value = 0.08
        nt.links.new(ao.outputs['AO'], comb.inputs[2])
        nt.links.new(comb.outputs['Color'], emit.inputs['Color'])

    result = emit.outputs['Emission']
    if leaf:
        number = src.name[len('Leaves'):len('Leaves') + 2].lstrip('0')
        opacity = image_node(nt, find_image(src, "leaf%s opacity.jpg" % number))
        clear = nt.nodes.new('ShaderNodeBsdfTransparent')
        mix = nt.nodes.new('ShaderNodeMixShader')
        nt.links.new(opacity.outputs['Color'], mix.inputs['Fac'])
        nt.links.new(clear.outputs['BSDF'], mix.inputs[1])
        nt.links.new(result, mix.inputs[2])
        result = mix.outputs['Shader']
    nt.links.new(result, out.inputs['Surface'])
    return mat


# ---------------------------------------------------------------- render
scene = bpy.data.scenes.get('p6_bake') or bpy.data.scenes.new('p6_bake')
for o in list(scene.collection.objects):
    bpy.data.objects.remove(o)
scene.render.engine = 'CYCLES'
scene.cycles.samples = SAMPLES
scene.cycles.use_denoising = False
scene.cycles.transparent_max_bounces = 64
scene.cycles.device = bpy.context.scene.cycles.device
scene.render.film_transparent = True
scene.render.resolution_x, scene.render.resolution_y = CELL_W, CELL_H
scene.render.resolution_percentage = 100
scene.render.image_settings.file_format = 'PNG'
scene.render.image_settings.color_mode = 'RGBA'
scene.render.dither_intensity = 0.0
cam = bpy.data.cameras.new('p6_cam')
cam.type = 'ORTHO'
cam_obj = bpy.data.objects.new('p6_cam', cam)
scene.collection.objects.link(cam_obj)
scene.camera = cam_obj

foot = co[co[:, 2] < co[:, 2].min() + 0.05].mean(0)
tree_origin = np.array((foot[0], foot[1], co[:, 2].min()))
jobs = []
if PART == 'sprays':
    assert d['tree'] == 'Poplar V6_8m', 'the shared sprites come from the 8 m tree'
    jobs = [(i, sprays[i], 'spray') for i in choose(COLS * ROWS - 2)]
else:
    for side, normal in (((1, 0, 0), (0, -1, 0)), ((0, 1, 0), (1, 0, 0))):
        jobs.append((-1, {'origin': tree_origin, 'side': np.array(side, float), 'up': np.array((0, 0, 1.0)),
                          'normal': np.array(normal, float), 'leaves': 0, 'length': 1.0, 'width': 1.0}, 'impostor'))

cells = []
for index, (spray_id, s, role) in enumerate(jobs):
    faces, coords = spray_faces(s) if role == 'spray' else (np.arange(len(source.polygons)), co)
    share, value = TRANSLUCENT_SHARE, 1.0
    if role == 'spray':
        roll, lean, share, value = VARIANTS[index]
        s = turned(s, roll, lean)
    ob, pos = sprite_object("p6_sprite_%02d" % index, s, faces, coords)
    scene.collection.objects.link(ob)
    lo, hi = pos.min(0), pos.max(0)
    # world height of one cell, so that the sprite fits with PAD pixels around it
    height = max((hi[1] - lo[1]) * CELL_H / (CELL_H - 2 * PAD), (hi[0] - lo[0]) * CELL_H / (CELL_W - 2 * PAD))
    px = CELL_H / height
    cx, cy = (lo[0] + hi[0]) / 2, (lo[1] + hi[1]) / 2
    cam.ortho_scale = float(height)
    cam_obj.location = (float(cx), float(cy), float(hi[2]) + 1.0)
    originals = [slot.material for slot in ob.material_slots]
    for kind in ('albedo', 'normal', 'data'):
        for i, src in enumerate(originals):
            ob.material_slots[i].material = pass_material(src, kind, share, value)
        scene.view_settings.view_transform = 'Standard' if kind == 'albedo' else 'Raw'
        scene.view_settings.look = 'None'
        scene.view_settings.exposure, scene.view_settings.gamma = 0.0, 1.0
        scene.render.filepath = "%s/cell%02d_%s.png" % (WORK, index, kind)
        bpy.ops.render.render(write_still=True, scene=scene.name)
    w_px, h_px = (hi[0] - lo[0]) * px, (hi[1] - lo[1]) * px
    if role == 'impostor':  # p6_textures.py whitens the bare trunk up to here
        extra = {'crown_base': float(np.percentile([p['origin'][2] - tree_origin[2] for p in sprays], 1))}
    else:
        extra = {}
    cells.append({**extra,
        'index': index, 'role': role, 'side': list(map(float, s['side'])), 'col': index % COLS, 'row': index // COLS, 'spray': spray_id, 'leaves': s['leaves'],
        # sprite rectangle in the spray frame (metres, x = side, y = up) and inside its cell (pixels, from top left)
        'x0': float(lo[0]), 'x1': float(hi[0]), 'y0': float(lo[1]), 'y1': float(hi[1]),
        'px0': float((CELL_W - w_px) / 2), 'px1': float((CELL_W + w_px) / 2),
        'py0': float((CELL_H - h_px) / 2), 'py1': float((CELL_H + h_px) / 2),
        'length': float(hi[1] - min(lo[1], 0.0)), 'width': float(hi[0] - lo[0]), 'pixels_per_metre': float(px)})
    me_done = ob.data
    bpy.data.objects.remove(ob)
    bpy.data.meshes.remove(me_done)

json.dump({'cell_w': CELL_W, 'cell_h': CELL_H, 'cols': COLS, 'rows': ROWS, 'tree': d['tree'], 'cells': cells},
          open(WORK + "/cells.json", "w"), indent=1)
ppm = [c['pixels_per_metre'] for c in cells]
print('baked', len(cells), 'sprites; pixels per metre %.0f-%.0f' % (min(ppm), max(ppm)),
      'leaves', [c['leaves'] for c in cells])

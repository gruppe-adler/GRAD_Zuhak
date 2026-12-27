"""Tunnel entries that start inside a cliff and go down under the ground: TT_Entry_Cliff (walk), TT_C_Entry_Cliff (crouch),
TT_P_Entry_Cliff (prone). Uses the current builder of the kit (tunnelkit_build_clear.py) for the joint rings,
noise, UVs and export. Pivot: floor centre of the mouth, at ground level; the passage runs +Y (Blender), down a ramp,
and ends level with the socket "1" below the ground.

  blender --factory-startup -b -P Docs/blender/tunnelkit_build_cliff_entry.py -- <out folder>
"""
import bpy, bmesh, json, math, os, sys
from mathutils import Vector
from mathutils.bvhtree import BVHTree

HERE = os.path.dirname(os.path.abspath(__file__))
OUT_DIR = sys.argv[sys.argv.index('--') + 1]

# the kit's current builder ("clear"): the joint rings, sleeves, noise, UVs and export of every TT piece in Assets
kit = {'__name__': 'cl', 'CL_NORUN': True}
exec(compile(open(os.path.join(HERE, 'tunnelkit_build_clear.py'), encoding='utf-8').read(), 'cl', 'exec'), kit)
kit['OUT'] = OUT_DIR

MOUTH_OUT = 0.14    # the mouth is this much wider and higher than the ring: more than the rock opening (6 cm over the ring),
                    # so the rock rim hides the end face and the first stretch of wall shows the cliff's own rock
DEEP = 4.0          # from here on the passage uses a second earth slot, assigned to the material that takes no sky light:
                    # past the first metres a gap between dark probes can then not show up as a glowing band
# the cliff's floor lies 6 cm under the pivot: the passage floor starts below it and rises to 0, so no step (and no end face
# of the shell) shows at the mouth
MOUTH_DROP = 0.09
DROP_RUN = 0.45
# since 2026-12-26 (cliffs/prep_entry_cliff_dug.py) the first 2 m are the cliff's own rock, the mesh starts behind its rim
START = {'S': 2.05, 'C': 2.05, 'P': 2.05}
CURRENT = {'start': 0.0}
RIM_OUT = 0.20      # the mesh's front is this much wider than the ring: its rock rim is uneven (up to 0.17 m over the ring)
_finish = kit['finish']


def finish_deep(piece, *args, **kwargs):
    objs = _finish(piece, *args, **kwargs)
    me = objs[0].data
    earth = next(i for i, m in enumerate(me.materials) if m.name == 'TT_Earth')
    deep = bpy.data.materials.get('TT_Earth_Deep') or bpy.data.materials.new('TT_Earth_Deep')
    me.materials.append(deep)
    ground = next(i for i, m in enumerate(me.materials) if m.name == 'TT_Ground')
    colour = me.color_attributes['Col']
    for f in me.polygons:
        if f.material_index == earth and f.center.y > DEEP:
            f.material_index = len(me.materials) - 1
        # the cut end of the shell at the mouth: terrain material glows pale inside the cliff, use the mouth's rock
        elif f.material_index == ground and f.center.y < CURRENT['start'] + 0.02 and f.normal.y < -0.9:
            f.material_index = earth
            for k in f.loop_indices:
                colour.data[k].color = (*kit['EARTH_COL'][:3], kit['EARTH_COL'][3])
    return objs


kit['finish'] = finish_deep

# size: (socket floor below the mouth floor, length of the ramp). The drop puts about 1 m of earth over the next piece;
# the steepest part stays at 22 degrees or less
RAMP = {'S': (4.0, 10.5), 'C': (3.5, 9.5), 'P': (2.9, 8.0)}
NAME = {'S': 'TT_Entry_Cliff', 'C': 'TT_C_Entry_Cliff', 'P': 'TT_P_Entry_Cliff'}
LEAD = 1.0          # flat from the mouth to the ramp
TAIL = 1.5          # flat before the socket
EASE = 0.9          # length of the ramp's soft ends


def floor_z(y, drop, run):
    """Level lead-in, a ramp with eased ends and a straight middle, level tail"""
    t = min(max(y - LEAD, 0.0), run)
    slope = drop / (run - EASE)
    if t < EASE:
        return -slope * t * t / (2 * EASE)
    if t > run - EASE:
        rest = run - t
        return -drop + slope * rest * rest / (2 * EASE)
    return -slope * (t - EASE / 2)


def path(fam, step=0.25):
    drop, run = RAMP[fam]
    total = LEAD + run + TAIL
    n = math.ceil(total / step)
    return [(Vector((0, total * i / n, floor_z(total * i / n, drop, run))), Vector((0, 1, 0))) for i in range(n + 1)]


def build(fam):
    """The mouth has exactly the joint ring (small: easy to hide), the passage behind it is a little wider"""
    mk, smooth, c = kit['mk_profile'], kit['smooth'], kit['CLASSES'][fam]
    p = kit['Piece'](NAME[fam], fam)
    start = CURRENT['start'] = START[fam]
    samples = path(fam)
    total = samples[-1][0].y
    if start:
        first = Vector((0, start, floor_z(start, *RAMP[fam])))
        samples = [(first, Vector((0, 1, 0)))] + [q for q in samples if q[0].y > start + 0.1]
    inners = []
    for pos, _ in samples:
        y = pos.y - start
        e = min(y, total - pos.y)
        k = smooth(min(max((e - 0.5) / 1.0, 0.0), 1.0))
        H = c['H']
        if fam == 'S':                                  # the walk height rule: 2.32 within 0.5 m of the joint
            H += smooth(min(max((total - pos.y) / 0.5, 0.0), 1.0)) * smooth(min(max(y / 0.5, 0.0), 1.0)) * 0.12
        # behind a rock rim it narrows gradually over 2.4 m (a short step looks like a door frame); without one: full up to 0.9 m, gone at 1.5 m
        wide = RIM_OUT * smooth(min(max((2.6 - y) / 2.4, 0.0), 1.0)) if start else MOUTH_OUT * smooth(min(max((1.5 - y) / 0.6, 0.0), 1.0))
        drop = MOUTH_DROP * (1.0 - smooth(min(max(y / DROP_RUN, 0.0), 1.0)))
        pos.z -= drop                                                              # the floor only: the crown stays
        inners.append(mk(c['hw'] + max(0.10 * k, wide), H + wide + drop, c['r']))
    outers = [kit['offset'](q, kit['SHELL']) for q in inners]
    # tunnel UVs, the joint at texture 0
    kit['sweep'](p.bm, samples, inners, outers, mat=kit['MAT_EARTH'], us=[pos.y - total for pos, _ in samples])
    p.fades.append((samples[0][0].copy() if start else Vector((0, 0, 0)), Vector((0, -1, 0))))
    p.socket(samples[-1][0], samples[-1][1])
    return p


def check(fam):
    """Re-reads the export: closed, and the clear size all the way (rays from the middle of the passage)"""
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.fbx(filepath=os.path.join(OUT_DIR, NAME[fam] + '.fbx'))
    ob = bpy.data.objects[NAME[fam] + '_LOD0']
    bm = bmesh.new()
    bm.from_mesh(ob.data)
    bm.transform(ob.matrix_world)
    open_edges = sum(1 for e in bm.edges if len(e.link_faces) != 2)
    tree = BVHTree.FromBMesh(bm)
    c = kit['CLASSES'][fam]
    low_h, low_w = 99.0, 99.0
    for pos, _ in [q for q in path(fam, step=0.1)[2:-2] if q[0].y > START[fam] + 0.15]:
        for dx in (-0.25, 0.0, 0.25):
            start = pos + Vector((dx, 0, c['H'] * 0.45))
            up, down = tree.ray_cast(start, Vector((0, 0, 1)))[3], tree.ray_cast(start, Vector((0, 0, -1)))[3]
            low_h = min(low_h, up + down)
        start = pos + Vector((0, 0, c['H'] * 0.45))
        low_w = min(low_w, tree.ray_cast(start, Vector((1, 0, 0)))[3] + tree.ray_cast(start, Vector((-1, 0, 0)))[3])
    print('PIECE', json.dumps(dict(name=NAME[fam], tris=len(ob.data.polygons), open_edges=open_edges, min_height=round(low_h, 3),
                                   min_width=round(low_w, 3), ring=[2 * c['hw'], c['H']],
                                   materials=[m.name for m in ob.data.materials])))


def main():
    os.makedirs(OUT_DIR, exist_ok=True)
    for fam in ('S', 'C', 'P'):
        kit['export'](build(fam))
    for fam in ('S', 'C', 'P'):
        check(fam)


if __name__ == '__main__':
    main()

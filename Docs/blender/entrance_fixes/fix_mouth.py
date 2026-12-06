"""The horizontal mouths (TT_Entry_Horizontal and its C / P sizes): the straight edge between the terrain surface round the
mouth and the dug soil inside becomes a 0.45 m ramp. The first strip of the inside gets its own slot (TT_Mouth) with a
terrain-object material: vertex red 0 = the terrain's surface (as the rim), 1 = the entry's own soil (same texture, tint and
tiling as TT_Earth_Entrance). Visual mesh only: no vertex moves, the collider is untouched.
    blender --factory-startup -b --python fix_mouth.py      -> staging"""
import bpy, os, sys
from mathutils import Vector
from mathutils.kdtree import KDTree

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from lib import *

RAMP = 0.45
NAMES = ['TT_Entry_Horizontal', 'TT_C_Entry_Horizontal', 'TT_P_Entry_Horizontal']
EMAT = 'Assets/Tunnels/TT/Data/TT_Ground_Mouth.emat'
TEXT = '''MatTerrainObject : "{003244BB00581E06}Common/Materials/default_MatTerrainObj_TerrShadows.emat" {
 Color 0.8 0.68 0.54 1
 BCRMap "{4633A465D4B012AE}Assets/Tunnels/TT/Support/Textures/TT_Sup_Wall_BCR.edds"
 NMOMap "{6FBB352C15E3D3B9}Assets/Tunnels/TT/Support/Textures/TT_Sup_Wall_NMO.edds"
 MetalnessScale 0
 GlobalMapsUVTransform MatUVTransform "{%s}" {
  TilingU 24
  TilingV 24
 }
 ClutterThresholdAngle 0
 MaterialBlendUseVertexColor R
 MaterialBlendUseTerrainDistance 0
 UseOnTerrainHeightmapShadows 1
}
''' % guid(EMAT + '.uv')


def smooth(t):
    t = max(0.0, min(1.0, t))
    return t * t * (3 - 2 * t)


write_text(stage(EMAT), TEXT)
write_text(stage(EMAT + '.meta'), resource_meta(EMAT, 'EMATResourceClass'))

for name in NAMES:
    rel = 'Assets/Tunnels/TT/%s.fbx' % name
    objs = load_fbx(bpy, src(rel))
    o = next(o for o in objs if o.type == 'MESH' and o.name.endswith('_LOD0'))
    me, M = o.data, o.matrix_world
    names = [m.name for m in me.materials]
    earth, ground = names.index('TT_Earth'), names.index('TT_Ground')
    V = [M @ v.co for v in me.vertices]
    kinds = {}
    for p in me.polygons:
        for v in p.vertices:
            kinds.setdefault(v, set()).add(p.material_index)
    # the rim: points shared by dug soil and terrain surface at the mouth (the mouth leans back to y ~0.5; the joint is at y 5)
    rim = [v for v, k in kinds.items() if earth in k and ground in k and V[v].y < 1.2]
    rim_edges = [(a, b) for a, b in me.edge_keys if a in set(rim) and b in set(rim)]
    pts = [V[v] for v in rim] + [V[a].lerp(V[b], t / 6) for a, b in rim_edges for t in range(1, 6)]
    kd = KDTree(len(pts))
    for i, p in enumerate(pts):
        kd.insert(p, i)
    kd.balance()
    dist = [kd.find(p)[2] for p in V]
    mouth = bpy.data.materials.new('TT_Mouth')
    me.materials.append(mouth)
    slot = len(me.materials) - 1
    col = me.color_attributes['Col']
    n = 0
    for p in me.polygons:
        if p.material_index != earth or min(dist[v] for v in p.vertices) >= RAMP:
            continue
        if (M @ p.center).y > 1.8:
            continue
        p.material_index = slot
        n += 1
        for l in p.loop_indices:
            red = smooth(dist[me.loops[l].vertex_index] / RAMP)
            col.data[l if col.domain == 'CORNER' else me.loops[l].vertex_index].color_srgb = (red, 1.0, 1.0, 1.0)
    tris = {}
    for p in me.polygons:
        k = me.materials[p.material_index].name
        tris[k] = tris.get(k, 0) + len(p.vertices) - 2
    print('MOUTH %s: rim points %d (y %.2f..%.2f, up to z %.2f), faces in the ramp %d, colour layer %s %s; slots %s' %
          (name, len(rim), min(V[v].y for v in rim), max(V[v].y for v in rim), max(V[v].z for v in rim), n, col.data_type, col.domain, tris), flush=True)
    export_fbx(bpy, stage(rel))
    meta_rel = 'Assets/Tunnels/TT/%s.xob.meta' % name
    meta = open(src(meta_rel), encoding='utf-8').read()
    if 'SourceMaterial "TT_Mouth"' not in meta:
        entry = ('    MaterialAssignClass "{%s}" {\n     SourceMaterial "TT_Mouth"\n     AssignedMaterial "{%s}%s"\n    }\n'
                 % (guid(name + '.slot.TT_Mouth'), guid(EMAT), EMAT))
        assert '   }\n   MeshParams {' in meta, meta_rel
        meta = meta.replace('   }\n   MeshParams {', entry + '   }\n   MeshParams {', 1)
    write_text(stage(meta_rel), meta)

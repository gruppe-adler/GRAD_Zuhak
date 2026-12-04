"""Poplar 6: write a new source tree from parts of an analysed one (shared by p6_grow.py and p6_variants.py)."""
import bpy
import numpy as np


class Source:
    """The faces of an analysed source tree (driver_namespace['p6']), to be picked by connected component."""

    def __init__(self, d):
        me = bpy.data.objects[d['tree']].data
        self.materials = list(me.materials)
        self.uv_name = me.uv_layers[0].name
        self.loop_vert, self.loop_start, self.face_mat = d['loop_vert'], d['loop_start'], d['face_mat']
        self.loop_total = np.empty(len(me.polygons), np.int32); me.polygons.foreach_get('loop_total', self.loop_total)
        uv = np.empty(len(me.loops) * 2, np.float32); me.uv_layers[0].data.foreach_get('uv', uv)
        self.uv = uv.reshape(-1, 2)
        self.vertex_count = len(d['co'])
        comp = d['comp']
        face_comp = comp[self.loop_vert[self.loop_start]]
        self.order = np.argsort(face_comp, kind='stable')
        self.start = np.searchsorted(face_comp[self.order], np.arange(comp.max() + 2))

    def faces_of(self, components):
        return np.concatenate([self.order[self.start[c]:self.start[c + 1]] for c in components])


def assemble(source, name, parts, uv_edit=None):
    """parts: list of (faces, vertex ids, new positions of those vertices). uv_edit(materials per loop, uv) may
    change the copied UVs in place. Returns the new object, hidden in the viewport."""
    positions, corners, starts, materials, uvs = [], [], [], [], []
    offset = loop_offset = 0
    remap = np.empty(source.vertex_count, np.int64)
    for faces, ids, pos in parts:
        remap[ids] = np.arange(len(ids)) + offset
        totals = source.loop_total[faces]
        local_start = np.concatenate([[0], np.cumsum(totals)[:-1]])
        loops = np.repeat(source.loop_start[faces] - local_start, totals) + np.arange(totals.sum())
        positions.append(pos)
        corners.append(remap[source.loop_vert[loops]])
        starts.append(local_start + loop_offset)
        materials.append(source.face_mat[faces])
        part_uv = source.uv[loops].copy()
        if uv_edit:
            uv_edit(np.repeat(source.face_mat[faces], totals), part_uv)
        uvs.append(part_uv)
        offset += len(ids)
        loop_offset += int(totals.sum())

    old = bpy.data.objects.get(name)
    if old:
        bpy.data.objects.remove(old)
    old = bpy.data.meshes.get(name)
    if old:
        bpy.data.meshes.remove(old)
    new = bpy.data.meshes.new(name)
    positions = np.concatenate(positions).astype(np.float32)
    corners = np.concatenate(corners).astype(np.int32)
    starts = np.concatenate(starts).astype(np.int32)
    new.vertices.add(len(positions)); new.vertices.foreach_set('co', positions.ravel())
    new.loops.add(len(corners)); new.loops.foreach_set('vertex_index', corners)
    new.polygons.add(len(starts)); new.polygons.foreach_set('loop_start', starts)
    for material in source.materials:
        new.materials.append(material)
    new.polygons.foreach_set('material_index', np.concatenate(materials).astype(np.int32))
    new.uv_layers.new(name=source.uv_name)
    new.uv_layers[0].data.foreach_set('uv', np.concatenate(uvs).astype(np.float32).ravel())
    new.update(calc_edges=True)
    obj = bpy.data.objects.new(name, new)
    bpy.data.scenes['Scene'].collection.objects.link(obj)
    obj.hide_set(False)
    obj.hide_viewport = True
    return obj


def thin_evenly(d, comp_mat, share, seed):
    """Every branch keeps its share of twigs, spread along it. For strong thinning, where removing whole branches
    leaves a lumpy crown and naked limbs. A branch left without twigs goes too."""
    twigs = d['twigs']
    by_branch = {}
    for r in twigs:
        by_branch.setdefault(d['parent'][r], []).append(r)
    rng = np.random.default_rng(seed)
    gone, keep = set(), []
    for b, members in by_branch.items():
        n = int(share * len(members) + rng.random())
        if n == 0:
            if comp_mat[b] in (2, 3):
                gone.add(int(b))
            continue
        members = sorted(members, key=lambda r: float(d['base'][r][2]))
        picks = np.linspace(0, len(members) - 1, n).round().astype(int) if n > 1 else [len(members) - 1]
        keep += [members[i] for i in sorted(set(picks))]
    return gone, keep

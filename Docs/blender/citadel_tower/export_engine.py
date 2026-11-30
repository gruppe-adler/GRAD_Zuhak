"""Engine export of CitadelTower_01: LOD chain, colliders, FBX, walk-through check.

    blender --factory-startup -b CitadelTower_01.blend --python export_engine.py -- <work_dir>

Reads the finished game meshes (build_photoreal.py) and writes Prefabs/Structures/CitadelTower_01/CitadelTower_01.fbx
plus CitadelTower_01_export_report.json. Then run write_wb.py for materials, metas and the prefab.
The tower is turned 180 degrees so that the entrance faces +Y in Blender = +Z in Enfusion.
"""
import bpy, bmesh, json, math, os, sys
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree

NAME = "CitadelTower_01"
HERE = os.path.dirname(os.path.abspath(__file__))
DEST = os.path.normpath(os.path.join(HERE, "..", "..", "..", "Prefabs", "Structures", NAME))
LOD_TRIS = (None, 98000, 49000, 24000, 12000, 6000, 3000, 1500)
USAGE = "BuildingFireView"
# Workbench stores a section's triangle count in 16 bits: above 65535 it wraps and the section is lit wrongly.
SECTION_LIMIT = 65000
WALL_SECTORS = (NAME + "_Wall", NAME + "_WallB", NAME + "_WallC")
WALL_COLLIDER_TRIS, BASE_COLLIDER_TRIS = 10000, 5000

work = sys.argv[sys.argv.index("--") + 1]
scene = bpy.data.scenes[NAME]
bpy.context.window.scene = scene


def activate(o):
    bpy.ops.object.select_all(action='DESELECT')
    o.select_set(True)
    bpy.context.view_layer.objects.active = o


def tris(o):
    o.data.calc_loop_triangles()
    return len(o.data.loop_triangles)


def copy(src, name):
    o = src.copy()
    o.data = src.data.copy()
    o.name = o.data.name = name
    scene.collection.objects.link(o)
    return o


def modifier(o, kind, **settings):
    m = o.modifiers.new("m", kind)
    for key, value in settings.items():
        setattr(m, key, value)
    activate(o)
    bpy.ops.object.modifier_apply(modifier=m.name)


def decimate(o, target):
    if tris(o) > target:
        modifier(o, 'DECIMATE', ratio=target / tris(o), use_collapse_triangulate=True)


def material(name):
    return bpy.data.materials.get(name) or bpy.data.materials.new(name)


# ---------------------------------------------------------------- source meshes
wall, base, wood = (scene.objects[NAME + s] for s in ("_Wall", "_Base", "_Wood"))
turn = Matrix.Rotation(math.pi, 4, 'Z')
for o in (wall, base, wood):
    assert o.matrix_world.is_identity or o.matrix_world == Matrix.Identity(4), o.name
    o.data.transform(turn)
    me = o.data
    me.validate()                      # decimation leaves a few doubled faces
    assert len(me.uv_layers) == 1, (o.name, len(me.uv_layers))
    me.uv_layers[0].name = "UVMap"
    for a in list(me.color_attributes):
        me.color_attributes.remove(a)
    colour = me.color_attributes.new("Col", 'BYTE_COLOR', 'CORNER')     # MatPBRMulti multiplies by it
    colour.data.foreach_set("color", [1.0] * (len(me.loops) * 4))
for o, names in ((wall, ("Wall",)), (base, ("Base",)), (wood, ("Bark", "WoodEnd"))):
    for slot, short in enumerate(names):
        want = NAME + "_" + short
        current = o.data.materials[slot]
        if current.name != want:
            current.name = want

# ---------------------------------------------------------------- LOD chain
parts = [copy(o, "part") for o in (wall, base, wood)]
bpy.ops.object.select_all(action='DESELECT')
for p in parts:
    p.select_set(True)
bpy.context.view_layer.objects.active = parts[0]
bpy.ops.object.join()
lod0 = parts[0]
lod0.name = lod0.data.name = NAME + "_LOD0"
modifier(lod0, 'TRIANGULATE')           # Enfusion wants triangles (the beams are quads)
# the wall in three sectors around the tower, one material each (WallB/C inherit the Wall emat)
me = lod0.data
slot = [m.name for m in me.materials].index(WALL_SECTORS[0])
wall_faces = sorted((p for p in me.polygons if p.material_index == slot),
                    key=lambda p: math.atan2(p.center.y, p.center.x))
extra = []
for name in WALL_SECTORS[1:]:
    me.materials.append(material(name))
    extra.append(len(me.materials) - 1)
third = math.ceil(len(wall_faces) / 3)
for i, p in enumerate(wall_faces):
    p.material_index = (slot, *extra)[i // third]
lods = [lod0]
for i, target in enumerate(LOD_TRIS[1:], 1):
    o = copy(lods[-1], "%s_LOD%d" % (NAME, i))
    decimate(o, target)
    lods.append(o)
print("EX lods", [tris(o) for o in lods])


def sections(o):
    """(triangles, split vertices) per material, which is how the engine cuts the mesh."""
    me = o.data
    uv = me.uv_layers[0].data
    out = {}
    for p in me.polygons:
        entry = out.setdefault(me.materials[p.material_index].name, [0, set()])
        entry[0] += 1
        for li in p.loop_indices:
            entry[1].add((me.loops[li].vertex_index, round(uv[li].uv.x, 5), round(uv[li].uv.y, 5),
                          tuple(round(c, 2) for c in me.corner_normals[li].vector)))
    return {k: (count, len(verts)) for k, (count, verts) in out.items()}


section_report = {o.name: sections(o) for o in lods}
for lod_name, parts_ in section_report.items():
    for mat_name, (t, v) in parts_.items():
        assert t <= SECTION_LIMIT and v <= SECTION_LIMIT, (lod_name, mat_name, t, v)
print("EX sections LOD0", section_report[NAME + "_LOD0"])


# ---------------------------------------------------------------- colliders
def clean_trimesh(o):
    """Closed, manifold, triangles only (a trimesh does not collide from behind)."""
    bm = bmesh.new()
    bm.from_mesh(o.data)
    bmesh.ops.dissolve_degenerate(bm, dist=1e-4, edges=bm.edges[:])
    bmesh.ops.triangulate(bm, faces=bm.faces[:])
    for _ in range(6):
        bad = [e for e in bm.edges if not e.is_manifold]
        if not bad:
            break
        verts = {v for e in bad for v in e.verts}
        bmesh.ops.delete(bm, geom=list({f for v in verts for f in v.link_faces}), context='FACES')
        bmesh.ops.delete(bm, geom=[e for e in bm.edges if not e.link_faces], context='EDGES')
        bmesh.ops.delete(bm, geom=[v for v in bm.verts if not v.link_faces], context='VERTS')
        bmesh.ops.holes_fill(bm, edges=[e for e in bm.edges if e.is_boundary], sides=0)
        bmesh.ops.triangulate(bm, faces=bm.faces[:])
    # drop crumbs the voxel remesh left floating
    seen, crumbs = set(), []
    for f in bm.faces:
        if f in seen:
            continue
        island, stack = [f], [f]
        seen.add(f)
        while stack:
            for e in stack.pop().edges:
                for g in e.link_faces:
                    if g not in seen:
                        seen.add(g)
                        island.append(g)
                        stack.append(g)
        if len(island) < 60:
            crumbs.extend(island)
    if crumbs:
        bmesh.ops.delete(bm, geom=crumbs, context='FACES')
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    stats = dict(tris=len(bm.faces), open_edges=sum(e.is_boundary for e in bm.edges),
                 nonmanifold_edges=sum(not e.is_manifold for e in bm.edges), removed_crumb_tris=len(crumbs))
    bm.to_mesh(o.data)
    bm.free()
    return stats


def strip(o, surface):
    me = o.data
    for a in list(me.color_attributes):
        me.color_attributes.remove(a)
    while me.uv_layers:
        me.uv_layers.remove(me.uv_layers[0])
    me.materials.clear()
    me.materials.append(material(surface))
    o["usage"] = USAGE


stats, colliders = {}, []
for src, short, voxel, smooth, target in ((wall, "Wall", 0.065, 4, WALL_COLLIDER_TRIS),
                                          (base, "Base", 0.11, 6, BASE_COLLIDER_TRIS)):
    o = copy(src, "UTM_%s_%s" % (NAME, short))
    modifier(o, 'REMESH', mode='VOXEL', voxel_size=voxel)
    modifier(o, 'SMOOTH', factor=0.5, iterations=smooth)
    decimate(o, target)
    stats[o.name] = clean_trimesh(o)
    bvh = BVHTree.FromObject(src, bpy.context.evaluated_depsgraph_get())
    dev = sorted(bvh.find_nearest(v.co)[3] for v in o.data.vertices)
    stats[o.name]["deviation_m"] = dict(mean=round(sum(dev) / len(dev), 3), p95=round(dev[int(len(dev) * 0.95)], 3))
    strip(o, "Stone")
    colliders.append(o)

# one eight-sided convex prism per beam
per_beam = len(wood.data.vertices) // 9
ring = 20
for beam in range(9):
    vs = [wood.data.vertices[i].co.copy() for i in range(beam * per_beam, (beam + 1) * per_beam)]
    tip = vs[-1]
    root = sum(vs[:ring], Vector()) / ring
    axis = (tip - root).normalized()
    radius = sum(((v - root) - axis * (v - root).dot(axis)).length for v in vs[:ring]) / ring * 0.97
    side = axis.orthogonal().normalized()
    up = axis.cross(side)
    bm = bmesh.new()
    loops = []
    for end in (root, tip):
        loops.append([bm.verts.new(end + (side * math.cos(i * math.pi / 4) + up * math.sin(i * math.pi / 4)) * radius)
                      for i in range(8)])
    bm.faces.new(loops[0][::-1])
    bm.faces.new(loops[1])
    for i in range(8):
        j = (i + 1) % 8
        bm.faces.new((loops[0][i], loops[0][j], loops[1][j], loops[1][i]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    bmesh.ops.triangulate(bm, faces=bm.faces[:])
    name = "UCX_%s_Beam%02d" % (NAME, beam)
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    o = bpy.data.objects.new(name, me)
    scene.collection.objects.link(o)
    strip(o, "Wood")
    colliders.append(o)
print("EX colliders", json.dumps(stats))


# ---------------------------------------------------------------- can a soldier walk in?
def walk_check():
    verts, polys = [], []
    for o in colliders:
        n = len(verts)
        verts.extend(v.co.copy() for v in o.data.vertices)
        polys.extend([n + i for i in p.vertices] for p in o.data.polygons)
    bvh = BVHTree.FromPolygons(verts, polys)
    door_x = -(-1.00 + 0.55) / 2                       # door centre after the 180 degree turn
    path, last = [], None
    y = 7.5
    while y >= 0.0:
        best = None
        for x in [door_x + dx for dx in (-0.45, -0.3, -0.15, 0.0, 0.15, 0.3, 0.45)]:
            hit = bvh.ray_cast(Vector((x, y, 1.9)), Vector((0, 0, -1)), 8.0)
            floor = hit[0].z if hit[0] is not None else None
            if floor is None:
                continue
            clear = min(bvh.find_nearest(Vector((x, y, floor + h)))[3] for h in (0.55, 0.9, 1.3, 1.65))
            if best is None or clear > best[2]:
                best = (x, floor, clear)
        path.append((round(y, 2), best))
        y -= 0.1
    steps = [abs(b[1][1] - a[1][1]) for a, b in zip(path[:-1], path[1:]) if a[1] and b[1]]
    inside = [p for p in path if p[0] <= 5.0 and p[1]]
    return dict(floor_z_by_y={str(p[0]): round(p[1][1], 2) for p in path[::5] if p[1]},
                max_step_per_10cm_from_door_to_centre=round(max(abs(b[1][1] - a[1][1]) for a, b in
                                                             zip(inside[:-1], inside[1:])), 2),
                min_half_width_clearance_m=round(min(p[1][2] for p in inside), 2),
                narrowest_at_y=min(inside, key=lambda p: p[1][2])[0],
                max_step_whole_path=round(max(steps), 2))


walk = walk_check()
print("EX walk", json.dumps(walk))

# ---------------------------------------------------------------- export
for o in list(scene.objects):
    if o not in lods and o not in colliders:
        bpy.data.objects.remove(o)
bpy.ops.object.select_all(action='DESELECT')
for o in lods + colliders:
    o.hide_set(False)
    o.hide_render = False
    o.select_set(True)
bpy.context.view_layer.objects.active = lod0
os.makedirs(DEST, exist_ok=True)
fbx = os.path.join(DEST, NAME + ".fbx")
bpy.ops.export_scene.fbx(filepath=fbx, use_selection=True, object_types={'MESH'}, use_mesh_modifiers=True,
                         mesh_smooth_type='EDGE', add_leaf_bones=False, bake_anim=False, path_mode='AUTO',
                         use_custom_props=True)

me = lod0.data
uv = me.uv_layers[0].data
engine_verts = len({(l.vertex_index, round(uv[l.index].uv.x, 5), round(uv[l.index].uv.y, 5),
                     tuple(round(c, 2) for c in me.corner_normals[l.index].vector)) for l in me.loops})
report = dict(lods={o.name: tris(o) for o in lods}, lod0_split_vertices=engine_verts,
              lod0_materials=[m.name for m in lod0.data.materials], dimensions_m=[round(v, 2) for v in lod0.dimensions],
              colliders=stats, beam_colliders=9, walk=walk, sections=section_report)
with open(os.path.join(DEST, NAME + "_export_report.json"), "w") as f:
    json.dump(report, f, indent=1)
bpy.ops.wm.save_as_mainfile(filepath=os.path.join(work, "export.blend"), compress=False)
print("EX report", json.dumps({k: report[k] for k in ("lods", "lod0_split_vertices", "lod0_materials", "dimensions_m")}))
print("EX fbx", fbx, round(os.path.getsize(fbx) / 1e6, 1), "MB")

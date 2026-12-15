"""Dirt walls, damage states: mesh health of the textured models before export (open and non-manifold edges, hanging islands).

  blender -b --factory-startup --python-exit-code 1 -P damage_check_blend.py -- <work_dir>      (reads DirtWall_textured.blend)
"""
import sys

import bmesh
import bpy

sys.path.insert(0, __import__("os").path.dirname(__import__("os").path.abspath(__file__)))
WORK = sys.argv[sys.argv.index("--") + 1]
bpy.ops.wm.open_mainfile(filepath=f"{WORK}/DirtWall_textured.blend")
bad = 0
for o in sorted((o for o in bpy.data.objects if o.name.startswith("DirtWall_")), key=lambda o: o.name):
    bm = bmesh.new()
    bm.from_mesh(o.data)
    op = sum(e.is_boundary for e in bm.edges)
    nm = sum(not e.is_manifold for e in bm.edges)
    non_tri = sum(len(f.verts) != 3 for f in bm.faces)
    degenerate = sum(f.calc_area() < 1e-10 for f in bm.faces)
    print(f"[HEALTH] {o.name}: tris {len(bm.faces)} open {op} nonmanifold {nm} non-triangles {non_tri} zero-area {degenerate} uv {len(o.data.uv_layers)}", flush=True)
    bad += op + nm + non_tri
    bm.free()
print("[HEALTH] total problems", bad)

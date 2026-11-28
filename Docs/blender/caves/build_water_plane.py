"""Builds Assets/Tunnels/Cave/TT_Cave_WaterPlane.fbx: a 1x1 m dual-plane water mesh (no collider).
- Upper plane (z = 0.000): material slot TT_WaterSurface (assign {225D0E1BA81709F4}Terrains/Common/Water/River/UndergroundWater.emat)
- Lower plane (z = -0.015): material slot TT_WaterTint (assign TT_Cave_WaterTint.emat)
Scale the prefab in X/Z in Workbench to fit any pool, puddle, or flooded passage.
"""
import os
import bpy
import bmesh

ADDON = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", ".."))
OUT_FBX = os.path.join(ADDON, "Assets", "Tunnels", "Cave", "TT_Cave_WaterPlane.fbx")

bpy.ops.wm.read_factory_settings(use_empty=True)

bm = bmesh.new()
uv_layer = bm.loops.layers.uv.new("UVMap")

def add_quad(z, mat_idx):
    v0 = bm.verts.new((-0.5, -0.5, z))
    v1 = bm.verts.new((0.5, -0.5, z))
    v2 = bm.verts.new((0.5, 0.5, z))
    v3 = bm.verts.new((-0.5, 0.5, z))
    f = bm.faces.new((v0, v1, v2, v3))
    f.material_index = mat_idx
    f.smooth = True
    uvs = [(0.0, 0.0), (1.0, 0.0), (1.0, 1.0), (0.0, 1.0)]
    for loop, uv in zip(f.loops, uvs):
        loop[uv_layer].uv = uv

add_quad(0.0, 0)      # Upper: UndergroundWater.emat
add_quad(-0.015, 1)   # Lower: faint crystal-blueish tint

bmesh.ops.triangulate(bm, faces=bm.faces[:])
me = bpy.data.meshes.new("TT_Cave_WaterPlane_LOD0")
bm.to_mesh(me)
bm.free()

for mname in ("TT_WaterSurface", "TT_WaterTint"):
    mat = bpy.data.materials.new(mname)
    me.materials.append(mat)

obj = bpy.data.objects.new("TT_Cave_WaterPlane_LOD0", me)
bpy.context.scene.collection.objects.link(obj)
obj.select_set(True)
bpy.context.view_layer.objects.active = obj

bpy.ops.export_scene.fbx(
    filepath=OUT_FBX,
    use_selection=True,
    object_types={"MESH"},
    mesh_smooth_type="EDGE",
    add_leaf_bones=False,
    bake_anim=False,
    path_mode="AUTO",
)
print("EXPORTED", OUT_FBX)

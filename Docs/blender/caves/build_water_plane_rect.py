"""Builds Assets/Tunnels/Cave/TT_Cave_WaterPlane_Rect.fbx: a 1x6 m rectangular water mesh (no collider).
- Two planes: z = 0 slot TT_WaterSurface (TT_Cave_Water.emat: colour), z = 0.01 slot TT_WaterFlow (UndergroundWater.emat: flowing refraction)
Scale uniformly in Workbench for narrow trenches, channels, and flooded passages (1 m wide x 6 m long at scale 1).
"""
import os
import bpy
import bmesh

ADDON = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", ".."))
OUT_FBX = os.path.join(ADDON, "Assets", "Tunnels", "Cave", "TT_Cave_WaterPlane_Rect.fbx")

W, L = 1.0, 6.0

bpy.ops.wm.read_factory_settings(use_empty=True)
FLOW_Z = 0.01         # the flowing layer over the coloured one

bm = bmesh.new()
uv_layer = bm.loops.layers.uv.new("UVMap")


def add_quad(z, mat_idx):
    v0 = bm.verts.new((-W * 0.5, -L * 0.5, z))
    v1 = bm.verts.new((W * 0.5, -L * 0.5, z))
    v2 = bm.verts.new((W * 0.5, L * 0.5, z))
    v3 = bm.verts.new((-W * 0.5, L * 0.5, z))
    f = bm.faces.new((v0, v1, v2, v3))
    f.material_index = mat_idx
    f.smooth = True
    uvs = [(0.0, 0.0), (W, 0.0), (W, L), (0.0, L)]
    for loop, uv in zip(f.loops, uvs):
        loop[uv_layer].uv = uv


add_quad(0.0, 0)      # TT_WaterSurface: the colour (TT_Cave_Water.emat, still, AlphaBlend)
add_quad(FLOW_Z, 1)   # TT_WaterFlow, 1 cm above: the flowing refraction (UndergroundWater.emat, MatRiver), user 2026-12-22: "both layers"

bmesh.ops.triangulate(bm, faces=bm.faces[:])
me = bpy.data.meshes.new("TT_Cave_WaterPlane_Rect_LOD0")
bm.to_mesh(me)
bm.free()

me.materials.append(bpy.data.materials.new("TT_WaterSurface"))
me.materials.append(bpy.data.materials.new("TT_WaterFlow"))

obj = bpy.data.objects.new("TT_Cave_WaterPlane_Rect_LOD0", me)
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

"""Inspect Meshy Farewell Gate FBX + existing Gate XOB + road geometry near (1393.538, 1226.223)."""
import bpy, math, os, re, struct, json
import numpy as np
from mathutils import Vector, Matrix

HERE = os.path.dirname(os.path.abspath(__file__))
SCRATCH = os.path.join(HERE, "_scratch")
PREVIEWS = os.path.join(HERE, "previews")
os.makedirs(PREVIEWS, exist_ok=True)

ADDON = os.path.normpath(os.path.join(HERE, "..", "..", ".."))
FBX_PATH = os.path.join(SCRATCH, "meshy_src", "Meshy_AI_Farewell_Gate_20260928_texture.fbx")
TEX_PATH = os.path.join(SCRATCH, "meshy_src", "Meshy_AI_Farewell_Gate_20260928_texture.png")

# 1. Inspect existing gate_collider_manual.xob binary header / floats for bounding box clues
xob_path = os.path.join(ADDON, "Assets", "Structures", "Gate", "gate_collider_manual.xob")
if os.path.exists(xob_path):
    raw = open(xob_path, "rb").read()
    print("Existing gate_collider_manual.xob size:", len(raw))
    # Print printable ASCII strings >= 4 chars
    strings = re.findall(b"[ -~]{4,}", raw[:4096])
    print("XOB header strings:", [s.decode("ascii", "ignore") for s in strings[:30]])
    # Look for HEAD chunk or bounding box floats in first 512 bytes
    for off in range(0, min(512, len(raw) - 24), 4):
        vals = struct.unpack_from("<6f", raw, off)
        if all(-50.0 < v < 50.0 for v in vals):
            dx, dy, dz = vals[3] - vals[0], vals[4] - vals[1], vals[5] - vals[2]
            if 5.0 < dx < 40.0 and 0.5 < dy < 25.0 and 0.5 < dz < 40.0:
                print(f"  candidate bbox @{off}: min=({vals[0]:.3f},{vals[1]:.3f},{vals[2]:.3f}) max=({vals[3]:.3f},{vals[4]:.3f},{vals[5]:.3f}) span=({dx:.3f},{dy:.3f},{dz:.3f})")

# 2. Check roads.layer near gate entity (1393.538, -32.392, 1226.223)
roads_path = os.path.join(ADDON, "worlds", "gradzuhak_Layers", "roads.layer")
if os.path.exists(roads_path):
    txt = open(roads_path, encoding="utf-8", errors="ignore").read()
    # Find SplineShapeEntity / PolylineShapeEntity blocks and check world coords near (1393.5, 1226.2)
    blocks = txt.split("SplineShapeEntity")
    print("roads.layer SplineShapeEntity count:", len(blocks) - 1)
    for bi, blk in enumerate(blocks[1:], 1):
        m = re.search(r"coords\s+([-\d.]+)\s+([-\d.]+)\s+([-\d.]+)", blk[:400])
        if not m:
            continue
        ox, oy, oz = map(float, m.groups())
        pts = [tuple(map(float, pm.groups())) for pm in re.finditer(r"Position\s+([-\d.]+)\s+([-\d.]+)\s+([-\d.]+)", blk)]
        for pi, (px, py, pz) in enumerate(pts):
            wx, wy, wz = ox + px, oy + py, oz + pz
            dist = math.hypot(wx - 1393.538, wz - 1226.223)
            if dist < 60.0:
                w_m = re.search(r"Width\s+([-\d.]+)", blk)
                width_str = w_m.group(1) if w_m else "?"
                print(f"  Road spline #{bi} pt#{pi}: world=({wx:.2f}, {wy:.2f}, {wz:.2f}) dist={dist:.2f}m width={width_str}")

# 3. Import Meshy FBX into clean Blender scene
for o in list(bpy.data.objects):
    bpy.data.objects.remove(o, do_unlink=True)

bpy.ops.import_scene.fbx(filepath=FBX_PATH)
meshes = [o for o in bpy.context.scene.objects if o.type == "MESH"]
print("Imported meshes:", [(o.name, len(o.data.vertices), len(o.data.polygons), list(o.scale), [round(math.degrees(a), 2) for a in o.rotation_euler]) for o in meshes])

ob = meshes[0]
bpy.context.view_layer.update()
me = ob.data.copy()
me.transform(ob.matrix_world)
co = np.empty(len(me.vertices) * 3, np.float32)
me.vertices.foreach_get("co", co)
co = co.reshape(-1, 3)
bmin, bmax = co.min(0), co.max(0)
span = bmax - bmin
print("World-space bounds min:", np.round(bmin, 4), "max:", np.round(bmax, 4), "span:", np.round(span, 4))

# Assign unlit/principled Meshy texture so we can see exact orientation and details
mat = bpy.data.materials.new("MeshyRef")
mat.use_nodes = True
nt = mat.node_tree
bsdf = nt.nodes.get("Principled BSDF")
tex_node = nt.nodes.new("ShaderNodeTexImage")
tex_node.image = bpy.data.images.load(TEX_PATH)
nt.links.new(tex_node.outputs["Color"], bsdf.inputs["Base Color"])
bsdf.inputs["Roughness"].default_value = 0.8
ob.data.materials.clear()
ob.data.materials.append(mat)

# Set up sun + sky/world lighting and render 4 views (-Y, +Y, +X, 3/4)
scene = bpy.context.scene
scene.render.engine = "BLENDER_EEVEE"
scene.render.resolution_x = 1400
scene.render.resolution_y = 800

world = bpy.data.worlds.new("RefWorld")
world.use_nodes = True
bg = world.node_tree.nodes.get("Background")
bg.inputs["Color"].default_value = (0.65, 0.72, 0.82, 1.0)
bg.inputs["Strength"].default_value = 1.2
scene.world = world

for s_ang in [(45, 0, 35), (45, 0, 215)]:
    sun_d = bpy.data.lights.new("Sun", "SUN")
    sun_d.energy = 2.5
    sun_o = bpy.data.objects.new("Sun", sun_d)
    sun_o.rotation_euler = [math.radians(a) for a in s_ang]
    scene.collection.objects.link(sun_o)

center = Vector(((bmin[0] + bmax[0]) * 0.5, (bmin[1] + bmax[1]) * 0.5, (bmin[2] + bmax[2]) * 0.5))
max_dim = float(span.max())

cam_d = bpy.data.cameras.new("Cam")
cam_o = bpy.data.objects.new("Cam", cam_d)
scene.collection.objects.link(cam_o)
scene.camera = cam_o

def look_at(cam, pos, target):
    cam.location = pos
    direction = target - pos
    rot_quat = direction.to_track_quat("-Z", "Y")
    cam.rotation_euler = rot_quat.to_euler()

views = {
    "ref_negY": center + Vector((0, -max_dim * 1.45, max_dim * 0.08)),
    "ref_posY": center + Vector((0,  max_dim * 1.45, max_dim * 0.08)),
    "ref_3q":   center + Vector((max_dim * 0.85, -max_dim * 1.25, max_dim * 0.35)),
    "ref_side": center + Vector((max_dim * 1.35, 0, max_dim * 0.08)),
}
for vname, cpos in views.items():
    look_at(cam_o, cpos, center)
    scene.render.filepath = os.path.join(PREVIEWS, f"{vname}.png")
    bpy.ops.render.render(write_still=True)
    print("Rendered", vname)

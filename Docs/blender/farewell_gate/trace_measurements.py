"""Measure exact coordinates of all features on 12x-scaled Meshy gate + check map orientation."""
import bpy, math, os, re, json
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
SCRATCH = os.path.join(HERE, "_scratch")
ADDON = os.path.normpath(os.path.join(HERE, "..", "..", ".."))
FBX_PATH = os.path.join(SCRATCH, "meshy_src", "Meshy_AI_Farewell_Gate_20260928_texture.fbx")

# 1. Check map landmarks relative to Gate at (1393.538, -32.392, 1226.223), angles=(0, 64.345, 0)
gx, gy, gz = 1393.538, -32.392, 1226.223
yaw_deg = 64.345
# In Enfusion, yaw (around +Y up): +Z forward rotated by yaw_deg:
# Wait: Enfusion yaw +theta rotates +Z toward +X: forward = (sin(yaw), 0, cos(yaw)), right = (cos(yaw), 0, -sin(yaw))
yaw = math.radians(yaw_deg)
fwd_xz = (math.sin(yaw), math.cos(yaw))
right_xz = (math.cos(yaw), -math.sin(yaw))
print(f"Gate world=({gx}, {gy}, {gz}), yaw={yaw_deg} deg")
print(f"  Enfusion +Z axis in world XZ: ({fwd_xz[0]:.3f}, {fwd_xz[1]:.3f})")
print(f"  Enfusion +X axis in world XZ: ({right_xz[0]:.3f}, {right_xz[1]:.3f})")

layers_dir = os.path.join(ADDON, "worlds", "gradzuhak_Layers")
for fname in ["checkpoint.layer", "village_central.layer", "village.layer", "Town_east.layer", "castle.layer", "roads.layer"]:
    fpath = os.path.join(layers_dir, fname)
    if not os.path.exists(fpath):
        continue
    txt = open(fpath, encoding="utf-8", errors="ignore").read()
    coords = [tuple(map(float, m.groups())) for m in re.finditer(r"\bcoords\s+([-\d.]+)\s+([-\d.]+)\s+([-\d.]+)", txt)]
    # filter non-zero world coords (skip child 0 0 0)
    world_c = [(x, y, z) for (x, y, z) in coords if x > 200 and z > 200]
    if world_c:
        arr = np.array(world_c)
        mean_xz = arr[:, [0, 2]].mean(0)
        d_vec = mean_xz - np.array([gx, gz])
        dot_fwd = d_vec[0] * fwd_xz[0] + d_vec[1] * fwd_xz[1]
        print(f"  Layer {fname:22s}: n={len(world_c):5d} mean_XZ=({mean_xz[0]:.1f}, {mean_xz[1]:.1f}) delta=({d_vec[0]:+.1f}, {d_vec[1]:+.1f}) dot(+Z_gate)={dot_fwd:+.1f}m")

# Also check road spline points closest to (gx, gz) in roads.layer
roads_txt = open(os.path.join(layers_dir, "roads.layer"), encoding="utf-8", errors="ignore").read()
for m_ent in re.finditer(r"(SplineShapeEntity|PolylineShapeEntity)\s*\{", roads_txt):
    start = m_ent.start()
    chunk = roads_txt[start:start + 15000]
    mc = re.search(r"\bcoords\s+([-\d.]+)\s+([-\d.]+)\s+([-\d.]+)", chunk[:300])
    if not mc:
        continue
    ox, oy, oz = map(float, mc.groups())
    pts = [tuple(map(float, pm.groups())) for pm in re.finditer(r"Position\s+([-\d.]+)\s+([-\d.]+)\s+([-\d.]+)", chunk)]
    for i, (px, py, pz) in enumerate(pts):
        wx, wy, wz = ox + px, oy + py, oz + pz
        d = math.hypot(wx - gx, wz - gz)
        if d < 120.0:
            print(f"  Road pt@{start}#{i}: world=({wx:.2f}, {wy:.2f}, {wz:.2f}) dist={d:.1f}m")

# 2. Import Meshy FBX, scale to match gate_collider_manual.xob:
# XOB had: X in [-11.396, +11.474] (span 22.870), Y_up in [-0.259, +9.956] (span 10.215), Z_fwd in [-1.855, +1.771] (span 3.626)
for o in list(bpy.data.objects):
    bpy.data.objects.remove(o, do_unlink=True)
bpy.ops.import_scene.fbx(filepath=FBX_PATH)
ob = next(o for o in bpy.context.scene.objects if o.type == "MESH")
bpy.context.view_layer.update()
me = ob.data
me.transform(ob.matrix_world)
ob.matrix_world.identity()

co = np.empty(len(me.vertices) * 3, np.float32)
me.vertices.foreach_get("co", co)
co = co.reshape(-1, 3)

scale = 22.870 / (co[:, 0].max() - co[:, 0].min())
co *= scale
# Shift X to center, Y to center, Z so z_min = -0.259 (so road level z=0 matches XOB!)
co[:, 0] -= (co[:, 0].max() + co[:, 0].min()) * 0.5
co[:, 1] -= (co[:, 1].max() + co[:, 1].min()) * 0.5
co[:, 2] -= co[:, 2].min() + 0.259
me.vertices.foreach_set("co", co.ravel())
me.update()
print(f"Scaled Meshy (scale={scale:.4f}): min={np.round(co.min(0), 3)} max={np.round(co.max(0), 3)}")

# Sample cross-sections to trace exact architectural dimensions!
# At z = 0.5m (pier level): find X intervals where vertices exist (piers vs openings!)
band_low = co[(co[:, 2] > 0.3) & (co[:, 2] < 1.5)]
hist, edges = np.histogram(band_low[:, 0], bins=240, range=(-12.0, 12.0))
print("Occupied X bins (0.1m) at z=0.3..1.5m:")
occupied = [(round(edges[i], 2), round(edges[i+1], 2), int(hist[i])) for i in range(len(hist)) if hist[i] > 5]
# Merge contiguous occupied X intervals
intervals = []
for a, b, c in occupied:
    if intervals and abs(a - intervals[-1][1]) < 0.15:
        intervals[-1][1] = b
    else:
        intervals.append([a, b])
print("Ground-level pier X-intervals (m):", intervals)

# Profile of central arch soffit: for x in [-4.8, 4.8], lowest z above 2.5m
print("Central arch soffit z(x):")
for x in np.linspace(-4.8, 4.8, 25):
    sub = co[(np.abs(co[:, 0] - x) < 0.15) & (np.abs(co[:, 1]) < 1.0) & (co[:, 2] > 2.5) & (co[:, 2] < 7.2)]
    if len(sub):
        print(f"  x={x:+5.2f}m -> z_soffit={sub[:, 2].min():.3f}m, z_top={co[(np.abs(co[:, 0] - x) < 0.15)][:, 2].max():.3f}m")

# Profile of pedestrian arch soffit (right side x > 5.0):
print("Right pedestrian arch soffit z(x):")
for x in np.linspace(6.5, 9.2, 15):
    sub = co[(np.abs(co[:, 0] - x) < 0.10) & (np.abs(co[:, 1]) < 1.0) & (co[:, 2] > 1.2) & (co[:, 2] < 4.0)]
    if len(sub):
        print(f"  x={x:+5.2f}m -> z_soffit={sub[:, 2].min():.3f}m")

# Profile of top silhouette z_max(x) across x in [0, 11.5]:
print("Upper silhouette z_max(x) for x in [0, 11.5]:")
for x in np.linspace(0.0, 11.4, 39):
    sub = co[np.abs(co[:, 0] - x) < 0.12]
    if len(sub):
        print(f"  x={x:5.2f}m -> z_max={sub[:, 2].max():.3f}m, y_range=[{sub[:, 1].min():.3f}, {sub[:, 1].max():.3f}]")

# Save 00_reference.blend so all build scripts can trace against REF_Meshy_Gate directly!
ob.name = ob.data.name = "REF_Meshy_Gate"
ref_blend = os.path.join(SCRATCH, "00_reference.blend")
bpy.data.libraries.write(ref_blend, {ob}, fake_user=True, compress=True)
print("Saved", ref_blend)

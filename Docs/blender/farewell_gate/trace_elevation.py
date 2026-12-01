"""Extract exact (X, Y, Z) feature coordinates from 00_reference.blend + Meshy albedo."""
import bpy, os, json
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
SCRATCH = os.path.join(HERE, "_scratch")
TEX_PATH = os.path.join(SCRATCH, "meshy_src", "Meshy_AI_Farewell_Gate_20260928_texture.png")

with bpy.data.libraries.load(os.path.join(SCRATCH, "00_reference.blend")) as (src, dst):
    dst.objects = ["REF_Meshy_Gate"]
ob = bpy.data.objects["REF_Meshy_Gate"]
bpy.context.scene.collection.objects.link(ob)
me = ob.data
me.calc_loop_triangles()

co = np.empty(len(me.vertices) * 3, np.float32)
me.vertices.foreach_get("co", co)
co = co.reshape(-1, 3)

no = np.empty(len(me.polygons) * 3, np.float32)
me.polygons.foreach_get("normal", no)
no = no.reshape(-1, 3)

centers = np.empty(len(me.polygons) * 3, np.float32)
me.polygons.foreach_get("center", centers)
centers = centers.reshape(-1, 3)

uv = np.empty(len(me.loops) * 2, np.float32)
me.uv_layers[0].data.foreach_get("uv", uv)
uv = uv.reshape(-1, 2)

bimg = bpy.data.images.load(TEX_PATH)
W, H = bimg.size
px_arr = np.empty(W * H * 4, np.float32)
bimg.pixels.foreach_get(px_arr)
# bpy image pixels are bottom-to-top (v=0 at row 0), matching UV.y directly!
img = px_arr.reshape(H, W, 4)[..., :3]

# Sample polygon center UV color
poly_rgb = np.zeros((len(me.polygons), 3), np.float32)
for pi, p in enumerate(me.polygons):
    uvs = uv[list(p.loop_indices)].mean(0)
    px = int(np.clip(uvs[0] * W, 0, W - 1))
    py = int(np.clip(uvs[1] * H, 0, H - 1))
    poly_rgb[pi] = img[py, px]

# Front (-Y) facing polygons: normal.y < -0.6
front = no[:, 1] < -0.6
fc = centers[front]
frgb = poly_rgb[front]

# 1. Plinth top Z: white faces near bottom (z < 1.6, brightness > 0.72, low saturation)
white_mask = (frgb.mean(1) > 0.73) & ((frgb.max(1) - frgb.min(1)) < 0.08)
plinth_pts = fc[white_mask & (fc[:, 2] > 0.4) & (fc[:, 2] < 1.5) & (np.abs(fc[:, 0]) > 5.2)]
print("Plinth top Z95:", round(float(np.percentile(plinth_pts[:, 2], 96)), 3), "min Y on front:", round(float(fc[:, 1].min()), 3), "median Y on front:", round(float(np.median(fc[:, 1])), 3))

# 2. Y depth at main wall vs turret vs wing vs architrave
for label, x0, x1, z0, z1 in [
    ("OuterWing", 9.2, 11.2, 2.0, 7.0),
    ("PedArchZone", 7.2, 8.8, 4.0, 7.0),
    ("TurretCol", 5.4, 7.2, 2.0, 9.0),
    ("CentralSpandrel", -3.5, 3.5, 7.0, 8.1),
]:
    sub = fc[(fc[:, 0] > x0) & (fc[:, 0] < x1) & (fc[:, 2] > z0) & (fc[:, 2] < z1)]
    if len(sub):
        print(f"Front Y {label:16s}: median={np.median(sub[:, 1]):.3f}, p5={np.percentile(sub[:, 1], 5):.3f}, p95={np.percentile(sub[:, 1], 95):.3f}")

# 3. Recessed openings/windows on right side (x > 5.0): faces where y > median_front + 0.08 (recessed inward)
right_recess = centers[(no[:, 1] < -0.5) & (centers[:, 0] > 5.0) & (centers[:, 1] > -1.62) & (centers[:, 1] < -1.10)]
# Window above right pedestrian arch (x in 7.0..9.0, z in 3.5..6.5)
win_pts = centers[(centers[:, 0] > 7.0) & (centers[:, 0] < 9.0) & (centers[:, 2] > 3.5) & (centers[:, 2] < 6.2) & (centers[:, 1] > -1.66) & (centers[:, 1] < -1.20)]
if len(win_pts):
    print("Right Window bounds X:", np.round([win_pts[:, 0].min(), win_pts[:, 0].max()], 3),
          "Z:", np.round([win_pts[:, 2].min(), win_pts[:, 2].max()], 3),
          "Y:", np.round([win_pts[:, 1].min(), win_pts[:, 1].max()], 3))

# 4. Outer tall plaque on right wing (x in 9.2..11.3, z in 1.5..6.2, white faces)
plaque_pts = fc[white_mask & (fc[:, 0] > 9.3) & (fc[:, 0] < 11.2) & (fc[:, 2] > 1.8) & (fc[:, 2] < 6.0)]
if len(plaque_pts):
    # Exclude thin diamond border columns on far left/right of wing by checking y protruding slightly or dense cluster
    print("Right Outer Plaque white bounds X:", np.round([np.percentile(plaque_pts[:, 0], 5), np.percentile(plaque_pts[:, 0], 95)], 3),
          "Z:", np.round([np.percentile(plaque_pts[:, 2], 2), np.percentile(plaque_pts[:, 2], 98)], 3),
          "Y p10:", round(float(np.percentile(plaque_pts[:, 1], 10)), 3))

# 5. Turret small plaque (x in 5.5..7.2, z in 7.5..9.2, white faces)
tplaque = fc[white_mask & (fc[:, 0] > 5.6) & (fc[:, 0] < 7.1) & (fc[:, 2] > 7.6) & (fc[:, 2] < 9.1)]
if len(tplaque):
    print("Right Turret Plaque bounds X:", np.round([tplaque[:, 0].min(), tplaque[:, 0].max()], 3),
          "Z:", np.round([tplaque[:, 2].min(), tplaque[:, 2].max()], 3))

# 6. Turret twin arched openings (x in 5.4..7.2, z in 8.8..9.8)
topen = co[(co[:, 0] > 5.3) & (co[:, 0] < 7.3) & (co[:, 2] > 8.8) & (co[:, 2] < 9.7) & (np.abs(co[:, 1]) > 1.2)]
print("Turret top Z:", round(float(co[(co[:, 0] > 5.4) & (co[:, 0] < 7.2)][:, 2].max()), 3))

# 7. Exact X edges of piers at z = 2.0m (above plinth)
pier_z2 = co[(co[:, 2] > 1.8) & (co[:, 2] < 2.2)]
for name, xlo, xhi in [("RightOuter", 8.5, 11.6), ("RightInner", 4.8, 7.5)]:
    s = pier_z2[(pier_z2[:, 0] > xlo) & (pier_z2[:, 0] < xhi)]
    print(f"Pier {name:12s}: X=[{s[:, 0].min():.3f}, {s[:, 0].max():.3f}], Y=[{s[:, 1].min():.3f}, {s[:, 1].max():.3f}]")

# 8. Fit circle to central arch soffit points (x in [-4.9, 4.9])
arch_x, arch_z = [], []
for x in np.linspace(-4.85, 4.85, 60):
    sub = co[(np.abs(co[:, 0] - x) < 0.08) & (np.abs(co[:, 1]) < 1.2) & (co[:, 2] > 4.5) & (co[:, 2] < 7.1)]
    if len(sub):
        arch_x.append(x)
        arch_z.append(float(sub[:, 2].min()))
arch_x, arch_z = np.array(arch_x), np.array(arch_z)
# Circle with center (0, zc) and radius R: x^2 + (z - zc)^2 = R^2 => z = zc + sqrt(R^2 - x^2)
best_err, best_params = 1e9, None
for zc in np.linspace(-5.0, 3.0, 801):
    R = np.sqrt(arch_x**2 + (arch_z - zc)**2).mean()
    pred = zc + np.sqrt(np.maximum(0, R**2 - arch_x**2))
    err = np.abs(pred - arch_z).mean()
    if err < best_err:
        best_err, best_params = err, (round(float(zc), 4), round(float(R), 4))
print("Central arch circular fit: z_center, R =", best_params, "mean_err_m =", round(float(best_err), 4))

# Fit architrave top edge (white band above central arch)
at_x, at_z = [], []
for x in np.linspace(-4.85, 4.85, 50):
    sub = fc[white_mask & (np.abs(fc[:, 0] - x) < 0.12) & (fc[:, 2] > 5.2) & (fc[:, 2] < 7.8)]
    if len(sub):
        at_x.append(x)
        at_z.append(float(np.percentile(sub[:, 2], 95)))
if len(at_x):
    diffs = [at_z[i] - (best_params[0] + (best_params[1]**2 - at_x[i]**2)**0.5) for i in range(len(at_x))]
    print("Architrave radial height (m): median =", round(float(np.median(diffs)), 3), "at x=0 z_top =", round(float(max(at_z)), 3))

# 9. Connected components of white diamond clusters on right side (x > 5.0, z > 1.2, front face)
# Rasterize white front faces onto a 5cm XZ grid for x in [5.0, 11.45], z in [1.15, 8.8]
gx0, gx1, gz0, gz1, step = 5.0, 11.45, 1.15, 8.8, 0.05
gw = int((gx1 - gx0) / step) + 1
gh = int((gz1 - gz0) / step) + 1
grid = np.zeros((gh, gw), bool)
w_right = fc[white_mask & (fc[:, 0] >= gx0) & (fc[:, 0] <= gx1) & (fc[:, 2] >= gz0) & (fc[:, 2] <= gz1)]
for px, py, pz in w_right:
    ix = int((px - gx0) / step)
    iz = int((pz - gz0) / step)
    grid[iz, ix] = True

# Find connected components (8-connected)
visited = np.zeros_like(grid)
clusters = []
for iz in range(gh):
    for ix in range(gw):
        if grid[iz, ix] and not visited[iz, ix]:
            stack = [(iz, ix)]
            visited[iz, ix] = True
            cells = []
            while stack:
                cz, cx = stack.pop()
                cells.append((cz, cx))
                for dz in (-1, 0, 1):
                    for dx in (-1, 0, 1):
                        nz, nx = cz + dz, cx + dx
                        if 0 <= nz < gh and 0 <= nx < gw and grid[nz, nx] and not visited[nz, nx]:
                            visited[nz, nx] = True
                            stack.append((nz, nx))
            if len(cells) >= 4:
                xs = [gx0 + c[1] * step for c in cells]
                zs = [gz0 + c[0] * step for c in cells]
                clusters.append((round(float(np.mean(xs)), 2), round(float(np.mean(zs)), 2),
                                 round(float(max(xs) - min(xs)), 2), round(float(max(zs) - min(zs)), 2), len(cells)))
clusters.sort(key=lambda t: (round(t[0], 0), t[1]))
print("White feature clusters on right facade (cx, cz, w, h, cells):")
for c in clusters:
    print(" ", c)
